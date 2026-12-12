"""设置项：按键绑定、日志开关、标签主题，存到 settings.json。"""

from __future__ import annotations

import json
import pathlib

import arcade

#: 配置文件放在项目根目录，和 run_game.bat 同级。
ROOT = pathlib.Path(__file__).resolve().parents[1]
PATH = ROOT / "settings.json"

# ---------------------------------------------------------------- 动作
#: 可绑定的动作 -> 界面上的名字。
ACTIONS = {
    "up": "上",
    "down": "下",
    "left": "左",
    "right": "右",
    "fullscreen": "全屏",
    "toggle_debug": "切换 debug 日志",
    "menu": "打开菜单",
}

#: 默认键位。
DEFAULT_BINDS = {
    "up": arcade.key.W,
    "down": arcade.key.S,
    "left": arcade.key.A,
    "right": arcade.key.D,
    "fullscreen": arcade.key.F,
    "toggle_debug": arcade.key.F1,
    "menu": arcade.key.ESCAPE,
}

#: 按键符号 -> 给人看的名字。查不到就用 arcade 的 name。
_KEY_NAMES = {
    arcade.key.UP: "↑",
    arcade.key.DOWN: "↓",
    arcade.key.LEFT: "←",
    arcade.key.RIGHT: "→",
    arcade.key.SPACE: "空格",
    arcade.key.ENTER: "回车",
    arcade.key.ESCAPE: "Esc",
    arcade.key.TAB: "Tab",
    arcade.key.LSHIFT: "左Shift",
    arcade.key.RSHIFT: "右Shift",
}


def key_name(symbol: int) -> str:
    """按键符号 -> 显示名。

    arcade.key 没有 name()，用 pyglet 的 symbol_string。它会返回
    "W" / "SPACE" / "ESCAPE" 这种全大写名字，这里转得好看一点。
    """
    if symbol in _KEY_NAMES:
        return _KEY_NAMES[symbol]
    try:
        from pyglet.window import key as pkey
        name = pkey.symbol_string(symbol)
    except Exception:  # noqa: BLE001
        return "键%d" % symbol
    if len(name) == 1:
        return name.upper()
    return name.replace("_", " ").title()


# ---------------------------------------------------------------- 手感参数
#: 斜向移动的宽容时间（毫秒）：两个方向键按下时间差在此之内算斜向。
DEFAULT_DIAGONAL_MS = 60.0
#: 按住方向键后，过多久开始连续行动（毫秒）。
DEFAULT_REPEAT_DELAY_MS = 250.0
#: 连续行动之间的间隔（毫秒）。
DEFAULT_REPEAT_INTERVAL_MS = 120.0

#: 可调范围：(最小, 最大)。
DIAGONAL_RANGE = (0.0, 300.0)
REPEAT_DELAY_RANGE = (0.0, 1000.0)
REPEAT_INTERVAL_RANGE = (20.0, 500.0)


# ---------------------------------------------------------------- 标签
#: UI 标签 -> 默认主题样式。数值是 THEME_TILES 的下标。
TAGS = {
    "button": "普通按钮",
    "primary": "重要按钮",
    "danger": "危险按钮",
    "panel": "面板",
}

#: 每个标签默认用哪个主题格的**下标**（0..13）。
DEFAULT_TAG_TILES = {
    "button": 0,
    "primary": 3,
    "danger": 8,
    "panel": 6,
}

#: 每个标签默认颜色（None 表示不改色，用素材原色）。
DEFAULT_TAG_COLOURS = {
    "button": None,
    "primary": "#d8b464",
    "danger": "#c8503c",
    "panel": None,
}


class Settings:
    """一份可保存的设置。"""

    def __init__(self):
        self.show_debug = True
        self.binds = dict(DEFAULT_BINDS)
        self.tag_tiles = dict(DEFAULT_TAG_TILES)
        self.tag_colours = dict(DEFAULT_TAG_COLOURS)
        #: 手感参数，单位毫秒。
        self.diagonal_ms = DEFAULT_DIAGONAL_MS
        self.repeat_delay_ms = DEFAULT_REPEAT_DELAY_MS
        self.repeat_interval_ms = DEFAULT_REPEAT_INTERVAL_MS

    # ------------------------------------------------------------ 数值
    @staticmethod
    def _number(raw, key, default, bounds):
        """从 raw 里取一个数字：只认有限的 int/float，越界就夹回范围。"""
        value = raw.get(key, default)
        # bool 是 int 的子类，要单独挡掉，否则 True 会变成 1。
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return default
        value = float(value)
        if value != value or value in (float("inf"), float("-inf")):
            return default
        low, high = bounds
        return max(low, min(high, value))

    # ------------------------------------------------------------ 存取
    @classmethod
    def load(cls):
        """读 settings.json；读不到或读坏了就用默认值。"""
        s = cls()
        try:
            raw = json.loads(PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - 没文件就用默认
            return s
        s.show_debug = bool(raw.get("show_debug", s.show_debug))
        for action, value in raw.get("binds", {}).items():
            if action in ACTIONS and isinstance(value, int):
                s.binds[action] = value
        for tag, value in raw.get("tag_tiles", {}).items():
            if tag in TAGS and isinstance(value, int) and 0 <= value < 14:
                s.tag_tiles[tag] = value
        for tag, value in raw.get("tag_colours", {}).items():
            if tag in TAGS and (value is None or isinstance(value, str)):
                s.tag_colours[tag] = value
        s.diagonal_ms = cls._number(
            raw, "diagonal_ms", s.diagonal_ms, DIAGONAL_RANGE)
        s.repeat_delay_ms = cls._number(
            raw, "repeat_delay_ms", s.repeat_delay_ms, REPEAT_DELAY_RANGE)
        s.repeat_interval_ms = cls._number(
            raw, "repeat_interval_ms", s.repeat_interval_ms, REPEAT_INTERVAL_RANGE)
        return s

    def save(self) -> None:
        """写回 settings.json。"""
        data = {
            "show_debug": self.show_debug,
            "binds": self.binds,
            "tag_tiles": self.tag_tiles,
            "tag_colours": self.tag_colours,
            "diagonal_ms": self.diagonal_ms,
            "repeat_delay_ms": self.repeat_delay_ms,
            "repeat_interval_ms": self.repeat_interval_ms,
        }
        try:
            PATH.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8")
        except Exception:  # noqa: BLE001 - 存不下也不该崩
            pass

    # ------------------------------------------------------------ 按键
    def key_for(self, action: str) -> int:
        return self.binds.get(action, DEFAULT_BINDS.get(action, -1))

    def rebind(self, action: str, symbol: int) -> None:
        """绑定新键；如果别的动作用了这个键，就把那个动作腾出来。"""
        for other, value in list(self.binds.items()):
            if other != action and value == symbol:
                self.binds[other] = -1
        self.binds[action] = symbol
