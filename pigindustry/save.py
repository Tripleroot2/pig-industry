"""JSON save / load with a format version."""
from __future__ import annotations

import json
import pathlib

from .config import SAVES
from .items import Inventory
from .machines import Machine
from .player import Player
from .world import Drop, Furnace, World

VERSION = 2
READABLE_VERSIONS = (1, 2)


def default_path(slot: str = "slot1") -> pathlib.Path:
    SAVES.mkdir(parents=True, exist_ok=True)
    return SAVES / f"{slot}.json"


def save_game(world: World, player: Player, path: pathlib.Path | None = None) -> pathlib.Path:
    path = path or default_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "version": VERSION,
        "seed": world.seed,
        "tick": world.tick_count,
        "turns": world.turn_count,
        "world": {
            "w": world.w, "h": world.h,
            "tiles": [list(row) for row in world.tiles],
            "machines": [m.to_dict() for m in world.machines.values()],
            "containers": [{"x": x, "y": y, "inv": inv.to_list()} for (x, y), inv in world.containers.items()],
            "furnaces": [
                {"x": f.x, "y": f.y, "input": f.input.to_list(), "fuel": f.fuel.to_list(),
                 "output": f.output.to_list(), "burn": f.burn, "progress": f.progress}
                for f in world.furnaces.values()
            ],
            "drops": [{"id": d.item, "n": d.count, "x": d.x, "y": d.y} for d in world.drops],
            "spawn": list(world.spawn),
        },
        "player": player.to_dict(),
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def load_game(reg, path: pathlib.Path | None = None) -> tuple[World, Player] | None:
    path = path or default_path()
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    version = data.get("version")
    if version not in READABLE_VERSIONS:
        raise ValueError(f"unsupported save version {version}")
    w = data["world"]
    tiles = [[str(t) for t in row] for row in w["tiles"]]
    world = World(reg, w["w"], w["h"], data["seed"], tiles=tiles, spawn=tuple(w["spawn"]))
    world.tick_count = int(data.get("tick", 0))
    world.turn_count = int(data.get("turns", 0))
    for md in w["machines"]:
        m = Machine.from_dict(reg, md)
        m._drop_hook = lambda mx, my, iid, n, w=world: w.drop_item(mx, my, iid, n)
        world.machines[(m.x, m.y)] = m
    for cd in w["containers"]:
        world.containers[(cd["x"], cd["y"])] = Inventory.from_list(cd["inv"])
    for fd in w["furnaces"]:
        f = Furnace(reg, fd["x"], fd["y"])
        f.input = Inventory.from_list(fd["input"])
        f.fuel = Inventory.from_list(fd["fuel"])
        f.output = Inventory.from_list(fd["output"])
        f.burn = int(fd.get("burn", 0))
        f.progress = int(fd.get("progress", 0))
        world.furnaces[(f.x, f.y)] = f
    for d in w["drops"]:
        world.drops.append(Drop(d["id"], d["n"], d["x"], d["y"]))
    player = Player.from_dict(world, data["player"])
    return world, player