"""Dev helper: cluster the Kenney 1-bit tilesheet by silhouette shape so a
text-only model can pick representative tiles. Each tile in this pack is a
single-colour silhouette on a transparent background."""
from __future__ import annotations

import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHEET = ROOT / "kenney_1-bit-pack" / "Tilesheet" / "colored-transparent.png"
COLS, ROWS, TS, STEP = 49, 22, 16, 17


def load():
    img = Image.open(SHEET).convert("RGBA")
    out = {}
    for r in range(ROWS):
        for c in range(COLS):
            x, y = c * STEP, r * STEP
            out[r * COLS + c] = img.crop((x, y, x + TS, y + TS))
    return out


def sig(tile):
    px = tile.load()
    bits, covered, color = [], 0, None
    for y in range(TS):
        for x in range(TS):
            r, g, b, a = px[x, y]
            bits.append(1 if a >= 96 else 0)
            if a >= 96:
                covered += 1
                color = (r, g, b)
    return bits, covered, color


def hamming(a, b):
    return sum(1 for x, y in zip(a, b) if x != y)


def art(bits):
    return "\n".join("".join("#" if b else "." for b in bits[y * TS:(y + 1) * TS]) for y in range(TS))


def main():
    tiles = load()
    sigs = {i: sig(t) for i, t in tiles.items()}
    reps = []  # (bits, members)
    for i in sorted(sigs, key=lambda i: -sigs[i][1]):
        bits = sigs[i][0]
        if sigs[i][1] == 0:
            continue
        for rep_bits, members in reps:
            if hamming(bits, rep_bits) <= 34:
                members.append(i)
                break
        else:
            reps.append((bits, [i]))
    reps.sort(key=lambda r: -len(r[1]))
    lines = []
    lines.append(f"clusters={len(reps)} tiles={len(tiles)}")
    for k, (bits, members) in enumerate(reps[:45]):
        color = sigs[members[0]][2]
        lines.append(f"=== cluster {k} count={len(members)} rep={members[0]} color={color} members={members[:14]}")
        lines.append(art(bits))
        lines.append("")
    path = ROOT / "docs" / "screenshots" / "tile_clusters.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", path, "clusters", len(reps))


if __name__ == "__main__":
    sys.exit(main())
