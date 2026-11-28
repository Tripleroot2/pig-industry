"""Write a labelled contact sheet of every generated asset for human review.

The sheet groups images by category (items / tiles / cables / machines / ui), so
a reviewer can ask for a specific slice swap by naming the label.
"""
from __future__ import annotations

import json
import pathlib

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
OUT = ROOT / "docs" / "screenshots" / "contact_sheet.png"
CELL = 76
LABEL_H = 15
COLS = 12
PAD = 8


def category(rel: str) -> str:
    if rel.startswith("items/"):
        return "items"
    if rel.startswith("machines/"):
        return "machines"
    if rel.startswith("ui/"):
        return "ui"
    if rel.startswith("tiles/cable_"):
        return "cables"
    return "tiles"


def main() -> None:
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    smap = json.loads((ASSETS / "raw" / "sprite-map.json").read_text(encoding="utf-8"))
    groups: dict[str, list[str]] = {}
    for rel in manifest["images"]:
        groups.setdefault(category(rel), []).append(rel)
    order = ("tiles", "cables", "items", "machines", "ui")
    blocks = []
    for key in order:
        rels = sorted(groups.get(key, []))
        if rels:
            blocks.append((key, rels))
    cols = COLS
    rows = sum(1 + (len(rels) + cols - 1) // cols for _, rels in blocks)
    width = cols * CELL + 2 * PAD
    height = PAD + rows * (CELL + LABEL_H) + PAD
    sheet = Image.new("RGBA", (width, height), (20, 22, 27, 255))
    draw = ImageDraw.Draw(sheet)
    y = PAD
    for kind, rels in blocks:
        draw.text((PAD, y + 4), f"{kind} ({len(rels)})", fill=(201, 161, 74, 255))
        y += LABEL_H + 4
        for index, rel in enumerate(rels):
            col = index % cols
            x = PAD + col * CELL
            try:
                img = Image.open(ASSETS / rel).convert("RGBA")
                img = img.resize((CELL - 12, CELL - 12), Image.NEAREST)
                sheet.alpha_composite(img, (x + 6, y))
            except Exception as exc:  # noqa: BLE001
                draw.rectangle((x + 6, y + 6, x + CELL - 6, y + CELL - 6), outline=(200, 80, 80))
                print("skip", rel, exc)
            label = rel.split("/")[-1].replace(".png", "")
            entry = smap["entries"].get(rel, {})
            slice_idx = entry.get("slice")
            extra = f" #{slice_idx}" if isinstance(slice_idx, int) else ""
            draw.text((x + 6, y + CELL - 10), (label + extra)[:14], fill=(210, 215, 225, 255))
            if col == cols - 1:
                y += CELL + LABEL_H
        if len(rels) % cols:
            y += CELL + LABEL_H
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT)
    print("wrote", OUT, sheet.size, "assets", sum(len(v) for v in groups.values()))


if __name__ == "__main__":
    main()