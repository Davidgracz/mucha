"""Jak często sieć ucieka po jednym ciosie gracza stojącego 2,7 kratki dalej.

Uruchomienie: python symulacja/minecraft/cios.py real 11 sam|obraz|pelna    (albo: shuf NUMER ...)
"sam": tylko cios, wiatr i głód, "obraz": także obraz świata, "pelna": także gracz, jego woń i kroki.
"""
from lot import *
from mucha.minecraft_senses import blood_sugar, feel, smell_and_hear

TRIALS = 8
HIT, END = 18, 24  # numer spojrzenia z ciosem i koniec próby


def hits(body, angle, player, image):
    fled = right_way = 0
    peaks, scent = [], body.scent(7)
    for _ in range(TRIALS):
        levels, escape = [], 0.0
        for k in range(END):
            objects = [dict(azimuth=angle, distance=2.7, closing=0.0 if k < HIT + 2 else -2.8, size=1.8,
                            kind="player", pull=2.0, scent=scent)] if player else []
            vision = dict(air=True, light=1.0, speed=3.0, warmth=0.8)
            if k == HIT:
                vision["hurt"] = angle
            inputs = see(objects)
            for extra in (feel(vision), smell_and_hear(objects)):
                for key, sides in extra.items():
                    inputs[key] = tuple(max(a, b) for a, b in zip(inputs.get(key, (0.0, 0.0)), sides))
            inputs.update(blood_sugar(0.0))
            m = body.tick(inputs, picture(objects=objects, forward=3.0) if image else None)
            if k >= HIT:
                levels.append(max(m.levels["escape:left"], m.levels["escape:right"]))
                escape = escape or m.escape
        peaks.append(max(levels))
        fled += bool(escape)
        right_way += bool(escape) and (escape * angle < 0 or abs(angle) > 150)
    return dict(ucieka=fled, dobra_strona=right_way, z=TRIALS, szczyt=round(float(np.mean(peaks)), 1))


def main():
    kind, seed, scene = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    body = network(kind, seed)
    for angle in (90.0, 149.0, 180.0):
        row = hits(body, angle, scene == "pelna", scene != "sam")
        print(json.dumps({"siec": kind, "nr": seed, "scena": scene, "kat": angle, **row}), flush=True)


if __name__ == "__main__":
    main()
