"""Пульт прямо в терминале: claude-panel tui.

Работает в любом терминале любой ОС (Linux с Wayland, macOS, Windows): только стандартная библиотека и обычные
управляющие последовательности. Своих цветов нет — фон и текст терминала, «ждёт тебя» — его жёлтый, «беда» — его
красный, поэтому вид сам совпадает с темой человека. Показывает то же, что окно: сессии, агентов, предупреждения
и замечания аудитора (сам аудитор живёт в окне пульта)."""
import json
import os
import shutil
import sys
import time
import unicodedata
from datetime import datetime

from . import config as C
from . import osdep
from . import view as V
from .collector import Collector, write_board
from .i18n import tr

SGR = {"bold": "1", "dim": "2", "dimmer": "2", "attn": "33", "attn-strong": "1;33", "bad": "31", "bad-bold": "1;31",
       "attn-bold": "1;33", "dim-bold": "1"}
ZERO_WIDTH = {0x200B, 0x200C, 0x200D, 0x2060, 0xFE0E, 0xFE0F}


# ---------------------------------------------------------------- ширина текста в клетках терминала
def clean(s):
    """Текст сессии уходит в терминал как есть — управляющие символы (в том числе ESC) из него убираем."""
    return "".join(" " if ch in "\t\n\r" else ch for ch in str(s or "") if ch in "\t\n\r" or (ord(ch) >= 32 and ord(ch) != 127
                                                                                         and not 0x80 <= ord(ch) < 0xA0))


def cw(ch):
    o = ord(ch)
    if o in ZERO_WIDTH or unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def width(s):
    return sum(cw(ch) for ch in s)


def take(s, w):
    """Начало строки, которое помещается в w клеток."""
    out, used = [], 0
    for ch in s:
        n = cw(ch)
        if used + n > w:
            break
        out.append(ch)
        used += n
    return "".join(out)


def clip(s, w):
    if width(s) <= w:
        return s
    return take(s, max(0, w - 1)) + "…" if w > 0 else ""


def wrap(s, w, max_lines):
    """Перенос по словам в w клеток, не больше max_lines строк; остаток — многоточием."""
    w = max(1, w)
    lines, cur = [], ""
    for word in s.split():
        while width(word) > w:  # слово длиннее строки — режем
            if cur:
                lines.append(cur)
                cur = ""
            head = take(word, w)
            lines.append(head)
            word = word[len(head):]
        if not cur:
            cur = word
        elif width(cur) + 1 + width(word) <= w:
            cur += " " + word
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = clip(lines[-1] + " …", w) if width(lines[-1]) + 2 <= w else take(lines[-1], max(0, w - 1)) + "…"
    return lines


# ---------------------------------------------------------------- строки экрана: [(текст, класс)]
def fit(segs, w):
    total = sum(width(t) for t, _ in segs)
    if total <= w:
        return list(segs), total
    out, used, room = [], 0, max(0, w - 1)
    for t, c in segs:
        tw = width(t)
        if used + tw <= room:
            out.append((t, c))
            used += tw
            continue
        piece = take(t, room - used)
        out.append((piece + "…", c))
        used += width(piece) + 1
        break
    return out, used


def row(left, right, w):
    """Слева — текст (обрезается), справа — состояние, прижатое к краю."""
    rw = sum(width(t) for t, _ in right)
    if rw + 4 > w:
        right, rw = [], 0
    left, lw = fit(left, w - rw - (1 if rw else 0))
    return left + [(" " * max(0, w - lw - rw), "")] + list(right)


def block(prefix, prefix_cls, text, cls, w, max_lines):
    pw = width(prefix)
    lines = wrap(text, w - pw, max_lines)
    return [[(prefix if i == 0 else " " * pw, prefix_cls), (ln, cls)] for i, ln in enumerate(lines)]


def paint(segs, color=True):
    out = []
    for text, cls in segs:
        code = SGR.get(cls) if color else None
        out.append(f"\x1b[{code}m{text}\x1b[0m" if code and text.strip() else text)
    return "".join(out)


# ---------------------------------------------------------------- что показать
def load_audit(cfg):
    try:
        with open(C.AUDIT_JSON, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return [], ""
    items = data.get("items") if isinstance(data, dict) else data
    upd = data.get("updated") if isinstance(data, dict) else ""
    return [i for i in items or [] if isinstance(i, dict)], upd or ""


def panel_running():
    try:
        with open(C.PANEL_PID) as f:
            pid = int(f.read().strip())
    except (OSError, ValueError):
        return False
    return any("claude_panel" in a for a in osdep.proc_cmdline(pid))


def content(board, audit, w, now=None, cfg=None, window=False):
    """Все строки пульта (без шапки и подвала) под ширину w."""
    now = now or time.time()
    cfg = cfg or C.load_config()
    out = []
    sessions = board["sessions"]
    if not sessions:
        out += [[(tr("открытых сессий Claude нет"), "dim")], []]
    for s in sessions:
        m = V.card_model(s, now)
        st = m["status"] if m["status"] in ("busy", "idle", "waiting", "shell") else "dead"
        mark, mark_cls = V.MARKS[st]
        out.append(row([(mark + " ", mark_cls), (clean(m["title"]), "bold")],
                       [(f"{m['word']} {m['since']}".strip(), V.STATUS_CLS[st])], w))
        if m["where"]:
            out.append(row([("  " + clean(m["where"]), "dimmer")], [], w))
        if m["prompt"]:
            out += block("  ❯ ", "dimmer", clean(m["prompt"]), "dim", w, 2)
        if m["away"]:
            out += block("  ※ ", "dimmer", clean(m["away"]), "dimmer", w, 2)
        for lvl, text in m["warnings"]:
            cls = "bad" if lvl == "high" else "attn"
            out += block("  ⚠ ", cls, clean(text), cls, w, 3)
        for a in m["agents"]:
            mark_cls, tail_cls = V.AGENT_CLS.get(a["state"], ("dim", "dim"))
            tail = a["word"] + (f" · {a['model']}" if a["model"] else "")
            out.append(row([("  " + "  " * (a["depth"] - 1) + a["mark"] + " ", mark_cls), (clean(a["type"]) + " ", ""),
                            (clean(a["desc"]), "dim")], [(tail, tail_cls)], w))
        out.append([])
    items, upd = audit
    on = C.auditor_enabled(cfg)
    try:
        upd_hm = datetime.fromisoformat(str(upd).replace("Z", "+00:00")).astimezone().strftime("%H:%M") if upd else ""
    except ValueError:
        upd_hm = str(upd)[:16]
    if not on:
        meta = tr("выключен")
    elif not window and not items:
        meta = ""
    else:
        meta = V.audit_meta(True, len(items), upd_hm, bool(upd))
    out.append(row([(tr("Аудитор"), "bold"), ("  " + meta if meta else "", "dim")], [], w))
    if on and not window:
        out += block("  ", "", tr("аудитор работает в окне пульта (Linux, X11); его замечания видны здесь, пока окно запущено"),
                     "dimmer", w, 2)
    if on:
        titles = {s["short"]: s["title"] for s in sessions}
        order = {"high": 0, "warn": 1, "info": 2}
        for it in sorted(items, key=lambda i: order.get(i.get("level"), 3)):
            lvl = it.get("level") if it.get("level") in order else "info"
            mark, cls = V.LEVEL_CLS[lvl]
            sess = str(it.get("session") or "")
            who = it.get("title") or titles.get(sess[:8]) or (sess[:8] if sess else tr("общее"))
            head = clean(who) + (f" · {clean(it.get('time'))}" if it.get("time") else "")
            out.append(row([(mark + " ", cls + "-bold" if cls != "dim" else "dim"), (head, "bold")], [], w))
            out += block("  ", "", clean(it.get("text")), "dim", w, 4)
    return out


def frame(board, audit, w, h, now=None, cfg=None, window=False, offset=0, color=True):
    """Готовый экран: шапка, содержимое с прокруткой, подвал. Вернёт (строки, сдвиг после ограничения)."""
    now = now or time.time()
    w = max(20, w)
    head = [(tr("Пульт Claude"), "bold"), ("  ", "")]
    for i, (text, cls) in enumerate(V.summary_parts(board)):
        head += ([(" · ", "dim")] if i else []) + [(text, cls)]
    lines = [row(head, [(f"{datetime.fromtimestamp(now):%H:%M}", "dim")], w), []]
    body = content(board, audit, w, now, cfg, window)
    while body and not body[-1]:
        body.pop()
    if h is None:  # разовый вывод: всё подряд, без подвала
        return [paint(x, color) for x in lines + body], 0
    view_h = max(1, h - len(lines) - 1)
    offset = max(0, min(offset, len(body) - view_h))
    shown = body[offset:offset + view_h]
    shown += [[]] * (view_h - len(shown))
    more = "" if len(body) <= view_h else f"  {offset + 1}–{min(len(body), offset + view_h)} / {len(body)}"
    foot = row([(tr("q — выход · r — обновить · ↑↓ — прокрутка"), "dimmer")], [(more.strip(), "dimmer")] if more else [], w)
    return [paint(x, color) for x in lines + shown + [foot]], offset


# ---------------------------------------------------------------- клавиши
class Keys:
    """Чтение клавиш без Enter: termios на Unix, msvcrt на Windows. Вне терминала клавиш нет."""
    UNIX = {"\x1b[A": "up", "\x1b[B": "down", "\x1b[5~": "pgup", "\x1b[6~": "pgdn", "\x1bOA": "up", "\x1bOB": "down",
            "\x1b[H": "home", "\x1b[F": "end", "\x1b[1~": "home", "\x1b[4~": "end"}
    WIN = {"H": "up", "P": "down", "I": "pgup", "Q": "pgdn", "G": "home", "O": "end"}

    def __enter__(self):
        self.old = None
        self.tty = sys.stdin.isatty()
        if self.tty and not osdep.WINDOWS:
            import termios
            import tty
            self.fd = sys.stdin.fileno()
            self.old = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)
        return self

    def __exit__(self, *exc):
        if self.old is not None:
            import termios
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)

    def read(self, timeout):
        """Имя клавиши ("q", "up", …) или None, если за timeout ничего не нажали."""
        if not self.tty:
            time.sleep(timeout)
            return None
        if osdep.WINDOWS:
            import msvcrt
            until = time.time() + timeout
            while time.time() < until:
                if msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    if ch in ("\x00", "\xe0"):
                        return self.WIN.get(msvcrt.getwch())
                    return "q" if ch == "\x03" else ch.lower()
                time.sleep(0.03)
            return None
        import select
        ready, _, _ = select.select([self.fd], [], [], timeout)
        if not ready:
            return None
        data = os.read(self.fd, 64).decode(errors="ignore")
        if data in self.UNIX:
            return self.UNIX[data]
        return data[:1].lower() if data and data[0] != "\x1b" else None


def enable_ansi():
    """Windows: включить управляющие последовательности в консоли и UTF-8 в выводе."""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    if not osdep.WINDOWS:
        return True
    try:
        import ctypes
        k = ctypes.windll.kernel32
        handle = k.GetStdHandle(-11)
        mode = ctypes.c_ulong()
        return bool(k.GetConsoleMode(handle, ctypes.byref(mode)) and k.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return False


# ---------------------------------------------------------------- запуск
def snapshot(col, cfg):
    board = col.collect()
    window = panel_running()
    if not window:  # окна пульта нет — сводку для хуков и других сессий держим свежей сами
        try:
            write_board(board)
        except OSError:
            pass
    return board, load_audit(cfg), window


def main(argv=()):
    argv = list(argv)
    cfg = C.load_config()
    col = Collector()
    ansi = enable_ansi()
    if "--once" in argv or not sys.stdout.isatty():
        board, audit, window = snapshot(col, cfg)
        lines, _ = frame(board, audit, shutil.get_terminal_size((100, 40)).columns, None, cfg=cfg, window=window,
                         color=ansi and sys.stdout.isatty() and not os.environ.get("NO_COLOR"))
        sys.stdout.write("\n".join(x.rstrip() for x in lines) + "\n")
        return 0
    if not ansi:
        sys.stderr.write("claude-panel tui: this console does not support ANSI sequences; try Windows Terminal, "
                         "or run with --once\n")
        return 1
    color = not os.environ.get("NO_COLOR")
    period = max(0.5, float(cfg["panel"].get("refresh_s") or 1.5))
    out = sys.stdout
    if not osdep.WINDOWS:
        import signal
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # чтобы экран вернулся и при kill
    offset, last, state, next_at = 0, None, None, 0.0
    out.write("\x1b[?1049h\x1b[?25l")  # свой экран, курсор скрыт
    try:
        with Keys() as keys:
            while True:
                now = time.time()
                if state is None or now >= next_at:
                    state, next_at = snapshot(col, cfg), now + period
                size = shutil.get_terminal_size((100, 40))
                lines, offset = frame(state[0], state[1], size.columns, size.lines, now, cfg, state[2], offset, color)
                screen = "".join(f"\x1b[{i + 1};1H{ln}\x1b[K" for i, ln in enumerate(lines))
                if (screen, size) != last:
                    out.write(screen)
                    out.flush()
                    last = (screen, size)
                key = keys.read(min(0.25, max(0.02, next_at - time.time())))
                page = max(1, size.lines - 4)
                if key in ("q", "\x03", "\x04"):
                    break
                elif key == "r":
                    state = None
                elif key in ("up", "k"):
                    offset -= 1
                elif key in ("down", "j"):
                    offset += 1
                elif key == "pgup":
                    offset -= page
                elif key in ("pgdn", " "):
                    offset += page
                elif key in ("home", "g"):
                    offset = 0
                elif key == "end":
                    offset = 10 ** 6
                offset = max(0, offset)
    except KeyboardInterrupt:
        pass
    finally:
        out.write("\x1b[?25h\x1b[?1049l")
        out.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
