"""Immediate-mode inventory / machine GUIs (keyboard+mouse, no external UI lib)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import pygame

from . import logs as debug_logs

from .config import (INVENTORY_SLOTS, SLOT, UI_ACCENT, UI_ACCENT_MV, UI_BORDER, UI_DARK, UI_PANEL,
                     UI_TEXT, UI_TEXT_DIM, WINDOW_H, WINDOW_W)
from .items import MAX_STACK, ItemStack


@dataclass
class SlotRef:
    rect: pygame.Rect
    inv: object
    index: int
    kind: str = "in"          # in | out | result | craft
    window: object | None = None


class Window:
    title = ""

    def __init__(self, app, width: int, height: int):
        self.app = app
        self.rect = pygame.Rect((WINDOW_W - width) // 2, (WINDOW_H - height) // 2, width, height)
        self.slots: list[SlotRef] = []

    # -- helpers -------------------------------------------------------
    def add_slots(self, inv, start: int, n: int, x: int, y: int, cols: int = 9,
                  kind: str = "in") -> None:
        for i in range(n):
            cx = x + (i % cols) * SLOT
            cy = y + (i // cols) * SLOT
            self.slots.append(SlotRef(pygame.Rect(cx, cy, SLOT - 2, SLOT - 2), inv, start + i, kind, self))

    def draw(self, surf, assets) -> None:
        from .assets import draw_panel, draw_slot

        draw_panel(assets, surf, self.rect, UI_PANEL)
        assets.text(surf, self.title, (self.rect.centerx, self.rect.top + 8), 16, UI_TEXT, align="center")
        for s in self.slots:
            draw_slot(assets, surf, s.rect, selected=False)
        self.draw_extra(surf, assets)
        for s in self.slots:
            stack = s.inv.slots[s.index]
            if stack is not None:
                self.draw_stack(surf, assets, stack, s.rect)

    def draw_extra(self, surf, assets) -> None:
        pass

    def draw_stack(self, surf, assets, stack: ItemStack, rect: pygame.Rect) -> None:
        icon = self.app.reg.icon_for(stack.id)
        size = 32
        img = assets.scaled(icon, (size, size))
        surf.blit(img, (rect.x + (rect.w - size) // 2, rect.y + (rect.h - size) // 2))
        if stack.count > 1:
            assets.text(surf, str(stack.count), (rect.right - 3, rect.bottom - 16), 12, UI_TEXT,
                        align="right", shadow=True)

    def update(self, dt) -> None:
        pass

    # -- interaction ---------------------------------------------------
    def slot_at(self, pos) -> SlotRef | None:
        for s in self.slots:
            if s.rect.collidepoint(pos) and s.kind != "result":
                return s
        return None

    def result_slot(self) -> SlotRef | None:
        for s in self.slots:
            if s.kind == "result":
                return s
        return None

    def on_click(self, pos, button: int) -> bool:
        app = self.app
        s = self.slot_at(pos)
        if s is None:
            r = self.result_slot()
            if r is not None and r.rect.collidepoint(pos):
                self.craft_click()
                return True
            return self.rect.collidepoint(pos)
        if button == 1:
            app.click_slot(s, shift=app.shift_down)
        elif button == 3:
            app.click_slot_right(s)
        return True

    def craft_click(self) -> None:
        pass

    def close(self) -> None:
        self.app.close_window()


class InventoryWindow(Window):
    title = "背包"

    def __init__(self, app):
        super().__init__(app, 9 * SLOT + 24, 5 * SLOT + 52)
        self.add_slots(app.player.inv, 0, 36, self.rect.x + 12, self.rect.y + 30, 9)
        self.add_slots(app.player.inv, 36, 9, self.rect.x + 12, self.rect.y + 30 + 4 * SLOT + 8, 9)


class ChestWindow(Window):
    title = "箱子"

    def __init__(self, app, inv):
        super().__init__(app, 9 * SLOT + 24, 3 * SLOT + 4 * SLOT + 84)
        self.inv = inv
        self.add_slots(inv, 0, 27, self.rect.x + 12, self.rect.y + 30, 9)
        self.add_slots(app.player.inv, 0, 36, self.rect.x + 12, self.rect.y + 30 + 3 * SLOT + 12, 9)
        self.add_slots(app.player.inv, 36, 9, self.rect.x + 12, self.rect.y + 30 + 7 * SLOT + 20, 9)


class FurnaceWindow(Window):
    title = "石炉"

    def __init__(self, app, furnace):
        super().__init__(app, 9 * SLOT + 24, 4 * SLOT + 4 * SLOT + 100)
        self.furnace = furnace
        x, y = self.rect.x + 44, self.rect.y + 34
        self.add_slots(furnace.input, 0, 1, x, y)
        self.add_slots(furnace.fuel, 0, 1, x, y + 3 * SLOT)
        self.add_slots(furnace.output, 0, 1, x + 5 * SLOT, y + SLOT, kind="out")
        self.add_slots(app.player.inv, 0, 36, self.rect.x + 12, self.rect.y + 4 * SLOT + 62, 9)
        self.add_slots(app.player.inv, 36, 9, self.rect.x + 12, self.rect.y + 8 * SLOT + 70, 9)

    def draw_extra(self, surf, assets) -> None:
        f = self.furnace
        bar = pygame.Rect(self.rect.x + 44 + SLOT + 6, self.rect.y + 34 + SLOT, 10, SLOT)
        pygame.draw.rect(surf, UI_DARK, bar)
        if f.burn_max:
            h = int(bar.h * max(0, f.burn) / f.burn_max)
            pygame.draw.rect(surf, (232, 153, 58), (bar.x, bar.bottom - h, bar.w, h))
        arrows = self.rect.x + 44 + 2 * SLOT + 8
        p = f.progress / 200.0
        pygame.draw.rect(surf, UI_DARK, (arrows, self.rect.y + 34 + SLOT + 8, 3 * SLOT, 10))
        pygame.draw.rect(surf, (232, 153, 58), (arrows, self.rect.y + 34 + SLOT + 8, int(3 * SLOT * p), 10))


class CraftingWindow(Window):
    title = "工作台"

    def __init__(self, app):
        super().__init__(app, 9 * SLOT + 24, 4 * SLOT + 4 * SLOT + 100)
        self.grid = [None] * 9
        from .items import Inventory
        self.grid_inv = Inventory(9)
        x, y = self.rect.x + 16, self.rect.y + 34
        self.add_slots(self.grid_inv, 0, 9, x, y, 3, kind="craft")
        self.result_rect = pygame.Rect(x + 5 * SLOT, y + SLOT, SLOT - 2, SLOT - 2)
        from .items import Inventory as Inv2
        self.result_inv = Inv2(1)
        self.slots.append(SlotRef(self.result_rect, self.result_inv, 0, "result", self))
        self.add_slots(app.player.inv, 0, 36, self.rect.x + 12, self.rect.y + 4 * SLOT + 62, 9)
        self.add_slots(app.player.inv, 36, 9, self.rect.x + 12, self.rect.y + 8 * SLOT + 70, 9)
        self.matched = None
        self.refresh()

    def refresh(self) -> None:
        grid = [s.copy() if s else None for s in self.grid_inv.slots]
        self.matched = None
        for r in self.app.reg.crafting:
            if r.matches(grid):
                self.matched = r
                break
        if self.matched:
            item_id = next(iter(self.matched.outputs))
            count = self.matched.outputs[item_id]
            self.result_inv.slots[0] = ItemStack(item_id, count)
        else:
            self.result_inv.slots[0] = None

    def craft_click(self) -> None:
        """Consume one recipe from the grid, put the output in the inventory."""
        r = self.matched
        if r is None:
            return
        need: dict[str, int] = {}
        for s in self.grid_inv.slots:
            if s is None:
                continue
            if s.id in r.keep:
                continue
            need[s.id] = need.get(s.id, 0) + 1
        if not all(self.grid_inv.count(i) >= n for i, n in need.items()):
            self.refresh()
            return
        for s in self.grid_inv.slots:
            if s is None or s.id in r.keep:
                continue
            s.count -= 1
        self.grid_inv.compact()
        for out_id, n in r.outputs.items():
            left = self.app.player.inv.add(out_id, n)
            if left:
                tx, ty = self.app.player.tile_pos()
                self.app.world.drop_item(tx, ty, out_id, left)
        self.app.world.stats["crafted"] += 1
        self.app.world.log(f"合成 {r.id}")
        self.refresh()
        self.app.end_turn()

    def draw_extra(self, surf, assets) -> None:
        assets.text(surf, "→", (self.rect.x + 3 * SLOT + 22, self.rect.y + 34 + SLOT + 8), 20, UI_TEXT_DIM)


class MachineWindow(Window):
    def __init__(self, app, machine):
        self.machine = machine
        d = machine.defn
        super().__init__(app, 9 * SLOT + 24, 4 * SLOT + 4 * SLOT + 110)
        self.title = f"{d.zh}（{machine.tier.id}）"
        x, y = self.rect.x + 34, self.rect.y + 40
        if d.role in ("recipe", "fueled_recipe"):
            self.add_slots(machine.inputs, 0, 2, x, y)
            self.add_slots(machine.outputs, 0, 2, x + 4 * SLOT, y, kind="out")
        self.add_slots(app.player.inv, 0, 36, self.rect.x + 12, self.rect.y + 4 * SLOT + 66, 9)
        self.add_slots(app.player.inv, 36, 9, self.rect.x + 12, self.rect.y + 8 * SLOT + 74, 9)

    def draw_extra(self, surf, assets) -> None:
        m = self.machine
        d = m.defn
        x = self.rect.x + 16
        y = self.rect.y + 36
        # status
        color = UI_ACCENT if m.status in ("运行中", "完成", "燃烧中") else UI_TEXT_DIM
        assets.text(surf, m.status, (self.rect.right - 16, y), 13, color, align="right")
        # energy bar
        if d.role in ("recipe", "storage"):
            ratio = m.buffer / m.capacity if m.capacity else 0
            bar = pygame.Rect(x, y + 18, 150, 8)
            pygame.draw.rect(surf, UI_DARK, bar)
            pygame.draw.rect(surf, (110, 200, 140), (bar.x, bar.y, int(bar.w * max(0.0, min(1.0, ratio))), bar.h))
            assets.text(surf, f"{int(m.buffer)}/{int(m.capacity)} EU", (x, y + 28), 11, UI_TEXT_DIM)
        if d.role == "generator" or d.role == "boiler":
            assets.text(surf, f"蒸汽 {int(m.steam)}/{int(m.steam_capacity)} mB", (x, y + 46), 11, UI_TEXT_DIM)
        if m.recipe is not None:
            r = m.recipe
            eu, ticks = m.effective_recipe(r)
            assets.text(surf, f"配方：{r.id}", (x + 190, y + 18), 11, UI_TEXT_DIM)
            assets.text(surf, f"{eu:g} EU/t × {ticks} t（{m.tier.id}）", (x + 190, y + 34), 11, UI_TEXT_DIM)
            p = m.progress / ticks if ticks else 0
            assets.text(surf, f"进度 {int(p * 100)}%", (x + 190, y + 50), 11, UI_TEXT_DIM)


class HelpWindow(Window):
    def __init__(self, app):
        super().__init__(app, 560, 420)
        self.title = "帮助 / 按键"

    def draw_extra(self, surf, assets) -> None:
        lines = [
            "回合制：移动/挖一下/放一块/合成一次/等待 各消耗 1 回合",
            "WASD 或方向键 移动   小键盘 7/9/1/3 斜走   空格 等待",
            "左键 挖一下（草1 石/木2 矿3）    右键 交互/放置    R 旋转",
            "E 背包    1-9 快捷栏    Q 丢弃    Z 缩放    F1 帮助",
            "F5 存档    F9 读档    Esc 暂停    左键点顶部 DEBUG 按钮",
            "",
            "右上角显示鼠标所指地块/机器/线缆的信息。",
            "DEBUG 面板：物品生成、地块放置、机器生成、运行日志。",
            "",
            "目标：挖矿 → 石炉/工作台 → 蒸汽锅炉+涡轮发电",
            "→ LV 研磨机/电炉 → 青铜/钢 → LV 机器 → 铝 → MV 机器。",
            "机器需要电缆供电，线缆有压降，过压熔断/爆炸，断电会复位。",
        ]
        for i, line in enumerate(lines):
            assets.text(surf, line, (self.rect.x + 18, self.rect.y + 34 + i * 22), 13,
                        UI_TEXT if i < 4 else UI_TEXT_DIM)


class PauseWindow(Window):
    def __init__(self, app):
        super().__init__(app, 320, 240)
        self.title = "暂停"

    def draw_extra(self, surf, assets) -> None:
        items = ["继续（Esc）", "F5 保存", "F9 读取", "F1 帮助"]
        for i, t in enumerate(items):
            assets.text(surf, t, (self.rect.centerx, self.rect.y + 60 + i * 34), 15, UI_TEXT, align="center")


class DebugWindow(Window):
    """Debug console: spawn items, place tiles, spawn machines, read the log."""

    TABS = ("物品", "地块", "机器", "日志", "错误", "素材")

    def __init__(self, app):
        super().__init__(app, 720, 460)
        self.title = "调试面板 v0.2"
        self.tab = 0
        self.tab_rects: list[pygame.Rect] = []
        self.cells: list[pygame.Rect] = []
        self.cell_ids: list[str] = []
        self.hovered: str | None = None
        self.hover_rect: pygame.Rect | None = None
        self.reports: list[dict] = []
        self.report_view = ""
        self.slice_rows: list[str] = []
        self._layout()

    # ----------------------------------------------------------- layout
    def _layout(self) -> None:
        r = self.rect
        self.tab_rects = [pygame.Rect(r.x + 14 + i * 100, r.y + 32, 92, 26)
                          for i in range(len(self.TABS))]
        self.cells, self.cell_ids = [], []
        entries = self.entries()
        cols = 14 if self.tab == 0 else 10
        cell = 46
        x0, y0 = r.x + 14, r.y + 70
        for i, entry in enumerate(entries):
            cx = x0 + (i % cols) * cell
            cy = y0 + (i // cols) * cell
            self.cells.append(pygame.Rect(cx, cy, cell - 4, cell - 4))
            self.cell_ids.append(entry)

    def entries(self) -> list[str]:
        app = self.app
        if self.tab == 0:
            return sorted(app.reg.items)
        if self.tab == 1:
            return sorted(app.reg.tiles)
        if self.tab == 2:
            return sorted(app.reg.machines)
        if self.tab == 4:
            self.reports = debug_logs.list_reports(10)
            return [r["path"] for r in self.reports]
        if self.tab == 5:
            return self.sprite_rows()[:40]
        return []

    # ---------------------------------------------------------- drawing
    def draw(self, surf, assets) -> None:
        super().draw(surf, assets)
        r = self.rect
        for i, (label, rect) in enumerate(zip(self.TABS, self.tab_rects)):
            chosen = i == self.tab
            pygame.draw.rect(surf, UI_ACCENT if chosen else UI_DARK, rect, 0)
            pygame.draw.rect(surf, UI_BORDER, rect, 1)
            assets.text(surf, label, (rect.centerx, rect.y + 5), 13,
                        (20, 20, 24) if chosen else UI_TEXT, align="center")
        if self.tab == 3:
            self.draw_logs(surf, assets)
            return
        if self.tab == 4:
            self.draw_reports(surf, assets)
            return
        if self.tab == 5:
            self.draw_sprites(surf, assets)
            return
        for rect, entry in zip(self.cells, self.cell_ids):
            hover = rect.collidepoint(pygame.mouse.get_pos())
            if hover:
                pygame.draw.rect(surf, UI_ACCENT, rect, 1)
            self.draw_entry(surf, assets, rect, entry)
        # footer
        if self.tab == 0:
            hint = "左键：获得 64 个"
        elif self.tab == 1:
            hint = "左键：选中地块，然后在地面左键放置"
        elif self.tab == 2:
            hint = "左键：获得 1 台机器（右键放置）"
        else:
            hint = ""
        if hint:
            assets.text(surf, hint, (r.x + 16, r.bottom - 24), 12, UI_TEXT_DIM)
        if self.tab == 5:
            hint = "素材来源（F10 重载 / F11 标注切片号）；custom/ 下同名文件优先"
            assets.text(surf, hint, (r.x + 16, r.bottom - 24), 12, UI_TEXT_DIM)
            return
        if self.hovered:
            item = self.app.reg.items.get(self.hovered) if self.tab == 0 else None
            name = item.zh if item else self.hovered
            assets.text(surf, name, (r.right - 16, r.bottom - 24), 13, UI_ACCENT, align="right")

    def draw_entry(self, surf, assets, rect, entry) -> None:
        app = self.app
        if self.tab == 0:
            item = app.reg.items.get(entry)
            if item is not None:
                surf.blit(assets.scaled(item.icon, (32, 32)),
                          (rect.x + (rect.w - 32) // 2, rect.y + (rect.h - 32) // 2))
            if rect.collidepoint(pygame.mouse.get_pos()):
                self.hovered = entry
                self.hover_rect = rect
        elif self.tab == 1:
            t = app.reg.tiles[entry]
            if t.sprite:
                surf.blit(assets.scaled(t.sprite, (32, 32)),
                          (rect.x + (rect.w - 32) // 2, rect.y + 2))
            assets.text(surf, t.zh[:4], (rect.centerx, rect.bottom - 12), 10, UI_TEXT,
                        align="center")
        elif self.tab == 2:
            m = app.reg.machines[entry]
            surf.blit(assets.image(f"machines/{entry}_0.png"), rect.topleft)
            assets.text(surf, m.zh[:4], (rect.centerx, rect.bottom - 12), 10, UI_TEXT,
                        align="center")

    def draw_logs(self, surf, assets) -> None:
        world = self.app.world
        logs = list(world.logs)[-16:]
        if not logs:
            assets.text(surf, "（还没有日志）", (self.rect.x + 18, self.rect.y + 74), 12, UI_TEXT_DIM)
            return
        for i, (turn, msg) in enumerate(logs):
            color = UI_ACCENT if "爆炸" in msg or "断电" in msg else UI_TEXT
            assets.text(surf, f"T{turn:<4} {msg}", (self.rect.x + 18, self.rect.y + 70 + i * 21),
                        12, color)

    # -- tab 4: crash reports ------------------------------------------
    def draw_reports(self, surf, assets) -> None:
        r = self.rect
        entries = self.entries()
        if not entries:
            assets.text(surf, "还没有崩溃报告，很好！", (r.x + 18, r.y + 74), 13, UI_TEXT)
            assets.text(surf, "报告目录：" + str(debug_logs.ensure_dir()),
                        (r.x + 18, r.y + 98), 11, UI_TEXT_DIM)
            return
        for i, rec in enumerate(self.reports[:8]):
            y = r.y + 70 + i * 44
            chosen = rec["path"] == self.report_view
            box = pygame.Rect(r.x + 14, y, r.w - 28, 40)
            if chosen:
                pygame.draw.rect(surf, UI_DARK, box, 0)
            pygame.draw.rect(surf, UI_ACCENT if chosen else UI_BORDER, box, 1)
            assets.text(surf, rec["time"] + "  " + rec["error"][:60], (box.x + 8, box.y + 6),
                        12, UI_ACCENT if chosen else UI_TEXT)
            assets.text(surf, os.path.basename(rec["path"]) + f"  {rec['size']} B",
                        (box.x + 8, box.y + 22), 11, UI_TEXT_DIM)
        if self.report_view:
            tail = debug_logs.read_report(self.report_view, tail=6)
            for i, line in enumerate(tail):
                assets.text(surf, line[:96], (r.x + 18, r.bottom - 120 + i * 16), 11, UI_TEXT_DIM)

    # -- tab 5: where every sprite comes from ---------------------------
    def sprite_rows(self) -> list[str]:
        rows = []
        app = self.app
        for tid in sorted(app.reg.tiles):
            t = app.reg.tiles[tid]
            if t.sprite:
                rows.append("tile:" + tid)
        for iid in sorted(app.reg.items)[:24]:
            rows.append("item:" + iid)
        return rows

    def draw_sprites(self, surf, assets) -> None:
        r = self.rect
        app = self.app
        rows = self.cell_ids or self.sprite_rows()[:40]
        for i, key in enumerate(rows[:24]):
            col, row = i % 3, i // 3
            x, y = r.x + 16 + col * 234, r.y + 66 + row * 42
            kind, _, name = key.partition(":")
            if kind == "tile":
                t = app.reg.tiles.get(name)
                if t is None or not t.sprite:
                    continue
                rel = t.sprite
                label = t.zh
            else:
                item = app.reg.items.get(name)
                if item is None:
                    continue
                rel = item.icon
                label = item.zh
            surf.blit(assets.scaled(rel, (32, 32)), (x, y))
            src = assets.resolve(rel)
            where = "custom" if src is not None and "custom" in str(src) else "生成"
            assets.text(surf, f"{label} [{where}]", (x + 38, y + 1), 11, UI_TEXT)
            slip = self.slice_of(rel)
            short = rel.replace("tiles/", "").replace("items/", "").replace(".png", "")
            assets.text(surf, f"{self.clip(short, 22)} {slip}",
                        (x + 38, y + 17), 10, UI_TEXT_DIM)

    def clip(self, text: str, limit: int) -> str:
        """Shorten a label so it cannot bleed into the next column."""
        text = str(text)
        return text if len(text) <= limit else text[: limit - 1] + "…"

    def slice_of(self, rel: str) -> str:
        """Best-effort slice number from assets/raw/sprite-map.json."""
        try:
            entry = self.app.reg.sprite_map().get("entries", {}).get(rel)
        except Exception:
            entry = None
        if not entry:
            return ""
        if "slice" in entry:
            return "#" + str(entry["slice"])
        if "slices" in entry:
            parts = [str(s) for s in entry["slices"]]
            if len(parts) > 1:  # a pile of 4 slices: show the first + a count
                return "#" + parts[0] + "+" + str(len(parts) - 1)
            return "#" + parts[0]
        base = entry.get("base") or {}
        return "#" + str(base.get("slice", "?")) if base else ""

    # ------------------------------------------------------ interaction
    def on_click(self, pos, button: int) -> bool:
        for i, rect in enumerate(self.tab_rects):
            if rect.collidepoint(pos):
                self.tab = i
                self.hovered = None
                self._layout()
                return True
        if button != 1:
            return self.rect.collidepoint(pos)
        for rect, entry in zip(self.cells, self.cell_ids):
            if rect.collidepoint(pos):
                self.activate(entry)
                return True
        return self.rect.collidepoint(pos)

    def activate(self, entry: str) -> None:
        app = self.app
        if self.tab == 4:
            self.report_view = entry
            rec = next((r for r in self.reports if r["path"] == entry), None)
            app.toast("报告：" + os.path.basename(entry))
            app.world.log("查看崩溃报告 " + (rec["error"] if rec else os.path.basename(entry)))
            debug_logs.open_in_explorer(entry)
            return
        if self.tab == 5:
            return
        if self.tab == 0:
            item = app.reg.items.get(entry)
            if item is None:
                return
            left = app.player.inv.add(entry, 64)
            app.world.log(f"调试生成 {item.zh}×{64 - left}")
            app.toast(f"生成 {item.zh}×{64 - left}")
        elif self.tab == 1:
            app.debug_place = entry
            app.toast(f"点击地面放置 {app.reg.tiles[entry].zh}")
            app.world.log(f"调试选择地块 {app.reg.tiles[entry].zh}")
            app.close_window()
        elif self.tab == 2:
            machine = app.reg.machines.get(entry)
            if machine is None:
                return
            left = app.player.inv.add(entry, 1)
            app.world.log(f"调试生成机器 {machine.zh}")
            app.toast(f"生成机器 {machine.zh}")

    def update(self, dt) -> None:
        pass