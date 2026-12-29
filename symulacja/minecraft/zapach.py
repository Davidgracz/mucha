"""Czy zapach słodkiego z otoczenia prowadzi Muchę do celu?

Uruchomienie: python symulacja/minecraft/zapach.py skret real 3     (albo: shuf NUMER)
              python symulacja/minecraft/zapach.py szukanie real 3 [warunki]
"skret": czy różnica zapachu między czułkami skręca lot.
"szukanie": słodkie leży 6 kratek dalej, a Mucha lata swobodnie. Czy go dotknie i zje?
"""
from lot import *
from mucha.fly_circuits import TAKEOFF_Z
from mucha.minecraft_mind import SWEET_PULL, TASTE_SECONDS
from mucha.minecraft_senses import STRONGEST, ahead, blood_sugar

TRIALS, SECONDS, START, TOUCH, REACH, SMELL = 8, 40, 6.0, 1.0, 2.5, 8.0
# cukier we krwi, rozmiar, widzi, czuje zapach, lot także w dół, obok stoi gracz
CASES = {
    "nic": (0.0, 0.25, False, False, True), "zapach": (0.0, 0.25, False, True, True),
    "poziomo": (0.0, 0.25, True, True, False), "z_graczem": (0.0, 0.25, True, True, True, True),
    "z_graczem_najedzona": (1.0, 0.25, True, True, True, True), "z_graczem_krzak": (0.0, 1.0, True, True, True, True),
    "z_graczem_nic": (0.0, 0.25, False, False, True, True),
    "bez_zapachu": (0.0, 0.25, True, False, True),
    "cukier": (0.0, 0.25, True, True, True), "cukier_polowa": (0.5, 0.25, True, True, True),
    "cukier_najedzona": (1.0, 0.25, True, True, True),
    "krzak": (0.0, 1.0, True, True, True), "krzak_najedzona": (1.0, 1.0, True, True, True),
}

LOOKS = 40


def turn(body, state, sides, name="smell"):
    """Średni skręt i neurony ruchu przy stałym zapachu (lewa, prawa)."""
    rows = []
    for _ in range(10):
        look(body, [], state, forward=2.0)
    for k in range(LOOKS):
        m = look(body, [], {**state, name: sides} if name else state, forward=2.0)
        if k >= 5:
            rows.append((m.turn, m.speed, m.levels["pursuit:right"] - m.levels["pursuit:left"],
                         m.levels["steer:right"] - m.levels["steer:left"], bool(m.escape), m.takeoff))
    return np.mean(np.array(rows, float), 0)


def search(body, state, size, sees, smells, dives, side, player=False):
    """Ciało porusza się tak jak w FlyBody: lot na 2 kratkach, lądowanie i start z sieci."""
    for _ in range(10):
        look(body, [], state)
    pos, heading, height, v, rate, before = np.zeros(2), 0.0, 2.0, 0.0, 0.0, None
    angle = math.radians(60 * side)
    food = START * np.array([math.sin(angle), math.cos(angle)])
    person, was = -8 * np.array([math.sin(angle), math.cos(angle)]), None  # gracz po drugiej stronie
    landing, touched, touching, tasting = False, None, 0, 0
    for k in range(int(SECONDS / DT)):
        az, flat = bearing(pos, heading, food)
        d = math.hypot(flat, height - size / 2)
        closing, before = 0.0 if before is None else (before - d) / DT, d
        seen = [dict(azimuth=az, distance=d, closing=closing, size=size, kind="food", rise=size / 2 - height,
                     pull=(1.0 + SWEET_PULL) * body.appetite, fear=0.0)] if sees else []
        if player:
            side_az, away = bearing(pos, heading, person)
            away = max(0.3, math.hypot(away - 0.3, max(0.0, height - 1.8)))
            seen.append(dict(azimuth=side_az, distance=away, closing=0.0 if was is None else (was - away) / DT,
                             size=1.8, kind="player", rise=1.6 - height))
            was = away
        extra = dict(state)
        if smells:
            extra["smell"] = (STRONGEST * body.appetite * max(0.0, 1.0 - d / SMELL),) * 2
        if d < TOUCH:
            touched, touching = touched or round(k * DT, 1), touching + 1
            tasting = k + int(TASTE_SECONDS / DT)  # jak przy karmieniu z ręki: smak zostaje na języku
        if k < tasting:
            extra["sugar"] = (STRONGEST * body.appetite,) * 2
        m = look(body, seen, extra, height=max(0.2, height), forward=v, yaw=rate, sink=4.0 if landing and height else 0.0)
        if m.feed and k < tasting and d < REACH:
            return touched, round(k * DT, 1), touching
        rate = m.turn * 180 + m.escape * 400
        ground = height == 0.0
        if (ground or landing) and not m.takeoff:
            v, landing = 0.0, True
            height = max(0.0, height - 4.0 * DT)
        elif m.land and not m.escape and not ground:
            v, landing = 0.0, True
        else:
            landing, v = False, 8.0 if m.escape else 1.0 + 3.0 * m.speed
            # Neurony pościgu mówią, że leci do tego, co ma przed sobą: także w dół albo w górę.
            clear, rise = ahead(seen)
            chase = max(m.levels["pursuit:left"], m.levels["pursuit:right"]) / TAKEOFF_Z
            aim = clear * max(0.0, min(1.0, chase)) if dives and not m.escape else 0.0
            higher = 2.0 + 2.0 * m.lift + (1.5 if m.escape else 0.0) - height
            higher += aim * (rise - higher)
            height = max(0.0, height + max(-2.4, min(3.0, 2.0 * higher)) * DT)
        heading += rate * DT
        pos = pos + v * DT * np.array([math.sin(math.radians(heading)), math.cos(math.radians(heading))])
        if math.hypot(*pos) > 16:
            heading = math.degrees(math.atan2(-pos[0], -pos[1]))
    return touched, None, touching


def find(kind, seed, names):
    body = network(kind, seed)
    for name in names or CASES:
        energy, *scene = CASES[name]
        scene, player = scene[:4], len(scene) > 4
        state = blood_sugar(energy)
        for _ in range(100):
            look(body, [], state)
        got = [search(body, state, *scene, 1 if k % 2 else -1, player) for k in range(TRIALS)]
        print(json.dumps({"siec": kind, "nr": seed, "warunek": name, "apetyt": round(body.appetite, 2),
                          "dotknela": sum(x[0] is not None for x in got), "zjadla": sum(x[1] is not None for x in got),
                          "z": TRIALS, "po_s": [x[0] for x in got], "spojrzen_przy": [x[2] for x in got]}), flush=True)


def main():
    kind, seed = sys.argv[2], int(sys.argv[3])
    if sys.argv[1] == "szukanie":
        find(kind, seed, sys.argv[4:])
        return
    body = network(kind, seed)
    state = blood_sugar(0.0)
    for _ in range(60):
        look(body, [], state)
    for name, sides in (("brak", (0.0, 0.0)), ("lewa_30", (0.4, 0.22)), ("prawa_30", (0.22, 0.4)),
                        ("lewa", (0.4, 0.0)), ("prawa", (0.0, 0.4)), ("obie", (0.4, 0.4))):
        got = np.array([turn(body, state, sides) for _ in range(6)])
        print(json.dumps({"siec": kind, "nr": seed, "zapach": name, **{
            k: round(float(v), 3) for k, v in zip(("skret", "predkosc", "poscig", "ster", "ucieczka", "start"), got.mean(0))},
            "blad_skretu": round(float(got[:, 0].std() / 6 ** 0.5), 3)}), flush=True)


if __name__ == "__main__":
    main()
