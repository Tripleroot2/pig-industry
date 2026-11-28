"""Dev helper: dump a text map of the Kenney 1-bit tilesheet so a text-only
model can pick tile indices without seeing images.

Usage (bundled Python with Pillow):
  python tilescan.py                 -> docs/screenshots/tilesheet_colormap.txt
  python tilescan.py --ascii 12,34   -> prints ASCII for those tile indices
  python tilescan.py --full          -> ASCII for all full-coverage tiles
"""
from __future__ import annotations

import argparse
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHEET = ROOT / "kenney_1-bit-pack" / "Tilesheet" / "colored-transparent.png"
COLS, ROWS, TS, SPACING = 49, 22, 16, 1
STEP = TS + SPACING


def load_tiles(path: pathlib.Path = SHEET):
    img = Image.open(path).convert("RGBA")
    tiles = {}
    for r in range(ROWS):
        for c in range(COLS):
            x, y = c * STEP, r * STEP
            tiles[r * COLS + c] = img.crop((x, y, x + TS, y + TS))
    return tiles


def hue_bucket(rgb):
    r, g, b = rgb
    mx, mn = max(r, g, b), min(r, g, b)
    if mx < 40:
        return "k"
    if mx - mn < 28:
        return "w" if mx > 200 else "s"
    if r >= g and r >= b:
        if g > 0.62 * r and b < 0.55 * g:
            return "y"
        if b > 0.6 * r:
            return "m"
        return "b" if g < 0.55 * r else "o"
    if g >= r and g >= b:
        if b > 0.6 * g:
            return "c"
        return "g" if r < 0.7 * g else "y"
    if b >= r and b >= g:
        return "u" if g < 0.75 * b else "c"
    return "s"


def tile_stats(tile):
    px = tile.load()
    colors, covered = {}, 0
    for y in range(TS):
        for x in range(TS):
            r, g, b, a = px[x, y]
            if a < 96:
                continue
            covered += 1
            colors[(r, g, b)] = colors.get((r, g, b), 0) + 1
    dominant = max(colors.items(), key=lambda kv: kv[1])[0] if colors else (0, 0, 0)
    return {
        "coverage": covered / (TS * TS),
        "colors": len(colors),
        "dominant": dominant,
        "hue": hue_bucket(dominant),
        "bbox": tile.getbbox(),
    }


def ascii_art(tile, label=""):
    px = tile.load()
    ramp = " .:-=+*#%@"
    lines = []
    for y in range(TS):
        row = []
        for x in range(TS):
            r, g, b, a = px[x, y]
            if a < 96:
                row.append("  ")
            else:
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
                row.append(ramp[min(len(ramp) - 1, int(lum * (len(ramp) - 1)))] * 2)
        lines.append("".join(row))
    return label + "\n" + "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ascii", default="")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--out", default="docs/screenshots")
    args = ap.parse_args(argv)

    tiles = load_tiles()
    stats = {i: tile_stats(t) for i, t in tiles.items()}

    if args.ascii:
        idxs = [int(s) for s in args.ascii.split(",") if s.strip()]
        for i in idxs:
            t = tiles[i]
            h = stats[i]["hue"]
            print(ascii_art(t, f"[{i}] hue={h} cov={stats[i]['coverage']:.2f} colors={stats[i]['colors']} dom={stats[i]['dominant']}"))
            print()
        return 0

    if args.full:
        for i, st in stats.items():
            if st["coverage"] > 0.95:
                print(ascii_art(tiles[i], f"[{i}] cov={st['coverage']:.2f} colors={st['colors']} dom={st['dominant']} hue={st['hue']}"))
                print()
        return 0

    outdir = ROOT / args.out
    outdir.mkdir(parents=True, exist_ok=True)
    lines = ["     " + "".join(str(c % 10) for c in range(COLS))]
    for r in range(ROWS):
        row = []
        for c in range(COLS):
            i = r * COLS + c
            st = stats[i]
            ch = st["hue"]
            row.append(ch.upper() if st["coverage"] > 0.95 else ch)
        lines.append(f"{r:>3}  " + "".join(row))
    lines.append("")
    lines.append("legend: uppercase=full tile(>95% covered); g=green y=yellow o=orange b=brown s=gray w=white k=black u=blue c=cyan m=magenta")
    path = outdir / "tilesheet_colormap.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {path}")

    full = [i for i, st in stats.items() if st["coverage"] > 0.95]
    print("full tiles:", len(full), full[:80])
    return 0


if __name__ == "__main__":
    sys.exit(main())
