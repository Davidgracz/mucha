"""Test lokalny, bez Discorda: wyjście z voice anuluje zaplanowany powrót.

python tests/voice_leave_test.py            z poprawką
python tests/voice_leave_test.py bez        bez poprawki (ma się nie udać)
"""
import asyncio
import logging
import sys
import types
from pathlib import Path

from discord import voice_state
from discord.backoff import ExponentialBackoff
from discord.errors import ConnectionClosed

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mucha import discord_voice_fix as voice_fix

logging.disable(logging.CRITICAL)
if "bez" not in sys.argv:
    assert voice_fix.apply()
ExponentialBackoff.delay = lambda self: 0.3


class Socket:
    """Połączenie, które właśnie padło z kodem 1006."""

    async def poll_event(self):
        raise ConnectionClosed(types.SimpleNamespace(close_code=1006), shard_id=None, code=1006)

    async def close(self):
        pass


async def main():
    loop = asyncio.get_running_loop()
    guild = types.SimpleNamespace(me=types.SimpleNamespace(voice=None))
    client = types.SimpleNamespace(loop=loop, guild=guild, stop=lambda: None, cleanup=lambda: None)
    state = voice_state.VoiceConnectionState(client)
    returned = []

    async def left():
        pass

    async def came_back(**kwargs):
        returned.append(1)
        await asyncio.sleep(60)

    state._voice_disconnect, state._connect, state.ws = left, came_back, Socket()
    state._runner = loop.create_task(state._poll_voice_ws(True))
    await asyncio.sleep(0.1)  # czeka na powrót
    await state.disconnect(force=True)
    await asyncio.sleep(0.6)
    assert not returned, "bot wrócił na kanał po wyjściu"

    # sam powrót po zerwaniu, bez wychodzenia, ma nadal działać
    state._runner = loop.create_task(state._poll_voice_ws(True))
    await asyncio.sleep(0.6)
    if state._runner.done() and state._runner.exception():
        raise state._runner.exception()
    assert returned, "bot nie wrócił po zwykłym zerwaniu"
    state._runner.cancel()
    print("VOICE LEAVE TEST OK")


asyncio.run(main())
