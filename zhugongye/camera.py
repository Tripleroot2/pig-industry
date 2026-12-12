"""可拖动、带边界钳制的 2D 相机。

行为
----
- 鼠标左键按住拖动时，地图跟着鼠标走（不是镜头跟着角色）。
- 镜头不能移出地图范围，最多超出地图边缘 EDGE_SLACK 像素——
  这就是「硬性停住」的位置。
- 相机位置以**视口左下角**为准（Arcade 的 Camera2D 就是这个语义）。

窗口缩放时约定
--------------
世界坐标是像素，原点在地图左下角。相机 viewport 始终等于窗口大小，
所以窗口怎么拉都只是「看得更多/更少」，不会把画面压变形。
"""

from __future__ import annotations

import arcade
from arcade.camera import Camera2D

#: 允许超出地图边缘的像素数。0 表示严格停在地图边界。
EDGE_SLACK = 64

#: 缩放范围。0.5 倍能看到大半个房间，2 倍能看清像素。
MIN_ZOOM = 0.5
MAX_ZOOM = 2.0
#: 滚轮一格改变多少缩放。
ZOOM_STEP = 0.5
#: 缩放吸附阈值：离 1.0 比这还近就吸回 1.0，保证 0.5/1.0/1.5/2.0 是准的档位。
ZOOM_SNAP = 0.4


class DragCamera:
    """把 Camera2D 包一层，负责拖动和边界钳制。"""

    def __init__(self, world_width: float, world_height: float):
        self.camera = Camera2D()
        #: 地图尺寸（像素）。
        self.world_width = world_width
        self.world_height = world_height
        #: 拖动状态。
        self.dragging = False
        self._last = (0.0, 0.0)
        #: 当前缩放。Camera2D 的 projection 保持 1:1 作为基准，
        #: 缩放直接改 camera.zoom，位置由 set_zoom 补偿。
        self._zoom = 1.0

    # ------------------------------------------------------------ 缩放
    @property
    def zoom(self) -> float:
        return self._zoom

    def view_size(self) -> tuple[float, float]:
        """当前缩放下的可视世界尺寸（像素）。

        钳制和居中都得用这个，否则在非 1 倍缩放时会按屏幕像素算，位置就错了。
        """
        return (self.camera.viewport_width / self._zoom,
                self.camera.viewport_height / self._zoom)

    def screen_to_world(self, x: float, y: float) -> tuple[float, float]:
        """屏幕坐标 -> 世界坐标（考虑缩放）。"""
        pos = self.camera.position
        return (pos.x + x / self._zoom, pos.y + y / self._zoom)

    def set_zoom(self, new_zoom: float, anchor_screen=None) -> None:
        """改缩放，并让锚点下面的世界坐标保持不动。

        Arcade 的 zoom 是**围绕投影中心**缩放的，所以想让某个点固定，
        只能改 position，不能改投影矩形。推导：
            世界 = 相机左下角 + 屏幕 / 缩放
        要让锚点 (ax, ay) 下的世界点 (wx, wy) 在缩放前后相同：
            新左下角 = (wx, wy) - (ax, ay) / 新缩放
        """
        new_zoom = max(MIN_ZOOM, min(MAX_ZOOM, new_zoom))
        # 靠近 1.0 时吸回去，保证滚轮能准确停在整数档位。
        if abs(new_zoom - 1.0) < ZOOM_SNAP * ZOOM_STEP * 0.5:
            new_zoom = 1.0
        old_zoom = self._zoom
        if abs(new_zoom - old_zoom) < 1e-9:
            return

        if anchor_screen is None:
            anchor_screen = (self.camera.viewport_width / 2.0,
                             self.camera.viewport_height / 2.0)
        ax, ay = anchor_screen

        wx, wy = self.screen_to_world(ax, ay)
        self._zoom = new_zoom
        self.camera.zoom = new_zoom
        self.set_position(wx - ax / new_zoom, wy - ay / new_zoom)

    def zoom_by(self, steps: float, anchor_screen=None) -> None:
        """按滚轮格数缩放。steps 为正放大。"""
        self.set_zoom(self._zoom + steps * ZOOM_STEP, anchor_screen)

    # ------------------------------------------------------------ 边界
    def clamp(self, left: float, bottom: float) -> tuple[float, float]:
        """把视口左下角限制在地图范围内（含 EDGE_SLACK 余量）。"""
        vw, vh = self.view_size()

        min_left = -EDGE_SLACK
        max_left = self.world_width - vw + EDGE_SLACK
        min_bottom = -EDGE_SLACK
        max_bottom = self.world_height - vh + EDGE_SLACK

        # 地图比窗口还小时，两边都塞不满，就居中。
        if max_left < min_left:
            left = (self.world_width - vw) / 2.0
        else:
            left = min(max(left, min_left), max_left)

        if max_bottom < min_bottom:
            bottom = (self.world_height - vh) / 2.0
        else:
            bottom = min(max(bottom, min_bottom), max_bottom)

        return left, bottom

    def set_position(self, left: float, bottom: float) -> None:
        """按需钳制后设置视口左下角。"""
        left, bottom = self.clamp(left, bottom)
        self.camera.position = (left, bottom)

    def center_on(self, x: float, y: float) -> None:
        """让世界坐标 (x, y) 出现在视口中心。"""
        vw, vh = self.view_size()
        self.set_position(x - vw / 2.0, y - vh / 2.0)

    # ------------------------------------------------------------ 拖动
    def start_drag(self, x: float, y: float) -> None:
        self.dragging = True
        self._last = (x, y)

    def stop_drag(self) -> None:
        self.dragging = False

    def drag_to(self, x: float, y: float) -> None:
        """鼠标移到 (x, y)：地图跟着走，方向和手一致。"""
        if not self.dragging:
            return
        dx = x - self._last[0]
        dy = y - self._last[1]
        self._last = (x, y)
        pos = self.camera.position
        # 窗口坐标 y 向上，视口 bottom 也向上，所以两者同号相减即可。
        self.set_position(pos.x - dx, pos.y - dy)

    # ------------------------------------------------------------ 窗口
    def on_resize(self, width=None, height=None) -> None:
        """窗口尺寸变了：让相机重新贴合窗口，再把位置钳回合法范围。

        这里直接设 viewport / projection，而不是用 match_window()，
        因为 match_window 读的是 window.rect，在某些调用时机下还没更新。
        """
        if width is None or height is None:
            width, height = self.camera._window.size  # noqa: SLF001
        rect = arcade.LRBT(0, width, 0, height)
        self.camera.viewport = rect
        # projection 的 setter 会乘上当前 zoom，导致基准投影被永久改掉、
        # 缩放系数越算越偏。赋基准投影时先临时把 zoom 归 1。
        zoom = self._zoom
        self.camera.zoom = 1.0
        self.camera.projection = rect
        self.camera.zoom = zoom
        self.camera.scissor = rect
        pos = self.camera.position
        self.set_position(pos.x, pos.y)

    def use(self) -> None:
        """之后画的都是世界坐标。"""
        # 画面边界要跟着窗口走，再套用相机。
        self.camera.use()
