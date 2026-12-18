"""Пульт в терминале: ширина текста, перенос, экран под любой размер, язык, цвета только из палитры терминала,
управляющие символы из текста сессий на экран не попадают."""
import copy
import os
import re
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from claude_panel import config as C  # noqa: E402
from claude_panel import i18n  # noqa: E402
from claude_panel import tui  # noqa: E402

NOW = time.time()
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def session(n, **over):
    s = {"sid": f"{n:08d}-aaaa", "short": f"{n:08d}", "title": f"Session {n}", "status": "busy", "status_since": NOW - 90,
         "cwd": os.path.join(C.HOME, "work", "api"), "repo": None, "pid": 4000 + n, "tty": "pts/1", "kind": "interactive",
         "agents": [], "away": {}, "last_prompt": "ship the hotfix and tag the release", "warnings": [], "waiting_for": None}
    s.update(over)
    return s


def board(*sessions):
    return {"generated": NOW, "sessions": list(sessions), "warnings": [w for s in sessions for w in s["warnings"]]}


def demo():
    agents = [{"state": "running", "type": "frontend", "desc": "Shorten the hero section", "started": NOW - 540,
               "last_activity": NOW - 20, "ended": None, "model": "sonnet", "depth": 1},
              {"state": "failed", "type": "meta", "desc": "Newsletter template", "started": NOW - 3000,
               "last_activity": NOW - 1500, "ended": NOW - 1500, "model": "", "depth": 2}]
    return board(session(1, status="idle", status_since=NOW - 480, agents=agents, repo=os.path.join(C.HOME, "work", "api")),
                 session(2, status="waiting", waiting_for="permission prompt",
                         warnings=[{"level": "warn", "kind": "unaccepted", "text": "Agent finished 15 min ago, no reply in the chat"}]),
                 session(3))


def text(b, w=100, h=None, audit=((), ""), **kw):
    lines, _ = tui.frame(b, audit, w, h, NOW, copy.deepcopy(C.DEFAULTS), color=False, **kw)
    return lines


class Text(unittest.TestCase):
    def test_width_counts_wide_and_combining(self):
        self.assertEqual(tui.width("abc"), 3)
        self.assertEqual(tui.width("日本"), 4)
        self.assertEqual(tui.width("é"), 1)
        self.assertEqual(tui.width("пульт"), 5)

    def test_clip_and_wrap(self):
        self.assertEqual(tui.clip("abcdef", 4), "abc…")
        self.assertEqual(tui.clip("abc", 4), "abc")
        self.assertEqual(tui.clip("日本語", 4), "日…")
        self.assertEqual(tui.wrap("one two three four", 7, 2), ["one two", "three …"])
        self.assertEqual(tui.wrap("one two", 20, 2), ["one two"])
        self.assertTrue(all(tui.width(x) <= 5 for x in tui.wrap("abcdefghijklmnop qr", 5, 9)))

    def test_control_characters_removed(self):
        self.assertEqual(tui.clean("a\x1b[31mb\x07c\nd"), "a[31mbc d")


class Screen(unittest.TestCase):
    def setUp(self):
        i18n.set_lang("en")

    def tearDown(self):
        i18n.set_lang("ru")

    def test_lines_fit_any_width(self):
        b = demo()
        audit = ([{"level": "high", "title": "Session 1", "time": "20:31", "text": "git push to main without a go-ahead " * 4}],
                 "2026-12-18T20:31:00")
        for w in list(range(20, 60, 3)) + [80, 100, 137, 200]:
            for ln in text(b, w, audit=audit, window=True):
                self.assertLessEqual(tui.width(ln), max(20, w), (w, ln))

    def test_screen_is_exactly_terminal_height(self):
        for h in (5, 8, 24, 60):
            self.assertEqual(len(text(demo(), 80, h)), h)

    def test_scroll_is_clamped(self):
        body = len(text(demo(), 80)) - 2  # без шапки и пустой строки под ней
        _, off = tui.frame(demo(), ((), ""), 80, 8, NOW, copy.deepcopy(C.DEFAULTS), offset=10 ** 6, color=False)
        self.assertEqual(off, body - (8 - 3))
        _, off = tui.frame(demo(), ((), ""), 80, 200, NOW, copy.deepcopy(C.DEFAULTS), offset=50, color=False)
        self.assertEqual(off, 0)

    def test_what_is_shown(self):
        out = "\n".join(text(demo()))
        for piece in ("Claude Panel", "1 working", "2 waiting for you", "Session 1", "waiting for you 8 min", "needs permission",
                      "❯ ship the hotfix", "⚠ Agent finished", "frontend Shorten the hero section", "running 9 min · sonnet",
                      "failed 25 min ago", "Auditor", "runs inside the panel window"):
            self.assertIn(piece, out)
        self.assertIn("no open Claude sessions", "\n".join(text(board())))

    def test_russian(self):
        i18n.set_lang("ru")
        out = "\n".join(text(demo()))
        for piece in ("Пульт Claude", "2 ждут тебя", "ждёт тебя 8 мин", "нужно разрешение", "работает 9 мин · sonnet", "Аудитор"):
            self.assertIn(piece, out)

    def test_auditor_notes(self):
        audit = ([{"level": "warn", "session": "00000002", "time": "20:29", "text": "Still waiting for you."},
                  {"level": "high", "title": "Deploy", "text": "Pushed without a go-ahead."}], "2026-12-18T20:31:00")
        out = "\n".join(text(demo(), audit=audit, window=True))
        self.assertIn("notes: 2", out)
        self.assertLess(out.index("Pushed without"), out.index("Still waiting"))  # сначала важное
        self.assertIn("Session 2 · 20:29", out)
        self.assertNotIn("runs inside the panel window", out)

    def test_session_text_cannot_inject_escapes(self):
        b = board(session(1, title="evil\x1b[2J\x1b]0;x\x07", last_prompt="a\x1b[31mb\rc"))
        self.assertNotIn("\x1b", "\n".join(text(b)))
        self.assertNotIn("\r", "\n".join(text(b)))

    def test_colours_come_from_terminal_palette(self):
        lines, _ = tui.frame(demo(), ((), ""), 100, None, NOW, copy.deepcopy(C.DEFAULTS), color=True)
        out = "\n".join(lines)
        self.assertIn("\x1b[33m", out)       # «ждёт тебя» — жёлтый терминала
        self.assertIn("\x1b[31m", out)       # упавший агент — красный терминала
        codes = {c for m in ANSI.findall(out) for c in m[2:-1].split(";")}
        self.assertLessEqual(codes, {"0", "1", "2", "31", "33"})  # ни своего фона, ни своих RGB
        self.assertEqual(ANSI.sub("", out), "\n".join(text(demo())))


if __name__ == "__main__":
    unittest.main()
