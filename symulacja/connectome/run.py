"""python run.py record SEED | replay WARIANT WSEED NOISE | loop WARIANT WSEED SEED   (wyniki w OUT)"""
import json, pickle, sys
from lib import *
OUT = pathlib.Path(os.environ["MC_OUT"]); MIN = float(os.environ.get("MC_MIN", 90)); TAPES = json.loads(os.environ.get("MC_TAPES", "[0, 1, 2]"))
METHODS = ("inject inject_text inject_voice_snapshot inject_voice_reward_opportunity inject_action_guided_sensory "
           "inject_voice_decision_context activate_user_memory reinforce_user_memory step reward capture_learning_trace "
           "voice_action_decision channel_affinity action_scores mark_language_output "
           "choose_option choose_token rare_burst advance_language_word").split()  # ostatnie cztery są tylko w nowej wersji
def pick(r): return dict(target=r[0], scores=r[1])
def row(d, k): return dict(connected=k["connected"], action=d["action"], cand=d["candidates"], tie=d["tie_break"], scores={a: d["scores"][a] for a in ("stay", "voice_move", "voice_leave", "voice_join")})

def tap(b, noise, tape=None, log=None):
    """Zapisuje wywołania mózgu; szum zależy tylko od numeru wywołania, więc warianty są sparowane."""
    st = dict(depth=0, n=0); traces = {}; keep = []
    for name in METHODS:
        f = getattr(b, name, None)
        if f is None: continue
        def w(*a, _f=f, _n=name, **k):
            if st["depth"]: return _f(*a, **k)
            i = st["n"]; st["n"] += 1; np.random.seed((noise * 1_000_003 + i) % 2**32)
            if tape is not None:
                ref = lambda v: ("TRACE", traces[id(v)]) if isinstance(v, tuple) and id(v) in traces else v
                a2 = [list(v) if hasattr(v, "__iter__") and not isinstance(v, (str, tuple, list, dict)) else v for v in a]
                tape.append((_n, [ref(v) for v in a2], {x: ref(v) for x, v in k.items()})); a = tuple(a2)
            st["depth"] = 1
            try: r = _f(*a, **k)
            finally: st["depth"] = 0
            if _n == "capture_learning_trace": traces[id(r)] = i; keep.append(r)
            if _n == "voice_action_decision" and log is not None: log.append(row(r, k))
            if _n == "choose_option" and log is not None: log.append(pick(r))
            return r
        setattr(b, name, w)

def record(seed):
    c, g = make("real", 0, seed); tape, log = [], []; tap(c.brain, seed, tape, log)
    asyncio.run(world(c, g, MIN, seed)); pickle.dump((tape, log), open(OUT / f"tape_{seed}.pkl", "wb"))
    print("tape", seed, "calls", len(tape), "decisions", len(log), "moves", len(g.log))

def replay(variant, wseed, noise):
    res = {}
    for s in TAPES:
        tape, _ = pickle.load(open(OUT / f"tape_{s}.pkl", "rb"))
        c, g = make(variant, wseed, s, learned=not os.environ.get("MC_FRESH")); b = c.brain; tr = {}; log = []; mism = 0
        for i, (n, a, k) in enumerate(tape):
            np.random.seed(((s + 1000 * noise) * 1_000_003 + i) % 2**32)
            un = lambda v: tr[v[1]] if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], str) and v[0] == "TRACE" else v
            r = getattr(b, n)(*[un(v) for v in a], **{x: un(v) for x, v in k.items()})
            if n == "capture_learning_trace": tr[i] = r
            if n == "voice_action_decision": log.append(row(r, k))
            if n == "choose_option": log.append(pick(r))
        res[s] = log
    json.dump(res, open(OUT / f"replay_{variant}_{wseed}_{noise}.json", "w")); print("replay", variant, wseed, noise, [len(v) for v in res.values()])

def loop(variant, wseed, seed):
    c, g = make(variant, wseed, seed); log = []; b = c.brain; f = b.voice_action_decision; f0 = f
    def w(**k): r = f0(**k); log.append(dict(row(r, k), t=clock.off)); return r
    b.voice_action_decision = w; on = []
    asyncio.run(world(c, g, MIN, seed, lambda t: on.append(g.voice_client is not None)))
    P = {k: len(v) for k, v in b._action_output_pools.items()}
    json.dump(dict(variant=variant, wseed=wseed, seed=seed, log=log, moves=g.log, on=sum(on) / len(on), minutes=MIN, pools=P), open(OUT / f"loop_{variant}_{wseed}_{seed}.json", "w"))
    print("loop", variant, wseed, seed, "moves", len(g.log), "on", round(sum(on) / len(on), 2))

if __name__ == "__main__":
    import ctypes; K = ctypes.WinDLL("kernel32"); K.GetCurrentProcess.restype = ctypes.c_void_p; K.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32); K.SetPriorityClass(K.GetCurrentProcess(), 0x40)
    m = sys.argv[1]; a = sys.argv[2:]
    try:
        if m == "record": record(int(a[0]))
        if m == "replay": replay(a[0], int(a[1]), int(a[2]))
        if m == "loop": loop(a[0], int(a[1]), int(a[2]))
    finally:
        # kopie stanu zawierają bazę językową, więc nie zostają na dysku
        for o in DBS: o.close()
        os.chdir(OUT)
        for d in TMP: shutil.rmtree(d, onexc=lambda f, p, e: print("nie usunięto:", repr(e)))
        sys.stdout.flush(); os._exit(0 if sys.exc_info()[0] is None else (print(repr(sys.exc_info()[1]), flush=True) or 1))
