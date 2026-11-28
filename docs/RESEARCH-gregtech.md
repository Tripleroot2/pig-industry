# GregTech-Modern 源码研读笔记

本地参考副本：`reference/GregTech-Modern`（浅克隆，1.20.1 分支）
- 克隆命令：`git clone --depth 1 --branch 1.20.1 https://github.com/GregTechCEu/GregTech-Modern.git reference/GregTech-Modern`
- 本次记录时的 HEAD：`e2b40991fa2c0a6a86653b3ce7a3a42539397258`（"fix the spooler textures being located at the wrong path (#5714)"）
- 刷新：`git -C reference/GregTech-Modern fetch --depth 1 origin 1.20.1` 后 `git -C reference/GregTech-Modern reset --hard FETCH_HEAD`
- 该目录已被 `.gitignore` 忽略，不入库（约 25MB 工作树）。

路径均相对 `reference/GregTech-Modern/`。

## 1. 电压分级（`src/main/java/com/gregtechceu/gtceu/api/GTValues.java`）

```java
public static final long[] V = { 8, 32, 128, 512, 2048, ... };
public static final int[]  VA = { 7, 30, 120, 480, 1920, ... };  // 去掉线损余量的配方 EU/t
public static final int[]  VH = { 4, 16, 64, 256, ... };          // V/2
ULV=0 LV=1 MV=2 HV=3 EV=4 IV=5 ...
```

本项目使用（v0.1 只开放 LV/MV）：

| 等级 | 索引 | 电压 V | 配方参考 VA | 状态 |
|---|---|---|---|---|
| ULV | 0 | 8 | 7 | 仅数据，不开放 |
| LV | 1 | 32 | 30 | 开放 |
| MV | 2 | 128 | 120 | 开放 |
| HV | 3 | 512 | 480 | 仅数据，不开放 |

## 2. 机器规则（`docs/content/Gameplay/Electricity/Machines.md`）

- 单方块机器的能量缓冲 = **电压 × 64 EU**。
- 机器只接受 **1A**、电压不超过自身等级的电；收到高于自身等级的电会 **爆炸**。
- 缓冲 < 50% 且正在跑配方时，会再要 **1A**（即最多 2A）。
- 超频：机器等级高于配方等级时，每高一级 **EU/t ×4、时长 ÷2**（总能耗 ×2）。
- 断电（powerstall）：运行中能量不足 → **进度清零**，空转几秒后再试；**不吞输入**。
- 发电机每 tick 固定输出 **1A @ 自身电压**，不输出"半个安培"。
- 变压器：1A 高一级电压 ⇄ 4A 本级电压（软锤切换升降）；v0.1 未实现，见 DESIGN.md。

## 3. 线缆（`docs/content/Gameplay/Electricity/Cables-and-Transformers.md`）

- 每种线缆有：最大电压、最大电流、**每格每安培压降**、是否需要绝缘。
- 电压超过线缆上限 → 该段 **熔断销毁**（低压机器受保护）。
- 电流超限 → 发热 → 绝缘烧毁 → 起火销毁（本项目简化为"热量达到阈值即烧毁"）。
- 压降是**逐格相减**。文档原例：
  - 32V×16A 走 20 格 16x 锡线（1V/格）→ 12V×16A（32−20=12）
  - 128V×4A 走 20 格 4x 退火铜线（1V/格）→ 108V×4A（128−20=108）
  这两个例子已写成单元测试（`tests/test_energy.py`）。
- 锡线：LV(32V)、1A、1V/格；退火铜线：MV(128V)、1A、1V/格（4x/16x 为并线，v0.1 未实现）。

## 4. 机器与配方锚点（文件:行）

| 内容 | 数值 | 出处 |
|---|---|---|
| 矿石研磨 | 2 EU/t、400 tick、碎矿 ×2（oreMultiplier）+ 14% 副产物 | `data/recipe/generated/OreRecipeHandler.java:127-143` |
| 锻造锤碎石 | 16 EU/t、10 tick | 同上 `:114-125` |
| 压缩机（原矿块） | 2 EU/t、300 tick、9 原矿 → 1 块 | 同上 `:235-238` |
| 压缩机（锭→块） | 2 EU/t、300 tick | `data/recipe/generated/MaterialRecipeHandler.java:386-390` |
| 线材机（锭→2 线） | EUt = VA[ULV]=7（常见金属）、时长 = 材料质量(mass) | `data/recipe/generated/WireRecipeHandler.java:101-107, 232-234` |
| 合金炉模具 | EUt = VA[ULV]=7、时长 = mass | `MaterialRecipeHandler.java:369-384` |
| 土高炉炼钢 | 铁锭 + 2 煤 → 钢锭 + 2 小堆黑灰、1800 tick、**不耗电**（多方块，本项目简化为单方块） | `data/recipe/misc/MachineRecipeLoader.java:189-205` |
| LV 机器外壳（Casing） | 合成：8 钢板（3×3 中间留空） | `data/recipe/misc/MetaTileEntityLoader.java:40-41` |
| LV 机器框架（Hull） | 组装机：LV Casing + 2 锡线 + 288mB 聚乙烯、16 EU/t、50 tick | `data/recipe/misc/MachineRecipeLoader.java:986-989` |
| LV 机器 | 组装机：Hull + 部件（`HULL[LV].asStack()`） | `data/recipe/misc/MetaTileEntityMachineRecipeLoader.java:68-71` |

## 5. 本项目的取舍（逐条写进 DESIGN.md）

1. 聚乙烯（Polyethylene）需要石油化工，v0.1 用**橡胶片**替代（橡胶来自橡胶树的粘性树脂）。
2. 只有 1x 线缆；2x/4x/16x 并线与变压器不做（v0.2）。
3. 电力熔炉配方取 **4 EU/t、100 tick**（GT 里由原版熔炼配方自动生成，本项目直接转录为固定值）。
4. 蒸汽用"相邻传输"代替管道（锅炉相邻涡轮），蒸汽量按 20 mB/t（LV）/80 mB/t（MV）设定。
5. 多方块（土高炉、大型蒸汽涡轮）简化为单方块，数值保留 1800 tick 等。
6. 铝链简化：铝土矿 → 研磨 → 铝土粉 → 电解机(MV) → 铝粉 → 电炉 → 铝锭（GT 实际要氧化铝+电解+EBF）。
