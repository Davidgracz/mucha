"""Oczy Muchy: obraz z gry na fotoreceptorach i neuronach ruchu płata wzrokowego.

Każda komórka patrzy w swoją stronę. Kierunki pochodzą z danych FlyWire: z położenia
neuronów wygładzonego po połączeniach. Przód oka wyznaczają dwie zgodne wskazówki:
przednia krawędź laminy i to, że LC4 z przodu oka łączą się z DNp02, a z tyłu z DNp11.

Fotoreceptory dostają jasność, a T4 i T5 ruch obrazu, każda ich odmiana w swoim
kierunku: a od przodu do tyłu, b do przodu, c w górę, d w dół. Ruch liczy gra, bo ten
prosty model neuronu nie ma opóźnień, z których prawdziwa mucha go oblicza.
Dalej działa już tylko connectome.
"""

from __future__ import annotations

import base64

import numpy as np

# Siatka promieni wysyłana przez mod: wiersze od dołu, kolumny od tyłu przez lewą stronę.
AZIMUTHS = np.arange(-180.0, 180.0, 15.0)
ELEVATIONS = np.arange(-60.0, 61.0, 15.0)
DEGREES_PER_UNIT = 2.0  # prędkość obrazu w jednym bajcie, °/s

FRONT, BACK = -10.0, 160.0  # zakres jednego oka w poziomie; z przodu oba widzą to samo
BOTTOM, TOP = -70.0, 75.0
LIGHT = 0.4
MOTION = 0.4
FULL_MOTION = 100.0  # °/s, przy których T4/T5 są pobudzone w pełni

PHOTORECEPTORS = ("R1-6", "R7", "R8")
# Jedna komórka na kolumnę oka: te wyznaczają mapę.
COLUMNAR = (
    "L1", "L2", "L3", "L5", "C2", "C3", "Mi1", "Mi4", "Mi9", "Tm1", "Tm2", "Tm3", "Tm9",
    "T1", "T2", "T2a", "T3", "T4a", "T4b", "T4c", "T4d",
)
ANCHORS = ("Mi1", "Mi4", "Mi9", "Tm1", "Tm2", "Tm9", "T4a", "T4b", "T4c", "T4d", "T2", "T3")
PASSES = 5


def _scale(values, reference, low, high):
    a, b = np.percentile(reference, (1, 99))
    return low + (high - low) * np.clip((values - a) / (b - a), 0.0, 1.0)


def directions(connectome) -> tuple[np.ndarray, np.ndarray]:
    """Azymut (+ w prawo) i wysokość, w które patrzy neuron; NaN, gdy nie wiadomo."""
    meta = connectome.neuron_meta
    types = np.asarray(meta["primary_type"]).astype(str)
    side = np.asarray(meta["side"]).astype(str)
    place = np.stack([np.asarray(meta[k], dtype=np.float64) for k in "xyz"], axis=1)
    wiring = abs(connectome.matrix).tocsr()
    azimuth = np.full(len(types), np.nan)
    elevation = np.full(len(types), np.nan)
    for eye, sign in (("left", -1.0), ("right", 1.0)):
        cells = np.flatnonzero(np.isin(types, COLUMNAR) & (side == eye))
        links = wiring[cells][:, cells]
        links = (links + links.T).tocsr().power(2)
        total = np.asarray(links.sum(1)).ravel()
        own, known = np.zeros((len(cells), 3)), np.zeros(len(cells))
        for name in ANCHORS:
            these = types[cells] == name
            where = place[cells[these]]
            own[these] = (where - np.median(where, 0)) / where.std(0)
            known[these] = 1.0
        spot, weight = own.copy(), known.copy()
        for _ in range(PASSES):
            amount = links @ weight + 0.3 * known * total
            pulled = links @ (spot * weight[:, None]) + 0.3 * own * (known * total)[:, None]
            spot = pulled / np.maximum(amount, 1e-9)[:, None]
            weight = (amount > 0).astype(float)
        cells, spot = cells[weight > 0], spot[weight > 0]
        middle = types[cells] == "Mi1"
        # Oś y danych biegnie w dół. Reszta rozrzutu to przód-tył; z rośnie ku przodowi.
        slope = np.linalg.lstsq(spot[middle][:, 1:2], spot[middle][:, [0, 2]], rcond=None)[0]
        flat = spot[:, [0, 2]] - spot[:, 1:2] @ slope
        flat -= flat[middle].mean(0)
        axis = np.linalg.svd(flat[middle], full_matrices=False)[2][0]
        front = flat @ (axis * np.sign(axis[1]))
        azimuth[cells] = sign * _scale(front, front[middle], BACK, FRONT)
        elevation[cells] = _scale(-spot[:, 1], -spot[middle, 1], BOTTOM, TOP)
        # Pozostałe komórki patrzą tam, gdzie te, z którymi się łączą.
        rest = np.flatnonzero(
            (np.isin(types, PHOTORECEPTORS) | np.char.startswith(types, "T5")) & (side == eye)
        )
        links = (wiring[rest][:, cells] + wiring[cells][:, rest].T).tocsr().power(2)
        total = np.asarray(links.sum(1)).ravel()
        seen = total > 0
        azimuth[rest[seen]] = (links[seen] @ azimuth[cells]) / total[seen]
        elevation[rest[seen]] = (links[seen] @ elevation[cells]) / total[seen]
    return azimuth, elevation


class Image:
    """Jasność 0..1 i ruch obrazu (°/s w prawo i w górę) na siatce kierunków."""

    def __init__(self, light: np.ndarray, right: np.ndarray, up: np.ndarray):
        self.light, self.right, self.up = light, right, up

    @classmethod
    def decode(cls, text) -> "Image | None":
        """Trzy warstwy bajtów z moda. None, gdy wiadomość jest niepoprawna."""
        shape = (3, len(ELEVATIONS), len(AZIMUTHS))
        try:
            raw = np.frombuffer(base64.b64decode(text, validate=True), dtype=np.uint8)
            light, right, up = raw.reshape(shape)
        except (ValueError, TypeError):
            return None
        return cls(
            light.astype(np.float32) / 255.0,
            right.astype(np.int8).astype(np.float32) * DEGREES_PER_UNIT,
            up.astype(np.int8).astype(np.float32) * DEGREES_PER_UNIT,
        )


class FlyEyes:
    def __init__(self, connectome, view: tuple[np.ndarray, np.ndarray] | None = None):
        types = np.asarray(connectome.neuron_meta["primary_type"]).astype(str)
        azimuth, elevation = directions(connectome) if view is None else view
        known = ~np.isnan(azimuth)
        self.receptors = np.flatnonzero(np.isin(types, PHOTORECEPTORS) & known).astype(np.int32)
        self.motion = {
            way: np.flatnonzero(np.isin(types, ("T4" + way, "T5" + way)) & known).astype(np.int32)
            for way in "abcd"
        }
        if not len(self.receptors) or any(not len(x) for x in self.motion.values()):
            raise ValueError("W danych connectome brakuje neuronów oka")
        self._grid = {
            key: self._weights(azimuth[cells], elevation[cells])
            for key, cells in {"light": self.receptors, **self.motion}.items()
        }
        self._right_eye = {k: azimuth[c] >= 0.0 for k, c in self.motion.items()}

    @staticmethod
    def _weights(azimuth, elevation):
        """Skąd na siatce czytać obraz: cztery najbliższe promienie."""
        column = (azimuth - AZIMUTHS[0]) / 15.0
        row = np.clip((elevation - ELEVATIONS[0]) / 15.0, 0.0, len(ELEVATIONS) - 1.0)
        c, r = np.floor(column).astype(int), np.minimum(row.astype(int), len(ELEVATIONS) - 2)
        fc, fr = column - c, row - r
        n = len(AZIMUTHS)
        return (r, c % n, (c + 1) % n, fr.astype(np.float32), fc.astype(np.float32))

    def _look(self, layer: np.ndarray, key: str) -> np.ndarray:
        r, c, c2, fr, fc = self._grid[key]
        low = layer[r, c] * (1 - fc) + layer[r, c2] * fc
        high = layer[r + 1, c] * (1 - fc) + layer[r + 1, c2] * fc
        return low * (1 - fr) + high * fr

    def stimuli(self, image: Image) -> list[tuple[np.ndarray, np.ndarray]]:
        mean = float(image.light.mean())
        contrast = np.clip((self._look(image.light, "light") - mean) / (mean + 0.1), -1.0, 1.0)
        # Histamina fotoreceptorów hamuje, a w danych brak jej wśród przekaźników i te
        # połączenia mają znak plus. Dlatego odwrócone jest tu samo pobudzenie.
        out = [(self.receptors, np.float32(-LIGHT) * contrast)]
        for way, cells in self.motion.items():
            if way in "ab":  # od przodu do tyłu to w prawym oku w prawo, a w lewym w lewo
                speed = np.where(self._right_eye[way], 1.0, -1.0) * self._look(image.right, way)
            else:
                speed = self._look(image.up, way)
            if way in "bd":
                speed = -speed
            out.append((cells, (MOTION * np.clip(speed / FULL_MOTION, 0.0, 1.0)).astype(np.float32)))
        return out
