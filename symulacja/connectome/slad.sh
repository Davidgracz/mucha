#!/bin/bash
# Cały pomiar z PLAN_SLAD.md. Można wznowić: gotowe sieci są pomijane.
cd "$(dirname "$0")/../.."
export MC_OUT='C:\Users\dawid\mucha-badania\20261225-slad' MUCHA_SNAP='C:\Users\dawid\mucha-badania\20261225-172143-przed-restartem-nowa-wersja'
export MUCHA_CODE="C:/Users/dawid/mucha" PYTHONUTF8=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 P=.venv/Scripts/python.exe C=symulacja/connectome O="$(cygpath "$MC_OUT")"
for s in 200 201 202 203 204 205; do [ -f "$O/tasma_$s.pkl" ] || $P -W ignore $C/badanie.py tasma $s & done; wait
[ -f "$O/proby.json" ] || $P -W ignore $C/slad.py proby
[ -f "$O/zamrozenie.json" ] || $P - <<'PY'
import hashlib, json, os, pathlib, time
o = pathlib.Path(os.environ["MC_OUT"]); c = pathlib.Path("symulacja/connectome"); s = pathlib.Path(os.environ["MUCHA_SNAP"])
f = [*sorted(pathlib.Path("mucha").glob("*.py")), *(c / x for x in ("slad.py", "badanie.py", "lib.py", "run.py", "tasowanie.py", "na_zywo.py", "PLAN_SLAD.md")), *sorted(o.glob("tasma_*.pkl")), o / "proby.json", s / "config.toml", s / "config.local.toml", s / "data/connectome/matrix.npz"]
json.dump(dict(czas=time.strftime("%Y-%m-%d %H:%M:%S"), sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in f}), open(o / "zamrozenie.json", "w"), indent=1)
PY
{ echo "real 0"; for w in $(seq 3000 3098); do echo "shuf_class $w"; done; } | xargs -P 6 -L 1 bash -c '[ -f "$O/slad_$0_$1.json" ] || $P -W ignore $C/slad.py siec $0 $1 2>&1 | tail -2'
echo "gotowe: $(ls "$O"/slad_*.json | wc -l) ze 100"
