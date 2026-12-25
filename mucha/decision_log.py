"""Dziennik decyzji Muchy do badań: co dostała, co zmierzyła sieć i co wygrało.

Tylko obserwuje: nie zmienia stanu mózgu, nie używa generatora losowego i nie
wykonuje dodatkowych kroków sieci. Zapis robi osobny wątek, a błąd zapisu nigdy
nie zatrzymuje bota.

Prywatność: treść wiadomości, słowa i nazwy osób nie są zapisywane. Długie
identyfikatory Discorda są zamieniane na pseudonimy z kluczem w state/. To
pseudonimizacja, nie anonimizacja: kto ma klucz, może sprawdzić znane ID.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import queue
import re
import secrets
import threading
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path

log = logging.getLogger("mucha.decisions")

SCHEMA = 1
MAX_STIMULI = 80
MAX_QUEUE = 20_000
_LONG_ID = re.compile(r"\d{15,}")


class DecisionLog:
    def __init__(self, folder: Path | str):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self._key = self._load_key()
        self._queue: queue.Queue = queue.Queue(MAX_QUEUE)
        self._stimuli: dict[str, list] = {}
        self._lock = threading.Lock()
        self._dropped = 0
        self._brain = None
        self.run = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
        self._name = lru_cache(maxsize=20_000)(self._make_name)
        self._thread = threading.Thread(
            target=self._write_loop, name="mucha-decisions", daemon=True
        )
        self._thread.start()

    def _load_key(self) -> bytes:
        path = self.folder / "klucz-pseudonimow.bin"
        try:
            with path.open("xb") as handle:
                handle.write(secrets.token_bytes(32))
        except FileExistsError:
            pass
        key = path.read_bytes()
        if len(key) != 32:
            raise ValueError(f"uszkodzony klucz pseudonimów: {path}")
        return key

    def _pseudonym(self, match: re.Match) -> str:
        digest = hmac.new(self._key, match.group().encode(), hashlib.sha256)
        return "id" + digest.hexdigest()[:10]

    def _make_name(self, key: str) -> str:
        # Bodźce tekstowe zawierają słowa ludzi, więc zostaje tylko ich rodzaj.
        for prefix in ("text:word", "text:pair"):
            if key.startswith(prefix):
                return prefix
        return _LONG_ID.sub(self._pseudonym, key)

    def name(self, key) -> str:
        return self._name(str(key))

    def stimulus(self, key: str, magnitude: float) -> None:
        name = self.name(key)
        with self._lock:
            row = self._stimuli.get(name)
            if row is None:
                if len(self._stimuli) >= MAX_STIMULI:
                    name = "(inne)"
                row = self._stimuli.setdefault(name, [0, 0.0])
            row[0] += 1
            row[1] += float(magnitude)

    def record(self, kind: str, chosen=None, *, stimuli: bool = True, **data) -> None:
        """Dodaje wpis; słowniki pod kluczem options mają nazwy do ukrycia."""
        try:
            row = {
                "t": time.time(),
                "tick": getattr(self._brain, "tick_count", None),
                "kind": kind,
                "chosen": self.name(chosen) if isinstance(chosen, str) else chosen,
            }
            if stimuli:
                with self._lock:
                    taken, self._stimuli = self._stimuli, {}
                row["stimuli"] = taken
            row.update(data)
            self._queue.put_nowait(row)
        except queue.Full:
            self._dropped += 1
        except Exception:
            log.exception("Nie udało się dodać wpisu do dziennika decyzji")

    def start(self, **info) -> None:
        self.record("start", schema=SCHEMA, stimuli=False, **info)

    def attach(self, brain) -> None:
        """Podsłuchuje wywołania mózgu, nie zmieniając ich argumentów ani wyników."""
        self._brain = brain
        inject, guided = brain.inject, brain.inject_action_guided_sensory
        choose, token = brain.choose_option, brain.choose_token
        burst, voice = brain.rare_burst, brain.voice_action_decision

        def log_inject(key, magnitude=1.0, *args, **kwargs):
            self.stimulus(key, magnitude)
            return inject(key, magnitude, *args, **kwargs)

        def log_guided(action, key, magnitude, *args, **kwargs):
            self.stimulus(f"{key}->{action}", magnitude)
            return guided(action, key, magnitude, *args, **kwargs)

        def log_choose(cues, *args, **kwargs):
            winner, scores = choose(cues, *args, **kwargs)
            self.record(
                "option",
                winner,
                options={
                    self.name(k): [float(cues[k]), float(scores[k])] for k in cues
                },
            )
            return winner, scores

        def log_token(rows, *args, **kwargs):
            winner = token(rows, *args, **kwargs)
            weight = max((w for t, w in rows if t == winner), default=None)
            # Miejsce słowa na liście częstości zamiast samego słowa.
            rank = (
                None if weight is None else 1 + sum(1 for _, w in rows if w > weight)
            )
            self.record("token", rank, stimuli=False, offered=len(rows))
            return winner

        def log_burst(key, probability):
            fired = burst(key, probability)
            self.record(
                "rare_burst", bool(fired), stimuli=False,
                key=self.name(key), probability=float(probability),
            )
            return fired

        def log_voice(**kwargs):
            result = voice(**kwargs)
            self.record(
                "voice_action",
                result["action"],
                connected=bool(kwargs.get("connected")),
                candidates=result["candidates"],
                margin=result["raw_winner_margin"],
                tie_break=result["tie_break"],
                tie_margin=result["tie_evidence_margin"],
            )
            return result

        brain.inject = log_inject
        brain.inject_action_guided_sensory = log_guided
        brain.choose_option = log_choose
        brain.choose_token = log_token
        brain.rare_burst = log_burst
        brain.voice_action_decision = log_voice

    def _write_loop(self) -> None:
        handle, day, stop = None, None, False
        while not stop:
            rows = [self._queue.get()]
            time.sleep(0.0 if rows[0] is None else 0.5)
            while True:
                try:
                    rows.append(self._queue.get_nowait())
                except queue.Empty:
                    break
            for row in rows:
                if row is None:
                    stop = True
                    continue
                # Każdy wpis osobno: jeden zły nie może zabrać pozostałych.
                try:
                    today = datetime.fromtimestamp(row["t"]).strftime("%Y%m%d")
                    if today != day:
                        path = self.folder / f"decyzje-{today}.jsonl"
                        fresh = path.open("a", encoding="utf-8")
                        if handle is not None:
                            handle.close()
                        handle, day = fresh, today
                    row["run"] = self.run
                    if self._dropped:
                        row["dropped_before"], self._dropped = self._dropped, 0
                    handle.write(json.dumps(_round(row), ensure_ascii=False) + "\n")
                except Exception:
                    log.exception("Nie udało się zapisać wpisu dziennika decyzji")
            try:
                if handle is not None:
                    handle.flush()
            except Exception:
                log.exception("Nie udało się zapisać dziennika decyzji")
        if handle is not None:
            handle.close()

    def close(self) -> None:
        if self._thread.is_alive():
            self._queue.put(None)
            self._thread.join(timeout=5)


def _round(value):
    if isinstance(value, dict):
        return {str(k): v if k == "t" else _round(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_round(v) for v in value]
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    return round(float(value), 6)


def run_info() -> list[str]:
    """Nagłówek przebiegu (commit, sumy kontrolne) przekazany przez launcher."""
    return [x for x in os.environ.get("MUCHA_RUN_INFO", "").splitlines() if x]
