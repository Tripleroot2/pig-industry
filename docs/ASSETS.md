# 素材管线：全 Kenney 1-Bit 切片 → 32px（v0.2.1）

> 只想尽快换一张图？看 **[EDITING-ASSETS.md](EDITING-ASSETS.md)**（四种改法、速查表、排错）。
> 本文是管线本身的说明，给需要理解"为什么会选这张切片"的人。

本作所有可见像素都是 **32×32**，并且**全部由 Kenney 1-Bit Pack 的切片拼出来**：
没有 `ImageDraw`、没有程序化描边、没有运行期缩放。16px 源切片在构建阶段染色、叠加、最近邻放大 2×。

## 1. 来源与许可

| 文件 | 用途 | 许可 |
| --- | --- | --- |
| `kenney_1-bit-pack/Tilesheet/colored-transparent.png` | 剪影（透明底）：物品图标、地形覆盖层、电缆接头、机器面板、UI 内层 | CC0-1.0 |
| `kenney_1-bit-pack/Tilesheet/colored.png` | 实心块：地形底图、面板/槽位底图（其暗色背景会被整体替换成目标色） | CC0-1.0 |
| `assets/player/pig.png` | 主角（用户手绘原图，未改色/未重绘） | 用户所有 |
| `assets/custom/<相对路径>.png` | **人工覆盖层**：同名文件优先于生成图，清理时不会删除 | 用户所有 |

两张图都是 **832×373**：49 列 × 22 行，单格 16px，格间 1px 间隔，步进 17px（共 1078 格）。
`colored.png` 的背景色是 `#472d3c`；底图构建时背景像素 → 目标主色，其余像素 → 目标主色的暗色版本。

## 2. 切片分类（数据驱动）

选片规则现在集中在 **`pigindustry/spritepolicy.py`**（纯 Python、零第三方依赖），
由构建脚本、素材编辑器、测试三方共用——避免"编辑器改了但生成器不认"。

`build_assets.py` 启动时扫描全部切片，为每格计算：

- `coverage`：不透明像素占比；
- `solidity`：coverage ÷ 包围盒面积（判断是实心块还是镂空图形）；
- `aspect`：包围盒宽高比；
- 主色。

物品形状按表选片（同一 **形状** 的所有材料共用一张剪影，只换颜色）：

| 形状 | coverage | solidity | 宽高比 |
| --- | --- | --- | --- |
| ingot / plate | 0.45–0.75 / 0.40–0.72 | ≥0.82 / ≥0.72 | 0.7–1.8 / 0.9–1.6 |
| block | 0.90–1.01 | ≥0.85 | 0.8–1.3 |
| gear | 0.35–0.72 | ≥0.45 | 0.7–1.4 |
| dust / crushed | 0.03–0.18 / 0.08–0.30 | ≥0.55 | 0.5–2.0 |
| ore / circuit / rod / wire / cable | 见 `SHAPE_RULES` | | |
| machine 物品图标 | 直接复用 `machines/<id>_0.png` | | |

粉末类（dust / crushed / resin / coal）不是一张图，而是 **4 个小切片拼成一小堆**。
每个切片都会先裁掉透明边、居中、再放到 32×32 画布上，保证图标不偏。

## 3. 颜色来源：`data/palette.json`

- `terrain`：20 种地形的 `base` 主色 + `accent` 覆盖色（矿石用 `accent` 表示金属色）；
- `ui`：`panel_bg`、`panel_border`、`slot_bg`、`accent`；
- `shapes`：非材料物品（工具、机器物品等）的默认染色；
- `player.source`：目前是 `pig`（用户手绘小猪），想换回 Kenney 角色只改这里即可（后续版本实现）。

物品颜色仍优先取 `data/materials.json` 的 `colors[0]`，所以同一形状的铜锭/钢锭自动同形不同色。
机器同理：**所有机器共用同一个机身剪影**，只用 `machines.json` 的 `color` 染色；
同配方类型的机器共用同一块面板剪影（`recipe:<recipe_type>` 选取键）。

## 4. 地形、矿石与电缆

- 地形：`colored.png` 的实心块当底（背景整体替换成 `base`），再叠 1 个稀疏剪影当纹理（`accent`）；
- 矿石：石质底 + 4 个小金属色点缀；
- 电缆：3 种电缆 × **16 个连线掩码**。掩码位序 **N=1, E=2, S=4, W=8**，文件为
  `assets/tiles/<tile_id>_<00..15>.png`；渲染层按四邻是否有电缆拼出掩码，找不到时回退到 `tiles.json` 的 `sprite`（掩码 15）。

## 5. UI

- `ui/panel.png`：`colored.png` 边框色底 + 内层 `panel_bg`，运行时 9-slice；
- `ui/slot.png`：`slot_bg` 底 + 更暗的内层；
- 两个文件同样是 32×32（九宫格按 8px 边框切）。

## 6. 构建、校验、人工确认

需要 **Pillow**（DSH 自带运行时已含；系统 Python 没有）：

````powershell
$py = "C:\Users\Oalwl\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
& $py tools/build_assets.py     # 生成 assets/（191 张图 + manifest + sprite-map）
& $py tools/check_assets.py     # 尺寸/存在性/掩码/palette/映射自检
& $py tools/contact_sheet.py    # docs/screenshots/contact_sheet.png（带标签与 #切片号）
& $py tools/preview_assets.py   # 终端 ASCII 抽查单张图
````

`check_assets.py` 现在的输出：

````text
asset check ok: 191 images, 93 items, 20 tiles (48 cable masks), 13 machines, 191 slice-mapped
````

## 7. 切片映射与“换一张”

- `assets/raw/sprite-map.json` 记录 **每张生成图** 用到的：`sheet`（colored / transparent）、`slice` 序号、
  染色、叠加偏移、掩码、帧号。它是构建产物，但可以用来追溯“这张图到底是哪一格”；
- `docs/screenshots/contact_sheet.png` 的标签形如 `copper_ingot #421`，`#` 后就是切片序号；
- `data/sprite_overrides.json` 支持**不改代码**换片：键是构建脚本的选取键，值是切片序号：

````json
{
  "overrides": {
    "shape:ingot": 123,
    "tile:grass:ov": 45,
    "machine:body": 88,
    "recipe:macerator": 21,
    "cable:tin:node": 6,
    "ui:panel:bg": 300
  }
}
````

常用键：`shape:<形状>`、`tile:<地形 id>:ov`、`tile:<地形 id>:ore0..3`、`tile:<地形 id>:stone`、
`cable:<电缆 id>:node|dark|main`、`machine:body`、`recipe:<配方类型>`、`machine:<机器 id>:ov`、`ui:*`。
值也可以是 `{"slice": 123}`。留空 `{}` 表示全部用哈希自动选片（确定性：同一个键永远同一张）。

## 8. 视觉验收

模型无法直接看图，因此：

1. `tools/contact_sheet.py` 输出带分类、标签、切片号的拼图，**需要人类肉眼确认**；
2. `tools/preview_assets.py` 把任意图转 ASCII，用于检查不透明占比/明暗层次是否合理；
3. `tools/check_assets.py` + `tests/test_assets.py` 保证：每张图 32×32、每张图都有 Kenney 切片来源、
   三种电缆 16 掩码齐全、palette 覆盖全部地形、构建脚本里不出现 `ImageDraw`。

## 9. 命名约定

- 文件名全部 ASCII（工作区路径含中文，避免编码问题）；
- 物品 `assets/items/<item_id>.png`，地形 `assets/tiles/<tile_id>.png`，
  电缆 `assets/tiles/<tile_id>_<mask>.png`，机器 `assets/machines/<machine_id>_<frame>.png`；
- `assets/manifest.json` 是唯一的图片尺寸与物品图标映射来源，构建脚本会删除旧管线遗留的图片。

## 10. 人工覆盖与编辑器（v0.2.1 新增）

**覆盖优先级**：`assets/custom/<相对路径>.png` > `assets/<相对路径>.png` > 程序生成的占位图。
`Assets.resolve()` 负责这套顺序，`prune_stale()` 显式跳过 `custom/`。

| 工具 | 用途 | 需要什么 |
| --- | --- | --- |
| `tools/asset_studio.py` | tkinter 图形编辑器：点选切片、调色、实时预览、一键保存+重建 | 装 pygame 的 Python |
| `tools/asset_studio.py --selftest` | 无头自检，输出 `logs/studio_selftest.png` | 同上 |
| 游戏内 F10 | 重载素材缓存，改完文件立刻生效 | — |
| 游戏内 F11 | 在每格地块上标注它用的 Kenney 切片号 | — |
| DEBUG → 素材 页签 | 每张图的来源（custom / 生成）与切片号 | — |

编辑器写的是同一批数据文件（`sprite_overrides.json` / `palette.json`），**不直接改 PNG**：
PNG 永远是构建产物，这样才可复现、可进版本库、可回滚。

## 11. 缺图占位

`assets/items/_missing.png`：未知物品 id 的兜底图标（粉底 + 深色棋盘），依然由 Kenney 切片染色生成。
`Registry.icon_for()` 找不到 id 时返回它并只提示一次；`Assets.image()` 找不到文件时返回同风格的运行时占位图。
这条链路保证"渲染永远不抛异常"——v0.2.0 的闪退就是渲染里一次裸查表导致的。
