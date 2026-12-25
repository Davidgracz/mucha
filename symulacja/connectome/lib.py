"""Wspólny kod testu: czy struktura connectome zmienia decyzje Muchy.

Kod, ustawienia i stan pochodzą z zamrożonej kopii (SNAP). Discord jest atrapą.
Nic tu nie dotyka działającej Muchy ani jej folderu state/.
"""
import asyncio, heapq, itertools, os, pathlib, random, shutil, sys, tempfile, time as real_time, types, logging

SNAP = pathlib.Path(os.environ.get("MUCHA_SNAP", r"C:\Users\dawid\mucha-badania\20261225-134134-punkt-wyjscia"))
sys.dont_write_bytecode = True
sys.path.insert(0, os.environ.get("MUCHA_CODE") or str(SNAP / "kod" / "pliki"))
os.environ["MUCHA_WEB_PASSWORD"] = ""
sys.modules["pyttsx3"] = types.ModuleType("pyttsx3")
logging.basicConfig(level=logging.ERROR)
import numpy as np
from scipy import sparse
import sqlite3
DBS = []; _connect = sqlite3.connect
def _tracked(*a, **k): DBS.append(_connect(*a, **k)); return DBS[-1]
sqlite3.connect = _tracked


class Clock:
    def __init__(s): s.off = 0.0; s.heap = []; s.c = itertools.count()
    def time(s): return 1_800_000_000.0 + s.off
    def monotonic(s): return 100_000.0 + s.off
    def __getattr__(s, n): return getattr(real_time, n)
    async def sleep(s, d, *a):
        if d <= 0: await asyncio.sleep(0); return
        f = asyncio.get_running_loop().create_future()
        heapq.heappush(s.heap, (s.off + d, next(s.c), f)); await f
    async def advance(s, d):
        end = s.off + d
        while s.heap and s.heap[0][0] <= end:
            t, _, f = heapq.heappop(s.heap); s.off = max(s.off, t)
            if not f.done(): f.set_result(None)
            for _ in range(4): await asyncio.sleep(0)
        s.off = end


clock = Clock()
TMP = []


class AShim:
    sleep = staticmethod(clock.sleep)
    def __getattr__(s, n): return getattr(asyncio, n)


import discord
from mucha import discord_bot as DB, brain as BR, episodic as EP, config as CF, language as LA
from mucha.connectome import Connectome
for _m in (DB, BR, EP, LA):
    if hasattr(_m, "time"): _m.time = clock
DB.asyncio = AShim()


# ---------- warianty connectome ----------
def shuffle(m, seed, groups=None):
    """Losowe połączenia z dokładnie zachowanymi: liczbą wejść i wyjść każdego neuronu,
    siłami i znakami jego wejść (bilans pobudzenia i hamowania) oraz znakiem neuronów.
    Zamieniane są tylko źródła połączeń o tym samym znaku; z groups także między tymi
    samymi klasami neuronów."""
    rng = np.random.default_rng(10_000 + seed)
    m = m.tocsr(); pre = m.indices
    key = (m.data < 0).astype(np.int64)
    if groups is not None:
        post = np.repeat(np.arange(m.shape[0]), np.diff(m.indptr)); k = int(groups.max()) + 1
        key = key * k * k + groups[post].astype(np.int64) * k + groups[pre]
    out = pre.copy()
    out[np.argsort(key, kind="stable")] = pre[np.lexsort((rng.random(len(pre)), key))]
    r = sparse.csr_matrix((m.data.copy(), out, m.indptr.copy()), shape=m.shape)
    r.sum_duplicates(); r.sort_indices()
    return r


VARIANTS = {
    "real": "prawdziwy connectome",
    "shuf_all": "losowe połączenia wszędzie (sygnał, grupy akcji i wejścia liczone od nowa)",
    "shuf_class": "losowe połączenia wszędzie, ale z zachowaniem liczby połączeń między klasami neuronów",
    "shuf_prop": "prawdziwe grupy akcji i wejścia, losowe tylko rozchodzenie sygnału",
    "zero_prop": "prawdziwe grupy akcji i wejścia, brak rozchodzenia sygnału",
}


def load_connectome(variant, wseed):
    c = Connectome.load(SNAP / "data" / "connectome")
    if variant == "shuf_all": c.matrix = shuffle(c.matrix, wseed)
    if variant == "shuf_class":
        g = np.unique(np.asarray(c.neuron_meta["super_class"]).astype(str), return_inverse=True)[1]
        c.matrix = shuffle(c.matrix, wseed, g)
    return c


def apply_propagation(b, variant, wseed):
    """Podmienia samo rozchodzenie sygnału; wybór neuronów zostaje z prawdziwej sieci."""
    if variant not in ("shuf_prop", "zero_prop"): return
    real = b.c.matrix
    if hasattr(b, "_reverse_runtime"): b._reverse_runtime = b._runtime_matrix_cpu.transpose().tocsr()  # ścieżki wyboru z prawdziwej sieci
    prop = shuffle(real, wseed) if variant == "shuf_prop" else sparse.csr_matrix(real.shape, dtype=np.float32)
    b.c.matrix = prop; b.matrix = b._build_runtime_connectome_matrix(); b._runtime_matrix_cpu = b.matrix; b.c.matrix = real
    if variant == "zero_prop":
        b._synaptic_delta_map = {}; b._rebuild_synaptic_matrix()
        object.__setattr__(b.cfg, "synaptic_plasticity_enabled", False)
    decide = b.voice_action_decision
    def wrapped(**k):  # rozstrzyganie remisów też ma widzieć podmienioną sieć
        b.c.matrix = prop
        try: return decide(**k)
        finally: b.c.matrix = real
    b.voice_action_decision = wrapped


# ---------- atrapa Discorda ----------
class Member:
    def __init__(s, i, n, bot=False): s.id = i; s.display_name = s.name = n; s.bot = bot; s.voice = None; s.guild = None
class Channel:
    def __init__(s, g, i, n): s.guild = g; s.id = i; s.name = n; s.members = []; s.category = None
    def permissions_for(s, m): return types.SimpleNamespace(view_channel=True, connect=True, speak=True)
    async def connect(s, **k): vc = VC(s); s.guild.voice_client = vc; await s.guild.place_bot(s); return vc
class VC:
    def __init__(s, ch): s.channel = ch; s.guild = ch.guild; s.on = True
    def is_connected(s): return s.on
    def is_playing(s): return False
    def is_paused(s): return False
    def stop(s): pass
    async def disconnect(s, force=False): s.on = False; g = s.guild; g.voice_client = None; await g.place_bot(None)
    async def move_to(s, ch): s.channel = ch; await s.guild.place_bot(ch)
class Guild:
    def __init__(s, gid, me, nch):
        s.id = gid; s.name = "TEST"; s.me = me; me.guild = s; s.voice_client = None; s.afk_channel = None; s.emojis = []; s.text_channels = []
        s.voice_channels = [Channel(s, 11 + k, f"K{k}") for k in range(nch)]; s.humans = {}; s.client = None; s.log = []
    def get_channel(s, i): return next((c for c in s.voice_channels if c.id == i), None)
    def get_member(s, i): return s.humans.get(i)
    async def _move(s, m, ch):
        before = types.SimpleNamespace(channel=getattr(m.voice, "channel", None))
        if before.channel: before.channel.members.remove(m)
        if ch: ch.members.append(m); m.voice = types.SimpleNamespace(channel=ch)
        else: m.voice = None
        await s.client.on_voice_state_update(m, before, types.SimpleNamespace(channel=ch))
    async def place_bot(s, ch): s.log.append((clock.off, ch.id if ch else None)); await s._move(s.me, ch)


class Sim(DB.MuchaClient):
    _g = []; _me = None
    guilds = property(lambda s: s._g)
    user = property(lambda s: s._me)
    voice_clients = property(lambda s: [g.voice_client for g in s._g if g.voice_client])
    async def wait_until_ready(s): return
    def _ensure_voice_listener(s, vc): return
    def _stop_voice_playback(s, vc): return
    def get_guild(s, i): return next((g for g in s._g if g.id == i), None)


IDLE = DB.MuchaClient.__dict__["idle_loop"].coro
VOICE = DB.MuchaClient.__dict__["voice_loop"].coro


def make(variant="real", wseed=0, seed=0, nch=8, nhum=5, learned=True):
    d = pathlib.Path(tempfile.mkdtemp(prefix="mc_"))
    TMP.append(d)
    for f in ("config.toml", "config.local.toml"): shutil.copy(SNAP / f, d / f); (d / f).chmod(0o666)
    (d / "state").mkdir()
    for f in (("brain_state.npz", "language.sqlite3", "voice_episodes.sqlite3") if learned else ()):
        shutil.copy(SNAP / "state" / f, d / "state" / f); (d / "state" / f).chmod(0o666)
    os.chdir(d); cfg = CF.load_config("config.toml")
    def st(o, k, v): object.__setattr__(o, k, v)
    st(cfg.brain, "connectome_dir", SNAP / "data" / "connectome"); st(cfg.brain, "backend", "cpu"); st(cfg.brain, "state_file", d / "state" / "brain_state.npz")
    st(cfg.language, "database", d / "state" / "language.sqlite3"); st(cfg.voice, "episodic_database", str(d / "state" / "voice_episodes.sqlite3"))
    st(cfg.voice, "stt_enabled", False); st(cfg.voice, "tts_enabled", False); st(cfg.behavior, "save_every_seconds", 1e12)
    DB.Connectome = type("C", (), {"load": staticmethod(lambda _d: load_connectome(variant, wseed))})
    np.random.seed(seed); random.seed(seed)
    me = Member(999, "Mucha", True); g = Guild(1, me, nch); c = Sim(cfg); c._me = me; c._g = [g]; g.client = c; c.random = random.Random(seed)
    apply_propagation(c.brain, variant, wseed)
    for i in range(nhum): m = Member(21 + i, f"U{i}"); m.guild = g; g.humans[21 + i] = m
    c._tmp = d
    return c, g


async def world(c, g, minutes, seed, on_tick=None):
    """Ludzie chodzą według stałego scenariusza zależnego tylko od seed."""
    R = random.Random(777 + seed); H = list(g.humans.values()); nxt = 0.0
    for m in H[: len(H) - 1]: await g._move(m, R.choice(g.voice_channels[:4]))
    for t in range(int(minutes * 12)):
        await clock.advance(5)
        if clock.off >= nxt:
            nxt = clock.off + R.uniform(60, 420); m = R.choice(H); ch = R.choice(g.voice_channels + [None, None])
            if getattr(m.voice, "channel", None) is not ch: await g._move(m, ch)
        await IDLE(c)
        if t % 3 == 2: await VOICE(c)
        if on_tick: on_tick(t)
