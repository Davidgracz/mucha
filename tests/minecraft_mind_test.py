"""Mucha w grze bez gry i bez Discorda, na prawdziwej sieci: python tests/minecraft_mind_test.py"""
import asyncio
import json
import logging
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from mucha import minecraft_mind as MM
from mucha.config import load_config
from mucha.discord_bot import MuchaClient

ALA, OLA = str(uuid.UUID(int=1)), str(uuid.UUID(int=2))
PLACES = [
    {"key": key, "x": 10 * np.sin(i * np.pi / 4), "y": 2.0, "z": 10 * np.cos(i * np.pi / 4)}
    for i, key in enumerate(MM.DIRECTIONS)
]
NEAR = [{"id": ALA, "name": "Ala_Tajna", "distance": 6.0, "food": False}]


def senses(**changes):
    return {"type": "senses", "busy": False, "places": PLACES, **changes}


def scene_rules():
    a, b = MM.player_id(ALA), MM.player_id(OLA)
    assert a != b and a == MM.player_id(ALA) and 2**62 <= min(a, b) < 2**63
    assert MM.player_id("nick") is None and MM.player_id(None) is None

    # niepoprawne dane z gry nie wywracają odczytu
    for bad in (
        {}, {"players": 5, "places": "x", "threats": {}},
        {"players": [1, {}, {"id": "zly", "distance": 1}, {"id": ALA, "distance": "2"}]},
        {"places": [{"key": "gora", "x": 1, "y": 1, "z": 1}, {"key": "left", "x": float("nan"), "y": 1, "z": 1}]},
        {"threats": [{"kind": "monster"}, {"kind": "monster", "distance": 10**400, "x": 1, "y": 1, "z": 1}]},
    ):
        scene = MM.Scene(bad)
        assert not scene.players and not scene.places and scene.danger == 0.0, bad
        assert set(scene.options()) == {"minecraft:stay", "minecraft:land"}

    # siła bodźca: bliżej i z jedzeniem mocniej, noc zachęca do siadania
    def cue(key, **changes):
        return MM.Scene(senses(**changes)).options()[key]

    me = f"minecraft:player:{a}"
    far, food = [{**NEAR[0], "distance": 30.0}], [{**NEAR[0], "food": True}]
    assert cue(me, players=far) < cue(me, players=NEAR) < cue(me, players=food)
    assert cue("minecraft:land", night=True) > cue("minecraft:land")

    # każdy gracz i każde miejsce to osobna opcja; ucieczka tylko przy zagrożeniu
    calm = MM.Scene(senses(players=NEAR, busy=True)).options()
    assert len(calm) == 3 + 1 + 8 and "minecraft:flee" not in calm
    zombie = [{"kind": "monster", "distance": 3.0, "x": 0.0, "y": 2.0, "z": 3.0}]
    scared = MM.Scene(senses(players=NEAR, threats=zombie))
    assert scared.options()["minecraft:flee"] > 1.0 > calm[me] > scared.options()[me]
    refuges = scared.refuges()
    assert max(refuges, key=refuges.get) == "minecraft:place:back"
    assert min(refuges, key=refuges.get) == "minecraft:place:ahead"
    assert len(refuges) == 8, "sieć ma wybierać spośród wszystkich miejsc"


class Bridge:
    """Zapisuje polecenia zamiast wysyłać je do gry."""
    connected = True

    def __init__(self):
        self.sent = []

    async def send(self, kind, **data):
        self.sent.append((kind, data))
        return True

    async def stop(self):
        pass


async def with_network(client, folder):
    mind, bridge, brain = client.minecraft_mind, Bridge(), client.brain
    client.minecraft = bridge
    for _ in range(80):
        client.language.learn("no siema co tam u was gramy dzisiaj w cos czy nie bo mam czas")
    assert client.language.ready()
    messages = lambda: client.language.db.execute(
        "SELECT v FROM char_stats WHERE k='messages'").fetchone()[0]

    # martwa sieć nie wybiera niczego: ani ruchu, ani słowa, nawet bita i zagadywana
    step, brain.step = brain.step, lambda ticks=1: None
    brain.state[:] = 0
    brain.plastic_bias[:] = 0
    hit = [{"kind": "attacker", "distance": 2.0, "x": 0.0, "y": 2.0, "z": 2.0}]
    for data in (senses(), senses(players=NEAR), senses(players=NEAR, hurt=True, threats=hit)):
        mind._last_speech_try = -1e9
        await mind._feel(MM.Scene(data))
    await mind._hear({"id": ALA, "name": "Ala_Tajna", "text": "mucha odezwij się"})
    assert bridge.sent == [], f"martwa sieć wydała polecenie: {bridge.sent}"
    brain.step = step
    brain.state[:] = 0

    # żywa sieć: wybór zawsze należy do opcji, a silny bodziec zwiększa szansę
    np.random.seed(7)
    brain.step(40)
    mind._last_speech_try = float("inf")  # tu tylko ruch

    async def choices(n, **changes):
        bridge.sent.clear()
        for _ in range(n):
            brain.step(4)
            await mind._feel(MM.Scene(senses(**changes)))
        return list(bridge.sent)

    alone = await choices(30)
    near = await choices(30, players=[{**NEAR[0], "food": True}])
    beaten = await choices(30, players=NEAR, hurt=True, threats=hit)
    in_flight = await choices(30, busy=True)
    assert len(alone) == len(near) == 30 and len({k for k, _ in alone}) >= 2, alone
    came = sum(k == "approach" for k, _ in near)
    fled = sum(k == "fly_to" and d["z"] < 0.1 for k, d in beaten)
    print("do gracza z cukrem:", came, "z 30; od napastnika:", fled, "z 30; zmiana zdania w locie:", len(in_flight), "z 30")
    assert came >= 12 and all(d == {"player": ALA} for k, d in near if k == "approach")
    assert fled >= 20 and not any(k == "approach" for k, _ in beaten)
    assert 0 < len(in_flight) < 25, "w locie ma decydować sieć, a nie zakaz"

    # czat: uczy się słów, bodziec trafia do sieci, komendy admina z gry nie działają
    before, ticks = messages(), brain.tick_count
    await mind.receive({"type": "chat", "id": ALA, "name": "Ala_Tajna", "text": "zyrafka lubi cukier"})
    await mind.receive({"type": "chat", "id": OLA, "name": "Ola", "text": "!mucha pauza"})
    await mind.receive({"type": "chat", "id": "zly", "name": "x", "text": "nieznany"})
    await mind.receive({"type": "chat", "id": ALA, "name": "x", "text": "  "})
    await mind.receive({"type": "nieznane"})
    mind.start()
    for _ in range(300):
        await asyncio.sleep(0.02)
        if messages() == before + 2 and not mind._chat:
            break
    await mind.stop()
    assert messages() == before + 2 and brain.tick_count > ticks and not client.paused
    assert client._discord_name(MM.player_id(ALA)) == "Ala_Tajna"

    # odpowiedź: gdy "speak" wygrywa, mówi w grze, ale nie częściej niż pozwala przerwa
    scores, real = {"speak": 0.9, "stay": 0.1, "explore": 0.5}, brain.action_scores
    brain.action_scores = lambda: scores
    mind._last_reply = float("-inf")
    bridge.sent.clear()
    for _ in range(3):
        await mind._hear({"id": ALA, "name": "Ala_Tajna", "text": "mucha co tam"})
    assert [k for k, _ in bridge.sent] == ["say"] and 0 < len(bridge.sent[0][1]["text"]) <= 256
    # sama z siebie: tylko gdy ktoś jest obok
    for players, expected in (([], 0), (NEAR, 1)):
        bridge.sent.clear()
        mind._last_speech_try = -1e9
        await mind._maybe_talk(MM.Scene(senses(players=players)))
        assert len(bridge.sent) == expected
    scores["speak"] = 0.05
    bridge.sent.clear()
    mind._last_reply = mind._last_speech_try = float("-inf")
    await mind._hear({"id": ALA, "name": "Ala_Tajna", "text": "mucha co tam"})
    assert bridge.sent == [], "odezwała się mimo woli sieci"
    brain.action_scores = real

    # pauza wyłącza też grę
    client.paused = True
    before = messages()
    await mind._feel(MM.Scene(senses(players=NEAR)))
    await mind._hear({"id": ALA, "name": "Ala_Tajna", "text": "cisza"})
    assert bridge.sent == [] and messages() == before
    client.paused = False

    # podgląd na żywo pokazuje bodźce z gry po polsku
    live = await client._live_dashboard_snapshot(0)
    labels = {i["label"] for b in live["stimuli"] for i in b["items"]}
    assert "gracz w pobliżu: Ala_Tajna" in labels, labels
    assert not [x for x in labels if x.startswith("minecraft:")], labels
    assert live["minecraft"]["players"] == 1

    # dziennik decyzji: są wybory z gry, nie ma nicków, UUID, numerów ani słów
    client.decisions.close()
    raw = "".join(p.read_text(encoding="utf-8") for p in (folder / "decisions").glob("*.jsonl"))
    rows = [json.loads(line) for line in raw.splitlines()]
    options = [r for r in rows if r["kind"] == "option" and "minecraft:stay" in r["options"]]
    assert len(options) > 100 and any(r["chosen"] is None for r in options)
    assert any(r["kind"] == "speech" and r.get("source") == "minecraft-chat" for r in rows)
    for secret in ("Ala_Tajna", ALA, str(MM.player_id(ALA)), "zyrafka"):
        assert secret not in raw, secret


async def main():
    logging.disable(logging.CRITICAL)
    scene_rules()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        cfg = load_config(ROOT / "config.toml")
        cfg.brain.backend = "cpu"
        cfg.brain.connectome_dir = ROOT / "data" / "connectome"
        cfg.brain.state_file = folder / "brain_state.npz"
        cfg.language.database = folder / "language.sqlite3"
        cfg.voice.episodic_database = str(folder / "voice_episodes.sqlite3")
        cfg.voice.enabled = cfg.voice.stt_enabled = cfg.web_ui.enabled = False
        cfg.behavior.decision_log_enabled = cfg.minecraft.enabled = True
        client = MuchaClient(cfg)
        try:
            await with_network(client, folder)
        finally:
            await client.close()
    print("MINECRAFT MIND TEST OK")


asyncio.run(main())
