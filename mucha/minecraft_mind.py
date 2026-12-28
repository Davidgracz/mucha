"""Mucha w Minecrafcie: zamienia zmysły z gry na bodźce, a wybór sieci na polecenia.

Ten plik niczego nie wybiera sam. Ustala tylko, jak silny jest bodziec (gracz
bliżej = silniejszy), a co z nim zrobić, rozstrzyga connectome: choose_option
dla ruchu, "speak" kontra "stay" dla mowy. Ucieczka to dwa głosowania sieci: czy
uciekać i dokąd. Gdy sieć milczy, nie ma polecenia.

Poza siecią zostają tylko przerwy między decyzjami i zasięg zmysłów.

Wiadomości od moda (minecraft/README.md opisuje wszystkie pola):
  {"type": "senses", ...}                                 co kilka sekund i po uderzeniu
  {"type": "chat", "id": uuid, "name": nick, "text": ...}  publiczny czat
Polecenia do moda: stay, land, fly_to, approach, say, bubble.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import re
import time
import uuid
from collections import OrderedDict, deque
from types import SimpleNamespace

log = logging.getLogger("mucha.minecraft")

WHERE = "Minecraft"
RANGE = 32.0            # tak daleko mod widzi graczy
MONSTER_RANGE = 12.0
FIRE_RANGE = 5.0
MAX_PLAYERS = 8
MAX_WAITING_CHAT = 30
MAX_CHAT = 256          # tyle znaków mieści czat w grze
MAX_NAMES = 500

DIRECTIONS = (
    "ahead", "ahead-right", "right", "back-right",
    "back", "back-left", "left", "ahead-left",
)

# Siły bodźców dobrane pomiarami na prawdziwej sieci (28.12.2026, ok. 3000
# wyborów). Tło musi być słabe: kilka mocnych bodźców naraz zagłusza się
# nawzajem i wtedy nawet silny strach prawie nigdy nie wygrywał.
STAY = 0.6
KEEP = 1.2              # w locie: leć dalej tam, gdzie lecisz
LAND = 0.4
LAND_NIGHT = 0.3
LAND_RAIN = 0.3
PLACE = 0.1
PLAYER_FAR = 0.2
PLAYER_NEAR = 0.4
FOOD = 0.4
FLEE = 1.5
REFUGE = 1.0            # miejsce najdalej od zagrożenia, reszta słabiej


def player_id(value) -> int | None:
    """Stała liczba dla gracza, w pamięci Muchy traktowana jak ID z Discorda.

    Zaczyna się od 2**62, a ID Discorda dojdą tam dopiero około 2050 roku,
    więc gracz nigdy nie zostanie pomylony z kimś z Discorda.
    """
    try:
        raw = uuid.UUID(str(value)).bytes
    except ValueError:
        return None
    digest = int.from_bytes(hashlib.sha256(b"minecraft:" + raw).digest()[:8], "big")
    return 2**62 | (digest & (2**62 - 1))


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        value = float(value)
    except OverflowError:
        return None
    return value if math.isfinite(value) else None


def _point(row) -> tuple[float, float, float] | None:
    if not isinstance(row, dict):
        return None
    point = tuple(_number(row.get(axis)) for axis in "xyz")
    return None if None in point else point


def _rows(value) -> list[dict]:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def _closeness(distance: float, limit: float) -> float:
    return max(0.0, min(1.0, 1.0 - distance / limit))


class Scene:
    """Jeden odczyt zmysłów, sprawdzony i przeliczony na siły od 0 do 1."""

    def __init__(self, data: dict):
        self.busy = data.get("busy") is True
        self.hurt = data.get("hurt") is True
        self.night = data.get("night") is True
        self.rain = data.get("rain") is True
        self.players: dict[int, dict] = {}
        for row in _rows(data.get("players"))[:MAX_PLAYERS]:
            who, distance = player_id(row.get("id")), _number(row.get("distance"))
            if who is None or distance is None:
                continue
            self.players[who] = {
                "uuid": str(row["id"]),
                "name": str(row.get("name") or "gracz")[:40],
                "near": _closeness(distance, RANGE),
                "food": row.get("food") is True,
            }
        self.places = {
            row["key"]: point
            for row in _rows(data.get("places"))
            if row.get("key") in DIRECTIONS and (point := _point(row)) is not None
        }
        self.monster = self.fire = 0.0
        self.threats: list[tuple[float, float, float]] = []
        for row in _rows(data.get("threats"))[:16]:
            point, distance = _point(row), _number(row.get("distance"))
            if point is None or distance is None:
                continue
            self.threats.append(point)
            if row.get("kind") == "fire":
                self.fire = max(self.fire, _closeness(distance, FIRE_RANGE))
            elif row.get("kind") == "monster":
                self.monster = max(self.monster, _closeness(distance, MONSTER_RANGE))

    @property
    def danger(self) -> float:
        return 1.0 if self.hurt else max(self.monster, self.fire)

    def refuges(self) -> dict[str, float]:
        """Dokąd uciekać: im dalej od zagrożenia, tym silniejszy bodziec."""
        safety = {
            key: min((math.dist(place, x) for x in self.threats), default=1.0)
            for key, place in self.places.items()
        }
        low, high = min(safety.values()), max(safety.values())
        return {
            f"minecraft:place:{key}": REFUGE * (value - low) / (high - low)
            if high - low > 1e-6 else PLACE
            for key, value in safety.items()
        }

    def options(self) -> dict[str, float]:
        """Każda możliwość jako bodziec. Strach tłumi wszystko poza ucieczką."""
        calm = 1.0 - self.danger
        cues = {
            "minecraft:stay": STAY,
            "minecraft:land": LAND + LAND_NIGHT * self.night + LAND_RAIN * self.rain,
        }
        if self.busy:
            cues["minecraft:keep"] = KEEP
        for who, player in self.players.items():
            cues[f"minecraft:player:{who}"] = (
                PLAYER_FAR
                + (PLAYER_NEAR - PLAYER_FAR) * player["near"]
                + FOOD * player["food"]
            )
        for key in self.places:
            cues[f"minecraft:place:{key}"] = PLACE
        cues = {key: value * calm for key, value in cues.items()}
        if self.danger > 0.0 and self.places:
            cues["minecraft:flee"] = FLEE * self.danger
        return cues


class MinecraftMind:
    def __init__(self, client):
        self.client = client
        self.names: OrderedDict[int, str] = OrderedDict()
        self._chat: deque = deque(maxlen=MAX_WAITING_CHAT)
        self._senses: dict | None = None
        self._wake = asyncio.Event()
        self._task: asyncio.Task | None = None
        self._felt: dict[str, float] = {}
        self._context = ""
        self._last_reply = -math.inf
        self._last_speech_try = -math.inf
        self._players = 0
        self._last_choice = ""

    # ---- odbiór: nigdy nie czeka na mózg, bo wstrzymałby most ----------------

    async def receive(self, data: dict) -> None:
        if data["type"] == "senses":
            self._senses = data  # liczy się tylko najświeższy odczyt
        elif data["type"] == "chat":
            self._chat.append(data)
        else:
            return
        self._wake.set()

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def _run(self) -> None:
        # Liczone z góry w tle, żeby pierwsza decyzja nie zatrzymała Discorda.
        await asyncio.to_thread(
            self.client.brain.prepare_options,
            ["minecraft:" + x for x in ("stay", "keep", "land", "flee")]
            + [f"minecraft:place:{key}" for key in DIRECTIONS],
        )
        while True:
            await self._wake.wait()
            self._wake.clear()
            while self._chat or self._senses is not None:
                try:
                    if self._chat:
                        await self._hear(self._chat.popleft())
                    else:
                        senses, self._senses = self._senses, None
                        await self._feel(Scene(senses))
                except Exception:
                    log.exception("Błąd obsługi bodźca z Minecrafta")
                await asyncio.sleep(0)

    # ---- podgląd -------------------------------------------------------------

    def name(self, who: int) -> str | None:
        return self.names.get(who)

    def _meet(self, who: int, name: str) -> None:
        self.names[who] = name
        self.names.move_to_end(who)
        while len(self.names) > MAX_NAMES:
            self.names.popitem(last=False)

    def status(self) -> dict | None:
        bridge = self.client.minecraft
        if bridge is None or not bridge.connected:
            return None
        return {"players": self._players, "choice": self._last_choice}

    # ---- zmysły i ruch ---------------------------------------------------------

    def _sense(self, key: str, level: float) -> None:
        """Nowy bodziec jest silny, a trwający bez zmian słabnie (przyzwyczajenie)."""
        before = self._felt.get(key, 0.0)
        if level <= 0.0:
            self._felt.pop(key, None)
            return
        self._felt[key] = level
        self.client.brain.inject(
            key, level if abs(level - before) >= 0.25 else 0.15 * level
        )

    def _inject(self, scene: Scene) -> None:
        near = {f"minecraft:near:{who}" for who in scene.players}
        for key in [k for k in self._felt if k.startswith("minecraft:near:")]:
            if key not in near:
                del self._felt[key]
        for who, player in scene.players.items():
            self._sense(f"minecraft:near:{who}", 0.2 + 0.4 * player["near"])
            self.client.brain.activate_user_memory(who, 0.08)
        self._sense(
            "minecraft:food", 0.6 * any(p["food"] for p in scene.players.values())
        )
        self._sense("minecraft:night", 0.4 * scene.night)
        self._sense("minecraft:rain", 0.4 * scene.rain)
        self._sense("minecraft:fire", scene.fire)
        self._sense("minecraft:monster", scene.monster)
        if scene.hurt:  # każde uderzenie boli od nowa
            self.client.brain.inject("minecraft:hurt", 1.2, 128)

    async def _feel(self, scene: Scene) -> None:
        client = self.client
        self._players = len(scene.players)
        for who, player in scene.players.items():
            self._meet(who, player["name"])
        if client.paused:
            return
        refuge = None
        async with client._brain_lock:
            self._inject(scene)
            client.brain.step(client.cfg.brain.steps_per_event)
            winner, _ = client.brain.choose_option(scene.options())
            if winner == "minecraft:flee":
                refuge, _ = client.brain.choose_option(scene.refuges())
        if winner is not None:
            await self._move(winner, refuge, scene)
        await self._maybe_talk(scene)

    async def _move(self, winner: str, refuge: str | None, scene: Scene) -> None:
        send = self.client.minecraft.send
        kind, _, target = winner.removeprefix("minecraft:").partition(":")
        if kind == "player":
            player = scene.players[int(target)]
            self._last_choice = f"leci do: {player['name']}"
            await send("approach", player=player["uuid"])
        elif kind == "keep":
            return
        elif kind in ("place", "flee"):
            if kind == "flee":
                if refuge is None:
                    return
                target = refuge.rpartition(":")[2]
            self._last_choice = "ucieka" if kind == "flee" else "zwiedza"
            x, y, z = scene.places[target]
            await send("fly_to", x=x, y=y, z=z)
        else:
            self._last_choice = "siada" if kind == "land" else "zostaje"
            await send(kind)

    # ---- rozmowa ---------------------------------------------------------------

    async def _hear(self, data: dict) -> None:
        client = self.client
        who, text = player_id(data.get("id")), data.get("text")
        if client.paused or who is None or not isinstance(text, str) or not text.strip():
            return
        text = text[:MAX_CHAT]
        name = str(data.get("name") or "gracz")[:40]
        self._meet(who, name)
        mentioned = bool(re.search(r"\bmucha\b", text.lower()))
        self._context = text
        client.language.learn(text)
        client.live.talk(
            "czyta", text, who=name, where=WHERE, note="zawołał ją" if mentioned else ""
        )
        client._last_brain_event = f"MINECRAFT • {name}" + (" • mention" if mentioned else "")
        async with client._brain_lock:
            client.brain.inject_text(text, who, mentioned)
            client.brain.step(client.cfg.brain.steps_per_event)
            reply = self._words("minecraft-chat", self._last_reply,
                                client.cfg.language.reply_cooldown_seconds)
        if reply and await self._say(reply):
            self._last_reply = time.monotonic()

    async def _maybe_talk(self, scene: Scene) -> None:
        """Odzywa się sama z siebie, z tym samym rytmem i potrzebą co na głosowym."""
        client = self.client
        now = time.monotonic()
        if now - self._last_speech_try < max(1.0, client.cfg.voice.tts_interval_seconds):
            return
        self._last_speech_try = now
        # Bez graczy potrzeba mówienia rośnie, ale nie ma do kogo mówić.
        audience = [SimpleNamespace(bot=False) for _ in scene.players]
        drive = client._speech_drive(WHERE, audience)
        if not audience:
            return
        async with client._brain_lock:
            client.brain.inject("minecraft:speech-opportunity", 0.18, 64)
            if drive:
                client.brain.inject_action_guided_sensory(
                    "speak", "minecraft:speech-drive", drive
                )
            client.brain.step(1)
            text = self._words("minecraft")
        if text:
            await self._say(text)

    def _words(self, source: str, last: float = -math.inf, cooldown: float = 0.0) -> str | None:
        """Pyta sieć, czy mówić, i układa zdanie. Tylko pod _brain_lock."""
        client = self.client
        scores = client.brain.action_scores()
        wins = client._speech_wins(
            scores, client.cfg.behavior.speak_threshold, source
        )
        if not wins or not client.language.ready() or time.monotonic() - last < cooldown:
            return None
        text, _ = client.language.generate(
            context=self._context,
            arousal=scores["explore"],
            brain_word_score=client.brain.language_word_score,
            brain_word_feedback=client._brain_word_feedback,
            chooser=client._choose_token,
        )
        text = (text or "")[:MAX_CHAT].strip()
        if text:
            client.brain.mark_language_output(text)
        return text or None

    async def _say(self, text: str) -> bool:
        client = self.client
        if not await client.minecraft.send("say", text=text):
            return False
        client._note_speech(WHERE)
        client._last_brain_action = f"MINECRAFT → {text[:80]}"
        client.live.talk("pisze", text, where=WHERE)
        client._record_action("speak", f"{WHERE}: {text[:120]}")
        return True
