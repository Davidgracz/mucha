"""Decyzje Muchy zapadają w connectome: python tests/neural_decisions_test.py"""
import re, sys, tempfile
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from mucha.brain import FlyBrain
from mucha.config import load_config
from mucha.connectome import Connectome

cfg = load_config(ROOT / "config.toml")
object.__setattr__(cfg.brain, "state_file", Path(tempfile.gettempdir()) / "mucha-test-brak-stanu.npz")
object.__setattr__(cfg.brain, "backend", "cpu")
c = Connectome.load(ROOT / "data" / "connectome")
b = FlyBrain(c, cfg.brain)
P = b._action_output_pools

assert set(P["stay"]) != set(P["voice_join"]), "zostań i wejdź mają te same neurony"
print("wspólne neurony zostań/wejdź:", len(set(P["stay"]) & set(P["voice_join"])), "z", len(P["stay"]), "i", len(P["voice_join"]))

# martwa sieć nie decyduje o niczym (żadnego zapasowego losowania)
step = b.step; b.step = lambda n=1: None
b.state[:] = 0; b.plastic_bias[:] = 0
assert b.choose_option({"a": 0.0, "b": 0.0})[0] is None
assert b.choose_option({"a": 1.0, "b": 1.0})[0] is None
b.state[:] = 0; b.eligibility[:] = 0
d = b.voice_action_decision(connected=False); assert (d["action"], d["tie_break"]) == ("stay", "no-neural-signal"), d
b.step = step

# ta sama sieć i ten sam szum dają ten sam wybór
def run(seed, fn):
    np.random.seed(seed); b.state[:] = 0; b.step(20); return fn()
rows = [("ala", 5.0), ("kot", 4.0), ("dom", 3.0)]
for s in range(5):
    assert run(s, lambda: b.choose_option({"x": 0.5, "y": 0.5})[0]) == run(s, lambda: b.choose_option({"x": 0.5, "y": 0.5})[0])
    assert run(s, lambda: b.choose_token(rows)) == run(s, lambda: b.choose_token(rows))

# bodziec skierowany na opcję przechodzi przez sieć i zwiększa jej szansę
weak = np.mean([run(s, lambda: b.choose_option({"x": 0.0, "y": 0.0, "z": 0.0})[0]) == "x" for s in range(40)])
strong = np.mean([run(s, lambda: b.choose_option({"x": 2.0, "y": 0.0, "z": 0.0})[0]) == "x" for s in range(40)])
print("wybór opcji bez bodźca / z bodźcem:", weak, strong); assert strong > weak

# losowe pozostają tylko bodźce z otoczenia (okazja do nagrody), nie wybory
src = (ROOT / "mucha" / "discord_bot.py").read_text(encoding="utf-8")
assert len(re.findall(r"self\.random\.\w+\(", src)) == 3, "nowe losowanie w discord_bot.py"
print("NEURAL DECISIONS TEST OK")
