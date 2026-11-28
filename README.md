# 猪工业（Pig Industry）

一个受 [GregTech-Modern](https://github.com/GregTechCEu/GregTech-Modern) 规则启发的
**2D 走格子 + 同步回合制**像素工厂原型：俯视视角、32px 像素图、Minecraft 风格的方块/背包/合成台，
以及 GregTech 式的电压分级、线缆压降、机器超频与过压爆炸。当前版本 **v0.2.0**，只覆盖 LV → MV。

- 技术栈：Python 3.12 + pygame 2.6.1（纯 Python，可无头跑自动化验收）
- 玩法：**你走一格 / 挖一下 / 放一块 / 合成一次 = 1 回合**；回合结束时机器与电网推进 5 个逻辑 tick
- 主角：你手绘的 32×32 小猪（`assets/player/pig.png`）
- 素材：**全部来自 Kenney 1-Bit Pack**（CC0）——16px 切片染色/叠加后最近邻放大到 32px，没有程序化绘制
- 规模：92 个物品、20 种地形（含 3 种电缆 ×16 连线掩码）、13 台机器、145 条配方、189 张 32px 图
- 版本管理：GitHub [Tripleroot2/pig-industry](https://github.com/Tripleroot2/pig-industry)，见 [docs/VERSIONING.md](docs/VERSIONING.md)

## 快速开始

```powershell
# 1. 安装依赖（只需一次）
python -m pip install -r requirements.txt

# 2. 运行
python -m pigindustry
# 或双击 run_game.bat
```

要求：Windows + Python 3.10 以上（开发环境 3.12.10）。首次运行会生成 `saves/slot1.json`。

### 自动化验收

```powershell
# 74 项单元测试 + 端到端 LV→MV 链路（约 45 秒；需要 pygame 的 Python）
python -m unittest discover -s tests -t tests
# 或：python -m pytest -q

# 无头跑工厂场景并输出 PASS/FAIL 与截图（无需显示器）
python -m pigindustry --headless --scenario demo  --ticks 600 --shots docs/screenshots
python -m pigindustry --headless --scenario gui   --ticks 600 --shots docs/screenshots
python -m pigindustry --headless --scenario debug --ticks 600 --shots docs/screenshots

# 素材自检（需要 Pillow：用 DSH 自带 Python，路径见 docs/ASSETS.md）
& "C:\Users\Oalwl\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" tools/check_assets.py
```

无头参数：`--seed N` 换世界、`--new` 忽略存档、`--save PATH` 指定存档、`--autoquit N` 跑 N 帧后退出（真窗口冒烟）。
`--ticks` 在工厂场景里按 **5 tick = 1 回合** 换算成回合数。

## 操作

| 按键 | 作用 |
|---|---|
| WASD / 方向键 | 向四方向走 **一格**（消耗 1 回合） |
| 小键盘 7 / 9 / 1 / 3 | 斜走一格（要求两侧正交格都可通行） |
| 空格 | 原地等待 1 回合 |
| 鼠标左键 | 挖一下（草/土/木板/火把 1 下，石/木 2 下，矿 3 下） |
| 鼠标右键 | 交互（机器/箱子/合成台/熔炉；放置手持方块或机器，消耗 1 回合） |
| E | 背包 |
| 1–9 / 滚轮 | 选择快捷栏（开局工具就在快捷栏里） |
| R | 旋转待放置的机器/方块 |
| Q | 丢弃手持物品 |
| Z | 世界缩放 1× / 2× |
| F1 | 帮助与按键表 |
| F5 / F9 | 手动存档 / 读档 |
| Esc | 暂停菜单 |
| 顶部 **DEBUG** 按钮 | 调试面板：生成物品、放置地块、生成机器、查看运行日志 |

**免费操作（不消耗回合）**：打开/关闭任何界面、悬停查看信息、旋转、缩放、存读档、DEBUG 操作。
撞墙的移动不消耗回合，只有真正走成一格才结束回合。

## 界面信息

- **右上角悬停面板**：鼠标所指地块的实时文字说明——地形名与 id、是否实心/液体/矿石、所需工具、
  掉落物、可交互方块、旁边的水源；指向机器时显示等级、朝向、状态、电量、配方进度与输入/输出；
  指向电缆时显示额定电压/电流、压降与四方向连接情况；同格有掉落物或手上有物品也会列出。
- **顶部 DEBUG 按钮**：四个页签
  - **物品**：左键获得 64 个（悬停显示名称）；
  - **地块**：左键选中，然后在地面左键放置（不消耗背包物品，仍算 1 回合）；
  - **机器**：左键获得 1 台机器物品，右键放置；
  - **日志**：最近 16 条运行日志（机器完成配方、断电复位、爆炸、挖矿、放置、合成、调试操作）。
  日志是 `world.logs` 环形缓冲（400 条），每条带回合号。

## 玩法目标（v0.2）

1. 用快捷栏里的镐子挖铜、锡、铁、铝土、煤、红石；
2. 手搓合成台 + 石炉，把矿石烧成锭、树叶树脂烧成橡胶；
3. 搭 **土高炉**（8 圆石 + 4 煤）把铁锭 + 煤烧成钢；
4. 靠手搓做出第一套 LV 机器（钢板→机壳→外壳→马达→研磨机/电炉/线材机）；
5. 搭 **蒸汽锅炉 + 蒸汽涡轮**（锅炉要相邻水格、烧煤）给机器供电，铺锡电缆；
6. 研磨 → 电解铝土粉 → 烧成铝锭 → 焊出 **MV 机壳 / MV 涡轮 / MV 电解机**；
7. **给 MV 电解机通上 128V 电并跑出铝粉** —— v0.1 的目标，现在仍然成立。

注意：这是游戏，不是 Forge mod；GregTech 的数值规则被尽量保留，但多方块/管道/变压器等按
[docs/DESIGN.md](docs/DESIGN.md) 的简化处理；v0.2 的回合制与调试界面也在该文档第 7、8 节。

## 版本与文档

- `v0.1.0`：LV→MV 实时移动原型（已完成并推送）
- `v0.2.0`：网格同步回合制 + 全 Kenney 切片素材 + 悬停信息 + DEBUG 面板（当前）
- 文档：[DESIGN](docs/DESIGN.md) · [ASSETS](docs/ASSETS.md) · [DEVLOG](docs/DEVLOG.md) ·
  [VERSIONING](docs/VERSIONING.md) · [GregTech 研究笔记](docs/RESEARCH-gregtech.md)
- 验收截图：`docs/screenshots/demo.png`、`gui.png`、`gui_window.png`、`debug_panel.png`、
  `debug_hover.png`、`debug_log.png`、`contact_sheet.png`

## 已知限制

- 没有怪物/战斗/饥饿，回合制只用于玩家行动与机器推进；
- 不支持手机/手柄，无音效；
- 存档 `saves/`、GregTech 参考源码 `reference/`、Kenney 压缩包不入库（见 `.gitignore`）；
- 旧 v1 存档可读入，回合数按 0 处理。
