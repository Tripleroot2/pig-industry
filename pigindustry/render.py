"""World + HUD renderer (world layer 640x360 upscaled 2x; UI native 1280x720)."""
from __future__ import annotations

import math

import pygame

from . import info
from .assets import Assets, draw_panel, draw_slot
from .config import (HOTBAR_SLOTS, SLOT, TILE, UI_ACCENT, UI_DARK, UI_TEXT, UI_TEXT_DIM,
                     WINDOW_H, WINDOW_W, WORLD_VIEW_H, WORLD_VIEW_W)


class Renderer:
    def __init__(self, app: "App", assets: Assets):
        self.app = app
        self.assets = assets
        self.reg = app.reg

    # ----------------------------------------------------------- world
    def world_surface_size(self) -> tuple[int, int]:
        return (WORLD_VIEW_W, WORLD_VIEW_H) if self.app.zoom >= 2 else (WINDOW_W, WINDOW_H)

    def draw(self, screen: pygame.Surface) -> None:
        app = self.app
        wsize = self.world_surface_size()
        ws = pygame.Surface(wsize)
        ws.fill((18, 20, 16))
        self.draw_world(ws, wsize)
        if wsize != (WINDOW_W, WINDOW_H):
            ws = pygame.transform.scale(ws, (WINDOW_W, WINDOW_H))
        screen.blit(ws, (0, 0))
        self.draw_hud(screen)
        if app.window is not None:
            app.window.draw(screen, self.assets)
        self.draw_tooltip(screen)
        if getattr(app, "show_slices", False):
            self.draw_slice_marks(screen, wsize)
        self.draw_cursor(screen)

    # -- F11 overlay: which Kenney cell each visible sprite came from ------
    def draw_slice_marks(self, screen: pygame.Surface, wsize) -> None:
        app = self.app
        world = app.world
        camx, camy = self.camera(wsize)
        scale = WINDOW_W / float(wsize[0])
        px, py = app.player.tile_pos()
        for ty in range(py - 4, py + 5):
            for tx in range(px - 6, px + 7):
                if not world.inside(tx, ty):
                    continue
                t = world.tile_def(tx, ty)
                rel = t.sprite
                if not rel and t.cable:
                    rel = f"tiles/{t.id}_15.png"
                if not rel:
                    continue
                text = self.slice_label(rel)
                if not text:
                    continue
                x = int((tx * TILE - camx) * scale)
                y = int((ty * TILE - camy) * scale)
                self.assets.text(screen, text, (x + 2, y + 2), 10, (255, 240, 160))

    def slice_label(self, rel: str) -> str:
        try:
            entry = self.reg.sprite_map().get("entries", {}).get(rel)
        except Exception:
            entry = None
        if entry is None:
            return ""
        if "slice" in entry:
            return "#" + str(entry["slice"])
        base = entry.get("base") or {}
        if "slice" in base:
            return "#" + str(base["slice"])
        if "slices" in entry:
            return "#" + str(entry["slices"][0])
        return ""

    def camera(self, wsize) -> tuple[float, float]:
        app = self.app
        px, py = app.player.x, app.player.y
        cx = px - wsize[0] / 2
        cy = py - wsize[1] / 2
        return cx, cy

    def draw_world(self, surf: pygame.Surface, wsize) -> None:
        app = self.app
        world = app.world
        camx, camy = self.camera(wsize)
        left = int(camx // TILE) - 1
        top = int(camy // TILE) - 1
        cols = wsize[0] // TILE + 3
        rows = wsize[1] // TILE + 3
        assets = self.assets

        for ty in range(top, top + rows):
            for tx in range(left, left + cols):
                if not world.inside(tx, ty):
                    continue
                t = world.tile_def(tx, ty)
                sx = int(tx * TILE - camx)
                sy = int(ty * TILE - camy)
                if t.cable:
                    self.draw_cable(surf, tx, ty, sx, sy, t)
                    continue
                if t.sprite:
                    surf.blit(assets.image(t.sprite), (sx, sy))
                else:
                    pygame.draw.rect(surf, (60, 60, 64), (sx, sy, TILE, TILE))

        # machines
        for (mx, my), m in world.machines.items():
            sx = int(mx * TILE - camx)
            sy = int(my * TILE - camy)
            frame = 1 if (m.active and (world.tick_count // 6) % 2 == 0) else 0
            surf.blit(assets.image(f"machines/{m.mid}_{frame}.png"), (sx, sy))
            self.draw_facing(surf, m, sx, sy)

        # drops
        for d in world.drops:
            sx = int(d.x * TILE - camx)
            sy = int(d.y * TILE - camy + math.sin((world.tick_count + d.age) / 8.0) * 2)
            pygame.draw.ellipse(surf, (0, 0, 0, 70), (sx + 6, sy + 24, 20, 7))
            surf.blit(assets.scaled(self.reg.icon_for(d.item), (20, 20)), (sx + 6, sy + 6))

        # explosions
        for ex, ey, ttl in world.explosions:
            r = int((40 - ttl) * 0.9) + 4
            sx = int(ex * TILE - camx + TILE // 2)
            sy = int(ey * TILE - camy + TILE // 2)
            pygame.draw.circle(surf, (240, 160, 60), (sx, sy), r, 2)
            pygame.draw.circle(surf, (250, 240, 200), (sx, sy), max(2, r // 2), 1)

        # placement ghost
        if app.ghost is not None:
            gx, gy = app.ghost
            sx = int(gx * TILE - camx)
            sy = int(gy * TILE - camy)
            sprite = app.ghost_sprite
            if sprite:
                img = assets.image(sprite).copy()
                img.set_alpha(140)
                surf.blit(img, (sx, sy))
            col = (120, 220, 130) if app.ghost_ok else (230, 90, 80)
            pygame.draw.rect(surf, col, (sx, sy, TILE, TILE), 1)

        # mining progress (one hit per turn)
        if app.mining_target and app.mine_progress > 0:
            tx, ty = app.mining_target
            sx = int(tx * TILE - camx)
            sy = int(ty * TILE - camy)
            p = min(1.0, app.mine_progress)
            pygame.draw.rect(surf, (30, 30, 30), (sx, sy, TILE, TILE), 1)
            pygame.draw.rect(surf, (240, 230, 190), (sx + 2, sy + TILE - 4, int((TILE - 4) * p), 3))

        # player
        px = int(app.player.x - camx)
        py = int(app.player.y - camy)
        pygame.draw.ellipse(surf, (0, 0, 0, 80), (px - 12, py + 11, 24, 8))
        pig = assets.image("player/pig.png")
        if app.player.facing < 0:
            pig = pygame.transform.flip(pig, True, False)
        bob = int(math.sin(app.player.step_anim * math.pi * 2) * 2) if app.player.step_anim > 0 else 0
        surf.blit(pig, (px - 16, py - 16 + bob))

        # machine status dots (buffer level)
        for (mx, my), m in world.machines.items():
            if m.role != "recipe":
                continue
            ratio = m.buffer / m.capacity if m.capacity else 0
            sx = int(mx * TILE - camx + 3)
            sy = int(my * TILE - camy + 3)
            pygame.draw.rect(surf, (20, 22, 26), (sx, sy, 10, 4))
            pygame.draw.rect(surf, (120, 210, 130), (sx, sy, int(10 * ratio), 4))

    def draw_cable(self, surf, tx, ty, sx, sy, t) -> None:
        """Blit a prebuilt 16-mask cable sprite; fall back to the flat tile."""
        mask = info.cable_mask(self.app.world, tx, ty)
        rel = f"tiles/{t.id}_{mask:02d}.png"
        try:
            surf.blit(self.assets.image(rel), (sx, sy))
        except Exception:
            if t.sprite:
                surf.blit(self.assets.image(t.sprite), (sx, sy))
            else:
                pygame.draw.rect(surf, (60, 60, 64), (sx, sy, TILE, TILE))

    def draw_facing(self, surf, m, sx, sy) -> None:
        d = ((0, -1), (1, 0), (0, 1), (-1, 0))[m.facing % 4]
        x = sx + TILE // 2 + d[0] * 14
        y = sy + TILE // 2 + d[1] * 14
        pygame.draw.rect(surf, m.tier.color, (x - 3, y - 3, 6, 6))
        pygame.draw.rect(surf, (25, 25, 28), (x - 3, y - 3, 6, 6), 1)

    # ------------------------------------------------------------- hud
    def draw_hud(self, screen: pygame.Surface) -> None:
        app = self.app
        assets = self.assets
        # hotbar
        n = HOTBAR_SLOTS
        total = n * SLOT
        x0 = (WINDOW_W - total) // 2
        y0 = WINDOW_H - SLOT - 10
        for i in range(n):
            rect = pygame.Rect(x0 + i * SLOT, y0, SLOT - 2, SLOT - 2)
            draw_slot(assets, screen, rect, selected=(i == app.player.hotbar))
            stack = app.player.inv.slots[36 + i]
            if stack is not None:
                icon = self.reg.icon_for(stack.id)
                screen.blit(assets.scaled(icon, (32, 32)), (rect.x + 2, rect.y + 2))
                if stack.count > 1:
                    assets.text(screen, str(stack.count), (rect.right - 3, rect.bottom - 15), 12,
                                UI_TEXT, align="right", shadow=True)

        # objective
        goal = app.current_goal()
        draw_panel(assets, screen, pygame.Rect(10, 10, 430, 58))
        assets.text(screen, "目标：" + goal, (20, 16), 14, UI_ACCENT)
        assets.text(screen, f"电压 {app.voltage_summary()}", (20, 38), 12, UI_TEXT_DIM)

        self.draw_debug_button(screen)
        self.draw_turn_info(screen)
        self.draw_hover_panel(screen)

        # toasts
        for i, (msg, ttl) in enumerate(app.world.toasts):
            alpha = min(1.0, ttl / 40.0)
            assets.text(screen, msg, (20, WINDOW_H - 140 - i * 20), 13,
                        (255, int(180 + 60 * alpha), int(120 + 60 * alpha)))

        if app.hint:
            assets.text(screen, app.hint, (WINDOW_W // 2, WINDOW_H - 68), 14, UI_TEXT, align="center")
        if app.paused:
            overlay = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 120))
            screen.blit(overlay, (0, 0))

    def draw_turn_info(self, screen: pygame.Surface) -> None:
        app = self.app
        world = app.world
        text = (f"{app.clock.get_fps():4.0f} FPS  回合 {world.turn_count}  tick {world.tick_count}"
                f"  ({app.player.tile_pos()[0]},{app.player.tile_pos()[1]})  zoom {app.zoom}x")
        self.assets.text(screen, text, (10, WINDOW_H - 24), 12, UI_TEXT_DIM)

    def draw_debug_button(self, screen: pygame.Surface) -> None:
        app = self.app
        rect = pygame.Rect(WINDOW_W // 2 - 52, 10, 104, 28)
        app.debug_rect = rect
        draw_panel(self.assets, screen, rect, (28, 31, 38, 240))
        color = UI_ACCENT if app.window is not None and app.window.__class__.__name__ == "DebugWindow" else UI_TEXT
        self.assets.text(screen, "DEBUG", (rect.centerx, rect.y + 6), 14, color,
                         bold=True, align="center")

    def draw_hover_panel(self, screen: pygame.Surface) -> None:
        app = self.app
        if app.window is not None or app.paused:
            return
        tx, ty = app.mouse_tile()
        lines = info.describe_tile(self.reg, app.world, app.player, tx, ty)
        if not lines:
            return
        w = 330
        h = 14 + len(lines) * 18
        rect = pygame.Rect(WINDOW_W - w - 12, 10, w, h)
        draw_panel(self.assets, screen, rect, (24, 27, 34, 235))
        self.assets.text(screen, "地块信息", (rect.x + 10, rect.y + 6), 12, UI_ACCENT)
        for i, line in enumerate(lines):
            if i >= 9:
                break
            self.assets.text(screen, line, (rect.x + 10, rect.y + 24 + i * 18), 12, UI_TEXT)

    def draw_tooltip(self, screen: pygame.Surface) -> None:
        app = self.app
        stack = app.hover_stack()
        if stack is None:
            return
        item = self.reg.items.get(stack.id)
        mx, my = pygame.mouse.get_pos()
        lines = [f"{item.zh} ×{stack.count}"]
        if item.tool:
            lines.append("工具：" + item.tool)
        if item.place_machine:
            lines.append("放置机器")
        elif item.place_tile:
            lines.append("放置方块")
        w = max(self.assets.text_width(l, 13) for l in lines) + 16
        h = 8 + len(lines) * 18
        x = min(mx + 14, WINDOW_W - w - 4)
        y = min(my + 14, WINDOW_H - h - 4)
        draw_panel(self.assets, screen, pygame.Rect(x, y, w, h))
        for i, l in enumerate(lines):
            self.assets.text(screen, l, (x + 8, y + 6 + i * 18), 13, UI_TEXT)

    def draw_cursor(self, screen: pygame.Surface) -> None:
        app = self.app
        if app.cursor is None:
            return
        mx, my = pygame.mouse.get_pos()
        icon = self.reg.icon_for(app.cursor.id)
        screen.blit(self.assets.scaled(icon, (32, 32)), (mx - 16, my - 16))
        if app.cursor.count > 1:
            self.assets.text(screen, str(app.cursor.count), (mx + 14, my - 2), 12, UI_TEXT,
                             shadow=True)