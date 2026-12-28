"""Podgląd na żywo: wierne podsłuchiwanie, paczki bodźców, opisy i brak wpływu na mózg."""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from mucha import live_feed as L

CH, U = 111111111111111111, 222222222222222222
nazwa = {CH: "#kanał", U: "Ktoś"}.get


class Mozg:
    def __init__(self): self.log = []
    def inject(self, key, magnitude=1.0, width=96): self.log.append((key, magnitude, width)); return "a"
    def inject_action_guided_sensory(self, action, key, magnitude, *, width=192): self.log.append((action, key, magnitude, width)); return "b"


b, f = Mozg(), L.LiveFeed(); f.attach(b)
assert b.inject("internal:time", .1, 64) == "a" and b.inject_action_guided_sensory("speak", "voice:speech-drive", -2.0, width=5) == "b"
assert b.log == [("internal:time", .1, 64), ("speak", "voice:speech-drive", -2.0, 5)]      # argumenty i wyniki bez zmian

f = L.LiveFeed(); t = 1000.0
for i in range(7): f.stimulus(f"voice:guild:{CH}:channel:{CH + i}", .18, now=t)
f.stimulus(f"voice:speech:user:{U}", .55, now=t + .1); f.stimulus("voice:speech-drive", -2, "speak", now=t + .1)
assert f.snapshot(0, nazwa, now=t + .2)["stimuli"] == []                                    # otwarta paczka jeszcze nie wychodzi
s = f.snapshot(0, nazwa, now=t + 1); assert len(s["stimuli"]) == 1
assert s["stimuli"][0]["items"] == [
    dict(group="tlo", label="rozgląda się po kanałach", action="", n=7, sum=1.26),
    dict(group="glos", label="głos: Ktoś", action="", n=1, sum=.55),
    dict(group="potrzeby", label="potrzeba mówienia", action="speak", n=1, sum=-2.0)]
f.talk("czyta", "x" * 900, who="Ktoś", where="#kanał"); f.reward(-.1, "powód")
d = f.snapshot(s["seq"], nazwa, now=9e9); assert [len(d["talk"]), len(d["stimuli"]), len(d["talk"][0]["text"])] == [1, 1, 500]
assert d["stimuli"][0]["items"][0]["label"] == "kara: powód"
e = f.snapshot(d["seq"], nazwa, now=9e9); assert not e["talk"] and not e["stimuli"]          # drugi raz to samo nie przychodzi
for i in range(5000): f.talk("czyta", "a"); f.stimulus("internal:time", 1, now=1e10 + 5 * i)
assert len(f._talk) == L.MAX_TALK and len(f._batches) == L.MAX_BATCHES

assert L.describe("text:word:kot", nazwa) == ("czat", "słowo „kot”")
assert L.describe("text:pair:ala|kot", nazwa)[1] == "para słów „ala kot”"
assert L.describe("social:liked-user", nazwa)[1] == "ktoś lubiany" and L.describe(f"social:liked-user:{U}", nazwa)[1] == "ktoś lubiany: Ktoś"
assert str(U) not in L.describe(f"cos:nowego:{U}", lambda i: None)[1]
zrodlo = (ROOT / "mucha/live_feed.py").read_text(encoding="utf-8"); assert "open(" not in zrodlo and "write" not in zrodlo  # nic na dysk
print("LIVE FEED TEST OK")
