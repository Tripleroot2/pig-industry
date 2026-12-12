"""可交互物件：树、铁矿石。

两者都是「站着不动的实体」——注册进回合系统，但 act() 里什么都不做，
被玩家攻击时才掉血。这样将来加会动的怪物，走的是同一套骨架。
"""

from __future__ import annotations

from zhugongye import tiles
from zhugongye.turns import Entity

#: 砍倒一棵树要几下。
TREE_HP = 3
#: 挖空一个矿要几下。
IRON_ORE_HP = 5

#: 每类物件最多同时存在几个。
TREE_LIMIT = 15
IRON_ORE_LIMIT = 15


class Harvestable(Entity):
    """能被攻击、打空后掉东西的物件。"""

    #: 素材编号，子类覆盖。
    TILE = 0
    #: 要打几下。
    HP = 1
    #: 掉落物的素材编号。
    DROP = 0
    #: 掉几个。
    DROP_COUNT = 1
    #: 叫什么，用于日志。
    NAME = "物件"

    def __init__(self, cell):
        super().__init__(cell)
        self.hp = self.HP

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def hit(self) -> bool:
        """挨一下。返回是否被打空。"""
        self.hp -= 1
        return self.hp <= 0

    def drops(self):
        """掉落的 (素材编号, 数量)。"""
        return (self.DROP, self.DROP_COUNT)

    def act(self, system):
        """静止物件：只消耗能量，不做任何事。"""
        system.consume(self)

    def __repr__(self):  # pragma: no cover - 调试用
        return "<%s cell=%s hp=%d>" % (type(self).__name__, self.cell, self.hp)


class Tree(Harvestable):
    TILE = tiles.TREE
    HP = TREE_HP
    DROP = tiles.BRANCH
    NAME = "树"


class IronOre(Harvestable):
    TILE = tiles.IRON_ORE
    HP = IRON_ORE_HP
    DROP = tiles.IRON
    NAME = "铁矿石"
