"""Kenney 1-Bit 图集的取图与编号定义。

所有编号都来自 docs/atlas/ 下带编号的总表，人可以直接对照图片核对。
这里只放「名字 -> 编号」的映射，改素材只需要改这一个文件。
"""

from __future__ import annotations

import pathlib

import arcade
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHEET = ROOT / "kenney_1-bit-pack" / "Tilesheet" / "colored-transparent.png"

#: 图集规格，来自 kenney_1-bit-pack/Tilesheet.txt
TILE = 16
STEP = 17
COLS = 49

# ---------------------------------------------------------------- 墙体
# 9 个标准墙体素材构成一个 3x3 的九宫格（9-slice）。
# 每个素材的「实线边」朝向九宫格的**外侧**：
#
#        #18 上+左    #19 上     #20 上+右
#        #67 左       #68 无     #69 右
#        #116 下+左   #117 下    #118 下+右
WALL_TL, WALL_T, WALL_TR = 18, 19, 20
WALL_L, WALL_C, WALL_R = 67, 68, 69
WALL_BL, WALL_B, WALL_BR = 116, 117, 118

WALL_MATRIX = (
    (WALL_TL, WALL_T, WALL_TR),
    (WALL_L, WALL_C, WALL_R),
    (WALL_BL, WALL_B, WALL_BR),
)
WALL_INDICES = tuple(v for row in WALL_MATRIX for v in row)

#: 标准地面。这一格实测是 100% 透明的——它本身就是「纯色填充」的意思。
FLOOR_TILE = 0
#: 地面装饰，随机散布，不可互动。
DECO_TILE = 1

#: 开关：开 / 关。
SWITCH_ON = 493
SWITCH_OFF = 494
#: 按钮底图。
BUTTON_TILE = 760

# ---------------------------------------------------------------- 场景物件
#: 标准墙：米色砖块。房间外墙统一用它，不再用上面的 9 宫格墙体。
WALL_TILE = 843

#: 楼梯：上楼 / 下楼。
STAIR_UP = 296
STAIR_DOWN = 297

#: 镜子：走上去传送到小游戏界面。
MIRROR = 392

#: 可砍伐的树。
TREE = 51
#: 铁矿石（可挖）。
IRON_ORE = 103

#: 掉落物图标。
BRANCH = 1013
IRON = 965

# ---------------------------------------------------------------- 扑克牌
# 图集里是 4 行 x 13 张，每行一个花色，从 A 到 K 连续编号。
#    804..816  红心  A..K
#    853..865  方片  A..K
#    902..914  黑桃  A..K
#    951..963  梅花  A..K
CARD_BASE = {"heart": 804, "diamond": 853, "spade": 902, "club": 951}
CARD_RANKS = 13


def card_index(suit: str, rank: int) -> int:
    """花色 + 点数（0=A）-> 图集编号。"""
    return CARD_BASE[suit] + rank


# ---------------------------------------------------------------- 配色
#: 标准地面：深黑偏紫。
FLOOR_COLOUR = (26, 20, 34)
#: 取不到墙体/地面时的兜底色：亮紫。
FALLBACK_COLOUR = (255, 0, 255)

#: 屏幕上的格子边长（像素）。
CELL = 48

_sheet_cache = None


def sheet_image() -> Image.Image:
    """整张图集，只加载一次。"""
    global _sheet_cache
    if _sheet_cache is None:
        _sheet_cache = arcade.load_image(SHEET).convert("RGBA")
    return _sheet_cache


def _box(index: int):
    row, col = divmod(index, COLS)
    return (col * STEP, row * STEP, col * STEP + TILE, row * STEP + TILE)


def cell_image(index: int):
    """按编号从整张图集切出一格。"""
    return sheet_image().crop(_box(index))


def tint(image, colour):
    """保留原 alpha 作为遮罩，把颜色整体换掉。"""
    image = image.convert("RGBA")
    mask = image.getchannel("A")
    solid = Image.new("RGBA", image.size, tuple(colour) + (255,))
    solid.putalpha(mask)
    return solid


#: 铁的颜色：冷灰。
IRON_COLOUR = (154, 163, 173)

#: #965 原图是一个红桶，桶身上有一个 2x2 的方孔（x=10,11 / y=5,6，0 基）。
#: 这是整张图里唯一被红色四面包住的 2x2 空块，四周颜色都是 (230, 72, 46)。
#: 做铁的时候要把这个方孔补上，否则看着像个半成品。
IRON_NOTCH = ((10, 5), (11, 5), (10, 6), (11, 6))


def _fill_holes(image, cells):
    """用四邻的不透明像素把指定的透明格子填满。

    四邻都透明时跳过，保证不会凭空造出孤立的色块。
    """
    image = image.convert("RGBA")
    px = image.load()
    width, height = image.size
    for x, y in cells:
        if px[x, y][3] != 0:
            continue
        neighbours = []
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height and px[nx, ny][3] != 0:
                neighbours.append(px[nx, ny])
        if not neighbours:
            continue
        r = sum(c[0] for c in neighbours) // len(neighbours)
        g = sum(c[1] for c in neighbours) // len(neighbours)
        b = sum(c[2] for c in neighbours) // len(neighbours)
        px[x, y] = (r, g, b, 255)
    return image


def iron_image():
    """#965 改造成铁：补掉方孔，再换成冷灰色。"""
    image = _fill_holes(cell_image(IRON), IRON_NOTCH)
    return tint(image, IRON_COLOUR)


def texture(image) -> arcade.Texture:
    """PIL 图 -> Arcade 纹理。"""
    return arcade.Texture(image)


def border_index(x: int, y: int, width: int, height: int) -> int:
    """房间矩形外墙的 9-slice 选图。

    素材的实线边朝九宫格**外侧**（#18 是「上+左」两条线）。
    房间的墙要把这面朝向屋内，所以整张九宫格旋转 180 度再用：
    左上角用 #118，上边用 #117，右边用 #67，依此类推。
    """
    top, bottom = y == 0, y == height - 1
    left, right = x == 0, x == width - 1
    if top and left:
        return WALL_BR
    if top and right:
        return WALL_BL
    if bottom and left:
        return WALL_TR
    if bottom and right:
        return WALL_TL
    if top:
        return WALL_B
    if bottom:
        return WALL_T
    if left:
        return WALL_R
    if right:
        return WALL_L
    return WALL_C


class TileSet:
    """一次性切好所有要用的格子，避免每帧重复切图。"""

    def __init__(self, fallback: bool = False):
        sheet = sheet_image()
        self.fallback = fallback

        # 0 号格是透明空图，地面直接用纯色生成。
        self.floor_colour = FALLBACK_COLOUR if fallback else FLOOR_COLOUR
        self.floor = texture(
            Image.new("RGBA", (TILE, TILE), tuple(self.floor_colour) + (255,)))

        fallback_img = Image.new(
            "RGBA", (TILE, TILE), tuple(FALLBACK_COLOUR) + (255,))

        self.wall_tex = {}
        for index in WALL_INDICES:
            try:
                self.wall_tex[index] = texture(cell_image(index))
            except Exception:  # noqa: BLE001 - 兜底
                self.wall_tex[index] = texture(fallback_img)

        def safe(index):
            try:
                return texture(cell_image(index))
            except Exception:  # noqa: BLE001 - 兜底
                return texture(fallback_img)

        self.deco = safe(DECO_TILE)
        self.switch_on = safe(SWITCH_ON)
        self.switch_off = safe(SWITCH_OFF)
        self.button = safe(BUTTON_TILE)

        # 场景物件
        self.wall_tile = safe(WALL_TILE)
        self.stair_up = safe(STAIR_UP)
        self.stair_down = safe(STAIR_DOWN)
        self.mirror = safe(MIRROR)
        self.tree = safe(TREE)
        self.iron_ore = safe(IRON_ORE)
        self.branch = safe(BRANCH)

        # 铁要改色 + 补洞，走单独一条路径。
        try:
            self.iron = texture(iron_image())
        except Exception:  # noqa: BLE001 - 兜底
            self.iron = texture(fallback_img)

        self.cards = {}
        for suit in CARD_BASE:
            for rank in range(CARD_RANKS):
                self.cards[(suit, rank)] = safe(card_index(suit, rank))

        # 主角：用户提供的 32x32 图，缩放到格边长。
        pig = arcade.load_image(ROOT / "assets" / "player" / "pig.png")
        pig = pig.resize((CELL, CELL), Image.NEAREST)
        self.player = texture(pig)

    def wall(self, x: int, y: int, width: int, height: int) -> arcade.Texture:
        """按位置取墙体纹理。"""
        return self.wall_tex[border_index(x, y, width, height)]
