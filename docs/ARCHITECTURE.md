# 项目架构

猪工业的全部代码结构、模块职责、继承关系与对外接口。
改代码前先看这里，比翻源码快。

## 一句话概括

Arcade 3.x 的 2D 游戏，`arcade.View` 驱动的多界面状态机。
游戏逻辑（21 点）与渲染完全分离，素材编号集中在 `tiles.py`。

---

## 目录层次

```
猪工业/
├── zhugongye/              ← 游戏包（全部 Python 代码都在这）
│   ├── __init__.py         入口：开窗、加载设置、挂 splash
│   ├── __main__.py         python -m zhugongye 的入口
│   ├── version.py          版本号
│   │
│   ├── view.py             ★ 游戏主画面（地图、开关、21点、日志）
│   ├── menu.py             ★ 四个界面（主菜单/设置/绑定/主题）
│   │
│   ├── camera.py           可拖动、带边界钳制的相机
│   ├── tiles.py            素材编号与切图        ← 改素材只改这里
│   ├── themes.py           主题九宫格切分与染色
│   ├── ui.py               控件（按钮/滑条/调色盘/文字缓存）
│   ├── config.py           设置持久化（settings.json）
│   ├── world.py            房间尺寸与坐标常量
│   ├── log.py              两级日志
│   ├── blackjack.py        21 点规则与庄家 AI（纯逻辑，不碰渲染）
│   │
│   ├── resources/          包内资源（logo）
│   └── utils/frozen.py     打包后修正工作目录
│
├── assets/player/pig.png   主角（32×32，运行时缩放到格边长）
├── kenney_1-bit-pack/      Kenney 素材包（CC0）
│
├── docs/
│   ├── ARCHITECTURE.md     ← 本文件
│   ├── PITFALLS.md         已踩过的坑，改代码前必读
│   ├── DEVLOG.md           每轮对话的记录
│   ├── atlas/              素材编号对照（可引用的规格资产）
│   └── screens/            各界面截图（tools/screenshot.py 生成）
│
├── tools/                  开发用脚本，不参与运行
│   ├── atlas.py            生成带全编号的素材总表
│   └── screenshot.py       把界面渲染成 PNG
│
├── AGENTS.md               给 AI 的协作指导（<100 行）
└── settings.json           运行时生成，已 gitignore
```

---

## 依赖方向

箭头表示「A 引用 B」。**没有任何循环依赖**，越往下越基础。

```
                    __init__.py (main)
                          │
                          ▼
                      menu.py ──────────► view.py
                        │  │                │
            ┌───────────┘  └────────┐       │
            ▼                       ▼       ▼
         config.py              ui.py   camera.py
            │                     │        │
            │                     ▼        │
            │                 themes.py    │
            │                     │        │
            └─────────────────────┴────────┘
                          │
                          ▼
                     tiles.py
                          │
                          ▼
              (Kenney 素材 / Pillow / arcade)
```

`blackjack.py` 与 `log.py` 是**叶子模块**，不依赖项目内任何东西：

```
view.py ──► blackjack.py   （纯逻辑，可直接单测）
view.py ──► log.py
```

---

## 继承关系树

项目里只有两处继承，都直接派生自 `arcade.View`。

```
pyglet.window.Window
└── arcade.Window            （框架）
    └── tools/screenshot.Shooter   开发工具：主循环里逐帧截图

arcade.View                  （框架）
├── menu.BaseScreen        菜单基类：UIManager + 文字缓存 + 背景标题
│   ├── MainMenuView       开始游戏 / 设置 / 退出
│   ├── SettingsView       debug 开关 + 三个子页面入口
│   ├── BindView           按键绑定
│   └── ThemeView          主题九宫格 + 调色盘
└── view.MyGameView        ★ 游戏主画面
```

其余全是普通类，无继承：

```
tiles.TileSet      切好的纹理集合
themes.NineSlice   九宫格渲染器
config.Settings    设置（含 load/save）
camera.DragCamera  相机包装
blackjack.Blackjack 一局 21 点的状态机
log.Log            定长消息队列
ui.TextCache       文字对象缓存
ui.Button / ui.Slider / ui.ColorPicker   控件
```

---

## 各模块接口

### `__init__.py` — 入口

| 函数 | 作用 |
|---|---|
| `main()` | 开窗（可缩放、最小 640×400）→ 加载设置 → 挂 1.5 秒 splash → 进主菜单 → `window.run()` |

### `menu.py` — 界面层

| 类 / 函数 | 公开方法 | 说明 |
|---|---|---|
| `BaseScreen(arcade.View)` | `root()` `center_column()` `draw_backdrop()` `hint()` `on_show_view()` `on_hide_view()` | 所有界面的基类 |
| `MainMenuView` | `start_game()` | 三个按钮，Esc 退出或返回上一界面 |
| `SettingsView` | `toggle_debug()` `refresh_debug()` | debug 开关 + 三个入口 |
| `BindView` | `refresh()` `pick(action)` | 点一行再按新键；新键冲突时旧动作腾空 |
| `ThemeView` | `rebuild()` `switch_tag(tag)` `pick_swatch(i)` | 标签 / 主题块 / 颜色三方联动 |

模块级函数：

| 函数 | 作用 |
|---|---|
| `make_button(label, tag, settings, w, h, size)` | 造一个套了主题九宫格的 `UITextureButton` |
| `make_textures(settings, tag)` | 生成 normal / hover / pressed 三张九宫格 |
| `button_style(size, colour)` | 按状态分组的 style 字典（**必须四态齐全**） |
| `text_colour_for(settings, tag)` | 按底色亮度自动选深色或浅色文字 |

### `view.py` — 游戏主画面

关键方法（按调用顺序）：

| 方法 | 作用 |
|---|---|
| `cell_to_world(cx, cy)` | 格 → 世界像素（原点在地图左下角，y 向上） |
| `is_wall(cx, cy)` | 外框一圈判定 |
| `try_move(dx, dy)` | 走一格，撞墙不动；走到开关触发 |
| `trigger_switch()` | 翻转开关，开一局或关掉 |
| `start_blackjack()` | 新建 `Blackjack` 并置 `table_open` |
| `on_update(dt)` | 一局结束后隔 1 秒自动开新局 |
| `press_hit()` / `press_stand()` | 加牌 / 停牌 |
| `on_draw()` | 相机画世界 → 切回默认相机画 UI |

绘制方法：`draw_room` `draw_props` `draw_player` `draw_table` `draw_buttons` `draw_log`

### `tiles.py` — 素材唯一入口

**改素材只需要动这个文件。**

| 常量 / 函数 | 说明 |
|---|---|
| `WALL_TL` 等 9 个 | 墙体九宫格编号 |
| `FLOOR_TILE = 0` | 地面（实测 100% 透明，等于纯色填充） |
| `DECO_TILE = 1` | 地面装饰 |
| `SWITCH_ON/OFF = 493/494` | 开关 |
| `BUTTON_TILE = 760` | 按钮底 |
| `CARD_BASE` | 四花色起始编号 |
| `border_index(x, y, w, h)` | 按位置选墙体图（**内部旋转 180°**） |
| `TileSet(fallback=False)` | 一次性切好全部纹理；`fallback=True` 时全用亮紫 |

### `themes.py` — 主题九宫格

| 函数 / 类 | 说明 |
|---|---|
| `THEME_TILES` | 14 个主题格编号 `440, 489, …, 1077` |
| `CORNER = 5` | 九宫格切分边距（5+6+5=16） |
| `parse_hex(s)` / `to_hex(rgb)` | 颜色字符串互转 |
| `nine_patch_texture(index, colour)` | 转成官方 `NinePatchTexture`（**参数是边框宽度**） |
| `get_nine(index, colour)` | 取缓存的 `NineSlice` |
| `NineSlice.draw(l, b, w, h, corner)` | 手绘九宫格 |

### `camera.py` — 相机

| 方法 | 作用 |
|---|---|
| `set_position(left, bottom)` | 钳制后设置视口左下角 |
| `center_on(x, y)` | 让世界点居中 |
| `start_drag/stop_drag/drag_to` | 鼠标拖动 |
| `on_resize(w, h)` | **直接赋 viewport/projection/scissor** |
| `clamp(l, b)` | 边界钳制，`EDGE_SLACK = 64` 像素 |

### `blackjack.py` — 纯逻辑

| 函数 | 说明 |
|---|---|
| `hand_value(ranks)` | A 先算 11，爆了降 1 |
| `is_blackjack(ranks)` | 两张凑 21 |
| `Blackjack` | 状态机：`BETTING` → `PLAYER` → `DEALER` → `DONE` |

属性：`player_total` `dealer_total` `finished`
方法：`start()` `hit()` `stand()`

**不依赖 arcade，可以直接单测。**

### `config.py` — 设置

| 项 | 说明 |
|---|---|
| `ACTIONS` | 7 个可绑定动作 |
| `TAGS` | 4 个 UI 标签 |
| `Settings.load()` / `save()` | 读写 `settings.json`，坏了就退回默认值 |
| `Settings.rebind(action, key)` | 新键冲突时把旧动作置 -1 |
| `key_name(sym)` | **用 `pyglet.symbol_string`**，arcade 没有这个 API |

### `ui.py` — 控件

| 类 | 说明 |
|---|---|
| `TextCache.label(...)` | 按内容缓存 `arcade.Text`，**用 anchor 定位** |
| `Button` | 手绘九宫格按钮（菜单已改用官方控件，此保留备用） |
| `Slider` | 横向滑条 |
| `ColorPicker` | HSV 色盘 + HEX 输入框 |

`hsv_to_rgb` / `rgb_to_hsv`：**四舍五入**，否则颜色往返会掉 1。

### `log.py` — 日志

`Log.add(text, kind)` / `Log.debug(text)` / `Log.visible()`
两级：普通与 debug。debug 即使隐藏也照样入库。

### `world.py` — 场景常量

房间 40×24 格，主角/开关/按钮坐标，`build_decor(rng)` 撒装饰。

---

## 数据流

```
按键/鼠标
   │
   ▼
MyGameView.on_key_press / on_mouse_press
   │
   ├──► try_move() ──► trigger_switch() ──► start_blackjack()
   │                                              │
   │                                              ▼
   │                                        Blackjack.start()
   │                                              │
   │        press_hit() / press_stand() ──► hit() / stand()
   │                                              │
   │                                              ▼
   │                                        Log.add / Log.debug
   ▼
on_draw()
   │
   ├──► cam.use()  ──► draw_room / draw_props / draw_table / ...
   │                       └──► tiles.TileSet 的纹理（已切好）
   │
   └──► default_camera.use() ──► draw_log（屏幕坐标）
```

## 坐标系（最容易搞混的地方）

| 坐标系 | 原点 | y 方向 | 用在哪 |
|---|---|---|---|
| 格 | 地图左上角 | **向下增长** | `world.py` 的常量、`is_wall` |
| 世界 | 地图左下角 | 向上 | 相机、`draw_*` |
| 屏幕 | 窗口左下角 | 向上 | 日志面板、菜单 |

**格 → 世界**：`cell_to_world(cx, cy) = (cx*CELL, (map_h-1-cy)*CELL)`

按键映射也要注意：格坐标 y 向下，所以「上」是 `dy = -1`。

## 不变量

以下几条**改代码时必须保持**：

1. `blackjack.py` 不许 import arcade —— 保持可单测。
2. 素材编号只出现在 `tiles.py`，别处一律用名字。
3. 菜单层不跟随相机，一律用 `default_camera`。
4. `TileSet` 构造要能被异常兜底，失败回亮紫而不是崩。
5. `settings.json` 读写失败不许崩。
