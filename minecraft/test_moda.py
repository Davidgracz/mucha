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
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from mucha.config import load_config
from mucha.discord_bot import MuchaClient

TOKEN_ENV = "MUCHA_MINECRAFT_TOKEN"
LIMIT = 180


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
    client = MuchaClient(cfg)
    client.paused = True  # do etapu 5 mózg nie wydaje poleceń
    return client


async def brain(client, file):
    """Odpowiada na etapy zapisywane przez FlyTests.prawdziwy_most."""
    bridge, done = client.minecraft, 0
    while done < 8:
        await asyncio.sleep(0.05)
        if not file.is_file():
            continue
        state = json.loads(file.read_text(encoding="utf-8"))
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


async def main():
    logging.basicConfig(level=logging.WARNING)
    os.environ[TOKEN_ENV] = secrets.token_urlsafe(32)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        client = make_client(folder)
        assert await client.minecraft.start()
        client.minecraft_mind.start()
        try:
            await play(client, folder / "etap.json")
        finally:
            await client.close()
    print("TEST MODA OK")


async def play(client, file):
    environment = {
        **os.environ,
        "MUCHA_MINECRAFT_PORT": str(client.minecraft.port),
        "MUCHA_TEST_PLIK": str(file),
    }
    gradle = [str(HERE / "gradlew.bat")] if os.name == "nt" else ["sh", str(HERE / "gradlew")]
    talking = asyncio.create_task(brain(client, file))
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
        talking.cancel()
        raise SystemExit(f"TEST MODA NIE PRZESZEDŁ (gra: {game.returncode})")
    print("\n".join(line for line in lines if "GAME TESTS COMPLETE" in line or "required tests" in line))


asyncio.run(main())
