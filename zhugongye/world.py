"""场景数据：一个足够大的房间、开关、按钮与 21 点布局。

这些只是数据，绘制和交互在 view 里。坐标单位是格。
"""

from __future__ import annotations

import random

#: 房间内部的格子范围（不含墙）。比窗口大不少，才拖得动。
ROOM_W = 40
ROOM_H = 24

#: 主角出生格（房间正中）。
PLAYER_CELL = (ROOM_W // 2, ROOM_H // 2)

#: 开关位置：主角正下方两格。
SWITCH_CELL = (ROOM_W // 2, ROOM_H // 2 - 2)

#: 两个按钮：放在开关左右两侧。
BUTTON_HIT_CELL = (ROOM_W // 2 - 4, ROOM_H // 2 - 2)
BUTTON_STAND_CELL = (ROOM_W // 2 + 4, ROOM_H // 2 - 2)

#: 按钮上的字。
BUTTON_HIT_LABEL = "加牌"
BUTTON_STAND_LABEL = "停牌"

#: 地面装饰密度（每格出现的概率）。
DECO_CHANCE = 0.10


def build_decor(rng: random.Random) -> dict[tuple[int, int], bool]:
    """随机撒装饰。物品若占同一格，显示时物品优先。"""
    cells = {}
    for y in range(ROOM_H):
        for x in range(ROOM_W):
            if rng.random() < DECO_CHANCE:
                cells[(x, y)] = True
    return cells
