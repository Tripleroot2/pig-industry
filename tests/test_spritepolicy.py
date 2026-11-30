"""The shared slice policy must give the builder, editor and tests one answer."""
from __future__ import annotations

import pathlib
import tempfile
import unittest

from helpers import registry

from pigindustry import spritepolicy

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestSpritePolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()
        cls.map = __import__("json").loads(
            (ROOT / "assets" / "raw" / "sprite-map.json").read_text(encoding="utf-8"))

    def test_shape_rules_are_sane(self):
        for shape, rule in spritepolicy.SHAPE_RULES.items():
            lo, hi, solidity, alo, ahi = rule
            self.assertLessEqual(lo, hi, shape)
            self.assertGreaterEqual(lo, 0.0, shape)
            self.assertLessEqual(hi, 1.01, shape)
            self.assertTrue(0.0 <= solidity <= 1.0, shape)
            self.assertLessEqual(alo, ahi, shape)

    def test_every_item_shape_has_a_rule(self):
        for item in self.reg.items.values():
            shape = (getattr(item, "shape", None) or "ingot")
            if shape == "machine":
                continue
            self.assertTrue(shape in spritepolicy.SHAPE_RULES
                            or spritepolicy.DEFAULT_SHAPE_RULE,
                            f"{item.id} uses shape {shape}")

    def test_hash_is_deterministic(self):
        a = spritepolicy.hash_i("tile:grass")
        b = spritepolicy.hash_i("tile:grass")
        self.assertEqual(a, b)
        self.assertNotEqual(a, spritepolicy.hash_i("tile:dirt"))

    def test_override_wins_and_falls_back(self):
        stats = [{"coverage": 0.5, "solidity": 0.9, "aspect": 1.0} for _ in range(50)]
        name = "shape:ingot"
        auto = spritepolicy.pick(stats, name, 0.4, 0.8)
        forced = spritepolicy.pick(stats, name, 0.4, 0.8, overrides={name: 7})
        self.assertEqual(forced, 7)
        self.assertNotEqual(auto, 7)

    def test_invalid_override_is_ignored(self):
        stats = [{"coverage": 0.5, "solidity": 0.9, "aspect": 1.0} for _ in range(10)]
        picked = spritepolicy.pick(stats, "shape:ingot", 0.4, 0.8, overrides={"shape:ingot": 99})
        self.assertLess(picked, 10)

    def test_pick_is_stable_for_the_same_key(self):
        stats = [{"coverage": 0.5, "solidity": 0.9, "aspect": 1.0} for _ in range(30)]
        first = spritepolicy.pick(stats, "tile:grass", 0.4, 0.8)
        again = spritepolicy.pick(stats, "tile:grass", 0.4, 0.8)
        self.assertEqual(first, again)

    def test_override_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "sprite_overrides.json"
            spritepolicy.save_overrides(path, {"tile:grass": 12, "bad key": 3})
            loaded = spritepolicy.load_overrides(path)
            self.assertEqual(loaded.get("tile:grass"), 12)
            self.assertNotIn("bad key", loaded)

    def test_override_file_accepts_both_spellings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "o.json"
            path.write_text('{"overrides": {"tile:dirt": 5, "shape:ingot": {"slice": 9}}}',
                            encoding="utf-8")
            loaded = spritepolicy.load_overrides(path)
            self.assertEqual(loaded["tile:dirt"], 5)
            self.assertEqual(loaded["shape:ingot"], 9)

    def test_missing_override_file_is_fine(self):
        self.assertEqual(spritepolicy.load_overrides(ROOT / "data" / "nope.json"), {})

    def test_slice_coordinates_match_the_grid(self):
        self.assertEqual(spritepolicy.slice_xy(0), (0, 0))
        self.assertEqual(spritepolicy.slice_xy(spritepolicy.COLS), (0, spritepolicy.STEP))
        self.assertEqual(spritepolicy.slice_xy(1), (spritepolicy.STEP, 0))

    def test_stats_from_rgba_matches_expectations(self):
        size = 16
        blank = bytes(size * size * 4)
        stats = spritepolicy.stats_from_rgba(blank, size)
        self.assertEqual(stats["coverage"], 0.0)
        self.assertEqual(stats["bbox"], [0, 0, 0, 0])
        # a fully opaque square
        full = bytes([200, 100, 50, 255]) * (size * size)
        stats = spritepolicy.stats_from_rgba(full, size)
        self.assertAlmostEqual(stats["coverage"], 1.0)
        self.assertAlmostEqual(stats["solidity"], 1.0)
        self.assertAlmostEqual(stats["aspect"], 1.0)
        self.assertEqual(stats["color"], (200, 100, 50))

    def test_sprite_map_entries_are_valid(self):
        entries = self.map["entries"]
        self.assertGreater(len(entries), 100)
        for rel, entry in entries.items():
            self.assertTrue(rel.endswith(".png"), rel)
            self.assertIn("kind", entry, rel)

    def test_every_generated_sprite_is_mapped(self):
        """A sprite with no map entry cannot be edited in the studio."""
        manifest = __import__("json").loads(
            (ROOT / "assets" / "manifest.json").read_text(encoding="utf-8"))
        mapped = set(self.map["entries"])
        missing = sorted(set(manifest["images"]) - mapped - {"items/_missing.png"})
        self.assertFalse(missing, f"unmapped sprites: {missing[:6]}")


if __name__ == "__main__":
    unittest.main()
