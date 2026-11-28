"""Synchronous turn engine: grid steps, blocked bumps, 5 ticks per turn."""
from __future__ import annotations

import unittest

from helpers import flat_world, place, registry, run_until
from pigindustry.config import TICKS_PER_TURN, TILE
from pigindustry.player import Player


def player_at(world, tx=2, ty=2):
    return Player(world, (tx + 0.5) * TILE, (ty + 0.5) * TILE)


class TestTurnEngine(unittest.TestCase):
    def test_step_moves_exactly_one_tile(self):
        world = flat_world()
        p = player_at(world)
        self.assertTrue(p.step(1, 0))
        self.assertEqual(p.tile_pos(), (3, 2))
        self.assertAlmostEqual(p.x, 3.5 * TILE)

    def test_solid_tile_blocks_the_step(self):
        world = flat_world()
        world.set_tile(3, 2, "stone")
        p = player_at(world)
        self.assertFalse(p.step(1, 0))
        self.assertEqual(p.tile_pos(), (2, 2))

    def test_machine_tile_blocks_the_step(self):
        world = flat_world()
        place(world, "macerator_lv", 3, 2)
        p = player_at(world)
        self.assertFalse(p.step(1, 0))

    def test_diagonal_needs_both_orthogonal_tiles_free(self):
        world = flat_world()
        p = player_at(world)
        self.assertTrue(p.step(1, 1))
        self.assertEqual(p.tile_pos(), (3, 3))
        # a wall on either orthogonal neighbour closes the corner
        world.set_tile(4, 3, "stone")
        self.assertFalse(p.step(1, 1))
        world.set_tile(4, 3, "grass")
        world.set_tile(3, 4, "stone")
        self.assertFalse(p.step(1, 1))

    def test_advance_runs_ticks_per_turn(self):
        world = flat_world()
        world.advance()
        self.assertEqual(world.turn_count, 1)
        self.assertEqual(world.tick_count, TICKS_PER_TURN)
        world.advance(3)
        self.assertEqual(world.turn_count, 4)
        self.assertEqual(world.tick_count, 4 * TICKS_PER_TURN)

    def test_machine_progress_follows_turns(self):
        world = flat_world()
        m = place(world, "macerator_lv", 5, 5)
        m.buffer = m.capacity
        m.inputs.add("copper_ore", 4)
        world.advance(2)
        self.assertGreater(m.progress, 0)
        self.assertLess(m.buffer, m.capacity)

    def test_machine_finishes_within_advance_budget(self):
        world = flat_world()
        m = place(world, "macerator_lv", 5, 5)
        m.buffer = m.capacity
        m.inputs.add("copper_ore", 4)
        run_until(world, lambda w: m.outputs.count("copper_crushed") > 0, 2000)
        self.assertGreater(m.outputs.count("copper_crushed"), 0)


if __name__ == "__main__":
    unittest.main()