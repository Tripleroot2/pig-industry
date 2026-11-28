"""End-to-end: hand tools -> steel -> LV power -> aluminium -> MV machine.

This test is the acceptance bar for v0.1: a player must reach the MV stage
starting from nothing but a pickaxe, wood, stone and ore.
"""
from __future__ import annotations

import unittest

from helpers import craft, drain, flat_world, place, registry, run_until, smelt_n
from pigindustry.player import Player


class TestLVtoMVChain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def setUp(self):
        self.world = flat_world(40, 24, seed=3)
        self.player = Player(self.world, 2.5 * 32, 2.5 * 32)
        self.inv = self.player.inv

    def test_full_chain(self):
        w, inv = self.world, self.inv

        # 1. mining: a pickaxe on copper ore yields the ore item
        w.set_tile(4, 4, "ore_copper")
        inv.add("pickaxe_stone", 1)
        self.assertTrue(w.break_tile(4, 4, "pickaxe", inv))
        w.pickup(4.5, 4.5, inv)
        self.assertGreaterEqual(inv.count("copper_ore"), 1, "mining must drop ore")

        # 2. starting kit that a player gathers by hand
        inv.add("log", 8)
        inv.add("cobblestone", 64)
        inv.add("coal", 96)
        inv.add("sticky_resin", 44)
        inv.add("hammer", 1)
        inv.add("wire_cutters", 1)
        for ore, n in (("iron_ore", 72), ("copper_ore", 48), ("tin_ore", 12),
                       ("bauxite_ore", 24), ("coal_ore", 6), ("redstone_ore", 9)):
            inv.add(ore, n)

        # 3. crafting table + stone furnace (vanilla bootstrap)
        self.assertTrue(craft(inv, "crafting_table"))
        self.assertTrue(craft(inv, "furnace"))
        w.set_tile(6, 4, "furnace")
        f = w.furnace_at(6, 4)
        smelt_n(w, f, "iron_ore", 56, inv)
        smelt_n(w, f, "copper_ore", 28, inv)
        smelt_n(w, f, "tin_ore", 8, inv)
        smelt_n(w, f, "sticky_resin", 40, inv)
        smelt_n(w, f, "coal_ore", 2, inv)
        smelt_n(w, f, "redstone_ore", 9, inv)
        self.assertGreaterEqual(inv.count("iron_ingot"), 56)
        self.assertGreaterEqual(inv.count("rubber_sheet"), 40)

        # 4. primitive blast furnace: iron + coal -> steel, no power needed
        bf = place(w, "primitive_blast_furnace", 8, 8)
        steel_made = 0
        for batch in (18, 18, 18):
            bf.inputs.add("iron_ingot", batch)
            bf.inputs.add("coal", 2 * batch)
            run_until(w, lambda _: bf.outputs.count("steel_ingot") >= batch, batch * 1800 + 600)
            self.assertEqual(bf.outputs.count("steel_ingot"), batch, "blast furnace must make steel")
            steel_made += batch
            drain(bf.outputs, inv)
        self.assertEqual(steel_made, 54)

        # 5. hand-crafted LV machines (hull -> casing -> plates -> gears -> wires)
        self.assertTrue(craft(inv, "steam_boiler_lv"), "boiler needs bronze plates")
        self.assertTrue(craft(inv, "steam_turbine_lv"), "turbine needs an LV hull")
        self.assertTrue(craft(inv, "macerator_lv"), "macerator needs an LV hull")
        self.assertTrue(craft(inv, "electrolyzer_lv"), "LV electrolyzer needs an LV hull")

        # 6. LV power plant: water + boiler + turbine + tin bus
        w.set_tile(10, 6, "water")
        boiler = place(w, "steam_boiler_lv", 11, 6)
        place(w, "steam_turbine_lv", 12, 6)
        for x in (13, 14, 15):
            w.set_tile(x, 6, "cable_tin")
        macerator = place(w, "macerator_lv", 16, 6)
        electrolyzer = place(w, "electrolyzer_lv", 15, 7)
        boiler.inputs.add("coal", 40)

        def pump(predicate, budget):
            """Tick with a stocked boiler and a macerator that never clogs up."""
            for _ in range(budget):
                if boiler.inputs.count("coal") < 8:
                    boiler.inputs.add("coal", 56)
                if macerator.outputs.total() >= 20:
                    drain(macerator.outputs, inv)
                w.tick()
                if predicate():
                    return True
            return False

        # 7. maceration is two steps in GT too: ore -> crushed -> dust
        macerator.inputs.add("bauxite_ore", 24)
        self.assertTrue(pump(lambda: inv.count("bauxite_crushed") +
                             macerator.outputs.count("bauxite_crushed") >= 48, 30000),
                        "macerator must crush bauxite")
        drain(macerator.outputs, inv)
        crushed = inv.count("bauxite_crushed")
        self.assertGreaterEqual(crushed, 48)
        macerator.inputs.add("bauxite_crushed", crushed)
        self.assertTrue(pump(lambda: inv.count("bauxite_dust") +
                             macerator.outputs.count("bauxite_dust") >= 48, 30000),
                        "macerator must turn crushed bauxite into dust")
        drain(macerator.outputs, inv)
        self.assertLessEqual(macerator.buffer, macerator.capacity)

        # 8. electrolysis: bauxite dust -> aluminium dust (20 EU/t, LV)
        have_dust = inv.count("bauxite_dust")
        self.assertGreaterEqual(have_dust, 48)
        electrolyzer.inputs.add("bauxite_dust", have_dust)
        self.assertTrue(pump(lambda: electrolyzer.outputs.count("aluminium_dust") >= 24, 40000),
                        "LV electrolyzer must yield aluminium dust")
        drain(electrolyzer.outputs, inv)

        # 9. aluminium ingots, then MV casing / hull / machines by hand
        smelt_n(w, f, "aluminium_dust", 24, inv)
        self.assertGreaterEqual(inv.count("aluminium_ingot"), 24, "aluminium needs a smelt")
        self.assertTrue(craft(inv, "steam_turbine_mv"), "MV turbine needs an MV hull")
        self.assertTrue(craft(inv, "electrolyzer_mv"), "MV electrolyzer needs an MV hull")
        self.assertGreaterEqual(inv.count("steam_turbine_mv"), 1)
        self.assertGreaterEqual(inv.count("electrolyzer_mv"), 1)

        # 10. MV annex: steam turbine on an annealed copper line
        mv_turbine = place(w, "steam_turbine_mv", 24, 6)
        mv_turbine.steam_capacity = 20000.0
        mv_turbine.steam = 20000.0
        w.set_tile(23, 6, "cable_annealed_copper")
        w.set_tile(22, 6, "cable_annealed_copper")
        mv_electrolyzer = place(w, "electrolyzer_mv", 21, 6)
        mv_electrolyzer.inputs.add("bauxite_dust", 2)
        run_until(w, lambda _: mv_electrolyzer.outputs.count("aluminium_dust") >= 1, 600)
        self.assertGreater(mv_electrolyzer.outputs.count("aluminium_dust"), 0,
                           "MV machine must run on MV power")
        self.assertGreater(mv_electrolyzer.buffer, 0)
        self.assertEqual(w.stats.get("explosions", 0), 0, "no machine may explode on the intended chain")
        self.assertEqual(w.machine_at(21, 6), mv_electrolyzer)


if __name__ == "__main__":
    unittest.main()