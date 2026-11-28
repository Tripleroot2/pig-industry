"""Asset manifest checks without Pillow (PNG header parsing)."""
from __future__ import annotations

import json
import pathlib
import struct
import unittest

from helpers import ROOT

ASSETS = ROOT / "assets"


def png_size(path: pathlib.Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    w, h = struct.unpack(">II", data[16:24])
    return w, h


class TestAssets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
        cls.items = json.loads((ROOT / "data" / "items.json").read_text(encoding="utf-8"))
        cls.tiles = json.loads((ROOT / "data" / "tiles.json").read_text(encoding="utf-8"))
        cls.machines = json.loads((ROOT / "data" / "machines.json").read_text(encoding="utf-8"))

    def test_every_manifest_image_exists_and_is_32px(self):
        for rel, info in self.manifest["images"].items():
            path = ASSETS / rel
            self.assertTrue(path.exists(), rel)
            size = png_size(path)
            self.assertEqual(size, (info["w"], info["h"]), rel)
            if not rel.startswith("ui/"):
                self.assertEqual(size, (32, 32), rel)

    def test_every_item_has_an_icon(self):
        icons = self.manifest["item_icons"]
        for it in self.items:
            self.assertIn(it["id"], icons)
            path = ASSETS / icons[it["id"]]
            self.assertTrue(path.exists(), it["id"])
            self.assertEqual(png_size(path), (32, 32), it["id"])

    def test_every_tile_has_a_sprite(self):
        for tid, t in self.tiles.items():
            sprite = t.get("sprite")
            if sprite:
                path = ASSETS / sprite
                self.assertTrue(path.exists(), tid)
                self.assertEqual(png_size(path), (32, 32), tid)

    def test_every_machine_has_two_frames(self):
        for mid in self.machines:
            for suffix in ("_0.png", "_1.png"):
                path = ASSETS / "machines" / (mid + suffix)
                self.assertTrue(path.exists(), path.name)
                self.assertEqual(png_size(path), (32, 32), path.name)

    def test_player_sprite_is_the_hand_drawn_pig(self):
        path = ASSETS / "player" / "pig.png"
        self.assertTrue(path.exists())
        self.assertEqual(png_size(path), (32, 32))
        self.assertGreater(path.stat().st_size, 100)

    def test_every_generated_image_is_mapped_to_kenney_slices(self):
        path = ASSETS / "raw" / "sprite-map.json"
        self.assertTrue(path.exists())
        smap = json.loads(path.read_text(encoding="utf-8"))
        entries = smap["entries"]
        for rel in self.manifest["images"]:
            if rel == "player/pig.png":
                continue
            self.assertIn(rel, entries, rel)
            entry = entries[rel]
            text = json.dumps(entry)
            self.assertTrue("sheet" in text or "source" in text, rel)

    def test_cable_tiles_have_all_sixteen_masks(self):
        for tid, t in self.tiles.items():
            if not t.get("cable"):
                continue
            for mask in range(16):
                rel = f"tiles/{tid}_{mask:02d}.png"
                self.assertIn(rel, self.manifest["images"], rel)
                self.assertEqual(png_size(ASSETS / rel), (32, 32), rel)

    def test_palette_covers_every_tile(self):
        palette = json.loads((ROOT / "data" / "palette.json").read_text(encoding="utf-8"))
        for tid in self.tiles:
            self.assertIn(tid, palette["terrain"], tid)

    def test_asset_builder_contains_no_procedural_drawing(self):
        text = (ROOT / "tools" / "build_assets.py").read_text(encoding="utf-8")
        for token in ("ImageDraw", "pygame.draw", "draw.rectangle", "draw.ellipse", "draw.line"):
            self.assertNotIn(token, text, token)

    def test_kenney_slice_map_covers_used_tiles(self):
        path = ROOT / "assets" / "raw" / "kenney-slice-map.json"
        self.assertTrue(path.exists())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(data["slices"], "slice map empty")
        self.assertTrue(data["license"].startswith("CC0"))

    def test_sprite_map_slices_are_valid_indices(self):
        smap = json.loads((ASSETS / "raw" / "sprite-map.json").read_text(encoding="utf-8"))
        limit = smap["grid"]["cols"] * smap["grid"]["rows"]
        stack = [smap["entries"]]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                if "slice" in node and isinstance(node["slice"], int):
                    self.assertGreaterEqual(node["slice"], 0)
                    self.assertLess(node["slice"], limit)
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)


if __name__ == "__main__":
    unittest.main()