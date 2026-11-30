"""Global constants and paths."""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
DATA = ROOT / "data"
SAVES = ROOT / "saves"
LOGS = ROOT / "logs"

TILE = 32
WINDOW_W, WINDOW_H = 1280, 720
WORLD_VIEW_W, WORLD_VIEW_H = 640, 360
FPS = 60
TICK_HZ = 20
TICK_DT = 1.0 / TICK_HZ

# Turn engine: one player action ends a turn, and a turn is this many logic ticks.
TICKS_PER_TURN = 5
TURN_REPEAT = (240, 130)      # pygame key repeat delay/interval (ms)


# Mining is per-hit (one hit = one turn); these tiles need more than one hit.
MINING_HITS = {
    "grass": 1, "dirt": 1, "planks": 1, "torch": 1, "leaves": 1,
    "stone": 2, "log": 2, "crafting_table": 2, "chest": 2, "furnace": 2,
}
DEFAULT_MINING_HITS = 3          # ores and anything unknown

UI_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\Deng.ttf",
]

UI_DARK = (16, 18, 23, 236)
UI_BORDER = (92, 98, 110, 255)
UI_PANEL = (28, 31, 38, 240)
UI_TEXT = (222, 226, 233)
UI_TEXT_DIM = (152, 158, 170)
UI_ACCENT = (201, 161, 74)
UI_ACCENT_MV = (127, 178, 229)

SLOT = 40
HOTBAR_SLOTS = 9
INVENTORY_SLOTS = 45