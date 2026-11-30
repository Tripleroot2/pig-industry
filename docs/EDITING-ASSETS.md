# 怎么改素材和界面（给人类的手册）

这份文档回答一个问题：**我不想读代码，怎么把游戏里的图换成我想要的样子？**

所有改法都**不用动 `pigindustry/` 里的任何 .py 文件**。素材是数据，改数据就行。

---

## 0. 先搞清楚要改的是哪一层

| 你看到的 | 它存在哪 | 怎么改 |
| --- | --- | --- |
| 草地/石头/矿石这类**地块** | `assets/tiles/*.png`，颜色来自 `data/palette.json` 的 `terrain` | 改颜色（方式 A/B）或直接放图（方式 D） |
| 铜锭/齿轮/粉末这类**物品图标** | `assets/items/*.png`，形状来自 `data/sprite-map.json` 的选片规则 | 换切片（方式 A）或直接放图（方式 D） |
| **机器**外观 | `assets/machines/*.png` | 换切片 / 改颜色 / 放图 |
| **电缆**连接图 | `assets/tiles/cable_*_00..15.png`（16 种连接掩码） | 换切片（一次改全部 16 张） |
| 面板、槽位这些 **UI 底图** | `assets/ui/panel.png`、`assets/ui/slot.png` | 改 `palette.json` 的 `ui` 段颜色，或放自己的九宫格图 |
| 界面上的**文字颜色** | `pigindustry/config.py` 的 `UI_*` 常量 | 改 4 个十六进制颜色（唯一需要碰代码的地方，就一行） |
| **主角**（那只猪） | `assets/player/pig.png` | 直接用你自己的 32×32 PNG 覆盖 |

---

## 1. 四种改法，按省事程度排序

### 方式 A：图形编辑器 `asset_studio.py`（推荐，点鼠标）

**双击项目根目录的 `run_asset_studio.bat`** 就行（会自动找 Python、检查缺不缺组件）。

习惯命令行的话也可以：

```
python tools/asset_studio.py
```

打开一个窗口，左中右三栏：

1. **左栏** 选要改的东西（地形 / 物品 / 机器 / 界面，共 116 项）；前面带 `*` 的表示你手动指定过切片；
2. **中栏** 是 Kenney 的两张原始图（49×22 = 1078 格），**点哪格就用哪格**，蓝框是当前用的；
3. **右栏** 立刻看到效果：左边是现在游戏里的图，右边是你选的切片染色后的样子；
   下面的「UI / 颜色」列表双击任意一行可以开取色器，改面板底色、地形主色、物品形状色。

改完点：

- **保存到 JSON** → 写入 `data/sprite_overrides.json` + `data/palette.json`；
- **重新生成素材** → 自动调用生成脚本重画 PNG；
- 然后回到游戏按 **F10**，立刻看到新素材（不用重启）。

> 想撤销某个改动？选中它点「还原」，再保存即可。

自检（不开窗口，验证工具本身没坏）：

```
run_asset_studio.bat --selftest
```

### 方式 B：游戏里 F10 / F11 边看边改

| 按键 | 作用 |
| --- | --- |
| **F10** | 重载素材（清空缓存重读 PNG）。改完文件按一下就能看到效果 |
| **F11** | 在每格地块上标注它用的 **Kenney 切片号**（如 `#1073`），方便你在编辑器里定位 |
| **DEBUG 面板 → 素材 页签** | 列出每张图的来源：是生成图还是 `custom/` 覆盖图，以及切片号 |

### 方式 C：直接改 JSON（高手向，改完能进版本库）

**换切片号** —— `data/sprite_overrides.json`：

```
{
 "_doc": "键 -> 切片号（0-1077，从左到右、从上到下数）",
 "overrides": {
  "tile:grass": 1073,
  "shape:ingot": 59,
  "machine:body": 4
 }
}
```

键的写法（前缀决定改哪一类）：

| 键 | 影响 |
| --- | --- |
| `tile:<地块id>` | 该地块的底色块 |
| `tile:<地块id>:ov` | 该地块上面那层纹理 |
| `tile:<地块id>:ore0..3` | 矿石的 4 个矿点（矿类地块） |
| `shape:<形状>` | **所有**这种形状的物品（如 `ingot` 影响所有锭） |
| `machine:body` | 所有机器的机身 |
| `recipe:<配方类型>` | 机器上的配方标记（如 `macerator`） |
| `cable:<电缆id>:main` / `:dark` / `:node` | 电缆主线 / 暗边 / 接头 |
| `ui:panel:bg` / `ui:panel:border` / `ui:slot` / `ui:missing` | 界面底图 |

**改颜色** —— `data/palette.json`：

```
"terrain": { "grass": { "base": "#5b8a3e", "accent": "#3f6429" } },
"ui":      { "panel_bg": "#14161b", "panel_border": "#3b414c",
             "slot_bg": "#1f232b", "accent": "#c9a14a" },
"shapes":  { "ingot": "#b9c2cc", "dust": "#8d8577" }
```

改完跑一次生成：

```
python tools/build_assets.py
```

脚本会打印这次用了几条覆盖（`0 overrides` 表示一条都没生效，多半是键名写错了）。

### 方式 D：直接放自己的 PNG（想手绘就用这个）

把文件放到 **`assets/custom/`** 下面，**路径和生成的图一模一样**，它就会优先生效：

```
assets/custom/items/copper_ingot.png   替换铜锭图标
assets/custom/tiles/grass.png          替换草地
assets/custom/player/pig.png           替换主角
assets/custom/ui/panel.png             替换面板底图
```

规则：

- 尺寸和原图一致（地块/物品/机器都是 **32×32**；UI 面板是 32×32 的九宫格）；
- 用 Aseprite、Photoshop、画图都行，**导出 PNG、保留透明通道**；
- 不用跑生成脚本，**不用改任何 JSON**，直接进游戏按 F10；
- `assets/custom/` 里的东西**永远不会被生成脚本删掉**（清理逻辑会跳过它）。

---

## 2. 常见任务速查

| 我想…… | 怎么做 |
| --- | --- |
| 把草地换成偏黄的草原 | 方式 A 双击「地形.grass.base」调色；或改 `palette.json` 的 `terrain.grass.base` |
| 铜锭看着怪，换一张剪影 | 方式 A 选中铜锭 → 中栏点一格 → 保存 → 重新生成 |
| **只是铜锭**换，别的锭不变 | 方式 D 放 `assets/custom/items/copper_ingot.png`（改 `shape:ingot` 会连带所有锭） |
| 面板太亮/太暗 | 改 `palette.json` 的 `ui.panel_bg`、`ui.panel_border` |
| 界面文字看不清 | 改 `pigindustry/config.py` 里的 `UI_TEXT` / `UI_TEXT_DIM` |
| 用自己画的整体美术 | 全部走方式 D，`assets/custom/` 覆盖掉所有生成图 |
| 想确认某格用的是哪张切片 | 游戏里按 **F11**，或看 `assets/raw/sprite-map.json` |
| 改完没有生效 | ① 游戏里按 F10 ② 确认 `python tools/build_assets.py` 跑过 ③ 看 DEBUG→素材 页签写的是不是 `custom` |

---

## 3. 切片号怎么数

两张 Kenney 图都是 **49 列 × 22 行**，每格 16px，格间留 1px：

```
索引 = 行 * 49 + 列        （行、列都从 0 开始）
第 0 格     = 左上角
第 1077 格  = 右下角（22*49-1）
像素坐标    = (列 * 17, 行 * 17)，格子大小 16×16
```

游戏里按 **F11** 会直接把当前屏幕每格地块的切片号标在图上。

两张图的分工：

| 图 | 特点 | 用来做什么 |
| --- | --- | --- |
| `colored-transparent.png` | 透明底剪影 | 物品图标、矿石点缀、机器面板、电缆接头 |
| `colored.png` | 深色底实心 | 地形底块、UI 面板（底色会被替换成你要的颜色） |

---

## 4. 生成脚本干了什么（需要时再看）

`python tools/build_assets.py` 的流程：

1. 把两张 Kenney 图切成 2156 个 16×16 切片，逐格算出 `coverage`（不透明占比）、
   `solidity`（实心程度）、`aspect`（宽高比）；
2. 按 `pigindustry/spritepolicy.py` 里的 `SHAPE_RULES` 为每个形状挑一张合适的切片
   （同一个键永远挑同一张——用哈希，不会每次重新生成都变）；
3. **`sprite_overrides.json` 里有指定就用指定的，跳过自动挑选**；
4. 染色 → 叠加 → 最近邻放大成 32×32 → 存 PNG，同时把每张图用的切片号写进
   `assets/raw/sprite-map.json`（编辑器和你查号都靠它）；
5. 删除已不再生成的旧图（**跳过 `assets/custom/`**）。

验证素材完整性：

```
python tools/check_assets.py       期望输出 asset check ok
python tools/preview_assets.py     终端里 ASCII 抽查
python tools/contact_sheet.py      拼一张总览图 docs/screenshots/contact_sheet.png
```

> 需要哪个 Python？游戏和编辑器用装 pygame 的那个；
> `build_assets.py` / `check_assets.py` / `contact_sheet.py` 需要 **Pillow**。
> 编辑器里的「重新生成素材」会自动找到装了 Pillow 的解释器，找不到会提示你手动跑。

---

## 5. 出问题怎么办

| 现象 | 原因 | 解决 |
| --- | --- | --- |
| 图标变成粉色棋盘格 | 这张图没生成出来，用了占位图 | 跑一次 `build_assets.py`；如果还不行，看 DEBUG→素材 页签 |
| 启动时控制台提示「未知物品 id」 | 某个物品 id 没有对应的图标 | 是数据问题，报告里会写是哪个 id |
| 改了 JSON 但游戏没变 | 生成脚本没跑 / 没按 F10 | 按上面的顺序再来一遍 |
| 生成脚本报 `palette missing terrain xxx` | 新加了地块但 `palette.json` 里没颜色 | 在 `terrain` 里补一项 |
| 双击 bat 一闪而过 | 没装 Python 或缺 pygame/tkinter | bat 会停住并说明缺什么；也可以开命令行看完整报错 |
| 游戏闪退 | 见下 | 看 `logs/crash-*.txt` |

**任何闪退都会在 `logs/` 生成一份报告**（文本 + JSON + 崩前截图）：

```
python -m pigindustry --report      打印最新一份
```

或者游戏里开 **DEBUG 面板 → 错误 页签**，能看到最近 10 份报告的异常摘要，点击直接在资源管理器里定位。