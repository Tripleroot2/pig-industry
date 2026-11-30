"""How a Kenney slice is chosen for a sprite -- shared by every tool.

This module exists so that the asset builder (Pillow), the visual editor
(pygame) and the tests all agree on one answer. It has no third-party imports:
pixels are passed in as plain RGBA bytes, which both Pillow and pygame can
produce, so neither library is required to import or test it.

Vocabulary
----------
sheet       one of the two Kenney 1-Bit sheets: "colored" or "transparent"
slice       one 16x16 cell of a sheet, numbered left-to-right, top-to-bottom
coverage    fraction of the cell that is opaque
solidity    opaque pixels / area of the opaque bounding box (1.0 = a solid blob)
aspect      width / height of that bounding box
"""
from __future__ import annotations

import hashlib
import json
import pathlib

#: Kenney 1-Bit pack geometry: 49 x 22 cells of 16px with a 1px gutter.
COLS, ROWS, SRC_TS, STEP = 49, 22, 16, 17
SHEETS = ("colored", "transparent")

#: shape -> (coverage lo, coverage hi, min solidity, aspect lo, aspect hi)
SHAPE_RULES = {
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

#: Used when a shape has no rule above.
DEFAULT_SHAPE_RULE = (0.12, 0.42, 0.5, 0.4, 2.4)

#: Alpha at or above which a pixel counts as "there" (Kenney 1-bit is 0 or 255).
ALPHA_MIN = 96

#: Prefixes an override key may use. Anything else is ignored (typo guard).
OVERRIDE_PREFIXES = ("shape:", "tile:", "cable:", "machine:", "recipe:", "ui:")


# ------------------------------------------------------------------ pixels
def stats_from_rgba(raw: bytes, size: int = SRC_TS) -> dict:
    """Measure one slice from raw RGBA bytes (row-major, size*size*4 long)."""
    covered = 0
    colors: dict = {}
    x0 = y0 = size
    x1 = y1 = -1
    for i in range(0, len(raw), 4):
        a = raw[i + 3]
        if a < ALPHA_MIN:
            continue
        covered += 1
        key = (raw[i], raw[i + 1], raw[i + 2])
        colors[key] = colors.get(key, 0) + 1
        p = i // 4
        x, y = p % size, p // size
        if x < x0:
            x0 = x
        if x > x1:
            x1 = x
        if y < y0:
            y0 = y
        if y > y1:
            y1 = y
    if x1 < 0:  # an empty cell: report a canonical zero box
        x0 = y0 = 0
    bw = (x1 - x0 + 1) if x1 >= 0 else 0
    bh = (y1 - y0 + 1) if y1 >= 0 else 0
    bbox_area = max(1, bw * bh)
    return {
        "coverage": covered / float(size * size),
        "color": max(colors.items(), key=lambda kv: kv[1])[0] if colors else None,
        "solidity": covered / float(bbox_area),
        "aspect": (bw / float(bh)) if bh else 0.0,
        "bbox": [x0, y0, bw, bh],
    }


def stats_all(raws) -> list:
    """Measure a whole sheet given one RGBA byte string per cell."""
    return [stats_from_rgba(raw) for raw in raws]


# ---------------------------------------------------------------- selection
def hash_i(name: str) -> int:
    """Stable per-name integer: the same key always picks the same slice."""
    return int(hashlib.sha256(name.encode("utf-8")).hexdigest()[:8], 16)


def candidates(stats: list, lo: float, hi: float, solidity: float = 0.0,
               aspect=(0.0, 99.0)) -> list:
    """Indices whose measurements fit the requested window."""
    alo, ahi = aspect
    return [
        i for i, s in enumerate(stats)
        if lo <= s["coverage"] < hi and s["solidity"] >= solidity
        and alo <= s["aspect"] <= ahi
    ]


def pick(stats: list, name: str, lo: float, hi: float, offset: int = 0,
         solidity: float = 0.0, aspect=(0.0, 99.0), overrides=None) -> int:
    """Choose a slice index: an explicit override first, else a stable hash pick."""
    count = len(stats)
    if overrides:
        forced = overrides.get(name)
        if isinstance(forced, int) and 0 <= forced < count:
            return forced
    cand = candidates(stats, lo, hi, solidity, aspect)
    if not cand:
        cand = candidates(stats, 0.0, 1.01)
    if not cand:
        return 0
    return cand[(hash_i(name) + offset) % len(cand)]


def pick_shape(stats: list, name: str, shape: str, offset: int = 0, overrides=None) -> int:
    """Pick by item shape using SHAPE_RULES (the common case for items)."""
    lo, hi, solidity, alo, ahi = SHAPE_RULES.get(shape, DEFAULT_SHAPE_RULE)
    return pick(stats, name, lo, hi, offset, solidity, (alo, ahi), overrides)


# ---------------------------------------------------------------- overrides
def valid_key(key: str) -> bool:
    return isinstance(key, str) and key.startswith(OVERRIDE_PREFIXES)


def load_overrides(path) -> dict:
    """Read data/sprite_overrides.json, keeping only usable entries.

    Accepts both 123 and {"slice": 123} so the file stays comfortable to
    hand-edit, and silently drops anything malformed (a typo must never stop
    the build).
    """
    path = pathlib.Path(path)
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8")).get("overrides", {})
    except Exception:
        return {}
    out = {}
    for key, value in raw.items():
        if isinstance(value, dict):
            value = value.get("slice")
        if isinstance(value, int) and valid_key(key):
            out[key] = value
    return out


def save_overrides(path, overrides: dict) -> None:
    """Write the override file back, sorted, with a short header comment."""
    path = pathlib.Path(path)
    clean = {k: v for k, v in sorted(overrides.items()) if valid_key(k) and isinstance(v, int)}
    payload = {
        "_doc": (
            "手改这里即可换图：键 -> Kenney 切片号（0-1077，从左到右、从上到下数）。"
            "也可以用 tools/asset_studio.py 可视化点选。改完运行 "
            "python tools/build_assets.py 重新生成素材。"
        ),
        "overrides": clean,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def slice_xy(index: int, cols: int = COLS, step: int = STEP):
    """Pixel origin of a slice inside a sheet (useful for cropping/preview)."""
    return (index % cols) * step, (index // cols) * step
