"""Data integrity: every id referenced by a recipe or machine must exist."""
from __future__ import annotations

import unittest

from helpers import registry


class TestData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()
        # Strictly items: the old union with tiles is exactly what let the
        # v0.2.0 crash through (grass dropped a "dirt" that was only a tile).
        cls.item_ids = set(cls.reg.items)

    def test_voltage_table_matches_gt(self):
        expected = {"ULV": (8, 7), "LV": (32, 30), "MV": (128, 120), "HV": (512, 480)}
        for tid, (v, va) in expected.items():
            t = self.reg.tier(tid)
            self.assertEqual(t.voltage, v, tid)
            self.assertEqual(t.va, va, tid)
        self.assertEqual(self.reg.buffer_multiplier, 64)
        self.assertEqual(self.reg.overclock_eu_mult, 4)
        self.assertEqual(self.reg.overclock_time_div, 2)

    def test_machine_recipe_types_exist(self):
        for mid, m in self.reg.machines.items():
            if m.recipe_type:
                self.assertIn(m.recipe_type, self.reg.recipes, f"{mid} wants {m.recipe_type}")

    def test_recipe_items_exist(self):
        for kind, recipes in self.reg.recipes.items():
            for r in recipes:
                for item_id in list(r.inputs) + list(r.outputs) + list(r.chance):
                    self.assertIn(item_id, self.item_ids, f"{kind}/{r.id}: {item_id}")

    def test_every_tile_drop_is_an_item(self):
        """A drop id that is not an item can never be picked up and crashes
        the renderer; v0.2.0 shipped exactly that for grass -> "dirt"."""
        for tid, tile in self.reg.tiles.items():
            for drop in getattr(tile, "drops", []) or []:
                self.assertIn(drop["item"], self.reg.items,
                              f"tile {tid} drops {drop['item']}, which is not an item")

    def test_machine_items_exist(self):
        for mid in self.reg.machines:
            self.assertIn(mid, self.reg.items, f"machine {mid} has no item form")

    def test_tile_cables_and_ores_exist(self):
        for tid, tile in self.reg.tiles.items():
            if tile.cable:
                self.assertIn(tile.cable, self.reg.cables, tid)
            if tile.ore:
                self.assertIn(tile.ore, self.reg.materials, tid)

    def test_item_placement_targets_exist(self):
        for iid, item in self.reg.items.items():
            if item.place_tile:
                self.assertIn(item.place_tile, self.reg.tiles, iid)
            if item.place_machine:
                self.assertIn(item.place_machine, self.reg.machines, iid)

    def test_crafting_recipes_are_well_formed(self):
        seen = set()
        for r in self.reg.crafting:
            self.assertNotIn(r.id, seen, f"duplicate crafting id {r.id}")
            seen.add(r.id)
            for out_id in r.outputs:
                self.assertIn(out_id, self.item_ids, r.id)
            for kept in r.keep:
                self.assertIn(kept, self.item_ids, r.id)
            if r.shaped:
                self.assertLessEqual(len(r.pattern), 3, r.id)
                self.assertTrue(all(len(row) <= 3 for row in r.pattern), r.id)
                for row in r.pattern:
                    for ch in row:
                        if ch != " ":
                            self.assertIn(ch, r.key, f"{r.id}: char {ch}")
                for item_id in r.key.values():
                    self.assertIn(item_id, self.item_ids, r.id)
            else:
                for item_id in r.inputs:
                    self.assertIn(item_id, self.item_ids, r.id)

    def test_smelting_recipes_exist(self):
        for r in self.reg.smelting:
            self.assertIn(r.item_in, self.item_ids, r.id)
            self.assertIn(r.item_out, self.item_ids, r.id)

    def test_cable_limits_follow_voltage(self):
        for cid, cable in self.reg.cables.items():
            self.assertIn(cable.max_voltage, (32, 128, 512), cid)
            self.assertGreaterEqual(cable.max_amp, 1)
            self.assertGreaterEqual(cable.loss, 0)

    def test_every_tier_machine_has_a_recipe_or_a_role(self):
        for mid, m in self.reg.machines.items():
            self.assertIn(m.role, ("recipe", "fueled_recipe", "boiler", "generator", "storage"), mid)
            self.assertIn(m.tier, self.reg.tiers, mid)


if __name__ == "__main__":
    unittest.main()