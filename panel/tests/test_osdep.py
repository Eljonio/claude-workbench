"""Слой ОС: служебные папки по платформам, сведения о процессах, блокировки файлов, где возможно окно пульта."""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from claude_panel import osdep  # noqa: E402


class Dirs(unittest.TestCase):
    def test_linux_xdg(self):
        d = osdep.app_dirs(env={"XDG_RUNTIME_DIR": "/run/user/7", "XDG_STATE_HOME": "/s", "XDG_CONFIG_HOME": "/c"},
                           home="/home/a", platform="linux")
        self.assertEqual(d, {"run": os.path.join("/run/user/7", "claude-panel"), "state": os.path.join("/s", "claude-panel"),
                             "config": os.path.join("/c", "claude-panel")})

    def test_linux_defaults(self):
        d = osdep.app_dirs(env={}, home="/home/a", platform="linux", uid=1000)
        self.assertEqual(d["run"], os.path.join("/run/user/1000", "claude-panel"))
        self.assertEqual(d["state"], os.path.join("/home/a", ".local", "state", "claude-panel"))
        self.assertEqual(d["config"], os.path.join("/home/a", ".config", "claude-panel"))

    def test_macos_uses_user_tmp(self):
        d = osdep.app_dirs(env={"TMPDIR": "/var/folders/x/T/"}, home="/Users/a", platform="darwin")
        self.assertEqual(d["run"], os.path.join("/var/folders/x/T/", "claude-panel"))
        self.assertEqual(d["config"], os.path.join("/Users/a", ".config", "claude-panel"))

    def test_windows_appdata(self):
        d = osdep.app_dirs(env={"LOCALAPPDATA": "L", "APPDATA": "R"}, home="H", platform="win32")
        self.assertEqual(d, {"run": os.path.join("L", "claude-panel", "run"), "state": os.path.join("L", "claude-panel", "state"),
                             "config": os.path.join("R", "claude-panel")})
        d = osdep.app_dirs(env={}, home="H", platform="win32")
        self.assertEqual(d["config"], os.path.join("H", "AppData", "Roaming", "claude-panel"))


class Processes(unittest.TestCase):
    def test_parse_ps(self):
        self.assertEqual(osdep.parse_ps("  501 Thu Dec 18 20:01:02 2026 ttys003"), (501, "Thu Dec 18 20:01:02 2026", "ttys003"))
        self.assertEqual(osdep.parse_ps("1 Thu Dec 18 20:01:02 2026 ??"), (1, "Thu Dec 18 20:01:02 2026", None))
        self.assertIsNone(osdep.parse_ps(""))
        self.assertIsNone(osdep.parse_ps("ps: no such process"))

    def test_alive(self):
        self.assertTrue(osdep.pid_alive(os.getpid()))
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        self.assertFalse(osdep.pid_alive(child.pid))
        for bad in (None, 0, -1, "x"):
            self.assertFalse(osdep.pid_alive(bad))

    def test_info_of_this_process(self):
        info = osdep.proc_info(os.getpid())
        self.assertIsNotNone(info)
        self.assertEqual(osdep.proc_start(os.getpid()), info[1])
        if not osdep.WINDOWS:
            self.assertEqual(info[0], os.getppid())
            self.assertTrue(osdep.proc_cmdline(os.getpid()))

    def test_info_of_dead_process(self):
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        self.assertIsNone(osdep.proc_info(child.pid))
        self.assertIsNone(osdep.proc_ppid(child.pid))

    @unittest.skipIf(sys.platform == "win32", "проверка идёт через сигнал 0, на Windows это Ctrl+C")
    def test_ps_fallback(self):
        """Без /proc сведения берём из ps; молчащий ps не прячет живой процесс."""
        class R:
            stdout = " 77 Thu Dec 18 20:01:02 2026 ttys001\n"
        saved = osdep.HAS_PROC, osdep.WINDOWS
        osdep.HAS_PROC, osdep.WINDOWS = False, False
        osdep._ps_cache.clear()
        try:
            self.assertEqual(osdep.proc_info(os.getpid(), run=lambda *a, **k: R), (77, "Thu Dec 18 20:01:02 2026", "ttys001"))
            osdep._ps_cache.clear()
            R.stdout = ""
            self.assertEqual(osdep.proc_info(os.getpid(), run=lambda *a, **k: R), (0, "", None))
        finally:
            osdep.HAS_PROC, osdep.WINDOWS = saved
            osdep._ps_cache.clear()


class Locks(unittest.TestCase):
    def test_lock_excludes_second_holder(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.lock")
            with osdep.locked(path):
                with open(path, "a+") as other:
                    self.assertFalse(osdep.try_lock(other))
            with open(path, "a+") as other:
                self.assertTrue(osdep.try_lock(other))


class Shell(unittest.TestCase):
    def test_window_only_on_linux_x11(self):
        ok = osdep.gtk_shell_possible
        self.assertTrue(ok({"DISPLAY": ":0", "XDG_SESSION_TYPE": "x11"}, "linux"))
        self.assertTrue(ok({"DISPLAY": ":0"}, "linux"))
        self.assertFalse(ok({"DISPLAY": ":0", "XDG_SESSION_TYPE": "wayland"}, "linux"))
        self.assertFalse(ok({}, "linux"))
        self.assertFalse(ok({"DISPLAY": ":0"}, "darwin"))
        self.assertFalse(ok({"DISPLAY": ":0"}, "win32"))


if __name__ == "__main__":
    unittest.main()
