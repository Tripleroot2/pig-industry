"""Game application: loop, input, interaction, windows, headless runs."""
from __future__ import annotations

import argparse
import math
import os
import pathlib
import sys

import pygame

from . import logs
from .assets import Assets
from .config import (DEFAULT_MINING_HITS, FPS, MINING_HITS, TILE, TURN_REPEAT,
                     WINDOW_H, WINDOW_W)
from .items import MAX_STACK, ItemStack
from .player import Player
from .registry import Registry
from .render import Renderer
from .save import default_path, load_game, save_game
from .ui import (ChestWindow, CraftingWindow, DebugWindow, FurnaceWindow, HelpWindow,
                 InventoryWindow, MachineWindow, PauseWindow, Window)
from .world import World

REACH = 5.0

MOVE_KEYS = {
    pygame.K_w: (0, -1), pygame.K_UP: (0, -1),
    pygame.K_s: (0, 1), pygame.K_DOWN: (0, 1),
    pygame.K_a: (-1, 0), pygame.K_LEFT: (-1, 0),
    pygame.K_d: (1, 0), pygame.K_RIGHT: (1, 0),
    pygame.K_KP8: (0, -1), pygame.K_KP2: (0, 1),
    pygame.K_KP4: (-1, 0), pygame.K_KP6: (1, 0),
    pygame.K_KP7: (-1, -1), pygame.K_KP9: (1, -1),
    pygame.K_KP1: (-1, 1), pygame.K_KP3: (1, 1),
}


def move_delta(key) -> tuple[int, int] | None:
    return MOVE_KEYS.get(key)


def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="pigindustry", description="猪工业 LV→MV 原型")
    ap.add_argument("--headless", action="store_true", help="无窗口运行（自动化验收/截图）")
    ap.add_argument("--scenario", default="", help="无头场景名，见 pigindustry/scenarios.py")
    ap.add_argument("--shots", default="docs/screenshots", help="无头截图输出目录")
    ap.add_argument("--ticks", type=int, default=600, help="无头模式运行的 tick 数")
    ap.add_argument("--autoquit", type=int, default=0, help="运行 N 帧后自动退出（冒烟测试）")
    ap.add_argument("--seed", type=int, default=None, help="新世界种子")
    ap.add_argument("--new", action="store_true", help="忽略存档，开新世界")
    ap.add_argument("--save", default="slot1", help="存档槽名")
    ap.add_argument("--report", nargs="?", const="", default=None,
                    help="打印最近一份崩溃报告（可指定路径）后退出")
    return ap.parse_args(argv)


class App:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        if args.headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
            os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        logs.start_session()
        pygame.init()
        pygame.display.set_caption("猪工业 Pig Industry v0.2")
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        self.clock = pygame.time.Clock()
        pygame.key.set_repeat(*TURN_REPEAT)
        self.reg = Registry()
        self.assets = Assets()
        self.renderer = Renderer(self, self.assets)
        self.zoom = 2
        self.cursor: ItemStack | None = None
        self.window: Window | None = None
        self.running = True
        self.mine_progress = 0.0
        self.mine_hits: dict[tuple[int, int], int] = {}
        self.mining_target = None
        self.debug_rect = pygame.Rect(0, 0, 0, 0)
        self.debug_place: str | None = None
        self.last_turn = 0
        self.ghost = None
        self.ghost_sprite = None
        self.ghost_ok = False
        self.hint = ""
        self.hint_timer = 0.0
        self.paused = False
        self.shift_down = False
        self.seen: set[str] = set()
        self.place_facing = 0
        self.save_slot = args.save
        self.frame = 0
        self.crash_count = 0
        self.crash_report = ""
        self.last_frame = None
        logs.install(self)

        seed = args.seed if args.seed is not None else None
        loaded = None
        if not args.new and not args.headless:
            try:
                loaded = load_game(self.reg, default_path(self.save_slot))
            except Exception as exc:  # corrupt save should not brick the game
                print("读取存档失败，开新世界：", exc)
        if loaded:
            self.world, self.player = loaded
        else:
            from .worldgen import generate
            wg = self.reg.worldgen
            tiles, spawn = generate(self.reg, wg["width"], wg["height"], seed or wg["seed"])
            self.world = World(self.reg, wg["width"], wg["height"], seed or wg["seed"], tiles=tiles, spawn=spawn)
            self.player = Player(self.world)
            self.give_starter_kit()

        self.voltage = self.reg.tiers["LV"]

    # ---------------------------------------------------------- helpers
    def give_starter_kit(self) -> None:
        """Start with tools already in the hotbar so mining works immediately."""
        kit = (
            ("pickaxe_stone", 1), ("hammer", 1), ("wrench", 1), ("wire_cutters", 1),
            ("planks", 16), ("cobblestone", 16), ("torch", 8), ("coal", 16),
        )
        for i, (item_id, n) in enumerate(kit):
            self.player.inv.slots[36 + i] = ItemStack(item_id, min(n, self.reg.items[item_id].stack))

    def toast(self, msg: str) -> None:
        self.hint, self.hint_timer = msg, 2.4

    def goal_list(self) -> list[tuple[str, bool]]:
        w, p = self.world, self.player
        inv = p.inv
        machines = w.machines.values()
        roles = {m.defn.role for m in machines}
        lv_machines = [m for m in machines if m.defn.role == "recipe"]
        mv_machines = [m for m in machines if m.tier.id == "MV"]
        return [
            ("挖 3 铜矿 + 3 锡矿", inv.count("copper_ore") >= 3 and inv.count("tin_ore") >= 3 or "copper_crushed" in self.seen),
            ("做出工作台与石炉", "crafting_table" in self.seen and "furnace" in self.seen),
            ("做出第一台 LV 机器", bool(lv_machines)),
            ("蒸汽发电（锅炉 + 涡轮）", "boiler" in roles and "generator" in roles and w.stats.get("amps", 0) > 0),
            ("炼出青铜（合金炉）", "bronze_ingot" in self.seen),
            ("炼出钢（土高炉）", "steel_ingot" in self.seen),
            ("做出 LV 机器框架", "hull_lv" in self.seen),
            ("做出 MV 机器外壳/框架", "hull_mv" in self.seen),
            ("做出中压电解机", any(m.mid == "electrolyzer_mv" for m in machines)),
            ("第一台 MV 机器通电 → v0.1 完成", any(m.tier.id == "MV" and m.buffer > 0 for m in machines)),
        ]

    def current_goal(self) -> str:
        for text, done in self.goal_list():
            if not done:
                return text
        return "v0.1 目标完成！可以继续扩产"

    def voltage_summary(self) -> str:
        w = self.world
        gens = [m for m in w.machines.values() if m.role == "generator"]
        if not gens:
            return "电网：无发电机"
        parts = []
        for m in gens:
            parts.append(f"{m.tier.id} {int(m.steam)}mB 蒸汽")
        return "电网：" + " / ".join(parts[:3])

    def hover_stack(self) -> ItemStack | None:
        if self.window is not None:
            for s in getattr(self.window, "slots", []):
                if s.rect.collidepoint(pygame.mouse.get_pos()):
                    return s.inv.slots[s.index]
            return None
        return self.player.held()

    # ------------------------------------------------------------ windows
    def open_window(self, win: Window | None) -> None:
        if self.window is not None and isinstance(self.window, CraftingWindow):
            self._return_craft_grid(self.window)
        self.window = win

    def close_window(self) -> None:
        if isinstance(self.window, CraftingWindow):
            self._return_craft_grid(self.window)
        self.window = None
        if self.cursor is not None:
            left = self.player.inv.add(self.cursor.id, self.cursor.count)
            self.cursor = None if left == 0 else ItemStack(self.cursor.id, left)

    def _return_craft_grid(self, win: CraftingWindow) -> None:
        for i, s in enumerate(win.grid_inv.slots):
            if s is not None:
                left = self.player.inv.add(s.id, s.count)
                if left:
                    self.world.drop_item(*self.player.tile_pos(), s.id, left)
                win.grid_inv.slots[i] = None

    # --------------------------------------------------------- slot clicks
    def _transfer(self, slot) -> None:
        """Shift-click: move the stack between the container and player inventory."""
        stack = slot.inv.slots[slot.index]
        if stack is None:
            return
        target = self.player.inv if slot.inv is not self.player.inv else None
        if target is None and self.window is not None:
            for other in getattr(self.window, "slots", []):
                if other.inv is not self.player.inv and other.inv is not slot.inv:
                    target = other.inv
                    break
        if target is None:
            return
        left = target.add(stack.id, stack.count)
        slot.inv.slots[slot.index] = None if left == 0 else ItemStack(stack.id, left)

    def click_slot(self, slot, shift: bool = False) -> None:
        if slot.kind == "result":
            return
        if shift:
            self._transfer(slot)
            return
        stack = slot.inv.slots[slot.index]
        cur = self.cursor
        if cur is None:
            if stack is not None:
                if slot.kind == "out":
                    self.cursor, slot.inv.slots[slot.index] = stack, None
                else:
                    self.cursor, slot.inv.slots[slot.index] = stack, None
            return
        if stack is None:
            if slot.kind == "out":
                return
            slot.inv.slots[slot.index] = cur
            self.cursor = None
            return
        if stack.id == cur.id:
            room = MAX_STACK - stack.count
            take = min(room, cur.count)
            stack.count += take
            cur.count -= take
            if cur.count <= 0:
                self.cursor = None
            return
        if slot.kind == "out":
            return
        slot.inv.slots[slot.index], self.cursor = cur, stack

    def click_slot_right(self, slot) -> None:
        if slot.kind == "result":
            return
        stack = slot.inv.slots[slot.index]
        cur = self.cursor
        if cur is None and stack is not None:
            half = (stack.count + 1) // 2
            self.cursor = ItemStack(stack.id, half)
            stack.count -= half
            if stack.count <= 0:
                slot.inv.slots[slot.index] = None
            return
        if cur is not None and stack is None and slot.kind != "out":
            slot.inv.slots[slot.index] = ItemStack(cur.id, 1)
            cur.count -= 1
            if cur.count <= 0:
                self.cursor = None
            return
        if cur is not None and stack is not None and stack.id == cur.id and stack.count < MAX_STACK:
            stack.count += 1
            cur.count -= 1
            if cur.count <= 0:
                self.cursor = None

    # ------------------------------------------------------------ input
    def handle_event(self, e: pygame.event.Event) -> None:
        if e.type == pygame.QUIT:
            self.running = False
            return
        if e.type == pygame.MOUSEBUTTONDOWN:
            if e.button in (4, 5):
                self.player.hotbar = (self.player.hotbar + (1 if e.button == 5 else -1)) % 9
                return
            if e.button == 1 and self.debug_rect.collidepoint(e.pos):
                self.toggle_debug()
                return
            if self.window is not None:
                self.window.on_click(e.pos, e.button)
                if isinstance(self.window, CraftingWindow):
                    self.window.refresh()
                return
            if e.button == 1:
                self.left_click(e.pos)
            elif e.button == 3:
                self.right_click(e.pos)
            return
        if e.type == pygame.MOUSEWHEEL:
            self.player.hotbar = (self.player.hotbar + (1 if e.y < 0 else -1)) % 9
            return
        if e.type != pygame.KEYDOWN:
            return
        key = e.key
        self.shift_down = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
        if key == pygame.K_ESCAPE:
            if self.window is not None:
                self.close_window()
            else:
                self.paused = not self.paused
                self.window = PauseWindow(self) if self.paused else None
            return
        if key == pygame.K_e:
            self.window = None if isinstance(self.window, InventoryWindow) else InventoryWindow(self)
            return
        if key == pygame.K_F1:
            self.window = None if isinstance(self.window, HelpWindow) else HelpWindow(self)
            return
        if key == pygame.K_F5:
            path = save_game(self.world, self.player)
            self.toast(f"已保存到 {path.name}")
            return
        if key == pygame.K_F9:
            loaded = load_game(self.reg, default_path(self.save_slot))
            if loaded:
                self.world, self.player = loaded
                self.toast("已读取存档")
            else:
                self.toast("没有找到存档")
            return
        if key == pygame.K_F10:
            self.reload_assets()
            return
        if key == pygame.K_F11:
            self.show_slices = not getattr(self, "show_slices", False)
            self.toast("切片号标注：" + ("开" if self.show_slices else "关"))
            return
        if key == pygame.K_z:
            self.zoom = 1 if self.zoom == 2 else 2
            return
        if key == pygame.K_r:
            self.place_facing = (self.place_facing + 1) % 4
            return
        if key == pygame.K_q:
            held = self.player.held()
            if held is not None:
                tx, ty = self.player.tile_pos()
                self.world.drop_item(tx, ty, held.id, held.count)
                self.player.set_held(None)
            return
        if pygame.K_1 <= key <= pygame.K_9:
            self.player.hotbar = key - pygame.K_1
            return
        if self.window is not None:
            return
        if key == pygame.K_SPACE:
            self.wait_turn()
            return
        delta = move_delta(key)
        if delta is not None:
            if self.player.step(*delta):
                if self.mining_target is not None:
                    self.mine_progress = 0.0
                self.end_turn()
            return

    # --------------------------------------------------------- interaction
    def mouse_tile(self) -> tuple[int, int]:
        mx, my = pygame.mouse.get_pos()
        wsize = self.renderer.world_surface_size()
        camx, camy = self.renderer.camera(wsize)
        scale = WINDOW_W / wsize[0]
        wx = camx + mx / scale
        wy = camy + my / scale
        return int(wx // TILE), int(wy // TILE)

    def reachable(self, tx: int, ty: int) -> bool:
        return math.hypot((tx + 0.5) * TILE - self.player.x, (ty + 0.5) * TILE - self.player.y) <= REACH * TILE

    def left_click(self, pos) -> None:
        tx, ty = self.mouse_tile()
        if not self.reachable(tx, ty):
            return
        if self.debug_place is not None:
            self.debug_place_at(tx, ty)
            return
        logs.trace("左键", x=tx, y=ty, tile=self.world.tile_at(tx, ty))
        self.hit_tile(tx, ty)

    def hit_tile(self, tx: int, ty: int) -> None:
        """One mining hit; every hit costs a turn."""
        if not self.world.inside(tx, ty):
            return
        if self.world.machine_at(tx, ty) is not None:
            self.world.break_tile(tx, ty, self.player.held_tool(), self.player.inv)
            self.world.log(f"拆掉机器 ({tx},{ty})")
            logs.trace("拆掉机器", x=tx, y=ty)
            self.mine_hits.clear()
            self.mining_target = None
            self.mine_progress = 0.0
            self.end_turn()
            return
        t = self.world.tile_def(tx, ty)
        if t.liquid:
            return
        tool = self.player.held_tool()
        if t.need and tool != t.need:
            self.toast(f"需要{t.need}")
            return
        key = (tx, ty)
        need = DEFAULT_MINING_HITS if t.ore else MINING_HITS.get(t.id, DEFAULT_MINING_HITS)
        hits = self.mine_hits.get(key, 0) + 1
        if hits >= need:
            ok = self.world.break_tile(tx, ty, tool, self.player.inv)
            self.mine_hits.pop(key, None)
            self.mining_target = None
            self.mine_progress = 0.0
            if ok:
                self.world.log(f"挖掉 {t.zh} ({tx},{ty})")
                logs.trace("挖掉地块", tile=t.id, x=tx, y=ty, tool=tool)
            else:
                self.toast(f"挖不动 {t.zh}")
                return
        else:
            self.mine_hits[key] = hits
            self.mining_target = key
            self.mine_progress = hits / float(need)
        self.end_turn()

    def mining_needed(self, tid: str) -> int:
        t = self.reg.tiles.get(tid)
        if t is None:
            return DEFAULT_MINING_HITS
        return DEFAULT_MINING_HITS if t.ore else MINING_HITS.get(tid, DEFAULT_MINING_HITS)

    def debug_place_at(self, tx: int, ty: int) -> None:
        tid = self.debug_place
        if tid is None:
            return
        if not self.world.can_place(tid, tx, ty):
            self.toast("这里放不下")
            return
        self.world.set_tile(tx, ty, tid)
        self.world.stats["placed"] += 1
        logs.trace("调试放置", tile=tid, x=tx, y=ty)
        self.world.log(f"调试放置 {self.reg.tiles[tid].zh} ({tx},{ty})")
        self.debug_place = None
        self.end_turn()

    def right_click(self, pos) -> None:
        tx, ty = self.mouse_tile()
        if not self.reachable(tx, ty):
            return
        machine = self.world.machine_at(tx, ty)
        if machine is not None:
            self.open_window(MachineWindow(self, machine))
            return
        t = self.world.tile_def(tx, ty)
        if t.gui == "chest":
            inv = self.world.container_at(tx, ty)
            self.open_window(ChestWindow(self, inv))
            return
        if t.gui == "crafting":
            self.open_window(CraftingWindow(self))
            return
        if t.gui == "furnace":
            f = self.world.furnace_at(tx, ty)
            self.open_window(FurnaceWindow(self, f))
            return
        held = self.player.held()
        if held is None:
            return
        item = self.reg.items.get(held.id)
        if item is None:
            return
        if item.place_machine:
            if not self.world.can_place("stone", tx, ty):
                self.toast("这里放不下机器")
                return
            self.world.spawn_machine(item.place_machine, tx, ty, self.place_facing)
            self.player.consume_held(1)
            self.world.stats["placed"] += 1
            self.world.log(f"放置机器 {self.reg.machines[item.place_machine].zh} ({tx},{ty})")
            self.toast(f"放置了 {self.reg.machines[item.place_machine].zh}")
            self.end_turn()
            return
        if item.place_tile:
            tid = item.place_tile
            if not self.world.can_place(tid, tx, ty):
                self.toast("这里放不下")
                return
            self.world.set_tile(tx, ty, tid)
            self.player.consume_held(1)
            self.world.stats["placed"] += 1
            self.world.log(f"放置 {self.reg.tiles[tid].zh} ({tx},{ty})")
            self.end_turn()
            return

    def update_ghost(self) -> None:
        self.ghost = None
        held = self.player.held()
        if held is None:
            return
        item = self.reg.items.get(held.id)
        if item is None:
            return
        tx, ty = self.mouse_tile()
        if not self.reachable(tx, ty):
            return
        self.ghost = (tx, ty)
        if item.place_machine:
            self.ghost_sprite = f"machines/{item.place_machine}_0.png"
        elif item.place_tile:
            self.ghost_sprite = self.reg.tiles[item.place_tile].sprite
        else:
            self.ghost_sprite = None
        self.ghost_ok = self.world.can_place("stone", tx, ty)

    # ------------------------------------------------------------- turns
    def end_turn(self, turns: int = 1) -> None:
        """Player action finished: advance the world and pick up drops."""
        self.world.advance(turns)
        self.last_turn = self.world.turn_count
        self.world.pickup(self.player.x / TILE, self.player.y / TILE, self.player.inv, radius=1.8)
        self.update_seen()
        self.update_ghost()

    def wait_turn(self) -> None:
        self.world.log("等待一回合")
        self.end_turn()

    def reload_assets(self) -> None:
        """F10: drop cached images/fonts so edited files show up immediately."""
        self.assets.reload()
        n = len(self.assets.missing)
        self.toast("素材已重载" + (f"（{n} 张缺失，已用占位图）" if n else ""))
        self.world.log("重载素材")
        logs.trace("重载素材", missing=n)

    def toggle_debug(self) -> None:
        if isinstance(self.window, DebugWindow):
            self.close_window()
        else:
            self.open_window(DebugWindow(self))

    # ------------------------------------------------------------- update
    def update(self, dt: float) -> None:
        self.frame += 1
        self.player.update_anim(dt)
        if self.hint_timer > 0:
            self.hint_timer -= dt
            if self.hint_timer <= 0:
                self.hint = ""
        self.update_ghost()
        pygame.display.set_caption(
            f"猪工业 Pig Industry v0.2 | 回合 {self.world.turn_count} | {self.current_goal()}")

    def update_seen(self) -> None:
        for s in self.player.inv.slots:
            if s is not None:
                self.seen.add(s.id)
        if self.cursor is not None:
            self.seen.add(self.cursor.id)

    # --------------------------------------------------------------- draw
    def draw(self) -> None:
        self.renderer.draw(self.screen)
        pygame.display.flip()
        if self.frame % 8 == 0:  # keep a recent frame for crash reports
            try:
                self.last_frame = self.screen.copy()
            except Exception:
                pass

    # -- crash resilient loop ------------------------------------------
    MAX_SAME_CRASH = 3

    def guard(self, stage: str, fn, *a, **kw):
        """Run one frame stage; a failure writes a report instead of killing us."""
        try:
            return fn(*a, **kw)
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as exc:  # noqa: BLE001 - crash reporting is the point
            report = logs.capture(type(exc), exc, exc.__traceback__, self, note=stage)
            self.crash_count += 1
            if report.get("txt"):
                self.crash_report = report["txt"]
                name = os.path.basename(report["txt"])
                self.toast(f"!! {stage}出错，已生成报告 logs/{name}")
            if self.crash_count >= self.MAX_SAME_CRASH:
                self.running = False
            return None

    def show_crash_screen(self) -> None:
        """Best-effort text screen with the report location."""
        try:
            font = pygame.font.Font(None, 22)
            self.screen.fill((18, 12, 16))
            lines = ["游戏遇到错误，已生成报告：", "", self.crash_report or "(未写入)", ""]
            if self.crash_report and os.path.isfile(self.crash_report):
                lines.append("报告尾部：")
                lines.extend(logs.read_report(self.crash_report, tail=10))
            lines.append("")
            lines.append("按任意键或 4 秒后关闭窗口")
            y = 20
            for text in lines:
                surf = font.render(str(text)[:96], True, (235, 210, 190))
                self.screen.blit(surf, (24, y))
                y += 20
            pygame.display.flip()
            deadline = pygame.time.get_ticks() + 4000
            while pygame.time.get_ticks() < deadline:
                for e in pygame.event.get():
                    if e.type in (pygame.QUIT, pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                        return
                pygame.time.wait(50)
        except Exception:
            pass

    def run(self) -> int:
        try:
            while self.running:
                for e in pygame.event.get():
                    self.guard("事件处理", self.handle_event, e)
                dt = min(0.05, self.clock.tick(FPS) / 1000.0)
                if not self.paused:
                    self.guard("游戏更新", self.update, dt)
                self.guard("画面渲染", self.draw)
                if self.args.autoquit and self.frame >= self.args.autoquit:
                    self.running = False
        except BaseException as exc:  # noqa: BLE001
            report = logs.capture(type(exc), exc, exc.__traceback__, self, note="主循环")
            if report.get("txt"):
                self.crash_report = report["txt"]
                self.crash_count += 1
        try:
            save_game(self.world, self.player)
        except Exception as exc:  # a save failure must not hide the crash screen
            logs.session_log(f"保存失败: {exc}")
        if self.crash_count:
            self.show_crash_screen()
        pygame.quit()
        return 1 if self.crash_count else 0

    # ----------------------------------------------------------- headless
    def run_headless(self) -> int:
        from .scenarios import run_scenario

        try:
            ok = run_scenario(self, self.args.scenario or "demo", self.args.ticks,
                              pathlib.Path(self.args.shots))
        except BaseException as exc:  # noqa: BLE001
            logs.capture(type(exc), exc, exc.__traceback__, self, note="无头场景")
            pygame.quit()
            return 1
        pygame.quit()
        return 0 if ok else 1


def print_report(path: str | None = None) -> int:
    """--report: dump the newest crash report to the console."""
    target = path or logs.latest_report_path()
    if not target:
        print("还没有崩溃报告。logs 目录：" + str(logs.ensure_dir()))
        return 1
    print("崩溃报告：" + target)
    print("-" * 70)
    try:
        with open(target, encoding="utf-8", errors="replace") as fh:
            print(fh.read())
    except Exception as exc:  # noqa: BLE001
        print(f"读取失败: {exc}")
        return 1
    return 0


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.report is not None:
        return print_report(args.report or None)
    app = None
    try:
        app = App(args)
        if args.headless:
            return app.run_headless()
        return app.run()
    except KeyboardInterrupt:
        return 130
    except BaseException as exc:  # noqa: BLE001
        report = logs.capture(type(exc), exc, exc.__traceback__, app, note="启动" if app is None else "顶层")
        if report.get("txt"):
            print("\n已生成崩溃报告：" + report["txt"])
            print("把这份文件发出来即可定位问题。运行 python -m pigindustry --report 可再次查看。")
        return 1