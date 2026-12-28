"""Most Minecraft bez gry i bez Discorda: python tests/minecraft_bridge_test.py"""
import asyncio
import logging
import os
import sys
import tempfile
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import aiohttp

from mucha import minecraft_bridge as MB
from mucha.config import load_config

logging.disable(logging.CRITICAL)
ENV = "MUCHA_TEST_MINECRAFT_TOKEN"
TOKEN = "test-token-tylko-do-testu"
HELLO = {"type": "hello", "protocol": MB.PROTOCOL, "mod": "test"}


def headers(token=TOKEN):
    return {"Authorization": f"Bearer {token}"}


async def until(condition, seconds=3.0):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "nie doczekano się"
        await asyncio.sleep(0.01)


async def join(http, url, hello=HELLO, **kwargs):
    """Udawany serwer gry: łączy się i wita."""
    ws = await http.ws_connect(url, headers=headers(), **kwargs)
    if hello is not None:
        await ws.send_json(hello)
        assert await ws.receive_json(timeout=2) == {"type": "welcome", "protocol": 1}
    return ws


async def closed_with(ws):
    message = await ws.receive(timeout=3)
    assert message.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED), message
    return ws.close_code


async def bridge_alone(http):
    # bez tokena albo z krótkim most nie wstaje, ale nie rzuca błędu
    for token in ("", "krotki"):
        os.environ[ENV] = token
        bridge = MB.MinecraftBridge(port=0, token_env=ENV)
        assert await bridge.start() is False
        assert await bridge.send("x") is False
        await bridge.stop()

    os.environ[ENV] = TOKEN
    got = []

    async def on_message(data):
        got.append(data)
        if data["type"] == "wybuch":
            raise ValueError("błąd w obsłudze")

    bridge = MB.MinecraftBridge(port=0, token_env=ENV, on_message=on_message)
    assert await bridge.start() and await bridge.start()
    assert bridge._runner.addresses[0][0] == "127.0.0.1"
    url = f"http://127.0.0.1:{bridge.port}{MB.PATH}"

    # zajęty port: drugi most odpuszcza
    second = MB.MinecraftBridge(port=bridge.port, token_env=ENV)
    assert await second.start() is False

    # zły token, brak tokena i token w adresie są odrzucane
    for kwargs in (
        {"headers": headers("zly")}, {"headers": headers("")}, {},
        {"headers": headers("zażółć")}, {"params": {"token": TOKEN}},
    ):
        try:
            await http.ws_connect(url, **kwargs)
        except aiohttp.WSServerHandshakeError as error:
            assert error.status == 401
        else:
            raise AssertionError(f"wpuszczono: {kwargs}")
    assert not bridge.connected

    # zła wersja, zły początek i milczenie
    ws = await join(http, url, None)
    await ws.send_json({**HELLO, "protocol": 99})
    assert await closed_with(ws) == MB.CLOSE_BAD_PROTOCOL
    ws = await join(http, url, None)
    await ws.send_str("[1, 2]")
    assert await closed_with(ws) == 1008
    MB.HELLO_TIMEOUT = 0.1
    ws = await join(http, url, None)
    assert await closed_with(ws) == 1008
    MB.HELLO_TIMEOUT = 5.0
    assert not bridge.connected and got == []

    # wiadomości w obie strony; śmieci i błąd obsługi nie zrywają połączenia
    game = await join(http, url)
    await until(lambda: bridge.connected)
    for raw in ("nie json", "[]", '{"type": 5}', '{"a": 1}', "[" * 5000):
        await game.send_str(raw)
    await game.send_bytes(b"\x00")
    await game.send_json({"type": "wybuch"})
    await game.send_json({"type": "czat", "text": "cześć 🪰"})
    await until(lambda: len(got) == 2)
    assert got[1] == {"type": "czat", "text": "cześć 🪰"}
    assert await bridge.send("lot", x=1.5, cel="żółw")
    assert await game.receive_json(timeout=2) == {"type": "lot", "x": 1.5, "cel": "żółw"}

    # za duża wiadomość zrywa tylko to połączenie
    await game.send_str("x" * (MB.MAX_MESSAGE_BYTES + 1))
    assert await closed_with(game) == 1009
    await until(lambda: not bridge.connected)
    assert await bridge.send("lot") is False

    # nagłe zerwanie, potem powrót
    game = await join(http, url)
    await until(lambda: bridge.connected)
    game._response.connection.transport.abort()
    await until(lambda: not bridge.connected)
    old = await join(http, url)
    await until(lambda: bridge.connected)

    # nowe połączenie zastępuje stare i zostaje aktywne
    new = await join(http, url)
    assert await closed_with(old) == MB.CLOSE_REPLACED
    await asyncio.sleep(0.05)
    assert bridge.connected and await bridge.send("lot")
    assert (await new.receive_json(timeout=2))["type"] == "lot"
    await new.close()
    await until(lambda: not bridge.connected)

    # zawieszona gra, która nie odpowiada na ping, jest rozłączana
    MB.HEARTBEAT = 0.2
    frozen = await join(http, url, autoping=False)
    await until(lambda: bridge.connected)
    await until(lambda: not bridge.connected)
    await frozen.close()
    MB.HEARTBEAT = 15.0

    # zatrzymanie Muchy przy połączonej grze jest szybkie i zamyka port
    game = await join(http, url)
    await until(lambda: bridge.connected)
    closing = asyncio.create_task(closed_with(game))
    start = time.monotonic()
    await bridge.stop()
    assert time.monotonic() - start < 5
    assert await closing == 1001
    try:
        await http.ws_connect(url, headers=headers())
    except aiohttp.ClientConnectionError:
        pass
    else:
        raise AssertionError("most nadal słucha po zatrzymaniu")


async def inside_bot(http):
    """Prawdziwy MuchaClient z pustym stanem, bez logowania do Discorda."""
    from mucha.discord_bot import MuchaClient

    shipped = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
    assert shipped["minecraft"]["enabled"] is False, "most ma być domyślnie wyłączony"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        state = Path(folder)
        cfg = load_config(ROOT / "config.toml")
        cfg.brain.backend = "cpu"
        cfg.brain.connectome_dir = ROOT / "data" / "connectome"
        cfg.brain.state_file = state / "brain_state.npz"
        cfg.language.database = state / "language.sqlite3"
        cfg.voice.episodic_database = str(state / "voice_episodes.sqlite3")
        cfg.voice.enabled = cfg.voice.stt_enabled = False
        cfg.web_ui.enabled = False
        cfg.minecraft.token_env, cfg.minecraft.port = ENV, 0

        def bot(enabled):
            cfg.minecraft.enabled = enabled
            client = MuchaClient(cfg)
            for loop in (client.idle_loop, client.presence_loop):
                loop.start = lambda: None
            return client

        off = bot(False)
        await off.setup_hook()
        assert off.minecraft is None
        await off.close()

        on = bot(True)
        await on.setup_hook()
        game = await join(http, f"http://127.0.0.1:{on.minecraft.port}{MB.PATH}")
        await until(lambda: on.minecraft.connected)
        ticks = on.brain.tick_count
        await game.send_json({"type": "cokolwiek"})
        await asyncio.sleep(0.1)
        assert on.minecraft.connected and on.brain.tick_count == ticks
        closing = asyncio.create_task(closed_with(game))
        cfg.brain.state_file.unlink(missing_ok=True)
        await on.close()
        assert await closing == 1001
        assert cfg.brain.state_file.is_file(), "mózg nie zapisał się przy zamykaniu"


async def main():
    async with aiohttp.ClientSession() as http:
        await bridge_alone(http)
        await inside_bot(http)
    print("MINECRAFT BRIDGE TEST OK")


asyncio.run(main())
