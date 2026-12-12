# 已踩过的坑

每条都是实际踩过、实际修过的。**改代码前扫一眼，能省一轮返工。**

每条格式：现象 → 根因 → 正确做法。

---

## Arcade

### 文字整体偏移到右边

**现象**：按钮文字跑到按钮右侧，标题跑到窗口右上角。

**根因**：`arcade.Text(x, y, width=300, align="center")` 里的 `x` 是**排版框左边缘**，
不是中心。实测 `Text("ABCDE", 100, 200, width=300, align="center")`
→ `left=100, right=400`，整体右移半个框宽。

**正确**：用 anchor 定位。

```python
arcade.Text("开始游戏", cx, cy, anchor_x="center", anchor_y="center")
```

### 九宫格贴图被压坏

**现象**：按钮边框只剩细线，角落出现竖条。

**根因**：`NinePatchTexture` 的 `left/right/top/bottom` 是**边框宽度**，不是坐标。
传整格尺寸（16）等于把整张图都当边框。

**正确**：

```python
arcade.gui.NinePatchTexture(
    left=5, right=5, bottom=5, top=5,   # CORNER = 5（5+6+5=16）
    texture=tiles.texture(tile),
)
```

### 构建直接崩溃：No style found for state normal

**根因**：`UITextureButton` 的 `style` 必须是**按状态分组**的字典。
只给扁平字段（`font_size=...`）会抛异常。

**正确**：

```python
S = arcade.gui.UITextureButtonStyle
style = {
    "normal":   S(font_size=16, font_color=...),
    "hover":    S(font_size=16, font_color=...),
    "press":    S(font_size=16, font_color=...),
    "disabled": S(font_size=16, font_color=...),
}
```

### 按键名显示成「键119」

**根因**：`arcade.key.name` **不存在**（AttributeError）。

**正确**：

```python
from pyglet.window import key as pkey
pkey.symbol_string(sym)     # "W" / "F1" / "SPACE"
```

### Image mode is not RGBA

**根因**：`arcade.Texture` 算碰撞箱时要求 RGBA。

**正确**：`Image.new("RGBA", ...)`，别用 `"RGB"`。

### draw_text 性能告警

**现象**：`PerformanceWarning: draw_text is an extremely slow function`。

**正确**：用 `arcade.Text` 对象缓存，见 `ui.TextCache`。

### 窗口缩放后相机没跟上

**根因**：`camera.match_window()` 读的是 `window.rect`，某些时机还没更新。
另外 `window.dispatch_event("on_resize")` **不会**调用 `View.on_resize`。

**正确**：直接赋 viewport / projection / scissor，见 `camera.DragCamera.on_resize`。

**顺带**：`Camera2D.unproject()` 返回的是 **`Vec3`**，不是二元组。
`p = cam.unproject((x, y)); wx, wy = p.x, p.y`

### 全屏会改掉 Windows 分辨率

**根因**：`set_fullscreen(True, width=..., height=...)` 会调 `screen.set_mode()`。

**正确**：不传尺寸。`window.set_fullscreen(True)` 走的是
`width = screen.width` 分支，不切分辨率。

---

## 素材

### 墙体朝向反了

**现象**：房间的墙看外侧，像从房子外面看。

**根因**：9 个墙体素材的**实线边朝九宫格外侧**：

```
#18 上+左   #19 上    #20 上+右
#67 左      #68 无    #69 右
#116 下+左  #117 下   #118 下+右
```

直接把这张九宫格铺在外圈，装饰面就朝屋外了。

**正确**：整张九宫格**旋转 180°** 再用。

```
房间左上角 -> #118    上边 -> #117    右上角 -> #116
房间左边   -> #69     内部 -> #68     右边   -> #67
房间左下角 -> #20     下边 -> #19     右下角 -> #18
```

### 地面消失

**根因**：`#0` 是 **100% 透明**的空图（实测 0 个不透明像素）。
给它染色得到的是全透明，地面直接没了。

**正确**：它本身就是「纯色填充」的意思，直接生成实心色块 `(26, 20, 34)`。

### 文字看不清

**根因**：素材原色是米白 `#cfc6b8`（浅色底），配浅色文字等于隐形。
760 号按钮底、主题格都是这个底色。

**正确**：按底色亮度自动选字色，见 `menu.text_colour_for`。
`COLOUR_ON_LIGHT = (32, 26, 40)`。

### 颜色往返掉 1

**现象**：输入 `#22bbff` 回车后变成 `#21bbff`。

**根因**：RGB→HSV→RGB 用 `int()` 截断。

**正确**：`int(round(c * 255))`。12 组测试全过。

---

## 验证方式

### 截图全黑

三个原因，逐个排查：

1. **`dispatch_event("on_draw")` 不会调用 `View.on_draw`**（实测命中数 0）。
   手动调 `view.on_draw()` 也只污染缓冲区。必须走正常主循环。
2. **`get_image()` 必须在 `flip()` 之前**。flip 会交换前后缓冲，
   之后读到的是空的后缓冲。
3. **HiDPI 下返回 2 倍尺寸**（600×400 的窗口返回 1200×800），要缩回逻辑尺寸。

### 静默测试全绿，实际一团糟

`visible=False` 只证明「没抛异常」，不证明「画对了」。
上面那个文字偏移的 bug，测试全绿，实际主菜单完全没法看。

**规矩：视觉问题必须出 PNG 看过再交付。**

---

## 工具链

### PowerShell 改 UTF-8 源码会乱码

**现象**：`-replace` 之后中文变乱码、行被合并。

**正确**：改文件一律用 write/edit 工具，不要用 PowerShell 做字符串替换。

### pip 装包卡住

**根因**：curl/TLS 吊销检查在 `files.pythonhosted.org` 上失败，下载被截断。

**正确**：`--ssl-no-revoke`，或改用镜像源。

### web_fetch 抓不到 GitHub

**根因**：本机 hosts 把 `github.com` / `raw.githubusercontent.com` 等 29 个域名
全部指向 `127.0.0.1`（代理软件的「GitHub 加速」）。`curl` 能被代理接管，
Node 的 `fetch` 不行。

**正确**：抓 GitHub 用 `curl.exe -s --ssl-no-revoke <url>`。
Arcade 的 API 更该直接读 `.venv-new/Lib/site-packages/arcade/`，比网页全。

---

## 本轮新增

### 子 agent 在 plan mode 下无法改文件

**现象**：`subagent` 派出去只交回一份方案，一个字都没写。

**根因**：子 agent 调 `exit_plan_mode` 会被拒：
`human interaction is unavailable while the calling agent is owned by
another live agent`。它没有审批通道，只能停在计划模式。

**正确**：在 plan mode 下，**主会话自己动手**，别指望子 agent 落地。
子 agent 仍适合做「勘察 + 出方案」，它们的产出交给主会话执行。

### Camera2D.projection 的 setter 会乘上 zoom

**现象**：窗口尺寸变几次之后，缩放系数越来越偏。

**根因**：`projection` 的 setter 内部会把矩形乘上当前 `camera.zoom`，
于是「基准投影」被永久改掉。

**正确**：赋基准投影前先把 zoom 归 1，赋完再恢复。

```python
zoom = self._zoom
self.camera.zoom = 1.0
self.camera.projection = rect
self.camera.zoom = zoom
```

### 锚点缩放和 clamp 会打架

**现象**：测缩放锚点时误差几百像素。

**根因**：`clamp()` 在地图比视口小时会强行居中，把锚点补偿覆盖掉。
这不是 bug，是边界规则的正常行为。

**正确**：测纯数学用足够大的地图（比如 8000×6000）；真实地图上要接受
「贴边时无法保持锚点」这个限制。

### #843 砖墙的砖缝是透空的

**现象**：平铺砖墙后从砖缝里看见地面，像墙漏光。

**根因**：#843 每 4 行就有 1 行完全透明（砖块之间的灰缝）。

**正确**：先铺一层深色实底再叠砖纹。

```python
arcade.draw_lbwh_rectangle_filled(left, bottom, cell, cell, (44, 38, 54))
self._blit(self.tiles.wall_tile, x, y)
```

### 房间必须小于视口才看得见墙

**现象**：开局画面里一片地面，找不到墙。

**根因**：1280×720 窗口、CELL=48 时只能看到 26×15 格。
原来房间 40×24，玩家在正中离墙 12 格，墙全在视野外。

**正确**：房间（含墙）不超过 26×15。现在是 22×13 + 一圈墙 = 24×15。
