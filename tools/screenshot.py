"""把各个界面渲染成 PNG，用于目视检查。

用法：python -m tools.screenshot

踩过的坑：
1. 必须走正常主循环；window.dispatch_event('on_draw') 不会调用 View.on_draw。
2. get_image() 必须在 flip() 之前调用，否则读到空的后缓冲。
3. HiDPI 下 get_image() 返回 2 倍尺寸，统一缩回逻辑尺寸。
4. 窗口 visible=False，不会弹出来打扰人。
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import arcade

from zhugongye.config import Settings
from zhugongye.menu import BindView, MainMenuView, SettingsView, ThemeView
from zhugongye.view import SCREEN_HEIGHT, SCREEN_TITLE, SCREEN_WIDTH, MyGameView
from zhugongye.world import SWITCH_CELL

OUT = pathlib.Path(__file__).resolve().parents[1] / "docs" / "screens"


class Shooter(arcade.Window):
    """在主循环里逐个 view 截图。每个 view 给两帧，让 UI 完成布局。"""

    def __init__(self):
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE,
                         visible=False, resizable=True)
        self.settings = Settings()
        self.jobs = []
        self.index = 0
        self.warm = 0

    def setup(self):
        menu = MainMenuView(self.settings)
        sv = SettingsView(self.settings, menu)
        bv = BindView(self.settings, sv)
        tv = ThemeView(self.settings, sv)

        game = MyGameView()
        game.settings = self.settings
        sx, sy = SWITCH_CELL
        while tuple(game.player) != (sx, sy):
            dx = 1 if sx > game.player[0] else (-1 if sx < game.player[0] else 0)
            dy = 1 if sy > game.player[1] else (-1 if sy < game.player[1] else 0)
            game.try_move(dx, dy)

        self.jobs = [
            ("main-menu", menu),
            ("settings", sv),
            ("binds", bv),
            ("theme", tv),
            ("game-blackjack", game),
        ]

    def shoot(self, name):
        image = arcade.get_image()          # flip 之前
        if image.size != (self.width, self.height):
            image = image.resize((self.width, self.height))
        image.convert("RGB").save(OUT / (name + ".png"))
        print("%-16s %s" % (name, image.size))

    def on_draw(self):
        if self.index >= len(self.jobs):
            return
        name, view = self.jobs[self.index]
        if self.current_view is not view:
            self.show_view(view)
            self.warm = 0
            return
        view.on_draw()
        self.warm += 1
        if self.warm >= 2:          # 等 UI 布局稳定再截
            self.shoot(name)
            self.index += 1
            self.warm = 0

    def on_update(self, dt):
        if self.index >= len(self.jobs):
            print("写入", OUT)
            self.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    w = Shooter()
    w.setup()
    w.run()


if __name__ == "__main__":
    main()
