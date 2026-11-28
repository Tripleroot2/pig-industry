# 设计文档：猪工业 v0.1（LV → MV）

> 本文件把 GregTech Modern 的规则逐条映射到本原型，并明确标注哪些地方**故意简化**。
> 代码里对应实现：`pigindustry/energy.py`、`pigindustry/machines.py`、`data/*.json`。

## 1. 目标与范围

v0.1 是一个 2D 俯视角工厂原型，玩家从手搓工具开始，走到**能稳定用 MV（128V）电力驱动 MV 机器**为止。
不做的事（明确留到后续版本）：HV 及以上、多方块机器、管道/流体、变压器、矿车/物流、战斗与昼夜。

## 2. 电压体系（与 GT 完全一致）

| 等级 | 电压 V | 每安电流 VA | 机器内部缓冲 |
| --- | --- | --- | --- |
| ULV | 8 | 7 | V × 64 |
| LV | 32 | 30 | 2048 EU |
| MV | 128 | 120 | 8192 EU |
| HV | 512 | 480 | 32768 EU（仅数据，v0.1 无机器） |

- 机器缓冲 = `电压 × 64`（`voltage.json: buffer_multiplier`）。
- 一台发电机每 tick 只发 **1 安**，电压恒等于自身等级电压。
- 机器在缓冲低于 50% 时会优先拿到这一安（贴近 GT 的“低于 50% 再要一安”行为）。
- 电缆损耗是**减法**：`到达 EU = 电压 − Σ 每格损耗`。
- 两个官方文档例子直接写进了单元测试：
  - 32V 经 20 格锡线（1V/格）→ 12 EU/安（`tests/test_energy.py`）。
  - 128V 经 20 格退火铜线（1V/格）→ 108 EU/安。

## 3. 电力网络规则

1. **超压爆炸**：到达电压高于机器等级 → 机器直接炸毁（掉落机器 + 内部物品，计入 `world.stats['explosions']`）。
2. **电缆过压烧断**：电压高于电缆 `max_voltage` → 该段电缆像保险丝一样烧掉，掉落电缆物品，电力不再通过。
3. **过流发热**：同一条网络里安数超过 `max_amp` → 电缆热量累积，约 6 tick 后烧断（与 GT 的“先发热再熔断”一致）。
4. **电力不足不吞输入**：机器缓冲不够支付一次 EU/t 时进入“断电复位”（powerstall），进度归零、输入保留，40 tick 后重试。

## 4. 机器规则

- **过载（overclock）**：每高一级 → EU/t ×4，耗时 ÷2（`voltage.json: overclock`）。
  例：LV 电解配方 20 EU/t、300 tick，在 MV 电解机里变成 80 EU/t、150 tick。
- 机器配方只接受**等级 ≤ 自身等级**的配方（`Registry.recipes_for`）。
- 蒸汽锅炉：相邻必须有水，烧煤 1 个 → 200 tick × 20 蒸汽/t；蒸汽满 4000 停止烧煤。
- 蒸汽涡轮：相邻锅炉可直接“接管”蒸汽（本作简化，无管道）；每 tick 吃 20 蒸汽发 1 安。
- 能量缓冲器（`battery_buffer_lv`）：10 万 EU，纯储能，不发电。

## 5. 与 GregTech 的对应表

| 本作内容 | GT Modern 出处 | 说明 |
| --- | --- | --- |
| 电压/缓冲/过载 | `docs/RESEARCH-gregtech.md` | 数值原样抄录 |
| 研磨机 2 EU/t 400t，碎矿 ×2，14% 副产 | `OreRecipeHandler.java:127-143` | 一致 |
| 锻造锤 16 EU/t 10t | `OreRecipeHandler.java:114-125` | 本作简化为手搓板材（不消耗 EU） |
| 合金炉 7 EU/t + 压缩机 2 EU/t 300t | `MaterialRecipeHandler.java:369-390` | 一致 |
| 线材机 7 EU/t，耗时 = 质量 | `WireRecipeHandler.java:101-107,232-234` | 一致 |
| 土高炉 铁+2 煤 → 钢，1800t 无电 | `MachineRecipeLoader.java:189-205` | 一致（GT 是多方块，本作单方块） |
| LV 外壳 = 8 钢板 | `MetaTileEntityLoader.java:40-41` | 一致 |
| LV 机壳组装 16 EU/t 50t | `MachineRecipeLoader.java:982-996` | 组装机配方一致 |

## 6. 故意简化（都标了 `simplified` 语义）

| # | 简化内容 | GT 原状 | 原因 |
| --- | --- | --- | --- |
| S1 | 蒸汽靠“相邻”传递，无管道 | GT 需要管道/蒸汽仓 | v0.1 不做流体 |
| S2 | 钢用单方块土高炉 | GT 是多方块土高炉 | 单方块更容易上手 |
| S3 | 聚乙烯 → 橡胶片（树叶掉树脂→熔炉） | GT 石油化工链 | 石油链超出 LV |
| S4 | 只有 1× 电缆，无变压器 | GT 有 1x/2x/4x/8x/16x 与变压器 | 变压器留到 v0.2 |
| S5 | 铝链缩短为 铝土矿→碎矿→粉→LV 电解→铝粉→铝锭 | GT 是 MV 电解 + 冰晶石 | 为了让 LV 阶段闭环 |
| S6 | 电解铝 20 EU/t（GT 为 MV 120 EU/t） | `MaterialRecipeHandler` | 同上，且保证单台 LV 涡轮可带动 |
| S7 | 电炉固定 4 EU/t 100t | GT 按配方 | 教学用简化 |
| S8 | MV 机壳用铜线（非退火铜线） | GT 用退火铜线 | 减少一条必须先有电线机的链 |
| S9 | 组装机在 LV 可手搓 | GT 组装机为 LV 多方块 | 与 GT 一致，只是配方手工化 |
| S10 | 青铜 = 3 铜锭 + 1 锡锭 手搓 | GT 合金炉 | 让第一台锅炉不需要电 |
| S11 | 退火铜锭 = 石炉烧铜锭 | GT 电炉退火 | 让 MV 电缆在 LV 阶段可做 |

## 7. 美术管线

- 地形/物品/机器：`tools/build_assets.py` 程序化绘制，统一 32×32、1-bit 扁平风（2–3 个色阶 + 1px 描边）。
- Kenney 1-Bit Pack（16px 剪影，CC0）：最近邻 2× 放大到 32px，作为地形装饰覆盖层；切片映射见 `assets/raw/kenney-slice-map.json`，说明见 `docs/ASSETS.md`。
- 主角：用户手绘 32px 小猪 `assets/player/pig.png`（sha256 记录在 README）。
- 渲染：世界层 640×360 画到 32px 瓦片，再 2× 放大到 1280×720；UI 以原生 1280×720 绘制，保证中文清晰。

## 8. 存档格式

`saves/slot1.json`（已 gitignore），`version: 1`：
瓦片矩阵（字符串行）、机器（含缓冲/蒸汽/进度/输入输出）、容器、熔炉、掉落物、玩家（位置/朝向/背包）。
版本不匹配会抛 `ValueError`，避免旧档被误读。

## 9. 验收（v0.1 Definition of Done）

1. `python -m unittest discover -s tests -t tests` 全绿。
2. `python -m pigindustry --headless --scenario demo --ticks 600` 全 `PASS`（电力、研磨、电炉、组装、MV 电解、画面）。
3. `tests/test_chain.py`：从挖矿一路走到 MV 电解机产出铝粉。
4. 资产自检 `python tools/check_assets.py` 通过（需 Pillow 的 Python）。
