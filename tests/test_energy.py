"""Energy rules must match GregTech Modern's documented behaviour."""
from __future__ import annotations

import unittest

from helpers import flat_world, place, registry


class TestVoltageData(unittest.TestCase):
    def test_tiers(self):
        reg = registry()
        self.assertEqual(reg.tiers["LV"].voltage, 32)
        self.assertEqual(reg.tiers["MV"].voltage, 128)
        self.assertEqual(reg.tiers["HV"].voltage, 512)
        self.assertEqual(reg.tiers["ULV"].voltage, 8)

    def test_buffer_is_voltage_times_64(self):
        world = flat_world()
        m = place(world, "macerator_lv", 2, 2)
        self.assertEqual(m.capacity, 32 * 64)
        mv = place(world, "electrolyzer_mv", 4, 2)
        self.assertEqual(mv.capacity, 128 * 64)

    def test_tin_cable_loss_matches_gt_doc_example(self):
        """32V through 20 tin cables (1V/block) arrives as 12V, i.e. 12 EU per amp."""
        world = flat_world(w=30, h=4)
        for x in range(1, 21):
            world.set_tile(x, 1, "cable_tin")
        gen = place(world, "steam_turbine_lv", 0, 1)
        gen.steam = 500
        machine = place(world, "macerator_lv", 21, 1)
        world.energy.tick()
        self.assertAlmostEqual(machine.buffer, 12.0, places=3)

    def test_annealed_copper_loss_matches_gt_doc_example(self):
        """128V through 20 annealed copper cables (1V/block) arrives as 108V."""
        world = flat_world(w=30, h=4)
        for x in range(1, 21):
            world.set_tile(x, 1, "cable_annealed_copper")
        gen = place(world, "steam_turbine_mv", 0, 1)
        gen.steam = 500
        machine = place(world, "electrolyzer_mv", 21, 1)
        world.energy.tick()
        self.assertAlmostEqual(machine.buffer, 108.0, places=3)

    def test_over_voltage_explodes_machine(self):
        world = flat_world(w=12, h=4)
        for x in range(1, 4):
            world.set_tile(x, 1, "cable_annealed_copper")
        gen = place(world, "steam_turbine_mv", 0, 1)
        gen.steam = 500
        machine = place(world, "macerator_lv", 4, 1)
        world.energy.tick()
        self.assertNotIn((4, 1), world.machines)
        self.assertEqual(world.stats.get("explosions"), 1)
        self.assertTrue(any(d.item == "macerator_lv" for d in world.drops))

    def test_cable_above_voltage_burns_out(self):
        world = flat_world(w=12, h=4)
        world.set_tile(1, 1, "cable_tin")
        gen = place(world, "steam_turbine_mv", 0, 1)
        gen.steam = 500
        place(world, "macerator_lv", 2, 1)
        world.energy.tick()
        self.assertIsNone(world.cable_at(1, 1))
        self.assertTrue(any(d.item == "cable_tin" for d in world.drops))

    def test_too_many_amps_heat_and_burn(self):
        world = flat_world(w=16, h=5)
        for x in range(1, 10):
            world.set_tile(x, 1, "cable_tin")
        g1 = place(world, "steam_turbine_lv", 0, 1)
        g2 = place(world, "steam_turbine_lv", 0, 2)
        g1.steam = g2.steam = 5000
        world.set_tile(0, 2, "cable_tin")
        world.set_tile(1, 2, "cable_tin")
        place(world, "macerator_lv", 10, 1)
        burned = False
        for _ in range(20):
            world.energy.tick()
            if world.cable_at(1, 1) is None:
                burned = True
                break
        self.assertTrue(burned, "an over-amped cable must eventually burn")

    def test_generator_outputs_exactly_one_amp(self):
        world = flat_world(w=12, h=4)
        for x in range(1, 6):
            world.set_tile(x, 1, "cable_tin")
        gen = place(world, "steam_turbine_lv", 0, 1)
        gen.steam = 20
        place(world, "macerator_lv", 6, 1)
        amps_before = world.stats.get("amps", 0)
        world.energy.tick()
        self.assertEqual(world.stats.get("amps", 0) - amps_before, 1)
        self.assertEqual(gen.steam, 0)


if __name__ == "__main__":
    unittest.main()
