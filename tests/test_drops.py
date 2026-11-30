"""Drop / mining regressions: the v0.2.0 crash must never come back.

The bug: data/tiles.json made grass drop item "dirt", but no such item existed.
World.break_tile created the drop, the renderer indexed reg.items[d.item] and
raised KeyError every single frame -- so mining grass bricked the game.
"""
from __future__ import annotations

import unittest
import pathlib

from helpers import flat_world, registry

from pigindustry.world import TILE_AFTER_BREAK


class TestDrops(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def test_every_tile_drop_is_a_real_item(self):
        for tid, tile in self.reg.tiles.items():
            for drop in tile.drops or []:
                self.assertIn(drop["item"], self.reg.items,
                              f"tile {tid} drops unknown item {drop['item']}")

    def test_mining_grass_yields_dirt_that_can_be_picked_up(self):
        w = flat_world()
        px, py = w.spawn
        w.set_tile(px + 1, py, "grass")
        self.assertTrue(w.break_tile(px + 1, py, None, _inv(w)))
        self.assertEqual(w.tile_at(px + 1, py), TILE_AFTER_BREAK["default"])
        ids = [d.item for d in w.drops]
        self.assertIn("dirt", ids, ids)
        inv = _inv(w)
        drop = w.drops[0]
        taken = w.pickup(drop.x, drop.y, inv)
        self.assertEqual(taken, 1, "dirt must be collectable")
        self.assertEqual(inv.count("dirt"), 1)

    def test_break_tile_leaves_the_expected_tile(self):
        w = flat_world()
        px, py = w.spawn
        for tid, tile in self.reg.tiles.items():
            if tile.liquid:
                continue
            x, y = px + 1, py
            w.set_tile(x, y, tid)
            ok = w.break_tile(x, y, tile.need, _inv(w))
            self.assertTrue(ok, tid)
            want = TILE_AFTER_BREAK["ore"] if tile.ore else TILE_AFTER_BREAK["default"]
            self.assertEqual(w.tile_at(x, y), want, tid)

    def test_drop_item_rejects_unknown_ids(self):
        w = flat_world()
        before = len(w.drops)
        w.drop_item(1, 1, "definitely_not_an_item", 4)
        self.assertEqual(len(w.drops), before, "unknown ids must not become ground drops")
        self.assertTrue(any("definitely_not_an_item" in m for _, m in w.logs),
                        "the rejection should be logged once")

    def test_drop_item_rejects_zero_count(self):
        w = flat_world()
        before = len(w.drops)
        w.drop_item(1, 1, "dirt", 0)
        self.assertEqual(len(w.drops), before)

    def test_icon_for_is_total(self):
        """The renderer now asks the registry for icons; it must never raise."""
        for item_id in self.reg.items:
            self.assertIsInstance(self.reg.icon_for(item_id), str)
        self.assertEqual(self.reg.icon_for("nope_not_here"), "items/_missing.png")
        self.assertIsNone(self.reg.item_or_none("nope_not_here"))
        self.assertEqual(self.reg.name_for("nope_not_here"), "nope_not_here")

    def test_placeholder_icon_exists(self):
        path = pathlib.Path(self.reg.data_dir).parent / "assets" / "items" / "_missing.png"
        self.assertTrue(path.is_file(), f"missing placeholder sprite: {path}")


def _inv(world):
    from pigindustry.items import Inventory
    return Inventory(40)


if __name__ == "__main__":
    unittest.main()