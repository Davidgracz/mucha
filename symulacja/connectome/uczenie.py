"""python uczenie.py WARIANT SIEĆ SZUM ZAMIANA [MNOŻNIK]: czy mózg od zera uczy się odróżniać dwa bodźce.

Przy bodźcu A nagradzane jest „zostań", przy B „zmień kanał" (ZAMIANA=1 odwraca zasadę).
Miara: AUC przewagi „zostań" nad „zmień kanał" dla prób, w których „zostań" jest poprawne;
0,5 = nie odróżnia, 1 = zawsze odróżnia. Stały poziom czynności na nią nie wpływa.
MNOŻNIK zwiększa tempo uczenia. MC_SILA to siła bodźca. MC_GUIDED=1 podaje bodźce
na drogi prowadzące do czynności (kontrola, czy miara działa). Test próbny: bodźce, liczby prób i nagrody dobrano ręcznie."""
from lib import *
CUE = float(os.environ.get("MC_SILA", "1"))
GUIDED = os.environ.get("MC_GUIDED") == "1"
def main(variant, wseed, seed, flip, mult=1.0, train=240, n=60, idle=2000):
    c, _ = make(variant, wseed, seed, learned=False); b = c.brain; R = random.Random(seed)
    for k in ("plasticity_lr", "synaptic_plasticity_lr"): object.__setattr__(b.cfg, k, getattr(b.cfg, k) * mult)
    def trial(ctx, learn):
        if GUIDED: b.inject_action_guided_sensory(("stay", "voice_move")[ctx], "proba:" + "AB"[ctx], CUE)
        else: b.inject("proba:" + "AB"[ctx], CUE)
        b.step(4)
        d = b.voice_action_decision(connected=True, can_leave=False); want = "stay" if ctx == flip else "voice_move"
        if learn: b.reward(0.2 if d["action"] == want else -0.2, action=d["action"], trace=b.capture_learning_trace())
        b.step(4); return want == "stay", d["scores"]["stay"] - d["scores"]["voice_move"], d["action"] == want
    def test():
        order = [0, 1] * (n // 2); R.shuffle(order); rows = [trial(x, False) for x in order]
        p = np.array([v for w, v, _ in rows if w]); q = np.array([v for w, v, _ in rows if not w])
        return f"{(np.sign(p[:, None] - q[None]).mean() + 1) / 2:.2f} ({np.mean([o for *_, o in rows]):.0%})"
    b.step(100); out = [test()]
    for _ in range(train): trial(R.randrange(2), True)
    out.append(test()); b.step(idle); out.append(test())
    print(("KONTROLA " if GUIDED else "") + f"{variant} sieć {wseed} szum {seed} zamiana {flip} x{mult:g} siła {CUE:g} | przed {out[0]} | po nauce {out[1]} | po {idle} krokach {out[2]} | synaps {len(b._synaptic_delta_map)}", flush=True)
if __name__ == "__main__":
    try: main(sys.argv[1], *map(int, sys.argv[2:5]), *map(float, sys.argv[5:6]))
    finally:
        for o in DBS: o.close()
        os.chdir("/")
        for d in TMP: shutil.rmtree(d, ignore_errors=True)
