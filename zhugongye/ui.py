"""界面控件：按钮、滑条、颜色选择器。

全部按「立即模式」写：每帧画的时候顺手记下热区，点击时再查。
坐标一律是屏幕像素（窗口左下角为原点），因为菜单层不跟随相机。
"""

from __future__ import annotations

import arcade

from zhugongye import themes
from zhugongye.themes import parse_hex, to_hex

COLOUR_TEXT = (236, 231, 220)
COLOUR_DIM = (150, 145, 158)
COLOUR_ACCENT = (232, 202, 124)


class TextCache:
    """按内容缓存 arcade.Text，避免每帧重建字形。"""

    def __init__(self):
        self._cache = {}

    def label(self, text, x, y, colour, size, bold=False,
              anchor_x="left", anchor_y="baseline"):
        """画一行字。

        用 anchor_x/anchor_y 定位，不要用 width + align——
        那个组合里的 x 是**排版框左边缘**，传中心点会把文字整体推右半个宽度。
        """
        key = (text, tuple(colour[:3]), round(size, 1), bold,
               anchor_x, anchor_y)
        obj = self._cache.get(key)
        if obj is None:
            obj = arcade.Text(text, x, y, color=colour, font_size=size,
                              bold=bold, anchor_x=anchor_x, anchor_y=anchor_y)
            self._cache[key] = obj
        else:
            obj.x = x
            obj.y = y
        obj.draw()
        return obj


class Button:
    """一个九宫格底 + 文字的按钮。"""

    def __init__(self, label, tag="button"):
        self.label = label
        self.tag = tag
        self.rect = (0, 0, 0, 0)
        self.hover = False

    def draw(self, ui, settings, left, bottom, width, height, font_size=16):
        self.rect = (left, bottom, width, height)
        mx, my = ui.mouse
        self.hover = (left <= mx <= left + width
                      and bottom <= my <= bottom + height)

        index = themes.THEME_TILES[settings.tag_tiles.get(self.tag, 0)]
        colour = parse_hex(settings.tag_colours.get(self.tag))
        corner = max(6.0, min(height, width) * 0.30)

        bg = (18, 16, 24, 120)
        arcade.draw_lbwh_rectangle_filled(left, bottom, width, height, bg)
        themes.get_nine(index, colour).draw(left, bottom, width, height, corner)
        if self.hover:
            arcade.draw_lbwh_rectangle_filled(
                left, bottom, width, height, (255, 255, 255, 26))

        ui.text.label(self.label, left + width / 2, bottom + height / 2,
                      COLOUR_TEXT, font_size,
                      anchor_x="center", anchor_y="center")

    def hit(self, x, y) -> bool:
        left, bottom, width, height = self.rect
        return left <= x <= left + width and bottom <= y <= bottom + height


class Slider:
    """一条横滑条，值域 0..1。"""

    def __init__(self):
        self.rect = (0, 0, 0, 0)
        self.value = 0.0

    def draw(self, ui, left, bottom, width, height=10, knob_colour=COLOUR_ACCENT):
        self.rect = (left, bottom, width, height)
        arcade.draw_lbwh_rectangle_filled(
            left, bottom, width, height, (44, 40, 55))
        arcade.draw_lbwh_rectangle_filled(
            left, bottom, max(2.0, width * self.value), height, knob_colour)
        kx = left + width * self.value
        arcade.draw_circle_filled(kx, bottom + height / 2, 9, (250, 246, 238))

    def hit(self, x, y) -> bool:
        left, bottom, width, height = self.rect
        pad = 10
        return (left <= x <= left + width
                and bottom - pad <= y <= bottom + height + pad)

    def set_from_mouse(self, x) -> None:
        left, _b, width, _h = self.rect
        if width <= 0:
            return
        self.value = max(0.0, min(1.0, (x - left) / width))


class ColorPicker:
    """HSV 调色盘 + 十六进制输入框。

    色盘按「色相横轴、饱和度纵轴」铺满整个矩形。
    点击色盘内部改颜色；点击输入框进入输入状态，之后用键盘输入。
    """

    def __init__(self, ui):
        self.ui = ui
        self.rect = (0, 0, 0, 0)
        self.field = (0, 0, 0, 0)
        self.hue = 0.0
        self.sat = 1.0
        self.val = 1.0
        self.hex_text = "#ffffff"
        self.editing = False
        #: 色盘预渲染纹理（每帧重建太贵，只在尺寸变化时重做）。
        self._tex = None
        self._tex_size = (0, 0)
        self.on_change = None

    # ------------------------------------------------------------ 颜色
    @property
    def colour(self):
        return hsv_to_rgb(self.hue, self.sat, self.val)

    def set_colour(self, rgb) -> None:
        self.hue, self.sat, self.val = rgb_to_hsv(*rgb)
        self.hex_text = to_hex(rgb)

    # ------------------------------------------------------------ 绘制
    def draw(self, left, bottom, width, height) -> None:
        self.rect = (left, bottom, width, height)
        field_h = 30
        palette_h = height - field_h - 10

        self._ensure_texture(int(width), int(max(10, palette_h)))
        arcade.draw_texture_rect(
            self._tex,
            arcade.LBWH(left, bottom + field_h + 10, width, palette_h))

        # 当前颜色标记
        cx = left + self.hue * width
        cy = bottom + field_h + 10 + (1.0 - self.sat) * palette_h
        arcade.draw_circle_outline(cx, cy, 7, (0, 0, 0), 2)
        arcade.draw_circle_outline(cx, cy, 7, (255, 255, 255), 1)

        # 输入框
        self.field = (left, bottom, width, field_h)
        arcade.draw_lbwh_rectangle_filled(
            left, bottom, width, field_h, (30, 27, 38))
        if self.editing:
            arcade.draw_lbwh_rectangle_outline(
                left, bottom, width, field_h, COLOUR_ACCENT, 2)
        else:
            arcade.draw_lbwh_rectangle_outline(
                left, bottom, width, field_h, (70, 64, 84), 1)

        text = self.hex_text + ("|" if self.editing else "")
        self.ui.text.label(text, left + 10, bottom + field_h / 2,
                           COLOUR_TEXT, 15, anchor_y="center")

        # 色块预览
        sw = field_h
        arcade.draw_lbwh_rectangle_filled(
            left + width - sw - 4, bottom + 4, sw - 8, field_h - 8,
            self.colour)

    def _ensure_texture(self, width, height) -> None:
        """色盘纹理，尺寸变了才重画。"""
        if self._tex is not None and self._tex_size == (width, height):
            return
        from PIL import Image
        # Arcade 要求 RGBA，RGB 会在算碰撞箱时直接报错。
        img = Image.new("RGBA", (width, height))
        px = img.load()
        for y in range(height):
            sat = 1.0 - y / max(1, height - 1)
            for x in range(width):
                hue = x / max(1, width - 1)
                px[x, y] = hsv_to_rgb(hue, sat, 1.0) + (255,)
        self._tex = arcade.Texture(img)
        self._tex_size = (width, height)

    # ------------------------------------------------------------ 交互
    def hit_palette(self, x, y) -> bool:
        left, bottom, width, height = self.rect
        field_h = 30
        return (left <= x <= left + width
                and bottom + field_h + 10 <= y <= bottom + height)

    def hit_field(self, x, y) -> bool:
        left, bottom, width, height = self.field
        return left <= x <= left + width and bottom <= y <= bottom + height

    def click(self, x, y) -> None:
        if self.hit_palette(x, y):
            left, bottom, width, height = self.rect
            field_h = 30
            palette_h = height - field_h - 10
            self.hue = max(0.0, min(1.0, (x - left) / max(1, width)))
            self.sat = 1.0 - max(
                0.0, min(1.0, (y - bottom - field_h - 10) / max(1, palette_h)))
            self.hex_text = to_hex(self.colour)
            self.editing = False
            self._changed()
        elif self.hit_field(x, y):
            self.editing = True
            self.hex_text = ""

    def type_char(self, text: str) -> None:
        """输入一个字符。"""
        if not self.editing:
            return
        if text in "0123456789abcdefABCDEF#":
            if len(self.hex_text) < 7:
                self.hex_text += text
        rgb = parse_hex(self.hex_text)
        if rgb:
            self.hue, self.sat, self.val = rgb_to_hsv(*rgb)
            self._changed()

    def backspace(self) -> None:
        if self.editing and self.hex_text:
            self.hex_text = self.hex_text[:-1]

    def commit(self) -> None:
        """结束输入；非法颜色就退回当前颜色。"""
        if not self.editing:
            return
        self.editing = False
        rgb = parse_hex(self.hex_text)
        if rgb:
            self.hue, self.sat, self.val = rgb_to_hsv(*rgb)
        self.hex_text = to_hex(self.colour)
        self._changed()

    def _changed(self) -> None:
        if self.on_change is not None:
            self.on_change(self.colour)


# ---------------------------------------------------------------- 颜色换算
def hsv_to_rgb(h, s, v):
    """HSV(0..1) -> (r, g, b) 0..255。"""
    if s <= 0:
        c = int(v * 255)
        return (c, c, c)
    h = (h % 1.0) * 6.0
    i = int(h)
    f = h - i
    p = v * (1 - s)
    q = v * (1 - s * f)
    t = v * (1 - s * (1 - f))
    rgb = [(v, t, p), (q, v, p), (p, v, t),
           (p, q, v), (t, p, v), (v, p, q)][i % 6]
    # 四舍五入而不是截断，否则 #22bbff 往返会掉成 #21bbff。
    return tuple(min(255, max(0, int(round(c * 255)))) for c in rgb)


def rgb_to_hsv(r, g, b):
    """(r, g, b) 0..255 -> HSV(0..1)。"""
    r, g, b = r / 255.0, g / 255.0, b / 255.0
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    v = mx
    s = 0.0 if mx == 0 else d / mx
    if d == 0:
        h = 0.0
    elif mx == r:
        h = ((g - b) / d) % 6
    elif mx == g:
        h = (b - r) / d + 2
    else:
        h = (r - g) / d + 4
    return (h / 6.0, s, v)
