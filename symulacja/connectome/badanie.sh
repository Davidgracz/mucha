#!/bin/bash
# Cały pomiar z PLAN_BADANIA.md. Można przerwać i uruchomić ponownie: gotowe sieci są pomijane.
cd "$(dirname "$0")/../.."
export MC_OUT='C:\Users\dawid\mucha-badania\20261225-badanie-symulacja' MUCHA_SNAP='C:\Users\dawid\mucha-badania\20261225-172143-przed-restartem-nowa-wersja'
export MUCHA_CODE="C:/Users/dawid/mucha" PYTHONUTF8=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 P=.venv/Scripts/python.exe B=symulacja/connectome/badanie.py O="$(cygpath "$MC_OUT")"
for s in 100 101 102; do [ -f "$O/tasma_$s.pkl" ] || $P -W ignore $B tasma $s & done; wait
[ -f "$O/zamrozenie.json" ] || $P - <<'PY'
import hashlib, json, os, pathlib, time
o = pathlib.Path(os.environ["MC_OUT"]); c = pathlib.Path("symulacja/connectome"); s = pathlib.Path(os.environ["MUCHA_SNAP"])
f = [*sorted(pathlib.Path("mucha").glob("*.py")), *(c / x for x in ("badanie.py", "lib.py", "run.py", "tasowanie.py", "na_zywo.py", "PLAN_BADANIA.md")), *sorted(o.glob("tasma_*.pkl")), s / "config.toml", s / "config.local.toml", s / "data/connectome/matrix.npz"]
json.dump(dict(czas=time.strftime("%Y-%m-%d %H:%M:%S"), sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in f}), open(o / "zamrozenie.json", "w"), indent=1)
PY
{ echo "real 0"; echo "zero_prop 0"; for w in 1000 1001 1002; do echo "shuf_all $w"; echo "shuf_prop $w"; done; for w in $(seq 1000 1098); do echo "shuf_class $w"; done; } \
 | xargs -P 6 -L 1 bash -c '[ -f "$O/siec_$0_$1.json" ] || $P -W ignore $B siec $0 $1 2>&1 | tail -2'
echo "gotowe: $(ls "$O"/siec_*.json | wc -l) z 107"
