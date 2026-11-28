"""Immediate-mode inventory / machine GUIs (keyboard+mouse, no external UI lib)."""
from __future__ import annotations

from dataclasses import dataclass, field

import pygame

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
        icon = self.app.reg.items[stack.id].icon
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
            "WASD 移动    E 背包    1-9 快捷栏    滚轮 切换",
            "左键 采矿 / 打机器    右键 交互 / 放置     R 旋转机器",
            "Q 丢弃    Z 缩放    F1 帮助    F5 存档    F9 读档    Esc 暂停",
            "",
            "目标：挖矿 → 石炉/工作台 → 蒸汽锅炉+涡轮发电",
            "→ LV 研磨机/电炉 → 青铜/钢 → LV 机器 → 铝 → MV 机器。",
            "",
            "机器需要电缆供电：发电机每 tick 输出 1A；",
            "线缆每格有压降，电压超过线缆上限会熔断；",
            "机器收到高于自身等级的电会爆炸。",
            "机器能量不足会断电复位（进度清零，不吞原料）。",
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
