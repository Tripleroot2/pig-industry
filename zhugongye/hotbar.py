"""快捷栏与背包面板的绘制。

绘制分三层：格子底 → 物品图标 → 数量。鼠标上有东西时最后画那个跟随的图标。
所有坐标都是**屏幕坐标**，不跟相机走。
"""

from __future__ import annotations

import arcade

from zhugongye import tiles

#: 一格的边长（像素，基准 1280x720 下）。
SLOT_SIZE = 52
#: 格与格之间。
SLOT_GAP = 6
#: 格子底色。
COLOUR_SLOT = (28, 24, 36, 235)
COLOUR_SLOT_EDGE = (96, 88, 112)
COLOUR_SLOT_HOVER = (232, 202, 124)
#: 数量文字颜色。
COLOUR_COUNT = (245, 240, 230)


def _draw_slot(x, y, w, h, hover=False):
    """画一个格子底。w 和 h 分开传，方便背包面板用不同长宽比。"""
    arcade.draw_lbwh_rectangle_filled(x, y, w, h, COLOUR_SLOT)
    arcade.draw_lbwh_rectangle_outline(
        x, y, w, h, COLOUR_SLOT_HOVER if hover else COLOUR_SLOT_EDGE, 2)


def _draw_icon(tex, x, y, w, h=None):
    """在格子里画物品图标，等比缩放居中。"""
    if tex is None:
        return
    if h is None:
        h = w
    pad_x = w * 0.16
    pad_y = h * 0.16
    arcade.draw_texture_rect(
        tex, arcade.LBWH(x + pad_x, y + pad_y, w - pad_x * 2, h - pad_y * 2))


def _draw_count(count, x, y, w, text_cache):
    """右下角的数量。只有 1 个时不显示。"""
    if count <= 1:
        return
    text_cache.label(
        str(count), x + w - 3, y + 2,
        colour=COLOUR_COUNT, size=14,
        anchor_x="right", anchor_y="bottom")


def slot_rects(count, origin_x, origin_y, size=SLOT_SIZE, gap=SLOT_GAP, cols=None):
    """算出 count 个格子的 (x, y, w, h) 列表。

    cols=None 时排成一行；给了 cols 就按这个列数折行，从下往上填。
    """
    if cols is None:
        cols = count
    rects = []
    for i in range(count):
        row, col = divmod(i, cols)
        rects.append((
            origin_x + col * (size + gap),
            origin_y + row * (size + gap),
            size, size))
    return rects


def hit_slot(mx, my, count, origin_x, origin_y, size=SLOT_SIZE, gap=SLOT_GAP,
             cols=None):
    """鼠标落在第几个格子上；没落在格子上返回 None。"""
    for i, (x, y, w, h) in enumerate(
            slot_rects(count, origin_x, origin_y, size, gap, cols)):
        if x <= mx <= x + w and y <= my <= y + h:
            return i
    return None


def draw_row(inventory, area, origin_x, origin_y, tset, text_cache,
             mouse=None, size=SLOT_SIZE, gap=SLOT_GAP, cols=None):
    """画一排（或多行）格子。返回格子矩形列表。"""
    slots = inventory.slots(area)
    rects = slot_rects(len(slots), origin_x, origin_y, size, gap, cols)
    hover = None
    if mouse is not None:
        hover = hit_slot(mouse[0], mouse[1], len(slots), origin_x, origin_y,
                         size, gap, cols)

    for i, (x, y, w, h) in enumerate(rects):
        _draw_slot(x, y, w, h, i == hover)
        stack = slots[i]
        if stack is None:
            continue
        _draw_icon(_icon_for(tset, stack.tile), x, y, w)
        _draw_count(stack.count, x, y, w, text_cache)

    return rects


def _icon_for(tset, tile):
    """素材编号 -> 纹理。"""
    mapping = {
        tiles.BRANCH: "branch",
        tiles.IRON: "iron",
        tiles.TREE: "tree",
        tiles.IRON_ORE: "iron_ore",
    }
    attr = mapping.get(tile)
    if attr:
        return getattr(tset, attr, None)
    return None


def draw_held(held, mouse, tset, text_cache, size=SLOT_SIZE):
    """鼠标上拿着的物品，跟着鼠标画。"""
    if held is None or mouse is None:
        return
    half = size / 2
    x, y = mouse[0] - half, mouse[1] - half
    _draw_slot(x, y, size, hover=True)
    _draw_icon(_icon_for(tset, held.tile), x, y, size)
    _draw_count(held.count, x, y, size, text_cache)


def hotbar_origin(win_w, scale=1.0):
    """快捷栏左下角的起点：底部居中。"""
    size = SLOT_SIZE * scale
    gap = SLOT_GAP * scale
    total = 9 * size + 8 * gap
    return ((win_w - total) / 2.0, 18 * scale), size * 9 + gap * 8, size, gap
