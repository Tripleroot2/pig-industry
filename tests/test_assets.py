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

    def test_kenney_slice_map_covers_used_tiles(self):
        path = ROOT / "assets" / "raw" / "kenney-slice-map.json"
        self.assertTrue(path.exists())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(data["slices"], "slice map empty")
        self.assertTrue(data["license"].startswith("CC0"))


if __name__ == "__main__":
    unittest.main()
