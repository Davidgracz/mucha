"""Tryb neuronów: czy prawdziwe obwody muchy prowadzą od zmysłu do ruchu."""
import asyncio
import base64
import json
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "symulacja" / "minecraft")]

import numpy as np

from mucha.brain import FlyBrain
from mucha.config import load_config
from mucha.connectome import Connectome
from mucha.fly_circuits import FlyCircuits
from mucha.fly_eyes import Image
from mucha.minecraft_mind import MinecraftMind
from mucha.minecraft_senses import blood_sugar, feel, see, smell_and_hear
from swiat import picture

ALA = "0b0f3a52-7d7e-4a51-9d0c-000000000001"


def geometry():
    def player(azimuth, distance=8.0, closing=0.0, **more):
        return see([dict(azimuth=azimuth, distance=distance, closing=closing, size=1.8, **more)])

    left, right = player(-60)["object"]
    assert left > 0 and right == 0 and player(60)["object"] == (0.0, left)
    assert player(0)["object"][0] == player(0)["object"][1] > 0
    assert player(180)["object"] == (0.0, 0.0), "widzi za plecami"
    assert player(0)["loom"] == (0.0, 0.0) and player(0, closing=-5.0)["loom"] == (0.0, 0.0)
    assert sum(player(0, 3.0, 5.6)["loom"]) > sum(player(0, 3.0, 1.3)["loom"]) > 0
    assert player(0, pull=0.0)["object"] == (0.0, 0.0)
    assert player(0)["small"] == (0.0, 0.0) and player(0, distance=25.0)["small"][0] > 0
    assert set(see([]).values()) == {(0.0, 0.0)}
    assert set(feel({})) == {"daylight"}, "bez danych nie czuje pogody"
    snow, desert = feel({"warmth": -0.5}), feel({"warmth": 2.0, "dry": True})
    assert snow["cold"][0] > 0 and "heat" not in snow and desert["heat"][0] > 0 and desert["dry"][0] > 0
    assert feel({"speed": 4.0})["wind"][0] > feel({"speed": 1.0})["wind"][0] > 0
    steps = smell_and_hear([dict(azimuth=90.0, distance=3.0, closing=4.0, scent=["ORN_DL5"])])
    assert steps["sound"][1] > steps["sound"][0] > 0 and steps["ORN_DL5"][1] > steps["ORN_DL5"][0] > 0
    assert smell_and_hear([dict(azimuth=0.0, distance=30.0, closing=4.0, scent=["ORN_DL5"])]) == {}
    hurt = feel({"hurt": -90.0})
    assert hurt["loom"][0] > hurt["loom"][1] and "touch" in hurt and "antenna" in hurt
    sits, flies, spins = feel({"air": False}), feel({"air": True}), feel({"air": True, "spin": -180.0})
    assert sits["legs"][0] > 0 and not {"wing", "haltere"} & set(sits)
    assert flies["wing"][0] > 0 and "legs" not in flies and spins["haltere"][0] > flies["haltere"][0] > 0
    dawn, dusk = feel({"clock": 0.0}), feel({"clock": 0.5})
    assert dawn["morning"][0] > 0 and "evening" not in dawn
    assert dusk["evening"][0] > 0 and "morning" not in dusk
    near = dict(azimuth=0.0, distance=1.0, closing=0.0)
    assert smell_and_hear([{**near, "kind": "player"}])["breath"][0] > 0
    assert "breath" not in smell_and_hear([{**near, "kind": "monster"}])
    assert "breath" not in smell_and_hear([{**near, "kind": "player", "distance": 4.0}])
    assert "surface" in feel({"air": True, "surface": {"distance": 1.0, "closing": 3.0}})
    assert "surface" not in feel({"air": False, "surface": {"distance": 1.0, "closing": 3.0}})


def eyes(body):
    for bad in (None, 5, "???", base64.b64encode(b"za krotkie").decode()):
        assert Image.decode(bad) is None
    raw = np.zeros((3, 9, 24), np.int8)
    raw[0], raw[1, 4, 6], raw[2, 0, 0] = 127, -45, 10
    image = Image.decode(base64.b64encode(raw.tobytes()).decode())
    assert image.right[4, 6] == -90 and image.up[0, 0] == 20 and abs(image.light[0, 0] - 0.5) < 0.01

    # Obrót w prawo przesuwa świat w lewo: w lewym oku w tył (T4a), w prawym w przód (T4b).
    seen = dict(zip(("light", *"abcd"), body.eyes.stimuli(picture(yaw=90.0))))
    left, right = ~body.eyes._right_eye["a"], body.eyes._right_eye["b"]
    assert seen["a"][1][left].mean() > 0.1 and seen["a"][1][~left].max() == 0
    assert seen["b"][1][right].mean() > 0.1 and seen["b"][1][~right].max() == 0

    # Dalej prowadzi już tylko sieć: neurony kursu skręcają przeciwnie do obrotu.
    for spin in (90.0, -90.0):
        for _ in range(25):
            body.tick({}, picture())
        moves = [body.tick({}, picture(yaw=spin)) for _ in range(15)][5:]
        course = np.mean([m.levels["course:right"] - m.levels["course:left"] for m in moves])
        print("obrót %+.0f: neurony kursu %+.1f" % (spin, course))
        assert course * spin < 0 and abs(course) > 1.5
    who = body.scent(7)
    assert who == body.scent(7) != body.scent(8) and len(set(who)) == 6
    assert set(body.tick({x: (0.3, 0.3) for x in who}).levels)


def circuits(body):
    def run(inputs, ticks):
        for _ in range(25):
            body.tick({})
        return [body.tick(inputs) for _ in range(ticks)]

    danger, safe = (0.5, 0.0), (0.0, 0.5)
    for _ in range(3):
        assert any(m.escape > 0 for m in run({"loom": danger}, 6)), "nie ucieka w prawo"
        assert any(m.escape < 0 for m in run({"loom": safe}, 6)), "nie ucieka w lewo"
        assert any(m.land for m in run({"surface": (0.4, 0.4)}, 8)), "nie ląduje"
    left = np.mean([m.turn for _ in range(4) for m in run({"object": danger}, 10)[4:]])
    right = np.mean([m.turn for _ in range(4) for m in run({"object": safe}, 10)[4:]])
    print("skręt: obiekt z lewej %.2f, z prawej %.2f" % (left, right))
    assert left < -0.2 and right > 0.2
    sugar = sum(any(m.feed for m in run({"sugar": (0.5, 0.5)}, 30)) for _ in range(6))
    bitter = sum(any(m.feed for m in run({"bitter": (0.5, 0.5)}, 30)) for _ in range(6))
    print("ssawka: cukier", sugar, "z 6, gorycz", bitter, "z 6")
    assert sugar >= 4 and bitter == 0
    calm = [body.tick({}) for _ in range(150)]
    assert not any(m.escape for m in calm), "ucieka bez powodu"
    values, strength = body.trace()[0], body.trace()[1]
    assert len(set(values.tolist())) == 4096 and strength[0] >= strength[-1] > 0


def hunger(body):
    """Apetyt wynika z neuronów głodu, a ISN wyciszają neurony sytości samymi połączeniami."""
    def after(state, ticks=110):
        moves = [body.tick(state) for _ in range(ticks)][-20:]
        return moves[-1].appetite, np.mean([m.levels["DILP"] for m in moves])

    (hungry, _), (half, calm), (full, _) = (after(blood_sugar(x)) for x in (0.0, 0.5, 1.0))
    print("apetyt: głodna %.2f, w połowie %.2f, najedzona %.2f" % (hungry, half, full))
    assert hungry > 0.75 > 0.3 > full and hungry > half > full

    step, isn = FlyCircuits._step, body._glands["ISN"]

    def without_isn(inputs, picture=()):
        step(body, inputs, picture)
        body.state[isn] = 0.0

    body._step = without_isn
    _, freed = after(blood_sugar(0.5))
    del body._step
    print("neurony sytości: %.2f, a bez ISN %.2f" % (calm, freed))
    assert freed > calm


def dead_network(brain, body):
    """Bez połączeń zmysły do niczego nie prowadzą: ruchu nie wymyśla kod."""
    matrix, body.matrix = body.matrix, body.matrix * 0
    body.calibrate()
    for key in ("loom", "surface", "sugar"):
        for _ in range(20):
            m = body.tick({key: (0.5, 0.5)})
            assert not (m.escape or m.land or m.feed), key
    body.matrix = matrix
    body.calibrate()


async def mind_uses_neurons(brain, body):
    sent = []

    async def send(kind, **data):
        json.dumps(data)
        sent.append((kind, data))
        return True

    affinity = {}
    client = SimpleNamespace(
        brain=brain, paused=False, decisions=None,
        cfg=SimpleNamespace(minecraft=SimpleNamespace(control="neurons")),
        language=SimpleNamespace(minecraft_links=dict),
        minecraft=SimpleNamespace(send=send),
        _user_affinity=lambda who: affinity.get(who, 0.0), _discord_name=lambda who: None,
    )
    mind = MinecraftMind(client)
    mind._circuits = body
    assert not mind._flying(), "bez obrazu z moda ma działać stary tryb"
    row = dict(kind="player", id=ALA, azimuth=-60.0, distance=3.0, closing=2.0, size=1.8)
    picture_data = base64.b64encode(np.full(648, 40, np.uint8).tobytes()).decode()
    vision = {"type": "vision", "air": True, "light": 1.0, "objects": [row], "image": picture_data}
    await mind.receive(vision)
    assert mind._flying()

    # Sympatia zmienia czułość oczu, a potwór nigdy nie przyciąga.
    who, seen = mind.who_is(ALA), {}
    for value in (-0.8, 0.0, 0.8):
        affinity[who] = value
        seen[value] = mind._stimuli(vision)
    assert seen[-0.8]["object"][0] < seen[0.0]["object"][0] < seen[0.8]["object"][0]
    assert seen[-0.8]["loom"][0] > seen[0.0]["loom"][0] > seen[0.8]["loom"][0]
    scent = [k for k in seen[0.0] if k.startswith("ORN_")]
    assert len(scent) == 6 and seen[0.0][scent[0]][0] > seen[0.0][scent[0]][1], "woń ma być z lewej"
    monster = mind._stimuli({**vision, "objects": [{**row, "kind": "monster"}]})
    assert monster["object"] == (0.0, 0.0) and monster["loom"][0] > 0

    # Do słodkiego ciągnie tyle, ile każą neurony głodu, a posiłek podnosi cukier we krwi.
    affinity.clear()
    sweet, pull = {**vision, "objects": [{**row, "food": True, "distance": 6.0}]}, {}
    for appetite in (0.0, 1.0):
        body.appetite = appetite
        pull[appetite] = mind._stimuli(sweet)
    assert pull[1.0]["object"][0] > 1.5 * pull[0.0]["object"][0]
    assert pull[1.0]["smell"][0] > pull[0.0]["smell"][0] == 0.0
    assert mind._energy == 0.0 and pull[1.0]["starved"][0] > pull[1.0]["sated"][0] == 0.0
    mind._energy = 1.0
    mind._burned -= 60.0
    assert 0.7 < mind._blood_sugar() < 0.8
    assert mind._stimuli(sweet)["sated"][0] > mind._stimuli(sweet)["starved"][0] > 0
    mind._energy = 0.0

    # Słodkie leżące w świecie: przyciąga tylko głodną, smak czuć po dotknięciu, a posiłek
    # nie buduje sympatii do nikogo.
    berry = dict(kind="food", food=True, azimuth=-20.0, distance=3.0, closing=2.0, size=1.0, rise=-2.0)
    bush = {**vision, "objects": [berry]}
    for appetite in (0.0, 1.0):
        body.appetite = appetite
        pull[appetite] = mind._stimuli(bush)
        assert mind._taste is None and pull[appetite]["loom"] == (0.0, 0.0) and "sound" not in pull[appetite]
        assert (mind._ahead[0] > 0.9) == (appetite == 1.0)
    assert pull[0.0]["object"] == (0.0, 0.0) and pull[0.0]["smell"][0] == 0.0
    assert pull[1.0]["object"][0] > pull[1.0]["object"][1] > 0 and pull[1.0]["smell"][0] > 0
    assert mind._ahead[1] == -2.0
    levels = {f"{k}:{s}": 0.0 for k in ("escape", "pursuit") for s in ("left", "right")}
    calm = body.tick({})
    for chase, aim in ((0.0, 0.0), (9.0, round(mind._ahead[0], 3))):
        calm.levels.update(levels, **{"pursuit:left": chase})
        calm.feed = False
        await mind._steer(calm, bush)
        assert sent[-1][1]["aim"] == aim and sent[-1][1]["rise"] == -2.0
    near = mind._stimuli({**bush, "objects": [{**berry, "distance": 0.5}]})
    assert near["sugar"][0] > 0 and near["mouth"][0] > 0 and mind._taste["player"] is None
    calm.feed = True
    await mind._steer(calm, bush)
    assert ("eat", {}) in sent and mind._taste is None
    energy, rewards = mind._energy, []
    old = brain.reward, brain.step
    brain.reward, brain.step = lambda value, **_: rewards.append(value), lambda ticks=1: None
    client._brain_lock, client._record_reward = asyncio.Lock(), lambda *_: None
    await mind._touched({"type": "touch", "kind": "fed"})
    brain.reward, brain.step = old
    assert mind._energy > energy and rewards == [0.12] and not affinity
    mind._energy, mind._swallowed = 0.0, -float("inf")
    sent.clear()

    # Głód wzmaga ruch tylko przez neurony oktopaminowe: bez hormonu ten sam odczyt nie budzi.
    levels = {**calm.levels, "pursuit:left": 1.0, "pursuit:right": 0.0, "power:left": 0.0, "power:right": 0.0}
    rested, hungry = body._decode(levels, 0.0, 0.0), body._decode(levels, 1.0, 0.8)
    assert not rested.takeoff and hungry.takeoff and hungry.speed > rested.speed
    assert not body._decode({**levels, "pursuit:left": 0.0}, 1.0, 0.8).takeoff, "sam głód nie może kazać wstać"
    for energy, low, high in ((1.0, 0.0, 0.2), (0.0, 0.6, 0.9)):
        body.arousal = 0.4
        for _ in range(150):
            hormones = body.tick(blood_sugar(energy))
        assert low <= hormones.arousal <= high, (energy, hormones.arousal)
    await mind.receive(vision)  # świeży obraz: tamte kroki trwały dłużej, niż jest ważny

    # Smak trafia na język, a je dopiero, gdy sieć wysunie ssawkę.
    affinity.clear()
    person = SimpleNamespace(id=who, display_name="Ala", bot=False)
    await mind._offered(person, ALA)
    tasted = mind._stimuli(vision)
    assert not sent and tasted["sugar"][0] > 0 and tasted["mouth"][0] > 0 and "throat" not in tasted
    mind._swallowed = time.monotonic()
    assert mind._stimuli(vision)["throat"][0] > 0
    mind._swallowed = -float("inf")
    for _ in range(60):
        empty = {**vision, "objects": []}
        await mind._steer(body.tick(mind._stimuli(empty)), empty)
        if any(kind == "eat" for kind, _ in sent):
            break
    assert ("eat", {"player": ALA}) in sent and mind._taste is None
    steer = next(data for kind, data in sent if kind == "steer")
    assert set(steer) == {"turn", "speed", "lift", "escape", "land", "takeoff",
                          "appetite", "sugar", "hit_signal", "alarm", "activity", "aim", "rise"}
    assert steer["hit_signal"] is False
    assert 0 <= steer["appetite"] <= 1 and 0 <= steer["sugar"] <= 1
    assert steer["alarm"] >= 0 and 0 <= steer["activity"] <= 1
    before = mind._energy, mind._burned
    movement = body.tick({})
    await mind._steer(movement, {**vision, "hurt": 0.0})
    assert sent[-1][1]["hit_signal"] is True
    assert sent[-1][1]["activity"] == round(float(np.abs(body.state).mean()), 4)
    assert sent[-1][1]["appetite"] == round(movement.appetite, 4)
    assert (mind._energy, mind._burned) == before
    assert mind._recent_act()[1] is not None

    # Pętla lotu działa sama i kończy się razem z botem.
    sent.clear()
    mind._flight = asyncio.create_task(mind._fly())
    for _ in range(600):
        if any(kind == "steer" for kind, _ in sent):
            break
        await mind.receive(vision)
        await asyncio.sleep(0.05)
    assert any(kind == "steer" for kind, _ in sent)
    await mind.stop()


def calm_is_measured_after_settling(body):
    """Rozruch sieci nie może zawyżać zwykłego falowania neuronów ucieczki."""
    cells = np.concatenate(body.motor["escape"])
    start = sum(len(x) for key in list(body.motor)[:list(body.motor).index("escape")] for x in body.motor[key])
    measured = body._spread[start:start + len(cells)].mean()
    rest = []
    for _ in range(1000):
        body._step({})
        rest.append(body.state[cells])
    ratio = measured / np.std(rest, axis=0).mean()
    print("falowanie neuronów ucieczki, pomiar do prawdziwego:", round(float(ratio), 2))
    assert 0.85 < ratio < 1.15, ratio


def main():
    geometry()
    cfg = load_config(ROOT / "config.toml")
    assert cfg.minecraft.control == "options", "nowy tryb ma być domyślnie wyłączony"
    cfg.brain.backend = "cpu"
    with tempfile.TemporaryDirectory() as folder:
        cfg.brain.state_file = Path(folder) / "brak.npz"
        brain = FlyBrain(Connectome.load(ROOT / "data" / "connectome"), cfg.brain)
        discord = np.array(brain.state)
        body = FlyCircuits(brain)
        body.calibrate()
        calm_is_measured_after_settling(body)
        eyes(body)
        circuits(body)
        hunger(body)
        dead_network(brain, body)
        asyncio.run(mind_uses_neurons(brain, body))
        assert np.array_equal(discord, np.array(brain.state)), "lot zmienił aktywność mózgu Discorda"
        start = time.perf_counter()
        for _ in range(20):
            body.tick({}, picture())
        print("jedno spojrzenie: %.0f ms" % ((time.perf_counter() - start) * 50))
    print("FLY CIRCUITS TEST OK")


if __name__ == "__main__":
    main()
