"""Save / load roundtrip."""
from __future__ import annotations

import pathlib
import tempfile
import unittest

from helpers import flat_world, place, registry
from pigindustry.player import Player
from pigindustry.save import VERSION, load_game, save_game


class TestSave(unittest.TestCase):
    def test_roundtrip(self):
        reg = registry()
        world = flat_world(20, 12)
        player = Player(world, 100.0, 90.0)
        world.set_tile(5, 5, "stone")
        world.set_tile(6, 5, "cable_tin")
        m = place(world, "macerator_lv", 7, 5)
        m.buffer = 111.0
        m.progress = 3
        m.inputs.add("iron_ore", 2)
        world.drop_item(8, 5, "coal", 3)
        world.set_tile(9, 5, "chest")
        world.container_at(9, 5).add("steel_plate", 4)
        world.set_tile(10, 5, "furnace")
        world.furnace_at(10, 5).input.add("iron_ore", 1)
        player.inv.add("coal", 5)
        world.tick_count = 42
        world.turn_count = 9

        with tempfile.TemporaryDirectory() as td:
            path = pathlib.Path(td) / "slot.json"
            save_game(world, player, path)
            self.assertTrue(path.exists())
            loaded = load_game(reg, path)
            self.assertIsNotNone(loaded)
            w2, p2 = loaded
            self.assertEqual(w2.tick_count, 42)
            self.assertEqual(w2.turn_count, 9)
            self.assertEqual(w2.tiles[5][5], "stone")
            self.assertEqual(w2.tiles[5][6], "cable_tin")
            m2 = w2.machine_at(7, 5)
            self.assertIsNotNone(m2)
            self.assertAlmostEqual(m2.buffer, 111.0)
            self.assertEqual(m2.progress, 3)
            self.assertEqual(m2.inputs.count("iron_ore"), 2)
            self.assertEqual(w2.containers[(9, 5)].count("steel_plate"), 4)
            self.assertEqual(w2.furnaces[(10, 5)].input.count("iron_ore"), 1)
            self.assertEqual(sum(d.count for d in w2.drops if d.item == "coal"), 3)
            self.assertEqual(p2.inv.count("coal"), 5)
            # turn engine: the player is snapped to the centre of its tile
            self.assertEqual(p2.tile_pos(), (3, 2))
            self.assertAlmostEqual(p2.x, 3.5 * 32)
            self.assertAlmostEqual(p2.y, 2.5 * 32)

    def test_missing_save_returns_none(self):
        reg = registry()
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNone(load_game(reg, pathlib.Path(td) / "nope.json"))

    def test_version_mismatch_raises(self):
        import json
        reg = registry()
        with tempfile.TemporaryDirectory() as td:
            path = pathlib.Path(td) / "bad.json"
            path.write_text(json.dumps({"version": 999}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_game(reg, path)

    def test_version_constant(self):
        self.assertEqual(VERSION, 2)

    def test_v1_save_still_loads_with_zero_turns(self):
        import json
        reg = registry()
        world = flat_world(10, 8)
        player = Player(world)
        world.tick_count = 7
        with tempfile.TemporaryDirectory() as td:
            path = pathlib.Path(td) / "old.json"
            save_game(world, player, path)
            data = json.loads(path.read_text(encoding="utf-8"))
            data["version"] = 1
            data.pop("turns", None)
            path.write_text(json.dumps(data), encoding="utf-8")
            w2, p2 = load_game(reg, path)
            self.assertEqual(w2.turn_count, 0)
            self.assertEqual(w2.tick_count, 7)
            self.assertEqual(p2.tile_pos(), player.tile_pos())


if __name__ == "__main__":
    unittest.main()