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

## 第 4 轮 · 2026-11-30（修闪退 + 崩溃报告 + 素材编辑器）

### 本次目标
对话要求两件事：(1) 有没有适合人类改素材/UI 的方式；(2) 挖东西经常报错，要加日志系统，
每次错误闪退都产出错误报告。前者做成一个可视化编辑器，后者做成完整的崩溃报告体系；
顺手把引起闪退的根因修掉。

### 闪退根因（已复现，v0.2.0 必现）

```
data/tiles.json      grass.drops = [{"item": "dirt", ...}]
data/items.json      92 个物品，没有 id == "dirt"          ← 缺口
world.break_tile()   self.drop_item(x, y, "dirt", 1)       ← 掉落物进世界
render.draw_world()  self.reg.items[d.item].icon           ← KeyError: 'dirt'
```

因为 `dirt` 不是物品，掉落物永远捡不起来、永远留在地上，所以**每帧都抛同一个异常**：
挖过一次草之后，游戏就再也进不去了。旧测试没发现，是因为 `test_data.py` 里
`item_ids = set(items) | set(tiles)` 把"地块 id"当成了"物品 id"的合法来源。

### 新增

**代码**
- `pigindustry/logs.py`（新模块）：`capture()` 收集时间/版本/Python/pygame/SDL/平台/argv/种子/回合/tick/
  玩家坐标与手持/光标/附近 5×5 地块/地上掉落物/最近 40 条游戏日志/最近 40 条操作轨迹/完整 traceback，
  写 `logs/crash-<时间>-<pid>.txt`（人看）+ `.json`（机器看）+ `.png`（崩前最后一帧）；
  `ActionTrace` 环形缓冲、`SessionLog` 每进程一份、`list_reports()`/`read_report()`/`open_in_explorer()`；
  所有函数都吞异常——报告系统自己不能把原始错误盖掉；
- `App.guard()`：事件处理 / 更新 / 渲染各自 try-except，出错只记一次报告 + 屏幕左下角提示，
  **同一错误连续 3 次才退出**（`MAX_SAME_CRASH`）；`App.show_crash_screen()` 崩时画一屏文本错误页；
  `App.last_frame` 每 8 帧留一份，报告里的截图才有内容；
- `--report [路径]`：命令行直接打印最新/指定报告；
- `Registry.item_or_none()` / `icon_for()` / `name_for()`：查表不再抛异常，未知 id 返回占位图并只提示一次；
- `Assets.resolve()`（`custom/` 优先）、`Assets.reload()`（F10）、`Assets.placeholder()`（粉色棋盘）；
- `pigindustry/spritepolicy.py`（新模块）：把选片规则从 `build_assets.py` 抽出来，零第三方依赖，
  构建脚本 / 编辑器 / 测试三方共用同一套 `SHAPE_RULES`、`stats_from_rgba()`、`pick()`、`load_overrides()`；
- `tools/asset_studio.py`（新工具，717 行）：tkinter 三栏图形编辑器，**不依赖 Pillow**（用 pygame 读写图片），
  中栏可点选 1078 格 Kenney 切片，右栏实时预览 + 取色器改 UI 配色，一键保存并重新生成；
  `--selftest` 无头自检并输出预览图，`--smoke MS` 冒烟测试；
- `world.TILE_AFTER_BREAK`：矿石挖完 → 石头，其余 → 泥土（旧代码把木头/木板/火把/箱子/电缆全变成石头）；
- `world.drop_item()` 校验 id：非法 id 拒绝生成掉落物并写日志（宁可丢一件，不让世界状态变必崩）；
- DEBUG 面板加 **错误**（最近 10 份报告 + 异常摘要 + 点击定位）与 **素材**（每张图来源/custom 还是生成）两个页签；
- F10 重载素材、F11 标注地块切片号；
- 无头场景 `crash`（挖遍 20 种地块 + 每挖一块渲染一帧）与 `assets`（custom 覆盖 / F10 重载）；
- 测试 `test_crash.py`(7)、`test_drops.py`(7)、`test_spritepolicy.py`(13)、`test_asset_studio.py`(9)。

**数据/文档**
- `data/items.json` 加 `dirt`（泥土，92 → 93 个物品，可拾取可放置）；
- `assets/items/_missing.png`（未知物品的占位图，仍由 Kenney 切片染色生成）；
- `docs/EDITING-ASSETS.md`（新）：面向非程序员的素材/UI 修改手册，四种改法 + 速查表 + 排错；
- `.gitignore` 加 `logs/*` 与 `!logs/.gitkeep`；`run_game.bat` 退出异常时直接报出最新报告文件名。

### 修改
- `render.py` 与 `ui.py` 的 5 处 `reg.items[...]` 全部改成 `reg.icon_for(...)`；
- `world.break_tile()` 用 `t.liquid` 判断水域（原来用 `t.zh == "水"` 中文比较）；
- `tests/test_data.py`：`item_ids` 从 `set(items) | set(tiles)` 收紧成 `set(items)`，
  并新增"每个地块的掉落必须是物品"断言——这个 bug 就是被旧的宽松断言放过去的；
- `tools/build_assets.py` 改用 `spritepolicy`，生成 `_missing.png`，清理时跳过 `assets/custom/`；
- `app.py` 主循环重写为 `run()` + `guard()`，`main()` 顶层也包一层；`__init__` → 0.2.1。

### 删除
- `build_assets.py` 里内联的 `SHAPE_RULES` 常量与选片/统计实现（移入 `spritepolicy.py`）；
- `Registry` 里"未知 id 直接 KeyError"的隐式契约（改为显式返回占位图）。

### 本轮踩过的坑
1. **报告文件名撞车**：同一秒内两次崩溃用同一个文件名互相覆盖，测试直接抓出来了；改成带递增后缀。
2. **崩前截图是黑的**：崩溃时 `pygame.display.get_surface()` 拿到的是坏帧/空帧；改成平时每 8 帧留一份 `last_frame`。
3. **`note` 字段没进报告**：`capture(note=...)` 存进了 JSON 却没打印到文本头部，补上"发生位置"一行。
4. **编辑器窗口一开就炸**：tkinter 模式下先 `pygame.quit()` 再建模型，`convert_alpha()` 报 "cannot convert without pygame.display initialized"；改成全程保留一个 1×1 隐藏 display，退出时再 quit。
5. **sprite-map 的键是 `entries` 不是 `sprites`**：F11 标注一度全部取不到切片号，按实际结构修正。
6. **电缆在编辑器里不可见**：`tile_default_cable` 类型的映射条目没被识别，补一个分支（20 种地形刚好全覆盖）。
7. **空切片包围盒返回 16 而不是 0**：`stats_from_rgba` 对全透明格给出 `[16,16,0,0]`，改为规范化为 0。
8. **pytest 报 `ModuleNotFoundError: pigindustry`**：手工跑脚本时要设 `PYTHONPATH` 或用 `python -m`，测试内部走 `helpers.py` 已处理。

### 验收
- `python -m pytest -q` → **111 项通过**（原 74 + 新增 37）；
- `--headless --scenario crash` → 挖遍 20 种地块 + 每块渲染一帧，全 PASS，无未知掉落物；
- `--headless --scenario assets` → custom 覆盖优先、F10 重载、移除后回落生成图，全 PASS；
- `--scenario demo/gui/debug` 回归通过；`tools/check_assets.py` → 191 图 / 93 物品 / 191 条映射；
- `python tools/asset_studio.py --selftest` → SELFTEST OK，输出 `logs/studio_selftest.png`；
- 端到端崩溃演练：注入 `KeyError('dirt')` → 游戏不静默死亡，生成 1731B 文本报告 + JSON + 1064KB 截图，
  屏幕提示 `!! 画面渲染出错，已生成报告 logs/crash-*.txt`，连续 3 次后退出码 1。

### 已知问题 / 下一步
- 编辑器目前改的是"选片和颜色"，还不能画像素（想手绘请走 `assets/custom/`）；
- `config.UI_*` 的文字颜色仍要改代码，下一步可以并进 palette；
- Kenney 1-bit 切片本身抽象，机器是"同机身不同染色"，需要人类看过 `contact_sheet.png` 后点名单张换片。

## 第 5 轮 · 2026-11-30（素材工作室一键启动 + 文件地图）

### 本次目标
用户问两件事：项目里那么多 .py 分别是干什么的；给素材工作室写个快速启动的 bat。

### 新增
- **`run_asset_studio.bat`**（根目录）：双击打开素材工作室，命令行参数原样透传；
  - 依次探测 `python` / `py`，找不到就提示安装并给出下载地址；
  - 启动前自检 `import tkinter, pygame`，缺哪个就单独报哪一个，并给对应解决办法；
  - 出错时 `pause`，不让窗口一闪而过；`cd /d "%~dp0"`，从任意目录调用都能跑对；
- **`docs/FILES.md`**：46 个 `.py` 的职责地图（游戏本体 19 / 工具 9 / 测试 18），
  外加 `data/`、根目录、`docs/` 清单，以及一张「我想改 X 该动哪个文件」对照表。

### 修改
- `README.md` 快速开始加第 3 步（双击 bat），改素材小节与文档列表指向 `FILES.md`；
- `docs/EDITING-ASSETS.md` 方式 A 改为优先讲双击 bat，自检命令同步，排错表加"bat 一闪而过"一行。

### 本轮踩过的坑
1. **bat 里直接用 `%PY%` 有隐患**：如果 `python` 解析到一个 `.bat`/`.cmd` 包装脚本（Store 版或某些虚拟环境会这样），
   不加 `call` 会让控制权永远不回到外层脚本，后续的依赖检查与错误处理全被跳过。统一改成 `call %PY%`。
2. **验证"缺依赖"分支不能用假 shim 应付**：一开始想用个假 python.bat 冒充，结果 cmd 的 `call` 语义让结果不可信；
   改用真解释器（DSH 自带的那个没有 pygame）验证退出码语义，再确认分支文案只报缺的那个组件、不误报 tkinter。
3. **测试数量写错**：初稿按字符数估了个 13/6/9，实际 `pytest --collect-only` 是 11/5/11；改成用收集结果核对，
   现在文档里 16 个测试文件的数量加起来严格等于 111。

### 验收
- `run_asset_studio.bat --selftest` → `SELFTEST OK` + `real data files untouched`，退出码 0；
- `run_asset_studio.bat --smoke 1500` → `GUI smoke ok: 116 targets, 65 colours`，退出码 0；
- 从 `C:\` 用绝对路径调用 `--smoke` 仍通过（证明 `cd /d "%~dp0"` 生效）；
- 缺 pygame 的解释器 → 只提示 `- pygame`，不误报 tkinter，退出码 1；
- 跑完 `git status --short data/` 为空（编辑器和自检都不会写脏数据）；
- `pytest -q` 111 项通过；五个无头场景全部 `-> OK`。

### 已知问题 / 下一步
- bat 是黑底控制台窗口，关掉编辑器后控制台自动退出；若想要纯 GUI 体验可换 `pythonw`，但会看不到报错，暂时不换；
- `tools/` 里 `tilescan.py` / `tileclusters.py` / `slice_map.py` 是早期挑选切片时的辅助脚本，
  现在素材选择已由 `spritepolicy` + 编辑器覆盖，它们只在需要重新研究 Kenney 图集时才用得上。
