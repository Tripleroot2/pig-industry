"""Validate that every referenced asset exists at 32x32 and is in the manifest."""
from __future__ import annotations

import json
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def main():
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    errors = []
    images = manifest["images"]
    for rel, info in images.items():
        path = ASSETS / rel
        if not path.exists():
            errors.append(f"missing image {rel}")
            continue
        im = Image.open(path)
        if im.size != (info["w"], info["h"]):
            errors.append(f"size mismatch {rel}: file={im.size} manifest={(info['w'], info['h'])}")
        if rel != "ui/panel.png" and not rel.startswith("ui/") and im.size != (32, 32):
            errors.append(f"not 32x32: {rel} {im.size}")

    items = json.loads((ROOT / "data" / "items.json").read_text(encoding="utf-8"))
    icons = manifest["item_icons"]
    for it in items:
        if it["id"] not in icons:
            errors.append(f"item has no icon: {it['id']}")
        elif not (ASSETS / icons[it["id"]]).exists():
            errors.append(f"item icon missing: {it['id']}")

    tiles = json.loads((ROOT / "data" / "tiles.json").read_text(encoding="utf-8"))
    for tid, t in tiles.items():
        sprite = t.get("sprite")
        if sprite and not (ASSETS / sprite).exists():
            errors.append(f"tile sprite missing: {tid} -> {sprite}")
        if sprite and Image.open(ASSETS / sprite).size != (32, 32):
            errors.append(f"tile sprite not 32x32: {tid}")

    machines = json.loads((ROOT / "data" / "machines.json").read_text(encoding="utf-8"))
    for mid in machines:
        for suffix in ("_0.png", "_1.png"):
            p = ASSETS / "machines" / (mid + suffix)
            if not p.exists():
                errors.append(f"machine frame missing: {p.name}")
            elif Image.open(p).size != (32, 32):
                errors.append(f"machine frame not 32x32: {p.name}")

    if errors:
        print("ASSET CHECK FAILED")
        for e in errors:
            print(" -", e)
        return 1
    print(f"asset check ok: {len(images)} images, {len(items)} items, {len(tiles)} tiles, {len(machines)} machines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
