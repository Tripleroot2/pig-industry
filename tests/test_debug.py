"""In-game log ring buffer and debug hooks."""
from __future__ import annotations

import unittest

from helpers import flat_world, place, run_until


class TestDebugLog(unittest.TestCase):
    def test_log_ring_buffer_is_capped(self):
        world = flat_world()
        for i in range(450):
            world.log(f"line {i}")
        self.assertEqual(len(world.logs), 400)
        self.assertEqual(world.logs[-1][1], "line 449")

    def test_log_records_turn_numbers(self):
        world = flat_world()
        world.advance(3)
        world.log("after three turns")
        self.assertEqual(world.logs[-1][0], 3)

    def test_machine_completion_is_logged(self):
        world = flat_world()
        m = place(world, "macerator_lv", 5, 5)
        m.buffer = m.capacity
        m.inputs.add("copper_ore", 2)
        run_until(world, lambda w: any("完成配方" in msg for _, msg in w.logs), 2000)
        text = "\n".join(msg for _, msg in world.logs)
        self.assertIn("研磨机", text)
        self.assertIn("完成配方", text)

    def test_powerstall_is_logged(self):
        world = flat_world()
        m = place(world, "macerator_lv", 5, 5)
        m.inputs.add("copper_ore", 1)
        m.buffer = 0.0
        world.advance(2)
        text = "\n".join(msg for _, msg in world.logs)
        self.assertIn("断电复位", text)


if __name__ == "__main__":
    unittest.main()
