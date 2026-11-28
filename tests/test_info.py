"""Hover text: describe_tile / describe_machine / cable and drops."""
from __future__ import annotations

import unittest

from helpers import flat_world, place, registry
from pigindustry import info
from pigindustry.player import Player


class TestInfo(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        self.world = flat_world()
        self.player = Player(self.world)

    def test_out_of_bounds(self):
        lines = info.describe_tile(self.reg, self.world, self.player, -1, 0)
        self.assertIn("界外", lines[0])

    def test_plain_ground_mentions_coordinates(self):
        lines = info.describe_tile(self.reg, self.world, self.player, 3, 3)
        text = "\n".join(lines)
        self.assertIn("草", text)
        self.assertIn("(3, 3)", text)

    def test_standing_tile_is_marked(self):
        tx, ty = self.player.tile_pos()
        lines = info.describe_tile(self.reg, self.world, self.player, tx, ty)
        self.assertIn("你正站在这里", lines[0])

    def test_machine_details(self):
        m = place(self.world, "macerator_lv", 4, 4)
        m.buffer = m.capacity
        m.inputs.add("copper_ore", 2)
        text = "\n".join(info.describe_tile(self.reg, self.world, self.player, 4, 4))
        self.assertIn("研磨机", text)
        self.assertIn("LV", text)
        self.assertIn("EU", text)
        self.assertIn("铜矿", text)

    def test_cable_details_and_connections(self):
        self.world.set_tile(4, 4, "cable_tin")
        self.world.set_tile(5, 4, "cable_tin")
        text = "\n".join(info.describe_tile(self.reg, self.world, self.player, 4, 4))
        self.assertIn("线缆", text)
        self.assertIn("32 V", text)
        self.assertIn("连接：右", text)

    def test_ore_and_tool_requirement(self):
        self.world.set_tile(4, 4, "ore_copper")
        text = "\n".join(info.describe_tile(self.reg, self.world, self.player, 4, 4))
        self.assertIn("矿石", text)
        self.assertIn("需要", text)

    def test_drop_is_listed(self):
        self.world.drop_item(4, 4, "coal", 5)
        text = "\n".join(info.describe_tile(self.reg, self.world, self.player, 4, 4))
        self.assertIn("掉落物", text)
        self.assertIn("×5", text)

    def test_held_item_is_listed(self):
        from pigindustry.items import ItemStack
        self.player.inv.slots[36] = ItemStack("coal", 3)
        text = "\n".join(info.describe_tile(self.reg, self.world, self.player, 4, 4))
        self.assertIn("手持", text)


if __name__ == "__main__":
    unittest.main()