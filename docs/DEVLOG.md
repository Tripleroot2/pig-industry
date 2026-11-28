# 开发日志（DEVLOG）

> 约定：**每轮对话结束前必须新增一节**，写清楚这一轮删了什么、改了什么、加了什么、为什么。
> 调试时先看最新一节与"已知问题"。


## 第 2 轮 · 2026-11-28（LV→MV 原型落地）

### 本次目标
按对话要求：把 GregTech-Modern 源码拉到本地参考夹、参考其电压/机器设计、用 32px 素材与小猪主角做一个
只覆盖 LV→MV 的可玩原型，并把改动纳入 GitHub 版本管理。

### 新增（全部是新文件）

**游戏本体 `pigindustry/`（13 个模块）**
- `app.py` 主循环 / 无头模式 / 三套验收场景；`render.py` 世界层 640×360 → 2× 放大 + 原生 1280×720 UI；
- `world.py` 瓦片、掉落物、石炉、破坏/放置；`worldgen.py` 固定种子地表 + 矿脉；
- `energy.py` 电缆网络（BFS 选最饥饿机器、按格扣压降、过压炸机、过流熔断）；
- `machines.py` 单方块机器（缓冲/超频/断电复位/蒸汽锅炉/涡轮/储电）；
- `registry.py` 把 `data/*.json` 解析成强类型定义；`items.py` 背包（45 格，快捷栏 36–44）；
- `player.py` 移动/碰撞/手持；`save.py` 版本化 JSON 存档；`ui.py` 背包/箱子/熔炉/合成台/机器界面；
- `scenarios.py` `demo` 与 `gui` 验收脚本（含 ASCII 对比）；`assets.py` 图片/字体缓存与面板绘制；
- `config.py` 常量；`__main__.py` 入口。

**数据 `data/`（7 个 JSON，可直接改）**
- `voltage.json`（V=8/32/128/512、VA=7/30/120/480、缓冲 ×64、超频 ×4 / ½、断电 40 tick）；
- `materials.json` 22 种材料；`items.json` 92 个物品（含 13 台机器的物品形态）；
- `tiles.json` 20 种地形；`cables.json` 3 种电缆（锡 32V/1 损、铜 32V/2 损、退火铜 128V/1 损）；
- `machines.json` 13 台机器；`recipes.json` 机器配方 17+13+6+2+6+22+1+1、手搓 61、熔炉 16；
- `worldgen.json` 矿脉与池塘参数。

**素材 `assets/`**
- `tools/build_assets.py` 程序化生成 157 张 32×32 图（92 物品图标 + 20 地形 + 13 机器×2 帧 + UI 面板）；
- `tools/slice_map.py` → `assets/raw/kenney-slice-map.json`（Kenney 1077 个切片的坐标/主色/覆盖率）；
- `docs/screenshots/contact_sheet.png` 带标签拼图（供人类肉眼验收）。

**工具 `tools/`**
- `check_assets.py`（尺寸/存在性自检）、`preview_ascii.py`（截图转 ASCII）、`contact_sheet.py`（拼图）、
  `tilescan.py` / `tileclusters.py`（Kenney 切片的早期分析脚本，保留作参考）。

**测试 `tests/`（47 项）**
- `helpers.py` 平地图、机器放置、手搓求解器（含"从原料能不能做出来"的可行性搜索）、熔炉批量冶炼；
- `test_energy.py` 8 项：电压表、缓冲 ×64、GT 文档两个压降例子（12 EU / 108 EU）、过压爆炸、电缆熔断、过流发热；
- `test_machines.py` 7 项：超频 ×4/½、断电复位不吞输入、配方完成、锅炉需水需煤、涡轮吃蒸汽、机器存档往返；
- `test_data.py` 12 项：配方/机器/物品/地形互相引用的完整性、电压表、电缆上限；
- `test_inventory.py` 5 项、`test_save.py` 4 项、`test_assets.py` 6 项（不用 Pillow，直接读 PNG 头）、
  `test_worldgen.py` 6 项、`test_chain.py` 1 项端到端：挖矿 → 石炉 → 土高炉钢 → 手搓 LV 机器 →
  蒸汽发电 → 研磨 → LV 电解出铝 → 手搓 MV 机器 → MV 涡轮供电跑 MV 电解。

**文档 `docs/`**
- `DESIGN.md`（GT 规则映射表 + 11 条简化说明）、`ASSETS.md`（16→32px 管线）、`RESEARCH-gregtech.md`（源码行号笔记）；
- `VERSIONING.md`（分支/提交/tag/回滚约定）；本 `DEVLOG.md`；`README.md` 全面重写。

**运行辅助**
- `requirements.txt`（pygame 2.6.1）、`run_game.bat`（chcp 65001 + `python -m pigindustry`）。

### 修改
- `.gitignore`：追加 `reference/`、`saves/`、`__pycache__/`、`*.pyc`、`.pytest_cache/`（原有规则未动）。
- GregTech-Modern 浅克隆到 `reference/`（被忽略，不入库）。

### 删除
- 无（本轮没有删任何既有文件；`tools/debug_*.py` 是临时诊断脚本，已在提交前清掉）。

### 本轮踩过的坑（调试线索）
1. **手搓求解器死循环**：`craft` 里"持有 ≥1 就返回 True"会让 `while count < n` 永远转；改为"每次必须真的合成一个 + 断环 stack"。
2. **单格熔炉输出会被上一批物品堵住**：测试里必须先把产物挪进背包，否则第二种矿永远炼不出来。
3. **存档瓦片格式**：一开始把每行 `"".join(row)`，但瓦片 id 是 `"ore_copper"` 这种多字符，读档全变单字符 → 改成行数组。
4. **电力分配饥饿**：按"距离最近"选机器会让近处研磨机吃满、远处机器永远拿不到电；改为按"缓冲比例最低（低于 50% 优先）+ 储电最后"选择。
5. **数据引导链闭环**：原本青铜要合金炉、合金炉要钢、钢要高炉、高炉要煤粉、煤粉要研磨机…… 会出现死锁；
   最终加了三处"手搓引导"（青铜 3 铜 + 1 锡、煤块直接进高炉、退火铜用石炉），并在 DESIGN.md 里标为简化。
6. **测试环境两套 Python**：系统 Python 有 pygame 但**没有 Pillow**；DSH 自带 Python 有 Pillow 但没有 pygame。
   素材脚本用自带 Python，游戏/测试用系统 Python，文档里已写明。

### 已知问题 / 后续
- 无变压器（MV 电缆直接给 MV 机器）、无多方块、无管道流体；HV 仅有数据没有机器。
- 组装机为 LV 手搓（GT 是多方块）；蒸汽靠相邻传递。
- 音效、联机、存档多槽位未做。
- `saves/` 不入库；换机器读档前注意版本号（`VERSION = 1`）。

### 下一步
- 打 `v0.1.0` tag；下一轮做变压器 + 多方块土高炉，或先补音效/存档槽位。

---

## 第 1 轮 · 2026-11-27（仓库初始化，历史记录）

### 内容
- `git init -b main`，`.gitignore` 建立（忽略 `*.zip` 等），纳入 `kenney_1-bit-pack/` 素材（CC0）。
- 配置 GCM 凭据、`init.defaultBranch=main`、`http.sslBackend=schannel`（解决本机证书链问题）。
- 用 `gh` 的 OAuth 设备码登录，创建公开仓库 `Tripleroot2/pig-industry` 并推送首个提交
  `bd93927 chore: 初始化项目，纳入 kenney 1-bit pack 素材`。

## 第 3 轮 · 2026-11-29（v0.2.0：网格同步回合制 + 全 Kenney 素材 + 悬停/DEBUG）

### 本次目标
按新要求把玩法从"实时移动"改成 **2D 走格子 + 同步回合制**（参考 Roguelike 教程的模型：玩家行动结束，
世界前进一步）；素材不再程序化绘制，**全部用 Kenney 1-Bit Pack 的 colored / colored-transparent 切片**，
同形状不同颜色表示不同机器；鼠标指向的地块在右上角用文字描述；顶部加 DEBUG 按钮，
支持生成物品、放置地块、查看运行日志。

### 新增

**代码**
- `pigindustry/info.py`：纯函数悬停描述（地形/机器/电缆/掉落物/手持物/坐标），可脱离 pygame 测试；
- `ui.DebugWindow`：720×460、物品/地块/机器/日志四页签；`app.debug_place` 地块放置模式；
- `world.logs` 环形缓冲（400 条，带回合号）、`world.advance(turns)`、`world.log()`；
- `Player.step(dx,dy)` 网格步进（斜走要求两侧正交格可通行）、`update_anim()` 视觉缓动；
- `App.end_turn()`、`hit_tile()`（按 `MINING_HITS` 每下 1 回合）、`move_delta()`、`wait_turn()`；
- `Renderer.draw_hover_panel()`、`draw_debug_button()`、`draw_turn_info()`、16 掩码电缆贴图绘制；
- `config.TICKS_PER_TURN = 5`、`MINING_HITS`、`TURN_REPEAT`；
- 无头场景 `debug`（面板/悬停/生成物品/放置地块/日志全链路断言），`demo` 增加按键走格、
  空格等待、矿石三下挖掉等撤回合检查；
- 测试 `test_turns.py`（7）、`test_info.py`（8）、`test_debug.py`（4）、`test_crafting_ui.py`（2）。

**素材/数据**
- `data/palette.json`：20 种地形的主色/覆盖色、UI 配色、非材料物品形状色、`player.source=pig`；
- `data/sprite_overrides.json`：不改代码换 Kenney 切片（键 → 切片序号）；
- `tools/build_assets.py` 重写为**全 Kenney 切片**管线（扫描 coverage/solidity/aspect → 染色 → 叠加 → 2×）；
- 电缆每格 3 种 × 16 掩码（N=1/E=2/S=4/W=8）共 48 张，另有 3 张默认掩码图；
- `assets/raw/sprite-map.json`：189 张生成图逐一记录 sheet/切片号/染色/偏移/掩码/帧；
- `tools/preview_assets.py`（终端 ASCII 抽查）、`tools/contact_sheet.py` 重写为分类+标签+切片号。

### 修改
- `player.py` 去掉像素级移动/碰撞，改为格子步进；`world.py` 增加回合与日志；`save.py` 升到 **v2**（存 `turns`，可读 v1）；
- `app.py` 输入全部改为回合驱动（长按 `set_repeat(240,130)` 连走），去掉 `tick_acc` 与按住左键连续挖矿；
  `give_starter_kit()` 把工具直接放进快捷栏；
- `render.py` 电缆改用掩码贴图、玩家用步进脉冲、右上角悬停面板、顶部 DEBUG 按钮、底部回合/tick；
- `ui.py` 帮助文案改成回合制；`CraftingWindow` 补上结果点击合成；`assets.draw_panel()` 不再用不透明填充盖住面板；
- `machines.py` 完成配方/断电复位写日志；`scenarios.py` 机器推进改走回合，截图第二帧推进 9 tick；
- `tests/test_save.py` 适配 v2 与"读档吸附到格中心"；`tests/test_assets.py` 增加映射/掩码/palette/无绘制断言；
- `README.md`、`docs/ASSETS.md` 重写，`docs/DESIGN.md` 加第 7、8 节，`__init__.py` → 0.2.0。

### 删除
- 旧程序化素材：`build_assets.py` 里的 `ImageDraw`/描边/阴影/装饰函数全部删除，189 张图重新生成，
  构建脚本会清理旧管线遗留的 19 张图；
- 实时移动相关：`Player.update()` 像素碰撞、`App.tick_acc` 时间累积、按住左键连续挖掘、`_hardness()`。

### 本轮踩过的坑
1. **镐子工具类不一致**：地形 `need` 是 `pickaxe`，而物品 `tool` 写成了 `pickaxe_stone`/`pickaxe_iron`，
   结果 v0.1 里其实挖不动石头/矿石；把两种镐的 `tool` 统一成 `pickaxe` 并加矿脉场景断言。
2. **开局快捷栏是空的**：`give_starter_kit()` 把工具塞进背包前 8 格，而 `held()` 只看快捷栏 36–44；
   现在直接把工具放进快捷栏 0–7。
3. **合成台点结果没反应**：`CraftingWindow.craft_click()` 从 v0.1 起就是 `pass`（UI 合成一直是坏的），
   本轮按"每个占用格消耗 1 个、保留工具"实现，并加 `test_crafting_ui.py`。
4. **面板九宫格被盖住**：`assets.draw_panel()` 最后画了一个不透明填充矩形，把 `ui/panel.png` 全遮了；
   改成只画半透明叠色。
5. **Kenney 图标偏心/被裁**：切片在 16px 格内位置随机，直接 32px 贴会偏；增加 `fit()` 裁透明边+居中+限宽。
6. **粉末类图标太小**：改成 4 个小切片拼成一小堆，避免 32px 下看不见。
7. **电缆接头不对称**：手臂裁剪坐标写错，重新按暗边 10px + 主线 6px 居中叠；掩码 16 张逐一断言。
8. **contact sheet 高度 17670px**：行数按"图片数"而不是"行数"算，修正为按分组向上取整。
9. **pytest 环境消失**：本机 Store Python 里 pytest 没了，重新 `pip install pytest`（9.2.0）后 74 项全绿。

### 验收
- `python -m unittest discover -s tests -t tests` → **74 项通过**（约 43 秒，含 LV→MV 端到端）；
- `--headless --scenario demo/gui/debug` 全 PASS，截图写入 `docs/screenshots/`；
- 真窗口 `--autoquit 240` 退出码 0；`tools/check_assets.py` → 189 图 / 48 电缆掩码 / 189 条映射；
- 已知：Kenney 1-bit 切片本身是抽象图形，机器是"同一机身 + 不同染色"，需要人类看
  `docs/screenshots/contact_sheet.png` 后再点名单张换片（用 `#切片号` + `sprite_overrides.json`）。
