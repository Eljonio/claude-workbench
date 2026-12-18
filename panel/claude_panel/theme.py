"""Вид пульта из системы человека: цвета и шрифт его терминала, тёмная или светлая тема ОС.

Пульт выглядит «как терминал», поэтому главный источник — терминал самого человека. Порядок (первое, что нашлось):
  1) ручные значения в config.json (panel.bg / fg / accent / danger / font_family / font_size);
  2) профиль его терминала: GNOME Terminal, kitty, Alacritty, Konsole, Ghostty, Windows Terminal, iTerm2, Terminal.app;
  3) тема ОС: как тема GTK красит окно терминала (Ubuntu — баклажановый), тёмная или светлая, системный моноширинный шрифт;
  4) запасные значения.
Цвет «ждёт тебя» (янтарный) и красный — свой знак пульта; под фон терминала они подстраиваются с проверкой:
читаются ли на нём и не сливаются ли друг с другом (pick_signal).

Модуль не зависит от GTK и от ОС: читатели — чистые функции над текстом файлов (проверяются на образцах с любой
системы), обращения к системе (gsettings, defaults, реестр) идут через подменяемые функции и никогда не роняют пульт.
"""
import ast
import colorsys
import configparser
import json
import os
import plistlib
import re
import subprocess
import sys
import time

from .i18n import Words, tr

DARK = {"bg": "#1E1E1E", "fg": "#E6E6E6"}
LIGHT = {"bg": "#FFFFFF", "fg": "#1F1F1F"}
ATTENTION = ("#F99B11", "#B35900")   # запасные «ждёт тебя»: для тёмного и для светлого фона
DANGER = ("#EF2929", "#C01C28")
FONT_SIZE = 10                       # пульт — плотная боковая панель: размер свой, а не 12–14 pt, как в окне терминала
# Tango — палитра по умолчанию у терминалов на VTE
PALETTE = ["#2E3436", "#CC0000", "#4E9A06", "#C4A000", "#3465A4", "#75507B", "#06989A", "#D3D7CF",
           "#555753", "#EF2929", "#8AE234", "#FCE94F", "#729FCF", "#AD7FA8", "#34E2E2", "#EEEEEC"]
# Фон и текст терминалов, у которых цвета в конфиге не заданы (их значения по умолчанию)
TERMINAL_DEFAULTS = {"kitty": ("#000000", "#DDDDDD"), "alacritty": ("#181818", "#D8D8D8"), "ghostty": ("#282C34", "#FFFFFF")}
TERMINAL_NAMES = {"kitty": "kitty", "alacritty": "Alacritty", "ghostty": "Ghostty"}
LOOK_KEYS = ("bg", "fg", "accent", "danger", "palette", "font_family", "font_size")  # то, что видно глазом
# Встроенные схемы Windows Terminal (в settings.json их нет, пока человек их не правил)
WT_NAMES = ("black", "red", "green", "yellow", "blue", "purple", "cyan", "white", "brightBlack", "brightRed",
            "brightGreen", "brightYellow", "brightBlue", "brightPurple", "brightCyan", "brightWhite")
CAMPBELL = ["#0C0C0C", "#C50F1F", "#13A10E", "#C19C00", "#0037DA", "#881798", "#3A96DD", "#CCCCCC",
            "#767676", "#E74856", "#16C60C", "#F9F1A5", "#3B78FF", "#B4009E", "#61D6D6", "#F2F2F2"]
WT_BUILTIN = {
    "Campbell": {"background": "#0C0C0C", "foreground": "#CCCCCC", **dict(zip(WT_NAMES, CAMPBELL))},
    "Campbell Powershell": {"background": "#012456", "foreground": "#CCCCCC", **dict(zip(WT_NAMES, CAMPBELL))},
}


# ---------------------------------------------------------------- цвет
def norm_hex(v):
    """Любая запись цвета из конфигов терминалов → '#RRGGBB' или None."""
    if isinstance(v, (list, tuple)) and len(v) >= 3:
        try:
            return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(float(x))))) for x in v[:3])
        except (TypeError, ValueError):
            return None
    s = str(v or "").strip().strip("'\"")
    m = re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,[^)]*)?\)", s)
    if m:
        return norm_hex([int(x) for x in m.groups()])
    m = re.fullmatch(r"(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})", s)  # Konsole: Color=23,20,33
    if m:
        return norm_hex([int(x) for x in m.groups()])
    s = s[2:] if s.lower().startswith("0x") else s.lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{3}", s):
        s = "".join(c * 2 for c in s)
    if re.fullmatch(r"[0-9a-fA-F]{12}", s):  # '#rrrrggggbbbb' (старый gnome-terminal)
        s = s[0:2] + s[4:6] + s[8:10]
    if re.fullmatch(r"[0-9a-fA-F]{8}", s):
        s = s[:6]
    return "#" + s.upper() if re.fullmatch(r"[0-9a-fA-F]{6}", s) else None


def rgb(h):
    h = norm_hex(h) or "#000000"
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def luminance(h):
    return sum(k * (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
               for k, c in zip((0.2126, 0.7152, 0.0722), rgb(h)))


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def is_dark(h):
    return luminance(h) < 0.18


def hue_sat(h):
    hh, _l, s = colorsys.rgb_to_hls(*rgb(h))
    return hh * 360, s


def hue_dist(a, b):
    d = abs(hue_sat(a)[0] - hue_sat(b)[0]) % 360
    return min(d, 360 - d)


def mix(a, b, t):
    return norm_hex([(x * (1 - t) + y * t) * 255 for x, y in zip(rgb(a), rgb(b))])


def readable(color, bg, fg, ratio=3.0):
    """Подтянуть цвет к цвету текста, пока он не станет читаться на фоне."""
    for step in range(0, 10):
        c = mix(color, fg, step / 10)
        if contrast(c, bg) >= ratio:
            return c
    return fg


def pick_signal(palette, bg, fg):
    """(«ждёт тебя», «беда»). Янтарный и красный — свой знак пульта на любой системе, под фон терминала они
    подстраиваются: янтарный на нём не читается — берём жёлтый из палитры терминала; красный — тот из кандидатов
    (свой, яркий и обычный красный палитры), что читается и дальше всех по тону от «ждёт тебя»
    (оранжевый Ubuntu рядом с красным на баклажановом фоне не отличить)."""
    dark = is_dark(bg)

    def ok(c):
        return bool(c) and contrast(c, bg) >= 3.0 and hue_sat(c)[1] >= 0.35

    amber = ATTENTION[0 if dark else 1]
    attention = next((c for c in (amber, palette[11], palette[3]) if ok(c)), None) or readable(amber, bg, fg)
    spare = DANGER[0 if dark else 1]
    reds = [c for c in (spare, palette[9], palette[1]) if ok(c) and hue_dist(c, attention) >= 20]
    danger = max(reds, key=lambda c: hue_dist(c, attention)) if reds else readable(spare, bg, fg)
    return attention, danger


def split_font(s):
    """'Ubuntu Sans Mono 13' / 'Hack,10,-1,5,…' / 'Monaco 12' → (семейство, размер|None)."""
    s = str(s or "").strip().strip("'\"")
    if not s:
        return None, None
    if "," in s:  # Qt: семейство,размер,…
        parts = s.split(",")
        try:
            return parts[0].strip() or None, float(parts[1])
        except (IndexError, ValueError):
            return parts[0].strip() or None, None
    m = re.fullmatch(r"(.*?)[ ]+(\d+(?:\.\d+)?)", s)
    return (m.group(1).strip(), float(m.group(2))) if m else (s, None)


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def _run(argv, timeout=3):
    """Вывод команды или None — никогда не бросает (нет команды, нет схемы, не та ОС)."""
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _palette(colors):
    """16 цветов или None. Восемь — дополняем теми же (яркие = обычные)."""
    cs = [norm_hex(c) for c in colors]
    if len(cs) >= 16 and all(cs[:16]):
        return cs[:16]
    if len(cs) >= 8 and all(cs[:8]):
        return cs[:8] + [c or cs[i] for i, c in enumerate((cs[8:16] + [None] * 8)[:8])]
    return None


def _clean(d):
    return {k: v for k, v in d.items() if v not in (None, "", [])}


# ---------------------------------------------------------------- читатели терминалов
def read_gnome_terminal(home, run=_run, **_):
    uuid = run(["gsettings", "get", "org.gnome.Terminal.ProfilesList", "default"])
    if not uuid:
        return None
    path = f"org.gnome.Terminal.Legacy.Profile:/org/gnome/terminal/legacy/profiles:/:{uuid.strip(chr(39))}/"

    def get(key):
        return run(["gsettings", "get", path, key])

    out = {"name": tr("профиль GNOME Terminal")}
    try:
        out["palette"] = _palette(ast.literal_eval((get("palette") or "[]").removeprefix("@as ")))
    except (ValueError, SyntaxError):
        pass
    if get("use-theme-colors") == "false":  # иначе цвета даёт тема GTK — их спросит resolve
        out["bg"], out["fg"] = norm_hex(get("background-color")), norm_hex(get("foreground-color"))
    else:
        out["theme_colors"] = True
    if get("use-system-font") == "false":
        out["font_family"], out["font_size"] = split_font(get("font"))
    return _clean(out)


def parse_kitty(text, read_include=lambda name: None, depth=0):
    out, pal = {}, {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, val = line.partition(" ")
        val = val.strip()
        if key == "include" and depth < 4:
            inc = parse_kitty(read_include(val), read_include, depth + 1)
            pal.update(inc.pop("_pal", {}))
            out.update(inc)
        elif key in ("background", "foreground"):
            out["bg" if key == "background" else "fg"] = norm_hex(val)
        elif re.fullmatch(r"color\d+", key) and int(key[5:]) < 16:
            pal[int(key[5:])] = val
        elif key == "font_family":
            out["font_family"] = val
        elif key == "font_size":
            out["font_size"] = split_font("x " + val)[1]
    out["_pal"] = pal
    return out


def read_kitty(home, **_):
    base = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "kitty")
    main = os.path.join(base, "kitty.conf")
    text = _read(main)
    if text is None:
        return None
    files = [main]

    def inc(name):
        p = os.path.join(base, os.path.expanduser(name))
        files.append(p)
        return _read(p)

    out = parse_kitty(text, inc)
    pal = out.pop("_pal")
    out["palette"] = _palette([pal.get(i) for i in range(16)])
    return _clean({**out, "name": "kitty.conf", "files": files})


def parse_alacritty(data):
    colors = data.get("colors") or {}
    prim = colors.get("primary") or {}
    names = ("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white")
    normal, bright = colors.get("normal") or {}, colors.get("bright") or {}
    font = data.get("font") or {}
    return _clean({"bg": norm_hex(prim.get("background")), "fg": norm_hex(prim.get("foreground")),
                   "palette": _palette([normal.get(n) for n in names] + [bright.get(n) or normal.get(n) for n in names]),
                   "font_family": (font.get("normal") or {}).get("family"), "font_size": font.get("size")})


def read_alacritty(home, **_):
    try:
        import tomllib
    except ImportError:  # Python < 3.11
        return None
    cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    appdata = os.environ.get("APPDATA") or ""
    for main in (os.path.join(cfg, "alacritty", "alacritty.toml"), os.path.join(home, ".alacritty.toml"),
                 os.path.join(appdata, "alacritty", "alacritty.toml") if appdata else ""):
        text = _read(main) if main else None
        if text is None:
            continue
        try:
            data = tomllib.loads(text)
        except ValueError:
            return None
        out, files = {}, [main]
        for imp in (data.get("general") or {}).get("import") or data.get("import") or []:  # темы подключают импортом
            p = os.path.expanduser(imp)
            files.append(p)
            try:
                out.update(parse_alacritty(tomllib.loads(_read(p) or "")))
            except ValueError:
                pass
        out.update(parse_alacritty(data))
        return _clean({**out, "name": "alacritty.toml", "files": files})
    return None


def _ini(text):
    cp = configparser.RawConfigParser(strict=False, interpolation=None)
    cp.optionxform = str
    try:
        cp.read_string(text or "")
    except configparser.Error:
        pass
    return cp


def parse_konsole_scheme(text):
    cp = _ini(text)

    def col(section):
        return norm_hex(cp.get(section, "Color", fallback=None)) if cp.has_section(section) else None

    return _clean({"bg": col("Background"), "fg": col("Foreground"),
                   "palette": _palette([col(f"Color{i}") for i in range(8)] + [col(f"Color{i}Intense") for i in range(8)])})


def read_konsole(home, **_):
    cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    rc = os.path.join(cfg, "konsolerc")
    text = _read(rc)
    if text is None:
        return None
    files, out = [rc], {"name": tr("профиль Konsole")}
    prof = _ini(text).get("Desktop Entry", "DefaultProfile", fallback="")
    scheme = ""
    if prof:
        pp = os.path.join(data, "konsole", prof)
        files.append(pp)
        p = _ini(_read(pp))
        scheme = p.get("Appearance", "ColorScheme", fallback="")
        out["font_family"], out["font_size"] = split_font(p.get("Appearance", "Font", fallback=""))
    for d in (os.path.join(data, "konsole"), "/usr/share/konsole"):
        sp = os.path.join(d, (scheme or "Breeze") + ".colorscheme")
        st = _read(sp)
        if st is not None:
            files.append(sp)
            out.update(parse_konsole_scheme(st))
            break
    return _clean({**out, "files": files})


def parse_ghostty(text):
    out, pal = {}, {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip().strip('"')
        if key in ("background", "foreground"):
            out["bg" if key == "background" else "fg"] = norm_hex(val)
        elif key == "palette" and "=" in val:
            i, _, c = val.partition("=")
            if i.strip().isdigit() and int(i) < 16:
                pal[int(i)] = c.strip()
        elif key == "font-family" and "font_family" not in out:
            out["font_family"] = val
        elif key == "font-size":
            out["font_size"] = split_font("x " + val)[1]
        elif key == "theme":
            out["theme"] = val
    out["_pal"] = pal
    return out


def read_ghostty(home, dark=True, **_):
    cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    for main in (os.path.join(cfg, "ghostty", "config"),
                 os.path.join(home, "Library", "Application Support", "com.mitchellh.ghostty", "config")):
        text = _read(main)
        if text is None:
            continue
        own = parse_ghostty(text)
        files, out, pal = [main], {}, {}
        theme = own.pop("theme", "")
        if theme:  # «light:Имя,dark:Имя» или одно имя; сама тема — файл того же вида
            pair = dict(p.split(":", 1) for p in theme.split(",") if ":" in p)
            theme = (pair.get("dark" if dark else "light") or theme).strip()
            for d in (os.path.join(os.path.dirname(main), "themes"),
                      os.path.join(os.environ.get("GHOSTTY_RESOURCES_DIR") or "/usr/share/ghostty", "themes"),
                      "/Applications/Ghostty.app/Contents/Resources/ghostty/themes"):
                tt = _read(os.path.join(d, theme))
                if tt is not None:
                    files.append(os.path.join(d, theme))
                    out = parse_ghostty(tt)
                    pal = out.pop("_pal")
                    out.pop("theme", None)
                    break
        pal.update(own.pop("_pal"))
        out.update(own)
        out["palette"] = _palette([pal.get(i) for i in range(16)])
        return _clean({**out, "name": tr("конфиг Ghostty"), "files": files})
    return None


def strip_jsonc(text):
    """settings.json Windows Terminal — JSON с комментариями и запятыми в конце списков."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif text.startswith("//", i):
            i = text.find("\n", i)
            if i < 0:
                break
            continue
        elif text.startswith("/*", i):
            i = text.find("*/", i)
            if i < 0:
                break
            i += 2
            continue
        else:
            out.append(c)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def parse_windows_terminal(text, dark=True):
    try:
        data = json.loads(strip_jsonc(text or ""))
    except ValueError:
        return {}
    profs = data.get("profiles") or {}
    plist = profs.get("list") if isinstance(profs, dict) else profs
    defaults = (profs.get("defaults") or {}) if isinstance(profs, dict) else {}
    cur = next((p for p in plist or [] if str(p.get("guid", "")).lower() == str(data.get("defaultProfile", "")).lower()), {})
    prof = {**defaults, **cur}
    name = prof.get("colorScheme") or "Campbell"
    if isinstance(name, dict):  # {"dark": "...", "light": "..."}
        name = name.get("dark" if dark else "light") or "Campbell"
    schemes = {**WT_BUILTIN, **{s.get("name"): s for s in data.get("schemes") or [] if isinstance(s, dict)}}
    sch = schemes.get(name) or WT_BUILTIN["Campbell"]
    font = prof.get("font") or {}
    return _clean({"bg": norm_hex(prof.get("background") or sch.get("background")),
                   "fg": norm_hex(prof.get("foreground") or sch.get("foreground")),
                   "palette": _palette([sch.get(n) for n in WT_NAMES]),
                   "font_family": font.get("face") or prof.get("fontFace") or "Cascadia Mono",
                   "font_size": font.get("size") or prof.get("fontSize")})


def read_windows_terminal(home, dark=True, **_):
    local = os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
    for rel in (("Packages", "Microsoft.WindowsTerminal_8wekyb3d8bbwe", "LocalState"),
                ("Packages", "Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe", "LocalState"),
                ("Microsoft", "Windows Terminal")):
        main = os.path.join(local, *rel, "settings.json")
        text = _read(main)
        if text is not None:
            return _clean({**parse_windows_terminal(text, dark), "name": "Windows Terminal", "files": [main]})
    return None


def _it_color(d):
    try:
        return norm_hex([float(d[k + " Component"]) * 255 for k in ("Red", "Green", "Blue")])
    except (KeyError, TypeError, ValueError):
        return None


def parse_iterm2(data, dark=True):
    marks = [b for b in data.get("New Bookmarks") or [] if isinstance(b, dict)]
    prof = next((b for b in marks if b.get("Guid") == data.get("Default Bookmark Guid")), marks[0] if marks else None)
    if not prof:
        return {}
    suffix = (" (Dark)" if dark else " (Light)") if prof.get("Use Separate Colors for Light and Dark Mode") else ""

    def col(key):
        return _it_color(prof.get(key + suffix) or prof.get(key))

    fam, size = split_font(prof.get("Normal Font"))
    return _clean({"bg": col("Background Color"), "fg": col("Foreground Color"),
                   "palette": _palette([col(f"Ansi {i} Color") for i in range(16)]),
                   "font_family": fam, "font_size": size})


def read_iterm2(home, dark=True, **_):
    main = os.path.join(home, "Library", "Preferences", "com.googlecode.iterm2.plist")
    try:
        with open(main, "rb") as f:
            data = plistlib.load(f)
    except (OSError, ValueError, plistlib.InvalidFileException):
        return None
    return _clean({**parse_iterm2(data, dark), "name": tr("профиль iTerm2"), "files": [main]})


def _ns_unarchive(blob):
    """Объект из NSKeyedArchiver (так Terminal.app хранит цвета и шрифт) → словарь полей корневого объекта."""
    try:
        arch = plistlib.loads(blob)
        objs = arch["$objects"]
        root = objs[arch["$top"]["root"].data]
        return {k: (objs[v.data] if isinstance(v, plistlib.UID) else v) for k, v in root.items()}
    except (KeyError, TypeError, ValueError, AttributeError, plistlib.InvalidFileException):
        return {}


def _ns_color(blob):
    o = _ns_unarchive(blob) if blob else {}
    try:
        if "NSRGB" in o:
            return norm_hex([float(x) * 255 for x in bytes(o["NSRGB"]).rstrip(b"\0").split()[:3]])
        if "NSComponents" in o:
            return norm_hex([float(x) * 255 for x in bytes(o["NSComponents"]).rstrip(b"\0").split()[:3]])
        if "NSWhite" in o:
            w = float(bytes(o["NSWhite"]).rstrip(b"\0").split()[0]) * 255
            return norm_hex([w, w, w])
    except (ValueError, IndexError, TypeError):
        pass
    return None


def parse_apple_terminal(data):
    name = data.get("Default Window Settings") or data.get("Startup Window Settings")
    prof = (data.get("Window Settings") or {}).get(name) or {}
    ansi = ("Black", "Red", "Green", "Yellow", "Blue", "Magenta", "Cyan", "White")
    font = _ns_unarchive(prof.get("Font")) if prof.get("Font") else {}
    return _clean({"bg": _ns_color(prof.get("BackgroundColor")), "fg": _ns_color(prof.get("TextColor")),
                   "palette": _palette([_ns_color(prof.get(f"ANSI{n}Color")) for n in ansi]
                                       + [_ns_color(prof.get(f"ANSIBright{n}Color")) for n in ansi]),
                   "font_family": font.get("NSName") if isinstance(font.get("NSName"), str) else None,
                   "font_size": font.get("NSSize") if isinstance(font.get("NSSize"), (int, float)) else None})


def read_apple_terminal(home, **_):
    main = os.path.join(home, "Library", "Preferences", "com.apple.Terminal.plist")
    try:
        with open(main, "rb") as f:
            data = plistlib.load(f)
    except (OSError, ValueError, plistlib.InvalidFileException):
        return None
    return _clean({**parse_apple_terminal(data), "name": tr("профиль Terminal.app"), "files": [main]})


READERS = {"gnome-terminal": read_gnome_terminal, "kitty": read_kitty, "alacritty": read_alacritty,
           "konsole": read_konsole, "ghostty": read_ghostty, "windows-terminal": read_windows_terminal,
           "iterm2": read_iterm2, "apple-terminal": read_apple_terminal}
# если не знаем, в каком терминале человек открывает Claude Code, — пробуем по очереди
GUESS = {"linux": ("gnome-terminal", "kitty", "ghostty", "alacritty", "konsole"),
         "darwin": ("iterm2", "ghostty", "kitty", "alacritty", "apple-terminal"),
         "win32": ("windows-terminal", "alacritty")}


def detect_terminal(env):
    """Терминал по окружению процесса, запущенного внутри него (хук SessionStart)."""
    tp = env.get("TERM_PROGRAM", "")
    if env.get("WT_SESSION"):
        return "windows-terminal"
    if tp == "iTerm.app":
        return "iterm2"
    if tp == "Apple_Terminal":
        return "apple-terminal"
    if tp == "ghostty" or env.get("GHOSTTY_RESOURCES_DIR"):
        return "ghostty"
    if env.get("KITTY_WINDOW_ID"):
        return "kitty"
    if env.get("ALACRITTY_WINDOW_ID") or env.get("ALACRITTY_SOCKET"):
        return "alacritty"
    if env.get("KONSOLE_VERSION"):
        return "konsole"
    if env.get("GNOME_TERMINAL_SCREEN") or env.get("GNOME_TERMINAL_SERVICE"):
        return "gnome-terminal"
    return tp.lower() or None  # незнакомый (vscode, WezTerm…) — читателя нет, возьмём тему ОС


def remember_terminal(env, path):
    """Хук SessionStart запоминает, в каком терминале открыта сессия, — пульт возьмёт вид оттуда."""
    kind = detect_terminal(env)
    if not kind:
        return None
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"kind": kind, "ts": time.time()}, f)
    except OSError:
        pass
    return kind


def remembered_terminal(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("kind")
    except (OSError, ValueError, AttributeError):
        return None


# ---------------------------------------------------------------- тема ОС
def system_appearance(platform=None, run=_run, home=None):
    """{'dark': bool|None, 'mono': (семейство, размер)|None, 'name': откуда}."""
    platform = platform or sys.platform
    home = home or os.path.expanduser("~")
    if platform == "darwin":
        style = run(["defaults", "read", "-g", "AppleInterfaceStyle"])
        return {"dark": style == "Dark", "mono": ("Menlo", None), "name": tr("оформление macOS")}
    if platform == "win32":
        dark = None
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                dark = winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
        except (ImportError, OSError):
            pass
        return {"dark": dark, "mono": ("Cascadia Mono", None), "name": tr("оформление Windows")}
    scheme = run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"])
    theme = run(["gsettings", "get", "org.gnome.desktop.interface", "gtk-theme"]) or ""
    mono = split_font(run(["gsettings", "get", "org.gnome.desktop.interface", "monospace-font-name"]))
    dark = None
    if scheme:
        dark = "dark" in scheme or (theme.strip("'").lower().endswith("-dark") if "default" in scheme else False)
    name = tr("оформление GNOME")
    kde = _ini(_read(os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "kdeglobals")))
    if dark is None and kde.has_section("Colors:Window"):
        c = norm_hex(kde.get("Colors:Window", "BackgroundNormal", fallback=""))
        dark, name = (is_dark(c) if c else None), tr("оформление KDE")
    if not mono[0] and kde.has_section("General"):
        mono = split_font(kde.get("General", "fixed", fallback=""))
    return {"dark": dark, "mono": mono if mono[0] else None, "name": name}


def gtk_terminal_colors():
    """(фон, текст), какими тема GTK красит окно терминала (у Ubuntu Yaru — баклажановый), или None.
    Спрашиваем у темы стиль для «terminal-window > vte-terminal.terminal-screen», сам терминал не создаём."""
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:
            return None
        path = Gtk.WidgetPath()
        for name, cls in (("terminal-window", "background"), ("vte-terminal", "terminal-screen")):
            i = path.append_type(Gtk.Widget)
            path.iter_set_object_name(i, name)
            path.iter_add_class(i, cls)
        ctx = Gtk.StyleContext()
        ctx.set_path(path)
        bg, fg = ctx.get_background_color(Gtk.StateFlags.NORMAL), ctx.get_color(Gtk.StateFlags.NORMAL)
        if bg.alpha < 0.5:
            return None  # тема про терминал ничего не говорит
        return tuple(norm_hex([c.red * 255, c.green * 255, c.blue * 255]) for c in (bg, fg))
    except Exception:
        return None


# ---------------------------------------------------------------- сборка
def resolve(cfg, terminal=None, platform=None, home=None, run=_run, gtk_probe=gtk_terminal_colors, env=None):
    """Собрать вид. cfg — раздел panel конфига (ручные значения побеждают). Никогда не бросает."""
    platform = platform or sys.platform
    home = home or os.path.expanduser("~")
    auto = cfg.get("theme", "auto") == "auto"
    sysap = {"dark": None, "mono": None, "name": ""}
    try:
        sysap = system_appearance(platform, run, home)
    except Exception:
        pass
    dark_hint = sysap["dark"] is not False
    kind = terminal or detect_terminal(env if env is not None else os.environ)
    term, matched = {}, None
    if auto:
        for k in ([kind] if kind in READERS else []) + [k for k in GUESS.get(platform, ()) if k != kind]:
            try:
                got = READERS[k](home, run=run, dark=dark_hint)
            except Exception:
                got = None
            if got and (got.get("bg") or got.get("palette") or got.get("theme_colors") or got.get("font_family")):
                term, matched = got, k
                break
            if k == kind and k in TERMINAL_DEFAULTS:  # терминал известен, но своего конфига у него нет
                term, matched = {"name": TERMINAL_NAMES[k]}, k
                break
    src = {}
    bg, fg = term.get("bg"), term.get("fg")
    if bg and fg:
        src["цвета"] = term["name"]
    elif auto and platform not in ("darwin", "win32") and (term.get("theme_colors") or not matched):
        probe = None
        try:
            probe = gtk_probe() if gtk_probe else None
        except Exception:
            pass
        if probe and all(probe):
            bg, fg = probe
            src["цвета"] = tr("тема GTK: окно терминала")
    if not (bg and fg) and matched in TERMINAL_DEFAULTS:
        bg, fg = bg or TERMINAL_DEFAULTS[matched][0], fg or TERMINAL_DEFAULTS[matched][1]
        src["цвета"] = term["name"] + tr(": значения терминала по умолчанию")
    if not (bg and fg):
        base = LIGHT if sysap["dark"] is False else DARK
        bg, fg = bg or base["bg"], fg or base["fg"]
        src["цвета"] = (sysap["name"] + (tr(": светлая") if sysap["dark"] is False else tr(": тёмная"))) \
            if sysap["dark"] is not None else tr("запасные значения")
    palette = term.get("palette") or PALETTE
    src["палитра"] = term["name"] if term.get("palette") else tr("Tango (запасная)")
    fam = term.get("font_family") or (sysap["mono"] or (None,))[0] or "monospace"
    src["шрифт"] = term["name"] if term.get("font_family") else sysap["name"] if sysap["mono"] else tr("запасной")
    size = FONT_SIZE
    # ручные значения из config.json
    legacy = split_font(cfg.get("font_mono")) if cfg.get("font_mono") else (None, None)
    if norm_hex(cfg.get("bg")) or norm_hex(cfg.get("fg")):
        bg, fg = norm_hex(cfg.get("bg")) or bg, norm_hex(cfg.get("fg")) or fg
        src["цвета"] = "config.json"
    if cfg.get("font_family") or legacy[0]:
        fam, src["шрифт"] = cfg.get("font_family") or legacy[0], "config.json"
    try:
        size = float(cfg.get("font_size") or legacy[1] or size)
    except (TypeError, ValueError):
        pass
    attention, danger = pick_signal(palette, bg, fg)
    src["сигнальные"] = tr("янтарный и красный пульта, проверены на этом фоне")
    if norm_hex(cfg.get("accent")) or norm_hex(cfg.get("danger")):
        attention, danger = norm_hex(cfg.get("accent")) or attention, norm_hex(cfg.get("danger")) or danger
        src["сигнальные"] = "config.json"
    return {"bg": bg, "fg": fg, "accent": attention, "danger": danger, "palette": palette,
            "font_family": fam, "font_size": size, "dark": is_dark(bg), "terminal": matched or kind,
            "sources": src, "files": term.get("files") or []}


SOURCE_TITLES = Words({"цвета": "цвета", "палитра": "палитра", "шрифт": "шрифт", "сигнальные": "сигнальные"})


def describe(theme):
    lines = [tr("фон {a} · текст {b} · «ждёт тебя» {c} · «беда» {d}",
                a=theme['bg'], b=theme['fg'], c=theme['accent'], d=theme['danger']),
             tr("шрифт {a} {b:g} · терминал: {c}",
                a=theme['font_family'], b=theme['font_size'], c=theme['terminal'] or tr('не определён'))]
    lines += [f"  {SOURCE_TITLES.get(k, k)}: {v}" for k, v in theme["sources"].items()]
    return "\n".join(lines)
