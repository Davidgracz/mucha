"""Test lokalny: przerwy po zerwaniach voice nie rosną w nieskończoność.

Zerwanie co 2 minuty przez 40 minut (jak u Muchy) i seria co sekundę.
Argument "bez" uruchamia bez poprawki (ma się nie udać).
"""
import sys
from unittest import mock
from pathlib import Path

from discord import backoff, voice_state

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mucha import discord_voice_fix as voice_fix

if "bez" not in sys.argv:
    assert voice_fix.apply()


def longest(gap, count):
    now = [1000.0]
    with mock.patch.object(backoff.time, "monotonic", lambda: now[0]):
        b, worst = voice_state.ExponentialBackoff(), 0.0
        for _ in range(count):
            now[0] += gap
            worst = max(worst, b.delay())
    return worst


usual = max(longest(120, 20) for _ in range(200))
burst = max(longest(1, 20) for _ in range(200))
print("najdłuższa przerwa: zwykle", round(usual, 1), "s, seria", round(burst, 1), "s")
assert usual <= 2.0 and 2.0 < burst <= 16.0
print("VOICE BACKOFF TEST OK")
