"""Crafting window action: consume the grid and spend one turn."""
from __future__ import annotations

import unittest

from helpers import flat_world, registry
from pigindustry.items import ItemStack
from pigindustry.player import Player
from pigindustry.ui import CraftingWindow


class StubApp:
    def __init__(self, reg, world, player):
        self.reg = reg
        self.world = world
        self.player = player
        self.window = None
        self.turns = 0

    def end_turn(self, turns: int = 1) -> None:
        self.turns += turns

    def close_window(self) -> None:
        self.window = None


class TestCraftingWindow(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        self.world = flat_world()
        self.player = Player(self.world)
        self.app = StubApp(self.reg, self.world, self.player)

    def _single_recipe(self):
        for r in self.reg.crafting:
            if r.shaped or not r.inputs:
                continue
            if len(r.inputs) != 1 or len(r.outputs) != 1:
                continue
            item_id, n = next(iter(r.inputs.items()))
            out_id = next(iter(r.outputs))
            if n == 1 and item_id not in r.keep and out_id not in r.keep:
                return r, item_id, out_id
        raise AssertionError("no single-input shapeless recipe found")

    def test_craft_click_consumes_and_spends_a_turn(self):
        recipe, item_id, out_id = self._single_recipe()
        win = CraftingWindow(self.app)
        win.grid_inv.slots[0] = ItemStack(item_id, 1)
        win.refresh()
        self.assertIsNotNone(win.matched, recipe.id)
        win.craft_click()
        self.assertEqual(win.grid_inv.count(item_id), 0)
        self.assertEqual(self.player.inv.count(out_id), recipe.outputs[out_id])
        self.assertEqual(self.app.turns, 1)

    def test_craft_click_is_free_when_grid_does_not_match(self):
        win = CraftingWindow(self.app)
        win.refresh()
        self.assertIsNone(win.matched)
        win.craft_click()
        self.assertEqual(self.app.turns, 0)


if __name__ == "__main__":
    unittest.main()
