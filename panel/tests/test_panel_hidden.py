"""Полное скрытие окна пульта (state.json: hidden): запоминается, переживает перезапуск; возвращают его
hide/show/toggle-hidden и запуск нового терминала с Claude Code (хук SessionStart), но не `open`/развернуть,
не /clear и не сжатие контекста. Плюс «закрепить» (pin/unpin).

Запуск: python3 -m unittest discover -s tests   (из корня репо; без сети, всё во временной папке)
"""
import importlib.machinery
import importlib.util
import io
import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from claude_panel import i18n  # noqa: E402

i18n.set_lang("ru")  # проверки сверяют русские строки

# команды работающему окну идут сигналами Unix; окна пульта на Windows не бывает
WINDOW_ONLY = unittest.skipIf(sys.platform == "win32", "окно пульта бывает только на Linux")

from claude_panel import config as C  # noqa: E402
from claude_panel import journal as J  # noqa: E402


def load_cli():
    loader = importlib.machinery.SourceFileLoader("claude_panel_cli", os.path.join(ROOT, "bin", "claude-panel"))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="panel-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        run, conf = os.path.join(self.tmp, "run"), os.path.join(self.tmp, "config")
        os.makedirs(run)
        for name, value in (("RUN_DIR", run), ("PANEL_LOG", os.path.join(run, "panel.log")),
                            ("CONFIG_DIR", conf), ("CONFIG_FILE", os.path.join(conf, "config.json")),
                            ("STATE_FILE", os.path.join(conf, "state.json")),
                            ("TERMINAL_FILE", os.path.join(conf, "terminal.json"))):
            p = mock.patch.object(C, name, value)
            p.start()
            self.addCleanup(p.stop)


class Cli(Base):
    def setUp(self):
        super().setUp()
        self.cli = load_cli()
        self.start = mock.Mock(return_value=4242)
        self.kill = mock.Mock()
        for target, name, value in ((self.cli, "start_panel", self.start), (self.cli, "panel_pid", lambda: self.pid),
                                    (os, "kill", self.kill), (J, "on_session_start", mock.Mock())):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.pid = None

    def sent(self):
        """Сигналы, ушедшие пульту. Сигнал 0 — проверка «жив ли процесс» (так её делает osdep там, где нет /proc), не команда."""
        return [c for c in self.kill.call_args_list if c.args[1] != 0]

    def run_cli(self, *args):
        with mock.patch.object(sys, "argv", ["claude-panel", *args]), \
                mock.patch.object(sys, "stdin", io.StringIO("{}")), mock.patch.object(sys, "stdout", io.StringIO()):
            try:
                self.cli.main()
            except SystemExit:
                pass

    def cmd_file(self):
        try:
            with open(os.path.join(C.RUN_DIR, "cmd")) as f:
                return f.read()
        except OSError:
            return None

    def test_hide_without_panel_is_remembered(self):
        C.save_state({"collapsed": True})
        self.run_cli("hide")
        self.assertEqual(C.load_state(), {"collapsed": True, "hidden": True})
        self.start.assert_not_called()

    def test_show_without_panel_starts_it(self):
        C.save_state({"hidden": True})
        self.run_cli("show")
        self.assertFalse(C.load_state()["hidden"])
        self.start.assert_called_once()

    def test_toggle_hidden_flips(self):
        self.run_cli("toggle-hidden")
        self.assertTrue(C.load_state()["hidden"])
        self.run_cli("toggle-hidden")
        self.assertFalse(C.load_state()["hidden"])

    @WINDOW_ONLY
    def test_running_panel_gets_command(self):
        self.pid = 4242
        C.save_state({"hidden": True})
        self.run_cli("toggle-hidden")
        self.assertEqual(self.cmd_file(), "show")
        self.assertEqual(len(self.sent()), 1)
        self.start.assert_not_called()

    def hook_start(self, source="startup", claude_pid=None, entrypoint="cli"):
        env = {"CLAUDE_CODE_ENTRYPOINT": entrypoint, "CLAUDE_PID": str(claude_pid or os.getpid())}
        with mock.patch.dict(os.environ, env), mock.patch.object(sys, "argv", ["claude-panel", "hook-start"]), \
                mock.patch.object(sys, "stdin", io.StringIO('{"session_id": "s1", "source": "%s"}' % source)), \
                mock.patch.object(sys, "stdout", io.StringIO()):
            try:
                self.cli.main()
            except SystemExit:
                pass

    def test_new_terminal_shows_hidden_panel_not_running(self):
        """Новый терминал с Claude Code, пульт не запущен и был убран с экрана: флаг снят, пульт поднят."""
        C.save_state({"hidden": True, "collapsed": True})
        self.hook_start()
        self.assertEqual(C.load_state(), {"hidden": False, "collapsed": True})
        self.start.assert_called_once()
        self.assertEqual(self.sent(), [])

    @WINDOW_ONLY
    def test_new_terminal_shows_hidden_panel_running(self):
        """Пульт работает, но убран с экрана: новый терминал шлёт ему «show»."""
        self.pid = 4242
        C.save_state({"hidden": True})
        self.hook_start()
        self.assertEqual(self.cmd_file(), "show")
        self.assertEqual(len(self.sent()), 1)
        self.start.assert_not_called()

    def test_same_process_does_not_show_again(self):
        """/clear, /resume и сжатие контекста внутри уже открытого терминала убранный пульт не возвращают."""
        self.pid = 4242
        C.save_state({"hidden": False})
        self.hook_start()                      # первый SessionStart процесса — отметка поставлена
        C.save_state({"hidden": True})         # пользователь убрал пульт
        for source in ("clear", "compact", "resume", "startup"):
            self.hook_start(source)
        self.assertIsNone(self.cmd_file())
        self.assertEqual(self.sent(), [])
        self.assertTrue(C.load_state()["hidden"])

    def test_clear_in_old_process_does_not_show(self):
        """Процесс без отметки (запущен до этой правки): /clear и сжатие всё равно не показывают пульт."""
        self.pid = 4242
        C.save_state({"hidden": True})
        self.hook_start("compact")
        self.assertIsNone(self.cmd_file())
        self.assertEqual(self.sent(), [])

    def test_show_on_session_start_off(self):
        """panel.show_on_session_start=false — как раньше: убранный пульт хук не показывает, только поднимает процесс."""
        C.set_option("panel", "show_on_session_start", False)
        C.save_state({"hidden": True})
        for self.pid in (None, 4242):
            self.hook_start(claude_pid=1 if self.pid else None)
        self.assertTrue(C.load_state()["hidden"])
        self.assertIsNone(self.cmd_file())
        self.assertEqual(self.sent(), [])
        self.start.assert_called_once()

    def test_script_session_does_not_touch_panel(self):
        """`claude -p` из скрипта (entrypoint sdk-cli): пульт не поднимается и не показывается."""
        C.save_state({"hidden": True})
        self.hook_start(entrypoint="sdk-cli")
        self.start.assert_not_called()
        self.assertEqual(self.sent(), [])
        self.assertTrue(C.load_state()["hidden"])

    def test_hook_remembers_terminal_of_new_session(self):
        """Хук запоминает, в каком терминале открыли Claude Code: пульт возьмёт цвета и шрифт оттуда."""
        from claude_panel import theme as T
        with mock.patch.dict(os.environ, {"KITTY_WINDOW_ID": "1"}):
            self.hook_start()
        self.assertEqual(T.remembered_terminal(C.TERMINAL_FILE), "kitty")

    def test_script_session_does_not_change_remembered_terminal(self):
        from claude_panel import theme as T
        with mock.patch.dict(os.environ, {"KITTY_WINDOW_ID": "1"}):
            self.hook_start(entrypoint="sdk-cli")
        self.assertIsNone(T.remembered_terminal(C.TERMINAL_FILE))

    def test_up_starts_hidden_collapsed_panel(self):
        """Значок в панели слева: пульт не запущен, убран и свёрнут → флаги сняты, пульт поднят."""
        C.save_state({"hidden": True, "collapsed": True, "term_h": 200})
        self.run_cli("up")
        self.assertEqual(C.load_state(), {"hidden": False, "collapsed": False, "term_h": 200})
        self.start.assert_called_once()

    @WINDOW_ONLY
    def test_up_running_panel_gets_command(self):
        self.pid = 4242
        C.save_state({"hidden": True, "collapsed": True})
        self.run_cli("up")
        self.assertEqual(self.cmd_file(), "up")
        self.assertEqual(len(self.sent()), 1)
        self.start.assert_not_called()

    def test_pin_without_panel_is_remembered(self):
        self.run_cli("pin")
        self.assertTrue(C.load_state()["pinned"])
        self.run_cli("unpin")
        self.assertFalse(C.load_state()["pinned"])

    @WINDOW_ONLY
    def test_pin_running_panel_gets_command(self):
        self.pid = 4242
        self.run_cli("pin")
        self.assertEqual(self.cmd_file(), "pin")
        self.assertEqual(len(self.sent()), 1)

    def test_open_does_not_show_hidden_panel(self):
        self.pid = 4242
        C.save_state({"hidden": True})
        self.run_cli("open")
        self.assertEqual(self.sent(), [])
        self.assertTrue(C.load_state()["hidden"])


class Window(Base):
    def setUp(self):
        super().setUp()
        try:
            from claude_panel import panel as P
        except (ImportError, ValueError) as e:  # нет GTK/Vte
            self.skipTest(f"GTK недоступен: {e}")
        self.P = P
        self.fake = types.SimpleNamespace(hidden=False, collapsed=True, state={"collapsed": True}, board=None,
                                          win=mock.Mock(), apply_collapsed=mock.Mock(), set_collapsed=mock.Mock(),
                                          apply_strut=mock.Mock(), set_pinned=mock.Mock())
        self.fake.set_hidden = lambda v: P.Panel.set_hidden(self.fake, v)

    def test_hide_and_show_keep_collapsed(self):
        self.P.Panel.set_hidden(self.fake, True)
        self.fake.win.hide.assert_called_once()
        self.fake.win.show.assert_not_called()
        self.assertEqual(C.load_state(), {"collapsed": True, "hidden": True})
        self.P.Panel.set_hidden(self.fake, False)
        self.fake.win.show.assert_called_once()
        self.assertEqual(C.load_state(), {"collapsed": True, "hidden": False})
        self.assertTrue(self.fake.collapsed)

    def test_signal_commands(self):
        for cmd, hidden in (("hide", True), ("toggle-hidden", False), ("toggle-hidden", True), ("show", False)):
            with open(os.path.join(C.RUN_DIR, "cmd"), "w") as f:
                f.write(cmd)
            self.P.Panel.expand_cb(self.fake)
            self.assertEqual(self.fake.hidden, hidden, cmd)
        self.fake.set_collapsed.assert_not_called()

    def test_up_command_shows_and_expands(self):
        self.fake.hidden = True
        with open(os.path.join(C.RUN_DIR, "cmd"), "w") as f:
            f.write("up")
        self.P.Panel.expand_cb(self.fake)
        self.assertFalse(self.fake.hidden)
        self.fake.set_collapsed.assert_called_with(False)

    def test_pin_commands(self):
        for cmd, pinned in (("pin", True), ("unpin", False)):
            with open(os.path.join(C.RUN_DIR, "cmd"), "w") as f:
                f.write(cmd)
            self.P.Panel.expand_cb(self.fake)
            self.fake.set_pinned.assert_called_with(pinned)


if __name__ == "__main__":
    unittest.main()
