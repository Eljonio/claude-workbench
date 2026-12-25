"""Всё, что зависит от ОС, в одном месте: процессы, блокировки файлов, служебные папки.
Linux — /proc и fcntl; macOS — ps и fcntl; Windows — WinAPI через ctypes и msvcrt. Только стандартная библиотека.
"""
import os
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"
HAS_PROC = os.path.isdir("/proc/self")
_PS_TTL = 60  # с: ppid, время старта и tty у живого процесса не меняются
_ps_cache = {}


# ---------------------------------------------------------------- папки
def app_dirs(env=None, home=None, platform=None, uid=None):
    """Где пульт держит своё: run — живые файлы (board.json, pid), state — то, что переживает перезагрузку (маркеры
    сессий, очередь разбора, лог), config — config.json и state.json. Linux — как раньше (XDG); macOS — те же
    ~/.config и ~/.local/state, живые файлы во временной папке пользователя; Windows — %LOCALAPPDATA% и %APPDATA%."""
    env = os.environ if env is None else env
    home = home or os.path.expanduser("~")
    platform = platform or sys.platform
    if platform == "win32":
        local = env.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
        roaming = env.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
        return {"run": os.path.join(local, "claude-panel", "run"), "state": os.path.join(local, "claude-panel", "state"),
                "config": os.path.join(roaming, "claude-panel")}
    if env.get("XDG_RUNTIME_DIR"):
        run = env["XDG_RUNTIME_DIR"]
    elif platform.startswith("linux"):
        run = f"/run/user/{os.getuid() if uid is None else uid}"
    else:
        run = env.get("TMPDIR") or tempfile.gettempdir()  # у macOS она своя у каждого пользователя
    return {"run": os.path.join(run, "claude-panel"),
            "state": os.path.join(env.get("XDG_STATE_HOME") or os.path.join(home, ".local", "state"), "claude-panel"),
            "config": os.path.join(env.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "claude-panel")}


# ---------------------------------------------------------------- процессы
def pid_alive(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if WINDOWS:  # os.kill(pid, 0) здесь нельзя: сигнал 0 на Windows — это CTRL_C_EVENT
        import ctypes
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p
        k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            return bool(k.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _tty_name(tty_nr):
    major, minor = (tty_nr >> 8) & 0xFFF, (tty_nr & 0xFF) | ((tty_nr >> 12) & 0xFFF00)
    return f"pts/{(major - 136) * 256 + minor}" if 136 <= major <= 143 else None


def parse_ps(line):
    """Строка «ps -o ppid= -o lstart= -o tty=» → (ppid, start, tty) или None."""
    parts = (line or "").split()
    if len(parts) < 3 or not parts[0].isdigit():
        return None
    tty = parts[-1]
    return int(parts[0]), " ".join(parts[1:-1]), None if tty in ("?", "??", "-") else tty


def proc_info(pid, run=subprocess.run):
    """(ppid, start, tty) живого процесса или None. start — отметка старта: по ней видно, что pid достался другому
    процессу. На Linux это starttime из /proc (то же число Claude Code пишет в файл сессии как procStart)."""
    if HAS_PROC:
        try:
            with open(f"/proc/{pid}/stat", "rb") as f:
                raw = f.read().decode(errors="replace")
            rest = raw[raw.rfind(")") + 2:].split()  # после имени: state, ppid, …; starttime — 22-е поле
            return int(rest[1]), rest[19], _tty_name(int(rest[4]))
        except (OSError, IndexError, ValueError):
            return None
    if not pid_alive(pid):
        _ps_cache.pop(pid, None)
        return None
    if WINDOWS:
        return 0, "", None
    hit = _ps_cache.get(pid)
    if hit and hit[0] > time.time():
        return hit[1]
    try:
        r = run(["ps", "-o", "ppid=", "-o", "lstart=", "-o", "tty=", "-p", str(int(pid))],
                capture_output=True, text=True, timeout=3)
        info = parse_ps(r.stdout.strip().splitlines()[0] if r.stdout.strip() else "")
    except (OSError, subprocess.SubprocessError, ValueError):
        info = None
    info = info or (0, "", None)  # жив, но ps молчит — показываем сессию без родителя и терминала
    _ps_cache[pid] = (time.time() + _PS_TTL, info)
    return info


def proc_start(pid):
    info = proc_info(pid)
    return info[1] if info else None


def proc_ppid(pid):
    info = proc_info(pid)
    return info[0] if info else None


def proc_cmdline(pid):
    """Аргументы процесса списком; пусто, если узнать нельзя (Windows)."""
    if HAS_PROC:
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                return [a.decode(errors="replace") for a in f.read().split(b"\0") if a]
        except OSError:
            return []
    if WINDOWS:
        return []
    try:
        r = subprocess.run(["ps", "-o", "command=", "-p", str(int(pid))], capture_output=True, text=True, timeout=3)
        return r.stdout.split()
    except (OSError, subprocess.SubprocessError, ValueError):
        return []


def proc_env_has(pid, key):
    """В окружении процесса есть KEY=1. Узнать можно только через /proc."""
    try:
        with open(f"/proc/{pid}/environ", "rb") as f:
            return (key.encode() + b"=1") in f.read().split(b"\0")
    except OSError:
        return False


# ---------------------------------------------------------------- блокировки
def try_lock(f):
    """Занять файл целиком, не дожидаясь: True — наш, False — держит другой процесс."""
    try:
        if WINDOWS:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


@contextmanager
def locked(path, wait_s=10):
    """Один процесс за раз на время блока."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a+") as f:
        if WINDOWS:
            import msvcrt
            until = time.time() + wait_s
            while not try_lock(f) and time.time() < until:
                time.sleep(0.05)
            try:
                yield
            finally:
                try:
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
            yield


# ---------------------------------------------------------------- оболочка
def gtk_shell_possible(env=None, platform=None):
    """Окно GTK у края экрана имеет смысл только на Linux с X11: на Wayland оно не встаёт на место и не держится
    поверх окон, на macOS и Windows его нет вовсе. Там пульт живёт в терминале: claude-panel tui."""
    env = os.environ if env is None else env
    platform = platform or sys.platform
    return (platform.startswith("linux") and bool(env.get("DISPLAY"))
            and (env.get("XDG_SESSION_TYPE") or "x11").lower() != "wayland")
