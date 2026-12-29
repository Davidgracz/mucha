"""Czy o szukaniu słodkiego decydują neurony głodu.

Uruchomienie: python symulacja/minecraft/glod.py real 3 [warunki]    (albo: shuf NUMER)
              python symulacja/minecraft/glod.py cykl 3 [bez_obu]
Dwóch graczy stoi po dwóch stronach, jeden trzyma cukier. Do którego podleci i czy zje?
Warunki odcinają kolejne części drogi od cukru we krwi do zachowania.
"cykl": 15 minut swobodnego lotu, w którym Mucha sama głodnieje i je.
"""
from collections import namedtuple

from lot import *
import mucha.fly_circuits as circuits
from mucha.minecraft_mind import FLYING_SECONDS, MEAL, SWEET_PULL
from mucha.minecraft_senses import STRONGEST, blood_sugar

TRIALS = 12
# cukier we krwi, wyłączone gruczoły, przecięte wyjścia zmysłów, stały apetyt, sztuczne pobudzenie
Case = namedtuple("Case", "energy off cut fixed push", defaults=((), (), None, None))
BOTH = ("ISN", "DILP")
CASES = {
    "cukier_0": Case(0.0), "cukier_25": Case(0.25), "cukier_50": Case(0.5),
    "cukier_75": Case(0.75), "cukier_100": Case(1.0),
    "glodna_bez_ISN": Case(0.0, off=("ISN",)),
    "glodna_bez_obu": Case(0.0, off=BOTH), "najedzona_bez_obu": Case(1.0, off=BOTH),
    "najedzona_wlaczone_ISN": Case(1.0, push="starved"),
    "glodna_wlaczone_DILP": Case(0.0, push="sated"),
    # Hormony zatrzymane: zostaje tylko to, co głód robi przez same połączenia.
    "glodna_staly_apetyt": Case(0.0, fixed=0.5), "najedzona_staly_apetyt": Case(1.0, fixed=0.5),
    "glodna_bez_wzroku": Case(0.0, cut=("object", "small")),
    "glodna_bez_smaku": Case(0.0, cut=("sugar",)),
    "glodna_bez_polaczen": Case(0.0, cut=("wszystko",)),
}


def person(pos, heading, where, before, pull):
    az, d = bearing(pos, heading, where)
    closing = 0.0 if before is None else (before - d) / DT
    return dict(azimuth=az, distance=d, closing=closing, size=1.8, kind="player", pull=pull), d


def move(pos, heading, m):
    rate = m.turn * 180 + m.escape * 400
    heading += rate * DT
    v = 4.0 * m.speed + (4 if m.escape else 0)
    way = np.array([math.sin(math.radians(heading)), math.cos(math.radians(heading))])
    return pos + v * DT * way, heading, v, rate


def choose(body, state, side):
    """1: do gracza z cukrem, -1: do drugiego, 0: do nikogo w 12 s."""
    for _ in range(8):
        look(body, [], state)
    pos, heading, v, rate, before = np.zeros(2), 0.0, 0.0, 0.0, [None, None]
    people = [8 * np.array([math.sin(math.radians(a)), math.cos(math.radians(a))]) for a in (45 * side, -45 * side)]
    for _ in range(int(12 / DT)):
        seen = []
        for k, where in enumerate(people):
            row, before[k] = person(pos, heading, where, before[k], 1.0 + (0 if k else SWEET_PULL * body.appetite))
            seen.append(row)
        pos, heading, v, rate = move(pos, heading, look(body, seen, state, forward=v, yaw=rate))
        if min(before) < 3:
            return 1 if before[0] < before[1] else -1
    return 0


def eats(body, state):
    for _ in range(25):
        look(body, [], state)
    for _ in range(30):
        sugar = STRONGEST * body.appetite
        if look(body, [], {**state, "sugar": (sugar, sugar)}, height=0.3).feed:
            return True
    return False


def silence(body, names):
    """Wyłącza neurony: zerowa aktywność, więc nie dają hormonu ani sygnału w połączeniach."""
    cells, step = np.concatenate([body._glands[k] for k in names]), FlyCircuits._step

    def silent(inputs, picture=()):
        step(body, inputs, picture)
        body.state[cells] = 0.0

    body._step = silent


def cut(body, names):
    """Matryca bez połączeń wychodzących z podanych zmysłów."""
    keep = np.ones(body.matrix.shape[0], np.float32)
    if "wszystko" in names:
        keep[:] = 0
    else:
        keep[np.concatenate([x for k in names for x in body.senses[k]])] = 0
    matrix = body.matrix.copy()
    matrix.data = matrix.data * keep[matrix.indices]  # wiersz odbiera, kolumna nadaje
    return matrix


def test(body, case):
    state, whole, seconds = blood_sugar(case.energy), body.matrix, circuits.HORMONE_SECONDS
    if case.push:
        state[case.push] = (STRONGEST, STRONGEST)
    if case.off:
        silence(body, case.off)
    if case.cut:
        body.matrix = cut(body, case.cut)
    if case.fixed is not None:
        circuits.HORMONE_SECONDS, body.appetite = 1e12, case.fixed
    for _ in range(100):
        look(body, [], state)
    levels, appetite = look(body, [], state).levels, body.appetite
    won = [choose(body, state, 1 if k % 2 else -1) for k in range(TRIALS)]
    fed = sum(eats(body, state) for _ in range(6))
    body.__dict__.pop("_step", None)
    body.matrix, circuits.HORMONE_SECONDS = whole, seconds
    return dict(ISN=round(levels["ISN"], 2), DILP=round(levels["DILP"], 2), apetyt=round(appetite, 2),
                do_cukru=won.count(1), do_drugiego=won.count(-1), nigdzie=won.count(0), je=fed)


def cycle(body, minutes=15):
    """Dwie osoby stoją 12 kratek od siebie, jedna podaje cukier każdemu, kto podleci."""
    people = [np.array([-6.0, 0.0]), np.array([6.0, 0.0])]
    pos, heading, v, rate, before = np.array([0.0, 8.0]), 180.0, 0.0, 0.0, [None, None]
    energy, meals, near, rest = 0.0, [], {k: [0, 0, 0] for k in ("glodna", "srodek", "najedzona")}, 0
    for k in range(int(minutes * 60 / DT)):
        energy = max(0.0, energy - DT / FLYING_SECONDS)
        seen = []
        for i, where in enumerate(people):
            row, before[i] = person(pos, heading, where, before[i], 1.0 + (0 if i else SWEET_PULL * body.appetite))
            seen.append(row)
        extra = blood_sugar(energy)
        if before[0] < 2.5:
            extra["sugar"] = (STRONGEST * body.appetite,) * 2
        m = look(body, seen, extra, forward=v, yaw=rate)
        if m.feed and before[0] < 2.5 and k > rest:
            meals.append((round(k * DT), round(energy, 2)))
            energy, rest = min(1.0, energy + MEAL), k + int(3 / DT)  # posiłek trwa 3 s
        pos, heading, v, rate = move(pos, heading, m)
        if math.hypot(*pos) > 16:  # tak jak w grze: za daleko, więc zawraca
            heading = math.degrees(math.atan2(-pos[0], -pos[1]))
        row = near["glodna" if energy < 0.35 else "srodek" if energy < 0.7 else "najedzona"]
        row[0] += 1
        row[1] += before[0] < 4
        row[2] += before[1] < 4
    return dict(posilki=len(meals), cukier_przy_posilku=[e for _, e in meals], czas=[t for t, _ in meals],
                **{k: dict(czas=round(n * DT), przy_cukrze=round(a / max(1, n), 2), przy_drugim=round(b / max(1, n), 2))
                   for k, (n, a, b) in near.items()})


def main():
    kind, seed, wanted = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    body = network("real" if kind == "cykl" else kind, seed)
    if kind == "cykl":
        if wanted:
            silence(body, BOTH)
        print(json.dumps({"siec": "cykl", "nr": seed, "wylaczone": wanted, **cycle(body)}), flush=True)
        return
    for name in wanted or CASES:
        print(json.dumps({"siec": kind, "nr": seed, "warunek": name, **test(body, CASES[name])}), flush=True)


if __name__ == "__main__":
    main()
