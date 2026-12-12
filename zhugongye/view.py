"""游戏主画面：可拖动的大地图 + 开关 + 21 点 + 右上角日志。"""

from __future__ import annotations

import random
import time

import arcade

from zhugongye import hotbar, tiles
from zhugongye.camera import DragCamera
from zhugongye.config import Settings
from zhugongye.inventory import Stack
from zhugongye.inventory import Inventory
from zhugongye.log import DEBUG, Log
from zhugongye.ui import TextCache
from zhugongye.entities import IronOre, Tree
from zhugongye.turns import TurnSystem
from zhugongye.world import (
    MIRROR_CELL,
    PLAYER_CELL,
    ROOM_H,
    ROOM_W,
    STAIR_DOWN_CELL,
    STAIR_UP_CELL,
    build_decor,
    grow,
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
        #: 背包。快捷栏 9 格常驻底部，背包面板按 I 打开。
        self.inventory = Inventory()
        self.bag_open = False

        self.player = list(PLAYER_CELL)

        #: 同步回合制：走一步/攻击一次 = 消耗一回合。
        self.turns = TurnSystem()
        #: 场景里的可交互物件。
        self.trees = []
        self.ores = []
        self._initial_spawn()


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
        self.log.debug("树 %d 棵，铁矿石 %d 个" % (len(self.trees), len(self.ores)))
        self.log.add("方向键移动、攻击，滚轮缩放，左键拖动地图，Esc 打开菜单。")

    # ---------------------------------------------------------- 物件
    def _occupied(self):
        """所有已被物件占住的格子。"""
        cells = {tuple(t.cell) for t in self.trees}
        cells |= {tuple(o.cell) for o in self.ores}
        return cells

    def _initial_spawn(self):
        """开局按上限长满。"""
        self.trees = grow(self.rng, Tree, [], set())
        for tree in self.trees:
            self.turns.register(tree)
        self.ores = grow(self.rng, IronOre, [], self._occupied())
        for ore in self.ores:
            self.turns.register(ore)

    def entity_at(self, cx, cy):
        """这一格上的可攻击物件。"""
        for item in self.trees + self.ores:
            if tuple(item.cell) == (cx, cy):
                return item
        return None

    def _replenish(self):
        """每回合补一次：数量掉到上限以下才长新的。"""
        for kind, bucket in ((Tree, self.trees), (IronOre, self.ores)):
            new = grow(self.rng, kind, bucket, self._occupied())
            for item in new:
                bucket.append(item)
                self.turns.register(item)
                self.log.debug("长出了新的%s" % item.NAME)

    def _remove(self, item):
        """物件被打空：移除并注销。"""
        for bucket in (self.trees, self.ores):
            if item in bucket:
                bucket.remove(item)
        self.turns.unregister(item)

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
        if symbol == arcade.key.I:
            self.toggle_bag()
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
        """走一格。走向物件所在格 = 原地攻击，人和物件不同格。"""
        tx, ty = self.player[0] + dx, self.player[1] + dy
        if self.is_wall(tx, ty):
            self.log.add("撞到墙了。")
            return

        target = self.entity_at(tx, ty)
        if target is not None:
            self.attack(target)
            return

        self.player = [tx, ty]
        self.turns.spend()
        self._replenish()

        if tuple(self.player) == MIRROR_CELL:
            self.enter_mirror()

    def attack(self, target):
        """攻击一次，消耗一回合。"""
        down = target.hit()
        self.turns.spend()
        if down:
            drop, count = target.drops()
            self._remove(target)
            leftover = self.inventory.add(drop, count)
            name = self.item_name(drop)
            if leftover:
                self.log.add("背包满了，%s 只装下 %d 个" % (name, count - leftover))
            else:
                self.log.add("打倒了%s，获得 %s x%d" % (target.NAME, name, count))
        else:
            self.log.add("攻击%s，还剩 %d 点耐久。" % (target.NAME, target.hp))
        self._replenish()

    def item_name(self, index):
        """素材编号 -> 物品名。"""
        names = {
            tiles.BRANCH: "树枝",
            tiles.IRON: "铁",
        }
        return names.get(index, "物品#%d" % index)

    def enter_mirror(self):
        """走到镜子：传送到 21 点小游戏界面。"""
        from zhugongye.minigame import MiniGameView
        self.log.debug("走进镜子，传送去 21 点")
        game = MiniGameView(settings=self.settings, back_view=self)
        self.window.show_view(game)



    # ---------------------------------------------------------- 更新
    def on_update(self, delta_time):
        # 输入计时每帧都要跑，不能被别的逻辑提前 return 跳过。
        self._update_input()

    # ---------------------------------------------------------- 鼠标
    def on_mouse_motion(self, x, y, dx, dy):
        self.mouse = (x, y)

    def on_mouse_press(self, x, y, button, modifiers):
        if button != arcade.MOUSE_BUTTON_LEFT:
            return
        # 先给背包/快捷栏，它们在最上层，不能穿透去拖地图。
        if self._click_inventory(x, y):
            return
        if self._clicked_button(x, y):
            return
        self.cam.start_drag(x, y)

    # ---------------------------------------------------------- 背包交互
    def _hotbar_layout(self):
        scale = self.ui_scale()
        (ox, oy), total_w, size, gap = hotbar.hotbar_origin(
            self.window.width, scale)
        return ox, oy, size, gap

    def _bag_layout(self):
        """背包面板的位置：屏幕中间偏上。"""
        scale = self.ui_scale()
        size = hotbar.SLOT_SIZE * scale * 0.9
        gap = hotbar.SLOT_GAP * scale
        cols = 9
        rows = 3
        panel_w = cols * size + (cols - 1) * gap
        panel_h = rows * size + (rows - 1) * gap
        ox = (self.window.width - panel_w) / 2.0
        # 格子从下往上排，所以起点要留出整个面板高度。
        oy = self.window.height / 2.0 - panel_h / 2.0 - 60
        return ox, oy, size, gap, cols, rows

    def _click_inventory(self, x, y):
        """点快捷栏或背包面板。返回是否消费了这次点击。"""
        ox, oy, size, gap = self._hotbar_layout()
        index = hotbar.hit_slot(x, y, 9, ox, oy, size, gap)
        if index is not None:
            self.inventory.click("hotbar", index)
            return True

        if self.bag_open:
            box, boy, bsize, bgap, cols, rows = self._bag_layout()
            index = hotbar.hit_slot(x, y, cols * rows, box, boy, bsize, bgap)
            if index is not None:
                self.inventory.click("bag", index)
                return True
            # 背包开着时，点面板外也把手上的东西收回。
            if self.inventory.held is not None:
                self.inventory.return_held()
                return True
        return False

    def toggle_bag(self):
        self.bag_open = not self.bag_open
        if not self.bag_open and self.inventory.held is not None:
            self.inventory.return_held()
        self.log.debug("背包：%s" % ("打开" if self.bag_open else "关闭"))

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



    # ---------------------------------------------------------- 窗口
    def on_resize(self, width, height):
        self.cam.on_resize()

    # ---------------------------------------------------------- 绘制
    def on_draw(self):
        self.clear(color=COLOUR_BG)

        self.cam.use()
        self.draw_room()
        self.draw_props()
        self.draw_objects()
        self.draw_player()

        self.window.default_camera.use()
        self.draw_log()
        self.draw_hud()

    def _blit(self, tex, cx, cy):
        left, bottom = self.cell_to_world(cx, cy)
        arcade.draw_texture_rect(
            tex, arcade.LBWH(left, bottom, tiles.CELL, tiles.CELL))

    def draw_room(self):
        arcade.draw_lbwh_rectangle_filled(
            0, 0, self.world_px[0], self.world_px[1],
            self.tiles.floor_colour)
        # 墙体统一用 #843 砖墙。这素材的砖块之间是透空缝，所以先铺一层
        # 深色底再叠砖纹，才不会从砖缝里看见地面。
        cell = tiles.CELL
        wall_colour = (44, 38, 54)
        for y in range(self.map_h):
            for x in range(self.map_w):
                if self.is_wall(x, y):
                    left, bottom = self.cell_to_world(x, y)
                    arcade.draw_lbwh_rectangle_filled(
                        left, bottom, cell, cell, wall_colour)
                    self._blit(self.tiles.wall_tile, x, y)
        occupied = {tuple(self.player)}
        for (rx, ry) in self.decor:
            if (rx, ry) in occupied:
                continue
            self._blit(self.tiles.deco, rx + WALL_THICK, ry + WALL_THICK)

    def draw_objects(self):
        """树和铁矿石。被瞄准时加一圈高亮，让「能打」看得出来。"""
        facing = self.facing_cell()
        for item in self.trees + self.ores:
            cx, cy = item.cell
            left, bottom = self.cell_to_world(cx, cy)
            cell = tiles.CELL
            tex = self.tiles.tree if isinstance(item, Tree) else self.tiles.iron_ore
            if tuple(item.cell) == facing:
                arcade.draw_lbwh_rectangle_filled(
                    left - 3, bottom - 3, cell + 6, cell + 6, COLOUR_ACCENT)
            arcade.draw_texture_rect(tex, arcade.LBWH(left, bottom, cell, cell))

    def facing_cell(self):
        """玩家正对着的那一格（用来提示「这里能打」）。"""
        return tuple(self.player)

    def draw_hud(self):
        """底部快捷栏，以及拿在鼠标上的物品。"""
        scale = self.ui_scale()
        (ox, oy), total_w, size, gap = hotbar.hotbar_origin(
            self.window.width, scale)
        hotbar.draw_row(
            self.inventory, "hotbar", ox, oy, self.tiles, self.text,
            mouse=self.mouse, size=size, gap=gap)
        hotbar.draw_held(
            self.inventory.held, self.mouse, self.tiles, self.text, size=size)

        if self.bag_open:
            self.draw_bag()

        self.text.label(
            "回合 %d" % self.turns.turn,
            self.window.width - 20, 20,
            colour=COLOUR_DIM, size=15,
            anchor_x="right", anchor_y="bottom")

    def draw_bag(self):
        """背包面板：半透明底 + 3x9 格。"""
        ox, oy, size, gap, cols, rows = self._bag_layout()
        panel_w = cols * size + (cols - 1) * gap
        panel_h = rows * size + (rows - 1) * gap
        arcade.draw_lbwh_rectangle_filled(
            ox - 16, oy - 16, panel_w + 32, panel_h + 32, (16, 14, 22, 240))
        arcade.draw_lbwh_rectangle_outline(
            ox - 16, oy - 16, panel_w + 32, panel_h + 32, (110, 100, 128), 2)
        self.text.label(
            "背包", ox, oy + panel_h + 26,
            colour=COLOUR_ACCENT, size=17,
            anchor_x="left", anchor_y="bottom")
        hotbar.draw_row(
            self.inventory, "bag", ox, oy, self.tiles, self.text,
            mouse=self.mouse, size=size, gap=gap, cols=cols)

    def draw_props(self):
        """楼梯和镜子：加一圈描边，深色地面上才看得出在哪。"""
        cell = tiles.CELL
        props = (
            (STAIR_UP_CELL, self.tiles.stair_up, "上层"),
            (STAIR_DOWN_CELL, self.tiles.stair_down, "下层"),
            (MIRROR_CELL, self.tiles.mirror, "镜子"),
        )
        for (cx, cy), tex, label in props:
            left, bottom = self.cell_to_world(cx + WALL_THICK, cy + WALL_THICK)
            arcade.draw_lbwh_rectangle_filled(
                left - 3, bottom - 3, cell + 6, cell + 6, (96, 86, 120))
            arcade.draw_lbwh_rectangle_filled(
                left, bottom, cell, cell, self.tiles.floor_colour)
            arcade.draw_texture_rect(tex, arcade.LBWH(left, bottom, cell, cell))
            self.text.label(label, left + cell / 2, bottom - 12,
                            COLOUR_ACCENT, 11, bold=True,
                            anchor_x="center", anchor_y="center")

    def draw_player(self):
        self._blit(self.tiles.player,
                   self.player[0] + WALL_THICK,
                   self.player[1] + WALL_THICK)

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
