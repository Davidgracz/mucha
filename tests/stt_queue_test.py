"""Test lokalny: szum nie zapycha kolejki STT ani nie trafia do nauki języka.

Udawany Whisper: sprawdza jedną próbę dekodowania, limit długości
i odrzucanie zapętlonego oraz niepewnego tekstu.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mucha.config import VoiceConfig
from mucha.discord_bot import MuchaClient


def segment(text, compression=1.0, logprob=-0.4):
    return SimpleNamespace(
        text=text, compression_ratio=compression, avg_logprob=logprob
    )


def run(segments, seconds=2.0):
    calls = []

    def transcribe(audio, **options):
        calls.append(options)
        return iter(segments), SimpleNamespace(
            language="pl", language_probability=1.0
        )

    bot = SimpleNamespace(
        cfg=SimpleNamespace(voice=VoiceConfig()),
        _discord_pcm_to_whisper=MuchaClient._discord_pcm_to_whisper,
        _load_stt_model_sync=lambda: SimpleNamespace(transcribe=transcribe),
    )
    pcm = b"\x10\x00" * int(seconds * 96000)
    text, _, _ = MuchaClient._transcribe_pcm_sync(bot, pcm)
    return text, calls


text, calls = run([segment(" cześć "), segment("mucha")])
assert text == "cześć mucha"
assert len(calls) == 1 and calls[0]["temperature"] == 0.0
assert calls[0]["max_new_tokens"] == 96
assert run([], 12.0)[1][0]["max_new_tokens"] == 168

assert run([segment("nie nie nie nie", compression=14.8)])[0] == ""
assert run([segment("bzdura", logprob=-1.6)])[0] == ""
assert run([segment("dobrze"), segment("la la la", compression=3.8)])[0] == "dobrze"
print("STT QUEUE TEST OK")
