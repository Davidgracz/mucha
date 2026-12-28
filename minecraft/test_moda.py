"""Testy moda w grze, razem z prawdziwym mostem Muchy: python minecraft/test_moda.py

Uruchamia serwer testowy (bez graczy i bez Discorda) i gra rolę mózgu: wysyła
polecenia przez mucha/minecraft_bridge.py, a w połowie wyłącza i włącza most.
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

from mucha.minecraft_bridge import MinecraftBridge

TOKEN_ENV = "MUCHA_MINECRAFT_TOKEN"
LIMIT = 180


async def brain(bridge, file):
    """Odpowiada na etapy zapisywane przez FlyTests.prawdziwy_most."""
    done = 0
    while done < 5:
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


async def main():
    logging.basicConfig(level=logging.WARNING)
    os.environ[TOKEN_ENV] = secrets.token_urlsafe(32)
    bridge = MinecraftBridge(port=0, token_env=TOKEN_ENV)
    assert await bridge.start()
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "etap.json"
        environment = {**os.environ, "MUCHA_MINECRAFT_PORT": str(bridge.port), "MUCHA_TEST_PLIK": str(file)}
        gradle = [str(HERE / "gradlew.bat")] if os.name == "nt" else ["sh", str(HERE / "gradlew")]
        talking = asyncio.create_task(brain(bridge, file))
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
            print("\n".join(lines[-80:]))
            talking.cancel()
            raise SystemExit(f"TEST MODA NIE PRZESZEDŁ (gra: {game.returncode})")
        print("\n".join(line for line in lines if "GAME TESTS COMPLETE" in line or "required tests" in line))
    await bridge.stop()
    print("TEST MODA OK")


asyncio.run(main())
