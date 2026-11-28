"""Export a slice map of the Kenney 1-Bit pack used as decoration overlays.

Run with the bundled Pillow Python:
    python tools/slice_map.py
"""
from __future__ import annotations

import json
import pathlib

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHEET = ROOT / "kenney_1-bit-pack" / "Tilesheet" / "colored-transparent.png"
OUT = ROOT / "assets" / "raw" / "kenney-slice-map.json"
COLS, ROWS, SRC_TS, STEP = 49, 22, 16, 17


def main():
    sheet = Image.open(SHEET).convert("RGBA")
    slices = {}
    for r in range(ROWS):
        for c in range(COLS):
            idx = r * COLS + c
            x, y = c * STEP, r * STEP
            tile = sheet.crop((x, y, x + SRC_TS, y + SRC_TS))
            px = tile.load()
            colors, covered = {}, 0
            for yy in range(SRC_TS):
                for xx in range(SRC_TS):
                    cr, cg, cb, ca = px[xx, yy]
                    if ca >= 96:
                        covered += 1
                        colors[(cr, cg, cb)] = colors.get((cr, cg, cb), 0) + 1
            if covered == 0:
                continue
            color = max(colors.items(), key=lambda kv: kv[1])[0]
            slices[idx] = {
                "rect": [x, y, SRC_TS, SRC_TS],
                "color": "#%02x%02x%02x" % color,
                "coverage": round(covered / float(SRC_TS * SRC_TS), 4),
            }
    data = {
        "source": "kenney_1-bit-pack/Tilesheet/colored-transparent.png",
        "upstream": "https://kenney.nl/assets/1-bit-pack",
        "license": "CC0-1.0 (public domain, Kenney)",
        "grid": {"cols": COLS, "rows": ROWS, "src": SRC_TS, "step": STEP},
        "use": "16px silhouette slices are nearest-neighbour upscaled to 32px and pasted as decoration overlays",
        "slices": slices,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"slices: {len(slices)} -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
