"""python przesuniecie.py : uczciwe porównanie z innym szumem i podział różnicy (czyta MC_OUT).

Każda para ma różny szum. "Wyrównane" znaczy: do wyników akcji dodano stałe, po których
udział akcji jest taki jak w sieci wzorcowej. Zostaje wtedy sama reakcja na bodźce.
"""
import glob, json, os
from collections import defaultdict
from itertools import combinations
import numpy as np
O = os.environ["MC_OUT"]; A = ("stay", "voice_move", "voice_leave"); R = {}
for f in glob.glob(O + "/replay_*.json"):
    v, w, n = os.path.basename(f)[7:-5].rsplit("_", 2); R[(v, int(w), int(n))] = json.load(open(f))
def acts(d): return np.array([[x["scores"][a] if a in x["cand"] else np.nan for a in A] for s in sorted(d) for x in d[s] if x.get("connected") and len(x["cand"]) > 1])
def chan(d): return [x for s in sorted(d) for x in d[s] if "target" in x and len(x["scores"]) > 1]
def kap(a, b):
    po = np.mean(a == b); pe = sum(np.mean(a == k) * np.mean(b == k) for k in range(3)); return (po - pe) / (1 - pe)
def fit(m, t):
    o = np.zeros(3)
    for i in range(3000):
        p = np.nanargmax(m + o, axis=1); o += 0.02 * (t - np.array([np.mean(p == k) for k in range(3)])) * (1 - i / 3000)
    return o
M = {k: acts(d) for k, d in R.items()}; C = {k: chan(d) for k, d in R.items()}
def pair(a, b):
    x, y = np.nanargmax(M[a], axis=1), np.nanargmax(M[b], axis=1); t = np.array([np.mean(x == k) for k in range(3)])
    z = np.nanargmax(M[b] + fit(M[b], t), axis=1); ch = [p["target"] == q["target"] for p, q in zip(C[a], C[b])]
    return kap(x, y), kap(x, z), float(np.mean(ch)) if ch else float("nan")
V = ["real", "shuf_prop", "shuf_all", "shuf_class", "zero_prop"]; ref = ("real", 0, 0); T = defaultdict(list); W = defaultdict(list)
for k in sorted(R):
    if k[2] != ref[2]: T[k[0]].append(pair(ref, k))
for a, b in combinations(sorted(R), 2):
    if a[:2] == b[:2] and a[2] != b[2]: W[a[0]].append(pair(a, b))
def perm(x, y):
    z = np.array(x + y); n = len(x); o = np.mean(x) - np.mean(y); c = [z[list(i)].mean() - np.delete(z, list(i)).mean() for i in combinations(range(len(z)), n)]
    return float(np.mean(np.array(c) >= o - 1e-12))
for name, D in (("Z PRAWDZIWĄ SIECIĄ (inny szum)", T), ("SAMA ZE SOBĄ (ta sama sieć, inny szum)", W)):
    print(f"\n{name}\n{'wariant':12}{'n':>3}{'kappa akcji':>22}{'kappa wyrównana':>24}{'ten sam kanał':>24}")
    for v in V:
        if D[v]: q = np.array(D[v]); print(f"{v:12}{len(q):3}" + "".join(f"{q[:, i].mean():12.3f} ({q[:, i].min():.2f}-{q[:, i].max():.2f})" for i in range(3)))
print("\np (jednostronne: prawdziwa sieć zgodniejsza z sobą niż wariant):")
for v in V[1:4]: print(f"  {v:12}", [round(perm([x[i] for x in T["real"]], [x[i] for x in T[v]]), 3) for i in range(3)])
print("losowy wybór kanału:", round(float(np.mean([1 / len(x["scores"]) for x in C[ref]])), 3), "decyzji akcji", len(M[ref]), "wyborów kanału", len(C[ref]))
