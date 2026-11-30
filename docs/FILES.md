# 文件地图：每个 .py 是干什么的

项目一共 **46 个 `.py`**：游戏本体 19、开发工具 9、测试 18。
本页回答两个问题：**这个文件管什么**、**我想改 X 应该动哪个文件**。

> 想改素材/界面 → 看 [EDITING-ASSETS.md](EDITING-ASSETS.md)；想懂设计取舍 → 看 [DESIGN.md](DESIGN.md)。

---

## 0. 三个目录的分工

| 目录 | 是什么 | 游戏运行时会加载吗 |
| --- | --- | --- |
| `pigindustry/` | 游戏本体 | **会** |
| `tools/` | 离线工具：生成素材、检查、编辑器 | 不会（`asset_studio.py` 只在编辑器里跑） |
| `tests/` | 自动化测试 | 不会 |

`data/` 是纯数据（10 个 JSON），`assets/` 是生成出来的图，`docs/` 是文档，`logs/` 是崩溃报告。

---

## 1. 游戏本体 `pigindustry/`（19 个）

### 入口与配置

| 文件 | 干什么 |
| --- | --- |
| `__init__.py` | 版本号 `__version__`（改版本只动这里） |
| `__main__.py` | `python -m pigindustry` 的入口，三行 |
| `config.py` | 全局常量与路径：窗口尺寸、`TILE=32`、`TICKS_PER_TURN=5`、挖掘次数表、`UI_*` 文字颜色、`LOGS`/`SAVES`/`ASSETS` 路径 |

### 主循环

| 文件 | 干什么 |
| --- | --- |
| `app.py` | **最大的一个（638 行）**：主循环、键盘鼠标、挖矿/放置/交互、开窗关窗、回合推进、无头模式、崩溃兜底（`guard()`/`show_crash_screen()`）、`--report` 参数。改"操作手感"多半在这里 |
| `scenarios.py` | 5 个无头验收场景：`demo`（默认工厂）、`gui`（界面）、`debug`（调试面板）、`crash`（挖遍所有地块）、`assets`（custom 覆盖与 F10 重载） |

### 世界与玩法

| 文件 | 干什么 |
| --- | --- |
| `world.py` | 世界状态：地块读写、掉落物、箱子、石炉、机器放置/拆除、`tick()`、回合推进、`break_tile()`、`TILE_AFTER_BREAK` |
| `worldgen.py` | 固定种子的地形与矿脉生成 |
| `player.py` | 玩家：格子步进、朝向、背包、手持物、走路动画 |
| `items.py` | 物品堆 `ItemStack` 与格子容器 `Inventory`（45 格，快捷键 36–44） |
| `machines.py` | 单方块机器逻辑：能量缓冲、超频、断电复位、蒸汽锅炉/涡轮 |
| `energy.py` | 电网：电缆 BFS、按格压降、过流熔断、过压爆炸 |
| `registry.py` | 把 `data/*.json` 解析成强类型对象；安全查表 `icon_for()`；读 `sprite-map` |

### 显示

| 文件 | 干什么 |
| --- | --- |
| `render.py` | 世界层（640×360 放大 2×）+ HUD + 悬停面板 + F11 切片标注 |
| `ui.py` | 所有窗口：背包 / 箱子 / 熔炉 / 合成台 / 机器 / 帮助 / 暂停 / **调试面板（六个页签）** |
| `info.py` | 悬停文字（纯函数，不依赖 pygame，方便测试） |
| `assets.py` | 图片与字体缓存；`assets/custom/` 优先；F10 重载；缺图占位 |

### 支撑

| 文件 | 干什么 |
| --- | --- |
| `save.py` | JSON 存档读写，带格式版本（现在 v2，能读 v1） |
| `logs.py` | 崩溃报告与会话日志：`capture()` 写 `logs/crash-*.txt/.json/.png` |
| `spritepolicy.py` | 选片规则（覆盖率/实心度/宽高比 + 哈希确定性 + 覆盖优先）。**构建脚本、编辑器、测试三方共用**，零第三方依赖 |

---

## 2. 开发工具 `tools/`（9 个）

> 全部是离线工具，游戏运行时不会加载。

| 文件 | 干什么 | 需要 Pillow |
| --- | --- | --- |
| `asset_studio.py` | **素材工作室**：图形界面点选切片、取色器调色、实时预览、保存并重建。`--selftest` 无头自检、`--smoke MS` 窗口冒烟 | 否 |
| `build_assets.py` | 从两张 Kenney 图生成**全部** PNG + `manifest.json` + `sprite-map.json` | 是 |
| `check_assets.py` | 校验生成结果：尺寸、电缆 16 掩码、palette 覆盖、切片映射是否齐全 | 是 |
| `contact_sheet.py` | 把所有素材拼成一张带标签和切片号的总览图（给人看） | 是 |
| `preview_assets.py` | 单张图审计：尺寸、颜色数、ASCII 预览 | 是 |
| `preview_ascii.py` | 任意 PNG → 终端 ASCII（没有图像能力时用来"看"图） | 是 |
| `slice_map.py` | 导出 `assets/raw/kenney-slice-map.json`：1078 格切片的尺寸/覆盖率索引 | 是 |
| `tilescan.py` | 生成 `docs/screenshots/tilesheet_colormap.txt`：哪一格是什么形状的文字地图 | 是 |
| `tileclusters.py` | 按轮廓把切片聚类，输出 `tile_clusters.txt`，用于挑代表性切片 | 是 |

**为什么有的要 Pillow？** 游戏只需要 pygame 读写 PNG，但生成脚本要做裁剪/合成/缩放，用 Pillow 更省事。
编辑器故意不依赖 Pillow——它用 pygame 读写图片，保证"编辑器看到的就是游戏里的"。

---

## 3. 测试 `tests/`（18 个）

| 文件 | 测什么 | 数量 |
| --- | --- | --- |
| `helpers.py` | **不是测试**：共享夹具（注册表缓存、平面世界、合成求解器） | — |
| `test_data.py` | 数据完整性：配方/机器引用的 id 都存在；**每个地块掉落必须是物品** | 11 |
| `test_energy.py` | 电压/电流/压降/熔断/过压爆炸符合 GregTech 规则 | 8 |
| `test_machines.py` | 缓冲、超频、断电复位、配方完成 | 7 |
| `test_inventory.py` | 堆叠与格子容器 | 5 |
| `test_save.py` | 存档往返、版本兼容 | 5 |
| `test_assets.py` | 图片尺寸/映射/掩码/palette（不依赖 Pillow，直接读 PNG 头） | 11 |
| `test_worldgen.py` | 同种子同世界 | 6 |
| `test_turns.py` | 回合引擎：走格、撞墙免费、5 tick/回合 | 7 |
| `test_info.py` | 悬停文字内容 | 8 |
| `test_debug.py` | 日志环形缓冲与调试钩子 | 4 |
| `test_crafting_ui.py` | 合成台消耗与扣回合 | 2 |
| `test_chain.py` | 端到端：手工工具 → 钢 → LV 供电 → 铝 → MV 机器 | 1 |
| `test_crash.py` | 崩溃报告生成、去重、内容完整 | 7 |
| `test_drops.py` | **回归**：挖草闪退不再复现；非法掉落被拒；图标查表不抛异常 | 7 |
| `test_spritepolicy.py` | 选片确定性、覆盖优先、非法覆盖被忽略 | 13 |
| `test_asset_studio.py` | 编辑器模型层：每个目标能解析切片、覆盖往返、颜色往返 | 9 |

合计 **111 项**。跑法：

```powershell
python -m pytest -q
# 或
python -m unittest discover -s tests -t tests
```

---

## 4. 数据文件 `data/`（10 个）

| 文件 | 内容 |
| --- | --- |
| `items.json` | 93 个物品（id/中文名/图标形状与材料/堆叠/可放置成什么） |
| `tiles.json` | 20 种地块（实心/液体/需要工具/掉落/贴图/GUI） |
| `machines.json` | 13 台机器（等级/颜色/配方类型/容量） |
| `recipes.json` | 机器配方 + 手搓配方 + 熔炉配方 |
| `materials.json` | 22 种材料及其颜色（同形状不同色靠它） |
| `voltage.json` | 电压/电流表、缓冲倍数、超频系数 |
| `cables.json` | 3 种电缆的耐压与线损 |
| `worldgen.json` | 地图尺寸、种子、矿脉与池塘参数 |
| `palette.json` | **配色**：地形主色/覆盖色、UI 配色、物品形状默认色 |
| `sprite_overrides.json` | **换图**：键 → Kenney 切片号 |

---

## 5. 根目录与文档

| 文件 | 干什么 |
| --- | --- |
| `run_game.bat` | 双击开始游戏；异常退出时提示 `logs/` 里最新报告 |
| `run_asset_studio.bat` | 双击打开素材工作室；缺 pygame/tkinter 会说明原因 |
| `requirements.txt` | 依赖（只有 pygame） |
| `docs/DESIGN.md` | 设计：电压/电网/机器/回合制规则 |
| `docs/ASSETS.md` | 素材管线原理：切片怎么选、怎么染色 |
| `docs/EDITING-ASSETS.md` | **改素材/UI 的操作手册** |
| `docs/FILES.md` | 本页：文件地图 |
| `docs/DEVLOG.md` | 每轮开发日志（含踩坑） |
| `docs/VERSIONING.md` | 版本与发布流程 |
| `docs/RESEARCH-gregtech.md` | GregTech-Modern 源码研究笔记 |

---

## 6. 我想改 X，该动哪个文件

| 我想…… | 动这里 |
| --- | --- |
| 换某张图 / 改配色 / 换 UI 底色 | **不用改代码**：`tools/asset_studio.py` 或 `assets/custom/`，见 [EDITING-ASSETS.md](EDITING-ASSETS.md) |
| 界面文字颜色 | `pigindustry/config.py` 的 `UI_TEXT` / `UI_TEXT_DIM` / `UI_ACCENT` |
| 窗口大小、格子尺寸、动画帧率 | `pigindustry/config.py` |
| 挖掘需要几下 | `pigindustry/config.py` 的 `MINING_HITS` / `DEFAULT_MINING_HITS` |
| 一回合到底跑几个 tick | `pigindustry/config.py` 的 `TICKS_PER_TURN`（改大更慢、更"厚重"） |
| 加物品 | `data/items.json`（+ 需要时 `palette.json` 补形状色） |
| 加地形 | `data/tiles.json` + `data/palette.json` 的 `terrain` |
| 加机器 | `data/machines.json` + `data/items.json` 里给它一个物品形态 + `data/recipes.json` |
| 改配方 | `data/recipes.json` |
| 改电压/线损/超频 | `data/voltage.json`、`data/cables.json` |
| 改地图生成 | `data/worldgen.json` |
| 改操作按键 | `pigindustry/app.py` 的 `handle_event()` 与 `MOVE_KEYS` |
| 改悬停显示的内容 | `pigindustry/info.py` |
| 改窗口布局 | `pigindustry/ui.py` |
| 加一个无头验收场景 | `pigindustry/scenarios.py` 里加一个 `elif name == "xxx":` |
| 改崩溃报告内容 | `pigindustry/logs.py` 的 `snapshot()` |
| 改选片规则（哪种形状用哪类切片） | `pigindustry/spritepolicy.py` 的 `SHAPE_RULES` |
| 加一张新素材进管线 | `tools/build_assets.py` + `pigindustry/spritepolicy.py` |

> 改完 `data/` 里的东西如果涉及图，记得跑一次 `python tools/build_assets.py`（或在素材工作室里点"重新生成素材"）。