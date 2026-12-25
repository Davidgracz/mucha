"""Testy poprawek voice, tylko lokalnie: bez Discorda i bez stanu Muchy."""

import asyncio
import socket
import sys
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from discord import voice_state  # noqa: E402

from mucha import discord_voice_fix  # noqa: E402


def udp():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    sock.setblocking(False)
    return sock


def swap_delay(close_old: bool) -> float:
    state = types.SimpleNamespace(socket=udp())
    received = threading.Event()
    reader = voice_state.SocketReader(state)
    reader.start()
    reader.register(lambda data: received.set())
    reader.resume()
    time.sleep(0.6)
    old = state.socket
    if close_old:
        reader.pause()
        old.close()
    state.socket = udp()
    reader.resume()
    started = time.monotonic()
    udp().sendto(b"x" * 74, state.socket.getsockname())
    assert received.wait(5), f"brak pakietu po zmianie gniazda, {close_old=}"
    delay = time.monotonic() - started
    reader.stop()
    return delay


async def stale_flag_is_cleared():
    client = types.SimpleNamespace(loop=asyncio.get_running_loop())
    state = voice_state.VoiceConnectionState(client)

    async def inner_connect(**kwargs):
        # Potwierdzenie własnego rozłączenia przychodzi w trakcie łączenia.
        state._disconnected.set()

    async def poll(reconnect):
        return None

    state._inner_connect = inner_connect
    state._poll_voice_ws = poll
    await state._connect(True, 5.0, False, False, False)
    assert not state._disconnected.is_set(), "została stara flaga _disconnected"
    state._socket_reader.stop()


assert discord_voice_fix.apply()
assert discord_voice_fix.apply()
delays = [swap_delay(close_old) for close_old in (False, True)]
assert max(delays) < 1.0, delays
asyncio.run(stale_flag_is_cleared())
print("VOICE FIX TEST OK", [round(delay, 2) for delay in delays])
