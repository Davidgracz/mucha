"""Mucha w grze bez gry i bez Discorda, na prawdziwej sieci: python tests/minecraft_mind_test.py"""
import asyncio
import base64
import json
import logging
import sys
import tempfile
import time
import uuid
import wave
from pathlib import Path
from types import SimpleNamespace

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
        json.dumps(data)
        self.sent.append((kind, data))
        return True

    async def stop(self):
        pass


async def voice(client, mind, bridge):
    """Dymek i głos to te same słowa; mod dostaje 48 kHz mono w kawałkach."""
    spoken, real = [], client._synthesize_tts_file

    def synthesize(text, path):
        spoken.append((text, path))
        path.parent.mkdir(parents=True, exist_ok=True)
        tone = 8000 * np.sin(2 * np.pi * 440 * np.arange(22050 * 2) / 22050)
        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(1), wav.setsampwidth(2), wav.setframerate(22050)
            wav.writeframes(tone.astype("<i2").tobytes())
        return True

    client._synthesize_tts_file = synthesize
    await mind.receive({**senses(), "voice": True})
    mind._senses = None
    bridge.sent.clear()
    assert await mind._say("no siema")
    await mind._voice
    (first, bubble), *parts = bridge.sent
    assert first == "bubble" and bubble["text"] == "no siema" == spoken[0][0]
    assert len(parts) > 2 and all(k == "voice" for k, _ in parts)
    assert all(len(json.dumps(d)) < 60_000 for _, d in parts), "za duże dla mostu"
    assert [d["part"] for _, d in parts] == list(range(len(parts)))
    assert [d["last"] for _, d in parts] == [False] * (len(parts) - 1) + [True]
    sound = np.frombuffer(b"".join(base64.b64decode(d["audio"]) for _, d in parts), "<i2")
    assert abs(sound.size - 2 * 48000) < 10
    assert abs(np.argmax(np.abs(np.fft.rfft(sound))) / 2 - 440) < 2, "zmieniona wysokość głosu"
    assert abs(sound.max() / (8000 * client.cfg.voice.tts_volume) - 1) < 0.05
    assert not spoken[0][1].exists(), "zostawiła plik"

    # w trakcie zdania nie zaczyna sama następnego, a po nowym zdaniu stare milknie
    bridge.sent.clear()
    mind._last_speech_try = -1e9
    assert mind._talking_until > time.monotonic()
    await mind._maybe_talk(MM.Scene(senses(players=NEAR)))
    assert bridge.sent == []
    await mind._say("pierwsze")
    await mind._say("drugie")
    await mind._voice
    assert {d["id"] for k, d in bridge.sent if k == "voice"} == {mind._voice_number}

    # nieudana synteza i wyłączony głos: zostaje sam dymek
    client._synthesize_tts_file = lambda text, path: False
    client.cfg.voice.tts_enabled, enabled = True, client.cfg.voice.tts_enabled
    bridge.sent.clear()
    assert await mind._say("cicho")
    await mind._voice
    client.cfg.voice.tts_enabled = False
    assert await mind._say("wcale")
    assert [k for k, _ in bridge.sent] == ["bubble", "bubble"]
    client.cfg.voice.tts_enabled, client._synthesize_tts_file = enabled, real
    await mind.receive(senses())  # starszy mod nie wysyła pola voice
    assert not mind._heard
    mind._senses, mind._voice, mind._talking_until = None, None, float("-inf")


async def with_network(client, folder):
    mind, bridge, brain = client.minecraft_mind, client.minecraft, client.brain
    bridge.sent.clear()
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
    assert [k for k, _ in bridge.sent] == ["bubble"] and 0 < len(bridge.sent[0][1]["text"]) <= 256
    assert mind._voice is None, "mówi na głos, choć nikt nie słucha"
    await voice(client, mind, bridge)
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
    for secret in ("Ala_Tajna", "Ala z Discorda", "333333333333333333", ALA, str(MM.player_id(ALA)), "zyrafka"):
        assert secret not in raw, secret


def member(number, name):
    return SimpleNamespace(id=number, display_name=name, bot=False)


def feeling_rules():
    """Sympatia zmienia tylko siłę bodźca, a wróg budzi strach."""
    a = MM.player_id(ALA)

    def scene(value, distance=6.0):
        return MM.Scene(senses(players=[{**NEAR[0], "distance": distance}]), affinity=lambda who: value)

    cues = [scene(x).options()[f"minecraft:player:{a}"] for x in (-1.0, -0.3, 0.0, 0.5, 1.0)]
    assert cues == sorted(cues) and len(set(cues)) == 5, cues
    assert scene(0.9).danger == scene(-0.2).danger == 0.0
    assert scene(-0.8, 2.0).danger > scene(-0.8, 20.0).danger > 0.0
    assert "minecraft:flee" in scene(-0.8).options()


async def learning(client):
    """Karmienie, głaskanie, uderzenia i łączenie kont."""
    mind, bridge = client.minecraft_mind, client.minecraft
    a, discord_id = MM.player_id(ALA), 333333333333333333
    affinity = client._user_affinity

    async def touch(kind, who=ALA):
        bridge.sent.clear()
        data = {"type": "touch", "kind": kind}
        await mind._touched({**data, "id": who, "name": "Ala_Tajna"} if who else data)
        return list(bridge.sent)

    # martwa sieć nie decyduje też o jedzeniu
    step, client.brain.step = client.brain.step, lambda ticks=1: None
    client.brain.state[:] = 0
    client.brain.plastic_bias[:] = 0
    assert await touch("offer") == []
    client.brain.step = step

    # głodna je chętniej niż najedzona, ale w obu razach wybiera sieć
    async def eats(hungry, n=80):
        count = 0
        for _ in range(n):
            mind._last_meal = -1e9 if hungry else time.monotonic()
            (kind, data), = await touch("offer")
            assert (kind, data) in (("eat", {"player": ALA}), ("emote", {"mood": "refuse"}))
            count += kind == "eat"
        return count
    hungry, full = await eats(True), await eats(False)
    print("je, gdy głodna:", hungry, "z 80; gdy najedzona:", full, "z 80")
    assert hungry >= full + 10 and hungry >= 40

    # nagroda: sympatia rośnie, a zbyt częste głaskanie niczego nie uczy
    learned = client.brain._session_positive_reward_events
    assert await touch("fed") == [("emote", {"mood": "happy"})]
    assert affinity(a) > 0 and client.brain._session_positive_reward_events == learned + 1
    first = affinity(a)
    assert await touch("pet") == [("emote", {"mood": "happy"})] and affinity(a) > first
    second = affinity(a)
    assert await touch("pet") == [] and affinity(a) == second

    # łączenie: zły kod nic nie robi, dobry działa raz i przenosi sympatię
    ola = member(discord_id, "Ala z Discorda")
    print("obcy przed połączeniem: %.2f, karmiący: %.2f" % (affinity(discord_id), affinity(a)))
    assert client.language.get_user_affinity(discord_id) == 0.0 and affinity(discord_id) < affinity(a)
    assert await mind.link(ola, "ZLYKOD") is None
    bridge.sent.clear()
    await mind._touched({"type": "link", "id": ALA, "name": "Ala_Tajna"})
    (kind, data), = bridge.sent
    code = data["code"]
    assert kind == "link_code" and data["player"] == ALA and len(code) == MM.CODE_LENGTH
    await mind._touched({"type": "link", "id": ALA, "name": "Ala_Tajna"})
    assert await mind.link(ola, code) is None, "stary kod gracza ma przestać działać"
    code = bridge.sent[-1][1]["code"]
    before = client.language.get_user_affinity(a)
    assert await mind.link(ola, code.lower()) == "Ala_Tajna"
    assert await mind.link(ola, code) is None, "kod zadziałał dwa razy"
    assert bridge.sent[-1] == ("linked", {"player": ALA, "name": "Ala z Discorda"})
    assert abs(client.language.get_user_affinity(discord_id) - before) < 1e-9
    assert client.language.get_user_affinity(a) == 0.0 and affinity(discord_id) > 0.1
    assert mind.who_is(ALA) == discord_id and mind.who_is(OLA) == MM.player_id(OLA)
    assert MM.MinecraftMind(client).who_is(ALA) == discord_id, "zapomniała po restarcie"
    assert discord_id in mind._scene(senses(players=NEAR)).players

    # uderzenie w grze psuje sympatię tej samej osoby na Discordzie
    liked, punished = affinity(discord_id), client.brain._session_negative_reward_events
    mind._remember_act("speak")
    assert await touch("hit") == [("emote", {"mood": "angry"})]
    assert affinity(discord_id) < liked
    assert client.brain._session_negative_reward_events == punished + 1
    assert await touch("hit") == [], "seria uderzeń w tej samej chwili to jedno zdarzenie"
    assert await touch("kill") == [("emote", {"mood": "angry"})]
    print("sympatia na Discordzie: po karmieniu %.2f, po biciu i zabiciu %.2f" % (liked, affinity(discord_id)))
    assert client._is_disliked_user(discord_id)
    assert mind._scene(senses(players=NEAR)).danger > 0

    # krzywda bez winnego karze sieć, ale nikomu nie psuje opinii
    people = client.language.user_affinities()
    assert await touch("hit", None) == [] and client.language.user_affinities() == people
    assert client.brain._session_negative_reward_events == punished + 3

    # komenda na Discordzie: dla każdego, bez uprawnień administratora
    async def command(text, author=ola):
        marks, answers = [], []

        async def react(mark):
            marks.append(mark)

        async def send(text, **_):
            answers.append(text)
        channel = SimpleNamespace(id=1, send=send)
        message = SimpleNamespace(content=text, author=author, channel=channel, add_reaction=react)
        return await client._minecraft_command(message), marks, answers
    assert (await command("!mucha status"))[0] is False
    assert (await command("!mucha mc ABCDEF"))[1] == ["❌"]
    assert (await command("!mucha mc"))[1] == ["ℹ️"]
    assert (await command("!mucha mc rozlacz"))[1] == ["✅"] and mind.who_is(ALA) == a
    assert (await command("!mucha mc rozlacz"))[1] == ["⚠️"]

    # zgadywanie kodów szybko się kończy, nawet gdy w końcu ktoś trafi
    await mind._touched({"type": "link", "id": OLA, "name": "Ola"})
    good, thief = bridge.sent[-1][1]["code"], member(444444444444444444, "Złodziej")
    for _ in range(MM.CODE_TRIES):
        assert await mind.link(thief, "AAAAAA") is None
    assert await mind.link(thief, good) is None and mind.who_is(OLA) == MM.player_id(OLA)
    # przeterminowany kod
    mind._codes = {k: (*v[:3], 0.0) for k, v in mind._codes.items()}
    assert await mind.link(member(555555555555555555, "Ola"), good) is None


async def main():
    logging.disable(logging.CRITICAL)
    scene_rules()
    feeling_rules()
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
        client.minecraft = Bridge()
        try:
            await learning(client)
            client._user_affinity = lambda who: 0.0  # dalej liczy się tylko otoczenie
            await with_network(client, folder)
        finally:
            await client.close()
    print("MINECRAFT MIND TEST OK")


asyncio.run(main())
