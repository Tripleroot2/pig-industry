"""同步回合制。

模型对齐 YARL（Yet Another Roguelike Tutorial）的能量制：

    玩家做出一个「消耗能量」的动作
            │
            ▼
       turn += 1
            │
            ▼
    给每个注册的实体发放 1 点 energy
            │
            ▼
      每个实体依次 act()，直到 energy 归零
            │
            ▼
          等玩家下一个动作

哪些动作消耗能量由调用方决定：移动、攻击会调 spend()；
开背包、点 UI、缩放地图这些不走这里，所以不消耗回合。
"""

from __future__ import annotations


class Entity:
    """能被回合驱动的东西。子类实现 act()。"""

    def __init__(self, cell):
        #: 所在格（格坐标，y 向下）。
        self.cell = cell
        #: 剩余能量。每回合发 1 点，做完一个动作扣 1 点。
        self.energy = 0

    def act(self, system: "TurnSystem") -> None:
        """消耗 1 点能量做一件事，还有能量就继续。

        默认什么都不做——静止的物件（树、矿）靠这个表现「待机」。
        子类要实现行动逻辑时，记得先 system.consume(self)。
        """
        system.consume(self)

    def __repr__(self):  # pragma: no cover - 调试用
        return "<%s cell=%s energy=%d>" % (
            type(self).__name__, self.cell, self.energy)


class TurnSystem:
    """回合驱动：管全局回合数与实体能量。"""

    def __init__(self):
        #: 全局回合数，从 0 开始。
        self.turn = 0
        self._entities = []
        #: 防御性上限：实体互相喂能量时不会无限循环。
        self.max_steps = 10000

    # ------------------------------------------------------------ 注册
    def register(self, entity) -> None:
        if entity not in self._entities:
            self._entities.append(entity)

    def unregister(self, entity) -> None:
        if entity in self._entities:
            self._entities.remove(entity)

    @property
    def entities(self):
        return list(self._entities)

    # ------------------------------------------------------------ 能量
    def feed(self, entity, amount: int = 1) -> None:
        """给单个实体发能量。"""
        entity.energy += amount

    def consume(self, entity, amount: int = 1) -> None:
        """实体消耗自己的能量。"""
        entity.energy -= amount

    def spend(self) -> None:
        """玩家消耗一个动作：推进回合，然后让所有实体依次行动。"""
        self.turn += 1

        for entity in self._entities:
            self.feed(entity, 1)

        steps = 0
        while steps < self.max_steps:
            moved = False
            for entity in list(self._entities):
                if entity.energy > 0:
                    entity.act(self)
                    moved = True
                    steps += 1
                    if steps >= self.max_steps:
                        break
            if not moved:
                break

        # 兜底清干净，免得漏的能量堆到下一回合。
        for entity in self._entities:
            entity.energy = 0
