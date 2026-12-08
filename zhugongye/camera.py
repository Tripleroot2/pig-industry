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

    # ------------------------------------------------------------ 边界
    def clamp(self, left: float, bottom: float) -> tuple[float, float]:
        """把视口左下角限制在地图范围内（含 EDGE_SLACK 余量）。"""
        vw = self.camera.viewport_width
        vh = self.camera.viewport_height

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
        vw = self.camera.viewport_width
        vh = self.camera.viewport_height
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
        self.camera.projection = rect
        self.camera.scissor = rect
        pos = self.camera.position
        self.set_position(pos.x, pos.y)

    def use(self) -> None:
        """之后画的都是世界坐标。"""
        # 画面边界要跟着窗口走，再套用相机。
        self.camera.use()
