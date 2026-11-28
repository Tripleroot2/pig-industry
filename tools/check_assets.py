"""Validate the generated asset set against the data files and the slice map."""
from __future__ import annotations

import json
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def main() -> int:
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    palette = json.loads((ROOT / "data" / "palette.json").read_text(encoding="utf-8"))
    items = json.loads((ROOT / "data" / "items.json").read_text(encoding="utf-8"))
    tiles = json.loads((ROOT / "data" / "tiles.json").read_text(encoding="utf-8"))
    machines = json.loads((ROOT / "data" / "machines.json").read_text(encoding="utf-8"))
    smap_path = ASSETS / "raw" / "sprite-map.json"
    errors: list[str] = []

    if not smap_path.exists():
        errors.append("missing assets/raw/sprite-map.json (run tools/build_assets.py)")
        smap = {"entries": {}, "grid": {"cols": 49, "rows": 22}}
    else:
        smap = json.loads(smap_path.read_text(encoding="utf-8"))

    images = manifest["images"]
    for rel, info in images.items():
        path = ASSETS / rel
        if not path.exists():
            errors.append(f"missing image {rel}")
            continue
        im = Image.open(path)
        if im.size != (info["w"], info["h"]):
            errors.append(f"size mismatch {rel}: file={im.size} manifest={(info['w'], info['h'])}")
        if not rel.startswith("ui/") and rel != "player/pig.png" and im.size != (32, 32):
            errors.append(f"not 32x32: {rel} {im.size}")
        if rel not in smap["entries"]:
            errors.append(f"no sprite-map entry: {rel}")
        im.close()
    for rel in smap["entries"]:
        if rel not in images:
            errors.append(f"stale sprite-map entry: {rel}")

    icons = manifest["item_icons"]
    for it in items:
        if it["id"] not in icons:
            errors.append(f"item has no icon: {it['id']}")
        elif not (ASSETS / icons[it["id"]]).exists():
            errors.append(f"item icon missing: {it['id']}")

    for tid, t in tiles.items():
        if tid not in palette.get("terrain", {}):
            errors.append(f"palette missing terrain: {tid}")
        sprite = t.get("sprite")
        if sprite:
            if not (ASSETS / sprite).exists():
                errors.append(f"tile sprite missing: {tid} -> {sprite}")
            elif Image.open(ASSETS / sprite).size != (32, 32):
                errors.append(f"tile sprite not 32x32: {tid}")
        if t.get("cable"):
            for mask in range(16):
                rel = f"tiles/{tid}_{mask:02d}.png"
                if rel not in images:
                    errors.append(f"missing cable mask: {rel}")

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
    masks = sum(16 for t in tiles.values() if t.get("cable"))
    print(f"asset check ok: {len(images)} images, {len(items)} items, {len(tiles)} tiles "
          f"({masks} cable masks), {len(machines)} machines, {len(smap['entries'])} slice-mapped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
