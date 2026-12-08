"""主题：把 Kenney 的 16x16 装饰格切成九宫格，拉伸成任意大小的面板。

编号 440、489 …… 1077（列步长 49）共 14 个，每个都是「一个图格大小的主题」。
按「#」字切分：四角固定不拉伸，四边单向拉伸，中心双向拉伸。

切分边距 CORNER = 5，于是 5 + 6 + 5 = 16，正好铺满一格。
选 5 是对着像素图数出来的：#440 的实线在第 1 行、第 3 行，角上的装饰块
跨 0..4，取 5 能让四条边接缝连续。
"""

from __future__ import annotations

import arcade

from zhugongye import tiles

#: 14 个主题格的编号（440 起，每格下一行 +49）。
THEME_TILES = tuple(range(440, 1078, 49))

#: 九宫格切分边距（像素）。
CORNER = 5

#: 九个块的裁切框（左, 上, 右, 下）。
_SLICE_BOXES = {
    "tl": (0, 0, CORNER, CORNER),
    "t": (CORNER, 0, tiles.TILE - CORNER, CORNER),
    "tr": (tiles.TILE - CORNER, 0, tiles.TILE, CORNER),
    "l": (0, CORNER, CORNER, tiles.TILE - CORNER),
    "mid": (CORNER, CORNER, tiles.TILE - CORNER, tiles.TILE - CORNER),
    "r": (tiles.TILE - CORNER, CORNER, tiles.TILE, tiles.TILE - CORNER),
    "bl": (0, tiles.TILE - CORNER, CORNER, tiles.TILE),
    "b": (CORNER, tiles.TILE - CORNER, tiles.TILE - CORNER, tiles.TILE),
    "br": (tiles.TILE - CORNER, tiles.TILE - CORNER, tiles.TILE, tiles.TILE),
}

#: 缓存，键是 (编号, 颜色)。
_cache: dict = {}


def parse_hex(text: str):
    """#22bbff / 22bbff / #2bf -> (r, g, b)，解析失败返回 None。"""
    if not text:
        return None
    s = text.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return None
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return None


def to_hex(colour) -> str:
    """(r, g, b) -> #22bbff。"""
    return "#%02x%02x%02x" % tuple(colour[:3])


class NineSlice:
    """一个主题格切成九块，可拉伸成任意尺寸。"""

    def __init__(self, index: int, colour=None):
        tile = tiles.cell_image(index)
        if colour is not None:
            tile = tiles.tint(tile, colour)
        self.pieces = {
            key: tiles.texture(tile.crop(box))
            for key, box in _SLICE_BOXES.items()
        }

    def draw(self, left: float, bottom: float,
             width: float, height: float, corner: float = 15.0) -> None:
        """画到指定矩形。corner 是四角渲染后的像素边长。"""
        c = corner
        inner_w = max(1.0, width - 2 * c)
        inner_h = max(1.0, height - 2 * c)

        self._rect("tl", left, bottom + height - c, c, c)
        self._rect("t", left + c, bottom + height - c, inner_w, c)
        self._rect("tr", left + width - c, bottom + height - c, c, c)

        self._rect("l", left, bottom + c, c, inner_h)
        self._rect("mid", left + c, bottom + c, inner_w, inner_h)
        self._rect("r", left + width - c, bottom + c, c, inner_h)

        self._rect("bl", left, bottom, c, c)
        self._rect("b", left + c, bottom, inner_w, c)
        self._rect("br", left + width - c, bottom, c, c)

    def _rect(self, key, left, bottom, width, height) -> None:
        arcade.draw_texture_rect(
            self.pieces[key], arcade.LBWH(left, bottom, width, height))


def nine_patch_texture(index: int, colour=None):
    """把主题格做成 arcade 官方的 NinePatchTexture。

    官方 UITextureButton 直接吃这个类型，边框按九宫格拉伸、四角不变形。
    """
    import arcade.gui

    tile = tiles.cell_image(index)
    if colour is not None:
        tile = tiles.tint(tile, colour)
    # 四个参数是**边框宽度**，不是坐标。传整格尺寸会把整个图都当边框压坏。
    return arcade.gui.NinePatchTexture(
        left=CORNER, right=CORNER, bottom=CORNER, top=CORNER,
        texture=tiles.texture(tile),
    )


def get_nine(index: int, colour=None) -> NineSlice:
    """按 (编号, 颜色) 缓存九宫格。"""
    key = (index, tuple(colour) if colour else None)
    if key not in _cache:
        _cache[key] = NineSlice(index, colour)
    return _cache[key]
