"""游戏主画面：可拖动的大地图 + 开关 + 21 点 + 右上角日志。"""

from __future__ import annotations

import random
import time

import arcade

from zhugongye import tiles
from zhugongye.blackjack import Blackjack
from zhugongye.camera import DragCamera
from zhugongye.config import Settings
from zhugongye.log import DEBUG, Log
from zhugongye.ui import TextCache
from zhugongye.world import (
    BUTTON_HIT_CELL,
    BUTTON_HIT_LABEL,
    BUTTON_STAND_CELL,
    BUTTON_STAND_LABEL,
    PLAYER_CELL,
    ROOM_H,
    ROOM_W,
    SWITCH_CELL,
    build_decor,
)

WALL_THICK = 1
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
SCREEN_TITLE = "猪工业"
RESTART_DELAY = 1.0

COLOUR_BG = (14, 12, 18)
COLOUR_TEXT = (232, 226, 214)
COLOUR_DIM = (140, 134, 150)
COLOUR_ACCENT = (232, 202, 124)
COLOUR_PANEL = (22, 19, 28, 230)
#: 画在米白素材上的深色字。
COLOUR_ON_LIGHT = (32, 26, 40)


class MyGameView(arcade.View):
    """游戏主画面。"""

    #: 由菜单注入的设置。
    settings: Settings | None = None

    def __init__(self):
        super().__init__()
        self.rng = random.Random(20261208)
        self.settings = self.settings or Settings.load()
        self.log = Log(show_debug=self.settings.show_debug)
        self.text = TextCache()
        #: 最近一次鼠标位置。
        self.mouse = (0.0, 0.0)

        cell = tiles.CELL
        self.map_w = ROOM_W + WALL_THICK * 2
        self.map_h = ROOM_H + WALL_THICK * 2
        self.world_px = (self.map_w * cell, self.map_h * cell)

        self.tiles = self._build_tiles()
        self.decor = build_decor(self.rng)

        self.player = list(PLAYER_CELL)
        self.switch_on = False
        self.game = None
        self.table_open = False
        self._restart_timer = 0.0

        # 输入状态：按住的键、待定的方向（用于斜向判定）、连发计时。
        #: 正在按着的方向键 -> 方向向量。
        self._held = {}
        #: (方向, 截止时刻)：等一会儿看有没有第二个方向键凑成斜向。
        self._pending = None
        #: 下次连发行动的时刻；None 表示没在连发。
        self._repeat_at = None

        self.cam = DragCamera(*self.world_px)
        self.cam.on_resize()
        px, py = self.cell_to_world(*PLAYER_CELL)
        self.cam.center_on(px + cell / 2, py + cell / 2)

        self.log.debug("场景载入：房间 %dx%d 格" % (ROOM_W, ROOM_H))
        self.log.add("方向键移动，左键拖动地图，Esc 打开菜单。")

    # ---------------------------------------------------------- 资源
    def _build_tiles(self):
        try:
            tset = tiles.TileSet(fallback=False)
            self.log.debug("素材正常，墙体九宫格 9 种")
            return tset
        except Exception as exc:  # noqa: BLE001 - 兜底优先
            self.log.add("素材载入失败，已用亮紫兜底：%s" % exc)
            return tiles.TileSet(fallback=True)

    # ---------------------------------------------------------- 坐标
    def cell_to_world(self, cx, cy):
        cell = tiles.CELL
        return (cx * cell, (self.map_h - 1 - cy) * cell)

    def is_wall(self, cx, cy):
        return not (
            WALL_THICK <= cx < WALL_THICK + ROOM_W
            and WALL_THICK <= cy < WALL_THICK + ROOM_H
        )

    def ui_scale(self):
        win_w, win_h = arcade.get_window().size
        s = min(win_w / SCREEN_WIDTH, win_h / SCREEN_HEIGHT)
        return max(0.75, min(1.35, s))

    # ---------------------------------------------------------- 输入
    def now(self) -> float:
        """当前时刻（秒）。抽出来是为了测试时能塞假时钟。"""
        return time.perf_counter()

    def on_key_press(self, symbol, modifiers):
        s = self.settings
        if symbol == s.key_for("menu"):
            self.open_menu()
            return
        if symbol == s.key_for("toggle_debug"):
            self.log.show_debug = not self.log.show_debug
            s.show_debug = self.log.show_debug
            s.save()
            return
        if symbol == s.key_for("fullscreen"):
            self.window.set_fullscreen(not self.window.fullscreen)
            return
        if symbol == arcade.key.F11:
            self.window.maximize()
            return
        if symbol == arcade.key.F12:
            self.window.minimize()
            return
        delta = None
        if symbol == s.key_for("up"):
            delta = (0, -1)
        elif symbol == s.key_for("down"):
            delta = (0, 1)
        elif symbol == s.key_for("left"):
            delta = (-1, 0)
        elif symbol == s.key_for("right"):
            delta = (1, 0)
        if delta is not None:
            self._direction_pressed(symbol, delta)

    def on_key_release(self, symbol, modifiers):
        self._held.pop(symbol, None)
        if not self._held:
            self._repeat_at = None

    # ---------------------------------------------------------- 方向输入
    def _direction_pressed(self, symbol, delta):
        """方向键按下。

        只看单个键立即走会没法斜向移动，所以先压一会儿：等到宽容时间过期
        还没等到第二个键，才算单方向。第二个键在宽容时间内按到、且两个方向
        垂直，就合并成斜向，只走一格（消耗 1 回合）。
        """
        if symbol in self._held:
            # 系统重复触发，节奏交给我们自己的连发计时管。
            return
        self._held[symbol] = delta
        now = self.now()

        if self._pending is not None:
            other, deadline = self._pending
            perpendicular = (other[0] == 0) != (delta[0] == 0)
            if now <= deadline and perpendicular:
                merged = (other[0] + delta[0], other[1] + delta[1])
                self._pending = None
                self._go(merged)
                self._repeat_at = now + self.settings.repeat_delay_ms / 1000.0
                return
            # 凑不成斜向，把之前压着的那个方向先兑现。
            self._pending = None
            self._go(other)

        self._pending = (delta, now + self.settings.diagonal_ms / 1000.0)
        self._repeat_at = None

    def _go(self, delta):
        """走一格（或攻击），然后让镜头跟上。"""
        self.try_move(delta[0], delta[1])
        self.follow_player()

    def _held_delta(self):
        """当前按住的方向合并后的方向向量。"""
        if not self._held:
            return None
        dx = sum(d[0] for d in self._held.values())
        dy = sum(d[1] for d in self._held.values())
        if dx == 0 and dy == 0:
            return None
        return (max(-1, min(1, dx)), max(-1, min(1, dy)))

    def _update_input(self):
        """推进斜向判定与连发。不消耗回合的东西不进这里。"""
        now = self.now()
        if self._pending is not None:
            delta, deadline = self._pending
            if now >= deadline:
                self._pending = None
                self._go(delta)
                self._repeat_at = now + self.settings.repeat_delay_ms / 1000.0
                return

        if self._repeat_at is None:
            return
        if now < self._repeat_at:
            return
        delta = self._held_delta()
        if delta is None:
            self._repeat_at = None
            return
        self._go(delta)
        # 用当前时刻推下次，而不是累加，掉帧时不会连发好几步。
        self._repeat_at = now + self.settings.repeat_interval_ms / 1000.0

    def open_menu(self):
        from zhugongye.menu import MainMenuView
        self.window.show_view(MainMenuView(self.settings, resume=self))

    def follow_player(self):
        px, py = self.cell_to_world(*self.player)
        half = tiles.CELL / 2
        self.cam.center_on(px + half, py + half)

    def try_move(self, dx, dy):
        tx, ty = self.player[0] + dx, self.player[1] + dy
        if self.is_wall(tx, ty):
            self.log.add("撞到墙了。")
            return
        self.player = [tx, ty]
        if tuple(self.player) == SWITCH_CELL:
            self.trigger_switch()

    def trigger_switch(self):
        self.switch_on = not self.switch_on
        self.log.debug("触发开关：21 点开始")
        if self.switch_on:
            self.start_blackjack()
        else:
            self.log.add("开关关闭。")
            self.table_open = False

    def start_blackjack(self):
        self.game = Blackjack(random.Random(self.rng.random()))
        self.game.start()
        self.table_open = True
        self._restart_timer = 0.0
        self.log.debug(
            "发牌：你 %d 点，庄家明牌 %d 点"
            % (self.game.player_total, self.game.dealer_total))

    # ---------------------------------------------------------- 更新
    def on_update(self, delta_time):
        # 输入计时先跑，且不能因为牌局逻辑提前 return 而被跳过。
        self._update_input()

        if not (self.table_open and self.game and self.game.finished):
            return
        self._restart_timer += delta_time
        if self._restart_timer >= RESTART_DELAY:
            self.log.debug("隔 %.0f 秒，自动开新一局" % RESTART_DELAY)
            was_on = self.switch_on
            self.start_blackjack()
            self.switch_on = was_on

    # ---------------------------------------------------------- 鼠标
    def on_mouse_motion(self, x, y, dx, dy):
        self.mouse = (x, y)

    def on_mouse_press(self, x, y, button, modifiers):
        if button == arcade.MOUSE_BUTTON_LEFT:
            if self._clicked_button(x, y):
                return
            self.cam.start_drag(x, y)

    def on_mouse_drag(self, x, y, dx, dy, buttons, modifiers):
        if self.cam.dragging and (buttons & arcade.MOUSE_BUTTON_LEFT):
            self.cam.drag_to(x, y)

    def on_mouse_release(self, x, y, button, modifiers):
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.cam.stop_drag()

    def on_mouse_scroll(self, x, y, scroll_x, scroll_y):
        """滚轮缩放，以鼠标位置为锚点。缩放不消耗回合。"""
        steps = scroll_y or scroll_x
        if steps:
            self.cam.zoom_by(steps, (x, y))

    def _clicked_button(self, x, y):
        p = self.cam.camera.unproject((x, y))
        wx, wy = p.x, p.y
        cx = int(wx // tiles.CELL)
        cy = self.map_h - 1 - int(wy // tiles.CELL)
        if (cx, cy) == (BUTTON_HIT_CELL[0] + WALL_THICK,
                        BUTTON_HIT_CELL[1] + WALL_THICK):
            self.press_hit()
            return True
        if (cx, cy) == (BUTTON_STAND_CELL[0] + WALL_THICK,
                        BUTTON_STAND_CELL[1] + WALL_THICK):
            self.press_stand()
            return True
        return False

    def press_hit(self):
        if not self.table_open or self.game is None or self.game.finished:
            self.log.add("现在没有牌局可以加牌。")
            return
        result = self.game.hit()
        self.log.add("加牌，现在 %d 点。" % self.game.player_total)
        if result:
            self.log.debug(result)

    def press_stand(self):
        if not self.table_open or self.game is None or self.game.finished:
            self.log.add("现在没有牌局可以停牌。")
            return
        result = self.game.stand()
        self.log.add("停牌。")
        self.log.debug(result)

    # ---------------------------------------------------------- 窗口
    def on_resize(self, width, height):
        self.cam.on_resize()

    # ---------------------------------------------------------- 绘制
    def on_draw(self):
        self.clear(color=COLOUR_BG)

        self.cam.use()
        self.draw_room()
        self.draw_props()
        self.draw_table()
        self.draw_player()
        self.draw_buttons()

        self.window.default_camera.use()
        self.draw_log()

    def _blit(self, tex, cx, cy):
        left, bottom = self.cell_to_world(cx, cy)
        arcade.draw_texture_rect(
            tex, arcade.LBWH(left, bottom, tiles.CELL, tiles.CELL))

    def draw_room(self):
        cell = tiles.CELL
        arcade.draw_lbwh_rectangle_filled(
            0, 0, self.world_px[0], self.world_px[1],
            self.tiles.floor_colour)
        for y in range(self.map_h):
            for x in range(self.map_w):
                if self.is_wall(x, y):
                    self._blit(self.tiles.wall(x, y, self.map_w, self.map_h),
                               x, y)
        occupied = {tuple(self.player)}
        if self.table_open and self.game is not None:
            occupied |= self._card_cells()
        for (rx, ry) in self.decor:
            if (rx, ry) in occupied:
                continue
            self._blit(self.tiles.deco, rx + WALL_THICK, ry + WALL_THICK)

    def draw_props(self):
        """开关：素材本身偏暗，加一圈高亮描边才看得出在哪。"""
        sx = SWITCH_CELL[0] + WALL_THICK
        sy = SWITCH_CELL[1] + WALL_THICK
        cell = tiles.CELL
        tex = self.tiles.switch_on if self.switch_on else self.tiles.switch_off

        left, bottom = self.cell_to_world(sx, sy)
        ring = COLOUR_ACCENT if self.switch_on else (96, 86, 120)
        arcade.draw_lbwh_rectangle_filled(
            left - 3, bottom - 3, cell + 6, cell + 6, ring)
        arcade.draw_lbwh_rectangle_filled(
            left, bottom, cell, cell, self.tiles.floor_colour)
        arcade.draw_texture_rect(tex, arcade.LBWH(left, bottom, cell, cell))

        self.text.label("开关", left + cell / 2, bottom - 12,
                        ring, 11, bold=True,
                        anchor_x="center", anchor_y="center")

    def draw_player(self):
        self._blit(self.tiles.player,
                   self.player[0] + WALL_THICK,
                   self.player[1] + WALL_THICK)

    def _table_origin(self):
        return (SWITCH_CELL[0] + WALL_THICK - 5,
                SWITCH_CELL[1] + WALL_THICK - 3)

    def _card_cells(self):
        cells = set()
        if self.game is None:
            return cells
        bx = SWITCH_CELL[0] - 5
        by = SWITCH_CELL[1] - 3
        for i in range(len(self.game.player)):
            cells.add((bx + i, by))
        for i in range(len(self.game.dealer)):
            cells.add((bx + i, by + 2))
        return cells

    def draw_table(self):
        if not self.table_open or self.game is None:
            return
        cell = tiles.CELL
        bx, by = self._table_origin()
        for i, (suit, rank) in enumerate(self.game.player):
            self._blit(self.tiles.cards[(suit, rank)], bx + i, by)
        done = self.game.finished
        for i, (suit, rank) in enumerate(self.game.dealer):
            if i > 0 and not done:
                left, bottom = self.cell_to_world(bx + i, by + 2)
                arcade.draw_lbwh_rectangle_filled(
                    left, bottom, cell, cell, (70, 56, 92))
                continue
            self._blit(self.tiles.cards[(suit, rank)], bx + i, by + 2)
        left, bottom = self.cell_to_world(bx, by - 1)
        self.text.label("你 %d 点" % self.game.player_total, left, bottom,
                        COLOUR_ACCENT, 14, bold=True)
        left, bottom = self.cell_to_world(bx, by + 4)
        shown = ("%d 点" % self.game.dealer_total) if done else "?"
        self.text.label("庄家 " + shown, left, bottom, COLOUR_DIM, 14, bold=True)
        if self.game.finished:
            left, bottom = self.cell_to_world(bx, by - 2)
            self.text.label(self.game.result, left, bottom, COLOUR_ACCENT, 13)

    def draw_buttons(self):
        """两个 760 按钮。

        760 号素材本身是米白底色，浅色字会糊成一片，所以文字用深色。
        """
        cell = tiles.CELL
        for (bx, by), label in (
            (BUTTON_HIT_CELL, BUTTON_HIT_LABEL),
            (BUTTON_STAND_CELL, BUTTON_STAND_LABEL),
        ):
            cx, cy = bx + WALL_THICK, by + WALL_THICK
            left, bottom = self.cell_to_world(cx, cy)
            arcade.draw_texture_rect(
                self.tiles.button, arcade.LBWH(left, bottom, cell, cell))
            self.text.label(label, left + cell / 2, bottom + cell / 2,
                            COLOUR_ON_LIGHT, 17, bold=True,
                            anchor_x="center", anchor_y="center")

    def draw_log(self):
        win_w, win_h = arcade.get_window().size
        s = self.ui_scale()
        w, h = 360 * s, 240 * s
        left, bottom = win_w - w - 16 * s, win_h - h - 16 * s
        arcade.draw_lbwh_rectangle_filled(left, bottom, w, h, COLOUR_PANEL)
        arcade.draw_lbwh_rectangle_outline(left, bottom, w, h, (60, 54, 74), 1)
        head = "日志" + ("（含 debug）" if self.log.show_debug else "")
        self.text.label(head, left + 10 * s, bottom + h - 24 * s,
                        COLOUR_ACCENT, 13 * s, bold=True)
        self.text.label("Esc 菜单 · F 全屏", left + 10 * s, bottom + 10 * s,
                        COLOUR_DIM, 11 * s)
        y = bottom + h - 46 * s
        for kind, text in reversed(self.log.visible()[-8:]):
            colour = (110, 120, 150) if kind == DEBUG else (150, 190, 150)
            prefix = "[dbg] " if kind == DEBUG else ""
            self.text.label(prefix + text, left + 10 * s, y, colour, 11 * s)
            y -= 22 * s
        pos = self.cam.camera.position
        self.text.label("视野 (%.0f, %.0f)" % (pos.x, pos.y),
                        16 * s, win_h - 28 * s, COLOUR_DIM, 12 * s)
