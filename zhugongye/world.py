"""场景数据：房间尺寸、坐标常量，以及树和矿石的随机器。

这些只是数据，绘制和交互在 view 里。坐标单位是格。
"""

from __future__ import annotations

import random

from zhugongye.entities import IRON_ORE_LIMIT, TREE_LIMIT, IronOre, Tree

#: 房间内部的格子范围（不含墙）。
#: 窗口在 1280x720、CELL=48 时能看到 26x15 格，房间加上一圈墙之后
#: 刚好全落在视野内——开局就能看见四壁，不用先拖地图。
ROOM_W = 22
ROOM_H = 13

#: 主角出生格（房间正中）。
PLAYER_CELL = (ROOM_W // 2, ROOM_H // 2)

#: 下层楼梯（原来的开关位置）。踩上去去下一层。
STAIR_DOWN_CELL = (ROOM_W // 2, ROOM_H // 2 - 2)
#: 上层楼梯。
STAIR_UP_CELL = (ROOM_W // 2 + 6, ROOM_H // 2 - 2)
#: 镜子：走上去进 21 点小游戏。
MIRROR_CELL = (ROOM_W // 2 - 6, ROOM_H // 2 - 2)

#: 地面装饰密度（每格出现的概率）。
DECO_CHANCE = 0.10

#: 物件生成时和主角至少隔几格，免得一开局就贴脸。
SPAWN_MARGIN = 2


def build_decor(rng: random.Random) -> dict[tuple[int, int], bool]:
    """随机撒装饰。物品若占同一格，显示时物品优先。"""
    cells = {}
    for y in range(ROOM_H):
        for x in range(ROOM_W):
            if rng.random() < DECO_CHANCE:
                cells[(x, y)] = True
    return cells


def reserved_cells() -> set[tuple[int, int]]:
    """不许长东西的格子：主角出生点、楼梯、镜子。"""
    return {
        PLAYER_CELL,
        STAIR_DOWN_CELL,
        STAIR_UP_CELL,
        MIRROR_CELL,
    }


def spawn_cells(rng: random.Random, occupied, count: int, margin=SPAWN_MARGIN):
    """随机挑 count 个空格子。occupied 是已经被占的格子集合。"""
    taken = set(occupied) | reserved_cells()
    free = [
        (x, y)
        for y in range(ROOM_H)
        for x in range(ROOM_W)
        if (x, y) not in taken
    ]
    rng.shuffle(free)
    return free[:count]


def grow(rng: random.Random, kind, current, occupied):
    """按上限补物件，返回新长出来的列表。

    数量已经到上限就不生成——要等被砍到上限以下，下一回合才会补。
    """
    limit = TREE_LIMIT if kind is Tree else IRON_ORE_LIMIT
    have = len(current)
    if have >= limit:
        return []
    want = limit - have
    cells = spawn_cells(rng, occupied, want)
    return [kind(cell) for cell in cells]
