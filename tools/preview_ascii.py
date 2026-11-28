"""Print PNG pixel art as ASCII so a text-only model can inspect it.

Usage:
    python tools/preview_ascii.py assets/player/pig.png [...]
Options:
    --scale N   sample every N pixels (default 1, i.e. 32 chars wide)
    --hue       use hue letters instead of luminance ramp
"""
from __future__ import annotations

import argparse
import pathlib
import sys

from PIL import Image

RAMP = " .:-=+*#%@"


def hue_char(r, g, b):
    mx, mn = max(r, g, b), min(r, g, b)
    if mx < 30:
        return "k"
    if mx - mn < 24:
        return "s" if mx > 140 else "K"
    if r >= g and r >= b:
        return "o" if g > 0.55 * r else ("m" if b > 0.6 * r else "r")
    if g >= r and g >= b:
        return "c" if b > 0.6 * g else ("g" if r < 0.7 * g else "y")
    return "u" if g < 0.7 * b else "c"


def show(path, scale=1, hue=False):
    img = Image.open(path).convert("RGBA")
    w, h = img.size
    print(f"== {path} {w}x{h}")
    px = img.load()
    for y in range(0, h, scale):
        row = []
        for x in range(0, w, scale):
            best = None
            for dy in range(scale):
                for dx in range(scale):
                    if x + dx < w and y + dy < h:
                        p = px[x + dx, y + dy]
                        if best is None or p[3] > best[3]:
                            best = p
            r, g, b, a = best
            if a < 96:
                row.append(".")
            elif hue:
                row.append(hue_char(r, g, b))
            else:
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
                row.append(RAMP[min(len(RAMP) - 1, int(lum * (len(RAMP) - 1)))])
        print("".join(row))
    print()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--scale", type=int, default=1)
    ap.add_argument("--hue", action="store_true")
    args = ap.parse_args(argv)
    for p in args.paths:
        show(p, args.scale, args.hue)
    return 0


if __name__ == "__main__":
    sys.exit(main())
