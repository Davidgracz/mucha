"""Potrzeba mówienia: rośnie z ciszą, maleje po wypowiedziach, a decyduje sieć."""
import pathlib, sys
from types import SimpleNamespace as NS

ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from mucha.brain import FlyBrain
from mucha.config import load_config
from mucha.connectome import Connectome
from mucha.discord_bot import MuchaClient as M

cfg = load_config(str(ROOT / "config.toml"))
for k, v in dict(speech_drive_magnitude=3.0, speech_drive_ramp_seconds=60, speech_fatigue_magnitude=3.0).items(): setattr(cfg.voice, k, v)
ludzie, boty = [NS(bot=False), NS(bot=True)], [NS(bot=True)]


def nowa(): return NS(cfg=cfg, _speech_quiet_since={}, _speech_fatigue={})


m = nowa(); d = lambda t, kto=ludzie: M._speech_drive(m, 1, kto, t)
assert d(0) == 0 and abs(d(20) - 1) < 1e-9 and d(60) == d(900) == 3        # rośnie z ciszą i ma sufit
assert d(901, boty) == 0 and d(902) == 3                                     # sama nie mówi, ale potrzeba zostaje
M._note_speech(m, 1, 1000); assert d(1000) < 0 < d(1060)                     # zmęczenie mija
for t in (1121, 1122, 1123): M._note_speech(m, 1, t)
assert -3 <= d(1123) < -2.8

# sieć, której mówienie samo się wycisza: bodziec ją z tego wyprowadza i nie robi z niej gaduły
cfg.brain.state_file = ROOT / "state" / "nie-istnieje-test.npz"
b = FlyBrain(Connectome.load(ROOT / "data/connectome"), cfg.brain)


def pol_godziny(z_bodzcem):
    global m
    m = nowa(); b.state[:] = 0; b.eligibility[:] = 0; b.state[b._action_output_pools["speak"]] = -2.0; ile = 0
    for i in range(360):
        t = i * 5.0; b.inject("internal:time", .035, 64); b.step(1)
        x = d(t)
        if z_bodzcem and x: b.inject_action_guided_sensory("speak", "voice:speech-drive", x)
        b.step(1); s = b.action_scores()
        if s["speak"] >= .45 and s["speak"] > s["stay"]: ile += 1; M._note_speech(m, 1, t)
    return ile


bez, z = pol_godziny(False), pol_godziny(True); print("wypowiedzi w pół godziny: bez bodźca", bez, "z bodźcem", z)
assert 5 <= z <= 90
assert not cfg.brain.state_file.exists()
print("SPEECH DRIVE TEST OK")
