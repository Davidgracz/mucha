"""Ruch Muchy w Minecrafcie na prawdziwych neuronach muszki owocowej.

Gra pobudza neurony zmysłów o znanym typie (wzrok, smak, dotyk), a ruch odczytuje
się z neuronów zstępujących i ruchowych, które robią to samo u prawdziwej muchy.
Pomiędzy jest tylko connectome: kod nie podaje listy możliwości i nie wybiera.

Zmysły                                  Ruch
  R1-6, R7, R8 obraz (fly_eyes.py)        DNp15              trzyma kurs, gdy świat się obraca
  T4, T5       ruch obrazu                DNp09              pościg i skręt w jego stronę
  LC9, LC10a   obiekt w polu widzenia     DNa02              skręcanie
  LC11, 18, 21 mały, daleki obiekt        DNp01/02/04/11     ucieczka
  LC4, LPLC2   coś szybko rośnie w oczach DNp07, DNp10       lądowanie
  LPLC4        zbliża się powierzchnia    DNg02              siła lotu
  LB3, LB2d    cukier                     MN9 i 7 innych     wysunięcie ssawki
  LB1          gorycz
  ORN_*        zapach jedzenia i osób
  JO-*         dźwięk i wiatr
  TRN, HRN     temperatura i wilgotność
  oczka        ilość światła
  BM_*, JO-F   dotyk głowy i czułków
  SA_*         własne ciało: przezmianki, skrzydła, nogi
  TPMN, PhG    jedzenie na ssawce i w gardle
  s-LNv, DN1p  zegar: rano, LNd: wieczorem
  ISN          mało cukru we krwi
  DILP, DH44   dużo cukru we krwi
  OA-*         hormon głodu: neurony oktopaminowe

Głód: ISN i komórki insulinowe (DILP) działają u muchy głównie hormonami, a tych nie ma
w mapie połączeń. Dlatego z ich aktywności liczony jest apetyt (`appetite`), który
ustawia czułość na słodkie. To, że ISN wyciszają DILP, wynika już z samych połączeń.

Ruchliwość: u głodnej muchy hormon pobudza neurony oktopaminowe, a bez nich głód nie
wzmaga ruchu (Yang i in. 2015, Yu i in. 2016). Oktopamina zmienia czułość innych neuronów,
czego mapa połączeń nie opisuje. Dlatego z aktywności OA-* liczone jest pobudzenie
(`arousal`): dodaje się do odczytu neuronów startu i siły lotu. Nadal to one decydują.

Aktywność tej części liczona jest osobno, bo ruch wymaga ok. 10 kroków na sekundę,
a mózg na Discordzie robi ich 2-3 i przyspieszony szybciej by zapominał. Połączenia
i wszystko, czego Mucha się nauczyła, są wspólne.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .fly_eyes import FlyEyes, Image

# Jak mocno sygnał przechodzi między neuronami, względem mózgu na Discordzie. Przy pełnej
# sile sieć zajęta jest sama sobą i słabiej słucha zmysłów (zasieg.py). To cecha modelu.
COUPLING = 0.8
STEPS = 2             # kroków sieci na jedno spojrzenie (5 spojrzeń na sekundę)
# Po starcie sieć długo się uspokaja. Pomiar po 80 krokach brał to za zwykłe falowanie
# i na stałe zaniżał wrażliwość, przy ziarnie z serwera o jedną czwartą.
WARMUP = 400
CALIBRATION = 600     # kroki w spoczynku: zwykły poziom każdego neuronu ruchu
ADAPTATION = 1 / 300  # neurony przyzwyczajają się w ok. 30 s

# Progi w odchyleniach standardowych od zwykłego poziomu danego neuronu.
ESCAPE_Z = 5.0
LAND_Z = 3.0
FEED_Z = 1.5
TAKEOFF_Z = 2.0

# Jak ostro skręcać przy danej różnicy między lewą a prawą stroną.
PURSUIT_GAIN = 0.35
STEER_GAIN = 0.15
COURSE_GAIN = 0.15

# Hormony głodu: rozchodzą się powoli, więc apetyt nie skacze razem z szumem neuronów.
HORMONE_SECONDS = 10.0
WAKE = 1.5            # o ile odchyleń standardowych pełne pobudzenie zwiększa czułość ruchu
LOOK = 0.2            # s między spojrzeniami
# Różnica aktywności ISN i DILP. Głodna ma ok. 1.3, w połowie 0.2, najedzona -0.6.
APPETITE_MIDDLE = 0.23
APPETITE_WIDTH = 0.16

SENSES = {
    "object": ("LC9", "LC10a"),
    "loom": ("LC4", "LPLC2"),
    "surface": ("LPLC4",),
    "sugar": ("LB3", "LB2d"),
    "bitter": ("LB1a", "LB1b", "LB1c", "LB1e"),
    "smell": ("ORN_DM1", "ORN_VA2", "ORN_DM4"),
    "small": ("LC11", "LC18", "LC21"),
    "heat": ("TRN_VP2",),
    "cold": ("TRN_VP3a", "TRN_VP3b", "HRN_VP1l"),
    "rain": ("HRN_VP5", "TRN_VP1m"),
    "dry": ("HRN_VP4", "HRN_VP1d"),
    "breath": ("ORN_V",),  # dwutlenek węgla
    "morning": ("s-LNv", "DN1pA", "DN1pB", "DN1pC", "DN1pD", "DN1pE"),
    "evening": ("LNd_CRY-", "LNd_CRY+"),
    "starved": ("ISN",),
    "sated": ("m_NSC_DILP", "m_NSC_DH44"),
    "sound": ("JO-A", "JO-B"),
    "wind": ("JO-C", "JO-CA", "JO-CL", "JO-CM", "JO-D", "JO-DA", "JO-DP", "JO-E", "JO-EDC", "JO-EDM", "JO-EDP",
             "JO-EV", "JO-EVL", "JO-EVM", "JO-EVP"),
}
SENSES_BY_CLASS = {
    "touch": ("head_bristle",), "eyelash": ("eye_bristle",), "daylight": ("ocellar",),
    "antenna": ("grooming",), "mouth": ("taste_peg",),
    "throat": tuple(f"{nerve}_nerve_sensory_group{i}" for nerve in ("pharyngeal", "accessory_pharyngeal")
                    for i in (1, 2, 3)),
    # Nerwy, którymi czucie ciała wchodzi do mózgu: przezmianek, skrzydeł i nóg.
    "haltere": ("SA_DMT_DMetaN",), "wing": ("SA_DMT_ADMN",), "legs": ("SA_VTV_pro_meso_meta",),
}
# Zapachy, z których składa się woń osoby. Bez jedzenia, feromonów i ostrzegawczych (CO2, geosmina).
NOT_PERSONAL = {
    "ORN_DM1", "ORN_VA2", "ORN_DM4", "ORN_V", "ORN_DA2",
    "ORN_DA1", "ORN_DL3", "ORN_VA1d", "ORN_VA1v", "ORN_DC3",
}
PERSON_ODORS = 6
MOTOR = {
    "escape": ("DNp01", "DNp02", "DNp04", "DNp11"),
    "pursuit": ("DNp09",),
    "steer": ("DNa02",),
    "course": ("DNp15",),
    "land": ("DNp07", "DNp10"),
    "power": ("DNg02",),
    # Neurony ruchowe ssawki; CB0701 to MN9. Resztę wybrał pomiar: spośród 110 neuronów
    # ruchowych głowy te najmocniej pobudza cukier, a gorycz hamuje.
    "feed": ("CB0701", "CB0700", "CB0715", "CB0762", "CB0764", "CB0845", "CB0871", "CB0911"),
}
GLANDS = {"ISN": ("ISN",), "DILP": ("m_NSC_DILP",)}  # skąd bierze się apetyt
SIDES = ("left", "right")


@dataclass(slots=True)
class Movement:
    """Co mówią neurony ruchu. Kąty dodatnie są w prawo."""

    turn: float      # -1..1
    speed: float     # 0..1
    lift: float      # -1..1: siła lotu, czyli jak wysoko
    escape: float    # -1..1: w którą stronę uciekać; 0, gdy nie ucieka
    land: bool
    takeoff: bool
    feed: bool
    appetite: float  # 0..1: jak bardzo neurony głodu każą szukać słodkiego
    levels: dict[str, float]
    arousal: float = 0.0  # 0..1: jak bardzo neurony oktopaminowe wzmagają ruch


def _group(types: np.ndarray, side: np.ndarray, names: tuple[str, ...]) -> tuple:
    mask = np.zeros(len(types), dtype=bool)
    for name in names:
        # DNg02 dzieli się na DNg02_a, DNg02_b itd.
        mask |= (types == name) | np.char.startswith(types, name + "_")
    return tuple(np.flatnonzero(mask & (side == s)).astype(np.int32) for s in SIDES)


class FlyCircuits:
    """Szybka aktywność tego samego connectome, z prawdziwym wejściem i wyjściem."""

    def __init__(self, brain, seed: int | None = None, view=None):
        meta = brain.c.neuron_meta
        if not meta:
            raise ValueError("Brak opisu neuronów (neuron_meta.npz)")
        types = np.asarray(meta["primary_type"]).astype(str)
        side = np.asarray(meta["side"]).astype(str)
        sub = np.asarray(meta["sub_class"]).astype(str)
        self.senses = {k: _group(types, side, v) for k, v in SENSES.items()}
        for key, names in SENSES_BY_CLASS.items():
            self.senses[key] = tuple(
                np.flatnonzero(np.isin(sub, names) & (side == s)).astype(np.int32) for s in SIDES
            )
        self.odors = sorted(
            x for x in np.unique(types) if x.startswith("ORN_") and x not in NOT_PERSONAL
        )
        self.senses.update({x: _group(types, side, (x,)) for x in self.odors})
        octopamine = np.char.startswith(types, "OA-")  # część leży pośrodku, bez strony
        self.senses["wake"] = tuple(
            np.flatnonzero(octopamine & x).astype(np.int32) for x in (side != "right", side == "right")
        )
        self.eyes = FlyEyes(brain.c, view)
        self.motor = {k: _group(types, side, v) for k, v in MOTOR.items()}
        glands = {k: _group(types, side, v) for k, v in GLANDS.items()}
        empty = [k for k, v in {**self.senses, **self.motor, **glands}.items() if any(len(x) == 0 for x in v)]
        if empty:
            raise ValueError(f"W danych connectome brakuje neuronów: {', '.join(empty)}")

        self.brain = brain
        self.matrix = brain._runtime_matrix_cpu
        self.rng = np.random.default_rng(brain.cfg.seed if seed is None else seed)
        self.state = np.zeros(brain.c.n_neurons, dtype=np.float32)
        self.eligibility = np.zeros_like(self.state)
        self._cells = np.concatenate([x for pair in self.motor.values() for x in pair])
        self._mean = np.zeros(len(self._cells), dtype=np.float32)
        self._spread = np.ones(len(self._cells), dtype=np.float32)
        self._glands = {k: np.concatenate(v) for k, v in glands.items()}
        self._glands["OA"] = np.concatenate(self.senses["wake"])
        self.appetite = 0.5
        self.arousal = 0.0
        self.ready = False

    def calibrate(self) -> None:
        """Poznaje zwykły poziom neuronów ruchu, gdy nic się nie dzieje."""
        for _ in range(WARMUP):
            self._step({})
        rest = np.empty((CALIBRATION, len(self._cells)), dtype=np.float32)
        for row in rest:
            self._step({})
            row[:] = self.state[self._cells]
        self._mean = rest.mean(0)
        self._spread = rest.std(0) + 1e-3
        self.ready = True

    def scent(self, who: int) -> list[str]:
        """Stała woń osoby: kilka rodzajów receptorów, dla każdego inne."""
        return list(np.random.default_rng(who).choice(self.odors, PERSON_ODORS, replace=False))

    def _step(self, inputs: dict[str, tuple[float, float]], picture=()) -> None:
        brain = self.brain
        for cells, values in picture:
            self.state[cells] += values
        for key, sides in inputs.items():
            for cells, value in zip(self.senses[key], sides):
                if value > 0.0:
                    self.state[cells] += np.float32(min(0.5, value))
        spread = self.matrix.dot(self.state)
        if brain._synaptic_delta_map:  # czego nauczyły się połączenia
            learned = brain.synaptic_matrix
            learned = learned.get() if hasattr(learned, "get") else learned
            spread = spread + learned.dot(self.state)
        x = (
            np.float32(brain.cfg.leak) * self.state
            + np.float32(COUPLING * brain.cfg.propagation_gain) * spread
            + np.asarray(brain.compute.to_cpu(brain.plastic_bias))
            + self.rng.standard_normal(len(self.state), dtype=np.float32)
            * np.float32(brain.cfg.noise)
        )
        self.state = np.tanh(x).astype(np.float32, copy=False)
        self.eligibility = 0.94 * self.eligibility + 0.06 * np.abs(self.state)

    def tick(self, inputs: dict[str, tuple[float, float]], image: Image | None = None) -> Movement:
        """Jedno spojrzenie: zmysły (lewa, prawa) w 0..0.5 i obraz -> ruch."""
        picture = () if image is None else self.eyes.stimuli(image)
        for _ in range(STEPS):
            self._step(inputs, picture)
        now = self.state[self._cells]
        z = (now - self._mean) / self._spread
        self._mean += np.float32(ADAPTATION * STEPS) * (now - self._mean)
        level, start = {}, 0
        for key, pair in self.motor.items():
            for side, cells in zip(SIDES, pair):
                level[f"{key}:{side}"] = float(z[start:start + len(cells)].mean())
                start += len(cells)
        for key, cells in self._glands.items():
            level[key] = float(self.state[cells].mean())  # -1..1, bez przyzwyczajania
        drive = (level["ISN"] - level["DILP"] - APPETITE_MIDDLE) / APPETITE_WIDTH
        wanted = 1.0 / (1.0 + math.exp(-drive))
        self.appetite += LOOK / HORMONE_SECONDS * (wanted - self.appetite)
        self.arousal += LOOK / HORMONE_SECONDS * (max(0.0, level["OA"]) - self.arousal)
        return self._decode(level, self.appetite, self.arousal)

    @staticmethod
    def _decode(level: dict[str, float], appetite: float = 0.5, arousal: float = 0.0) -> Movement:
        def pair(key):
            return level[key + ":left"], level[key + ":right"]

        (el, er), (pl, pr), (sl, sr) = pair("escape"), pair("pursuit"), pair("steer")
        cl, cr = pair("course")
        escape = 0.0
        if max(el, er) >= ESCAPE_Z:
            # Zagrożenie z lewej pobudza lewą stronę, a mucha ucieka w prawo.
            escape = max(-1.0, min(1.0, (el - er) / ESCAPE_Z)) or 1.0
        power = sum(pair("power")) / 2
        awake = WAKE * arousal
        return Movement(
            turn=math.tanh(PURSUIT_GAIN * (pr - pl) + STEER_GAIN * (sr - sl)
                           + COURSE_GAIN * (cr - cl)),
            speed=1.0 / (1.0 + math.exp(-0.5 * (power + max(pl, pr, 0.0) + awake))),
            lift=math.tanh(0.5 * power),
            escape=escape,
            land=max(pair("land")) >= LAND_Z,
            takeoff=bool(escape) or max(pl, pr) + awake >= TAKEOFF_Z,
            feed=sum(pair("feed")) / 2 >= FEED_Z,
            appetite=appetite,
            levels=level,
            arousal=arousal,
        )

    def trace(self, count: int = 4096) -> tuple[np.ndarray, np.ndarray]:
        """Które neurony ostatnio pracowały: tego dotyczy nagroda albo kara."""
        strongest = np.argpartition(self.eligibility, -count)[-count:].astype(np.int32)
        strongest = strongest[np.argsort(self.eligibility[strongest])[::-1]]
        return strongest, self.eligibility[strongest].astype(np.float32)
