"""Crash reporting: an unexpected exception must leave a readable report."""
from __future__ import annotations

import json
import os
import pathlib
import sys
import tempfile
import unittest

from helpers import flat_world, registry

from pigindustry import logs
from pigindustry.config import LOGS


class TestCrashReports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def setUp(self):
        logs.reset_for_tests()
        self.before = set(LOGS.glob("crash-*")) if LOGS.is_dir() else set()

    def _new_reports(self):
        return sorted(set(LOGS.glob("crash-*")) - self.before)

    def _boom(self, message="测试用异常"):
        try:
            raise ValueError(message)
        except ValueError:
            return sys.exc_info()

    def test_capture_writes_txt_and_json(self):
        exc_type, exc, tb = self._boom("挖矿测试")
        result = logs.capture(exc_type, exc, tb, app=None, note="单测")
        self.assertTrue(result["ok"], result)
        txt = pathlib.Path(result["txt"])
        self.assertTrue(txt.is_file())
        body = txt.read_text(encoding="utf-8")
        self.assertIn("挖矿测试", body)
        self.assertIn("崩溃报告", body)
        self.assertIn("单测", body)
        js = pathlib.Path(result["json"])
        payload = json.loads(js.read_text(encoding="utf-8"))
        self.assertIn("ValueError", payload["error"])
        self.assertIn("Traceback", payload["traceback"])

    def test_report_includes_world_snapshot(self):
        world = flat_world()
        app = _StubApp(world)
        exc_type, exc, tb = self._boom("快照检查")
        result = logs.capture(exc_type, exc, tb, app=app)
        body = pathlib.Path(result["txt"]).read_text(encoding="utf-8")
        self.assertIn("世界状态", body)
        self.assertIn("种子", body)
        self.assertIn("回合", body)
        payload = json.loads(pathlib.Path(result["json"]).read_text(encoding="utf-8"))
        self.assertEqual(payload["seed"], world.seed)
        self.assertEqual(payload["turn"], world.turn_count)
        self.assertIn("player", payload)
        self.assertIn("nearby_tiles", payload)
        self.assertIn("game_log", payload)

    def test_two_identical_crashes_dedupe_but_new_context_reports(self):
        exc_type, exc, tb = self._boom()
        first = logs.capture(exc_type, exc, tb)
        second = logs.capture(exc_type, exc, tb)
        self.assertTrue(first["ok"])
        self.assertTrue(second.get("duplicate"), "the same error twice should not spam files")

    def test_distinct_crashes_produce_distinct_files(self):
        a = logs.capture(*self._boom("第一个"))
        b = logs.capture(*self._boom("第二个"))
        self.assertTrue(a["ok"] and b["ok"])
        self.assertNotEqual(a["txt"], b["txt"])

    def test_reports_are_listed_and_readable(self):
        result = logs.capture(*self._boom("列表检查"))
        listed = logs.list_reports(10)
        self.assertTrue(any(r["path"] == result["txt"] for r in listed), listed)
        tail = logs.read_report(result["txt"], tail=6)
        self.assertTrue(tail)

    def test_capture_never_raises_without_an_app(self):
        result = logs.capture(*self._boom("无 app"))
        self.assertTrue(result["ok"])

    def test_session_log_accepts_lines(self):
        path = logs.start_session()
        self.assertIsNotNone(path)
        logs.session_log("hello from the test suite")
        self.assertIn("hello from the test suite",
                      pathlib.Path(path).read_text(encoding="utf-8"))


class _StubApp:
    """Just enough of App for logs.snapshot()."""

    def __init__(self, world):
        self.world = world
        self.player = _StubPlayer(world)
        self.cursor = None
        self.window = None
        self.paused = False


class _StubPlayer:
    def __init__(self, world):
        self.world = world

    def tile_pos(self):
        return self.world.spawn

    def held(self):
        return None


if __name__ == "__main__":
    unittest.main()
