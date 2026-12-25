"""Podsumowanie: python analyze.py (czyta MC_OUT)"""
import glob, json, os, statistics as S
from collections import Counter, defaultdict
import numpy as np
O = os.environ["MC_OUT"]; ORDER = ["real", "shuf_all", "shuf_class", "shuf_prop", "zero_prop"]
R = {}
for f in glob.glob(O + "/replay_*.json"):
    v, w, n = os.path.basename(f)[7:-5].rsplit("_", 2); R[(v, int(w), int(n))] = json.load(open(f))
ref = R[("real", 0, 0)]
def kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n; A, B = Counter(a), Counter(b); pe = sum(A[k] * B[k] for k in A) / n**2
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")
print("A. Te same bodźce: zgodność decyzji na VC (co najmniej 2 możliwe akcje) z prawdziwą siecią")
print(f"{'wariant':12}{'siec':>5}{'szum':>5}{'n':>5}{'zgodnosc':>10}{'kappa':>8}{'r(move-stay)':>14}{'r(leave-stay)':>15}   wybory")
rows = defaultdict(list)
for key in sorted(R, key=lambda k: (ORDER.index(k[0]), k[1], k[2])):
    a, b, m1, m2, l1, l2 = [], [], [], [], [], []
    for s in ref:
        assert len(ref[s]) == len(R[key][s])
        for x, y in zip(ref[s], R[key][s]):
            if not x["connected"] or len(x["cand"]) < 2: continue
            a.append(x["action"]); b.append(y["action"])
            for p, q, k in ((m1, m2, "voice_move"), (l1, l2, "voice_leave")): p.append(x["scores"][k] - x["scores"]["stay"]); q.append(y["scores"][k] - y["scores"]["stay"])
    ag = np.mean([x == y for x, y in zip(a, b)]); r = lambda p, q: float(np.corrcoef(p, q)[0, 1])
    rows[key[0] if key != ("real", 0, 0) else "sanity"].append((ag, kappa(a, b), r(m1, m2), r(l1, l2)))
    print(f"{key[0]:12}{key[1]:5}{key[2]:5}{len(a):5}{ag:10.3f}{kappa(a, b):8.2f}{r(m1, m2):14.3f}{r(l1, l2):15.3f}   {dict(Counter(b))}")
print("srednio:", {k: [round(float(np.nanmean([x[i] for x in v])), 3) for i in range(4)] for k, v in rows.items()})
print("poza VC, remis stay/join rozstrzygniety losowo:", Counter((x["scores"]["stay"] == x["scores"]["voice_join"], x["tie"]) for s in ref for x in ref[s] if not x["connected"]))
if not glob.glob(O + "/loop_*.json"): raise SystemExit
print("\nB. Niezalezne symulacje")
L = defaultdict(list)
for f in glob.glob(O + "/loop_*.json"): d = json.load(open(f)); L[d["variant"]].append(d)
def stats(d):
    h = d["minutes"] / 60; mv = d["moves"]; joins = moves = leaves = 0; cur = None; t0 = 0; dw = []
    for t, ch in mv:
        if cur is None and ch: joins += 1
        elif ch is None: leaves += 1
        else: moves += 1
        if cur is not None: dw.append(t - t0)
        cur, t0 = ch, t
    dec = [x for x in d["log"] if x["connected"] and len(x["cand"]) > 1]; c = Counter(x["action"] for x in dec); n = max(1, len(dec))
    return dict(moves_h=moves / h, leaves_h=leaves / h, joins_h=joins / h, dwell_med=S.median(dw) if dw else float("nan"), on=d["on"], p_stay=c["stay"] / n, p_move=c["voice_move"] / n, p_leave=c["voice_leave"] / n)
T = {v: [stats(d) for d in L[v]] for v in ORDER}
print(f"{'miara':11}" + "".join(f"{v:>20}" for v in ORDER))
for k in T["real"][0]: print(f"{k:11}" + "".join(f"{np.mean([x[k] for x in T[v]]):12.2f} ±{np.std([x[k] for x in T[v]], ddof=1):6.2f}" for v in ORDER))
from itertools import combinations
def perm(x, y):
    z = np.array(x + y); n = len(x); o = abs(np.mean(x) - np.mean(y)); c = [abs(z[list(i)].mean() - np.delete(z, list(i)).mean()) for i in combinations(range(len(z)), n)]
    return float(np.mean(np.array(c) >= o - 1e-12))
print("p permutacyjne wzgledem real (5 na 5, najmniejsze mozliwe 0.008):")
for v in ORDER[1:]: print(f"  {v:12}", {k: round(perm([x[k] for x in T["real"]], [x[k] for x in T[v]]), 3) for k in T["real"][0]})
print("grupy neuronow akcji:", {v: L[v][0]["pools"] for v in ORDER})
