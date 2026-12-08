"""右上角日志。

分两级：
- 普通日志：玩家看得懂的操作结果，例如扣血、开门。
- debug 日志：内部流程，例如「触发 21 点游戏」。可在设置里关掉。
"""

from __future__ import annotations

import collections

#: 最多保留多少条。
MAX_LINES = 14

NORMAL = "normal"
DEBUG = "debug"


class Log:
    """一个定长的消息队列。"""

    def __init__(self, show_debug: bool = True):
        self.show_debug = show_debug
        self._lines = collections.deque(maxlen=MAX_LINES)

    def add(self, text: str, kind: str = NORMAL) -> None:
        """记一条。debug 条目即使被隐藏也会入库，开关一开就能看到。"""
        self._lines.append((kind, text))

    def debug(self, text: str) -> None:
        self.add(text, DEBUG)

    def visible(self) -> list[tuple[str, str]]:
        """当前该显示的那些。"""
        if self.show_debug:
            return list(self._lines)
        return [(k, t) for k, t in self._lines if k != DEBUG]

    def clear(self) -> None:
        self._lines.clear()
