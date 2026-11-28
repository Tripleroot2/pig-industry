"""Build every sprite from the Kenney 1-Bit Pack sheets only.

Sources
-------
* colored.png          -> flat base blocks (its dark background is recoloured)
* colored-transparent.png -> silhouettes for overlays, items, machines, cables, UI

Every 16px slice is recoloured, composited and upscaled 2x (nearest) to 32px.
No drawing primitives are used: every opaque pixel comes from a Kenney slice.

Run with a Pillow-enabled Python (the DSH bundled runtime has Pillow):
    python tools/build_assets.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
DATA = ROOT / "data"
SHEETS = {
    "colored": ROOT / "kenney_1-bit-pack" / "Tilesheet" / "colored.png",
    "transparent": ROOT / "kenney_1-bit-pack" / "Tilesheet" / "colored-transparent.png",
}
COLS, ROWS, SRC_TS, STEP = 49, 22, 16, 17
TS = 32
BG = (71, 45, 60)          # colored.png background colour
BG_HEX = "#472d3c"

SLICES: dict[str, list[Image.Image]] = {}
OVERRIDES: dict[str, int] = {}
STATS: dict[str, list[dict]] = {}
manifest = {"images": {}, "item_icons": {}}
sprite_map = {
    "sheets": {k: str(v.relative_to(ROOT)).replace("\\", "/") for k, v in SHEETS.items()},
    "grid": {"cols": COLS, "rows": ROWS, "src": SRC_TS, "step": STEP},
    "background_recoloured": BG_HEX,
    "entries": {},
}


# ------------------------------------------------------------------ helpers
def hexc(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def darken(color, factor):
    return tuple(max(0, min(255, int(c * factor))) for c in color[:3])


def lighten(color, factor):
    return tuple(max(0, min(255, int(c + (255 - c) * factor))) for c in color[:3])


def load_overrides() -> None:
    """Optional data/sprite_overrides.json: {"overrides": {"pick:key": 123}}."""
    global OVERRIDES
    path = DATA / "sprite_overrides.json"
    if not path.exists():
        OVERRIDES = {}
        return
    raw = json.loads(path.read_text(encoding="utf-8")).get("overrides", {})
    out = {}
    for key, value in raw.items():
        if isinstance(value, dict):
            value = value.get("slice")
        if isinstance(value, int):
            out[key] = value
    OVERRIDES = out


def hash_i(name: str) -> int:
    return int(hashlib.sha256(name.encode("utf-8")).hexdigest()[:8], 16)


def load_slices() -> None:
    for sheet, path in SHEETS.items():
        im = Image.open(path).convert("RGBA")
        tiles, stats = [], []
        for r in range(ROWS):
            for c in range(COLS):
                x, y = c * STEP, r * STEP
                tile = im.crop((x, y, x + SRC_TS, y + SRC_TS))
                tiles.append(tile)
                px = tile.load()
                covered, colors = 0, {}
                x0 = y0 = SRC_TS
                x1 = y1 = -1
                for yy in range(SRC_TS):
                    for xx in range(SRC_TS):
                        cr, cg, cb, ca = px[xx, yy]
                        if ca >= 96:
                            covered += 1
                            colors[(cr, cg, cb)] = colors.get((cr, cg, cb), 0) + 1
                            x0, y0 = min(x0, xx), min(y0, yy)
                            x1, y1 = max(x1, xx), max(y1, yy)
                bw = (x1 - x0 + 1) if x1 >= 0 else 0
                bh = (y1 - y0 + 1) if y1 >= 0 else 0
                bbox_area = max(1, bw * bh)
                stats.append({
                    "coverage": covered / float(SRC_TS * SRC_TS),
                    "color": max(colors.items(), key=lambda kv: kv[1])[0] if colors else None,
                    "solidity": covered / float(bbox_area),
                    "aspect": (bw / float(bh)) if bh else 0.0,
                    "bbox": [x0, y0, bw, bh],
                })
        SLICES[sheet] = tiles
        STATS[sheet] = stats


def candidates(sheet: str, lo: float, hi: float, solidity: float = 0.0,
               aspect=(0.0, 99.0)) -> list[int]:
    alo, ahi = aspect
    return [i for i, s in enumerate(STATS[sheet])
            if lo <= s["coverage"] < hi and s["solidity"] >= solidity
            and alo <= s["aspect"] <= ahi]


def pick_slice(sheet: str, name: str, lo: float, hi: float, offset: int = 0,
               solidity: float = 0.0, aspect=(0.0, 99.0)) -> int:
    forced = OVERRIDES.get(name)
    if forced is not None and 0 <= forced < len(SLICES[sheet]):
        return forced
    cand = candidates(sheet, lo, hi, solidity, aspect)
    if not cand:
        cand = candidates(sheet, 0.0, 1.01)
    return cand[(hash_i(name) + offset) % len(cand)]


def recolor(sl: Image.Image, color) -> Image.Image:
    """Keep alpha, paint every opaque pixel in one colour (Kenney pixels stay)."""
    out = sl.copy()
    px = out.load()
    rgba = (*color[:3], 255)
    for y in range(SRC_TS):
        for x in range(SRC_TS):
            if px[x, y][3] >= 96:
                px[x, y] = rgba
            else:
                px[x, y] = (0, 0, 0, 0)
    return out


def base_block(color, name: str, sheet: str = "colored", offset: int = 0):
    """Full-tile block: the sheet background becomes 'color', the silhouette a shade.

    Returns (image, slice index) so the sprite map can record what was used.
    """
    idx = pick_slice(sheet, name, 0.995, 1.01, offset) if candidates(sheet, 0.995, 1.01) else \
        pick_slice(sheet, name, 0.9, 1.01, offset)
    sl = SLICES[sheet][idx]
    out = Image.new("RGBA", (SRC_TS, SRC_TS), (*color[:3], 255))
    fg = darken(color, 0.72)
    src = sl.load()
    px = out.load()
    for y in range(SRC_TS):
        for x in range(SRC_TS):
            r, g, b, a = src[x, y]
            if a < 96:
                px[x, y] = (*color[:3], 255)
            elif (r, g, b) == BG:
                px[x, y] = (*color[:3], 255)
            else:
                px[x, y] = (*fg, 255)
    return upscale(out), idx


def silhouette(name: str, color, lo: float, hi: float, offset: int = 0,
               sheet: str = "transparent", solidity: float = 0.0,
               aspect=(0.0, 99.0)) -> Image.Image:
    idx = pick_slice(sheet, name, lo, hi, offset, solidity=solidity, aspect=aspect)
    return upscale(recolor(SLICES[sheet][idx], color))


def upscale(img: Image.Image) -> Image.Image:
    return img.resize((TS, TS), Image.NEAREST)


def fit(img: Image.Image, max_side: int = 28, center: bool = True) -> Image.Image:
    """Trim transparent margins and centre the silhouette at a sane size."""
    bbox = img.getbbox()
    if bbox is None:
        return img
    part = img.crop(bbox)
    w, h = part.size
    scale = min(max_side / float(max(w, h)), 1.0)
    if scale < 1.0:
        part = part.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
                           Image.NEAREST)
    out = Image.new("RGBA", (TS, TS), (0, 0, 0, 0))
    if center:
        out.alpha_composite(part, ((TS - part.width) // 2, (TS - part.height) // 2))
    return out, part


def paste(dst: Image.Image, src: Image.Image, pos) -> None:
    dst.alpha_composite(src, (int(pos[0]), int(pos[1])))


def jitter(name: str, spread: int = 8):
    h = hash_i(name)
    return h % spread, (h // 7) % spread


def record(rel: str, **info) -> None:
    sprite_map["entries"][rel] = info


def save(img: Image.Image, rel: str) -> None:
    path = ASSETS / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if img.size != (TS, TS) and not rel.startswith("ui/"):
        raise SystemExit(f"{rel}: expected 32x32, got {img.size}")
    img.save(path)
    manifest["images"][rel] = {"w": img.size[0], "h": img.size[1]}


# ------------------------------------------------------------------- tiles
def terrain_sprite(tid: str, colors: dict) -> Image.Image:
    base = hexc(colors["base"])
    accent = hexc(colors["accent"])
    img, base_idx = base_block(base, f"tile:{tid}")
    record(f"tiles/{tid}.png", kind="tile",
           base={"sheet": "colored", "slice": base_idx, "tint": colors["base"]}, overlay=[])
    p = pick_slice("transparent", f"{tid}:ov", 0.05, 0.22, solidity=0.55, aspect=(0.3, 2.4))
    tint = lighten(base, 0.22) if tid == "water" else accent
    ov = upscale(recolor(SLICES["transparent"][p], tint))
    ox, oy = jitter(f"{tid}:ov", 10)
    paste(img, ov, (ox, oy))
    sprite_map["entries"][f"tiles/{tid}.png"]["overlay"].append(
        {"sheet": "transparent", "slice": p, "tint": "#%02x%02x%02x" % tint, "offset": [ox, oy]})
    return img


def ore_sprite(tid: str, colors: dict, ore_color: str) -> Image.Image:
    base = hexc(colors["base"])
    tint = hexc(ore_color)
    img, base_idx = base_block(base, f"tile:{tid}:stone")
    record(f"tiles/{tid}.png", kind="ore",
           base={"sheet": "colored", "slice": base_idx, "tint": colors["base"]}, overlay=[])
    for k in range(4):
        p = pick_slice("transparent", f"{tid}:ore{k}", 0.02, 0.10, solidity=0.5,
                       aspect=(0.4, 2.2), offset=k)
        ov = upscale(recolor(SLICES["transparent"][p], tint))
        ox, oy = jitter(f"{tid}:ore{k}", 16)
        paste(img, ov, (ox + 2, oy + 2))
        sprite_map["entries"][f"tiles/{tid}.png"]["overlay"].append(
            {"sheet": "transparent", "slice": p, "tint": ore_color, "offset": [ox + 2, oy + 2]})
    return img


def cable_sprites(tid: str, colors: dict) -> list[Image.Image]:
    base = hexc(colors["base"])
    dark = darken(base, 0.55)
    light = lighten(base, 0.35)
    darkbar, _ = base_block(dark, f"cable:{tid}:dark")
    mainbar, _ = base_block(base, f"cable:{tid}:main")
    node = fit(silhouette(f"cable:{tid}:node", light, 0.06, 0.22, solidity=0.55), 12)[0]
    images = []
    for mask in range(16):
        img = Image.new("RGBA", (TS, TS), (0, 0, 0, 0))
        arms = []
        if mask & 1:
            arms.append(("N", (12, 0, 8, 16)))
        if mask & 2:
            arms.append(("E", (16, 12, 16, 8)))
        if mask & 4:
            arms.append(("S", (12, 16, 8, 16)))
        if mask & 8:
            arms.append(("W", (0, 12, 16, 8)))
        for side, (x, y, w, h) in arms:
            # dark edge (10px) then main body (6px) built from uniform Kenney crops
            if side in ("N", "S"):
                edge = darkbar.crop((11, 0, 21, 32))
                body = mainbar.crop((13, 0, 19, 32))
                if side == "N":
                    img.alpha_composite(edge.crop((0, 0, 10, 16)), (11, 0))
                    img.alpha_composite(body.crop((0, 0, 6, 16)), (13, 0))
                else:
                    img.alpha_composite(edge.crop((0, 16, 10, 32)), (11, 16))
                    img.alpha_composite(body.crop((0, 16, 6, 32)), (13, 16))
            else:
                edge = darkbar.crop((0, 11, 32, 21))
                body = mainbar.crop((0, 13, 32, 19))
                if side == "W":
                    img.alpha_composite(edge.crop((0, 0, 16, 10)), (0, 11))
                    img.alpha_composite(body.crop((0, 0, 16, 6)), (0, 13))
                else:
                    img.alpha_composite(edge.crop((16, 0, 32, 10)), (16, 11))
                    img.alpha_composite(body.crop((16, 0, 32, 6)), (16, 13))
        img.alpha_composite(node, (0, 0))
        record(f"tiles/{tid}_{mask:02d}.png", kind="cable", mask=mask,
               base_sheet="colored", tint=colors["base"], node_slice=names_of(f"cable:{tid}:node"))
        images.append(img)
    return images


def names_of(name: str) -> dict:
    lo, hi = 0.12, 0.42
    idx = pick_slice("transparent", name, lo, hi)
    return {"sheet": "transparent", "slice": idx}


# ------------------------------------------------------------------- items
SHAPE_RULES = {
    # shape: (coverage lo, coverage hi, min solidity, aspect lo, aspect hi)
    "dust": (0.03, 0.18, 0.55, 0.5, 2.0),
    "crushed": (0.08, 0.30, 0.55, 0.5, 2.0),
    "ingot": (0.45, 0.75, 0.82, 0.7, 1.8),
    "plate": (0.40, 0.72, 0.72, 0.9, 1.6),
    "gear": (0.35, 0.72, 0.45, 0.7, 1.4),
    "rod": (0.12, 0.32, 0.60, 0.6, 2.2),
    "wire": (0.10, 0.30, 0.60, 0.6, 2.2),
    "cable": (0.10, 0.35, 0.55, 0.6, 2.0),
    "block": (0.90, 1.01, 0.85, 0.8, 1.3),
    "ore": (0.42, 0.82, 0.80, 0.7, 1.5),
    "pickaxe": (0.15, 0.45, 0.40, 0.5, 2.4),
    "circuit": (0.30, 0.65, 0.55, 0.6, 1.7),
    "coal": (0.12, 0.40, 0.55, 0.6, 2.0),
    "log": (0.35, 0.80, 0.65, 0.6, 1.8),
    "planks": (0.35, 0.82, 0.65, 0.8, 1.6),
    "stick": (0.08, 0.28, 0.55, 0.4, 2.6),
    "resin": (0.06, 0.28, 0.50, 0.5, 2.0),
    "sheet": (0.30, 0.62, 0.70, 0.8, 1.5),
    "crafting_table": (0.35, 0.80, 0.70, 0.8, 1.5),
    "chest": (0.35, 0.80, 0.70, 0.8, 1.5),
    "furnace": (0.35, 0.80, 0.70, 0.8, 1.5),
    "torch": (0.10, 0.35, 0.45, 0.3, 2.4),
    "machine": (0.42, 0.88, 0.80, 0.8, 1.4),
}


def item_color(item: dict, materials: dict, palette: dict) -> str:
    icon = item.get("icon") or {}
    mat = icon.get("material")
    if mat and mat in materials:
        return materials[mat]["colors"][0]
    shape = icon.get("shape", "ingot")
    return palette["shapes"].get(shape, "#b9c2cc")


def item_icon(item: dict, materials: dict, palette: dict) -> tuple[Image.Image, dict]:
    icon = item.get("icon") or {}
    shape = icon.get("shape", "ingot")
    tint = hexc(item_color(item, materials, palette))
    lo, hi, solidity, alo, ahi = SHAPE_RULES.get(shape, (0.12, 0.42, 0.5, 0.4, 2.4))
    key = f"shape:{shape}"
    img = Image.new("RGBA", (TS, TS), (0, 0, 0, 0))
    if shape in ("dust", "crushed", "resin", "coal"):
        # a small pile: three tiny silhouettes, all tinted the same material
        used = []
        spots = ((3, 16), (15, 19), (7, 5), (17, 6))
        for k in range(4):
            p = pick_slice("transparent", key, 0.03, 0.14, offset=k, solidity=0.55,
                           aspect=(0.5, 2.0))
            used.append(p)
            piece = fit(upscale(recolor(SLICES["transparent"][p], tint)), 12)[1]
            shadow = fit(upscale(recolor(SLICES["transparent"][p], darken(tint, 0.45))), 12)[1]
            ox, oy = spots[k]
            paste(img, shadow, (ox + 1, oy + 1))
            paste(img, piece, (ox, oy))
        return img, {"kind": "item", "shape": shape, "sheet": "transparent",
                     "slices": used, "tint": "#%02x%02x%02x" % tint}
    idx = pick_slice("transparent", key, lo, hi, solidity=solidity, aspect=(alo, ahi))
    shadow = fit(upscale(recolor(SLICES["transparent"][idx], darken(tint, 0.45))), 27)[0]
    main = fit(upscale(recolor(SLICES["transparent"][idx], tint)), 27)[0]
    paste(img, shadow, (1, 1))
    paste(img, main, (0, 0))
    info = {"kind": "item", "shape": shape, "sheet": "transparent", "slice": idx,
            "tint": "#%02x%02x%02x" % tint}
    return img, info


# ---------------------------------------------------------------- machines
def machine_sprites(mid: str, m: dict, palette: dict) -> list[Image.Image]:
    color = hexc(m["color"])
    accent = lighten(color, 0.35)
    base, base_idx = base_block(hexc(palette["ui"]["slot_bg"]), f"machine:{mid}:base")
    body_idx = pick_slice("transparent", "machine:body", 0.40, 0.90,
                          solidity=0.80, aspect=(0.8, 1.4))
    body = fit(upscale(recolor(SLICES["transparent"][body_idx], color)), 30)[0]
    ov_key = f"recipe:{m.get('recipe_type') or m.get('role')}"
    ov_idx = pick_slice("transparent", ov_key, 0.05, 0.22,
                        solidity=0.45, aspect=(0.4, 2.2))
    ov = fit(upscale(recolor(SLICES["transparent"][ov_idx], accent)), 16)[1]
    frames = []
    for frame in range(2):
        img = base.copy()
        paste(img, body, (0, 0))
        ox = (TS - ov.width) // 2 + frame
        oy = (TS - ov.height) // 2 + frame
        paste(img, ov, (ox, oy))
        record(f"machines/{mid}_{frame}.png", kind="machine", frame=frame,
               base={"sheet": "colored", "slice": base_idx, "tint": m["color"]},
               body={"sheet": "transparent", "slice": body_idx},
               overlay={"sheet": "transparent", "slice": ov_idx})
        frames.append(img)
    return frames


# --------------------------------------------------------------------- ui
def ui_sprites(palette: dict) -> None:
    ui = palette["ui"]
    panel, pidx = base_block(hexc(ui["panel_border"]), "ui:panel:border")
    inner, iidx = base_block(hexc(ui["panel_bg"]), "ui:panel:bg")
    panel.alpha_composite(inner.crop((2, 2, 30, 30)), (2, 2))
    save(panel, "ui/panel.png")
    record("ui/panel.png", kind="ui",
           base={"sheet": "colored", "slice": pidx, "tint": ui["panel_border"]},
           overlay=[{"sheet": "colored", "slice": iidx, "tint": ui["panel_bg"], "offset": [2, 2]}])
    slot, sidx = base_block(hexc(ui["slot_bg"]), "ui:slot")
    darker, didx = base_block(darken(hexc(ui["slot_bg"]), 0.7), "ui:slot:inner")
    slot.alpha_composite(darker.crop((4, 4, 28, 28)), (4, 4))
    save(slot, "ui/slot.png")
    record("ui/slot.png", kind="ui",
           base={"sheet": "colored", "slice": sidx, "tint": ui["slot_bg"]},
           overlay=[{"sheet": "colored", "slice": didx,
                     "tint": "#%02x%02x%02x" % darken(hexc(ui["slot_bg"]), 0.7), "offset": [4, 4]}])


# ------------------------------------------------------------------- build
def main() -> None:
    load_slices()
    load_overrides()
    palette = json.loads((DATA / "palette.json").read_text(encoding="utf-8"))
    materials = json.loads((DATA / "materials.json").read_text(encoding="utf-8"))
    items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    tiles = json.loads((DATA / "tiles.json").read_text(encoding="utf-8"))
    machines = json.loads((DATA / "machines.json").read_text(encoding="utf-8"))
    uicfg = palette["ui"]

    # tiles
    for tid, t in tiles.items():
        if tid not in palette["terrain"]:
            raise SystemExit(f"palette missing terrain {tid}")
        colors = palette["terrain"][tid]
        if t.get("cable"):
            frames = cable_sprites(tid, colors)
            for mask, img in enumerate(frames):
                save(img, f"tiles/{tid}_{mask:02d}.png")
            # default tile sprite (all four arms) for ghosts and simple draws
            sprite = t.get("sprite") or f"tiles/{tid}.png"
            save(frames[15], sprite)
            record(sprite, kind="tile_default_cable", source=f"tiles/{tid}_15.png",
                   base={"sheet": "colored", "tint": colors["base"]})
        elif t.get("ore"):
            save(ore_sprite(tid, colors, colors["accent"]), f"tiles/{tid}.png")
        else:
            save(terrain_sprite(tid, colors), f"tiles/{tid}.png")

    # items
    for item in items:
        icon = item.get("icon") or {}
        if icon.get("shape") == "machine":
            mid = icon["machine"]
            frames = machine_sprites(mid, machines[mid], palette)
            for frame, img in enumerate(frames):
                save(img, f"machines/{mid}_{frame}.png")
            img = frames[0]
            sprite_map["entries"][f"items/{item['id']}.png"] = {
                "kind": "machine_icon", "machine": mid, "source": f"machines/{mid}_0.png"}
        else:
            img, info = item_icon(item, materials, palette)
            sprite_map["entries"][f"items/{item['id']}.png"] = info
        save(img, f"items/{item['id']}.png")
        manifest["item_icons"][item["id"]] = f"items/{item['id']}.png"

    # machines that have no item form (none today, but keep the build honest)
    for mid, m in machines.items():
        if f"machines/{mid}_0.png" in manifest["images"]:
            continue
        for frame, img in enumerate(machine_sprites(mid, m, palette)):
            save(img, f"machines/{mid}_{frame}.png")

    ui_sprites(palette)
    manifest["images"]["player/pig.png"] = {"w": TS, "h": TS}
    sprite_map["entries"]["player/pig.png"] = {"kind": "player", "source": "user drawing (pig.png)"}

    removed = prune_stale()
    (ASSETS / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    (ASSETS / "raw").mkdir(parents=True, exist_ok=True)
    (ASSETS / "raw" / "sprite-map.json").write_text(json.dumps(sprite_map, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"assets: {len(manifest['images'])} images, {len(manifest['item_icons'])} item icons, "
          f"{len(machines)} machines, {len(sprite_map['entries'])} mapped entries, {removed} stale removed")
    if OVERRIDES:
        missing = [k for k in OVERRIDES if k not in sprite_map["entries"] and not k.startswith(("tile:", "shape:", "machine:", "cable:", "recipe:", "ui:"))]
        print(f"slice overrides applied: {len(OVERRIDES)}" + (f" (unused keys: {missing})" if missing else ""))


def prune_stale() -> int:
    """Delete generated sprites from earlier pipelines that are no longer produced."""
    keep = set(manifest["images"])
    removed = 0
    for sub in ("items", "tiles", "machines", "ui"):
        folder = ASSETS / sub
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*.png")):
            rel = path.relative_to(ASSETS).as_posix()
            if rel not in keep:
                path.unlink()
                removed += 1
    return removed


if __name__ == "__main__":
    main()