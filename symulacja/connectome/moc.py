"""python moc.py ZIARNO...: miara eksperymentu na żywo dla sieci shuf_class w symulacji (bez prawdziwej sieci).

Jedna sieć na jednym nagraniu to odpowiednik jednego bloku 60 minut. Rozrzut między nimi mówi,
jaką różnicę ma szansę wykryć porównanie 10 i 10 bloków. Zmienne środowiskowe jak w badanie.py."""
import sys
import badanie as B
from scipy.stats import spearmanr
for w in map(int, sys.argv[1:]):
    s = 100 + w % 3; t = B.pickle.load(open(B.OUT / f"tasma_{s}.pkl", "rb")); b = B.mucha("shuf_class", w, s)[0].brain; tr = {}; q = []
    for i, (n, a, k) in enumerate(t):
        B.np.random.seed((w * 1_000_003 + i) % 2**32)
        un = lambda v: tr[v[1]] if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], str) and v[0] == "TRACE" else v
        r = getattr(b, n)(*[un(v) for v in a], **{x: un(v) for x, v in k.items()})
        if n == "capture_learning_trace": tr[i] = r
        if n == "choose_option" and len(a[0]) > 2 and len(set(a[0].values())) > 1: q.append(spearmanr(list(a[0].values()), [r[1][x] for x in a[0]])[0])
    print(w, s, len(q), f"{B.np.nanmean(q):.4f}", flush=True)
    for o in B.DBS: o.close()
for o in B.DBS: o.close()
B.os.chdir(B.OUT)
for d in B.TMP: B.shutil.rmtree(d, ignore_errors=True)
B.os._exit(0)
