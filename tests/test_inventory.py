"""Item stacking / slot containers."""
from __future__ import annotations

import unittest

from pigindustry.items import MAX_STACK, Inventory


class TestInventory(unittest.TestCase):
    def test_stacking_and_overflow(self):
        inv = Inventory(3)
        self.assertEqual(inv.add("coal", 10), 0)
        self.assertEqual(inv.count("coal"), 10)
        # 3 slots hold MAX_STACK*3; 10 already present, so 10 are rejected
        self.assertEqual(inv.add("coal", MAX_STACK * 3), 10)
        self.assertEqual(inv.count("coal"), MAX_STACK * 3)

    def test_full_inventory_returns_leftover(self):
        inv = Inventory(1)
        self.assertEqual(inv.add("coal", 100), 100 - MAX_STACK)
        self.assertEqual(inv.count("coal"), MAX_STACK)

    def test_remove_and_compact(self):
        inv = Inventory(4)
        inv.add("iron_ingot", 5)
        inv.add("coal", 3)
        self.assertTrue(inv.remove("iron_ingot", 5))
        self.assertEqual(inv.count("iron_ingot"), 0)
        self.assertFalse(inv.remove("iron_ingot", 1))
        self.assertEqual(inv.count("coal"), 3)
        self.assertIsNone(inv.slots[0])
        self.assertEqual(inv.slots[1].id, "coal")

    def test_remove_need(self):
        inv = Inventory(4)
        inv.add("copper_ingot", 3)
        inv.add("tin_ingot", 1)
        self.assertFalse(inv.remove_need({"copper_ingot": 4, "tin_ingot": 1}))
        self.assertEqual(inv.count("copper_ingot"), 3)
        self.assertTrue(inv.remove_need({"copper_ingot": 3, "tin_ingot": 1}))
        self.assertEqual(inv.count("copper_ingot"), 0)

    def test_serialisation_roundtrip(self):
        inv = Inventory(5)
        inv.add("coal", 12)
        inv.add("copper_wire", 3)
        clone = Inventory.from_list(inv.to_list())
        self.assertEqual(clone.to_list(), inv.to_list())
        self.assertEqual(clone.count("coal"), 12)


if __name__ == "__main__":
    unittest.main()
