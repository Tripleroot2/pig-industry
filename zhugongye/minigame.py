"""21 点小游戏界面：从镜子传送进来。

这里没有角色、没有地图，只有一张牌桌和两个按钮。
牌桌用 Kenney 的扑克牌素材直接画在世界坐标里，按钮用官方 UI 控件。
"""

from __future__ import annotations

import random

import arcade
import arcade.gui

from zhugongye import tiles
from zhugongye.blackjack import Blackjack
from zhugongye.ui import TextCache

#: 牌的边长（像素）。比地图格子大一点，看着舒服。
CARD_SIZE = 96
#: 牌与牌之间的间距。
CARD_GAP = 10
#: 一局结束后隔多久自动开下一局。
RESTART_DELAY = 1.2

COLOUR_BG = (14, 12, 18)
COLOUR_TABLE = (26, 22, 32)
COLOUR_TEXT = (232, 226, 214)
COLOUR_DIM = (140, 134, 150)
COLOUR_ACCENT = (232, 202, 124)
COLOUR_ON_LIGHT = (32, 26, 40)


class MiniGameView(arcade.View):
    """21 点独立界面。"""

    def __init__(self, settings=None, back_view=None):
        super().__init__()
        self.settings = settings
        self.back_view = back_view
        self.text = TextCache()
        self.rng = random.Random()
        self.game = None
        self._restart_timer = 0.0
        self.tset = None

        self.manager = arcade.gui.UIManager()
        self.manager.enabled = True

    # ---------------------------------------------------------- 生命周期
    def on_show_view(self):
        self.window.background_color = COLOUR_BG
        self._build_tiles()
        self._build_ui()
        self.new_round()

    def on_hide_view(self):
        self.manager.disable()

    def _build_tiles(self):
        try:
            self.tset = tiles.TileSet()
        except Exception:  # noqa: BLE001 - 兜底
            self.tset = tiles.TileSet(fallback=True)

    def _build_ui(self):
        self.manager.clear()
        anchor = arcade.gui.UIAnchorLayout()
        box = arcade.gui.UIBoxLayout(vertical=False, space_between=24)

        style = {
            "normal": arcade.gui.UITextureButtonStyle(
                font_size=18, font_color=COLOUR_ON_LIGHT),
            "hover": arcade.gui.UITextureButtonStyle(
                font_size=18, font_color=COLOUR_ON_LIGHT),
            "press": arcade.gui.UITextureButtonStyle(
                font_size=18, font_color=COLOUR_ON_LIGHT),
            "disabled": arcade.gui.UITextureButtonStyle(
                font_size=18, font_color=COLOUR_DIM),
        }
        self.hit_button = arcade.gui.UITextureButton(
            text="加牌", width=140, height=56,
            texture=self._button_texture(),
            texture_hovered=self._button_texture(),
            texture_pressed=self._button_texture(),
            style=style,
        )
        self.hit_button.on_click = self.on_hit

        self.stand_button = arcade.gui.UITextureButton(
            text="停牌", width=140, height=56,
            texture=self._button_texture(),
            texture_hovered=self._button_texture(),
            texture_pressed=self._button_texture(),
            style=style,
        )
        self.stand_button.on_click = self.on_stand

        back = arcade.gui.UITextureButton(
            text="返回大厅", width=140, height=56,
            texture=self._button_texture(),
            texture_hovered=self._button_texture(),
            texture_pressed=self._button_texture(),
            style=style,
        )
        back.on_click = self.on_back

        box.add(self.hit_button)
        box.add(self.stand_button)
        box.add(back)
        anchor.add(box, anchor_x="center", anchor_y="bottom",
                   align_y=48)
        self.manager.add(anchor)

    def _button_texture(self):
        """760 号按钮底做成九宫格贴图。"""
        if getattr(self, "_btn_tex", None) is None:
            try:
                self._btn_tex = arcade.gui.NinePatchTexture(
                    left=5, right=5, bottom=5, top=5,
                    texture=self.tset.button)
            except Exception:  # noqa: BLE001 - 退化成纯色
                from PIL import Image
                img = Image.new("RGBA", (16, 16), (207, 198, 184, 255))
                self._btn_tex = arcade.Texture(img)
        return self._btn_tex

    # ---------------------------------------------------------- 牌局
    def new_round(self):
        self.game = Blackjack(random.Random(self.rng.random()))
        self.game.start()
        self._restart_timer = 0.0

    def on_hit(self, event=None):
        if self.game is None or self.game.finished:
            return
        self.game.hit()

    def on_stand(self, event=None):
        if self.game is None or self.game.finished:
            return
        self.game.stand()

    def on_back(self, event=None):
        if self.back_view is not None:
            self.window.show_view(self.back_view)

    # ---------------------------------------------------------- 输入
    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.ESCAPE:
            self.on_back()
        elif symbol == arcade.key.SPACE:
            self.on_hit()

    def on_update(self, delta_time):
        if self.game is None or not self.game.finished:
            return
        self._restart_timer += delta_time
        if self._restart_timer >= RESTART_DELAY:
            self.new_round()

    # ---------------------------------------------------------- 绘制
    def on_draw(self):
        self.clear(color=COLOUR_BG)
        win_w, win_h = self.window.size
        arcade.draw_lbwh_rectangle_filled(
            win_w * 0.16, win_h * 0.18, win_w * 0.68, win_h * 0.64, COLOUR_TABLE)

        self.text.label("二十一点", win_w / 2, win_h - 70,
                        COLOUR_ACCENT, 32, bold=True,
                        anchor_x="center", anchor_y="center")

        if self.game is not None:
            self._draw_hand(self.game.dealer, win_h * 0.66, "庄家", hide_hole=True)
            self._draw_hand(self.game.player, win_h * 0.40, "你")
            self._draw_status(win_h)

        self.manager.draw()

    def _draw_hand(self, hand, y, who, hide_hole=False):
        win_w = self.window.width
        n = len(hand)
        total_w = n * CARD_SIZE + (n - 1) * CARD_GAP
        x = win_w / 2 - total_w / 2
        for i, (suit, rank) in enumerate(hand):
            tex = self.tset.cards.get((suit, rank))
            if tex is not None:
                arcade.draw_texture_rect(
                    tex, arcade.LBWH(x, y, CARD_SIZE, CARD_SIZE))
            x += CARD_SIZE + CARD_GAP

        if who == "庄家":
            shown = ("%d 点" % self.game.dealer_total) if self.game.finished else "?"
        else:
            shown = "%d 点" % self.game.player_total
        self.text.label("%s  %s" % (who, shown), win_w / 2 - total_w / 2,
                        y - 26, COLOUR_DIM, 15, bold=True)

    def _draw_status(self, win_h):
        win_w = self.window.width
        if self.game.finished:
            self.text.label(self.game.result, win_w / 2, win_h * 0.30,
                            COLOUR_ACCENT, 22, bold=True,
                            anchor_x="center", anchor_y="center")
            self.text.label("即将开始下一局…", win_w / 2, win_h * 0.26,
                            COLOUR_DIM, 13, anchor_x="center", anchor_y="center")
        else:
            self.text.label("空格 加牌 · Esc 返回大厅",
                            win_w / 2, win_h * 0.26,
                            COLOUR_DIM, 13, anchor_x="center", anchor_y="center")
