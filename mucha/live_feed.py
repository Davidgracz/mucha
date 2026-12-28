"""Podgląd na żywo: co Mucha czyta, słyszy, pisze i mówi oraz jakie dostaje bodźce.

Tylko obserwuje: nie zmienia stanu mózgu i nie używa jego generatora losowego.
Trzyma ostatnie wpisy w pamięci procesu. Zawierają treść rozmów, więc nie wolno
ich zapisywać na dysk ani pokazywać na publicznych stronach panelu.
"""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from typing import Callable

MAX_TALK = 300
MAX_BATCHES = 2000
MAX_TEXT = 500
QUIET_SECONDS = 0.7   # tyle ciszy zamyka paczkę bodźców
BATCH_SECONDS = 2.0   # paczka nigdy nie trwa dłużej

_ID = re.compile(r"\d{15,}")

# (początek klucza, grupa, opis); {0} to nazwa ostatniego ID w kluczu.
# Kolejność ma znaczenie: wygrywa pierwszy pasujący wpis.
_LABELS = (
    ("internal:time", "tlo", "upływ czasu"),
    ("voice:guild:", "tlo", "rozgląda się po kanałach"),
    ("voice:tts-opportunity", "tlo", "może teraz coś powiedzieć"),
    ("voice:context:", "tlo", "swoje położenie: na kanale czy poza, ile osób, jak długo"),
    ("voice:speech-drive", "potrzeby", "potrzeba mówienia"),
    ("text:mention-self", "czat", "ktoś ją zawołał"),
    ("mention-self", "czat", "ktoś ją zawołał"),
    ("text:any", "czat", "wiadomość"),
    ("text:question", "czat", "pytanie"),
    ("text:exclamation", "czat", "wykrzyknik"),
    ("text:loud", "czat", "KRZYK WIELKIMI LITERAMI"),
    ("voice:speech-heard", "glos", "słyszy mowę"),
    ("voice:speech:user:", "glos", "głos: {0}"),
    ("voice-user:", "ludzie", "ktoś zmienił kanał: {0}"),
    ("voice-change:", "ludzie", "ruch na kanałach głosowych"),
    ("social:familiar-user", "ludzie", "ktoś znajomy{: 0}"),
    ("social:liked-user", "ludzie", "ktoś lubiany{: 0}"),
    ("social:disliked-user", "ludzie", "ktoś nielubiany{: 0}"),
    ("social:user-stayed", "ludzie", "ktoś z nią został{: 0}"),
    ("social:user-continued-conversation", "ludzie", "ktoś ciągnie rozmowę{: 0}"),
    ("social:user-mentioned-me", "ludzie", "ktoś o niej mówi{: 0}"),
    ("social:repeated-positive-contact", "ludzie", "kolejny miły kontakt{: 0}"),
    ("internal:predator", "strach", "Chaser jest blisko"),
    ("voice:predator", "strach", "Chaser na kanale"),
    ("predator:", "strach", "ucieczka przed Chaserem"),
    ("voice:danger-channel", "strach", "niebezpieczny kanał"),
    ("voice:deadly-channel", "strach", "kanał, na którym dopadł ją Chaser"),
    ("internal:panic-scream", "strach", "krzyk paniki"),
    ("voice:panic-scream", "strach", "krzyk paniki"),
    ("internal:threat", "strach", "za długo w jednym miejscu"),
    ("voice:threat", "strach", "za długo w jednym miejscu"),
    ("internal:homeostasis:exploration", "potrzeby", "ciekawość"),
    ("exploration-drive", "potrzeby", "ciekawość"),
    ("internal:habituation", "potrzeby", "znudzenie kanałem"),
    ("habituation-change", "potrzeby", "znudzenie kanałem"),
    ("social-drive", "potrzeby", "potrzeba towarzystwa"),
    ("voice:social-drive", "potrzeby", "potrzeba towarzystwa"),
    ("reward-opportunity", "potrzeby", "liczy na nagrodę"),
    ("voice:reward-opportunity", "potrzeby", "liczy na nagrodę"),
    ("episodic-recall", "potrzeby", "wspomnienie podobnej sytuacji"),
    ("minecraft:near:", "gra", "gracz w pobliżu: {0}"),
    ("minecraft:food", "gra", "ktoś trzyma coś słodkiego"),
    ("minecraft:night", "gra", "noc"),
    ("minecraft:rain", "gra", "deszcz"),
    ("minecraft:hurt", "strach", "ktoś ją uderzył albo się zraniła"),
    ("minecraft:monster", "strach", "potwór w pobliżu"),
    ("minecraft:fire", "strach", "ogień w pobliżu"),
    ("minecraft:enemy", "strach", "w pobliżu ktoś, kogo nie lubi"),
    ("minecraft:fed", "ludzie", "nakarmił ją w grze{: 0}"),
    ("minecraft:petted", "ludzie", "pogłaskał ją w grze{: 0}"),
    ("minecraft:beaten", "strach", "uderzył ją w grze{: 0}"),
    ("minecraft:killed", "strach", "zabił ją w grze{: 0}"),
    ("social:user-avoids-me", "ludzie", "ktoś jest dla niej niemiły{: 0}"),
    ("social:repeated-rejection", "ludzie", "ktoś znowu jest niemiły{: 0}"),
    ("internal:social-failure", "ludzie", "przykrość od ludzi"),
    ("minecraft:speech-drive", "potrzeby", "potrzeba mówienia w grze"),
    ("minecraft:speech-opportunity", "tlo", "może teraz coś powiedzieć"),
    ("internal:self-repeat", "potrzeby", "zauważyła, że się powtarza"),
    ("internal:rare-audio", "potrzeby", "rzadki dźwięk"),
    ("voice:rare-audio", "potrzeby", "rzadki dźwięk"),
)


_REWARDS = {
    "minecraft_feed": "karmienie w grze",
    "minecraft_pet": "głaskanie w grze",
    "minecraft_hit": "uderzenie w grze",
    "minecraft_kill": "śmierć z ręki gracza",
    "minecraft_harm": "zraniła się w grze",
}


def describe(key: str, name: Callable[[int], str | None]) -> tuple[str, str]:
    """Zamienia klucz bodźca na grupę i opis po polsku."""
    for prefix in ("text:word:", "text:pair:"):
        if key.startswith(prefix):
            words = key[len(prefix):]
            if prefix == "text:pair:":
                return "czat", f"para słów „{words.replace('|', ' ')}”"
            return "czat", f"słowo „{words}”"
    ids = _ID.findall(key)
    who = (name(int(ids[-1])) or "nieznane") if ids else ""
    for prefix, group, label in _LABELS:
        if key.startswith(prefix):
            return group, label.replace("{0}", who).replace(
                "{: 0}", f": {who}" if who else ""
            )
    return "inne", _ID.sub(lambda m: name(int(m.group())) or "?", key)


class LiveFeed:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._talk: deque = deque(maxlen=MAX_TALK)
        self._batches: deque = deque(maxlen=MAX_BATCHES)
        self._open: dict | None = None
        self._seq = 0
        # Po restarcie numery zaczynają się od nowa, więc strona musi to poznać.
        self.run = f"{time.time():.3f}"

    def talk(self, kind: str, text: str, *, who: str = "", where: str = "",
             note: str = "") -> None:
        """kind: czyta, slyszy, pisze, mowi albo reaguje."""
        with self._lock:
            self._seq += 1
            self._talk.append({
                "seq": self._seq, "t": time.time(), "kind": kind,
                "text": str(text)[:MAX_TEXT], "who": str(who),
                "where": str(where), "note": note,
            })

    def stimulus(self, key: str, magnitude: float, action: str = "",
                 now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._lock:
            self._close(now)
            if self._open is None:
                self._open = {"t": now, "last": now, "items": {}}
            row = self._open["items"].setdefault((str(key), action), [0, 0.0])
            row[0] += 1
            row[1] += float(magnitude)
            self._open["last"] = now

    def reward(self, amount: float, source: str) -> None:
        self.stimulus(f"reward:{source}", amount)

    def _close(self, now: float) -> None:
        batch = self._open
        if batch is None or (
            now - batch["last"] < QUIET_SECONDS and now - batch["t"] < BATCH_SECONDS
        ):
            return
        self._seq += 1
        self._batches.append({"seq": self._seq, "t": batch["t"], "items": batch["items"]})
        self._open = None

    def attach(self, brain) -> None:
        """Podsłuchuje bodźce, nie zmieniając argumentów ani wyników."""
        inject, guided = brain.inject, brain.inject_action_guided_sensory

        def live_inject(key, magnitude=1.0, *args, **kwargs):
            self.stimulus(key, magnitude)
            return inject(key, magnitude, *args, **kwargs)

        def live_guided(action, key, magnitude, *args, **kwargs):
            self.stimulus(key, magnitude, action)
            return guided(action, key, magnitude, *args, **kwargs)

        brain.inject = live_inject
        brain.inject_action_guided_sensory = live_guided

    def snapshot(self, since: int, name: Callable[[int], str | None],
                 now: float | None = None) -> dict:
        now = time.time() if now is None else now
        with self._lock:
            self._close(now)
            talk = [dict(x) for x in self._talk if x["seq"] > since]
            batches = [x for x in self._batches if x["seq"] > since]
            seq = self._seq
        rows = []
        for batch in batches:
            merged: dict[tuple, list] = {}
            for (key, action), (count, total) in batch["items"].items():
                if key.startswith("reward:"):
                    word = "nagroda" if total >= 0 else "kara"
                    group, label = "nagrody", f"{word}: {_REWARDS.get(key[7:], key[7:])}"
                else:
                    group, label = describe(key, name)
                row = merged.setdefault((group, label, action), [0, 0.0])
                row[0] += count
                row[1] += total
            rows.append({
                "seq": batch["seq"], "t": batch["t"],
                "items": [
                    {"group": g, "label": label, "action": a, "n": n, "sum": round(s, 3)}
                    for (g, label, a), (n, s) in merged.items()
                ],
            })
        return {"run": self.run, "seq": seq, "now": now, "talk": talk, "stimuli": rows}
