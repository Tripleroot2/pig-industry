"""The asset studio: a human must be able to change a sprite without code.

These tests drive the model layer (no tkinter, no window) so they run headless.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from pigindustry import spritepolicy  # noqa: E402
import asset_studio  # noqa: E402


class TestAssetStudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pygame

        pygame.init()
        pygame.display.set_mode((1, 1))
        cls.pygame = pygame
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = pathlib.Path(cls.tmp.name)
        # Never let a test write the repository's real data files.
        palette_copy = tmp / "palette.json"
        palette_copy.write_text((ROOT / "data" / "palette.json").read_text(encoding="utf-8"),
                                encoding="utf-8")
        cls.model = asset_studio.StudioModel(
            pygame,
            overrides_path=tmp / "sprite_overrides.json",
            palette_path=palette_copy)

    @classmethod
    def tearDownClass(cls):
        cls.pygame.quit()
        cls.tmp.cleanup()

    def test_every_group_is_populated(self):
        groups = self.model.groups()
        self.assertGreaterEqual(len(groups), 4, groups)
        for group in groups:
            self.assertTrue(self.model.in_group(group), f"empty group {group}")

    def test_every_target_resolves_to_a_slice(self):
        for target in self.model.targets:
            idx, source = self.model.slice_of(target)
            self.assertIsInstance(idx, int, target.rel)
            self.assertGreaterEqual(idx, 0, target.rel)
            self.assertLess(idx, spritepolicy.COLS * spritepolicy.ROWS, target.rel)
            self.assertTrue(source, target.rel)

    def test_terrain_items_and_machines_are_all_editable(self):
        tiles = set(self.model.tiles)
        covered = {t.label for t in self.model.in_group("地形")}
        self.assertTrue(tiles & covered, "no terrain is editable")
        self.assertEqual(len(self.model.in_group("机器")), len(self.model.machines))
        self.assertGreater(len(self.model.in_group("物品")), 50)

    def test_override_applies_and_clears(self):
        target = self.model.in_group("地形")[0]
        self.model.set_override(target, 21)
        self.assertEqual(self.model.slice_of(target), (21, "手动指定（覆盖）"))
        self.assertTrue(self.model.dirty)
        self.model.clear_override(target)
        self.assertNotEqual(self.model.slice_of(target)[1], "手动指定（覆盖）")

    def test_save_and_reload_round_trip(self):
        target = self.model.in_group("物品")[0]
        self.model.set_override(target, 33)
        path = self.model.save()
        self.assertFalse(self.model.dirty)
        reloaded = spritepolicy.load_overrides(path)
        self.assertEqual(reloaded.get(target.key), 33)
        self.model.clear_override(target)

    def test_palette_rows_cover_ui_and_terrain(self):
        labels = [label for label, _ in self.model.palette_rows()]
        self.assertTrue(any(label.startswith("界面.") for label in labels), labels[:5])
        self.assertTrue(any(label.startswith("地形.") for label in labels), labels[:5])
        self.assertGreater(len(labels), 40)

    def test_palette_colour_round_trip(self):
        label, where = self.model.palette_rows()[0]
        before = self.model.get_color(where)
        self.model.set_color(where, "#123456")
        self.assertEqual(self.model.get_color(where), "#123456")
        self.model.set_color(where, before)
        self.assertEqual(self.model.get_color(where), before)

    def test_preview_candidates_render(self):
        for group in self.model.groups():
            target = self.model.in_group(group)[0]
            idx, _ = self.model.slice_of(target)
            surf = self.model.candidate(target, idx)
            self.assertGreater(surf.get_width(), 0)
            self.assertGreater(surf.get_height(), 0)

    def test_selftest_cli_produces_a_preview(self):
        png = ROOT / "logs" / "studio_selftest.png"
        if png.exists():
            png.unlink()
        res = subprocess.run([sys.executable, str(TOOLS / "asset_studio.py"), "--selftest"],
                             cwd=str(ROOT), capture_output=True, timeout=600)
        self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", "replace")[-800:])
        self.assertTrue(png.is_file(), "selftest did not write a preview")
        self.assertGreater(png.stat().st_size, 300)


if __name__ == "__main__":
    unittest.main()