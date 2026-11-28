"""Global constants and paths."""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
DATA = ROOT / "data"
SAVES = ROOT / "saves"

TILE = 32
WINDOW_W, WINDOW_H = 1280, 720
WORLD_VIEW_W, WORLD_VIEW_H = 640, 360
FPS = 60
TICK_HZ = 20
TICK_DT = 1.0 / TICK_HZ

PLAYER_SPEED = 4.6
PLAYER_SIZE = 26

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
