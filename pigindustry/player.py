"""Player entity: grid steps, inventory, held item."""
from __future__ import annotations

from .config import TILE
from .items import Inventory, ItemStack


class Player:
    def __init__(self, world, x: float | None = None, y: float | None = None):
        self.world = world
        self.x = (world.spawn[0] + 0.5) * TILE if x is None else x
        self.y = (world.spawn[1] + 0.5) * TILE if y is None else y
        self.facing = 1          # 1 right, -1 left
        self.dir = 2             # 0 up 1 right 2 down 3 left (last move)
        self.inv = Inventory(45)
        self.hotbar = 0
        self.step_anim = 0.0     # decaying bob pulse for the renderer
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
    def tile_pos(self) -> tuple[int, int]:
        return int(self.x // TILE), int(self.y // TILE)

    def snap_to_tile(self) -> None:
        """Centre the player in the current tile (used after loading)."""
        tx, ty = self.tile_pos()
        self.x = (tx + 0.5) * TILE
        self.y = (ty + 0.5) * TILE

    def step(self, dx: int, dy: int) -> bool:
        """Try to walk one tile. Returns True when the move happened.

        Diagonal steps need both orthogonal neighbours free, so the player
        never slips through a corner.
        """
        if dx == 0 and dy == 0:
            return False
        tx, ty = self.tile_pos()
        nx, ny = tx + dx, ty + dy
        if not self.world.inside(nx, ny):
            return False
        if self.world.solid(nx, ny):
            return False
        if dx and dy:
            if self.world.solid(tx + dx, ty) or self.world.solid(tx, ty + dy):
                return False
        self.x = (nx + 0.5) * TILE
        self.y = (ny + 0.5) * TILE
        self.dir = 0 if dy < 0 else (2 if dy > 0 else (1 if dx > 0 else 3))
        if dx > 0:
            self.facing = 1
        elif dx < 0:
            self.facing = -1
        self.walk_pulse()
        return True

    def walk_pulse(self) -> None:
        self.step_anim = 1.0
        self.moving = True

    def update_anim(self, dt: float) -> None:
        """Only cosmetic decay; world time advances on turns, not on frames."""
        if self.step_anim > 0:
            self.step_anim = max(0.0, self.step_anim - dt * 6.0)
        self.moving = self.step_anim > 0.01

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
        p.snap_to_tile()
        return p