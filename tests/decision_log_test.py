"""Dziennik decyzji nie zmienia mózgu i nie zapisuje prywatnych danych: python tests/decision_log_test.py"""
import json, sys, tempfile, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from mucha.brain import FlyBrain
from mucha.config import load_config
from mucha.connectome import Connectome
from mucha.decision_log import DecisionLog

cfg = load_config(ROOT / "config.toml")
object.__setattr__(cfg.brain, "state_file", Path(tempfile.gettempdir()) / "mucha-test-brak-stanu.npz")
object.__setattr__(cfg.brain, "backend", "cpu")
c = Connectome.load(ROOT / "data" / "connectome")
USER, GUILD = 123456789012345678, 987654321098765432
SECRET = "tajnesłowo"


def scenario(b):
    """Te same bodźce i ten sam szum; zwraca wybory i końcowy stan."""
    np.random.seed(5); out = []
    keys = [f"voice-affinity:{GUILD}:{876543210987654321 + i}" for i in range(12)]
    rows = [(SECRET, 9.0), ("inne", 5.0), ("drugie", 4.0)]
    t = time.perf_counter()
    for i in range(12):
        b.inject_text(f"hej {SECRET} co tam?", USER, i % 2 == 0)
        b.inject_action_guided_sensory("speak", f"social-aversion:{USER}", -0.5)
        b.step(2)
        out.append(b.voice_action_decision(connected=bool(i % 2))["action"])
        out.append(b.choose_option({k: 0.1 * (j % 4) for j, k in enumerate(keys)})[0])
        out.append(b.choose_token(rows)); out.append(b.rare_burst("rare-audio", 0.01))
    return out, np.array(b.state), time.perf_counter() - t


plain = FlyBrain(c, cfg.brain); scenario(plain); plain.state[:] = 0; plain._rare_stats.clear()
with tempfile.TemporaryDirectory() as folder:
    a = FlyBrain(c, cfg.brain); b = FlyBrain(c, cfg.brain)
    d = DecisionLog(folder); d.attach(b); d.start(info=["test"])
    out_a, state_a, _ = scenario(a); out_b, state_b, _ = scenario(b)
    assert out_a == out_b, "dziennik zmienił decyzje"
    assert np.array_equal(state_a, state_b), "dziennik zmienił stan sieci"
    n = 20_000; t = time.perf_counter()
    for i in range(n): d.stimulus(f"voice-user:{USER}", 0.1)
    per = (time.perf_counter() - t) / n * 1e6
    d.record("zly wpis", "x", obiekt=object()); d.record("po bledzie", "x")
    d.close()
    text = "".join(p.read_text(encoding="utf-8") for p in Path(folder).glob("*.jsonl"))
    rows = [json.loads(x) for x in text.splitlines()]
    kinds = [r["kind"] for r in rows]
    assert [kinds.count(k) for k in ("start", "voice_action", "option", "token", "rare_burst")] == [1, 12, 12, 12, 12], kinds
    assert "po bledzie" in kinds, "zły wpis zatrzymał dziennik"
    for private in (SECRET, "drugie", str(USER), str(GUILD), "8765432109876543"):
        assert private not in text, private
    voice = [r for r in rows if r["kind"] == "voice_action"]
    assert [r["chosen"] for r in voice] == out_b[0::4] and all(r["stimuli"] for r in voice)
    option = next(r for r in rows if r["kind"] == "option")
    assert option["chosen"] in option["options"] and len(option["options"]) == 12
    # ten sam człowiek i kanał mają ten sam pseudonim także po ponownym uruchomieniu
    e = DecisionLog(folder); assert e.name(f"voice-user:{USER}") == d.name(f"voice-user:{USER}"); e.close()
print("wpis bodźca:", round(per, 1), "µs, bajtów na decyzję:", len(text) // len(rows))
print("DECISION LOG TEST OK")
