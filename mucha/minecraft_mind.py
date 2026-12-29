"""Mucha w Minecrafcie: zamienia zmysły z gry na bodźce, a wybór sieci na polecenia.

Ten plik niczego nie wybiera sam. Ustala tylko, jak silny jest bodziec (gracz
bliżej = silniejszy), a co z nim zrobić, rozstrzyga connectome: choose_option
dla ruchu, "speak" kontra "stay" dla mowy. Ucieczka to dwa głosowania sieci: czy
uciekać i dokąd. Tak samo wybiera, czy zjeść to, co podaje gracz. Gdy sieć milczy,
nie ma polecenia.

Tak działa control = "options". Przy control = "neurons" nie ma listy możliwości:
gra pobudza prawdziwe neurony zmysłów, a ruch i jedzenie odczytuje się z neuronów
ruchu (fly_circuits.py). Mowa i pamięć osób działają w obu trybach tak samo.

Karmienie, głaskanie i uderzenia uczą tym samym mechanizmem co na Discordzie:
zmieniają pamięć danej osoby w sieci i jej sympatię. Sympatia wraca potem jako
siła bodźca: do lubianego gracza ciągnie mocniej, a nielubiany budzi strach.

Poza siecią zostają tylko przerwy między decyzjami i zasięg zmysłów.

Wiadomości od moda (minecraft/README.md opisuje wszystkie pola):
  {"type": "senses", ...}                                 co kilka sekund i po uderzeniu
  {"type": "chat", "id": uuid, "name": nick, "text": ...}  publiczny czat
  {"type": "touch", "kind": offer|fed|pet|hit|kill, "id": uuid, "name": nick}
  {"type": "link", "id": uuid, "name": nick}               prośba o kod
  {"type": "vision", ...}  co 0,2 s, tylko gdy mózg o to prosi poleceniem look
Polecenia do moda: stay, land, fly_to, approach, say, bubble, eat, emote,
link_code, linked, look, steer, voice.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import re
import secrets
import time
import uuid
from collections import OrderedDict, deque
from pathlib import Path
from types import SimpleNamespace
from typing import Callable

from . import minecraft_voice
from .fly_circuits import ESCAPE_Z, TAKEOFF_Z, FlyCircuits, Movement
from .fly_eyes import Image
from .minecraft_senses import BODY, STRONGEST, ahead, blood_sugar, feel, see, smell_and_hear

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
LIKED = 0.5             # dodatek przy pełnej sympatii
EAT_FULL = 0.2
EAT_HUNGRY = 0.8        # tyle więcej, gdy dawno nie jadła
REFUSE = 0.4
MEAL = 0.5              # tyle cukru we krwi daje jeden posiłek
FLYING_SECONDS = 240.0  # na tyle lotu starcza pełny brzuch
SITTING_SECONDS = 480.0
REFUGE = 1.0            # miejsce najdalej od zagrożenia, reszta słabiej


# Nauka: (nazwa zdarzenia, bodziec, sympatia, nagroda albo kara dla sieci).
# Skala jak na Discordzie: reakcja to 0.08, a wzmianka 0.01.
FED = ("MINECRAFT_FEED", "minecraft:fed", 0.05, 0.12)
PETTED = ("MINECRAFT_PET", "minecraft:petted", 0.02, 0.05)
HIT = ("MINECRAFT_HIT", "minecraft:beaten", 0.06, 0.12)
KILLED = ("MINECRAFT_KILL", "minecraft:killed", 0.15, 0.25)
LEARNING_SECONDS = 60.0  # tak długo nagroda dotyczy ostatniej czynności

# Tryb neuronów
LOOK_SECONDS = 10       # na tyle jedna prośba włącza wzrok w modzie
BLIND_SECONDS = 2.0     # tak długo bez obrazu mod uznajemy za starszy
TASTE_SECONDS = 6.0     # tyle trwa próbowanie; ssawka rusza po ok. 2 s
PET_SECONDS = 1.0
SWALLOW_SECONDS = 3.0
TOUCH = 1.0             # z tylu kratek dotyka jedzenia, które leży w świecie
SMELL_RANGE = 8.0
HIT_LOOKS = 10           # tyle spojrzeń (ok. 2 s) po ciosie trafia do dziennika
SWEET_PULL = 1.0        # o tyle mocniej ciągnie ją do słodkiego przy pełnym apetycie
VOICE_SECONDS = 1.0     # tak długo słyszy czyjąś wiadomość

CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # bez podobnych do siebie
CODE_LENGTH = 6
CODE_SECONDS = 600.0
CODE_TRIES = 5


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

    def __init__(
        self,
        data: dict,
        who_is: Callable[[object], int | None] = player_id,
        affinity: Callable[[int], float] = lambda who: 0.0,
        avoid: float = -0.35,
    ):
        self.busy = data.get("busy") is True
        self.hurt = data.get("hurt") is True
        self.night = data.get("night") is True
        self.rain = data.get("rain") is True
        self.players: dict[int, dict] = {}
        for row in _rows(data.get("players"))[:MAX_PLAYERS]:
            who, distance = who_is(row.get("id")), _number(row.get("distance"))
            if who is None or distance is None:
                continue
            self.players[who] = {
                "uuid": str(row["id"]),
                "name": str(row.get("name") or "gracz")[:40],
                "near": _closeness(distance, RANGE),
                "food": row.get("food") is True,
                "affinity": max(-1.0, min(1.0, float(affinity(who)))),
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
        # Kogoś, kto ją krzywdził, boi się tym mocniej, im bliżej podejdzie.
        self.enemy = max(
            (-p["affinity"] * p["near"] for p in self.players.values()
             if p["affinity"] <= avoid),
            default=0.0,
        )

    @property
    def danger(self) -> float:
        return 1.0 if self.hurt else max(self.monster, self.fire, self.enemy)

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
            feeling = player["affinity"]
            cue = (
                PLAYER_FAR
                + (PLAYER_NEAR - PLAYER_FAR) * player["near"]
                + FOOD * player["food"]
            )
            cues[f"minecraft:player:{who}"] = (
                cue + LIKED * feeling if feeling >= 0.0 else cue * (1.0 + feeling)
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
        self._links = client.language.minecraft_links()
        self._codes: dict[str, tuple[int, str, str, float]] = {}
        self._tries: dict[int, deque] = {}
        self._touches: deque = deque(maxlen=MAX_WAITING_CHAT)
        self._energy, self._burned = 0.0, time.monotonic()  # cukier we krwi 0..1
        self._last_harm = -math.inf
        # Ostatnia czynność w grze: tego dotyczy nagroda albo kara.
        self._act: tuple[str | None, tuple, float] | None = None

        self._neurons = client.cfg.minecraft.control == "neurons"
        self._circuits: FlyCircuits | None = None
        self._flight: asyncio.Task | None = None
        self._vision: dict | None = None
        self._pending_hurt: tuple[float, float] | None = None
        self._hit: dict | None = None  # cios, którego skutek jeszcze zapisujemy
        self._alarm: tuple[float, float, bool] | None = None  # neurony ucieczki przy ostatnim spojrzeniu
        self._eyes = asyncio.Event()
        self._seen = -math.inf
        self._taste: dict | None = None
        self._ahead = (0.0, 0.0)
        self._scents: dict[int, list[str]] = {}
        self._petted = -math.inf
        self._swallowed = -math.inf
        self._called = -math.inf
        self._doing = ""

        # Głos przez Simple Voice Chat
        self._heard = False  # mod mówi, czy ktoś z voice chatem jest w zasięgu
        self._voice: asyncio.Task | None = None
        self._voice_number = 0
        self._talking_until = -math.inf

    # ---- odbiór: nigdy nie czeka na mózg, bo wstrzymałby most ----------------

    async def receive(self, data: dict) -> None:
        if data["type"] == "senses":
            self._senses = data  # liczy się tylko najświeższy odczyt
            self._heard = data.get("voice") is True
        elif data["type"] == "vision":
            self._vision, self._seen = data, time.monotonic()
            # Klatki można zastępować. Kierunek ostatniego ciosu czeka na odczyt.
            if self._neurons:
                if self.client.paused:
                    self._pending_hurt = None
                elif data.get("hurt") is not None:
                    self._pending_hurt = (self._seen, data["hurt"])
            self._eyes.set()
            return
        elif data["type"] == "chat":
            self._chat.append(data)
            self._called = time.monotonic()
        elif data["type"] in ("touch", "link"):
            self._touches.append(data)
        else:
            return
        self._wake.set()

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run())
            if self._neurons:
                self._flight = asyncio.create_task(self._fly())

    async def stop(self) -> None:
        tasks = [t for t in (self._task, self._flight, self._voice) if t is not None]
        self._task = self._flight = self._voice = None
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._write_hit()
        self._pending_hurt = self._vision = None
        self._eyes.clear()

    async def _run(self) -> None:
        # Liczone z góry w tle, żeby pierwsza decyzja nie zatrzymała Discorda.
        await asyncio.to_thread(
            self.client.brain.prepare_options,
            ["minecraft:" + x
             for x in ("stay", "keep", "land", "flee", "eat", "refuse")]
            + [f"minecraft:place:{key}" for key in DIRECTIONS],
        )
        while True:
            await self._wake.wait()
            self._wake.clear()
            while self._touches or self._chat or self._senses is not None:
                try:
                    if self._touches:
                        await self._touched(self._touches.popleft())
                    elif self._chat:
                        await self._hear(self._chat.popleft())
                    else:
                        senses, self._senses = self._senses, None
                        await self._feel(self._scene(senses))
                except Exception:
                    log.exception("Błąd obsługi bodźca z Minecrafta")
                await asyncio.sleep(0)

    # ---- kto to jest -----------------------------------------------------------

    def who_is(self, value) -> int | None:
        """Połączony gracz to dla Muchy ta sama osoba co na Discordzie."""
        player = player_id(value)
        return self._links.get(player, player)

    def _person(self, data: dict) -> SimpleNamespace | None:
        who = self.who_is(data.get("id"))
        if who is None:
            return None
        name = str(data.get("name") or "gracz")[:40]
        self._meet(who, name)
        # Discordowa nazwa połączonej osoby ma pierwszeństwo przed nickiem.
        return SimpleNamespace(
            id=who, display_name=self.client._discord_name(who) or name, bot=False
        )

    def _scene(self, data: dict) -> Scene:
        client = self.client
        return Scene(
            data, self.who_is, client._user_affinity,
            float(client.cfg.behavior.user_avoid_threshold),
        )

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
        self._sense("minecraft:enemy", scene.enemy)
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
            winner = None
            if not self._flying():
                winner, _ = client.brain.choose_option(scene.options())
            if winner == "minecraft:flee":
                refuge, _ = client.brain.choose_option(scene.refuges())
            if winner not in (None, "minecraft:keep"):
                self._remember_act(None)
        if self._circuits is not None:
            await client.minecraft.send("look", seconds=LOOK_SECONDS)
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

    # ---- tryb neuronów: ruch bez listy możliwości ---------------------------------

    def _flying(self) -> bool:
        """Czy ruchem rządzą teraz neurony. Starszy mod nie przysyła obrazu."""
        return self._circuits is not None and time.monotonic() - self._seen < BLIND_SECONDS

    def _take_vision(self) -> dict | None:
        vision, self._vision = self._vision, None
        hurt, self._pending_hurt = self._pending_hurt, None
        if vision is None or self.client.paused:
            return None
        if hurt is not None and time.monotonic() - hurt[0] < BLIND_SECONDS:
            return {**vision, "hurt": hurt[1]}
        if "hurt" in vision:
            vision = vision.copy()
            del vision["hurt"]
        return vision

    async def _fly(self) -> None:
        def prepare() -> FlyCircuits:
            circuits = FlyCircuits(self.client.brain)
            circuits.calibrate()
            return circuits

        try:
            self._circuits = await asyncio.to_thread(prepare)
        except Exception:
            log.exception("Tryb neuronów nie działa, zostaje wybór z listy")
            return
        log.info("Ruchem w Minecrafcie sterują neurony muchy")
        while True:
            await self._eyes.wait()
            self._eyes.clear()
            vision = self._take_vision()
            if vision is None:
                continue
            try:
                # Osobny wątek i osobna aktywność: Discord na to nie czeka.
                image = Image.decode(vision["image"]) if "image" in vision else None
                movement = await asyncio.to_thread(
                    self._circuits.tick, self._stimuli(vision), image
                )
                await self._steer(movement, vision)
            except Exception:
                log.exception("Błąd sterowania lotem w Minecrafcie")

    def _stimuli(self, vision: dict) -> dict[str, tuple[float, float]]:
        """Obraz z gry na pobudzenie neuronów zmysłów. Nic tu nie wybiera ruchu."""
        now = time.monotonic()
        # Ciało podaje tylko poziom cukru. Czy szukać słodkiego, mówią neurony głodu.
        energy, appetite = self._blood_sugar(), self._circuits.appetite
        objects, smell = [], 0.0
        for row in vision.get("objects") or []:
            row = dict(row)
            if row.get("kind") == "monster":
                row["pull"], row["fear"] = 0.0, 1.5
            elif row.get("kind") == "food":
                # Słodkie na ziemi albo krzaku. Bez apetytu jest jej obojętne.
                row["pull"], row["fear"] = (1.0 + SWEET_PULL) * appetite, 0.0
                smell = max(smell, STRONGEST * appetite * _closeness(row["distance"], SMELL_RANGE))
                if self._taste is None and float(row["distance"]) < TOUCH:
                    self._taste = {"kind": "sugar", "player": None, "name": "nikogo, znalazła sama",
                                   "until": now + TASTE_SECONDS}
            else:
                who = self.who_is(row.get("id"))
                feeling = 0.0 if who is None else self.client._user_affinity(who)
                # Pamięć osoby i hormony głodu zmieniają czułość oczu.
                row["pull"] = max(0.0, 1.0 + (LIKED if feeling > 0 else 1.0) * feeling)
                row["fear"] = 1.0 - 0.7 * feeling if feeling > 0 else 1.0 - feeling
                if who is not None:
                    row["scent"] = self._scent(who)
                if row.get("food") is True:
                    row["pull"] *= 1.0 + SWEET_PULL * appetite
                    smell = max(smell, STRONGEST * appetite * _closeness(row["distance"], SMELL_RANGE))
            objects.append(row)
        self._ahead = ahead(objects)
        inputs = see(objects, max(0.2, min(1.0, float(vision.get("light", 1.0)))))
        for extra in (feel(vision), smell_and_hear(objects)):
            for key, sides in extra.items():
                old = inputs.get(key, (0.0, 0.0))
                inputs[key] = tuple(max(a, b) for a, b in zip(old, sides))
        if now - self._called < VOICE_SECONDS:
            inputs["sound"] = (STRONGEST, STRONGEST)
        inputs["smell"] = (smell, smell)
        inputs.update(blood_sugar(energy))
        if self._taste is not None:
            strength = STRONGEST * appetite if self._taste["kind"] == "sugar" else STRONGEST
            inputs[self._taste["kind"]] = (strength, strength)
            inputs["mouth"] = (BODY, BODY)
        if now - self._swallowed < SWALLOW_SECONDS:
            inputs["throat"] = (BODY, BODY)
        if now - self._petted < PET_SECONDS:
            inputs["touch"] = tuple(max(0.05, x) for x in inputs.get("touch", (0.0, 0.0)))
        return inputs

    def _blood_sugar(self) -> float:
        """Cukier we krwi spada z czasem, w locie dwa razy szybciej."""
        now = time.monotonic()
        lasts = SITTING_SECONDS if self._doing == "siedzi" else FLYING_SECONDS
        self._energy = max(0.0, self._energy - (now - self._burned) / lasts)
        self._burned = now
        return self._energy

    def _scent(self, who: int) -> list[str]:
        """Każdy pachnie inaczej i zawsze tak samo, więc sieć ma po czym poznać osobę."""
        if who not in self._scents:
            if len(self._scents) >= MAX_NAMES:
                self._scents.clear()
            self._scents[who] = self._circuits.scent(who)
        return self._scents[who]

    async def _steer(self, movement: Movement, vision: dict) -> None:
        send = self.client.minecraft.send
        # Neurony pościgu znaczą lot do tego, co ma przed oczami, więc także w dół albo w górę.
        clear, rise = self._ahead
        chase = max(movement.levels["pursuit:left"], movement.levels["pursuit:right"]) / TAKEOFF_Z
        await send(
            "steer", aim=round(clear * max(0.0, min(1.0, chase)), 3), rise=round(rise, 2),
            turn=round(movement.turn, 3), speed=round(movement.speed, 3),
            lift=round(movement.lift, 3), escape=round(movement.escape, 3),
            land=movement.land, takeoff=movement.takeoff,
            # Panel tylko odczytuje bieżącą decyzję. Ponowny odczyt cukru zmieniłby stan.
            appetite=round(movement.appetite, 4), sugar=round(self._energy, 4),
            hit_signal=vision.get("hurt") is not None,
            activity=round(float(abs(self._circuits.state).mean()), 4),
            alarm=round(max(0.0, movement.levels["escape:left"],
                            movement.levels["escape:right"]) / ESCAPE_Z, 4),
        )
        self._watch_hit(movement, vision)
        air = vision.get("air") is True
        if movement.escape:
            doing = "ucieka"
        elif air:
            doing = "ląduje" if movement.land else "leci"
        else:
            doing = "startuje" if movement.takeoff else "siedzi"
        await self._try_food(movement.feed)
        if doing != self._doing:
            self._doing = self._last_choice = doing
            journal = self.client.decisions
            if journal is not None:
                levels = {k: round(v, 2) for k, v in movement.levels.items()}
                # Najbliższy widoczny gracz, żeby dało się oddzielić "sama" od "przy kimś".
                people = [float(row["distance"]) for row in vision.get("objects") or []
                          if row.get("kind") == "player"]
                journal.record("fly", doing, stimuli=False, levels=levels,
                               player=round(min(people), 1) if people else None,
                               appetite=round(movement.appetite, 2), sugar=round(self._energy, 2))

    def _watch_hit(self, movement: Movement, vision: dict) -> None:
        """Dziennik: neurony ucieczki tuż przed ciosem i po nim. Niczego nie zmienia."""
        left, right = (round(movement.levels[f"escape:{side}"], 2) for side in ("left", "right"))
        if vision.get("hurt") is not None:
            self._write_hit()
            before = self._alarm
            self._hit = {
                "hit_t": time.time(), "angle": round(float(vision["hurt"]), 1),
                "before": None if before is None else before[:2],
                "fleeing_before": before is not None and before[2],
                # Inne powody ucieczki, które widziała w tej samej chwili.
                "near": [
                    [row.get("kind"), round(float(row["distance"]), 1), round(float(row["closing"]), 1)]
                    for row in vision.get("objects") or []
                ],
                "after": [], "escape": 0.0, "escape_look": None,
            }
        if self._hit is not None:
            self._hit["after"].append((left, right))
            if movement.escape and self._hit["escape_look"] is None:
                self._hit["escape"] = round(movement.escape, 2)
                self._hit["escape_look"] = len(self._hit["after"])
            if len(self._hit["after"]) >= HIT_LOOKS:
                self._write_hit()
        self._alarm = (left, right, bool(movement.escape))

    def _write_hit(self) -> None:
        hit, self._hit = self._hit, None
        journal = self.client.decisions if hit is not None else None
        if journal is not None:
            if hit["escape_look"] is None:
                chosen = "nie ucieka"
            else:
                chosen = "ucieka dalej" if hit["fleeing_before"] else "ucieka"
            journal.record("hit", chosen, stimuli=False, threshold=ESCAPE_Z, **hit)

    async def _try_food(self, feed: bool) -> None:
        taste = self._taste
        if taste is None:
            return
        if feed:
            self._taste = None
            self._last_choice = f"je od: {taste['name']}"
            if taste["player"] is None:
                await self.client.minecraft.send("eat")
            else:
                await self.client.minecraft.send("eat", player=taste["player"])
        elif time.monotonic() > taste["until"]:
            self._taste = None
            if taste["player"] is None:
                return
            self._last_choice = f"nie chce jeść od: {taste['name']}"
            await self.client.minecraft.send("emote", mood="refuse")

    # ---- dotyk i nauka -----------------------------------------------------------

    def _remember_act(self, action: str | None) -> None:
        """Ślad w sieci po czynności, żeby późniejsza nagroda trafiła w nią."""
        self._act = (action, self.client.brain.capture_learning_trace(), time.monotonic())

    def _recent_act(self) -> tuple[str | None, tuple | None]:
        if self._flying():  # nagroda wzmacnia te neurony, które przed chwilą pracowały
            return None, self._circuits.trace()
        if self._act is None or time.monotonic() - self._act[2] > LEARNING_SECONDS:
            return None, None
        return self._act[:2]

    async def _touched(self, data: dict) -> None:
        if data["type"] == "link":
            await self._offer_code(data)
            return
        kind = data.get("kind")
        if self.client.paused:
            return
        person = self._person(data)
        if person is None:
            if kind in ("hit", "kill"):
                await self._harmed(0.25 if kind == "kill" else 0.05)
            elif kind == "fed":
                self._energy = min(1.0, self._blood_sugar() + MEAL)
                self._swallowed = time.monotonic()
                await self._found_food(FED[3])
        elif kind == "offer":
            await self._offered(person, str(data["id"]), data.get("taste") == "bitter")
        elif kind == "fed":
            self._energy = min(1.0, self._blood_sugar() + MEAL)
            self._swallowed = time.monotonic()
            await self._please(person, FED, "nakarmił ją")
        elif kind == "pet":
            self._petted = time.monotonic()
            await self._please(person, PETTED, "pogłaskał ją")
        elif kind in ("hit", "kill"):
            await self._hurt_by(person, KILLED if kind == "kill" else HIT)

    async def _offered(self, person, uuid_text: str, bitter: bool = False) -> None:
        """Czy zjeść to, co podaje gracz: głód zachęca, niechęć do osoby zniechęca."""
        client = self.client
        if self._flying():
            # Sam smak na języku. Zje, jeśli sieć wysunie ssawkę.
            if self._taste is None or self._taste["player"] is None:
                self._taste = {
                    "kind": "bitter" if bitter else "sugar", "player": uuid_text,
                    "name": person.display_name, "until": time.monotonic() + TASTE_SECONDS,
                }
            return
        if bitter:
            await client.minecraft.send("emote", mood="refuse")
            return
        hunger = 1.0 - self._blood_sugar()
        async with client._brain_lock:
            feeling = client._user_affinity(person.id)
            client.brain.inject("minecraft:food", 0.6)
            client.brain.activate_user_memory(person.id, 0.3)
            client.brain.step(client.cfg.brain.steps_per_event)
            winner, _ = client.brain.choose_option({
                "minecraft:eat": EAT_FULL + EAT_HUNGRY * hunger + LIKED * max(0.0, feeling),
                "minecraft:refuse": REFUSE + max(0.0, -feeling),
            })
            if winner is not None:
                self._remember_act(None)
        if winner == "minecraft:eat":
            self._last_choice = f"je od: {person.display_name}"
            await client.minecraft.send("eat", player=uuid_text)
        elif winner is not None:
            self._last_choice = f"nie chce jeść od: {person.display_name}"
            await client.minecraft.send("emote", mood="refuse")

    async def _please(self, person, event: tuple, detail: str) -> None:
        name, stimulus, step, reward = event
        action, trace = self._recent_act()
        felt = await self.client._grant_positive_social(
            person, name, stimulus, step, None, detail=detail,
            source_trace=(
                SimpleNamespace(action=action, learning_trace=trace)
                if trace is not None else None
            ),
            brain_reward=reward,
        )
        if felt is not None:  # za częste głaskanie niczego nie uczy
            await self.client.minecraft.send("emote", mood="happy")

    async def _hurt_by(self, person, event: tuple) -> None:
        name, stimulus, step, penalty = event
        action, trace = self._recent_act()
        felt = await self.client._grant_negative_social(
            person, name, stimulus, step, None, detail="uderzył ją",
            source_action=action, source_learning_trace=trace, brain_penalty=penalty,
        )
        if felt is not None:
            await self.client.minecraft.send("emote", mood="angry")

    async def _harmed(self, penalty: float) -> None:
        """Krzywda bez winnego, np. ogień albo zombie: kara za to, co właśnie robiła."""
        now = time.monotonic()
        if now - self._last_harm < 5.0:
            return
        self._last_harm = now
        client = self.client
        action, trace = self._recent_act()
        async with client._brain_lock:
            client.brain.reward(-penalty, action=action, trace=trace)
            client.brain.step(1)
        client._record_reward(-penalty, action, "minecraft_harm")

    async def _found_food(self, reward: float) -> None:
        """Zjadła coś sama: nagroda za to, co właśnie robiła, bez sympatii do nikogo."""
        client = self.client
        action, trace = self._recent_act()
        async with client._brain_lock:
            client.brain.reward(reward, action=action, trace=trace)
            client.brain.step(1)
        client._record_reward(reward, action, "minecraft_food")
        await client.minecraft.send("emote", mood="happy")

    # ---- łączenie kont ---------------------------------------------------------

    async def _offer_code(self, data: dict) -> None:
        player = player_id(data.get("id"))
        if player is None:
            return
        now = time.monotonic()
        self._codes = {
            code: row for code, row in self._codes.items()
            if row[0] != player and row[3] > now
        }
        code = "".join(secrets.choice(CODE_LETTERS) for _ in range(CODE_LENGTH))
        name = str(data.get("name") or "gracz")[:40]
        self._codes[code] = (player, str(data["id"]), name, now + CODE_SECONDS)
        await self.client.minecraft.send("link_code", player=str(data["id"]), code=code)

    async def link(self, member, code: str) -> str | None:
        """Komenda !mucha mc KOD. Zwraca nick gracza albo None, gdy kod jest zły."""
        now = time.monotonic()
        tries = self._tries.setdefault(int(member.id), deque(maxlen=CODE_TRIES))
        if len(tries) == CODE_TRIES and now - tries[0] < CODE_SECONDS:
            return None
        row = self._codes.pop(code.strip().upper(), None)
        if row is None or row[3] <= now:
            tries.append(now)
            return None
        tries.clear()
        player, uuid_text, name, _ = row
        client = self.client
        before = self._links.get(player)
        client.language.link_minecraft(player, member.id)
        self._links[player] = int(member.id)
        # Czego nauczyła się o graczu, przechodzi na osobę z Discorda, raz.
        learned = client.language.get_user_affinity(player) if before is None else 0.0
        if learned:
            client.language.adjust_user_affinity(player, name, -learned)
            client.language.adjust_user_affinity(member.id, member.display_name, learned)
            async with client._brain_lock:
                client._write_neural_social_memory(member.id, learned)
        client._record_action("minecraft_link", f"{name} = {member.display_name}")
        await client.minecraft.send("linked", player=uuid_text, name=member.display_name)
        return name

    def unlink(self, user_id: int) -> int:
        """Rozłącza wszystkie postacie tej osoby. Sympatia zostaje na Discordzie."""
        players = [p for p, user in self._links.items() if user == int(user_id)]
        for player in players:
            self.client.language.link_minecraft(player, None)
            del self._links[player]
        return len(players)

    # ---- rozmowa ---------------------------------------------------------------

    async def _hear(self, data: dict) -> None:
        client = self.client
        text = data.get("text")
        if client.paused or not isinstance(text, str) or not text.strip():
            return
        person = self._person(data)
        if person is None:
            return
        who, name = person.id, person.display_name
        text = text[:MAX_CHAT]
        mentioned = bool(re.search(r"\bmucha\b", text.lower()))
        self._context = text
        client.language.learn(text)
        client.live.talk(
            "czyta", text, who=name, where=WHERE, note="zawołał ją" if mentioned else ""
        )
        client._last_brain_event = f"MINECRAFT • {name}" + (" • mention" if mentioned else "")
        async with client._brain_lock:
            client.brain.inject_text(text, who, mentioned)
            self._inject_feeling(who)
            client.brain.step(client.cfg.brain.steps_per_event)
            reply = self._words("minecraft-chat", self._last_reply,
                                client.cfg.language.reply_cooldown_seconds)
        if reply and await self._say(reply):
            self._last_reply = time.monotonic()

    def _inject_feeling(self, who: int) -> None:
        """Sympatia do rozmówcy, tymi samymi bodźcami co na Discordzie."""
        client, behavior = self.client, self.client.cfg.behavior
        feeling = client._user_affinity(who)
        if feeling >= float(behavior.familiar_affinity_threshold):
            client.brain.inject("social:familiar-user", min(1.0, 0.35 + feeling), 128)
        if feeling >= 0.35:
            client.brain.inject("social:liked-user", min(1.0, feeling), 128)
        elif feeling <= float(behavior.user_avoid_threshold):
            client.brain.inject(f"social:disliked-user:{who}", min(1.0, -feeling), 96)
            if behavior.ignore_disliked_users_text:
                client._inject_social_aversion(who, feeling)

    async def _maybe_talk(self, scene: Scene) -> None:
        """Odzywa się sama z siebie, z tym samym rytmem i potrzebą co na głosowym."""
        client = self.client
        now = time.monotonic()
        if now - self._last_speech_try < max(1.0, client.cfg.voice.tts_interval_seconds):
            return
        if now < self._talking_until:
            return  # najpierw kończy zaczęte zdanie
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
            self._remember_act("speak")
        return text or None

    async def _say(self, text: str) -> bool:
        client = self.client
        # Sam dymek nad głową: "say" pisałoby też na ogólnym czacie serwera.
        if not await client.minecraft.send("bubble", text=text):
            return False
        client._note_speech(WHERE)
        client._last_brain_action = f"MINECRAFT → {text[:80]}"
        aloud = self._heard and client.cfg.voice.tts_enabled
        client.live.talk("mowi" if aloud else "pisze", text, where=WHERE)
        client._record_action("speak", f"{WHERE}: {text[:120]}")
        if aloud:
            # Nowa wypowiedź przerywa starą, tak jak nowy dymek zastępuje poprzedni.
            if self._voice is not None:
                self._voice.cancel()
            self._voice_number += 1
            self._voice = asyncio.create_task(self._speak(text, self._voice_number))
        return True

    async def _speak(self, text: str, number: int) -> None:
        """Wypowiada to, co jest w dymku, tym samym głosem co na Discordzie."""
        try:
            audio = await asyncio.to_thread(self._synthesize, text, number)
            for part in minecraft_voice.parts(audio, number):
                if not await self.client.minecraft.send("voice", **part):
                    return
            self._talking_until = time.monotonic() + minecraft_voice.seconds(audio)
        except Exception:
            log.exception("Mucha nie odezwała się głosem w Minecrafcie")

    def _synthesize(self, text: str, number: int) -> bytes:
        # Osobny plik: przerwana synteza kończy się w tle i nie może zepsuć następnej.
        path = Path("state") / "tts" / f"minecraft-{number}.wav"
        try:
            if not self.client._synthesize_tts_file(text, path):
                log.warning("Brak głosu Muchy dla Minecrafta")
                return b""
            return minecraft_voice.read(path, self.client.cfg.voice.tts_volume)
        finally:
            path.unlink(missing_ok=True)
