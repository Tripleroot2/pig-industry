"""Load data/*.json into typed definitions and recipe tables."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .config import DATA


@dataclass(frozen=True)
class Tier:
    id: str
    index: int
    voltage: int
    va: int
    zh: str
    color: tuple
    locked: bool


@dataclass(frozen=True)
class Material:
    id: str
    zh: str
    en: str
    colors: tuple
    mass: int


@dataclass(frozen=True)
class TileDef:
    id: str
    zh: str
    solid: bool
    sprite: str | None
    drops: tuple
    need: str | None = None
    liquid: bool = False
    gui: str | None = None
    cable: str | None = None
    ore: str | None = None


@dataclass(frozen=True)
class ItemDef:
    id: str
    zh: str
    en: str
    icon: str
    stack: int
    place_tile: str | None = None
    place_machine: str | None = None
    tool: str | None = None


@dataclass(frozen=True)
class CableDef:
    id: str
    zh: str
    max_voltage: int
    max_amp: int
    loss: int
    color: tuple


@dataclass(frozen=True)
class MachineDef:
    id: str
    zh: str
    en: str
    tier: str
    role: str
    recipe_type: str | None
    glyph: str
    color: tuple
    sprite: str
    steam_per_tick: int | None = None
    capacity: int | None = None

    @property
    def electric(self) -> bool:
        return self.role == "recipe"


@dataclass
class Recipe:
    id: str
    kind: str
    inputs: dict
    outputs: dict
    chance: dict = field(default_factory=dict)
    eu: int = 0
    ticks: int = 1
    tier: str = "LV"

    def key(self) -> str:
        return self.id


@dataclass
class CraftingRecipe:
    id: str
    shaped: bool
    pattern: list | None
    key: dict | None
    inputs: dict | None
    outputs: dict
    keep: tuple

    def matches(self, grid: list) -> bool:
        from .items import ItemStack

        if self.shaped:
            assert self.pattern is not None and self.key is not None
            for y, row in enumerate(self.pattern):
                for x, ch in enumerate(row):
                    stack = grid[y * 3 + x]
                    if ch == " ":
                        if stack is not None:
                            return False
                    else:
                        want = self.key.get(ch)
                        if stack is None or stack.id != want:
                            return False
            return True
        assert self.inputs is not None
        counts: dict[str, int] = {}
        for s in grid:
            if s is not None:
                counts[s.id] = counts.get(s.id, 0) + s.count
        return counts == dict(self.inputs)


@dataclass
class SmeltingRecipe:
    id: str
    item_in: str
    item_out: str
    ticks: int = 200


def _hex(c: str) -> tuple:
    c = c.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


class Registry:
    def __init__(self, data_dir: Path = DATA):
        self.data_dir = data_dir
        self.tiers: dict[str, Tier] = {}
        self.tier_order: list[str] = []
        self.materials: dict[str, Material] = {}
        self.items: dict[str, ItemDef] = {}
        self.tiles: dict[str, TileDef] = {}
        self.cables: dict[str, CableDef] = {}
        self.machines: dict[str, MachineDef] = {}
        self.recipes: dict[str, list[Recipe]] = {}
        self.crafting: list[CraftingRecipe] = []
        self.smelting: list[SmeltingRecipe] = []
        self.buffer_multiplier = 64
        self.powerstall_ticks = 40
        self.overclock_eu_mult = 4
        self.overclock_time_div = 2
        self.worldgen: dict = {}
        self._manifest: dict | None = None
        self._sprite_map: dict | None = None
        self._unknown_icons: set[str] = set()
        self._load()

    # -- loading -------------------------------------------------------
    def _json(self, name: str):
        return json.loads((self.data_dir / name).read_text(encoding="utf-8"))

    def _load(self) -> None:
        v = self._json("voltage.json")
        for t in v["tiers"]:
            tier = Tier(t["id"], t["index"], t["voltage"], t["va"], t["zh"], _hex(t["color"]), t["locked"])
            self.tiers[tier.id] = tier
            self.tier_order.append(tier.id)
        self.tier_order.sort(key=lambda i: self.tiers[i].index)
        self.buffer_multiplier = v["buffer_multiplier"]
        self.powerstall_ticks = v["powerstall_ticks"]
        self.overclock_eu_mult = v["overclock"]["eu_mult"]
        self.overclock_time_div = v["overclock"]["time_div"]

        for mid, m in self._json("materials.json").items():
            self.materials[mid] = Material(mid, m["zh"], m["en"], tuple(_hex(c) for c in m["colors"]), m["mass"])

        for tid, t in self._json("tiles.json").items():
            self.tiles[tid] = TileDef(
                tid, t["zh"], bool(t["solid"]), t.get("sprite"), tuple(t.get("drops", [])),
                t.get("need"), bool(t.get("liquid", False)), t.get("gui"), t.get("cable"), t.get("ore"),
            )

        manifest = self._json_manifest()
        items_raw = self._json("items.json")
        for it in items_raw:
            icon_path = manifest["item_icons"].get(it["id"], f"items/{it['id']}.png")
            self.items[it["id"]] = ItemDef(
                it["id"], it["zh"], it["en"], icon_path, int(it.get("stack", 64)),
                it.get("place"), it.get("place_machine"), it.get("tool"),
            )

        for cid, c in self._json("cables.json").items():
            self.cables[cid] = CableDef(cid, c["zh"], c["max_voltage"], c["max_amp"], c["loss"], _hex(c["color"]))

        for mid, m in self._json("machines.json").items():
            self.machines[mid] = MachineDef(
                mid, m["zh"], m["en"], m["tier"], m["role"], m.get("recipe_type"), m["glyph"],
                _hex(m["color"]), m["sprite"], m.get("steam_per_tick"), m.get("capacity"),
            )

        rec = self._json("recipes.json")
        for kind, rows in rec.items():
            if kind == "crafting":
                for r in rows:
                    self.crafting.append(CraftingRecipe(
                        r["id"], "pattern" in r, r.get("pattern"), r.get("key"), r.get("inputs"),
                        r["out"], tuple(r.get("keep", [])),
                    ))
            elif kind == "smelting":
                for r in rows:
                    item_in = next(iter(r["in"]))
                    item_out = next(iter(r["out"]))
                    self.smelting.append(SmeltingRecipe(r["id"], item_in, item_out, int(r.get("ticks", 200))))
            else:
                rows_out = []
                for r in rows:
                    rows_out.append(Recipe(r["id"], kind, dict(r["in"]), dict(r["out"]), dict(r.get("chance", {})),
                                           int(r.get("eu", 0)), int(r.get("ticks", 1)), r.get("tier", "LV")))
                self.recipes[kind] = rows_out

        self.worldgen = self._json("worldgen.json")

    def sprite_map(self) -> dict:
        """assets/raw/sprite-map.json: which Kenney slice every sprite used."""
        if self._sprite_map is None:
            try:
                path = self.data_dir.parent / "assets" / "raw" / "sprite-map.json"
                self._sprite_map = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                self._sprite_map = {"entries": {}}
        return self._sprite_map

    def _json_manifest(self) -> dict:
        if self._manifest is None:
            self._manifest = json.loads((self.data_dir.parent / "assets" / "manifest.json").read_text(encoding="utf-8"))
        return self._manifest

    # -- queries -------------------------------------------------------
    def tier(self, tid: str) -> Tier:
        return self.tiers[tid]

    def item(self, iid: str) -> ItemDef:
        return self.items[iid]

    def tile(self, tid: str) -> TileDef:
        return self.tiles[tid]

    def machine(self, mid: str) -> MachineDef:
        return self.machines[mid]

    def cable(self, cid: str) -> CableDef:
        return self.cables[cid]

    def recipes_for(self, kind: str, tier_id: str) -> list[Recipe]:
        """Recipes a machine of this tier may run (locked out above tier)."""
        limit = self.tiers[tier_id].index
        out = []
        for r in self.recipes.get(kind, []):
            if self.tiers[r.tier].index <= limit:
                out.append(r)
        return out

    def find_smelting(self, item_id: str) -> SmeltingRecipe | None:
        for r in self.smelting:
            if r.item_in == item_id:
                return r
        return None

    def icon_exists(self, item_id: str) -> bool:
        return item_id in self.items

    # -- safe lookups ------------------------------------------------
    # Rendering must never raise: one unknown id used to crash the whole
    # frame loop (v0.2.0: mining grass dropped a "dirt" that was not an item).
    def item_or_none(self, item_id: str) -> ItemDef | None:
        return self.items.get(item_id)

    def icon_for(self, item_id: str) -> str:
        """Icon path for an id, falling back to a visible placeholder."""
        item = self.items.get(item_id)
        if item is None:
            if item_id not in self._unknown_icons:
                self._unknown_icons.add(item_id)
                print(f"[猪工业] 未知物品 id「{item_id}」，改用占位图", flush=True)
            return "items/_missing.png"
        return item.icon

    def name_for(self, item_id: str) -> str:
        """Display name for an id, even when the id is not an item."""
        item = self.items.get(item_id)
        if item is not None:
            return item.zh
        tile = self.tiles.get(item_id)
        return tile.zh if tile is not None else str(item_id)