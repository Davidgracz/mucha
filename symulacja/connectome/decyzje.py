"""python decyzje.py WARIANT SIEĆ : wejście na VC przy rosnącej chęci towarzystwa i wybór kanału.
MUCHA_CODE wskazuje kod do sprawdzenia (bez niej: kod z kopii)."""
from lib import *
def main(variant, wseed, n=60):
    c, g = make(variant, wseed, 0); b = c.brain; out = []
    b.step(40); base = [getattr(b, k).copy() for k in ("state", "eligibility")]
    def reset(i):
        np.random.seed(i); b.state[:], b.eligibility[:] = base; b.step(1 + i % 7)
    for level in (0.0, 0.25, 0.5, 1.0):
        k = tie = 0
        for i in range(n):
            reset(i)
            b.inject_voice_decision_context(1, None, connected=False, dwell_progress=0, overstay_level=0, human_count=0, alternatives=8, outside_seconds=60 + 300 * level, available_humans=2, social_drive_level=level, social_drive_magnitude=float(c.cfg.voice.social_drive_max_magnitude))
            b.step(4); d = b.voice_action_decision(connected=False); k += d["action"] == "voice_join"; tie += d["scores"]["stay"] == d["scores"]["voice_join"]
        out.append(f"{level}: {k}/{n}" + (f" (remisy {tie})" if tie else ""))
    print(f"{variant} {wseed} wejście wg chęci towarzystwa:", ", ".join(out))
    if hasattr(b, "choose_option"):
        keys = [f"voice-affinity:1:{ch.id}" for ch in g.voice_channels]
        for cue in (0.0, 0.2, 0.4, 0.8):
            hit = none = 0
            for i in range(n):
                reset(i); t = keys[i % len(keys)]
                r, _ = b.choose_option({q: cue if q == t else 0.0 for q in keys}); hit += r == t; none += r is None
            print(f"{variant} {wseed} bodziec {cue}: wskazany kanał {hit}/{n} (przypadek {n / len(keys):.0f}), brak decyzji {none}")
if __name__ == "__main__":
    try: main(sys.argv[1], int(sys.argv[2]))
    finally:
        for o in DBS: o.close()
        os.chdir("/")
        for d in TMP: shutil.rmtree(d, ignore_errors=True)
