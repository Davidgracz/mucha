"""Odbiór klatek z moda bez serwera gry i plików konektomu."""
import asyncio
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mucha import minecraft_mind as mm


class VisionBufferTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        client = SimpleNamespace(
            cfg=SimpleNamespace(minecraft=SimpleNamespace(control="neurons")),
            language=SimpleNamespace(minecraft_links=dict), paused=False, decisions=None,
        )
        self.mind = mm.MinecraftMind(client)
        self.mind._circuits = SimpleNamespace(appetite=0.5)

    async def test_latest_image_with_hit_once(self):
        for angle in (-90.0, 0.0, 90.0, 180.0):
            with self.subTest(angle=angle):
                await self.mind.receive(dict(type="vision", hurt=angle, air=False))
                latest = dict(type="vision", air=True)
                await self.mind.receive(latest)
                frame = self.mind._take_vision()
                self.assertEqual(frame, {**latest, "hurt": angle})
                self.assertNotIn("hurt", latest)
                inputs = self.mind._stimuli(frame)
                self.assertIn("touch", inputs)
                self.assertEqual(inputs["loom"], mm.feel({"hurt": angle})["loom"])
                await self.mind.receive(latest)
                self.assertNotIn("touch", self.mind._stimuli(self.mind._take_vision()))

    def look(self, left=0.0, right=0.0, escape=0.0, **vision):
        levels = {"escape:left": left, "escape:right": right}
        self.mind._watch_hit(SimpleNamespace(levels=levels, escape=escape), vision)

    async def test_hit_in_journal(self):
        rows = []
        self.mind.client.decisions = SimpleNamespace(
            record=lambda kind, chosen, **data: rows.append((kind, chosen, data)))
        monster = dict(kind="monster", distance=3.0, closing=1.0)
        self.look(1.0, 0.5)
        self.look(4.0, 1.0, hurt=-90.0, objects=[monster])
        self.look(7.0, 2.0, escape=1.0)
        for _ in range(mm.HIT_LOOKS - 3):
            self.look(2.0, 1.0)
        self.assertEqual(rows, [], "za wcześnie")
        self.look(2.0, 1.0)
        (kind, chosen, data), = rows
        self.assertEqual((kind, chosen, data["angle"]), ("hit", "ucieka", -90.0))
        self.assertEqual((data["before"], data["after"][:2]), ((1.0, 0.5), [(4.0, 1.0), (7.0, 2.0)]))
        self.assertEqual((data["escape_look"], data["near"]), (2, [["monster", 3.0, 1.0]]))
        self.look(2.0, 1.0)
        self.assertEqual(len(rows), 1, "zwykłe spojrzenie nie jest ciosem")
        # Uciekała już przed ciosem, a kolejny cios zamyka poprzedni wpis.
        self.look(6.0, 1.0, escape=1.0)
        self.look(6.0, 1.0, escape=1.0, hurt=0.0)
        self.look(1.0, 1.0, hurt=90.0)
        self.assertEqual(rows[1][1], "ucieka dalej")
        await self.mind.stop()
        self.assertEqual((rows[2][1], len(rows)), ("nie ucieka", 3))

    async def test_flight_journal_tells_who_is_near(self):
        rows = []
        self.mind.client.decisions = SimpleNamespace(
            record=lambda kind, chosen, **data: rows.append((kind, chosen, data)))
        self.mind.client.minecraft = SimpleNamespace(send=AsyncMock())
        self.mind._circuits.state = np.zeros(4, np.float32)
        levels = {f"{key}:{side}": 0.0 for side in ("left", "right")
                  for key in ("escape", "pursuit", "steer", "course", "power", "land", "feed")}
        people = [dict(kind=kind, distance=distance, closing=0.0)
                  for kind, distance in (("monster", 1.0), ("player", 9.04), ("player", 20.0))]
        still = mm.FlyCircuits._decode(levels)
        await self.mind._steer(still, dict(air=False, objects=people))
        await self.mind._steer(still, dict(air=True, objects=[]))
        self.assertEqual([(row[:2], row[2]["player"]) for row in rows],
                         [(("fly", "siedzi"), 9.0), (("fly", "leci"), None)])

    async def test_last_hit_wins(self):
        for angle in (-90.0, 90.0, 0.0):
            await self.mind.receive(dict(type="vision", hurt=angle))
        await self.mind.receive(dict(type="vision"))
        self.assertEqual(self.mind._take_vision()["hurt"], 0.0)

    async def test_expiry_counts_from_original_hit(self):
        with patch.object(mm, "time") as clock:
            clock.monotonic.return_value = 10.0
            await self.mind.receive(dict(type="vision", hurt=60.0))
            clock.monotonic.return_value += mm.BLIND_SECONDS / 2
            await self.mind.receive(dict(type="vision"))
            clock.monotonic.return_value += mm.BLIND_SECONDS / 2
            self.assertNotIn("hurt", self.mind._take_vision())

    async def test_pause_and_stop(self):
        shot = dict(type="vision", hurt=45.0)
        await self.mind.receive(shot)
        self.mind.client.paused = True
        self.assertIsNone(self.mind._take_vision())
        await self.mind.receive(shot)
        self.mind.client.paused = False
        self.assertNotIn("hurt", self.mind._take_vision())
        await self.mind.receive(shot)
        await self.mind.stop()
        self.assertIsNone(self.mind._take_vision())
        await self.mind.receive(dict(type="vision"))
        self.assertNotIn("hurt", self.mind._take_vision())


if __name__ == "__main__":
    unittest.main()
