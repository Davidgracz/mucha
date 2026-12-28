"""Pomiar z PLAN_SLAD.md: czy prawdziwa sieć słabiej niż losowe wybiera kanał z najsilniejszym bodźcem.

python slad.py proby                  układa próby z nowych nagrań (tasma_*.pkl z badanie.py)
python slad.py siec WARIANT ZIARNO    te same próby w jednej sieci
python slad.py wynik                  test rangowy
MC_OUT to folder wyników. Mózg niewyuczony, uczenie wyłączone.
"""
import json, pickle, sys
import badanie as B
from lib import *
from scipy.stats import spearmanr
ZEST, PROB, PRZERWA = 24, int(os.environ.get("MC_PROB", 960)), 6


def proby():
    """Siły bodźców jak w symulowanych sytuacjach, ale kanały za każdym razem z innego z 24 zestawów."""
    R = random.Random(20261225); wzory = []
    for f in sorted(B.OUT.glob("tasma_*.pkl")):
        for n, a, _ in pickle.load(open(f, "rb")):
            if n == "choose_option":
                v = sorted(a[0].values())
                if len(v) > 2 and v[-1] > v[-2]: wzory.append(v)
    zest = [(R.randrange(10**17, 10**18), [R.randrange(10**17, 10**18) for _ in range(8)]) for _ in range(ZEST)]
    out = []
    for i in range(PROB):
        g, ch = zest[i % ZEST]; v = R.choice(wzory); k = R.sample(ch, min(len(v), 8)); v = v[-len(k):]
        out.append([[f"voice-affinity:{g}:{c}", x] for c, x in zip(k, v)]); R.shuffle(out[-1])
    json.dump(out, open(B.OUT / "proby.json", "w")); d = [sorted(x for _, x in o) for o in out]
    print("wzorów", len(wzory), "prób", len(out), "możliwości śr.", np.mean([len(x) for x in d]), "przypadek", round(np.mean([1 / len(x) for x in d]), 3), "przewaga najsilniejszego śr.", round(np.mean([x[-1] - x[-2] for x in d]), 3))


def siec(variant, wseed):
    t0 = real_time.time(); P = json.load(open(B.OUT / "proby.json")); b = B.mucha(variant, wseed, 0)[0].brain; np.random.seed(1); b.step(100); traf, kor = [], []
    for i, p in enumerate(P):
        np.random.seed(5_000_000 + i); b.step(PRZERWA); c = dict(map(tuple, p)); r, s = b.choose_option(c)
        traf.append(int(r == max(c, key=c.get))); kor.append(float(spearmanr(list(c.values()), [s[k] for k in c])[0]))
    assert not b._synaptic_delta_map and not np.any(b.plastic_bias)
    json.dump(dict(trafny=traf, korelacja=kor), open(B.OUT / f"slad_{variant}_{wseed}.json", "w")); print(variant, wseed, round(real_time.time() - t0), "s", flush=True)


def miary(f): d = json.load(open(f)); return dict(trafnosc=float(np.mean(d["trafny"])), korelacja=float(np.mean(d["korelacja"])))
def wynik():
    r = miary(B.OUT / "slad_real_0.json"); L = [miary(f) for f in sorted(B.OUT.glob("slad_shuf_class_*.json"))]; W = dict(liczba_losowych=len(L))
    for k in r:
        x = np.array([m[k] for m in L]); hi, lo = np.sum(x >= r[k]), np.sum(x <= r[k])
        W[k] = dict(prawdziwa=r[k], losowe_srednia=x.mean(), losowe_sd=x.std(ddof=1), losowe_95=list(np.percentile(x, [2.5, 97.5])), wyzszych=int(np.sum(x > r[k])), p=min(1.0, 2 * (1 + min(hi, lo)) / (len(x) + 1)))
    json.dump(W, open(B.OUT / "wynik_slad.json", "w"), indent=1, default=float); print(json.dumps(W, indent=1, default=float))


if __name__ == "__main__":
    import ctypes; K = ctypes.WinDLL("kernel32"); K.GetCurrentProcess.restype = ctypes.c_void_p; K.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32); K.SetPriorityClass(K.GetCurrentProcess(), 0x40)
    try: {"proby": proby, "siec": lambda v, w: siec(v, int(w)), "wynik": wynik}[sys.argv[1]](*sys.argv[2:])
    finally:
        for o in DBS: o.close()
        os.chdir(B.OUT); sys.stdout.flush()
        import logging, gc; logging.shutdown(); gc.collect()
        for d in TMP: shutil.rmtree(d, ignore_errors=True)
