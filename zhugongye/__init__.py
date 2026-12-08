"""猪工业 —— 基于 Arcade 的 2D 游戏（由 arcade-new-game 脚手架改造）。"""

from __future__ import annotations

import arcade
from arcade.future.splash import ArcadeSplash

from zhugongye.config import Settings
from zhugongye.version import version
from zhugongye.view import SCREEN_HEIGHT, SCREEN_TITLE, SCREEN_WIDTH

__all__ = ["main", "version"]


def main():
    """开窗、放 splash、进主菜单。"""
    from zhugongye.menu import MainMenuView

    window = arcade.Window(
        SCREEN_WIDTH, SCREEN_HEIGHT, title=SCREEN_TITLE, resizable=True)
    window.set_minimum_size(640, 400)

    settings = Settings.load()
    window.show_view(
        ArcadeSplash(MainMenuView(settings), dark_mode=True, duration=1.5))
    window.run()
