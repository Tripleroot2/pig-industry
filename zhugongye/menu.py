"""主菜单、设置、按键绑定、主题设置。

用 Arcade 官方的 arcade.gui 来搭界面（UIAnchorLayout / UIBoxLayout / UITextureButton），
布局与居中交给官方组件，不再手算坐标——手算那版文字会跑偏。
主题九宫格通过 NinePatchTexture 塞进 UITextureButton，四角不会变形。
"""

from __future__ import annotations

import arcade
import arcade.gui

from zhugongye import themes
from zhugongye.config import (
    ACTIONS,
    DEFAULT_TAG_COLOURS,
    DEFAULT_TAG_TILES,
    TAGS,
    Settings,
    key_name,
)
from zhugongye.themes import parse_hex, to_hex
from zhugongye.ui import ColorPicker

COLOUR_BG = (16, 14, 20)
COLOUR_ACCENT = (232, 202, 124)
COLOUR_DIM = (150, 145, 158)
COLOUR_TEXT = (236, 231, 220)


def make_textures(settings: Settings, tag: str):
    """按标签当前的主题/颜色，生成 normal / hover / pressed 三张九宫格。"""
    index = themes.THEME_TILES[settings.tag_tiles.get(tag, 0)]
    colour = parse_hex(settings.tag_colours.get(tag))

    def shade(rgb, factor):
        if rgb is None:
            return None
        return tuple(min(255, int(c * factor)) for c in rgb)

    normal = themes.nine_patch_texture(index, colour)
    hover = themes.nine_patch_texture(index, shade(colour, 1.12))
    pressed = themes.nine_patch_texture(index, shade(colour, 0.82))
    return normal, hover, pressed


class BaseScreen(arcade.View):
    """带 UIManager 的界面基类。"""

    def __init__(self, settings: Settings, title: str = ""):
        super().__init__()
        self.settings = settings
        self.title = title
        self.ui = arcade.gui.UIManager()
        self.ui.enable()
        # ColorPicker 需要借宿主画文字。
        from zhugongye.ui import TextCache
        self.text = TextCache()

    def on_show_view(self):
        self.ui.enable()

    def on_hide_view(self):
        self.ui.disable()

    # ------------------------------------------------------------ 布局
    def root(self):
        """铺满窗口的锚点布局。"""
        anchor = arcade.gui.UIAnchorLayout()
        self.ui.add(anchor)
        return anchor

    def center_column(self, anchor, widgets, spacing=14):
        """一列居中摆放。"""
        box = arcade.gui.UIBoxLayout(vertical=True, space_between=spacing,
                                     align="center")
        for w in widgets:
            box.add(w)
        anchor.add(box, anchor_x="center_x", anchor_y="center_y")
        return box

    def draw_backdrop(self):
        self.clear(color=COLOUR_BG)
        w, h = arcade.get_window().size
        arcade.draw_text(self.title, w / 2, h - 56, COLOUR_ACCENT, 30,
                         anchor_x="center", anchor_y="center", bold=True)

    def hint(self, text):
        w, _h = arcade.get_window().size
        arcade.draw_text(text, w / 2, 30, COLOUR_DIM, 13,
                         anchor_x="center", anchor_y="center")


def text_colour_for(settings: Settings, tag: str):
    """按标签底色自动挑一个看得清的文字色。

    浅色底（如原色米白 #cfc6b8）配深色字，深色底配浅色字。
    """
    base = parse_hex(settings.tag_colours.get(tag))
    if base is None:
        # 没染色的素材本身是米白，属于浅底。
        return (28, 24, 34)
    # 相对亮度
    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    lum = 0.2126 * lin(base[0]) + 0.7152 * lin(base[1]) + 0.0722 * lin(base[2])
    return (28, 24, 34) if lum > 0.45 else (240, 236, 228)


def button_style(font_size=16, colour=COLOUR_TEXT):
    """UITextureButton 的 style 必须是「按状态分组」的字典。

    只给扁平字段（font_size=...）会抛 No style found for state normal。
    """
    S = arcade.gui.UITextureButtonStyle
    return {
        "normal": S(font_size=font_size, font_color=colour),
        "hover": S(font_size=font_size, font_color=colour),
        "press": S(font_size=font_size, font_color=colour),
        "disabled": S(font_size=font_size, font_color=COLOUR_DIM),
    }


def make_button(label, tag, settings, width=320, height=58, font_size=18):
    """造一个套了主题九宫格的按钮。"""
    normal, hover, pressed = make_textures(settings, tag)
    colour = text_colour_for(settings, tag)
    return arcade.gui.UITextureButton(
        text=label, width=width, height=height,
        texture=normal, texture_hovered=hover, texture_pressed=pressed,
        style=button_style(font_size, colour),
    )


class MainMenuView(BaseScreen):
    """开始游戏 / 设置 / 退出游戏。"""

    def __init__(self, settings: Settings, resume=None):
        super().__init__(settings, "猪工业")
        self.resume = resume

        start = make_button("开始游戏", "primary", settings)
        settings_btn = make_button("设置", "button", settings)
        quit_btn = make_button("退出游戏", "danger", settings)

        start.on_click = lambda e: self.start_game()
        settings_btn.on_click = lambda e: self.window.show_view(
            SettingsView(self.settings, self))
        quit_btn.on_click = lambda e: arcade.exit()

        anchor = self.root()
        self.center_column(anchor, [start, settings_btn, quit_btn], 16)

    def start_game(self):
        from zhugongye.view import MyGameView
        view = MyGameView()
        view.settings = self.settings
        self.window.show_view(view)

    def on_draw(self):
        self.draw_backdrop()
        self.ui.draw()
        self.hint("Esc 退出")

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.ESCAPE:
            if self.resume is not None:
                self.window.show_view(self.resume)
            else:
                arcade.exit()


class SettingsView(BaseScreen):
    """设置总览。"""

    def __init__(self, settings: Settings, back):
        super().__init__(settings, "设置")
        self.back = back

        self.debug_btn = make_button("", "button", settings, 320, 54, 16)
        self.debug_btn.on_click = lambda e: self.toggle_debug()
        binds = make_button("按键绑定", "button", settings, 320, 54, 16)
        binds.on_click = lambda e: self.window.show_view(
            BindView(self.settings, self))
        theme = make_button("主题设置", "button", settings, 320, 54, 16)
        theme.on_click = lambda e: self.window.show_view(
            ThemeView(self.settings, self))
        back_btn = make_button("返回", "button", settings, 320, 54, 16)
        back_btn.on_click = lambda e: self.window.show_view(self.back)

        anchor = self.root()
        self.center_column(anchor,
                           [self.debug_btn, binds, theme, back_btn], 14)
        self.refresh_debug()

    def refresh_debug(self):
        on = self.settings.show_debug
        self.debug_btn.text = "日志显示 debug：" + ("开" if on else "关")
        tag = "primary" if on else "button"
        normal, hover, pressed = make_textures(self.settings, tag)
        self.debug_btn.texture = normal
        self.debug_btn.texture_hovered = hover
        self.debug_btn.texture_pressed = pressed

    def toggle_debug(self):
        self.settings.show_debug = not self.settings.show_debug
        self.settings.save()
        self.refresh_debug()

    def on_draw(self):
        self.draw_backdrop()
        self.ui.draw()
        self.hint("改动会自动保存到 settings.json")

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.ESCAPE:
            self.window.show_view(self.back)


class BindView(BaseScreen):
    """按键绑定：点一行，然后按新键。"""

    def __init__(self, settings: Settings, back):
        super().__init__(settings, "按键绑定")
        self.back = back
        self.waiting = None
        self._rows = {}

    def refresh(self):
        for action, (btn, label) in self._buttons.items():
            bound = self.settings.key_for(action)
            btn.text = "%s   %s" % (
                label, "按新键…" if self.waiting == action
                else (key_name(bound) if bound > 0 else "未绑定"))

    def on_show_view(self):
        super().on_show_view()
        self.ui.clear()
        self._buttons = {}
        anchor = self.root()
        box = arcade.gui.UIBoxLayout(vertical=True, space_between=6,
                                     align="center")
        for action, label in ACTIONS.items():
            btn = make_button("", "button", self.settings, 440, 40, 14)
            btn.on_click = (lambda a: lambda e: self.pick(a))(action)
            self._buttons[action] = (btn, label)
            box.add(btn)
        anchor.add(box, anchor_x="center_x", anchor_y="center_y")
        self.refresh()

    def pick(self, action):
        self.waiting = action
        self.refresh()

    def on_draw(self):
        self.draw_backdrop()
        self.ui.draw()
        self.hint("点一行再按新键 · Esc 返回")

    def on_key_press(self, symbol, modifiers):
        if self.waiting is None:
            if symbol == arcade.key.ESCAPE:
                self.window.show_view(self.back)
            return
        if symbol == arcade.key.ESCAPE:
            self.waiting = None
            self.refresh()
            return
        self.settings.rebind(self.waiting, symbol)
        self.settings.save()
        self.waiting = None
        self.refresh()


class ThemeView(BaseScreen):
    """主题设置：上方选标签，中间选样式，右侧选颜色。"""

    GRID_COLS = 7

    def __init__(self, settings: Settings, back):
        super().__init__(settings, "主题设置")
        self.back = back
        self.current = "button"
        self.picker = ColorPicker(self)
        self.picker.on_change = self._on_colour
        self._reset_rect = (0, 0, 0, 0)

    def _on_colour(self, rgb):
        self.settings.tag_colours[self.current] = to_hex(rgb)
        self.settings.save()
        self.rebuild()

    def on_show_view(self):
        super().on_show_view()
        self.rebuild()

    def rebuild(self):
        self.ui.clear()
        anchor = self.root()

        tabs = arcade.gui.UIBoxLayout(vertical=False, space_between=10,
                                      align="center")
        for tag, name in TAGS.items():
            b = make_button(name,
                            "primary" if tag == self.current else "button",
                            self.settings, 108, 36, 13)
            b.on_click = (lambda t: lambda e: self.switch_tag(t))(tag)
            tabs.add(b)
        anchor.add(tabs, anchor_x="center_x", anchor_y="top", align_y=-76)

        box = arcade.gui.UIBoxLayout(vertical=True, space_between=6,
                                     align="center")
        row = None
        colour = parse_hex(self.settings.tag_colours.get(self.current))
        for i, index in enumerate(themes.THEME_TILES):
            if i % self.GRID_COLS == 0:
                row = arcade.gui.UIBoxLayout(vertical=False, space_between=6,
                                             align="center")
                box.add(row)
            selected = self.settings.tag_tiles.get(self.current) == i
            tex = themes.nine_patch_texture(index, colour)
            b = arcade.gui.UITextureButton(
                width=76, height=76, texture=tex,
                text=("●" if selected else ""),
                style=button_style(14, COLOUR_ACCENT))
            b.on_click = (lambda k: lambda e: self.pick_swatch(k))(i)
            row.add(b)

        grid_anchor = arcade.gui.UIAnchorLayout(width=620, height=170)
        grid_anchor.add(box, anchor_x="center_x", anchor_y="center_y")
        anchor.add(grid_anchor, anchor_x="left", anchor_y="center_y",
                   align_x=28, align_y=-20)

    def switch_tag(self, tag):
        self.current = tag
        colour = parse_hex(self.settings.tag_colours.get(tag))
        if colour:
            self.picker.set_colour(colour)
        self.rebuild()

    def pick_swatch(self, i):
        self.settings.tag_tiles[self.current] = i
        self.settings.save()
        self.rebuild()

    def on_draw(self):
        self.clear(color=COLOUR_BG)
        w, h = arcade.get_window().size
        arcade.draw_text(self.title, w / 2, h - 36, COLOUR_ACCENT, 24,
                         anchor_x="center", anchor_y="center", bold=True)
        self.ui.draw()

        picker_w = 250
        picker_x = w - picker_w - 28
        picker_bottom = h - 300
        self.picker.draw(picker_x, picker_bottom, picker_w, 210)

        rw, rh = 110, 34
        self._reset_rect = (picker_x, picker_bottom - 50, rw, rh)
        arcade.draw_lbwh_rectangle_filled(picker_x, picker_bottom - 50,
                                          rw, rh, (58, 38, 42))
        arcade.draw_lbwh_rectangle_outline(picker_x, picker_bottom - 50,
                                           rw, rh, (120, 70, 70), 1)
        arcade.draw_text("恢复默认", picker_x + rw / 2, picker_bottom - 33,
                         COLOUR_TEXT, 13,
                         anchor_x="center", anchor_y="center")

        arcade.draw_text("点色盘选色，或在下方输入 #22bbff 回车",
                         picker_x, picker_bottom - 68, COLOUR_DIM, 10)
        self.hint("Esc 返回")

    def on_mouse_press(self, x, y, button, modifiers):
        if button != arcade.MOUSE_BUTTON_LEFT:
            return
        rx, ry, rw, rh = self._reset_rect
        if rx <= x <= rx + rw and ry <= y <= ry + rh:
            self.settings.tag_tiles[self.current] = \
                DEFAULT_TAG_TILES[self.current]
            colour = DEFAULT_TAG_COLOURS[self.current]
            self.settings.tag_colours[self.current] = colour
            self.settings.save()
            if colour:
                self.picker.set_colour(parse_hex(colour))
            self.rebuild()
            return
        if self.picker.hit_field(x, y) or self.picker.hit_palette(x, y):
            self.picker.click(x, y)

    def on_key_press(self, symbol, modifiers):
        if self.picker.editing:
            if symbol == arcade.key.ENTER:
                self.picker.commit()
            elif symbol == arcade.key.BACKSPACE:
                self.picker.backspace()
            elif symbol == arcade.key.ESCAPE:
                self.picker.commit()
            return
        if symbol == arcade.key.ESCAPE:
            self.window.show_view(self.back)

    def on_text(self, text):
        self.picker.type_char(text)
