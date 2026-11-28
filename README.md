# 猪工业（Pig Industry）

一个受 [GregTech-Modern](https://github.com/GregTechCEu/GregTech-Modern) 规则启发的 **2D 像素工厂原型游戏**：
俯视视角、32px 像素图、Minecraft 风格的方块/背包/合成台，以及 GregTech 式的电压分级、线缆压降、
机器超频与过压爆炸。本版本（v0.1）**只覆盖 LV → MV** 阶段。

- 技术栈：Python 3.12 + pygame 2.6.1（纯 Python，可无头跑自动化验收）
- 主角：你手绘的 32×32 小猪（`assets/player/pig.png`）
- 世界素材：Kenney 1-Bit Pack（CC0），构建期 16px → 32px 最近邻放大
- 规模：92 个物品、20 种地形、13 台机器、145 条配方、157 张 32px 图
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
# 47 项单元测试 + 端到端 LV→MV 链路（约 45 秒）
python -m unittest discover -s tests -t tests

# 无头跑工厂场景并输出 PASS/FAIL 与截图（无需显示器）
python -m pigindustry --headless --scenario demo --ticks 600 --shots docs/screenshots
python -m pigindustry --headless --scenario gui  --ticks 600 --shots docs/screenshots

# 素材自检（需要 Pillow：用 DSH 自带 Python，路径见 docs/ASSETS.md）
& "C:\Users\Oalwl\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" tools/check_assets.py
```

无头参数：`--seed N` 换世界、`--new` 忽略存档、`--save PATH` 指定存档、`--autoquit N` 跑 N 帧后退出（真窗口冒烟）。

## 操作

| 按键 | 作用 |
|---|---|
| WASD | 移动 |
| 鼠标左键 | 挖方块 / 点机器打开界面 |
| 鼠标右键 | 交互（开机器、箱子、合成台、熔炉）/ 放置手持方块 |
| E | 背包 |
| 1–9 / 滚轮 | 选择快捷栏 |
| R | 旋转待放置的机器/方块 |
| Q | 丢弃手持物品 |
| Z | 世界缩放 1× / 2× |
| F1 | 帮助与按键表 |
| F5 / F9 | 手动存档 / 读档 |
| Esc | 暂停菜单 |

## 玩法目标（v0.1）

1. 用镐子挖铜、锡、铁、铝土、煤、红石；
2. 手搓合成台 + 石炉，把矿石烧成锭、树叶树脂烧成橡胶；
3. 搭 **土高炉**（8 圆石 + 4 煤）把铁锭 + 煤烧成钢；
4. 靠手搓做出第一套 LV 机器（钢板→机壳→外壳→马达→研磨机/电炉/线材机）；
5. 搭 **蒸汽锅炉 + 蒸汽涡轮**（锅炉要相邻水格、烧煤）给机器供电，铺锡电缆；
6. 研磨 → 电解铝土粉 → 烧成铝锭 → 焊出 **MV 机壳 / MV 涡轮 / MV 电解机**；
7. **给 MV 电解机通上 128V 电并跑出铝粉** —— v0.1 完成。

注意：这是游戏，不是 Forge mod；GregTech 的数值规则被尽量保留，但多方块/管道/变压器等按 [docs/DESIGN.md](docs/DESIGN.md)
第 6 节的 11 条简化处理。

## 目录

```
pigindustry/   游戏源码（循环、渲染、世界、电力、机器、界面、存档、验收场景）
data/          电压/材料/物品/地形/电缆/机器/配方/世界生成（JSON，可直接改）
assets/        157 张 32px 素材 + manifest + Kenney 切片映射
tools/         素材构建、切片映射、ASCII 预览、拼图、素材校验
tests/         47 项单元测试 + 端到端链路
docs/          设计、调研、素材、版本管理、开发日志
reference/     GregTech-Modern 源码（本地参考，不入库）
kenney_1-bit-pack/  Kenney 原始素材包（CC0，未改动）
```

## 素材与许可

- **Kenney 1-Bit Pack**：CC0 1.0，作者 Kenney（www.kenney.nl）。原包 16px，本项目构建期最近邻放大到 32px；
  原包保留在 `kenney_1-bit-pack/`，未改动。切片用法见 [docs/ASSETS.md](docs/ASSETS.md)。
- **主角小猪**：用户手绘 32×32 像素图，原文 `C:\Users\Oalwl\Downloads\猪.png`
  （sha256 `b3799a7ed30a9974552c1613c5f8aa6f6b8bd411825a37f984ee801616a18672`），未改色未重绘。
- **字体**：运行时加载系统微软雅黑（`C:\Windows\Fonts\msyh.ttc`），**不随仓库分发**；缺失时退回英文。
- **GregTech-Modern**：仅作本地参考（`reference/` 被 git 忽略），没有复制其代码进本仓库。

## 文档

- [docs/DEVLOG.md](docs/DEVLOG.md) — 每轮对话改了什么（新增/修改/删除）+ 踩坑记录，调试先看这里
- [docs/DESIGN.md](docs/DESIGN.md) — 玩法与数值设计、与 GregTech 的逐条映射和简化
- [docs/RESEARCH-gregtech.md](docs/RESEARCH-gregtech.md) — GregTech 源码研读笔记（含文件:行号）
- [docs/ASSETS.md](docs/ASSETS.md) — 16→32px 素材管线、切片映射、构建命令
- [docs/VERSIONING.md](docs/VERSIONING.md) — 分支、提交信息、tag、回滚、密钥约定

## 状态

**v0.1.0**：LV→MV 链路可通关、47 项测试全绿、两个无头场景全 PASS。
HV 及以上、多方块、管道流体、变压器、音效、联机不在本版本范围（见 DESIGN.md 的"后续"）。