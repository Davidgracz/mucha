"""Co Mucha widzi w grze -> pobudzenie neuronów wzroku (lewa, prawa).

Kod liczy tylko geometrię: jak duży jest obiekt w oczach, jak szybko rośnie i po
której jest stronie. Co z tym zrobić, zależy od sieci.
"""

from __future__ import annotations

import math

STRONGEST = 0.5
SMALL = 0.15       # rad, ok. 9°: tak mały obiekt widzą neurony małych obiektów
SCENT_RANGE = 10.0
STEPS_RANGE = 12.0
BREATH_RANGE = 3.0
BODY = 0.3  # czucie własnego ciała
FULL_SPIN = 180.0  # °/s
GLUCOSE = 0.4
OBJECT = 0.25  # obojętny obiekt; zapas jest na sympatię i zapach jedzenia


def _sides(azimuth: float) -> tuple[float, float]:
    """Udział lewego i prawego oka; na wprost widzą oba, za plecami żadne."""
    if abs(azimuth) > 150.0:
        return 0.0, 0.0
    right = max(0.0, min(1.0, 0.5 + azimuth / 60.0))
    return 1.0 - right, right


def _angle(item: dict) -> float:
    return 2.0 * math.atan(float(item["size"]) / (2.0 * max(0.3, float(item["distance"]))))


def _pull(item: dict) -> float:
    """Jak bardzo coś przyciąga wzrok. Małe słabiej, chyba że pachnie jedzeniem: zapach
    wyostrza u muchy wzrok na małe przedmioty."""
    clear = 1.0 if item.get("kind") == "food" else min(1.0, _angle(item) / SMALL)
    return float(item.get("pull", 1.0)) * clear


def see(objects: list[dict], light: float = 1.0) -> dict[str, tuple[float, float]]:
    """objects: azimuth (stopnie, + w prawo), distance, closing (kratki/s), size, kind.

    Opcjonalnie: pull i fear, czyli jak bardzo ten ktoś ją ciągnie i niepokoi.
    """
    chase, loom, small = [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]
    for item in objects:
        distance = max(0.3, float(item["distance"]))
        size = float(item["size"])
        angle = _angle(item)
        growth = max(0.0, size * float(item["closing"]) / (distance ** 2 + size ** 2 / 4))
        pull = _pull(item)
        fear = float(item.get("fear", 1.0)) * max(0.0, growth - 0.15)
        for side, share in enumerate(_sides(float(item["azimuth"]))):
            chase[side] += OBJECT * pull * share
            loom[side] += STRONGEST * fear * share
            if angle < SMALL:
                small[side] += OBJECT * pull * share
    return {
        "object": tuple(min(STRONGEST, light * x) for x in chase),
        "loom": tuple(min(STRONGEST, light * x) for x in loom),
        "small": tuple(min(STRONGEST, light * x) for x in small),
    }


def ahead(objects: list[dict]) -> tuple[float, float]:
    """Co ma przed oczami: jak wyraźnie (0..1) i o ile kratek wyżej to jest (rise z moda 0.7.0)."""
    best, clear, rise = 0.0, 0.0, 0.0
    for item in objects:
        if item.get("rise") is None:
            continue
        pull = _pull(item)
        front = max(0.0, math.cos(math.radians(float(item["azimuth"]))))
        seen = pull * front
        if seen > best:
            best, clear, rise = seen, min(1.0, pull) * front, float(item["rise"])
    return clear, rise


def blood_sugar(energy: float) -> dict[str, tuple[float, float]]:
    """Cukier we krwi 0..1: mało pobudza neurony głodu i oktopaminowe, dużo neurony sytości."""
    low, high = GLUCOSE * (1.0 - energy), GLUCOSE * energy
    return {"starved": (low, low), "wake": (low, low), "sated": (high, high)}


def smell_and_hear(objects: list[dict]) -> dict[str, tuple[float, float]]:
    """Woń osób i odgłos kroków. scent: receptory, z których składa się woń tej osoby."""
    inputs: dict[str, tuple[float, float]] = {}

    def add(key, value, azimuth):
        # Czułki są blisko siebie, więc strony różnią się słabiej niż w oczach.
        tilt = 0.3 * math.sin(math.radians(azimuth))
        old = inputs.get(key, (0.0, 0.0))
        inputs[key] = (
            min(STRONGEST, old[0] + value * (1.0 - tilt)),
            min(STRONGEST, old[1] + value * (1.0 + tilt)),
        )

    for item in objects:
        distance, azimuth = float(item["distance"]), float(item["azimuth"])
        near = max(0.0, 1.0 - distance / SCENT_RANGE)
        for odor in item.get("scent") or () if near else ():
            add(odor, 0.4 * near, azimuth)
        breath = max(0.0, 1.0 - distance / BREATH_RANGE)
        if breath > 0.0 and item.get("kind") == "player":
            add("breath", 0.2 * breath, azimuth)
        moving = min(1.0, abs(float(item["closing"])) / 5.0)
        loud = moving * max(0.0, 1.0 - distance / STEPS_RANGE)
        if loud > 0.0 and item.get("kind") != "food":
            add("sound", 0.3 * loud, azimuth)
    return inputs


def feel(vision: dict) -> dict[str, tuple[float, float]]:
    """Reszta zmysłów z wiadomości "vision": ciało, powierzchnie, pogoda, wiatr, ból, pora dnia.

    Pola speed, warmth i dry przysyła mod od wersji 0.5.0, a spin i clock od 0.6.2.
    """
    inputs = {}

    def both(key, value):
        if value > 0.0:
            inputs[key] = (min(STRONGEST, value),) * 2

    surface = vision.get("surface")
    if vision.get("air") is True and isinstance(surface, dict):
        distance = max(0.3, float(surface["distance"]))
        both("surface", 0.35 * max(0.0, float(surface["closing"])) / distance)
    if vision.get("air") is True:
        both("wing", BODY)
        # Przezmianki drgają w locie i mocniej czują obrót. W którą stronę, tego z danych
        # nie wiadomo, więc obie dostają tylko jego szybkość.
        spin = min(1.0, abs(float(vision.get("spin", 0.0))) / FULL_SPIN)
        both("haltere", 0.5 * BODY * (1.0 + spin))
    elif vision.get("air") is False:
        both("legs", BODY)
    if vision.get("clock") is not None:  # 0..1, od wschodu słońca
        hour = 2.0 * math.pi * float(vision["clock"])
        both("morning", 0.3 * max(0.0, math.cos(hour)))
        both("evening", 0.3 * max(0.0, -math.cos(hour)))
    if vision.get("fire") is not None:
        both("heat", STRONGEST * max(0.0, 1.0 - float(vision["fire"]) / 5.0))
    if vision.get("rain") is True:
        both("rain", 0.2)
        both("antenna", 0.15)  # krople
    elif vision.get("dry") is True:
        both("dry", 0.2)
    both("daylight", 0.3 * float(vision.get("light", 1.0)))
    both("wind", min(0.3, 0.05 * float(vision.get("speed", 0.0))))
    warmth = float(vision.get("warmth", 0.8))  # skala gry: śnieg poniżej 0.15, pustynia 2.0
    both("cold", min(0.3, 0.15 - warmth))
    if warmth > 1.2:
        inputs["heat"] = tuple(max(0.2, x) for x in inputs.get("heat", (0.0, 0.0)))
    if vision.get("hurt") is not None:
        # Cios to coś, co błyskawicznie nadlatuje i dotyka.
        both("touch", STRONGEST)
        both("eyelash", STRONGEST)
        both("antenna", STRONGEST)
        inputs["loom"] = tuple(STRONGEST * x for x in _sides(float(vision["hurt"])))
        if not any(inputs["loom"]):  # cios od tyłu czuć po obu stronach
            inputs["loom"] = (STRONGEST, STRONGEST)
    return inputs
