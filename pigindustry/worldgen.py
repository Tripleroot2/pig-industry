"""Deterministic top-down world generation (Minecraft-ish surface + GT ore veins)."""
from __future__ import annotations

import random


def generate(registry, width: int, height: int, seed: int) -> tuple[list[list[str]], tuple[int, int]]:
    rng = random.Random(seed)
    cfg = registry.worldgen
    tiles = [["grass" for _ in range(width)] for _ in range(height)]

    def inside(x: int, y: int) -> bool:
        return 0 <= x < width and 0 <= y < height

    # dirt patches
    for _ in range(90):
        cx, cy = rng.randrange(width), rng.randrange(height)
        r = rng.randrange(2, 6)
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                if inside(x, y) and (x - cx) ** 2 + (y - cy) ** 2 <= r * r and rng.random() < 0.8:
                    tiles[y][x] = "dirt"

    # stone patches (ore hosts)
    stone_patches = []
    for _ in range(cfg.get("stone_patches", 40)):
        cx, cy = rng.randrange(width), rng.randrange(height)
        r = rng.randrange(3, 8)
        cells = []
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                if inside(x, y) and (x - cx) ** 2 + (y - cy) ** 2 <= r * r and rng.random() < 0.85:
                    tiles[y][x] = "stone"
                    cells.append((x, y))
        if cells:
            stone_patches.append(cells)

    # ore veins inside stone patches (GT-like clustered veins)
    for vein in cfg["veins"]:
        ore = vein["ore"]
        for _ in range(vein["count"]):
            if not stone_patches:
                break
            patch = rng.choice(stone_patches)
            cx, cy = rng.choice(patch)
            size = rng.randrange(vein["min_size"], vein["max_size"] + 1)
            frontier = [(cx, cy)]
            placed = 0
            while frontier and placed < size:
                x, y = frontier.pop()
                if not inside(x, y) or tiles[y][x] != "stone":
                    continue
                tiles[y][x] = f"ore_{ore}"
                placed += 1
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if rng.random() < 0.6:
                        frontier.append((x + dx, y + dy))

    # ponds
    for _ in range(cfg.get("ponds", 6)):
        cx, cy = rng.randrange(width), rng.randrange(height)
        rx = rng.randrange(cfg.get("pond_min", 4), cfg.get("pond_max", 8) + 1)
        ry = rng.randrange(cfg.get("pond_min", 4), cfg.get("pond_max", 8) + 1)
        for y in range(cy - ry, cy + ry + 1):
            for x in range(cx - rx, cx + rx + 1):
                if inside(x, y) and ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    tiles[y][x] = "water"

    # rubber trees: trunk + 3x3 leaf canopy
    for _ in range(cfg.get("rubber_trees", 16)):
        for _try in range(40):
            cx, cy = rng.randrange(3, width - 3), rng.randrange(3, height - 3)
            if tiles[cy][cx] in ("grass", "dirt") and tiles[cy - 1][cx] in ("grass", "dirt"):
                break
        else:
            continue
        tiles[cy][cx] = "log"
        for dy in (-2, -1, 0, 1):
            for dx in (-2, -1, 0, 1, 2):
                x, y = cx + dx, cy + dy - 1
                if inside(x, y) and tiles[y][x] in ("grass", "dirt") and abs(dx) + abs(dy) < 3:
                    tiles[y][x] = "leaves"

    # spawn: find a walkable grass tile near the centre
    cx, cy = width // 2, height // 2
    spawn = (cx, cy)
    for radius in range(0, 24):
        found = False
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                x, y = cx + dx, cy + dy
                if inside(x, y) and tiles[y][x] in ("grass", "dirt"):
                    spawn = (x, y)
                    found = True
                    break
            if found:
                break
        if found:
            break
    sx, sy = spawn
    for y in range(sy - 1, sy + 2):
        for x in range(sx - 1, sx + 2):
            if inside(x, y):
                tiles[y][x] = "grass"
    return tiles, spawn
