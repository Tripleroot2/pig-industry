"""Deterministic world generation."""
from __future__ import annotations

import unittest

from helpers import registry
from pigindustry.worldgen import generate


class TestWorldgen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def test_same_seed_same_world(self):
        a, spawn_a = generate(self.reg, 60, 40, 12345)
        b, spawn_b = generate(self.reg, 60, 40, 12345)
        self.assertEqual(a, b)
        self.assertEqual(spawn_a, spawn_b)

    def test_different_seed_differs(self):
        a, _ = generate(self.reg, 60, 40, 1)
        b, _ = generate(self.reg, 60, 40, 2)
        self.assertNotEqual(a, b)

    def test_tiles_are_known_ids(self):
        tiles, _ = generate(self.reg, 40, 30, 99)
        for row in tiles:
            for tid in row:
                self.assertIn(tid, self.reg.tiles, tid)

    def test_ore_veins_exist(self):
        tiles, _ = generate(self.reg, 60, 40, 2026)
        ores = [tid for row in tiles for tid in row if tid.startswith("ore_")]
        self.assertGreater(len(ores), 20, "world should contain clustered ore veins")

    def test_spawn_is_walkable(self):
        tiles, spawn = generate(self.reg, 40, 30, 5)
        x, y = spawn
        self.assertFalse(self.reg.tiles[tiles[y][x]].solid)

    def test_water_exists(self):
        tiles, _ = generate(self.reg, 60, 40, 77)
        self.assertTrue(any(tid == "water" for row in tiles for tid in row))


if __name__ == "__main__":
    unittest.main()
