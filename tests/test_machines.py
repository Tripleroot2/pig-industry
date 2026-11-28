"""Machine rules: buffer, overclock, powerstall, recipe completion."""
from __future__ import annotations

import unittest

from helpers import registry


class TestMachineRules:
    pass


class TestMachines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def setUp(self):
        self.reg = registry()
        from helpers import flat_world
        self.world = flat_world(20, 10)

    def _machine(self, mid="macerator_lv", x=2, y=2):
        from helpers import place
        return place(self.world, mid, x, y)

    def test_overclock_is_four_times_eu_and_half_duration(self):
        from pigindustry.registry import Recipe
        m = self._machine("electrolyzer_mv")
        r = Recipe("fake", "macerator", {"a": 1}, {"b": 1}, eu=2, ticks=400, tier="LV")
        eu, ticks = m.effective_recipe(r)
        self.assertEqual(eu, 4 * 2)
        self.assertEqual(ticks, 400 // 2)
        # two tiers above: x16 EU/t, /4 duration
        r2 = Recipe("fake2", "macerator", {"a": 1}, {"b": 1}, eu=2, ticks=400, tier="ULV")
        eu2, ticks2 = m.effective_recipe(r2)
        self.assertEqual(eu2, 2 * 16)
        self.assertEqual(ticks2, 400 // 4)

    def test_powerstall_keeps_inputs_and_resets_progress(self):
        m = self._machine()
        m.inputs.add("copper_ore", 1)
        for _ in range(3):
            m.tick(self.world)
        self.assertEqual(m.progress, 0)
        self.assertEqual(m.status, "断电复位")
        self.assertEqual(m.inputs.count("copper_ore"), 1)
        m.buffer = m.capacity
        for _ in range(self.reg.powerstall_ticks + 3):
            m.tick(self.world)
        self.assertIsNotNone(m.recipe)
        self.assertGreater(m.progress, 0)

    def test_recipe_completes_consumes_inputs_and_fills_outputs(self):
        m = self._machine()
        recipe = next(r for r in self.reg.recipes_for("macerator", "LV") if r.id == "copper_ore")
        m.inputs.add("copper_ore", 1)
        m.buffer = m.capacity
        for _ in range(recipe.ticks + 5):
            m.tick(self.world)
        self.assertEqual(m.inputs.count("copper_ore"), 0)
        self.assertGreaterEqual(m.outputs.count("copper_crushed"), 1)

    def test_no_recipe_means_idle_and_no_output(self):
        m = self._machine()
        m.buffer = m.capacity
        for _ in range(50):
            m.tick(self.world)
        self.assertEqual(m.status, "待机")
        self.assertEqual(sum(s.count for s in m.outputs.slots if s), 0)

    def test_boiler_needs_water_and_fuel(self):
        m = self._machine("steam_boiler_lv", 4, 4)
        m.tick(self.world)
        self.assertEqual(m.status, "缺水")
        self.world.set_tile(5, 4, "water")
        m.tick(self.world)
        self.assertEqual(m.status, "缺煤")
        m.inputs.add("coal", 1)
        m.tick(self.world)
        self.assertGreater(m.steam, 0)
        self.assertEqual(m.status, "燃烧中")

    def test_turbine_consumes_steam_and_reports_status(self):
        m = self._machine("steam_turbine_lv", 6, 4)
        m.tick(self.world)
        self.assertEqual(m.status, "缺蒸汽")
        m.steam = 100
        self.assertTrue(m.can_generate())
        self.assertTrue(m.consume_steam())
        self.assertEqual(m.steam, 80)

    def test_save_dict_roundtrip_keeps_state(self):
        from pigindustry.machines import Machine
        m = self._machine()
        m.buffer = 123.5
        m.progress = 7
        m.inputs.add("iron_ore", 2)
        clone = Machine.from_dict(self.reg, m.to_dict())
        self.assertEqual(clone.mid, m.mid)
        self.assertAlmostEqual(clone.buffer, 123.5)
        self.assertEqual(clone.progress, 7)
        self.assertEqual(clone.inputs.count("iron_ore"), 2)


if __name__ == "__main__":
    unittest.main()
