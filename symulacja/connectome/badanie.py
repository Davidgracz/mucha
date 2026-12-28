"""Pomiar z PLAN_BADANIA.md: czy prawdziwy układ połączeń daje inne wybory niż sieci losowe.

python badanie.py tasma SCENARIUSZ [WARIANT ZIARNO PLIK]   nagrywa bodźce; o wyborach decyduje los, nie sieć
python badanie.py siec WARIANT ZIARNO                      odtwarza te same bodźce w jednej sieci
python badanie.py wynik                                    test rangowy prawdziwej sieci wśród losowych
MC_OUT to folder wyników. Mózg jest niewyuczony, a uczenie wyłączone.
"""
import json, pickle, sys
from collections import Counter
from itertools import combinations
import lib
from lib import *
from run import METHODS, tap
import na_zywo

OUT = pathlib.Path(os.environ["MC_OUT"])
MIN = float(os.environ.get("MC_MIN", 60)); START = int(os.environ.get("MC_START", 100)); SCEN = range(START, START + int(os.environ.get("MC_SCEN", 3))); SZUM = range(1, 1 + int(os.environ.get("MC_SZUM", 4)))
USTAW = {s: {k: v for k, v in na_zywo.OVERRIDES[s].items() if not isinstance(v, (str, list))} for s in ("brain", "language", "voice", "behavior")}
_load = {}
def load_once(variant, wseed, f=lib.load_connectome):
    if (variant, wseed) not in _load: _load[variant, wseed] = f(variant, wseed)
    return _load[variant, wseed]
lib.load_connectome = load_once
def mucha(variant, wseed, s): return make(variant, wseed, s, learned=False, overrides=USTAW)


def tasma(s, variant="real", wseed=0, plik=None):
    """Bodźce zależą tylko od scenariusza: wybory i odczyty sieci zastępuje los albo stała."""
    c, g = mucha(variant, wseed, s); b = c.brain; R = random.Random(50_000 + s); decide, choose = b.voice_action_decision, b.choose_option
    def d(**k):
        r = decide(**k); a = R.choice(sorted(r["candidates"])); half = lambda q: {x: .5 for x in q}
        return r | dict(action=a, scores=half(r["scores"]), candidates=half(r["candidates"]), margin=0.0, tie_break=None)
    def o(cues, **k): choose(cues, **k); return (R.choice(sorted(cues)) if cues else None), {x: .5 for x in cues}
    b.voice_action_decision = d; b.choose_option = o
    b.action_scores = lambda *a, **k: {x: .5 for x in b.ACTIONS}; b.channel_affinity = lambda *a, **k: 0.0
    t = []; tap(b, s, t); asyncio.run(world(c, g, MIN, s))
    pickle.dump(t, open(plik or OUT / f"tasma_{s}.pkl", "wb")); print("tasma", s, variant, "wywołań", len(t), Counter(n for n, *_ in t).most_common(6), flush=True)


def siec(variant, wseed):
    out = {}; t0 = real_time.time()
    for s in SCEN:
        t = pickle.load(open(OUT / f"tasma_{s}.pkl", "rb"))
        for z in SZUM:
            c, _ = mucha(variant, wseed, s); b = c.brain; tr = {}; kan, traf, akc = [], [], []
            for i, (n, a, k) in enumerate(t):
                np.random.seed(((s + 1000 * z) * 1_000_003 + i) % 2**32)
                un = lambda v: tr[v[1]] if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], str) and v[0] == "TRACE" else v
                r = getattr(b, n)(*[un(v) for v in a], **{x: un(v) for x, v in k.items()})
                if n == "capture_learning_trace": tr[i] = r
                if n == "choose_option" and len(a[0]) > 1:
                    kan.append(r[0]); top = sorted(a[0].values())[-2:]
                    traf.append(int(r[0] == max(a[0], key=a[0].get)) if top[1] > top[0] else None)
                if n == "voice_action_decision" and k["connected"] and len(r["candidates"]) > 1: akc.append(r["action"])
            assert not b._synaptic_delta_map and not np.any(b.plastic_bias)
            out[f"{s}/{z}"] = dict(kanal=kan, trafny=traf, akcja=akc)
            for x in DBS: x.close()
    p = OUT / f"siec_{variant}_{wseed}.json"; json.dump(out, open(p, "w")); print(p.name, round(real_time.time() - t0), "s", flush=True)


AKCJE = ("stay", "voice_move", "voice_leave")
def kappa(a, b):
    po = np.mean([x == y for x, y in zip(a, b)]); A, B = Counter(a), Counter(b); pe = sum(A[k] * B[k] for k in A) / len(a)**2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0
def miary(d):
    pary = [(d[f"{s}/{x}"], d[f"{s}/{y}"]) for s in SCEN for x, y in combinations(SZUM, 2)]
    m = dict(powtarzalnosc_kanalu=np.mean([np.mean([p == q for p, q in zip(x["kanal"], y["kanal"])]) for x, y in pary]))
    m["kappa_czynnosci"] = np.mean([kappa(x["akcja"], y["akcja"]) for x, y in pary])
    a = [q for v in d.values() for q in v["akcja"]]
    for k in AKCJE: m["udzial_" + k] = np.mean([q == k for q in a])
    m["trafnosc_kanalu"] = np.mean([q for v in d.values() for q in v["trafny"] if q is not None])
    return {k: float(v) for k, v in m.items()}


def wynik():
    M = {}
    for f in OUT.glob("siec_*.json"): v, w = f.stem[5:].rsplit("_", 1); M[v, int(w)] = miary(json.load(open(f)))
    r = M["real", 0]; losowe = [m for (v, _), m in sorted(M.items()) if v == "shuf_class"]; n = len(losowe); W = {}
    for k in r:
        x = np.array([m[k] for m in losowe]); hi, lo = np.sum(x >= r[k]), np.sum(x <= r[k])
        W[k] = dict(prawdziwa=r[k], losowe_srednia=x.mean(), losowe_95=list(np.percentile(x, [2.5, 97.5])), wyzszych=int(np.sum(x > r[k])), p=min(1.0, 2 * (1 + min(hi, lo)) / (n + 1)))
    dod = sorted([k for k in W if k != "powtarzalnosc_kanalu"], key=lambda k: W[k]["p"]); prev = 0
    for i, k in enumerate(dod): prev = max(prev, min(1.0, W[k]["p"] * (len(dod) - i))); W[k]["p_Holm"] = prev
    W = dict(liczba_losowych=n, miary=W, opisowo={f"{v}_{w}": m for (v, w), m in M.items() if v not in ("real", "shuf_class")})
    json.dump(W, open(OUT / "wynik.json", "w"), indent=1, default=float); print(json.dumps(W, indent=1, default=float))


if __name__ == "__main__":
    import ctypes; K = ctypes.WinDLL("kernel32"); K.GetCurrentProcess.restype = ctypes.c_void_p; K.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32); K.SetPriorityClass(K.GetCurrentProcess(), 0x40)
    m, a = sys.argv[1], sys.argv[2:]
    try:
        if m == "tasma": tasma(int(a[0]), *(a[1:2]), *map(int, a[2:3]), *a[3:4])
        if m == "siec": siec(a[0], int(a[1]))
        if m == "wynik": wynik()
    finally:
        for o in DBS: o.close()
        os.chdir(OUT)
        for d in TMP: shutil.rmtree(d, ignore_errors=True)
