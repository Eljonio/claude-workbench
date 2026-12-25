"""Процесс аудитора есть, а сессии Claude Code у него нет (стоит на вопросе): пульт говорит об этом, а не пишет бессрочно
«запускается…». И время последней проверки не сегодня — с датой."""
import importlib
import os
import sys
import time
import types
import unittest
from datetime import datetime, timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from claude_panel import i18n  # noqa: E402

i18n.set_lang("ru")  # проверки сверяют русские строки

from claude_panel import config as C  # noqa: E402
from claude_panel import view as V  # noqa: E402


class LastCheck(unittest.TestCase):
    def tearDown(self):
        i18n.set_lang("ru")

    def test_date_only_when_not_today(self):
        now = datetime(2026, 12, 22, 12, 0).timestamp()
        self.assertEqual(V.when_short(datetime(2026, 12, 22, 1, 53).timestamp(), now), "01:53")
        self.assertEqual(V.when_short(datetime(2026, 12, 19, 1, 53).timestamp(), now), "19.12 01:53")
        i18n.set_lang("en")
        self.assertEqual(V.when_short(datetime(2026, 12, 22, 1, 53).timestamp(), now), "01:53")
        self.assertEqual(V.when_short(datetime(2026, 12, 19, 1, 53).timestamp(), now), "2026-12-19 01:53")

    def test_status_line(self):
        old = (datetime.now() - timedelta(days=3)).timestamp()
        self.assertIn(f"{datetime.fromtimestamp(old):%d.%m}", V.auditor_status("idle", old, 0))
        self.assertEqual(V.auditor_status("idle", 0, 0), "ждёт")


class Stuck(unittest.TestCase):
    def setUp(self):
        try:
            self.P = importlib.import_module("claude_panel.panel")
        except Exception as e:  # нет GTK/Vte — окна здесь не бывает
            self.skipTest(str(e))
        cfg = C.copy.deepcopy(C.DEFAULTS)
        self.said = []
        self.fake = types.SimpleNamespace(
            cfg=cfg, acfg=cfg["auditor"], auditor_alive=True, auditor_pid=77, auditor_seen_at=0, stuck_told=False,
            last_tick_at=0, pending_events=[], sent_at=0, last_typed=0,
            aud_status=types.SimpleNamespace(set_text=self.said.append))
        self.fake.auditor_stuck = lambda: self.P.Panel.auditor_stuck(self.fake)

    def step(self, started_ago, board, now=None):
        """Один шаг пульта; вернёт число уведомлений."""
        now = now or time.time()
        self.fake.auditor_started = now - started_ago
        with mock.patch.object(self.P.subprocess, "Popen") as popen, mock.patch.object(self.P, "log"):
            self.P.Panel.auditor_step(self.fake, board, now)
        return popen.call_count

    def test_says_once(self):
        self.assertEqual(self.step(200, {"auditor": None}), 1)
        self.assertIn("не запустился", self.said[-1])
        self.assertEqual(self.step(260, {"auditor": None}), 0)  # второй раз не уведомляем
        self.assertIn("не запустился", self.said[-1])

    def test_still_starting(self):
        self.assertEqual(self.step(20, {"auditor": None}), 0)
        self.assertEqual(self.said[-1], "запускается…")

    def test_working_auditor_is_fine(self):
        self.assertEqual(self.step(9999, {"auditor": {"pid": 77, "status": "busy"}}), 0)
        self.assertEqual(self.said[-1], "проверяет…")

    def test_closing_auditor_is_not_a_failed_start(self):
        """Аудитор работал и закрывается (перезапуск, /exit): сессии в сводке уже нет, а о выходе процесса ещё не сообщили."""
        now = time.time()
        self.step(9999, {"auditor": {"pid": 77, "status": "busy"}}, now)
        self.assertEqual(self.step(9999, {"auditor": None}, now + 2), 0)
        self.assertNotIn("не запустился", self.said[-1])

    def test_lost_session_is_reported(self):
        """Процесс живёт, а его сессия пропала надолго — об этом тоже надо сказать."""
        now = time.time()
        self.step(9999, {"auditor": {"pid": 77, "status": "busy"}}, now)
        self.assertEqual(self.step(9999, {"auditor": None}, now + 200), 1)

    def test_no_notify_send(self):
        """notify-send не установлен — строка в пульте остаётся, пульт не падает."""
        with mock.patch.object(self.P.subprocess, "Popen", side_effect=FileNotFoundError), mock.patch.object(self.P, "log"):
            self.fake.auditor_started = time.time() - 200
            self.P.Panel.auditor_step(self.fake, {"auditor": None}, time.time())
        self.assertIn("не запустился", self.said[-1])


if __name__ == "__main__":
    unittest.main()
