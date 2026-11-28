"""Singleblock machine logic (GT-inspired: buffer, overclock, powerstall, steam)."""
from __future__ import annotations

import random

from .items import Inventory, ItemStack


class Machine:
    """A placed machine. One tile, one inventory, one internal buffer."""

    def __init__(self, registry, mid: str, x: int, y: int, facing: int = 0):
        self.reg = registry
        self.mid = mid
        self.defn = registry.machine(mid)
        self.x, self.y = x, y
        self.facing = facing
        self.tier = registry.tier(self.defn.tier)
        self.inputs = Inventory(2)
        self.outputs = Inventory(2)
        self.buffer = 0.0
        self.capacity = self.tier.voltage * registry.buffer_multiplier
        if self.defn.role == "storage" and self.defn.capacity:
            self.capacity = int(self.defn.capacity)
        self.steam = 0.0
        self.steam_capacity = 4000.0
        self.progress = 0
        self.recipe = None
        self.stall = 0
        self.heat = 0
        self.status = "待机"
        self.active = False
        self.burn_ticks = 0
        self.rng = random.Random((x * 7349 + y * 104729) ^ 0x5DEECE66D)
        self.last_output: dict[str, int] = {}

    # ------------------------------------------------------------ helpers
    @property
    def role(self) -> str:
        return self.defn.role

    def pos(self) -> tuple[int, int]:
        return (self.x, self.y)

    def capacity_of_buffer(self) -> float:
        return float(self.capacity)

    def can_accept_power(self) -> bool:
        return self.buffer < self.capacity - 0.5

    def effective_recipe(self, recipe):
        """Apply GT overclocking: +1 tier => EU/t x4, duration /2."""
        if recipe is None:
            return 0.0, 1
        steps = max(0, self.tier.index - self.reg.tier(recipe.tier).index)
        eu = recipe.eu * (self.reg.overclock_eu_mult ** steps)
        ticks = max(1, recipe.ticks // (self.reg.overclock_time_div ** steps))
        return float(eu), ticks

    # ------------------------------------------------------------- recipe
    def _match_recipe(self):
        if not self.defn.recipe_type:
            return None
        for r in self.reg.recipes_for(self.defn.recipe_type, self.tier.id):
            if self.inputs.has(r.inputs):
                return r
        return None

    def _try_start(self):
        if self.recipe is not None:
            return
        if self.stall > 0:
            self.stall -= 1
            self.status = "断电复位"
            return
        r = self._match_recipe()
        if r is None:
            self.status = "待机"
            self.progress = 0
            return
        self.recipe = r
        self.progress = 0

    def _finish_recipe(self):
        r = self.recipe
        assert r is not None
        if not self.inputs.remove_need(r.inputs):
            self.recipe, self.progress = None, 0
            return
        for item_id, n in r.outputs.items():
            room = self.outputs.add(item_id, n)
            if room > 0:
                self.world_drop(item_id, room)
        for item_id, chance in r.chance.items():
            if self.rng.random() < chance:
                room = self.outputs.add(item_id, 1)
                if room > 0:
                    self.world_drop(item_id, room)
        self.last_output = {k: v for k, v in r.outputs.items()}
        self.recipe, self.progress = None, 0
        self.status = "完成"

    def world_drop(self, item_id: str, n: int):
        hook = getattr(self, "_drop_hook", None)
        if hook:
            hook(self.x, self.y, item_id, n)

    # -------------------------------------------------------------- ticks
    def tick(self, world):
        self.active = False
        if self.role == "recipe":
            self._tick_recipe(world)
        elif self.role == "fueled_recipe":
            self._tick_fueled(world)
        elif self.role == "boiler":
            self._tick_boiler(world)
        elif self.role == "generator":
            need = self.defn.steam_per_tick or 20
            self.status = "运行中" if self.active else ("待机" if self.steam >= need else "缺蒸汽")
        elif self.role == "storage":
            self.status = "充电" if self.buffer < self.capacity else "已满"

    def _tick_recipe(self, world):
        self.buffer = min(self.buffer, self.capacity)
        self._try_start()
        if self.recipe is None:
            return
        eu, _ticks = self.effective_recipe(self.recipe)
        if self.buffer + 1e-6 < eu:
            # powerstall: reset progress, do not eat inputs
            if self.progress > 0 or self.stall <= 0:
                self.progress = 0
                self.stall = self.reg.powerstall_ticks
                self.status = "断电复位"
                world.log(f"{self.defn.zh} 断电复位（缺少 {eu:g} EU/t）")
            self.recipe = None
            return
        self.buffer -= eu
        self.progress += 1
        _, ticks = self.effective_recipe(self.recipe)
        if self.progress >= ticks:
            done = self.recipe
            self._finish_recipe()
            names = "、".join(
                f"{self.reg.items[i].zh}×{n}" if i in self.reg.items else f"{i}×{n}"
                for i, n in self.last_output.items())
            world.log(f"{self.defn.zh} 完成配方 {done.id}：{names}")
        else:
            self.active = True
            self.status = "运行中"

    def _tick_fueled(self, world):
        self._try_start()
        if self.recipe is None:
            return
        self.progress += 1
        if self.progress >= self.recipe.ticks:
            self._finish_recipe()
        else:
            self.active = True
            self.status = "运行中"

    def _tick_boiler(self, world):
        need = self.defn.steam_per_tick or 20
        self.steam = min(self.steam, self.steam_capacity)
        has_water = world.has_water_near(self.x, self.y)
        if not has_water:
            self.status = "缺水"
            self.burn_ticks = 0
            return
        if self.burn_ticks <= 0:
            if self.inputs.count("coal") > 0 and self.steam < self.steam_capacity - 1:
                self.inputs.remove("coal", 1)
                self.burn_ticks = 200
            else:
                self.status = "缺煤" if self.steam < self.steam_capacity - 1 else "蒸汽满"
                return
        self.burn_ticks -= 1
        self.steam = min(self.steam_capacity, self.steam + need)
        self.active = True
        self.status = "燃烧中"

    def can_generate(self) -> bool:
        need = self.defn.steam_per_tick or 20
        return self.role == "generator" and self.steam >= need

    def consume_steam(self) -> bool:
        need = self.defn.steam_per_tick or 20
        if self.steam < need:
            return False
        self.steam -= need
        self.active = True
        return True

    def pull_steam_from_neighbours(self, world) -> None:
        """Turbines may pull steam from adjacent boilers (simplified pipe)."""
        need = self.defn.steam_per_tick or 20
        if self.steam >= need:
            return
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            other = world.machine_at(self.x + dx, self.y + dy)
            if other is not None and other.role == "boiler" and other.steam > 0:
                moved = min(other.steam, self.steam_capacity - self.steam)
                other.steam -= moved
                self.steam += moved
                if self.steam >= need:
                    return

    # ------------------------------------------------------------ storage
    def add_energy(self, amount: float) -> float:
        room = self.capacity - self.buffer
        take = max(0.0, min(room, amount))
        self.buffer += take
        return take

    def explode(self) -> list[tuple[str, int]]:
        """Machine destroyed by over-voltage; return its item drops."""
        drops = []
        for inv in (self.inputs, self.outputs):
            for s in inv.slots:
                if s is not None:
                    drops.append((s.id, s.count))
        drops.append((self.mid, 1))
        return drops

    # --------------------------------------------------------------- save
    def to_dict(self) -> dict:
        return {
            "mid": self.mid, "x": self.x, "y": self.y, "facing": self.facing,
            "buffer": round(self.buffer, 3), "steam": round(self.steam, 3),
            "progress": self.progress, "stall": self.stall, "burn": self.burn_ticks,
            "recipe": self.recipe.id if self.recipe else None,
            "inputs": self.inputs.to_list(), "outputs": self.outputs.to_list(),
        }

    @staticmethod
    def from_dict(registry, d: dict) -> "Machine":
        m = Machine(registry, d["mid"], d["x"], d["y"], d.get("facing", 0))
        m.buffer = float(d.get("buffer", 0))
        m.steam = float(d.get("steam", 0))
        m.progress = int(d.get("progress", 0))
        m.stall = int(d.get("stall", 0))
        m.burn_ticks = int(d.get("burn", 0))
        m.inputs = Inventory.from_list(d.get("inputs", [None, None]))
        m.outputs = Inventory.from_list(d.get("outputs", [None, None]))
        if d.get("recipe"):
            for r in registry.recipes.get(m.defn.recipe_type or "", []):
                if r.id == d["recipe"]:
                    m.recipe = r
                    break
        return m