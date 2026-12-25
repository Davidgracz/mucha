"""python gpu.py cpu|cuda : szybkość i zgodność obliczeń. Zapisuje wynik do MC_OUT/gpu_<backend>.npz"""
import json
from lib import *
import lib
BACK = sys.argv[1]; OUT = pathlib.Path(os.environ["MC_OUT"]); P = real_time.perf_counter
_init = BR.ComputeBackend.__init__
BR.ComputeBackend.__init__ = lambda s, requested="auto", device=0: _init(s, BACK, device)
def ms(fn, n, warm=3):
    for _ in range(warm): fn()
    sync(); v = []
    for _ in range(n): t = P(); fn(); sync(); v.append(1000 * (P() - t))
    return round(float(np.median(v)), 2), round(float(np.percentile(v, 95)), 2)
def main():
    global sync
    c, g = make("real", 0, 0, nch=12); b = c.brain; gpu = b.compute.is_gpu; sync = (lambda: b.compute.cp.cuda.Stream.null.synchronize()) if gpu else (lambda: None)
    assert gpu == (BACK == "cuda"), "zły backend"; print(BACK, b.device_name)
    if gpu: b.compute.cp.random.seed(0)
    # 1. Zgodność: bez szumu i rozrzutu te same bodźce muszą dać ten sam stan
    n0, u0 = b.compute.random_normal, b.compute.random_uniform
    b.compute.random_normal = lambda m, s, size: b.compute.zeros(size)
    b.compute.random_uniform = lambda lo, hi, size: b.compute.zeros(size) + np.float32((lo + hi) / 2)
    states = []; picks = []; keys = [f"voice-affinity:1:{ch.id}" for ch in g.voice_channels]
    rows = [(w, float(20 - i)) for i, w in enumerate("nie tak ma jest co mucha to kot dobrze dzisiaj voice gramy".split())]
    for i in range(40):
        b.inject_text("hej co tam u ciebie", 22, i % 2 == 0); b.step(3)
        picks.append(b.choose_option({k: 0.4 * ((i + j) % 5) / 4 for j, k in enumerate(keys)})[0]); picks.append(b.choose_token(rows))
        b.reward(0.05 if i % 3 else -0.05, "speak", b.capture_learning_trace()); picks.append(b.voice_action_decision(connected=bool(i % 2))["action"])
        states.append(np.array(b.compute.to_cpu(b.state)))
    b.compute.random_normal, b.compute.random_uniform = n0, u0
    np.savez(OUT / f"gpu_{BACK}.npz", states=np.stack(states), picks=np.array(picks, dtype=str))
    # 2. Szybkość (mediana, 95 percentyl w ms)
    L = c.language; tr = b.capture_learning_trace()
    say = lambda: L.generate(context="co robisz mucha dzisiaj", arousal=.5, brain_word_score=b.language_word_score, brain_word_feedback=c._brain_word_feedback, chooser=c._choose_token)
    words = []
    def timed(): words.append(len((say()[0] or "").split()))
    T = {"1 krok": ms(lambda: b.step(1), 150), "100 kroków": ms(lambda: b.step(100), 8), "wybór kanału": ms(lambda: b.choose_option(dict.fromkeys(keys, .4)), 40),
         "decyzja VC": ms(lambda: b.voice_action_decision(connected=True), 40), "wybór słowa": ms(lambda: b.choose_token(rows), 40), "nagroda": ms(lambda: b.reward(.05, "speak", tr), 10), "zdanie": ms(timed, 30)}
    T["zdanie na słowo"] = round(T["zdanie"][0] / max(1, float(np.median(words))), 1); print(json.dumps(T, ensure_ascii=False))
    n = m = 0
    for i in range(200): b.step(6); s = b.action_scores(); n += s["speak"]; m += s["stay"]
    print("średnio z szumem: speak", round(n / 200, 3), "stay", round(m / 200, 3))
try: main()
finally:
    for o in DBS: o.close()
    os.chdir("/")
    for d in TMP: shutil.rmtree(d, ignore_errors=True)
