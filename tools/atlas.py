"""素材索引工具：给 Kenney 1-Bit 图集每一格生成稳定编号与预览图。

解决一个具体问题：人和 AI 说的「那个格子」到底指哪一格。

预览图严格保持原图 49 列 x 22 行的排布，不做重排——原图的空间关系本身
就是信息（例如同一行里挨着的一组墙体变体、下面一组错开一格的同类图形）。
重排会把这类规律抹掉，所以宁可图大一点也要按原样铺。

用法：
    python -m tools.atlas

开发期工具，需要 Pillow；游戏运行时不依赖它。
"""

from __future__ import annotations

import json
import pathlib
import xml.etree.ElementTree as ET
import collections

from PIL import Image, ImageDraw, ImageFont

#: 图集规格（来自 kenney_1-bit-pack/Tilesheet.txt）。
TILE = 16
STEP = 17
COLS = 49
ROWS = 22

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACK = ROOT / "kenney_1-bit-pack"
OUT = ROOT / "docs" / "atlas"

#: 图集种类 -> 源文件。
SHEETS = {
    "colored": "Tilesheet/colored-transparent.png",
    "monochrome": "Tilesheet/monochrome-transparent.png",
}

#: 预览图放大倍数与留白。
ZOOM = 3
PAD = 2
LABEL_H = 15


def tile_box(index: int) -> tuple[int, int, int, int]:
    """按编号取出一格的像素框。编号从 0 开始，从左到右、从上到下。"""
    row, col = divmod(index, COLS)
    return (col * STEP, row * STEP, col * STEP + TILE, row * STEP + TILE)


def cell_of(index: int) -> tuple[int, int]:
    """编号 -> (列, 行)。"""
    row, col = divmod(index, COLS)
    return (col, row)


def index_of(col: int, row: int) -> int:
    """(列, 行) -> 编号。"""
    return row * COLS + col


def _font(size: int = 11):
    """尽量用系统矢量字体，取不到就退回位图字体。"""
    for candidate in ("arial.ttf", "C:/Windows/Fonts/arial.ttf",
                      "C:/Windows/Fonts/segoeui.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except Exception:  # noqa: BLE001 - 退到底图字体即可
            continue
    return ImageFont.load_default()


def is_blank(sheet: Image.Image, index: int) -> bool:
    """这一格是否全透明。"""
    tile = sheet.crop(tile_box(index))
    alpha = tile.getchannel("A") if tile.mode == "RGBA" else None
    if alpha is None:
        return False
    return alpha.getextrema() == (0, 0)


def build_grid_sheet(name: str, source: str) -> dict:
    """按原图排布生成带编号的整张预览。"""
    sheet = Image.open(PACK / source).convert("RGBA")

    tile_px = TILE * ZOOM
    slot_w = tile_px + PAD * 2
    slot_h = tile_px + LABEL_H + PAD * 2
    left = 46   # 左侧行号栏
    top = 42    # 顶部列号栏

    width = left + COLS * slot_w + 10
    height = top + ROWS * slot_h + 10
    img = Image.new("RGBA", (width, height), (20, 21, 26, 255))
    draw = ImageDraw.Draw(img)
    font = _font(11)

    occupied = 0
    for idx in range(COLS * ROWS):
        row, col = divmod(idx, COLS)
        x = left + col * slot_w + PAD
        y = top + row * slot_h + PAD

        tile = sheet.crop(tile_box(idx))
        blank = is_blank(sheet, idx)
        if not blank:
            occupied += 1
            big = tile.resize((tile_px, tile_px), Image.NEAREST)
            img.paste(big, (x, y), big)

        draw.rectangle(
            [x - 1, y - 1, x + tile_px, y + tile_px],
            outline=(46, 48, 56, 255),
        )
        label = "-" if blank else "#" + str(idx)
        colour = (88, 90, 98, 255) if blank else (232, 202, 124, 255)
        draw.text((x + 1, y + tile_px + 1), label, fill=colour, font=font)

    # 列号 / 行号，方便按「第几行第几列」定位。
    for col in range(COLS):
        cx = left + col * slot_w + PAD + tile_px // 2
        draw.text((cx - 5, top - 18), str(col), fill=(130, 134, 148, 255), font=font)
    for row in range(ROWS):
        cy = top + row * slot_h + PAD + tile_px // 2 - 6
        draw.text((10, cy), str(row), fill=(130, 134, 148, 255), font=font)

    draw.text((left, 12), "Kenney 1-Bit / " + name + "  -  %dx%d grid, %d tiles used"
              % (COLS, ROWS, occupied), fill=(210, 212, 220, 255), font=_font(13))

    out_png = OUT / ("sheet-" + name + ".png")
    img.save(out_png)
    return {
        "sheet": name,
        "source": source,
        "tile": TILE,
        "step": STEP,
        "cols": COLS,
        "rows": ROWS,
        "total": COLS * ROWS,
        "non_empty": occupied,
        "preview": out_png.relative_to(ROOT).as_posix(),
        "preview_size": list(img.size),
    }


def build_palettes() -> dict:
    """从 Kenney 自带示例地图反推「官方实际用过」的格子。"""
    out = {}
    tilemap_dir = PACK / "Tilemap"
    for path in sorted(tilemap_dir.glob("*.tmx")):
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError:
            continue
        data = root.find(".//data")
        if data is None or data.get("encoding") != "csv":
            continue
        gids = [int(x) for x in data.text.replace(chr(10), ",").split(",") if x.strip()]
        local = collections.Counter()
        for gid, count in collections.Counter(g for g in gids if g).items():
            # 清掉 Tiled 的翻转标志位，再减 1（firstgid = 1）。
            local[(gid & 0x0FFFFFFF) - 1] += count
        out[path.stem] = dict(local.most_common())
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    bundles = {}
    for name, source in SHEETS.items():
        data = build_grid_sheet(name, source)
        bundles[name] = data
        print("[atlas] %-11s %dx%d 非空 %4d 图 %dx%d -> %s"
              % (name, data["cols"], data["rows"], data["non_empty"],
                 data["preview_size"][0], data["preview_size"][1], data["preview"]))

    palettes = build_palettes()
    (OUT / "palette.json").write_text(
        json.dumps(palettes, indent=1), encoding="utf-8")
    for stem, tiles in palettes.items():
        print("[atlas] %-18s 用到 %d 个不同格子" % (stem, len(tiles)))

    index_path = OUT / "index.json"
    index_path.write_text(json.dumps(bundles, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    print("[atlas] 索引 ->", index_path.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
