# AGENTS.md —— 给 AI 助手的项目指导

这个文件是给接手本项目的 AI 助手看的。开工前先读完。

---

# 第一条：不要闭门造车

**这个项目不是为了重复造轮子，也不是为了探索"更有特色"的代码实现方式。**

遇到**不那么定制化**的需求——做个主菜单、做个按钮、做个输入框、做个滑块、
做个文件选择、做个弹窗、做个滚动列表、做个 UI 布局——**先去查现成的**：

1. **先看所引用库的官方文档和自带示例**
   - 本项目用 Arcade，先看 `arcade.gui` 里有什么。
     ```python
     import arcade.gui
     print([n for n in dir(arcade.gui) if n.startswith("UI")])
     ```
   - Arcade 的官方示例就在本地，直接读源码：
     `.venv-new/Lib/site-packages/arcade/examples/`
   - 官方文档：<https://api.arcade.academy>（Cloudflare 挡 web_fetch 时，
     **直接读本地 site-packages 里的源码和 docstring**，比搜网页更可靠）

2. **再看 GitHub 上有没有现成实现可以照抄**
   - 搜 `python arcade <你要做的东西> example github`
   - 官方仓库 <https://github.com/pythonarcade/arcade> 的
     `arcade/examples/` 和 `arcade/gui/` 目录

3. **都没有，才自己写**

自己硬写 UI 的代价是实测过的：手算坐标那一版主菜单，文字全部偏移到按钮右侧，
主题页溢出、按钮边框压坏、构建直接崩溃——一共 6 个 bug，跑了七八轮才修完。
换成官方的 `UIAnchorLayout` + `UITextureButton` 之后一次就对。

**省 token 的做法不是少查，是少返工。**

---

# 第二条：静默测试 ≠ 能看见画面

`arcade.Window(..., visible=False)` 不弹窗，但你**看不到任何东西**。
"没报错"不等于"画对了"。上一版主菜单就是这样：测试全绿，实际一团糟。

**视觉问题必须看像素。** 用 `tools/screenshot.py`：

```bash
.venv-new\Scripts\python.exe -m tools.screenshot
```

输出到 `docs/screens/`，然后用 `read_image` 看。

## 截图三坑（都踩过）

1. **必须走正常主循环。**
   `window.dispatch_event("on_draw")` **不会**调用 `View.on_draw`（实测命中数 0）。
   手动调用 `view.on_draw()` 只会污染缓冲区，截出来全黑。

2. **`arcade.get_image()` 必须在 `flip()` 之前调用。**
   flip 会交换前后缓冲，之后读到的是空的后缓冲。

3. **HiDPI 下 `get_image()` 返回 2 倍尺寸**（600×400 的窗口返回 1200×800），
   要缩回逻辑尺寸。

## 窗口测试的边界

静默窗口（`visible=False`）可以适量开，不会抢焦点。
但**不允许**几十次反复开关进程。验收一轮开 3~5 次就够了。

---

# 第三条：Arcade 的坑（已验证，直接照做）

## 文字居中用 anchor，不要用 width + align

```python
# 错：x 是排版框左边缘，不是中心，文字会整体右移半个框宽
arcade.Text("开始游戏", cx, cy, width=300, align="center")

# 对：
arcade.Text("开始游戏", cx, cy, anchor_x="center", anchor_y="center")
```

实测 `Text("ABCDE", 100, 200, width=300, align="center")` → `left=100, right=400`。

## NinePatchTexture 的四个参数是**边框宽度**，不是坐标

```python
# 错：把整格当边框，图会被压坏
arcade.gui.NinePatchTexture(left=0, right=16, top=16, bottom=0, texture=t)

# 对：C=5 是边框宽度（5+6+5=16，正好铺满一格）
arcade.gui.NinePatchTexture(left=5, right=5, top=5, bottom=5, texture=t)
```

## UITextureButton 的 style 必须按状态分组

```python
S = arcade.gui.UITextureButtonStyle

# 错：扁平字段 → ValueError: No style found for state normal
style = {"font_size": 16, "font_color": (255, 255, 255)}

# 对：
style = {
    "normal": S(font_size=16, font_color=...),
    "hover":  S(font_size=16, font_color=...),
    "press":  S(font_size=16, font_color=...),
    "disabled": S(font_size=16, font_color=...),
}
```

## 按键名要用 pyglet

```python
arcade.key.name(sym)                       # 不存在！AttributeError
from pyglet.window import key as pkey
pkey.symbol_string(sym)                    # "W" / "F1" / "SPACE"
```

## arcade.Texture 只吃 RGBA

```python
Image.new("RGB", ...)   # ValueError: Image mode is not RGBA
Image.new("RGBA", ...)  # 对
```

## draw_text 每帧重建字形会告警

用 `arcade.Text` 对象缓存，或 `zhugongye/ui.py` 里的 `TextCache`。

## 全屏不要传尺寸

```python
window.set_fullscreen(True)          # 对：保持 Windows 分辨率不变
window.set_fullscreen(True, width=1920, height=1080)   # 会切显示器分辨率
```

## 窗口缩放后相机要手动更新

`camera.match_window()` 读的是 `window.rect`，某些时机还没更新。
直接赋 viewport / projection / scissor 更可靠，见 `zhugongye/camera.py`。

---

# 第四条：素材怎么沟通

**不要猜素材编号。** 猜错过很多次。

- 全编号总表：`docs/atlas/sheet-colored.png`（Kenney 原图 49×22 排布）
- 编号规则：`row, col = divmod(index, 49)`
- 详细说明：`docs/atlas/README.md`

**改素材前，先用编号渲染一张 PNG 给用户看，确认后再写进游戏。**
把错误暴露在图片阶段，而不是等跑起来才发现整张图诡异。

## 已验证的素材编号

| 用途 | 编号 | 说明 |
|---|---|---|
| 标准墙体 | 18,19,20,67,68,69,116,117,118 | 九宫格，见下 |
| 标准地面 | 0 | **100% 透明的空图**，等于"纯色填充" |
| 地面装饰 | 1 | |
| 开关 开/关 | 493 / 494 | |
| 按钮底 | 760 | 米白底，上面必须用深色字 |
| 扑克牌 | 804/853/902/951 起各 13 张 | 红心/方片/黑桃/梅花，A→K |
| 主题格 | 440,489,…,1077（14 个） | 列步长 49 |

## 墙体是九宫格，且实线边朝**外**

实测每格的实线边：

```
#18 上+左   #19 上    #20 上+右
#67 左      #68 无    #69 右
#116 下+左  #117 下   #118 下+右
```

房间的墙要把这面朝**屋内**，所以整张九宫格**旋转 180°** 再用：

```
房间左上角 -> #118    上边 -> #117    右上角 -> #116
房间左边   -> #69     内部 -> #68     右边   -> #67
房间左下角 -> #20     下边 -> #19     右下角 -> #18
```

代码：`tiles.border_index(x, y, w, h)`

## 主题格用「#」字切九宫格

`CORNER = 5`（5+6+5=16）。四角固定不拉伸，四边单向拉伸，中心双向拉伸。
代码：`zhugongye/themes.py`

---

# 第五条：视觉对比度

素材原色是米白 `#cfc6b8`——**浅色底**。
在浅色素材上写浅色字 = 看不见。

按钮文字颜色要按底色亮度自动选，见 `menu.py` 的 `text_colour_for()`。
画在 760 号按钮上的字用 `COLOUR_ON_LIGHT`。

---

# 第六条：别忘了更新文档

改了玩家可见的行为，就更新 `README.md`：
操作表、玩法、结构、踩过的坑。

---

# 交付前自检

```bash
.venv-new\Scripts\python.exe -m compileall -q zhugongye tools
.venv-new\Scripts\python.exe -m tools.screenshot
```

然后**打开 `docs/screens/` 里的图看一眼**。没看过就别交付。
