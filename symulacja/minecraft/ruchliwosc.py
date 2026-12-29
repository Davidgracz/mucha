"""Czy głodna Mucha jest ruchliwsza i czy robią to neurony oktopaminowe.

python symulacja/minecraft/ruchliwosc.py real|shuf ZIARNO WARUNEK...
Warunki: glodna, polowa, najedzona, glodna_bez_oa (oktopamina nie działa),
najedzona_oa (OA-* pobudzone sztucznie); z dopiskiem +gracz obok stoi gracz.
Dopisek @2.0 zmienia siłę pobudzenia (WAKE). ZIARNO 67:3 to sieć 67 z innym szumem
po pomiarze spoczynku, czyli powtórka na tej samej sieci.
Półtorej minuty swobodnego lotu na warunek, bez niczego słodkiego.
"""
import sys

ARGS, sys.argv = sys.argv[1:], sys.argv[:1]
from lot import *
import mucha.fly_circuits as circuits
from mucha.minecraft_senses import ahead, blood_sugar

ENERGY = {"glodna": 0.0, "polowa": 0.5, "najedzona": 1.0, "glodna_bez_oa": 0.0, "najedzona_oa": 1.0}
WAKE = circuits.WAKE


def life(body, state, player, seconds=90):
    pos, heading, height, v, rate, was = np.zeros(2), 0.0, 2.0, 0.0, 0.0, None
    person, landing, rows, way = np.array([0.0, 7.0]), False, [], 0.0
    for _ in range(int(seconds / DT)):
        seen = []
        if player:
            az, d = bearing(pos, heading, person)
            d = max(0.3, math.hypot(d - 0.3, max(0.0, height - 1.8)))
            seen = [dict(azimuth=az, distance=d, closing=0.0 if was is None else (was - d) / DT,
                         size=1.8, kind="player", rise=1.6 - height)]
            was = d
        m = look(body, seen, dict(state), height=max(0.2, height), forward=v, yaw=rate,
                 sink=4.0 if landing and height else 0.0)
        rate = m.turn * 180 + m.escape * 400
        if (height == 0.0 or landing) and not m.takeoff:
            v, landing, height = 0.0, True, max(0.0, height - 4 * DT)
        elif m.land and not m.escape:
            v, landing = 0.0, True
        else:
            landing, v = False, 8.0 if m.escape else 1 + 3 * m.speed
            clear, rise = ahead(seen)
            chase = max(m.levels["pursuit:left"], m.levels["pursuit:right"]) / circuits.TAKEOFF_Z
            aim = 0.0 if m.escape else clear * max(0.0, min(1.0, chase))
            higher = 2.0 + 2.0 * m.lift + (1.5 if m.escape else 0.0) - height
            higher += aim * (rise - higher)
            height = max(0.0, height + max(-2.4, min(3.0, 2.0 * higher)) * DT)
        heading += rate * DT
        way += v * DT
        pos = pos + v * DT * np.array([math.sin(math.radians(heading)), math.cos(math.radians(heading))])
        if math.hypot(*pos) > 16:
            heading = math.degrees(math.atan2(-pos[0], -pos[1]))
        rows.append((height == 0.0, m.speed, bool(m.escape)))
    sits, speed, flees = np.array(rows, float).mean(0)
    return dict(siedzi=round(float(sits), 2), predkosc=round(float(speed), 2),
                m_na_min=round(way / seconds * 60), ucieka=round(float(flees), 3))


number, _, again = ARGS[1].partition(":")
body = network(ARGS[0], int(number))
if again:
    body.rng = np.random.default_rng([int(number), int(again)])
for name in ARGS[2:]:
    case, _, wake = name.partition("@")
    case, _, player = case.partition("+")
    state = blood_sugar(ENERGY[case])
    if case == "najedzona_oa":
        state["wake"] = blood_sugar(0.0)["wake"]
    circuits.WAKE = 0.0 if case == "glodna_bez_oa" else float(wake or WAKE)
    for _ in range(200):
        look(body, [], state)
    print(json.dumps({"siec": ARGS[0], "nr": ARGS[1], "warunek": name, **life(body, state, bool(player)),
                      "apetyt": round(body.appetite, 2), "pobudzenie": round(body.arousal, 2)}, ensure_ascii=False), flush=True)
