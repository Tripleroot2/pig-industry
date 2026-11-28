"""Build all 32x32 game art from data/*.json.

Sources
-------
* Kenney 1-Bit Pack (16px silhouettes, CC0): sliced, nearest-neighbour 2x
  upscaled to 32px and used as terrain decoration overlays / cutouts.
* Everything else is drawn procedurally in the same flat 1-bit style
  (2-3 shades + 1px outline) so the whole game stays at 32px.

Run with a Pillow-enabled Python (the DSH bundled runtime has Pillow):
    python tools/build_assets.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
DATA = ROOT / "data"
SHEET = ROOT / "kenney_1-bit-pack" / "Tilesheet" / "colored-transparent.png"
TS = 32
COLS, ROWS, SRC_TS, STEP = 49, 22, 16, 17


# ---------------------------------------------------------------- utilities
def new(w=TS, h=TS, color=(0, 0, 0, 0)):
    return Image.new("RGBA", (w, h), color)


def rgba(hexstr, a=255):
    hexstr = hexstr.lstrip("#")
    return (int(hexstr[0:2], 16), int(hexstr[2:4], 16), int(hexstr[4:6], 16), a)


def shade(color, factor):
    r, g, b, a = color
    return (max(0, min(255, int(r * factor))), max(0, min(255, int(g * factor))),
            max(0, min(255, int(b * factor))), a)


def outline(img, color, expand=3):
    """1px (or 2px) dark outline around every opaque pixel."""
    alpha = img.split()[3]
    grown = alpha.filter(ImageFilter.MaxFilter(expand))
    ring = ImageChops.subtract(grown, alpha)
    layer = Image.new("RGBA", img.size, color)
    layer.putalpha(ring)
    return Image.alpha_composite(layer, img)


def rng_for(name):
    seed = int(hashlib.sha256(name.encode("utf-8")).hexdigest()[:12], 16)
    return random.Random(seed)


def save(img, relpath):
    path = ASSETS / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    if img.size != (TS, TS) and not relpath.startswith("ui/"):
        raise SystemExit(f"{relpath}: expected 32x32, got {img.size}")
    img.save(path)
    manifest[relpath] = {"w": img.size[0], "h": img.size[1]}


# ------------------------------------------------------------ Kenney slices
def kenney_tiles():
    sheet = Image.open(SHEET).convert("RGBA")
    out = {}
    for r in range(ROWS):
        for c in range(COLS):
            x, y = c * STEP, r * STEP
            out[r * COLS + c] = sheet.crop((x, y, x + SRC_TS, y + SRC_TS))
    return out


def tile_info(t):
    px = t.load()
    colors, covered = {}, 0
    for y in range(SRC_TS):
        for x in range(SRC_TS):
            r, g, b, a = px[x, y]
            if a >= 96:
                covered += 1
                colors[(r, g, b)] = colors.get((r, g, b), 0) + 1
    if covered == 0:
        return None
    color = max(colors.items(), key=lambda kv: kv[1])[0]
    return {"coverage": covered / 256.0, "color": color}


def pick_decor(slices, info, rgb, max_coverage, tolerance=46):
    """Find silhouette tiles close to a target colour."""
    picks = []
    for idx, st in info.items():
        if st is None or st["coverage"] > max_coverage or st["coverage"] < 0.03:
            continue
        cr, cg, cb = st["color"]
        if abs(cr - rgb[0]) + abs(cg - rgb[1]) + abs(cb - rgb[2]) <= tolerance:
            picks.append((idx, st["coverage"]))
    if not picks:
        # fall back to any small silhouette so a decoration layer always exists
        picks = [(i, st["coverage"]) for i, st in info.items()
                 if st is not None and 0.03 <= st["coverage"] <= max_coverage * 1.6]
        picks.sort(key=lambda p: p[1])
    picks.sort(key=lambda p: p[1])
    return [slices[i] for i, _ in picks[:6]]


def upscale(t):
    return t.resize((TS, TS), Image.NEAREST)


def paste_decor(base, decor, tint, alpha=110, count=2, seed_name=""):
    if not decor:
        return base
    rnd = rng_for(seed_name)
    img = base.copy()
    for _ in range(count):
        t = upscale(rnd.choice(decor))
        t = t.copy()
        solid = Image.new("RGBA", t.size, tint + (255,))
        t = ImageChops.multiply(t, solid) if False else t
        # recolour leaves/shapes to the tint, keep silhouette alpha
        tinted = Image.new("RGBA", t.size, tint + (alpha,))
        tinted.putalpha(ImageChops.multiply(t.split()[3], Image.new("L", t.size, alpha)))
        img = Image.alpha_composite(img, tinted)
    return img


# --------------------------------------------------------------- terrain art
def base_tile(seed, top, mid, bottom, speck, speck2, density=26):
    rnd = rng_for(seed)
    img = new()
    d = ImageDraw.Draw(img)
    for y in range(TS):
        if y < 8:
            c = top
        elif y < 20:
            c = mid
        else:
            c = bottom
        d.line([(0, y), (TS, y)], fill=c)
    for _ in range(density):
        x, y = rnd.randrange(TS), rnd.randrange(TS)
        c = speck if rnd.random() < 0.6 else speck2
        d.rectangle([x, y, x + (1 if rnd.random() < 0.7 else 2), y], fill=c)
    return img


def make_terrain(decor):
    save(base_tile("grass", rgba("#5d8f45"), rgba("#4d7c3a"), rgba("#3f6830"), rgba("#6b9c4f"), rgba("#385c2a")), "tiles/grass.png")
    save(base_tile("grass2", rgba("#55843f"), rgba("#4a7736"), rgba("#3b612c"), rgba("#67984c"), rgba("#335527")), "tiles/grass2.png")
    save(base_tile("dirt", rgba("#7a5535"), rgba("#6b4a2f"), rgba("#5b3f28"), rgba("#8a623d"), rgba("#4a3320")), "tiles/dirt.png")
    save(base_tile("dirt2", rgba("#72502f"), rgba("#64442a"), rgba("#553a23"), rgba("#835c38"), rgba("#46301d")), "tiles/dirt2.png")
    stone = base_tile("stone", rgba("#9a9aa0"), rgba("#8b8b92"), rgba("#7c7c83"), rgba("#a9a9af"), rgba("#6d6d74"))
    d = ImageDraw.Draw(stone)
    for seg in [((4, 9), (12, 9)), ((18, 6), (26, 6)), ((9, 22), (20, 22)), ((3, 27), (11, 27))]:
        d.line([seg[0], seg[1]], fill=rgba("#70707a"), width=1)
    save(stone, "tiles/stone.png")
    stone2 = base_tile("stone2", rgba("#929298"), rgba("#84848b"), rgba("#75757c"), rgba("#a2a2a8"), rgba("#66666d"))
    save(stone2, "tiles/stone2.png")

    water = new()
    d = ImageDraw.Draw(water)
    for y in range(TS):
        c = rgba("#2f6ea8") if y < 12 else (rgba("#2a639a") if y < 24 else rgba("#245a8c"))
        d.line([(0, y), (TS, y)], fill=c)
    rnd = rng_for("water")
    for _ in range(9):
        x, y = rnd.randrange(TS - 8), rnd.randrange(TS)
        d.line([(x, y), (x + 5, y)], fill=rgba("#4b8cc4"))
    save(water, "tiles/water.png")
    save(upgrade_water(water), "tiles/water2.png")

    # ore tiles: stone base + clustered flecks of the ore colour
    ore_colors = {"copper": ["#c46a2f", "#e08a4f", "#8a4520"], "tin": ["#cfd6dc", "#9aa4ad", "#eef2f6"],
                  "iron": ["#c9c2b8", "#a89f93", "#e6e0d8"], "coal": ["#2a2a30", "#141418", "#3b3b44"],
                  "bauxite": ["#c98b4a", "#a96a30", "#e2ad6a"], "redstone": ["#c22f28", "#8f1d18", "#e8544c"]}
    for ore, cols in ore_colors.items():
        base = base_tile("ore_" + ore, rgba("#8b8b92"), rgba("#7c7c83"), rgba("#6d6d74"), rgba("#9a9aa0"), rgba("#6d6d74"), density=18)
        d = ImageDraw.Draw(base)
        rnd = rng_for("oreblob" + ore)
        for _ in range(4):
            cx, cy = rnd.randrange(6, 26), rnd.randrange(6, 26)
            rr = rnd.randrange(2, 5)
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=rgba(cols[0]), outline=rgba(cols[2]))
            d.rectangle([cx - 1, cy - rr + 1, cx, cy - rr + 2], fill=rgba(cols[1]))
        for _ in range(6):
            x, y = rnd.randrange(TS), rnd.randrange(TS)
            d.rectangle([x, y, x + 1, y + 1], fill=rgba(cols[1]))
        save(base, f"tiles/ore_{ore}.png")

    # wood / leaves / props
    log = new()
    d = ImageDraw.Draw(log)
    d.rectangle([0, 0, TS - 1, TS - 1], fill=rgba("#7d5530"))
    for x in range(0, TS, 5):
        d.line([(x, 0), (x, TS - 1)], fill=rgba("#6a4626"))
    d.rectangle([2, 2, 29, 8], fill=rgba("#8f6238"))
    for cx, cy in [(4, 4), (12, 5), (22, 3)]:
        d.ellipse([cx, cy, cx + 4, cy + 3], outline=rgba("#5c3d20"))
    save(log, "tiles/log.png")

    leaves = new()
    d = ImageDraw.Draw(leaves)
    rnd = rng_for("leaves")
    for _ in range(20):
        x, y = rnd.randrange(TS), rnd.randrange(TS)
        r = rnd.randrange(3, 7)
        d.ellipse([x - r, y - r, x + r, y + r], fill=rgba(rnd.choice(["#3f6f33", "#4a7c3a", "#375f2c"])))
    save(leaves, "tiles/leaves.png")

    planks = new()
    d = ImageDraw.Draw(planks)
    d.rectangle([0, 0, TS - 1, TS - 1], fill=rgba("#a97a45"))
    for y in (0, 10, 21):
        d.line([(0, y), (TS, y)], fill=rgba("#8a5f34"))
        d.line([(0, y + 1), (TS, y + 1)], fill=rgba("#c19257"))
    d.line([(12, 2), (12, 9)], fill=rgba("#8a5f34"))
    d.line([(21, 12), (21, 20)], fill=rgba("#8a5f34"))
    save(planks, "tiles/planks.png")

    table = planks.copy()
    d = ImageDraw.Draw(table)
    d.rectangle([3, 3, 28, 28], fill=rgba("#b98a52"), outline=rgba("#6b4522"))
    for i in range(1, 3):
        d.line([(3 + i * 8, 3), (3 + i * 8, 28)], fill=rgba("#6b4522"))
        d.line([(3, 3 + i * 8), (28, 3 + i * 8)], fill=rgba("#6b4522"))
    save(table, "tiles/crafting_table.png")

    chest = new()
    d = ImageDraw.Draw(chest)
    d.rectangle([3, 8, 28, 28], fill=rgba("#9a6a35"), outline=rgba("#5b3a18"))
    d.rectangle([3, 8, 28, 14], fill=rgba("#b07f45"), outline=rgba("#5b3a18"))
    d.rectangle([14, 13, 18, 20], fill=rgba("#e0c078"), outline=rgba("#5b3a18"))
    d.rectangle([15, 15, 17, 18], fill=rgba("#3b2a12"))
    save(chest, "tiles/chest.png")

    furnace = stone.copy()
    d = ImageDraw.Draw(furnace)
    d.rectangle([6, 14, 25, 27], fill=rgba("#2a2a2e"), outline=rgba("#5c5c62"))
    d.rectangle([9, 18, 22, 24], fill=rgba("#c96a2a"))
    d.rectangle([11, 20, 20, 23], fill=rgba("#e8a33a"))
    d.rectangle([12, 21, 14, 22], fill=rgba("#f6d06a"))
    save(furnace, "tiles/furnace.png")

    torch = new()
    d = ImageDraw.Draw(torch)
    d.rectangle([14, 16, 17, 31], fill=rgba("#8a5f34"), outline=rgba("#4a3018"))
    d.rectangle([14, 12, 17, 16], fill=rgba("#3b2a12"))
    d.ellipse([11, 2, 20, 13], fill=rgba("#f6b53a"), outline=rgba("#a85a18"))
    d.ellipse([13, 5, 18, 11], fill=rgba("#fbe08a"))
    save(torch, "tiles/torch.png")
    return water


def upgrade_water(water):
    img = water.copy()
    d = ImageDraw.Draw(img)
    rnd = rng_for("water2")
    for _ in range(7):
        x, y = rnd.randrange(TS - 6), rnd.randrange(TS)
        d.line([(x, y), (x + 4, y)], fill=rgba("#3f80b8"))
    return img


# ------------------------------------------------------------------ machines
def machine_base(tier_color, seed):
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, TS - 1, TS - 1], fill=rgba("#5d626b"))
    d.rectangle([1, 1, TS - 2, TS - 2], fill=rgba("#6f757f"))
    d.rectangle([2, 2, TS - 3, TS - 3], fill=rgba("#7b8189"))
    # rivets
    for (x, y) in [(4, 4), (26, 4), (4, 26), (26, 26)]:
        d.rectangle([x, y, x + 2, y + 2], fill=rgba("#9aa0a8"))
        d.point((x, y), fill=rgba("#4c5158"))
    # tier stripe at the bottom
    d.rectangle([0, 27, TS - 1, 31], fill=rgba(tier_color))
    d.rectangle([0, 27, TS - 1, 28], fill=shade(rgba(tier_color), 1.25))
    d.rectangle([0, 30, TS - 1, 31], fill=shade(rgba(tier_color), 0.65))
    return img


def glyph(kind, frame=0):
    """Return a 16x16 RGBA glyph drawn in flat style."""
    g = new(16, 16)
    d = ImageDraw.Draw(g)
    metal, dark, accent = rgba("#d8dde3"), rgba("#3a3f47"), rgba("#e8c76a")
    if kind == "crusher":
        off = 1 if frame else 0
        d.rectangle([1, 2, 14, 13], fill=dark)
        d.ellipse([2, 4, 7, 9], fill=metal, outline=dark)
        d.ellipse([8, 4, 13, 9], fill=metal, outline=dark)
        for i in range(4):
            a = (i * 90 + off * 45) % 180
            d.point((4 + (i % 2), 6 + (i // 2)), fill=dark)
            d.point((10 + (i % 2), 6 + (i // 2)), fill=dark)
        d.rectangle([4, 10, 11, 12], fill=rgba("#9aa0a8"))
    elif kind == "flame":
        f = 1 if frame else 0
        d.rectangle([2, 1, 13, 14], fill=dark)
        d.polygon([(8, 2 + f), (12, 8), (8, 14), (4, 8)], fill=rgba("#e8842a"))
        d.polygon([(8, 6 + f), (10, 10), (8, 13), (6, 10)], fill=accent)
    elif kind == "piston":
        d.rectangle([1, 3, 14, 12], fill=dark)
        d.rectangle([3, 5, 8, 10], fill=metal)
        d.rectangle([9, 6, 14, 9], fill=rgba("#9aa0a8"))
        if frame:
            d.rectangle([11, 6, 14, 9], fill=metal)
    elif kind == "mixer":
        d.rectangle([1, 1, 14, 14], fill=dark)
        cx = 8
        for i in range(3):
            ang = [0, 40, 80][(i + frame) % 3]
            d.line([(cx, 8), (cx + 5, 8 - 3)], fill=metal, width=2)
            d.line([(cx, 8), (cx - 5, 8 - 3)], fill=metal, width=2)
        d.ellipse([6, 6, 10, 10], fill=accent)
    elif kind == "wire":
        d.rectangle([1, 3, 14, 6], fill=rgba("#e08a4f"))
        d.rectangle([1, 10, 14, 13], fill=rgba("#e08a4f"))
        d.ellipse([3, 4, 6, 12], fill=metal)
        if frame:
            d.rectangle([9, 2, 13, 3], fill=metal)
    elif kind == "circuit":
        d.rectangle([1, 1, 14, 14], fill=rgba("#2f6b3a"), outline=dark)
        for (x1, y1, x2, y2) in [(3, 4, 11, 4), (4, 7, 12, 7), (6, 3, 6, 12)]:
            d.line([(x1, y1), (x2, y2)], fill=rgba("#d8b34a"))
        d.rectangle([2, 10, 4, 12], fill=dark)
        d.rectangle([11, 2, 13, 4], fill=dark)
    elif kind == "coil":
        d.rectangle([2, 2, 13, 13], fill=dark)
        for i in range(4):
            y = 4 + i * 3
            d.line([(4, y), (12, y)], fill=rgba("#c47a3a"))
        if frame:
            d.line([(4, 4), (4, 13)], fill=rgba("#8a5a26"))
    elif kind == "boiler":
        d.rectangle([3, 1, 12, 14], fill=metal, outline=dark)
        d.rectangle([5, 3, 10, 6], fill=rgba("#3a3f47"))
        d.ellipse([6, 8, 9, 11], fill=accent)
        if frame:
            d.point((7, 3), fill=rgba("#ffffff"))
    elif kind == "turbine":
        cx, cy = 8, 8
        d.ellipse([0, 0, 15, 15], fill=dark)
        for i in range(3):
            ang = [0, 120, 240][i] + (30 if frame else 0)
            import math
            x = cx + 5 * math.cos(math.radians(ang))
            y = cy + 5 * math.sin(math.radians(ang))
            d.line([(cx, cy), (x, y)], fill=metal, width=2)
        d.ellipse([6, 6, 10, 10], fill=accent)
    elif kind == "battery":
        d.rectangle([3, 1, 12, 14], fill=rgba("#3a3f47"), outline=dark)
        d.rectangle([4, 3, 11, 12], fill=rgba("#5fbf6a"))
        d.rectangle([6, 0, 9, 2], fill=metal)
        if frame:
            d.rectangle([4, 9, 11, 12], fill=rgba("#3f8f4a"))
    elif kind == "brick":
        d.rectangle([1, 1, 14, 14], fill=rgba("#8a4a34"), outline=dark)
        for yy in (1, 6, 11):
            d.line([(1, yy), (14, yy)], fill=rgba("#d8c3a3"))
        d.line([(6, 1), (6, 6)], fill=rgba("#d8c3a3"))
        d.line([(10, 6), (10, 11)], fill=rgba("#d8c3a3"))
        d.line([(4, 11), (4, 14)], fill=rgba("#d8c3a3"))
    return g


def make_machine(machine_id, spec):
    img = machine_base(spec.get("color", "#c9a14a"), machine_id)
    for frame in (0, 1):
        m = img.copy()
        g = glyph(spec.get("glyph", "circuit"), frame)
        m.paste(g, (8, 5), g)
        m = outline(m, rgba("#2a2d33"))
        save(m, f"machines/{machine_id}_{frame}.png")
    save(outline(img, rgba("#2a2d33")), f"machines/{machine_id}.png")
    return img


# -------------------------------------------------------------------- items
def material_colors():
    mats = json.loads((DATA / "materials.json").read_text(encoding="utf-8"))
    out = {}
    for key, m in mats.items():
        out[key] = [rgba(c) for c in m["colors"]]
    return out


MATCOL = {}


def icon_dust(colors, frame=0):
    img = new()
    d = ImageDraw.Draw(img)
    mid, dark, light = colors[1], colors[2], colors[0]
    for (cx, cy, r) in [(10, 22, 7), (21, 20, 6), (15, 14, 6)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=mid, outline=dark)
        d.ellipse([cx - r + 2, cy - r + 2, cx + 2, cy - r + 4], fill=light)
    return outline(img, rgba("#1f1f24"))


def icon_crushed(colors):
    img = new()
    d = ImageDraw.Draw(img)
    mid, dark, light = colors[1], colors[2], colors[0]
    chunks = [(7, 12, 6), (17, 9, 5), (22, 20, 5), (11, 23, 6), (16, 16, 4)]
    for cx, cy, r in chunks:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=mid, outline=dark)
        d.ellipse([cx - r + 1, cy - r + 1, cx - r + 3, cy - r + 3], fill=light)
    return outline(img, rgba("#1f1f24"))


def icon_ingot(colors):
    img = new()
    d = ImageDraw.Draw(img)
    mid, dark, light = colors[1], colors[2], colors[0]
    d.polygon([(5, 24), (27, 24), (23, 13), (9, 13)], fill=mid, outline=dark)
    d.polygon([(9, 13), (23, 13), (21, 9), (11, 9)], fill=light, outline=dark)
    d.line([(7, 21), (25, 21)], fill=dark)
    return outline(img, rgba("#1f1f24"))


def icon_plate(colors):
    img = new()
    d = ImageDraw.Draw(img)
    mid, dark, light = colors[1], colors[2], colors[0]
    d.polygon([(4, 19), (28, 19), (24, 12), (8, 12)], fill=mid, outline=dark)
    d.line([(7, 13), (24, 13)], fill=light)
    return outline(img, rgba("#1f1f24"))


def icon_wire(colors):
    img = new()
    d = ImageDraw.Draw(img)
    mid, dark, light = colors[1], colors[2], colors[0]
    for i in range(3):
        y = 8 + i * 7
        d.line([(4, y), (27, y)], fill=mid, width=2)
        d.line([(4, y + 1), (27, y + 1)], fill=dark)
    d.ellipse([2, 15, 9, 22], fill=light, outline=dark)
    return outline(img, rgba("#1f1f24"))


def icon_rod(colors):
    img = new()
    d = ImageDraw.Draw(img)
    mid, dark, light = colors[1], colors[2], colors[0]
    d.rectangle([12, 3, 19, 28], fill=mid, outline=dark)
    d.rectangle([13, 4, 15, 27], fill=light)
    return outline(img, rgba("#1f1f24"))


def icon_gear(colors):
    import math
    img = new(TS, TS)
    d = ImageDraw.Draw(img)
    mid, dark, light = colors[1], colors[2], colors[0]
    cx, cy = 16, 16
    for i in range(8):
        a = i * 45
        x = cx + 12 * math.cos(math.radians(a))
        y = cy + 12 * math.sin(math.radians(a))
        d.rectangle([x - 3, y - 3, x + 3, y + 3], fill=mid)
    d.ellipse([4, 4, 27, 27], fill=mid, outline=dark)
    d.ellipse([11, 11, 20, 20], fill=dark)
    d.ellipse([13, 13, 18, 18], fill=light)
    return outline(img, rgba("#1f1f24"))


def icon_block(colors):
    img = new()
    d = ImageDraw.Draw(img)
    mid, dark, light = colors[1], colors[2], colors[0]
    d.rectangle([5, 9, 26, 26], fill=mid, outline=dark)
    d.rectangle([5, 9, 26, 13], fill=light, outline=dark)
    d.line([(6, 14), (25, 14)], fill=dark)
    return outline(img, rgba("#1f1f24"))


def icon_ore(colors):
    img = new()
    d = ImageDraw.Draw(img)
    mid, dark, light = colors[1], colors[2], colors[0]
    d.ellipse([4, 6, 27, 27], fill=rgba("#7c7c83"), outline=rgba("#3a3a40"))
    d.ellipse([8, 9, 15, 15], fill=mid, outline=dark)
    d.ellipse([17, 13, 23, 20], fill=mid, outline=dark)
    d.ellipse([11, 19, 16, 24], fill=light)
    return outline(img, rgba("#1f1f24"))


def icon_cable(colors):
    img = new()
    d = ImageDraw.Draw(img)
    mid, dark, light = colors[1], colors[2], colors[0]
    d.ellipse([3, 6, 28, 25], fill=rgba("#3a3f47"))
    d.ellipse([6, 9, 25, 22], fill=mid)
    d.ellipse([9, 11, 22, 20], fill=light)
    d.ellipse([12, 13, 19, 18], fill=dark)
    return outline(img, rgba("#1f1f24"))


def icon_casing():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([3, 3, 28, 28], fill=rgba("#7b8189"), outline=rgba("#2a2d33"))
    d.rectangle([5, 5, 26, 26], fill=rgba("#6f757f"), outline=rgba("#3a3f47"))
    for (x, y) in [(6, 6), (23, 6), (6, 23), (23, 23)]:
        d.rectangle([x, y, x + 2, y + 2], fill=rgba("#9aa0a8"))
    d.rectangle([12, 12, 19, 19], fill=rgba("#c9a14a"))
    return outline(img, rgba("#1f1f24"))


def icon_hull():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([2, 4, 29, 29], fill=rgba("#5d626b"), outline=rgba("#2a2d33"))
    d.rectangle([4, 6, 27, 27], fill=rgba("#7b8189"))
    for (x, y) in [(5, 7), (24, 7), (5, 24), (24, 24)]:
        d.rectangle([x, y, x + 2, y + 2], fill=rgba("#c9a14a"))
    d.rectangle([10, 13, 21, 20], fill=rgba("#4c5158"), outline=rgba("#2a2d33"))
    return outline(img, rgba("#1f1f24"))


def icon_circuit():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([3, 3, 28, 28], fill=rgba("#2f6b3a"), outline=rgba("#152e1a"))
    for (x1, y1, x2, y2) in [(6, 8, 25, 8), (8, 12, 24, 12), (10, 16, 22, 16), (6, 20, 18, 20)]:
        d.line([(x1, y1), (x2, y2)], fill=rgba("#d8b34a"))
    for (x, y) in [(7, 6), (24, 6), (9, 14), (21, 14), (12, 22), (19, 22)]:
        d.rectangle([x, y, x + 3, y + 3], fill=rgba("#c9a14a"))
    return outline(img, rgba("#121a12"))


def icon_motor():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([4, 8, 28, 24], fill=rgba("#9aa0a8"), outline=rgba("#2a2d33"))
    for y in range(9, 23, 4):
        d.line([(6, y), (26, y)], fill=rgba("#6f757f"))
    d.rectangle([1, 12, 5, 20], fill=rgba("#5d626b"), outline=rgba("#2a2d33"))
    d.ellipse([24, 13, 29, 19], fill=rgba("#c9a14a"), outline=rgba("#2a2d33"))
    return outline(img, rgba("#1f1f24"))


def icon_pump():
    img = new()
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, 28, 28], fill=rgba("#7b8189"), outline=rgba("#2a2d33"))
    d.ellipse([10, 10, 22, 22], fill=rgba("#c9a14a"), outline=rgba("#2a2d33"))
    d.rectangle([14, 1, 19, 7], fill=rgba("#5d626b"), outline=rgba("#2a2d33"))
    d.rectangle([14, 25, 19, 31], fill=rgba("#5d626b"), outline=rgba("#2a2d33"))
    return outline(img, rgba("#1f1f24"))


def icon_conveyor():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([2, 10, 29, 23], fill=rgba("#3a3f47"), outline=rgba("#1f1f24"))
    d.rectangle([4, 12, 27, 17], fill=rgba("#7b8189"))
    for x in range(6, 27, 6):
        d.ellipse([x - 2, 17, x + 2, 21], fill=rgba("#c9a14a"))
    return outline(img, rgba("#1f1f24"))


def icon_battery():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([8, 4, 23, 28], fill=rgba("#3a3f47"), outline=rgba("#1f1f24"))
    d.rectangle([10, 6, 21, 26], fill=rgba("#5fbf6a"))
    d.rectangle([12, 2, 19, 5], fill=rgba("#9aa0a8"), outline=rgba("#1f1f24"))
    d.rectangle([12, 20, 19, 25], fill=rgba("#3f8f4a"))
    return outline(img, rgba("#1f1f24"))


def icon_resin():
    img = new()
    d = ImageDraw.Draw(img)
    d.polygon([(16, 3), (25, 14), (23, 25), (9, 25), (7, 14)], fill=rgba("#d9a34a"), outline=rgba("#7a4a12"))
    d.ellipse([12, 8, 17, 16], fill=rgba("#f0cf8a"))
    return outline(img, rgba("#1f1f24"))


def icon_sheet():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([4, 8, 27, 24], fill=rgba("#4a4a50"), outline=rgba("#1f1f24"))
    d.line([(6, 11), (25, 11)], fill=rgba("#6a6a72"))
    d.line([(6, 21), (25, 21)], fill=rgba("#2f2f34"))
    return outline(img, rgba("#1f1f24"))


def icon_coal():
    img = new()
    d = ImageDraw.Draw(img)
    for (cx, cy, r) in [(12, 16, 9), (21, 20, 6), (20, 10, 5)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgba("#2f2f35"), outline=rgba("#121215"))
    d.ellipse([8, 12, 12, 16], fill=rgba("#4a4a52"))
    return outline(img, rgba("#0d0d10"))


def icon_log():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([6, 2, 25, 29], fill=rgba("#7d5530"), outline=rgba("#3d2a16"))
    for y in range(4, 29, 5):
        d.line([(8, y), (23, y)], fill=rgba("#6a4626"))
    d.ellipse([11, 9, 20, 18], outline=rgba("#5c3d20"))
    d.ellipse([13, 11, 18, 16], outline=rgba("#5c3d20"))
    return outline(img, rgba("#1f1f24"))


def icon_planks():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([3, 6, 28, 26], fill=rgba("#a97a45"), outline=rgba("#4a3018"))
    for y in (12, 18):
        d.line([(4, y), (27, y)], fill=rgba("#8a5f34"))
    d.line([(14, 7), (14, 25)], fill=rgba("#8a5f34"))
    return outline(img, rgba("#1f1f24"))


def icon_stick():
    img = new()
    d = ImageDraw.Draw(img)
    d.line([(9, 26), (23, 7)], fill=rgba("#8a5f34"), width=4)
    d.line([(10, 25), (22, 8)], fill=rgba("#c19257"), width=1)
    return outline(img, rgba("#1f1f24"))


def icon_table():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([3, 4, 28, 27], fill=rgba("#b98a52"), outline=rgba("#4a3018"))
    for i in (1, 2):
        d.line([(3 + i * 8, 4), (3 + i * 8, 27)], fill=rgba("#6b4522"))
        d.line([(3, 4 + i * 8), (28, 4 + i * 8)], fill=rgba("#6b4522"))
    return outline(img, rgba("#1f1f24"))


def icon_chest():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([3, 9, 28, 28], fill=rgba("#9a6a35"), outline=rgba("#3d2a16"))
    d.rectangle([3, 9, 28, 15], fill=rgba("#b07f45"), outline=rgba("#3d2a16"))
    d.rectangle([13, 14, 18, 21], fill=rgba("#e0c078"), outline=rgba("#3d2a16"))
    d.rectangle([15, 16, 17, 19], fill=rgba("#3b2a12"))
    return outline(img, rgba("#1f1f24"))


def icon_furnace():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([3, 3, 28, 28], fill=rgba("#8b8b92"), outline=rgba("#2a2a30"))
    d.rectangle([8, 14, 23, 26], fill=rgba("#2a2a2e"), outline=rgba("#5c5c62"))
    d.rectangle([11, 18, 20, 24], fill=rgba("#c96a2a"))
    d.rectangle([13, 20, 18, 23], fill=rgba("#f6d06a"))
    return outline(img, rgba("#1f1f24"))


def icon_torch():
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([14, 18, 17, 31], fill=rgba("#8a5f34"), outline=rgba("#4a3018"))
    d.ellipse([10, 3, 21, 16], fill=rgba("#f6b53a"), outline=rgba("#a85a18"))
    d.ellipse([13, 6, 18, 13], fill=rgba("#fbe08a"))
    return outline(img, rgba("#1f1f24"))


def icon_tool(kind):
    img = new()
    d = ImageDraw.Draw(img)
    wood, wood_d = rgba("#8a5f34"), rgba("#4a3018")
    metal, metal_d, metal_l = rgba("#c9ccd2"), rgba("#5b6068"), rgba("#eef1f5")
    if kind == "pickaxe":
        d.line([(8, 26), (22, 10)], fill=wood, width=3)
        d.line([(9, 26), (22, 11)], fill=wood_d, width=1)
        d.polygon([(14, 9), (26, 3), (29, 8), (18, 13)], fill=metal, outline=metal_d)
        d.line([(19, 6), (26, 5)], fill=metal_l)
    elif kind == "hammer":
        d.line([(9, 27), (20, 9)], fill=wood, width=3)
        d.rectangle([7, 6, 24, 13], fill=metal, outline=metal_d)
        d.rectangle([9, 8, 22, 10], fill=metal_l)
    elif kind == "wrench":
        d.line([(7, 27), (24, 8)], fill=metal, width=4)
        d.ellipse([3, 24, 11, 31], fill=metal, outline=metal_d)
        d.ellipse([20, 3, 29, 12], fill=metal, outline=metal_d)
        d.rectangle([22, 6, 26, 9], fill=rgba("#111111"))
    elif kind == "cutters":
        d.line([(7, 8), (25, 27)], fill=metal, width=3)
        d.line([(25, 8), (7, 27)], fill=metal, width=3)
        d.ellipse([3, 3, 10, 10], fill=rgba("#c9a14a"), outline=metal_d)
        d.ellipse([22, 3, 29, 10], fill=rgba("#c9a14a"), outline=metal_d)
    return outline(img, rgba("#1f1f24"))


SHAPE_BUILDERS = {
    "dust": icon_dust, "crushed": icon_crushed, "ingot": icon_ingot, "plate": icon_plate,
    "wire": icon_wire, "rod": icon_rod, "gear": icon_gear, "block": icon_block, "ore": icon_ore,
    "cable": icon_cable, "resin": icon_resin, "sheet": icon_sheet, "coal": icon_coal,
    "log": icon_log, "planks": icon_planks, "stick": icon_stick, "crafting_table": icon_table,
    "chest": icon_chest, "furnace": icon_furnace, "torch": icon_torch,
}
SIMPLE = {"casing": icon_casing, "hull": icon_hull, "circuit": icon_circuit, "motor": icon_motor,
          "pump": icon_pump, "conveyor": icon_conveyor, "battery": icon_battery}


NO_COLOR_SHAPES = {"coal", "log", "planks", "stick", "crafting_table", "chest", "furnace", "torch", "resin", "sheet"}


def build_items(items, machine_sprites):
    for it in items:
        icon = it.get("icon", {})
        shape = icon.get("shape")
        if shape == "machine":
            mid = icon["machine"]
            if mid not in machine_sprites:
                raise SystemExit(f"missing machine sprite for {mid}")
            img = machine_sprites[mid].copy()
        elif shape in SHAPE_BUILDERS:
            if shape in NO_COLOR_SHAPES:
                img = SHAPE_BUILDERS[shape]()
            else:
                img = SHAPE_BUILDERS[shape](MATCOL[icon.get("material", "stone")])
        elif shape in SIMPLE:
            img = SIMPLE[shape]()
        elif it.get("tool"):
            img = icon_tool({"pickaxe": "pickaxe", "hammer": "hammer", "wrench": "wrench", "cutters": "cutters"}[it["tool"].split("_")[0]] if it["tool"].split("_")[0] in ("pickaxe","hammer","wrench","cutters") else "pickaxe")
        else:
            raise SystemExit(f"no icon builder for {it['id']} shape={shape}")
        if it.get("tool") and shape not in ("pickaxe",):
            pass
        save(img, f"items/{it['id']}.png")
        manifest_items[it["id"]] = f"items/{it['id']}.png"


def build_ui():
    # 9-slice panel: 32x32, 8px corners, 1px border
    panel = new()
    d = ImageDraw.Draw(panel)
    d.rectangle([0, 0, 31, 31], fill=(24, 27, 33, 235))
    d.rectangle([0, 0, 31, 31], outline=(90, 96, 108, 255))
    d.line([(1, 1), (30, 1)], fill=(52, 57, 66, 255))
    save(panel, "ui/panel.png")
    slot = new()
    d = ImageDraw.Draw(slot)
    d.rectangle([0, 0, 31, 31], fill=(15, 17, 21, 255))
    d.rectangle([0, 0, 31, 31], outline=(70, 75, 86, 255))
    save(slot, "ui/slot.png")
    btn = new()
    d = ImageDraw.Draw(btn)
    d.rectangle([0, 0, 31, 31], fill=(44, 49, 58, 255))
    d.rectangle([0, 0, 31, 31], outline=(96, 102, 114, 255))
    d.line([(1, 1), (30, 1)], fill=(66, 72, 84, 255))
    save(btn, "ui/button.png")
    save(new(), "ui/blank.png")


# -------------------------------------------------------------------- driver
manifest = {}
manifest_items = {}


def main():
    global MATCOL
    sys.setrecursionlimit(10000)
    (ASSETS / "tiles").mkdir(parents=True, exist_ok=True)
    (ASSETS / "machines").mkdir(parents=True, exist_ok=True)
    (ASSETS / "items").mkdir(parents=True, exist_ok=True)
    (ASSETS / "ui").mkdir(parents=True, exist_ok=True)
    (ASSETS / "player").mkdir(parents=True, exist_ok=True)
    MATCOL = material_colors()

    items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    machines = json.loads((DATA / "machines.json").read_text(encoding="utf-8"))

    # 1) Kenney slices -> decor overlays (used inside terrain tiles)
    slices = kenney_tiles()
    info = {i: tile_info(t) for i, t in slices.items()}
    decor_green = pick_decor(slices, info, (56, 217, 115), 0.30)
    decor_gray = pick_decor(slices, info, (170, 170, 170), 0.22)
    decor_brown = pick_decor(slices, info, (120, 68, 74), 0.30)
    decor_blue = pick_decor(slices, info, (60, 172, 215), 0.45)

    # 2) terrain (Kenney decor stamped on top of procedural 32px bases)
    make_terrain(decor_green)
    stamp = {
        "tiles/grass.png": decor_green, "tiles/grass2.png": decor_green,
        "tiles/dirt.png": decor_brown, "tiles/dirt2.png": decor_brown,
        "tiles/stone.png": decor_gray, "tiles/stone2.png": decor_gray,
        "tiles/water.png": decor_blue, "tiles/water2.png": decor_blue,
    }
    for rel, decor in stamp.items():
        base = Image.open(ASSETS / rel).convert("RGBA")
        tint = (18, 24, 16) if "grass" in rel else ((40, 28, 18) if "dirt" in rel else ((58, 60, 68) if "stone" in rel else (150, 200, 235)))
        printed = paste_decor(base, decor, tint, alpha=90, count=2, seed_name=rel)
        save(printed, rel)

    # 3) machines (also used as their own item icons)
    machine_sprites = {}
    for mid, spec in machines.items():
        machine_sprites[mid] = make_machine(mid, spec)
    # 4) items
    build_items(items, machine_sprites)
    # 5) player sprite: copy user's 32px pig unchanged
    pig_src = pathlib.Path(r"C:\Users\Oalwl\Downloads\猪.png")
    pig = Image.open(pig_src).convert("RGBA")
    if pig.size != (TS, TS):
        raise SystemExit(f"pig is {pig.size}, expected 32x32")
    pig.save(ASSETS / "player" / "pig.png")
    manifest["player/pig.png"] = {"w": 32, "h": 32}
    # 6) UI
    build_ui()

    # manifest
    (ASSETS / "manifest.json").write_text(json.dumps({"images": manifest, "item_icons": manifest_items},
                                                     indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"assets: {len(manifest)} images, {len(manifest_items)} item icons, {len(machine_sprites)} machines")


if __name__ == "__main__":
    main()
