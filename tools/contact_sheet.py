"""Write a numbered contact sheet of all assets for human review."""
from __future__ import annotations

import json
import pathlib

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
OUT = ROOT / "docs" / "screenshots" / "contact_sheet.png"
CELL = 64
LABEL_H = 14
COLS = 12


def main():
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    rels = sorted(manifest["item_icons"].values()) + sorted(k for k in manifest["images"] if k.startswith("tiles/"))
    rels = sorted(set(rels))
    rows = (len(rels) + COLS - 1) // COLS
    sheet = Image.new("RGBA", (COLS * CELL, rows * (CELL + LABEL_H)), (20, 22, 27, 255))
    d = ImageDraw.Draw(sheet)
    for i, rel in enumerate(rels):
        img = Image.open(ASSETS / rel).convert("RGBA").resize((CELL - 8, CELL - 8), Image.NEAREST)
        x = (i % COLS) * CELL + 4
        y = (i // COLS) * (CELL + LABEL_H) + 4
        sheet.alpha_composite(img, (x, y))
        label = rel.split("/")[-1].replace(".png", "")
        d.text((x, y + CELL - 2), label[:11], fill=(210, 215, 225, 255))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT)
    print("wrote", OUT, sheet.size, "assets", len(rels))


if __name__ == "__main__":
    main()
