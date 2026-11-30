"""World state: tiles, machines, containers, drops, ticking."""
from __future__ import annotations

import collections
import math
import random

from .config import TICKS_PER_TURN
from .energy import EnergyNet
from .items import Inventory, ItemStack
from .machines import Machine
from .worldgen import generate

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

# What a tile turns into after it is mined. Ores leave stone; everything else
# leaves dirt. (Before v0.2.1 everything that was not grass/leaves became
# stone, so mining a plank cube left an unbreakable-looking stone wall.)
TILE_AFTER_BREAK = {"default": "dirt", "ore": "stone"}


class Drop:
    __slots__ = ("item", "count", "x", "y", "age")

    def __init__(self, item: str, count: int, x: float, y: float):
        self.item = item
        self.count = count
        self.x = x
        self.y = y
        self.age = 0


class Furnace:
    """Vanilla-ish stone furnace: input + fuel + output, 200 ticks per item."""

    def __init__(self, reg, x: int, y: int):
        self.reg = reg
        self.x, self.y = x, y
        self.input = Inventory(1)
        self.fuel = Inventory(1)
        self.output = Inventory(1)
        self.burn = 0
        self.burn_max = 0
        self.progress = 0
        self.recipe = None

    def tick(self):
        if self.burn <= 0 and self.recipe is None:
            self._pick_recipe()
        if self.recipe is not None and self.burn <= 0:
            # light fuel
            if self.fuel.count("coal") > 0:
                self.fuel.remove("coal", 1)
                self.burn = 1600
                self.burn_max = 1600
            else:
                self.progress = 0
                return
        if self.burn > 0:
            self.burn -= 1
            if self.recipe is not None:
                self.progress += 1
                if self.progress >= self.recipe.ticks:
                    src = self.recipe.item_in
                    if self.input.count(src) > 0:
                        self.input.remove(src, 1)
                        room = self.output.add(self.recipe.item_out, 1)
                        if room:
                            self.input.add(src, 1)
                    self.progress = 0
                    self.recipe = None
            self._pick_recipe()

    def _pick_recipe(self):
        self.recipe = None
        for s in self.input.slots:
            if s is None:
                continue
            r = self.reg.find_smelting(s.id)
            if r is not None:
                self.recipe = r
                return


class World:
    def __init__(self, reg, width: int, height: int, seed: int, tiles=None, spawn=None):
        self.reg = reg
        self.w, self.h = width, height
        self.seed = seed
        if tiles is None:
            tiles, spawn = generate(reg, width, height, seed)
        self.tiles: list[list[str]] = tiles
        self.spawn = spawn or (width // 2, height // 2)
        self.machines: dict[tuple[int, int], Machine] = {}
        self.containers: dict[tuple[int, int], Inventory] = {}
        self.furnaces: dict[tuple[int, int], Furnace] = {}
        self.drops: list[Drop] = []
        self.toasts: list[list] = []
        self.explosions: list[list] = []
        self.tick_count = 0
        self.turn_count = 0
        self.logs: collections.deque = collections.deque(maxlen=400)
        self.rng = random.Random(seed ^ 0x9E3779B9)
        self.energy = EnergyNet(self)
        self.stats = {"mined": 0, "crafted": 0, "placed": 0, "explosions": 0}
        self._bad_drops: set[str] = set()

    # ------------------------------------------------------------ queries
    def inside(self, x: int, y: int) -> bool:
        return 0 <= x < self.w and 0 <= y < self.h

    def tile_at(self, x: int, y: int) -> str:
        if not self.inside(x, y):
            return "stone"
        return self.tiles[y][x]

    def tile_def(self, x: int, y: int):
        return self.reg.tiles[self.tile_at(x, y)]

    def solid(self, x: int, y: int) -> bool:
        if (x, y) in self.machines:
            return True
        return bool(self.tile_def(x, y).solid)

    def cable_at(self, x: int, y: int):
        if not self.inside(x, y):
            return None
        tid = self.tiles[y][x]
        t = self.reg.tiles.get(tid)
        if t is None or not t.cable:
            return None
        return self.reg.cable(t.cable)

    def machine_at(self, x: int, y: int):
        return self.machines.get((x, y))

    def cable_positions(self):
        for y in range(self.h):
            for x in range(self.w):
                if self.cable_at(x, y) is not None:
                    yield (x, y)

    def has_water_near(self, x: int, y: int) -> bool:
        for dx, dy in DIRS:
            if self.tile_def(x + dx, y + dy).liquid:
                return True
        return False

    # ----------------------------------------------------------- mutation
    def set_tile(self, x: int, y: int, tid: str) -> None:
        if not self.inside(x, y):
            return
        self.tiles[y][x] = tid
        self.energy.invalidate()

    def log(self, msg: str) -> None:
        """Append to the in-game log ring buffer shown by the debug panel."""
        self.logs.append((self.turn_count, str(msg)))

    def toast(self, msg: str) -> None:
        self.toasts.append([msg, 160])
        if len(self.toasts) > 6:
            self.toasts.pop(0)

    def drop_item(self, x: int, y: int, item_id: str, count: int) -> None:
        """Spawn a ground drop, but only for ids that really are items.

        A drop whose id has no ItemDef can never be picked up and crashes the
        renderer every frame (v0.2.0 shipped exactly that for "dirt"), so it is
        better to lose one item than to poison the world state.
        """
        if count <= 0:
            return
        if item_id not in self.reg.items:
            if item_id not in self._bad_drops:
                self._bad_drops.add(item_id)
                self.log(f"丢弃了未知物品 id「{item_id}」（不是物品，已忽略）")
            return
        self.drops.append(Drop(item_id, count, x + 0.5, y + 0.5))

    def spawn_machine(self, mid: str, x: int, y: int, facing: int = 0) -> Machine:
        m = Machine(self.reg, mid, x, y, facing)
        m._drop_hook = lambda mx, my, iid, n: self.drop_item(mx, my, iid, n)
        self.machines[(x, y)] = m
        self.energy.invalidate()
        return m

    def remove_machine(self, m: Machine, drop: bool = True) -> None:
        self.machines.pop((x := m.x, y := m.y), None)
        self.energy.invalidate()
        if drop:
            self.drop_item(x, y, m.mid, 1)
            for inv in (m.inputs, m.outputs):
                for s in inv.slots:
                    if s is not None:
                        self.drop_item(x, y, s.id, s.count)

    def explode_machine(self, m: Machine, msg: str) -> None:
        drops = m.explode()
        self.machines.pop((m.x, m.y), None)
        self.energy.invalidate()
        for item_id, n in drops:
            self.drop_item(m.x, m.y, item_id, n)
        self.explosions.append([m.x, m.y, 40])
        self.stats["explosions"] += 1
        self.toast(msg)
        self.log(msg)

    def container_at(self, x: int, y: int) -> Inventory | None:
        t = self.tile_def(x, y)
        if t.gui == "chest":
            inv = self.containers.get((x, y))
            if inv is None:
                inv = Inventory(27)
                self.containers[(x, y)] = inv
            return inv
        return None

    def furnace_at(self, x: int, y: int) -> Furnace | None:
        t = self.tile_def(x, y)
        if t.gui == "furnace":
            f = self.furnaces.get((x, y))
            if f is None:
                f = Furnace(self.reg, x, y)
                self.furnaces[(x, y)] = f
            return f
        return None

    # ------------------------------------------------------------- mining
    def break_tile(self, x: int, y: int, tool: str | None, player_inv: Inventory) -> bool:
        if not self.inside(x, y):
            return False
        if (x, y) in self.machines:
            m = self.machines[(x, y)]
            self.remove_machine(m, drop=True)
            self.stats["mined"] += 1
            return True
        t = self.tile_def(x, y)
        if t.liquid:
            return False
        if t.need and (tool or "") != t.need:
            return False
        if t.gui == "chest" and (x, y) in self.containers:
            for s in self.containers[(x, y)].slots:
                if s is not None:
                    self.drop_item(x, y, s.id, s.count)
            del self.containers[(x, y)]
        if t.gui == "furnace" and (x, y) in self.furnaces:
            f = self.furnaces.pop((x, y))
            for inv in (f.input, f.fuel, f.output):
                for s in inv.slots:
                    if s is not None:
                        self.drop_item(x, y, s.id, s.count)
        for d in t.drops:
            if "chance" in d and self.rng.random() >= d["chance"]:
                continue
            self.drop_item(x, y, d["item"], int(d["n"]))
        self.set_tile(x, y, TILE_AFTER_BREAK["ore"] if t.ore else TILE_AFTER_BREAK["default"])
        self.stats["mined"] += 1
        return True

    def can_place(self, tid: str, x: int, y: int) -> bool:
        if not self.inside(x, y):
            return False
        if (x, y) in self.machines:
            return False
        cur = self.tile_at(x, y)
        if cur in ("water",):
            return False
        if self.tile_def(x, y).gui and (x, y) in self.containers:
            return False
        return True

    # -------------------------------------------------------------- ticks
    def advance(self, turns: int = 1) -> None:
        """Run whole turns: each turn is TICKS_PER_TURN logic ticks."""
        for _ in range(turns):
            self.turn_count += 1
            for _ in range(TICKS_PER_TURN):
                self.tick()

    def tick(self) -> None:
        self.tick_count += 1
        self.energy.tick()
        for m in list(self.machines.values()):
            m.tick(self)
        for f in list(self.furnaces.values()):
            f.tick()
        for d in list(self.drops):
            d.age += 1
        for t in self.toasts:
            t[1] -= 1
        self.toasts = [t for t in self.toasts if t[1] > 0]
        for ex in self.explosions:
            ex[2] -= 1
        self.explosions = [e for e in self.explosions if e[2] > 0]

    def pickup(self, x: float, y: float, player_inv: Inventory, radius: float = 1.1) -> int:
        taken = 0
        for d in list(self.drops):
            if math.hypot(d.x - x, d.y - y) <= radius:
                left = player_inv.add(d.item, d.count)
                if left == 0:
                    self.drops.remove(d)
                    taken += d.count
                else:
                    d.count = left
        return taken