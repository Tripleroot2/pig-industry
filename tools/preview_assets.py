"""Audit generated sprites: size, palette size, ASCII preview.

Run with the bundled Pillow Python:
    python tools/preview_assets.py [rel ...]
"""
from __future__ import annotations

import json
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
RAMP = " .:-=+*#%@"


def ascii_img(rel: str, step: int = 2) -> str:
    im = Image.open(ASSETS / rel).convert("RGBA")
    out = []
    for y in range(0, im.height, step):
        row = ""
        for x in range(0, im.width, step):
            r, g, b, a = im.getpixel((x, y))
            if a < 96:
                row += " "
                continue
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            row += RAMP[min(len(RAMP) - 1, int(lum * (len(RAMP) - 1) + 0.5))]
        out.append(row)
    return "\n".join(out)


def main(argv):
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    images = manifest["images"]
    print(f"images {len(images)}  item icons {len(manifest['item_icons'])}")
    bad = [p for p in images if Image.open(ASSETS / p).size != (32, 32)]
    print(f"not 32x32: {len(bad)} {bad[:5]}")
    maxc, worst = 0, None
    for p in images:
        im = Image.open(ASSETS / p).convert("RGBA")
        cols = {(r, g, b) for (r, g, b, a) in im.getdata() if a > 96}
        if len(cols) > maxc:
            maxc, worst = len(cols), p
    print(f"max distinct colours {maxc} ({worst})")
    for rel in (argv or ["tiles/grass.png", "tiles/stone.png", "tiles/water.png",
                         "tiles/ore_copper.png", "tiles/cable_tin_15.png",
                         "items/copper_ingot.png", "items/copper_dust.png",
                         "items/steel_plate.png", "machines/macerator_lv_0.png"]):
        print("---", rel)
        print(ascii_img(rel))


if __name__ == "__main__":
    main(sys.argv[1:])
