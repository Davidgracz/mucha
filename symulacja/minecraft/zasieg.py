"""Jaka część mózgu reaguje na zwykłą scenę w grze: dawne zmysły, pełne i z czuciem ciała.

Uruchomienie: python symulacja/minecraft/zasieg.py [siła połączeń, domyślnie z fly_circuits]
Ten sam stan i ten sam szum, raz z bodźcem, raz bez. Neuron reaguje, gdy różnica
przekracza pół odchylenia jego zwykłego falowania.
"""
from lot import *
from mucha.fly_circuits import COUPLING
from mucha.minecraft_senses import blood_sugar, feel, smell_and_hear

TRIALS, REST, TICKS = 8, 60, 10


def cells(body, inputs):
    return [(body.senses[k][i], np.float32(min(0.5, v))) for k, s in inputs.items()
            for i, v in enumerate(s) if v > 0]


def main():
    coupling = float(sys.argv[1]) if len(sys.argv) > 1 else COUPLING
    print("siła połączeń", coupling)
    body = network("real", 0)
    brain, kind = body.brain, np.asarray(body.brain.c.neuron_meta["super_class"]).astype(str)
    leak, gain, noise = (np.float32(x) for x in (brain.cfg.leak, coupling * brain.cfg.propagation_gain, brain.cfg.noise))

    def step(x, rng, stimuli=()):
        x = x.copy()
        for where, value in stimuli:
            x[where] += value if np.ndim(value) == 0 else value[:, None]
        return np.tanh(leak * x + gain * (body.matrix @ x) + noise * rng.standard_normal(x.shape, dtype=np.float32))

    rng = np.random.default_rng(0)
    x = np.zeros((len(kind), TRIALS), np.float32)
    for _ in range(REST):
        x = step(x, rng)
    total = square = 0.0
    for _ in range(REST):
        x = step(x, rng)
        total, square = total + x.mean(1), square + (x.astype(float) ** 2).mean(1)
    usual = np.sqrt(np.maximum(square / REST - (total / REST) ** 2, 0)) + 1e-4

    person = [dict(azimuth=30, distance=4, closing=2.0, size=1.8, kind="player")]
    world = dict(objects=person, forward=3.0, yaw=40.0)
    before = {k: v for k, v in see(person).items() if k != "small"}
    after = {**see(person), "daylight": (0.3, 0.3), "wind": (0.15, 0.15), "sound": (0.05, 0.1),
             **{k: (0.2, 0.3) for k in body.scent(7)}}
    own = {"air": True, "speed": 3.0, "spin": 40.0, "light": 1.0, "clock": 0.1}
    now = {**see(person), **feel(own), **smell_and_hear([dict(person[0], scent=body.scent(7))]), **blood_sugar(0.5)}
    image = body.eyes.stimuli(picture(**world))
    for name, stimuli in (("dawniej", cells(body, before)), ("obraz", image),
                          ("pełne", cells(body, after) + image),
                          ("z ciałem", cells(body, now) + image)):
        a = b = x
        one, two, difference = np.random.default_rng(5), np.random.default_rng(5), 0.0
        for k in range(TICKS):
            a, b = step(a, one, stimuli), step(b, two)
            if k >= TICKS // 2:
                difference = difference + (a - b).mean(1)
        on = np.abs(difference) / (TICKS - TICKS // 2) / usual > 0.5
        given = np.zeros(len(kind), bool)
        for where, value in stimuli:
            given[where] |= np.abs(value) > 0.02
        print(f"{name}: pobudzane wprost {given.sum()}, reaguje {on.sum()} z {len(kind)} ({100 * on.mean():.1f}%), "
              f"w tym tylko przez połączenia {(on & ~given).sum()}",
              {k: f"{100 * on[kind == k].mean():.0f}%" for k in ("optic", "visual_projection", "central", "ascending", "descending", "motor")})


if __name__ == "__main__":
    main()
