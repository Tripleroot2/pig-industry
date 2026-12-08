"""资源路径（源码与打包两种方式都要能找到文件）。"""

from __future__ import annotations

import sys
from pathlib import Path

#: 包内资源目录（logo 等）：zhugongye/resources
RESOURCE_BASE = Path(__file__).parent


def _project_root() -> Path:
    """仓库根目录：源码运行时是 zhugongye 的上一级，打包后是解包目录。"""
    frozen_dir = getattr(sys, "_MEIPASS", None)
    if frozen_dir:
        return Path(frozen_dir)
    return RESOURCE_BASE.parent.parent


#: 仓库根目录（assets/ 与 kenney 素材在这里）。
PROJECT_ROOT = _project_root()

# logo
LOGO = RESOURCE_BASE / "logo.png"
#: 用户提供的小猪素材。
PIG = PROJECT_ROOT / "assets" / "player" / "pig.png"