"""Lot Muchy w prostym świecie: prawdziwy connectome kontra przetasowany.

Uruchomienie: python symulacja/minecraft/lot.py real 0    (albo: shuf NUMER)
Przetasowanie zachowuje siły połączeń każdego neuronu i klasy neuronów, zmienia
tylko, kto jest z kim połączony. Odczyt i progi są w obu sieciach takie same.
"""
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "symulacja" / "connectome"), str(Path(__file__).parent)]
from tasowanie import shuffle

from mucha.brain import FlyBrain
from mucha.config import load_config
from mucha.connectome import Connectome
from mucha.fly_circuits import FlyCircuits
from mucha.fly_eyes import directions
from mucha.minecraft_senses import BODY, feel, see
from swiat import picture

DT = 0.2


def network(kind, seed):
    c = Connectome.load(ROOT / "data" / "connectome")
    view = directions(c)  # oko jest to samo, tasują się tylko połączenia
    if kind == "shuf":
        group = np.unique(np.asarray(c.neuron_meta["super_class"]).astype(str), return_inverse=True)[1]
        c.matrix = shuffle(c.matrix, seed, group)
    cfg = load_config(ROOT / "config.toml").brain
    cfg.backend, cfg.state_file = "cpu", Path(tempfile.gettempdir()) / "mucha-brak.npz"
    body = FlyCircuits(FlyBrain(c, cfg), seed, view)
    body.calibrate()
    return body


def bearing(pos, heading, other):
    dx, dy = other - pos
    return (math.degrees(math.atan2(dx, dy)) - heading + 180) % 360 - 180, math.hypot(dx, dy)


def look(body, objects, extra=None, **world):
    """Pełny zestaw zmysłów: obiekty, obraz całego świata, wiatr i czucie własnego ciała."""
    body_state = {"air": world.get("height", 2.0) > 0.5, "speed": world.get("forward", 0.0),
                  "spin": world.get("yaw", 0.0), "light": 2 / 3}
    inputs = {**see(objects), **feel(body_state), **(extra or {})}
    if "sugar" in inputs or "bitter" in inputs:
        inputs["mouth"] = (BODY, BODY)
    return body.tick(inputs, picture(objects=objects, **world))


def quiet(body, n=25):
    for _ in range(n):
        look(body, [])


def course(body, spin, seconds=4):
    """Coś obraca Muchę. Czy neurony skręcają w przeciwną stronę?"""
    quiet(body)
    turns = [look(body, [], yaw=spin).turn for _ in range(int(seconds / DT))]
    return -np.sign(spin) * float(np.mean(turns[3:]))


def pursuit(body, angle, seconds=16):
    """Stojący gracz 10 kratek dalej, pod danym kątem. Czy skręci i podleci?"""
    quiet(body)
    pos, heading, before = np.zeros(2), 0.0, None
    target = 10 * np.array([math.sin(math.radians(angle)), math.cos(math.radians(angle))])
    best, turned, rate, v = 10.0, None, 0.0, 0.0
    for k in range(int(seconds / DT)):
        az, d = bearing(pos, heading, target)
        closing = 0.0 if before is None else (before - d) / DT
        before = d
        m = look(body, [dict(azimuth=az, distance=d, closing=closing, size=1.8, kind="player")],
                 forward=v, yaw=rate)
        if k == 7:
            turned = heading
        rate = m.turn * 180 + (m.escape * 400 if m.escape else 0)
        heading += rate * DT
        v = 4.0 * m.speed + (4 if m.escape else 0)
        pos = pos + v * DT * np.array([math.sin(math.radians(heading)), math.cos(math.radians(heading))])
        best = min(best, d)
    return turned * np.sign(angle) if angle else 0.0, best


def attack(body, angle, speed):
    """Gracz biegnie (5.6) albo skrada się (1.3) prosto na siedzącą Muchę."""
    quiet(body)
    d, before = 12.0, 12.0
    while d > 0.8:
        m = look(body, [dict(azimuth=angle, distance=d, closing=(before - d) / DT, size=1.8, kind="player")],
                 height=0.3)
        if m.escape:
            return True, d, m.escape * angle < 0
        before, d = d, d - speed * DT
    return False, 0.0, False


def taste(body, kind):
    quiet(body)
    for k in range(25):
        if look(body, [], {x: (0.4, 0.4) for x in kind}, height=0.3).feed:
            return (k + 1) * DT
    return None


def main():
    kind, seed = sys.argv[1], int(sys.argv[2])
    body = network(kind, seed)
    out = {"siec": kind, "nr": seed}
    p = [pursuit(body, a) for a in (-90, -45, 45, 90) * 3]
    out["skret_dobry"] = round(float(np.mean([t > 5 for t, _ in p])), 2)
    out["podleciala_<4"] = round(float(np.mean([b < 4 for _, b in p])), 2)
    for name, v in (("bieg", 5.6), ("skradanie", 1.3)):
        r = [attack(body, a, v) for a in (-60, -20, 20, 60) * 2]
        out[f"ucieka_{name}"] = round(float(np.mean([x[0] for x in r])), 2)
        if any(x[0] for x in r):
            out[f"{name}_dystans"] = round(float(np.mean([x[1] for x in r if x[0]])), 1)
            out[f"{name}_dobra_strona"] = round(float(np.mean([x[2] for x in r if x[0]])), 2)
    for name, k in (("cukier", ["sugar"]), ("gorycz", ["bitter"]), ("nic", [])):
        r = [taste(body, k) for _ in range(5)]
        out[f"je_{name}"] = round(float(np.mean([x is not None for x in r])), 2)
    k = [course(body, spin) for spin in (-90, 90) * 3]
    out["trzyma_kurs"] = round(float(np.mean([x > 0.05 for x in k])), 2)
    out["trzyma_kurs_skret"] = round(float(np.mean(k)), 2)
    m = [look(body, []) for _ in range(300)]
    out["falszywa_ucieczka/min"] = sum(bool(x.escape) for x in m)
    landed = []
    for _ in range(6):
        quiet(body)
        landed.append(any(look(body, [], {"surface": (0.4, 0.4)}, height=0.6, sink=2.0).land for _ in range(10)))
    out["laduje_od_powierzchni"] = round(float(np.mean(landed)), 2)
    out["start/min"] = sum(x.takeoff for x in m)
    out["laduje_samo/min"] = sum(x.land for x in m)
    print(json.dumps(out, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
