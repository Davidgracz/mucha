"""Poprawki czterech błędów voice w discord.py 2.7.1.

Nie zmieniają żadnych decyzji Muchy, tylko warstwę połączenia:

1. Po zmianie kanału wątek SocketReader czekał do 30 s na starym gnieździe UDP,
   więc przez ten czas Mucha nic nie słyszała i nie mogła mówić.
2. Po ponownym połączeniu zostawała ustawiona flaga ``_disconnected`` i następna
   zwykła zmiana kanału była traktowana jak wyrzucenie z voice.
3. Wyjście z voice nie anulowało zaplanowanego powrotu po zerwaniu połączenia,
   więc bot wracał na kanał już po wyjściu.
4. Przerwa przed powrotem po zerwaniu rosła przy każdym zerwaniu (do 17 minut)
   i malała dopiero po 34 minutach spokoju, więc bot zawieszał się coraz dłużej.
"""

from __future__ import annotations

import logging
import select

import discord
from discord import voice_state

log = logging.getLogger("mucha")

SUPPORTED_VERSIONS = {"2.7.1"}
SELECT_TIMEOUT_SECONDS = 0.25
BACKOFF_RESET_SECONDS = 15.0
BACKOFF_MAX_EXPONENT = 4


def _do_run(self) -> None:
    # Jak w discord.py, ale z krótkim select: nowe gniazdo jest zauważane od razu.
    while not self._end.is_set():
        if not self._running.is_set():
            self._running.wait()
            continue

        sock = self.state.socket
        try:
            readable, _, _ = select.select([sock], [], [], SELECT_TIMEOUT_SECONDS)
        except (ValueError, TypeError, OSError):
            # Gniazdo jest zamknięte albo chwilowo nie istnieje.
            self._end.wait(0.01)
            continue

        if not readable:
            continue

        try:
            data = sock.recv(2048)
        except OSError:
            continue

        for callback in list(self._callbacks):
            try:
                callback(data)
            except Exception:
                log.exception("Błąd odbioru pakietu voice")


class VoiceBackoff(voice_state.ExponentialBackoff):
    """Pierwsza przerwa do 2 s; rośnie (do 16 s) tylko przy zerwaniach raz za razem."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._max = BACKOFF_MAX_EXPONENT
        self._reset_time = BACKOFF_RESET_SECONDS


def apply() -> bool:
    """Zakłada poprawki raz; dla nieznanej wersji discord.py nic nie rusza."""
    state_cls = voice_state.VoiceConnectionState
    if getattr(state_cls, "_mucha_voice_fix", False):
        return True
    if discord.__version__ not in SUPPORTED_VERSIONS:
        log.warning(
            "Poprawki voice pominięte: discord.py %s nie było sprawdzone",
            discord.__version__,
        )
        return False

    original_connect = state_cls._connect

    async def _connect(self, *args, **kwargs) -> None:
        await original_connect(self, *args, **kwargs)
        self._disconnected.clear()

    original_disconnect = state_cls.disconnect

    async def disconnect(self, *, force=True, cleanup=True, wait=False) -> None:
        # Po zerwaniu połączenia czeka zaplanowany powrót (nawet kilkadziesiąt
        # sekund). Bez anulowania bot po wyjściu sam wracał na kanał i tam zostawał.
        if (
            cleanup
            and (force or self.is_connected())
            and self._runner is not None
            and not self._inside_runner()
        ):
            self._runner.cancel()
            self._runner = None
        await original_disconnect(self, force=force, cleanup=cleanup, wait=wait)

    voice_state.ExponentialBackoff = VoiceBackoff
    voice_state.SocketReader._do_run = _do_run
    state_cls._connect = _connect
    state_cls.disconnect = disconnect
    state_cls._mucha_voice_fix = True
    return True
