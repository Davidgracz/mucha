import sys, os, types, asyncio, heapq, json, time as real_time, random, itertools, collections, tempfile, pathlib
BASE = pathlib.Path(__file__).resolve().parents[1]
AUDIT = BASE / "audit"
sys.path.insert(0, str(AUDIT)); os.chdir(AUDIT)
sys.modules["pyttsx3"] = types.ModuleType("pyttsx3")
import logging; logging.basicConfig(level=logging.ERROR)

class Clock:
    def __init__(s): s.off = 0.0; s.t0 = 1_800_000_000.0; s.heap = []; s.c = itertools.count()
    def time(s): return s.t0 + s.off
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
class AShim:
    sleep = staticmethod(clock.sleep)
    def __getattr__(s, n): return getattr(asyncio, n)

import discord
from mucha import discord_bot as DB, brain as BR, episodic as EP, config as CF
import mucha.language as LA, mucha.voice_sensory as VS
for m in (DB, BR, EP, LA, VS):
    if hasattr(m, "time"): m.time = clock
DB.asyncio = AShim()

class Member:
    def __init__(s, i, n, bot=False): s.id=i; s.display_name=s.name=n; s.bot=bot; s.voice=None; s.guild=None
class Channel:
    def __init__(s, g, i, n): s.guild=g; s.id=i; s.name=n; s.members=[]; s.category=None
    def permissions_for(s, m): return types.SimpleNamespace(view_channel=True, connect=True, speak=True)
    async def connect(s, **k):
        vc = VC(s); s.guild.voice_client = vc; await s.guild.place_bot(s); return vc
class VC:
    def __init__(s, ch): s.channel=ch; s.guild=ch.guild; s.on=True
    def is_connected(s): return s.on
    def is_playing(s): return False
    def is_paused(s): return False
    def stop(s): pass
    async def disconnect(s, force=False):
        s.on=False; g=s.guild; g.voice_client=None; await g.place_bot(None)
    async def move_to(s, ch): s.channel=ch; await s.guild.place_bot(ch)
class Guild:
    def __init__(s, gid, me):
        s.id=gid; s.name="TEST"; s.me=me; me.guild=s; s.voice_client=None; s.afk_channel=None; s.emojis=[]; s.text_channels=[]
        s.voice_channels=[Channel(s, 11,"A"),Channel(s,12,"B"),Channel(s,13,"C")]; s.humans={}; s.client=None; s.log=[]
    def get_channel(s, i): return next((c for c in s.voice_channels if c.id==i), None)
    def get_member(s, i): return s.humans.get(i)
    async def _move(s, m, ch):
        before = types.SimpleNamespace(channel=getattr(m.voice,"channel",None))
        if before.channel: before.channel.members.remove(m)
        if ch: ch.members.append(m); m.voice=types.SimpleNamespace(channel=ch)
        else: m.voice=None
        await s.client.on_voice_state_update(m, before, types.SimpleNamespace(channel=ch))
    async def place_bot(s, ch):
        s.log.append((round(clock.off), "BOT", ch.name if ch else None)); await s._move(s.me, ch)

class Sim(DB.MuchaClient):
    _g=[]; _me=None
    guilds = property(lambda s: s._g)
    user = property(lambda s: s._me)
    voice_clients = property(lambda s: [g.voice_client for g in s._g if g.voice_client])
    async def wait_until_ready(s): return
    def _ensure_voice_listener(s, vc): return
    def _stop_voice_playback(s, vc): return
    def get_guild(s, i): return next((g for g in s._g if g.id==i), None)

def make(seed=67, state_dir=None, fatigue=None, tweak=None):
    cfg = CF.load_config("config.toml")
    d = pathlib.Path(state_dir or tempfile.mkdtemp(prefix="st", dir=BASE))
    def st(o,k,v): object.__setattr__(o,k,v)
    st(cfg.brain,"connectome_dir",BASE/"fafb"); st(cfg.brain,"state_file",d/"brain_state.npz"); st(cfg.brain,"backend","cpu"); st(cfg.brain,"seed",seed)
    st(cfg.language,"database",d/"language.sqlite3"); st(cfg.voice,"episodic_database",str(d/"voice_episodes.sqlite3"))
    st(cfg.voice,"stt_enabled",False)
    if tweak: tweak(cfg, st)
    me = Member(999,"Mucha",True); g = Guild(1,me)
    c = Sim(cfg); c._me=me; c._g=[g]; g.client=c
    if fatigue is not None: c.brain._internal_drive_values["fatigue"]=fatigue
    for i,n in ((21,"U1"),(22,"U2"),(23,"U3")):
        m=Member(i,n); m.guild=g; g.humans[i]=m
    return c, g, d
IDLE = DB.MuchaClient.__dict__["idle_loop"].coro
VOICE = DB.MuchaClient.__dict__["voice_loop"].coro
