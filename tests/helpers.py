"""Shared helpers for tests (no rendering)."""
from __future__ import annotations

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pigindustry.items import Inventory  # noqa: E402
from pigindustry.registry import Registry  # noqa: E402
from pigindustry.world import World  # noqa: E402

REG = None


def registry() -> Registry:
    global REG
    if REG is None:
        REG = Registry()
    return REG


def flat_world(w=40, h=16, seed=7, tile="grass"):
    reg = registry()
    tiles = [[tile] * w for _ in range(h)]
    return World(reg, w, h, seed, tiles=tiles, spawn=(2, 2))


def place(world: World, mid: str, x: int, y: int, facing=2):
    return world.spawn_machine(mid, x, y, facing)


def run_until(world: World, predicate, max_ticks: int) -> int:
    """Tick until predicate(world) is true or the budget runs out."""
    for n in range(max_ticks):
        world.tick()
        if predicate(world):
            return n + 1
    return max_ticks


def steps_for(recipe):
    """How many of each item a crafting recipe consumes (kept tools excluded)."""
    if recipe.shaped:
        need = {}
        for row in recipe.pattern:
            for ch in row:
                if ch == " ":
                    continue
                item = recipe.key[ch]
                need[item] = need.get(item, 0) + 1
    else:
        need = dict(recipe.inputs or {})
    for kept in recipe.keep:
        need.pop(kept, None)
    return need


_RECIPE_INDEX = None
_FEASIBLE: dict[str, bool] = {}


def recipes_for(item_id):
    global _RECIPE_INDEX
    if _RECIPE_INDEX is None:
        _RECIPE_INDEX = {}
        for r in registry().crafting:
            for out_id in r.outputs:
                _RECIPE_INDEX.setdefault(out_id, []).append(r)
    return _RECIPE_INDEX.get(item_id, [])


def _feasible(item_id: str, inv: Inventory, stack: tuple = ()) -> bool:
    """Can this item be produced with crafting alone, given what the player has?"""
    if inv.count(item_id) > 0:
        return True
    if item_id in _FEASIBLE:
        return _FEASIBLE[item_id]
    if item_id in stack:
        return False
    rs = recipes_for(item_id)
    if not rs:
        _FEASIBLE[item_id] = False
        return False
    for r in rs:
        if all(_feasible(need, inv, stack + (item_id,)) for need in steps_for(r)):
            _FEASIBLE[item_id] = True
            return True
    _FEASIBLE[item_id] = False
    return False


def _can_make(inv: Inventory, item_id: str, depth: int) -> bool:
    if inv.count(item_id) > 0:
        return True
    if depth > 8:
        return False
    return _feasible(item_id, inv)


DEBUG = bool(__import__("os").environ.get("CRAFT_DEBUG"))


def craft(inv: Inventory, item_id: str, count=1) -> bool:
    """Make sure the inventory holds at least 'count' of item_id."""
    _FEASIBLE.clear()
    guard = 0
    while inv.count(item_id) < count:
        guard += 1
        if guard > 512:
            raise RuntimeError(f"crafting {item_id} did not converge")
        if not _craft_one(inv, item_id, 0, ()):
            if DEBUG:
                print(f"[craft] cannot make {item_id}")
            return False
    return True


def _craft_one(inv: Inventory, item_id: str, depth: int, stack: tuple) -> bool:
    if depth > 10 or item_id in stack:
        return False
    for r in recipes_for(item_id):
        need = steps_for(r)
        if not all(_can_make(inv, need_id, depth + 1) for need_id in need):
            continue
        for need_id, n in need.items():
            guard = 0
            while inv.count(need_id) < n:
                guard += 1
                if guard > 64:
                    raise RuntimeError(f"could not gather {need_id} for {r.id}")
                if not _craft_one(inv, need_id, depth + 1, stack + (item_id,)):
                    if DEBUG:
                        print(f"[craft] {item_id} <- missing {need_id} (need {n})")
                    return False
        inv.remove_need(need)
        for out_id, n in r.outputs.items():
            if inv.add(out_id, n):
                raise RuntimeError(f"inventory overflow crafting {out_id}")
        if DEBUG:
            print(f"[craft] made {r.id}")
        return True
    if DEBUG:
        print(f"[craft] no usable recipe for {item_id}")
    return False


def smelt_n(world: World, furnace, item_id: str, count: int, sink: Inventory | None = None,
            max_ticks=60000) -> None:
    """Feed a stone furnace until it produced 'count' of the smelted result.

    The furnace has a single output slot, so earlier results are moved into
    'sink' (the player inventory) to keep that slot free for the next batch.
    """
    r = world.reg.find_smelting(item_id)
    assert r is not None, f"no smelting recipe for {item_id}"
    if sink is not None:
        drain(furnace.output, sink)
    produced = 0
    for _ in range(max_ticks):
        if produced >= count:
            return
        if furnace.input.count(item_id) == 0:
            furnace.input.add(item_id, 1)
        if furnace.fuel.count("coal") == 0:
            furnace.fuel.add("coal", 1)
        world.tick()
        made = furnace.output.count(r.item_out)
        if made:
            produced += made
            drain(furnace.output, sink if sink is not None else Inventory(1))
    raise AssertionError(f"furnace did not smelt {count} of {item_id} (got {produced})")


def drain(inv: Inventory, target: Inventory) -> None:
    for s in list(inv.slots):
        if s is not None and s.count > 0:
            left = target.add(s.id, s.count)
            if left:
                raise RuntimeError(f"inventory overflow while moving {s.id}")
            s.count = 0
    inv.compact()