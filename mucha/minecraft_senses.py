"""Co Mucha widzi w grze -> pobudzenie neuronów wzroku (lewa, prawa).

Kod liczy tylko geometrię: jak duży jest obiekt w oczach, jak szybko rośnie i po
której jest stronie. Co z tym zrobić, zależy od sieci.
"""

from __future__ import annotations

import math

STRONGEST = 0.5
OBJECT = 0.25  # obojętny obiekt; zapas jest na sympatię i zapach jedzenia


def _sides(azimuth: float) -> tuple[float, float]:
    """Udział lewego i prawego oka; na wprost widzą oba, za plecami żadne."""
    if abs(azimuth) > 150.0:
        return 0.0, 0.0
    right = max(0.0, min(1.0, 0.5 + azimuth / 60.0))
    return 1.0 - right, right


def see(objects: list[dict], light: float = 1.0) -> dict[str, tuple[float, float]]:
    """objects: azimuth (stopnie, + w prawo), distance, closing (kratki/s), size, kind.

    Opcjonalnie: pull i fear, czyli jak bardzo ten ktoś ją ciągnie i niepokoi.
    """
    chase, loom = [0.0, 0.0], [0.0, 0.0]
    for item in objects:
        distance = max(0.3, float(item["distance"]))
        size = float(item["size"])
        angle = 2.0 * math.atan(size / (2.0 * distance))
        growth = max(0.0, size * float(item["closing"]) / (distance ** 2 + size ** 2 / 4))
        pull = float(item.get("pull", 1.0)) * min(1.0, angle / 0.15)
        fear = float(item.get("fear", 1.0)) * max(0.0, growth - 0.15)
        for side, share in enumerate(_sides(float(item["azimuth"]))):
            chase[side] += OBJECT * pull * share
            loom[side] += STRONGEST * fear * share
    return {
        "object": tuple(min(STRONGEST, light * x) for x in chase),
        "loom": tuple(min(STRONGEST, light * x) for x in loom),
    }


def feel(vision: dict) -> dict[str, tuple[float, float]]:
    """Reszta zmysłów z wiadomości "vision": powierzchnie, ogień, deszcz, ból."""
    inputs = {}

    def both(key, value):
        if value > 0.0:
            inputs[key] = (min(STRONGEST, value),) * 2

    surface = vision.get("surface")
    if vision.get("air") is True and isinstance(surface, dict):
        distance = max(0.3, float(surface["distance"]))
        both("surface", 0.35 * max(0.0, float(surface["closing"])) / distance)
    if vision.get("fire") is not None:
        both("heat", STRONGEST * max(0.0, 1.0 - float(vision["fire"]) / 5.0))
    if vision.get("rain") is True:
        both("rain", 0.2)
    if vision.get("hurt") is not None:
        # Cios to coś, co błyskawicznie nadlatuje i dotyka.
        both("touch", STRONGEST)
        inputs["loom"] = tuple(STRONGEST * x for x in _sides(float(vision["hurt"])))
        if not any(inputs["loom"]):  # cios od tyłu czuć po obu stronach
            inputs["loom"] = (STRONGEST, STRONGEST)
    return inputs
