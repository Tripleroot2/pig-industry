"""背包：纯逻辑，不 import arcade，可以单独测。

结构
----
- 快捷栏 9 格，屏幕底部。
- 背包面板若干格，打开后才看到。
- 鼠标拿着物品时叫「手上」，手上那格逻辑上已经从格子里拿出来了。
"""

from __future__ import annotations

from zhugongye import tiles

#: 快捷栏格数。
HOTBAR_SLOTS = 9
#: 背包面板格数。
BAG_SLOTS = 27
#: 每格最多堆多少个。
STACK_LIMIT = 64

#: 物品表：素材编号 -> (名字, 堆叠上限)。
ITEMS = {
    tiles.BRANCH: ("树枝", STACK_LIMIT),
    tiles.IRON: ("铁", STACK_LIMIT),
}


class Stack:
    """一格物品。"""

    __slots__ = ("tile", "count")

    def __init__(self, tile: int, count: int = 1):
        self.tile = tile
        self.count = count

    @property
    def name(self) -> str:
        return ITEMS.get(self.tile, ("物品#%d" % self.tile, 1))[0]

    def limit(self) -> int:
        return ITEMS.get(self.tile, ("", 1))[1]

    def copy(self):
        return Stack(self.tile, self.count)

    def same_as(self, other) -> bool:
        return other is not None and other.tile == self.tile

    def __repr__(self):  # pragma: no cover - 调试用
        return "<%s x%d>" % (self.name, self.count)


class Inventory:
    """快捷栏 + 背包格 + 鼠标上拿着的那个。"""

    def __init__(self, hotbar=HOTBAR_SLOTS, bag=BAG_SLOTS):
        self.hotbar = [None] * hotbar
        self.bag = [None] * bag
        #: 鼠标上拿着的物品（None 表示手上空）。
        self.held = None

    # ------------------------------------------------------------ 查询
    def slots(self, area: str):
        """area 取 'hotbar' 或 'bag'。"""
        return self.hotbar if area == "hotbar" else self.bag

    def get(self, area, index):
        return self.slots(area)[index]

    def count_of(self, tile) -> int:
        total = 0
        for stack in list(self.hotbar) + list(self.bag):
            if stack is not None and stack.tile == tile:
                total += stack.count
        if self.held is not None and self.held.tile == tile:
            total += self.held.count
        return total

    def hotbar_index(self, area, index):
        """把 (区域, 下标) 映射成 0..8 的快捷栏编号，非快捷栏返回 None。"""
        return index if area == "hotbar" else None

    # ------------------------------------------------------------ 加入
    def add(self, tile, count=1) -> int:
        """往背包里塞东西，返回没塞下的数量。先堆同类，再找空格。"""
        limit = ITEMS.get(tile, ("", STACK_LIMIT))[1]

        for area in ("hotbar", "bag"):
            slots = self.slots(area)
            for i, stack in enumerate(slots):
                if count <= 0:
                    break
                if stack is not None and stack.tile == tile and stack.count < limit:
                    space = limit - stack.count
                    take = min(space, count)
                    stack.count += take
                    count -= take

        for area in ("hotbar", "bag"):
            slots = self.slots(area)
            for i, stack in enumerate(slots):
                if count <= 0:
                    break
                if stack is None:
                    take = min(limit, count)
                    slots[i] = Stack(tile, take)
                    count -= take

        return count

    # ------------------------------------------------------------ 拿起 / 放下
    def pick_up(self, area, index) -> bool:
        """把格子里的东西拿到手上。格子空着就什么也不做。"""
        if self.held is not None:
            return False
        slots = self.slots(area)
        stack = slots[index]
        if stack is None:
            return False
        self.held = stack
        slots[index] = None
        return True

    def put_down(self, area, index) -> bool:
        """把手上的东西放到格子里。

        空格 -> 放下；同种 -> 叠加（超出的部分留在手上）；异种 -> 交换。
        """
        if self.held is None:
            return False
        slots = self.slots(area)
        target = slots[index]

        if target is None:
            slots[index] = self.held
            self.held = None
            return True

        if target.same_as(self.held):
            space = target.limit() - target.count
            if space <= 0:
                # 满了就整体交换，免得卡住。
                slots[index], self.held = self.held, target
                return True
            take = min(space, self.held.count)
            target.count += take
            self.held.count -= take
            if self.held.count <= 0:
                self.held = None
            return True

        slots[index], self.held = self.held, target
        return True

    def click(self, area, index) -> bool:
        """点一个格子：手上有就放下，没有就拿起。"""
        if self.held is None:
            return self.pick_up(area, index)
        return self.put_down(area, index)

    def return_held(self):
        """把手上的东西塞回背包（点空白处时用）。"""
        if self.held is None:
            return
        tile, count = self.held.tile, self.held.count
        self.held = None
        leftover = self.add(tile, count)
        if leftover:
            # 背包塞不下就继续拿在手上，总比凭空消失好。
            self.held = Stack(tile, leftover)
