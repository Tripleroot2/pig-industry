"""Player entity: movement, collision, inventory, held item."""
from __future__ import annotations

import math

from .config import PLAYER_SIZE, PLAYER_SPEED, TILE
from .items import Inventory, ItemStack


class Player:
    def __init__(self, world, x: float | None = None, y: float | None = None):
        self.world = world
        self.x = (world.spawn[0] + 0.5) * TILE if x is None else x
        self.y = (world.spawn[1] + 0.5) * TILE if y is None else y
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1          # 1 right, -1 left
        self.dir = 2             # 0 up 1 right 2 down 3 left (last movement)
        self.inv = Inventory(45)
        self.hotbar = 0
        self.walk_anim = 0.0
        self.moving = False

    # ---------------------------------------------------------- inventory
    def held(self) -> ItemStack | None:
        return self.inv.slots[36 + self.hotbar]

    def set_held(self, stack: ItemStack | None) -> None:
        self.inv.slots[36 + self.hotbar] = stack

    def held_id(self) -> str | None:
        s = self.held()
        return s.id if s else None

    def held_tool(self) -> str | None:
        s = self.held()
        if not s:
            return None
        item = self.world.reg.items.get(s.id)
        return item.tool if item else None

    def give(self, item_id: str, count: int = 1) -> int:
        return self.inv.add(item_id, count)

    def consume_held(self, count: int = 1) -> None:
        s = self.held()
        if s is None:
            return
        s.count -= count
        if s.count <= 0:
            self.set_held(None)

    # ---------------------------------------------------------- movement
    def update(self, dt: float, dx: float, dy: float) -> None:
        self.world.pickup(self.x / TILE, self.y / TILE, self.inv, radius=1.2)
        speed = PLAYER_SPEED * TILE
        mag = math.hypot(dx, dy)
        if mag > 0:
            dx, dy = dx / mag, dy / mag
            self.facing = 1 if dx > 0 else (-1 if dx < 0 else self.facing)
            if abs(dy) > abs(dx):
                self.dir = 2 if dy > 0 else 0
            else:
                self.dir = 1 if dx > 0 else 3
            self.moving = True
            self.walk_anim += dt * 9
        else:
            self.moving = False
        self.vx = dx * speed * dt
        self.vy = dy * speed * dt
        self._move(self.vx, 0)
        self._move(0, self.vy)

    def _blocked(self, x: float, y: float) -> bool:
        half = PLAYER_SIZE / 2
        pts = [(x - half, y - half), (x + half, y - half), (x - half, y + half), (x + half, y + half)]
        for px, py in pts:
            if self.world.solid(int(px // TILE), int(py // TILE)):
                return True
        return False

    def _move(self, dx: float, dy: float) -> None:
        nx, ny = self.x + dx, self.y + dy
        half = PLAYER_SIZE / 2
        if dx != 0:
            if not self._blocked(nx, self.y):
                self.x = nx
            else:
                # try to slide a little to avoid getting stuck on corners
                step = math.copysign(1, dx) * 0.5
                for _ in range(int(abs(dx))):
                    if not self._blocked(self.x + step, self.y):
                        self.x += step
                    else:
                        break
        if dy != 0:
            if not self._blocked(self.x, ny):
                self.y = ny
            else:
                step = math.copysign(1, dy) * 0.5
                for _ in range(int(abs(dy))):
                    if not self._blocked(self.x, self.y + step):
                        self.y += step
                    else:
                        break
        self.x = max(half, min(self.world.w * TILE - half, self.x))
        self.y = max(half, min(self.world.h * TILE - half, self.y))

    # ------------------------------------------------------------- target
    def tile_pos(self) -> tuple[int, int]:
        return int(self.x // TILE), int(self.y // TILE)

    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "facing": self.facing, "dir": self.dir,
                "hotbar": self.hotbar, "inv": self.inv.to_list()}

    @staticmethod
    def from_dict(world, d: dict) -> "Player":
        p = Player(world, d["x"], d["y"])
        p.facing = d.get("facing", 1)
        p.dir = d.get("dir", 2)
        p.hotbar = d.get("hotbar", 0)
        p.inv = Inventory.from_list(d["inv"])
        return p
