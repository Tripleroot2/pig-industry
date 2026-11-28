# 素材管线（16px → 32px）

本作所有可见像素都是 **32×32**。没有任何运行期缩放——16px 源素材在构建阶段就放大好了。

## 1. 来源

| 素材 | 来源 | 许可 | 处理 |
| --- | --- | --- | --- |
| 地形装饰 | Kenney 1-Bit Pack 的 `Tilesheet/colored-transparent.png` | CC0-1.0 | 16px 剪影 → 最近邻 2× → 32px 覆盖层 |
| 地形底图、物品图标、机器、电缆、粒子 | 本仓库 `tools/build_assets.py` 程序化绘制 | 本项目 | 直接 32×32 |
| 主角小猪 | 用户手绘 `C:\Users\Oalwl\Downloads\猪.png` | 用户所有 | 原样复制为 `assets/player/pig.png`（未改色、未重绘） |
| 中文字体 | 系统 `C:\Windows\Fonts\msyh.ttc` | 随系统 | 运行时加载，**不随仓库分发** |

Kenney 原始包保存在仓库根目录 `kenney_1-bit-pack/`（未改动，见第 1 轮提交）。

## 2. 为什么是 1-bit 剪影 + 程序化

Kenney 的 1-Bit Pack 每个格子其实是**单色剪影**（透明底 + 一种颜色的实心形状），不是多色贴图。
直接拿来当方块会显得很空，所以本项目：

1. 用程序化底图（草地/泥土/石头/水/矿石）保证 20 种地形瓦片有稳定可读的纹理；
2. 用 Kenney 剪影作为**装饰覆盖层**（草簇、石斑、水波纹），统一染成地形主色；
3. 物品/机器全部程序化绘制，风格与剪影一致（2–3 个色阶 + 1px 深色描边）。

这样 32px 下既保留了 Kenney 的形状语言，又不会出现"一格一个色块"的廉价感。

## 3. 切片映射

`assets/raw/kenney-slice-map.json` 由 `tools/slice_map.py` 生成，记录了：

- 网格参数：49 列 × 22 行、源格 16px、步进 17px（含 1px 间隔）；
- 1077 个非空切片的 `rect`（源坐标）、主色 `color`、覆盖率 `coverage`；
- 许可与上游链接。

覆盖率用来筛选"够小、适合当点缀"的切片（构建脚本取 3%–40%），避免整块实心图形糊住地形。

## 4. 构建与校验

需要 **Pillow**。DSH 自带运行时已含 Pillow（系统 Python 没有）：

```powershell
# 生成全部 157 张图 + manifest
& "C:\Users\Oalwl\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" tools/build_assets.py

# 校验尺寸/存在性/物品图标/机器帧
& "...\python.exe" tools/check_assets.py
# asset check ok: 157 images, 92 items, 20 tiles, 13 machines
```

输出：

- `assets/manifest.json`：每张图的宽高、物品 id → 图标路径映射；
- `assets/items/*.png`：92 个物品图标（含 13 台机器）；
- `assets/machines/*_0.png` / `*_1.png`：每台机器两帧（运行中交替，做动画）；
- `assets/tiles/*.png`：20 种地形；
- `assets/ui/panel.png`：UI 面板九宫格底图。

## 5. 命名约定

- 文件名 **全部 ASCII**（工作区路径含中文，避免编码问题）；
- 机器 = `assets/machines/<machine_id>_0.png`、`_1.png`；
- 物品 = `assets/items/<item_id>.png`；
- 地形 = `assets/tiles/<tile_id>.png`。

## 6. 视觉验收

模型无法直接看图，因此用两种方式验证：

1. `tools/contact_sheet.py` 生成带标签的拼图 `docs/screenshots/contact_sheet.png`，**需要人类肉眼确认**；
2. `tools/preview_ascii.py` 把截图转成 ASCII，供自动化断言颜色/亮度/非空（见 `tests/test_assets.py` 与无头场景）。

## 7. 扩展新素材

1. 在 `data/items.json` / `data/tiles.json` / `data/machines.json` 里加条目；
2. 在 `tools/build_assets.py` 的图形组合里补对应 shape（物品形状：`ingot/plate/dust/crushed/wire/cable/gear/rod/machine/...`）；
3. 跑 `build_assets.py` + `check_assets.py`；
4. 跑 `tests/test_assets.py` 与 `python -m pigindustry --headless --scenario demo`。
