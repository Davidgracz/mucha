"""Testy moda w grze, razem z prawdziwym mostem Muchy: python minecraft/test_moda.py

Uruchamia serwer testowy i całą Muchę bez Discorda, z pustą pamięcią. Najpierw
skrypt sam wysyła polecenia i na chwilę wyłącza most, potem oddaje ciało sieci.
Wymaga Javy 21, wskazanej przez JAVA_HOME albo dostępnej w PATH.
"""
import asyncio
import json
import logging
import os
import secrets
import socket
import sys
import tempfile
import traceback
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "tools")]

from mucha.config import load_config
from mucha.discord_bot import MuchaClient
from mucha.minecraft_bridge import fingerprint
import most_certyfikat

DISCORD = SimpleNamespace(id=111111111111111111, display_name="Ktoś z Discorda", bot=False)
NEURONS = "neurony" in sys.argv[1:]  # druga próba: ruch z prawdziwych neuronów
TOKEN_ENV = "MUCHA_MINECRAFT_TOKEN"
LIMIT = 260


def make_client(folder):
    root = HERE.parent
    cfg = load_config(root / "config.toml")
    cfg.brain.backend = "cpu"
    cfg.brain.connectome_dir = root / "data" / "connectome"
    cfg.brain.state_file = folder / "brain_state.npz"
    cfg.language.database = folder / "language.sqlite3"
    cfg.voice.episodic_database = str(folder / "voice_episodes.sqlite3")
    cfg.voice.enabled = cfg.voice.stt_enabled = cfg.web_ui.enabled = False
    cfg.minecraft.enabled = True
    cfg.minecraft.port, cfg.minecraft.token_env = 0, TOKEN_ENV
    if not NEURONS:  # pierwsza próba idzie przez szyfrowany port, druga przez lokalny
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            cfg.minecraft.public_port = probe.getsockname()[1]
        cfg.minecraft.certificate_file, cfg.minecraft.key_file, _ = map(
            str, most_certyfikat.create(folder))
    client = MuchaClient(cfg)
    client.paused = True  # do etapu 5 mózg nie wydaje poleceń
    return client


async def until(check, seconds=20.0):
    for _ in range(int(seconds / 0.05)):
        if value := check():
            return value
        await asyncio.sleep(0.05)
    raise AssertionError("nie doczekano się")


async def brain(client, file):
    """Odpowiada na etapy zapisywane przez FlyTests.prawdziwy_most."""
    bridge, done = client.minecraft, 0
    while done < 12:
        await asyncio.sleep(0.05)
        if not file.is_file():
            continue
        try:
            state = json.loads(file.read_text(encoding="utf-8"))
        except OSError:  # Windows: gra właśnie podmienia plik
            continue
        if state["etap"] == done:
            continue
        done = state["etap"]
        print("etap", done, flush=True)
        if done == 1:
            assert await bridge.send("nieznane_polecenie")
            assert await bridge.send("fly_to", x=state["x"], y=state["y"], z=state["z"])
        elif done == 2:
            assert await bridge.send("land")
        elif done == 3:
            await bridge.stop()
        elif done == 4:
            assert await bridge.start()
        elif done == 5:
            client.paused = False
        elif done == 7:
            print("sieć wybrała:", client.minecraft_mind.status(), flush=True)
            while not client.language.db.execute(
                "SELECT 1 FROM word_unigram WHERE token='zyrafka'"
            ).fetchone():
                await asyncio.sleep(0.05)
            assert await client.minecraft_mind._say("słyszę cię")
        elif done == 9:
            # Cukier z gry zmienił sympatię gracza, jeszcze obcego dla Discorda.
            who = await until(lambda: next(iter(client.language.user_affinities()), None))
            assert who["user_id"] >= 2**62 and who["affinity"] > 0, who
            print("po karmieniu:", round(client._user_affinity(who["user_id"]), 2), flush=True)
            assert await client.minecraft_mind._say("nakarmiona")
        elif done == 10:
            mind = client.minecraft_mind
            code = await until(lambda: next(iter(mind._codes), None))
            assert await mind.link(DISCORD, code) == "test-mock-player"
            liked = client._user_affinity(DISCORD.id)
            print("ta sama osoba na Discordzie:", round(liked, 2), flush=True)
            assert liked > 0
            assert await mind._say("polaczone")
        elif done == 11:
            now = await until(lambda: (x := client._user_affinity(DISCORD.id)) < liked and (x,))
            print("po uderzeniu w grze:", round(now[0], 2), flush=True)
            assert await client.minecraft_mind._say("koniec")


async def main():
    logging.basicConfig(level=logging.WARNING)
    errors = []
    watcher = logging.Handler(logging.ERROR)
    watcher.emit = lambda record: errors.append(record.getMessage())
    logging.getLogger().addHandler(watcher)
    os.environ[TOKEN_ENV] = secrets.token_urlsafe(32)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        client = make_client(folder)
        if NEURONS:
            client.minecraft_mind._neurons = True
            client.minecraft_mind._blood_sugar = lambda: 0.0  # zawsze głodna: je w dwóch etapach
        assert await client.minecraft.start()
        client.minecraft_mind.start()
        try:
            await play(client, folder / "etap.json")
        finally:
            await client.close()
    if errors:
        raise SystemExit(f"TEST MODA NIE PRZESZEDŁ, błędy Muchy: {errors[:5]}")
    print("TEST MODA OK")


async def play(client, file):
    environment = {
        **os.environ,
        "MUCHA_MINECRAFT_PORT": str(client.minecraft.public_port or client.minecraft.port),
        "MUCHA_TEST_PLIK": str(file),
    }
    if client.minecraft.public_port:
        environment["MUCHA_MINECRAFT_CERTIFICATE"] = fingerprint(client.minecraft.certificate_file)
    gradle = [str(HERE / "gradlew.bat")] if os.name == "nt" else ["sh", str(HERE / "gradlew")]
    if NEURONS:
        environment["MUCHA_TEST_NEURONY"] = "1"
        client.paused = False
    talking = asyncio.create_task(asyncio.sleep(0) if NEURONS else brain(client, file))
    game = await asyncio.create_subprocess_exec(
        *gradle, "--console=plain", "runGameTestServer", cwd=HERE, env=environment,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
    )
    lines = []

    async def read():
        async for line in game.stdout:
            lines.append(line.decode("utf-8", "replace").rstrip())

    await asyncio.wait_for(asyncio.gather(read(), game.wait()), LIMIT)
    if game.returncode or not talking.done() or talking.exception():
        print("\n".join(x for x in lines if "[+" not in x)[-12000:])
        if talking.done() and talking.exception():
            traceback.print_exception(talking.exception())
        talking.cancel()
        raise SystemExit(f"TEST MODA NIE PRZESZEDŁ (gra: {game.returncode})")
    print("\n".join(line for line in lines if any(
        x in line for x in ("GAME TESTS COMPLETE", "required tests", "NEURONY"))))


asyncio.run(main())
