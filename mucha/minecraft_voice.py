"""Głos Muchy w grze: zamienia nagranie z syntezatora na wiadomości dla moda.

Mod odtwarza je z ciała Muchy przez Simple Voice Chat, który przyjmuje tylko
dźwięk mono, 16 bitów, 48 kHz. Nagranie idzie w kawałkach, bo jedna wiadomość
mostu ma najwyżej 64 KiB:

  {"type": "voice", "id": 7, "part": 0, "last": false, "audio": base64}
"""

from __future__ import annotations

import base64
import wave
from math import gcd
from pathlib import Path
from typing import Iterator

import numpy as np
from scipy.signal import resample_poly

RATE = 48000
MAX_SECONDS = 30
PART_BYTES = 32 * 1024


def read(path: Path, volume: float = 1.0) -> bytes:
    """Nagranie WAV jako PCM dla gry. Puste bajty, gdy nie da się go użyć."""
    with wave.open(str(path), "rb") as wav:
        if wav.getsampwidth() != 2:
            return b""
        rate, channels = wav.getframerate(), wav.getnchannels()
        raw = wav.readframes(MAX_SECONDS * rate)
    sound = np.frombuffer(raw, dtype="<i2").reshape(-1, channels).mean(axis=1)
    if not sound.size:
        return b""
    if rate != RATE:
        common = gcd(RATE, rate)
        sound = resample_poly(sound, RATE // common, rate // common)
    sound = sound * max(0.0, min(2.0, float(volume)))
    return np.clip(np.rint(sound), -32768, 32767).astype("<i2").tobytes()


def seconds(audio: bytes) -> float:
    return len(audio) / (2 * RATE)


def parts(audio: bytes, number: int) -> Iterator[dict]:
    for part, start in enumerate(range(0, len(audio), PART_BYTES)):
        yield {
            "id": number,
            "part": part,
            "last": start + PART_BYTES >= len(audio),
            "audio": base64.b64encode(audio[start:start + PART_BYTES]).decode("ascii"),
        }
