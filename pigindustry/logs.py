"""Crash reports and session logs.

The game used to die silently when a single tile dropped an unknown item id
(KeyError: 'dirt' raised from the renderer). This module makes every unexpected
exception leave a readable report on disk, so the next crash can be diagnosed
without guessing.

Files (all under logs/, git-ignored):

* crash-<time>-<pid>.txt   -- human readable, with a world snapshot
* crash-<time>-<pid>.json  -- same data, machine readable
* crash-<time>-<pid>.png   -- last frame, when a display still exists
* session-<time>-<pid>.log -- everything printed during a run

Nothing here ever raises: a reporting bug must not hide the original bug.
"""
from __future__ import annotations

import collections
import json
import os
import platform
import sys
import threading
import time
import traceback

from .config import LOGS, ROOT

VERSION = "unknown"

#: Ring buffer of recent player actions, filled by App via trace().
_actions: collections.deque = collections.deque(maxlen=40)
_session_path = None
_installed = False
_handled: set = set()


# ----------------------------------------------------------------- helpers
def _version() -> str:
    if VERSION != "unknown":
        return VERSION
    try:
        from . import __version__

        return __version__
    except Exception:
        return "unknown"


def ensure_dir():
    try:
        LOGS.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    return LOGS


def stamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def _unique_name() -> str:
    """crash name that never overwrites an earlier report (same-second safe)."""
    base = "crash-%s-%d" % (stamp(), os.getpid())
    name, n = base, 1
    while (LOGS / (name + ".txt")).exists():
        n += 1
        name = "%s-%d" % (base, n)
    return name


def trace(action: str, **detail) -> None:
    """Record one player-facing action (cheap, called from hot paths)."""
    try:
        _actions.append({"at": time.strftime("%H:%M:%S"), "action": action, **detail})
    except Exception:
        pass


def start_session():
    """Begin the per-run log file (idempotent)."""
    global _session_path
    if _session_path is not None:
        return _session_path
    try:
        ensure_dir()
        path = LOGS / ("session-%s-%d.log" % (stamp(), os.getpid()))
        path.write_text(
            "# pig-industry session %s\n# version=%s python=%s platform=%s\n"
            % (stamp(), _version(), platform.python_version(), platform.platform()),
            encoding="utf-8",
        )
        _session_path = path
    except Exception:
        _session_path = None
    return _session_path


def session_log(line: str) -> None:
    """Append one line to the current session file (best effort)."""
    path = start_session()
    if path is None:
        return
    try:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("[%s] %s\n" % (time.strftime("%H:%M:%S"), line))
    except Exception:
        pass


# ------------------------------------------------------------ world state
def _tile_snapshot(app, radius: int = 2):
    try:
        world = app.world
        px, py = app.player.tile_pos()
        out = []
        for y in range(py - radius, py + radius + 1):
            row = []
            for x in range(px - radius, px + radius + 1):
                if not world.inside(x, y):
                    row.append(" ..")
                else:
                    mark = "@" if (x, y) == (px, py) else " "
                    row.append(mark + world.tile_at(x, y)[:8].rjust(8))
            out.append("y=%+3d" % y + " |".join(row))
        return out
    except Exception as exc:  # noqa: BLE001
        return ["<地块快照失败: %s>" % exc]


def snapshot(app) -> dict:
    """Everything useful about the moment of the crash."""
    info = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": _version(),
        "python": sys.version.split()[0],
        "executable": sys.executable,
        "platform": platform.platform(),
        "cwd": os.getcwd(),
        "root": str(ROOT),
        "argv": list(sys.argv),
    }
    try:
        import pygame

        info["pygame"] = pygame.version.ver
        info["sdl"] = ".".join(str(v) for v in pygame.get_sdl_version())
    except Exception:
        info["pygame"] = "unavailable"
    if app is None:
        return info
    try:
        world = app.world
        player = app.player
        held = player.held()
        info["seed"] = world.seed
        info["turn"] = world.turn_count
        info["tick"] = world.tick_count
        info["world_size"] = [world.w, world.h]
        info["player"] = {
            "tile": list(player.tile_pos()),
            "facing": getattr(player, "facing", None),
            "held": None if held is None else {"id": held.id, "count": held.count},
            "hotbar": getattr(player, "hotbar", None),
        }
        cursor = getattr(app, "cursor", None)
        info["cursor_item"] = None if cursor is None else {"id": cursor.id, "count": cursor.count}
        info["window"] = type(app.window).__name__ if getattr(app, "window", None) else None
        info["paused"] = bool(getattr(app, "paused", False))
        info["scene"] = {
            "machines": len(world.machines),
            "cables": sum(1 for _ in world.cable_positions()),
            "drops": [
                {"id": d.item, "n": d.count, "x": round(d.x, 2), "y": round(d.y, 2)}
                for d in world.drops[:24]
            ],
        }
        info["nearby_tiles"] = _tile_snapshot(app)
        info["game_log"] = ["T%4d %s" % (turn, msg) for turn, msg in list(world.logs)[-40:]]
    except Exception as exc:  # noqa: BLE001
        info["snapshot_error"] = "%s: %s" % (type(exc).__name__, exc)
    info["actions"] = list(_actions)
    return info


def _format_text(exc_type, exc, tb, info: dict) -> str:
    lines = [
        "=" * 78,
        "猪工业 崩溃报告 / Pig Industry crash report",
        "=" * 78,
        "时间      : %s" % info.get("time"),
        "版本      : %s" % info.get("version"),
        "异常      : %s: %s" % (getattr(exc_type, "__name__", exc_type), exc),
        "Python    : %s  pygame %s  SDL %s"
        % (info.get("python"), info.get("pygame"), info.get("sdl")),
        "平台      : %s" % info.get("platform"),
        "工作目录  : %s" % info.get("cwd"),
        "命令行    : %s" % " ".join(info.get("argv") or []),
        "发生位置  : %s" % (info.get("note") or "-"),
        "",
        "---- 世界状态 ------------------------------------------------------",
        "种子 %s  回合 %s  tick %s  尺寸 %s"
        % (info.get("seed"), info.get("turn"), info.get("tick"), info.get("world_size")),
    ]
    player = info.get("player") or {}
    lines.append(
        "玩家 %s  手持 %s  打开界面 %s"
        % (player.get("tile"), player.get("held"), info.get("window"))
    )
    scene = info.get("scene") or {}
    lines.append(
        "机器 %s  电缆 %s  掉落物 %s"
        % (scene.get("machines"), scene.get("cables"), len(scene.get("drops") or []))
    )
    for d in scene.get("drops") or []:
        lines.append("  - %s x%s" % (d["id"], d["n"]))
    lines.append("")
    lines.append("附近地块（@ 为玩家位置）：")
    lines.extend("  " + row for row in (info.get("nearby_tiles") or []))
    lines.append("")
    lines.append("---- 游戏日志（最近 40 条）-----------------------------------------")
    lines.extend("  " + row for row in (info.get("game_log") or []))
    lines.append("")
    lines.append("---- 操作轨迹（最近 40 条）-----------------------------------------")
    for a in info.get("actions") or []:
        rest = {k: v for k, v in a.items() if k not in ("at", "action")}
        lines.append("  %s %s %s" % (a.get("at"), a.get("action"), rest if rest else ""))
    lines.append("")
    lines.append("---- 调用栈 --------------------------------------------------------")
    lines.extend(traceback.format_exception(exc_type, exc, tb))
    lines.append("")
    lines.append("提示：把本文件整个发出来即可定位问题。")
    lines.append("")
    return "\n".join(str(x).rstrip("\n") for x in lines)


def capture(exc_type=None, exc=None, tb=None, app=None, note: str = "") -> dict:
    """Write a crash report and return its metadata. Never raises."""
    if exc_type is None:
        exc_type, exc, tb = sys.exc_info()
    result = {"ok": False, "txt": None, "json": None, "png": None, "summary": ""}
    try:
        key = "%s:%s" % (getattr(exc_type, "__name__", exc_type), exc)
        if key in _handled:
            result["summary"] = key
            result["duplicate"] = True
            return result
        _handled.add(key)
    except Exception:
        pass
    try:
        ensure_dir()
        info = snapshot(app)
        if note:
            info["note"] = note
        name = _unique_name()
        txt_path = LOGS / (name + ".txt")
        json_path = LOGS / (name + ".json")
        text = _format_text(exc_type or RuntimeError, exc, tb, info)
        txt_path.write_text(text, encoding="utf-8")
        result["txt"] = str(txt_path)
        try:
            payload = dict(info)
            payload["error"] = "%s: %s" % (getattr(exc_type, "__name__", exc_type), exc)
            payload["traceback"] = "".join(traceback.format_exception(exc_type, exc, tb))
            json_path.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
            result["json"] = str(json_path)
        except Exception:
            pass
        result["png"] = _save_frame(app, name)
        result["ok"] = True
        result["summary"] = "%s: %s" % (getattr(exc_type, "__name__", "Error"), exc)
        session_log("CRASH %s -> %s" % (result["summary"], txt_path))
        try:
            print("[猪工业] 已生成崩溃报告: %s" % txt_path, file=sys.stderr, flush=True)
        except Exception:
            pass
    except Exception as inner:  # noqa: BLE001
        try:
            print("[猪工业] 崩溃报告写入失败: %s" % inner, file=sys.stderr, flush=True)
        except Exception:
            pass
    return result


def _save_frame(app, name: str):
    """Store the last rendered frame, if a display still exists."""
    try:
        import pygame

        # Prefer the last frame that rendered successfully: by the time a
        # reporting hook runs, the current draw may have died half-way.
        surf = getattr(app, "last_frame", None) if app is not None else None
        if surf is None:
            surf = pygame.display.get_surface()
        if surf is None:
            return None
        path = LOGS / (name + ".png")
        pygame.image.save(surf, str(path))
        return str(path)
    except Exception:
        return None


# ------------------------------------------------------------- integration
def install(app=None) -> None:
    """Route uncaught exceptions (main thread and any other) to a report."""
    global _installed
    if _installed:
        return
    _installed = True
    start_session()
    previous = sys.excepthook

    def hook(exc_type, exc, tb):
        if issubclass(exc_type, KeyboardInterrupt):
            previous(exc_type, exc, tb)
            return
        report = capture(exc_type, exc, tb, app)
        if not report.get("ok"):
            previous(exc_type, exc, tb)

    sys.excepthook = hook
    try:

        def thread_hook(args):
            if args.exc_type is SystemExit:
                return
            capture(
                args.exc_type,
                args.exc_value,
                args.exc_traceback,
                app,
                note="线程 %s" % getattr(args.thread, "name", "?"),
            )

        threading.excepthook = thread_hook
    except Exception:
        pass


def list_reports(limit: int = 10):
    """Newest crash reports, for the DEBUG panel."""
    out = []
    try:
        ensure_dir()
        files = sorted(LOGS.glob("crash-*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
        for path in files[:limit]:
            first = ""
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        if line.startswith("异常"):
                            first = line.split(":", 1)[-1].strip()
                            break
            except Exception:
                pass
            try:
                mtime = time.strftime("%m-%d %H:%M:%S", time.localtime(path.stat().st_mtime))
                size = path.stat().st_size
            except Exception:
                mtime, size = "", 0
            out.append({"path": str(path), "time": mtime, "error": first, "size": size})
    except Exception:
        pass
    return out


def read_report(path: str, tail: int = 12):
    """Last 'tail' lines of a report, best effort."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
        return lines[-tail:]
    except Exception as exc:  # noqa: BLE001
        return ["<读取失败: %s>" % exc]


def latest_report_path():
    reports = list_reports(1)
    return reports[0]["path"] if reports else None


def open_in_explorer(path: str) -> None:
    """Reveal a report in the OS file manager."""
    try:
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606
        elif sys.platform == "darwin":
            os.system('open "%s"' % path)
        else:
            os.system('xdg-open "%s"' % path)
    except Exception:
        pass


def reset_for_tests() -> None:
    """Clear dedup state so tests can capture two identical errors."""
    _handled.clear()
    _actions.clear()
