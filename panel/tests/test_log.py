"""Лог пульта лежит на диске и переживает перезагрузку. Поэтому он закрыт от других и не растёт без конца."""
import os
import shutil
import stat
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from claude_panel import config as C  # noqa: E402
from test_panel_hidden import load_cli  # noqa: E402

LOG_DIR, STATE_DIR = os.path.dirname(C.PANEL_LOG), C.STATE_DIR  # настоящие, до подмены в setUp


class Log(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="panel-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(C, "PANEL_LOG", os.path.join(self.tmp, "state", "panel.log"))
        p.start()
        self.addCleanup(p.stop)

    def read(self, path):
        try:
            with open(path, encoding="utf-8") as f:
                return f.read()
        except OSError:
            return None

    def test_kept_with_the_state_that_survives_a_reboot(self):
        self.assertEqual(LOG_DIR, STATE_DIR)

    @unittest.skipIf(sys.platform == "win32", "на Windows права другие: папка и так в профиле пользователя")
    def test_only_for_the_user(self):
        old = os.umask(0)
        self.addCleanup(os.umask, old)
        os.makedirs(os.path.dirname(C.PANEL_LOG))  # папка состояния могла появиться раньше и с широкими правами
        with C.open_log() as f:
            f.write("строка\n")
        self.assertEqual(stat.S_IMODE(os.stat(C.PANEL_LOG).st_mode), 0o600)

    def test_big_log_moves_aside(self):
        C.rotate_log(limit=10)  # лога ещё нет — не ошибка
        with C.open_log() as f:
            f.write("первый лог\n" * 5)
        C.rotate_log(limit=10_000)
        self.assertIsNone(self.read(C.PANEL_LOG + ".1"))
        C.rotate_log(limit=10)
        self.assertIsNone(self.read(C.PANEL_LOG))
        self.assertIn("первый лог", self.read(C.PANEL_LOG + ".1"))
        with C.open_log() as f:
            f.write("второй лог\n" * 5)
        C.rotate_log(limit=10)  # прежний .1 заменяется: на диске не больше двух файлов
        self.assertNotIn("первый лог", self.read(C.PANEL_LOG + ".1"))

    def test_hooks_rotate_it_only_without_the_window(self):
        """Окно держит файл открытым: убери его — и остаток лога ушёл бы в старый файл."""
        cli, asked = load_cli(), []
        with mock.patch.object(C, "rotate_log", lambda: asked.append(1)):
            with mock.patch.object(cli, "panel_pid", lambda: 4242):
                cli._log("окно работает")
            self.assertEqual(asked, [])
            with mock.patch.object(cli, "panel_pid", lambda: None):
                cli._log("окна нет")
            self.assertEqual(asked, [1])
        self.assertEqual([x.split(" ", 2)[2] for x in self.read(C.PANEL_LOG).splitlines()], ["окно работает", "окна нет"])


if __name__ == "__main__":
    unittest.main()
