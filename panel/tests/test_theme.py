"""Вид пульта из системы: читатели настроек терминалов на образцах, порядок источников, сигнальные цвета."""
import json
import os
import plistlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from claude_panel import i18n  # noqa: E402

i18n.set_lang("ru")  # проверки сверяют русские строки
from claude_panel import theme as T  # noqa: E402

PAL = ["#000000", "#AA0000", "#00AA00", "#AA5500", "#0000AA", "#AA00AA", "#00AAAA", "#AAAAAA",
       "#555555", "#FF5555", "#55FF55", "#FFFF55", "#5555FF", "#FF55FF", "#55FFFF", "#FFFFFF"]
GNOME_PAL = ["#171421", "#C01C28", "#26A269", "#A2734C", "#12488B", "#A347BA", "#2AA1B3", "#D0CFCC",
             "#5E5C64", "#F66151", "#33DA7A", "#E9AD0C", "#2A7BDE", "#C061CB", "#33C7DE", "#FFFFFF"]


def no_run(argv, timeout=3):
    return None


def gsettings(values):
    """Подставной gsettings: ответ по имени ключа."""
    def run(argv, timeout=3):
        return values.get(argv[-1]) if argv[:2] == ["gsettings", "get"] else None
    return run


def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def archive(obj, *extra):
    return plistlib.dumps({"$archiver": "NSKeyedArchiver", "$version": 100000, "$top": {"root": plistlib.UID(1)},
                           "$objects": ["$null", obj, *extra]}, fmt=plistlib.FMT_BINARY)


def ns_color(r, g, b):
    return archive({"NSColorSpace": 1, "NSRGB": ("%g %g %g" % (r, g, b)).encode() + b"\0", "$class": plistlib.UID(2)},
                   {"$classname": "NSColor", "$classes": ["NSColor", "NSObject"]})


class Base(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "LOCALAPPDATA", "APPDATA", "GHOSTTY_RESOURCES_DIR"):
            os.environ.pop(k, None)

    def path(self, *parts):
        return os.path.join(self.home, *parts)

    def resolve(self, cfg=None, **kw):
        kw.setdefault("platform", "linux")
        kw.setdefault("run", no_run)
        kw.setdefault("gtk_probe", None)
        kw.setdefault("env", {})
        return T.resolve(cfg or {}, home=self.home, **kw)


class ColorTest(unittest.TestCase):
    def test_norm_hex_understands_every_notation(self):
        for raw, want in (("#300a24", "#300A24"), ("300A24", "#300A24"), ("0x300a24", "#300A24"), ("#abc", "#AABBCC"),
                          ("rgb(48,10,36)", "#300A24"), ("rgba(48, 10, 36, 0.9)", "#300A24"), ("48,10,36", "#300A24"),
                          ("#30300a0a2424", "#300A24"), ("#300A24FF", "#300A24"), ([48, 10, 36], "#300A24"),
                          ("'#300A24'", "#300A24")):
            self.assertEqual(T.norm_hex(raw), want, raw)
        for bad in ("", None, "red", "#12", "rgb(1,2)", [1, 2], {"a": 1}):
            self.assertIsNone(T.norm_hex(bad), bad)

    def test_split_font(self):
        self.assertEqual(T.split_font("Ubuntu Sans Mono 13"), ("Ubuntu Sans Mono", 13.0))
        self.assertEqual(T.split_font("Hack,10,-1,5,50,0,0,0,0,0"), ("Hack", 10.0))
        self.assertEqual(T.split_font("'Monospace 12'"), ("Monospace", 12.0))
        self.assertEqual(T.split_font("Menlo"), ("Menlo", None))
        self.assertEqual(T.split_font(""), (None, None))

    def test_signal_on_ubuntu_aubergine_keeps_amber_and_the_far_red(self):
        attention, danger = T.pick_signal(GNOME_PAL, "#300A24", "#FFFFFF")
        self.assertEqual((attention, danger), ("#F99B11", "#EF2929"))  # принятый 18.12 вид получается сам

    def test_signal_is_always_readable_and_distinct(self):
        for bg, fg in (("#300A24", "#FFFFFF"), ("#000000", "#DDDDDD"), ("#FFFFFF", "#1F1F1F"), ("#FDF6E3", "#657B83"),
                       ("#002B36", "#839496"), ("#282828", "#EBDBB2"), ("#012456", "#CCCCCC"), ("#F99B11", "#000000"),
                       ("#EF2929", "#FFFFFF"), ("#808080", "#FFFFFF")):
            for pal in (PAL, GNOME_PAL, T.PALETTE, T.CAMPBELL):
                a, d = T.pick_signal(pal, bg, fg)
                self.assertGreaterEqual(T.contrast(a, bg), 3.0, (bg, a))
                self.assertGreaterEqual(T.contrast(d, bg), 3.0, (bg, d))
                self.assertNotEqual(a, d, bg)

    def test_amber_unreadable_on_amber_background_gives_way(self):
        attention, _ = T.pick_signal(PAL, "#F99B11", "#000000")
        self.assertNotEqual(attention, "#F99B11")

    def test_light_background_gets_dark_amber(self):
        self.assertEqual(T.pick_signal(PAL, "#FFFFFF", "#1F1F1F")[0], "#B35900")


class ReaderTest(Base):
    def test_kitty_with_included_theme(self):
        put(self.path(".config/kitty/kitty.conf"), "# моё\nfont_family JetBrains Mono\nfont_size 12.5\n"
            "include themes/dark.conf\nbackground #101010\n")
        put(self.path(".config/kitty/themes/dark.conf"), "foreground #c0c0c0\nbackground #222222\n"
            + "".join(f"color{i} {c}\n" for i, c in enumerate(PAL)))
        got = T.read_kitty(self.home)
        self.assertEqual((got["bg"], got["fg"]), ("#101010", "#C0C0C0"))  # своя строка после include побеждает
        self.assertEqual(got["palette"], PAL)
        self.assertEqual((got["font_family"], got["font_size"]), ("JetBrains Mono", 12.5))
        self.assertEqual(len(got["files"]), 2)

    @unittest.skipIf(sys.version_info < (3, 11), "tomllib появился в Python 3.11")
    def test_alacritty_with_import(self):
        theme = self.path(".config/alacritty/theme.toml")
        names = ("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white")
        put(theme, "[colors.primary]\nbackground = '#1d1f21'\nforeground = '#c5c8c6'\n[colors.normal]\n"
            + "".join(f"{n} = '{c}'\n" for n, c in zip(names, PAL[:8])))
        put(self.path(".config/alacritty/alacritty.toml"), f"[general]\nimport = ['{theme}']\n"
            "[font]\nsize = 11.0\n[font.normal]\nfamily = 'Hack'\n[colors.primary]\nforeground = '0xffffff'\n")
        got = T.read_alacritty(self.home)
        self.assertEqual((got["bg"], got["fg"]), ("#1D1F21", "#FFFFFF"))
        self.assertEqual(got["palette"], PAL[:8] + PAL[:8])  # ярких нет — те же, что обычные
        self.assertEqual((got["font_family"], got["font_size"]), ("Hack", 11.0))

    def test_konsole_profile_and_scheme(self):
        put(self.path(".config/konsolerc"), "[Desktop Entry]\nDefaultProfile=My.profile\n")
        put(self.path(".local/share/konsole/My.profile"),
            "[Appearance]\nColorScheme=Mine\nFont=Hack,11,-1,5,50,0,0,0,0,0\n")
        scheme = "[Background]\nColor=35,38,39\n[Foreground]\nColor=252,252,252\n"
        for i in range(8):
            r, g, b = (int(PAL[i][j:j + 2], 16) for j in (1, 3, 5))
            scheme += f"[Color{i}]\nColor={r},{g},{b}\n[Color{i}Intense]\nColor={r},{g},{b}\n"
        put(self.path(".local/share/konsole/Mine.colorscheme"), scheme)
        got = T.read_konsole(self.home)
        self.assertEqual((got["bg"], got["fg"]), ("#232627", "#FCFCFC"))
        self.assertEqual(got["palette"][:8], PAL[:8])
        self.assertEqual((got["font_family"], got["font_size"]), ("Hack", 11.0))

    def test_ghostty_theme_by_light_or_dark(self):
        put(self.path(".config/ghostty/config"), "font-family = Iosevka\nfont-size = 13\n"
            "theme = light:Day,dark:Night\npalette = 1=#ff0000\n")
        put(self.path(".config/ghostty/themes/Night"), "background = 111111\nforeground = eeeeee\n"
            + "".join(f"palette = {i}={c}\n" for i, c in enumerate(PAL)))
        put(self.path(".config/ghostty/themes/Day"), "background = fafafa\nforeground = 222222\n")
        night, day = T.read_ghostty(self.home, dark=True), T.read_ghostty(self.home, dark=False)
        self.assertEqual((night["bg"], night["fg"]), ("#111111", "#EEEEEE"))
        self.assertEqual(night["palette"][1], "#FF0000")  # своя строка поверх темы
        self.assertEqual(night["palette"][2], PAL[2])
        self.assertEqual((day["bg"], day["fg"]), ("#FAFAFA", "#222222"))
        self.assertEqual((night["font_family"], night["font_size"]), ("Iosevka", 13.0))

    def test_windows_terminal_jsonc(self):
        text = """// настройки
        {
          "defaultProfile": "{AAA}", /* профиль */
          "profiles": {
            "defaults": {"font": {"face": "Cascadia Code", "size": 11}, "colorScheme": "One Half Dark"},
            "list": [{"guid": "{aaa}", "name": "PowerShell // не комментарий", "background": "#101020"},
                     {"guid": "{bbb}", "name": "cmd"},],
          },
          "schemes": [{"name": "One Half Dark", "background": "#282C34", "foreground": "#DCDFE4",
                       %s}],
        }""" % ", ".join(f'"{n}": "{c}"' for n, c in zip(T.WT_NAMES, PAL))
        got = T.parse_windows_terminal(text)
        self.assertEqual((got["bg"], got["fg"]), ("#101020", "#DCDFE4"))  # цвет профиля поверх схемы
        self.assertEqual(got["palette"], PAL)
        self.assertEqual((got["font_family"], got["font_size"]), ("Cascadia Code", 11))

    def test_windows_terminal_untouched_settings_give_builtin_scheme(self):
        put(self.path("AppData/Local/Packages/Microsoft.WindowsTerminal_8wekyb3d8bbwe/LocalState/settings.json"),
            '{"defaultProfile": "{x}", "profiles": {"list": [{"guid": "{x}"}]}}')
        got = T.read_windows_terminal(self.home)
        self.assertEqual((got["bg"], got["fg"], got["palette"]), ("#0C0C0C", "#CCCCCC", T.CAMPBELL))
        self.assertEqual(got["font_family"], "Cascadia Mono")

    def test_iterm2_default_profile_with_light_dark_pair(self):
        def col(h):
            r, g, b = T.rgb(h)
            return {"Red Component": r, "Green Component": g, "Blue Component": b, "Alpha Component": 1.0}
        prof = {"Guid": "G1", "Normal Font": "MesloLGS-NF-Regular 13", "Use Separate Colors for Light and Dark Mode": True,
                "Background Color (Dark)": col("#101010"), "Foreground Color (Dark)": col("#EEEEEE"),
                "Background Color (Light)": col("#FFFFFF"), "Foreground Color (Light)": col("#000000")}
        prof.update({f"Ansi {i} Color": col(c) for i, c in enumerate(PAL)})
        put(self.path("Library/Preferences/com.googlecode.iterm2.plist"),
            plistlib.dumps({"Default Bookmark Guid": "G1", "New Bookmarks": [{"Guid": "G0"}, prof]}))
        dark, light = T.read_iterm2(self.home, dark=True), T.read_iterm2(self.home, dark=False)
        self.assertEqual((dark["bg"], dark["fg"]), ("#101010", "#EEEEEE"))
        self.assertEqual((light["bg"], light["fg"]), ("#FFFFFF", "#000000"))
        self.assertEqual(dark["palette"], PAL)
        self.assertEqual((dark["font_family"], dark["font_size"]), ("MesloLGS-NF-Regular", 13.0))

    def test_apple_terminal_archived_colors_and_font(self):
        prof = {"BackgroundColor": ns_color(0.2, 0.4, 0.6), "TextColor": ns_color(1, 1, 1),
                "Font": archive({"NSName": plistlib.UID(2), "NSSize": 12.0, "$class": plistlib.UID(3)}, "SFMono-Regular",
                                {"$classname": "NSFont", "$classes": ["NSFont", "NSObject"]})}
        put(self.path("Library/Preferences/com.apple.Terminal.plist"),
            plistlib.dumps({"Default Window Settings": "Pro", "Window Settings": {"Pro": prof, "Basic": {}}},
                           fmt=plistlib.FMT_BINARY))
        got = T.read_apple_terminal(self.home)
        self.assertEqual((got["bg"], got["fg"]), ("#336699", "#FFFFFF"))
        self.assertEqual((got["font_family"], got["font_size"]), ("SFMono-Regular", 12.0))
        self.assertNotIn("palette", got)  # цвета ANSI не заданы — возьмём запасную палитру

    def test_gnome_terminal_own_colors_and_theme_colors(self):
        base = {"default": "'uuid-1'", "palette": str([c.lower() for c in GNOME_PAL]),
                "background-color": "'rgb(23,20,33)'", "foreground-color": "'#d0cfcc'",
                "use-system-font": "false", "font": "'Fira Code 12'"}
        own = T.read_gnome_terminal(self.home, run=gsettings({**base, "use-theme-colors": "false"}))
        self.assertEqual((own["bg"], own["fg"], own["palette"]), ("#171421", "#D0CFCC", GNOME_PAL))
        self.assertEqual((own["font_family"], own["font_size"]), ("Fira Code", 12.0))
        themed = T.read_gnome_terminal(self.home, run=gsettings({**base, "use-theme-colors": "true",
                                                                 "use-system-font": "true"}))
        self.assertTrue(themed["theme_colors"])
        self.assertNotIn("bg", themed)
        self.assertNotIn("font_family", themed)
        self.assertIsNone(T.read_gnome_terminal(self.home, run=no_run))  # GNOME Terminal не стоит

    def test_broken_files_never_raise(self):
        put(self.path(".config/kitty/kitty.conf"), b"\xff\xfe\x00 background\nfont_size abc\ncolor99 #fff\n")
        put(self.path(".config/alacritty/alacritty.toml"), "[colors\nbroken = ")
        put(self.path(".config/konsolerc"), "no section here\n[Desktop Entry\n")
        put(self.path(".config/ghostty/config"), "theme = light:,dark\npalette = x=y\n=\n")
        put(self.path("AppData/Local/Microsoft/Windows Terminal/settings.json"), "{ not json")
        put(self.path("Library/Preferences/com.googlecode.iterm2.plist"), b"not a plist")
        put(self.path("Library/Preferences/com.apple.Terminal.plist"),
            plistlib.dumps({"Default Window Settings": "X", "Window Settings": {"X": {"BackgroundColor": b"junk"}}}))
        for platform in ("linux", "darwin", "win32"):
            for kind in list(T.READERS) + [None, "vscode"]:
                look = self.resolve(platform=platform, terminal=kind)
                self.assertTrue(T.norm_hex(look["bg"]) and T.norm_hex(look["fg"]), (platform, kind))
                self.assertEqual(len(look["palette"]), 16)


class ResolveTest(Base):
    def test_gnome_theme_colors_come_from_gtk_theme(self):
        run = gsettings({"default": "'u'", "palette": str(GNOME_PAL), "use-theme-colors": "true",
                         "use-system-font": "true", "color-scheme": "'prefer-dark'", "gtk-theme": "'Yaru-bark-dark'",
                         "monospace-font-name": "'Ubuntu Sans Mono 13'"})
        look = self.resolve(run=run, gtk_probe=lambda: ("#300A24", "#FFFFFF"), terminal="gnome-terminal")
        self.assertEqual((look["bg"], look["fg"], look["accent"], look["danger"]),
                         ("#300A24", "#FFFFFF", "#F99B11", "#EF2929"))
        self.assertEqual((look["font_family"], look["font_size"]), ("Ubuntu Sans Mono", 10))  # размер свой, не 13
        self.assertEqual(look["palette"], GNOME_PAL)
        self.assertEqual(look["sources"]["цвета"], "тема GTK: окно терминала")

    def test_config_values_beat_the_system(self):
        put(self.path(".config/kitty/kitty.conf"), "background #000000\nforeground #ffffff\nfont_family Hack\n")
        look = self.resolve({"bg": "#102030", "accent": "#00ff00", "font_family": "Iosevka", "font_size": 12},
                            terminal="kitty")
        self.assertEqual((look["bg"], look["fg"], look["accent"]), ("#102030", "#FFFFFF", "#00FF00"))
        self.assertEqual((look["font_family"], look["font_size"]), ("Iosevka", 12.0))
        self.assertEqual(look["sources"]["цвета"], "config.json")

    def test_old_font_mono_option_still_works(self):
        look = self.resolve({"font_mono": "Ubuntu Sans Mono 11"})
        self.assertEqual((look["font_family"], look["font_size"]), ("Ubuntu Sans Mono", 11.0))

    def test_manual_theme_ignores_terminal(self):
        put(self.path(".config/kitty/kitty.conf"), "background #123456\nforeground #ffffff\n")
        look = self.resolve({"theme": "manual"}, terminal="kitty", gtk_probe=lambda: ("#300A24", "#FFFFFF"))
        self.assertEqual(look["bg"], T.DARK["bg"])

    def test_known_terminal_without_config_gets_its_own_defaults_not_gtk(self):
        look = self.resolve(terminal="kitty", gtk_probe=lambda: ("#300A24", "#FFFFFF"))
        self.assertEqual((look["bg"], look["fg"], look["terminal"]), ("#000000", "#DDDDDD", "kitty"))

    def test_unknown_terminal_falls_back_to_gtk_theme_then_os(self):
        self.assertEqual(self.resolve(terminal="vscode", gtk_probe=lambda: ("#300A24", "#FFFFFF"))["bg"], "#300A24")
        light = self.resolve(terminal="vscode", run=gsettings({"color-scheme": "'default'", "gtk-theme": "'Adwaita'"}))
        self.assertEqual((light["bg"], light["dark"]), (T.LIGHT["bg"], False))
        dark = self.resolve(terminal="vscode", run=gsettings({"color-scheme": "'prefer-dark'"}))
        self.assertEqual(dark["bg"], T.DARK["bg"])

    def test_macos_takes_iterm_profile_and_os_darkness(self):
        look = self.resolve(platform="darwin", terminal="apple-terminal",
                            run=lambda argv, timeout=3: "Dark" if argv[0] == "defaults" else None)
        self.assertEqual((look["bg"], look["font_family"]), (T.DARK["bg"], "Menlo"))
        light = self.resolve(platform="darwin", terminal="apple-terminal")
        self.assertEqual(light["bg"], T.LIGHT["bg"])  # AppleInterfaceStyle не задан — светлая

    def test_windows_takes_windows_terminal(self):
        put(self.path("AppData/Local/Packages/Microsoft.WindowsTerminal_8wekyb3d8bbwe/LocalState/settings.json"),
            json.dumps({"defaultProfile": "{p}", "profiles": {"defaults": {"colorScheme": "Campbell Powershell"},
                                                              "list": [{"guid": "{p}"}]}}))
        look = self.resolve(platform="win32", env={"WT_SESSION": "1"})
        self.assertEqual((look["bg"], look["terminal"], look["font_family"]),
                         ("#012456", "windows-terminal", "Cascadia Mono"))
        self.assertGreaterEqual(T.contrast(look["accent"], look["bg"]), 3.0)

    def test_detect_terminal_by_environment(self):
        for env, want in (({"WT_SESSION": "x"}, "windows-terminal"), ({"TERM_PROGRAM": "iTerm.app"}, "iterm2"),
                          ({"TERM_PROGRAM": "Apple_Terminal"}, "apple-terminal"), ({"TERM_PROGRAM": "ghostty"}, "ghostty"),
                          ({"KITTY_WINDOW_ID": "1", "TERM_PROGRAM": "tmux"}, "kitty"),
                          ({"ALACRITTY_WINDOW_ID": "1"}, "alacritty"), ({"KONSOLE_VERSION": "230800"}, "konsole"),
                          ({"GNOME_TERMINAL_SCREEN": "/org/x"}, "gnome-terminal"), ({"TERM_PROGRAM": "vscode"}, "vscode"),
                          ({}, None)):
            self.assertEqual(T.detect_terminal(env), want, env)

    def test_hook_remembers_terminal_for_the_panel(self):
        path = self.path("state", "terminal.json")
        self.assertIsNone(T.remembered_terminal(path))
        self.assertEqual(T.remember_terminal({"KITTY_WINDOW_ID": "3"}, path), "kitty")
        self.assertEqual(T.remembered_terminal(path), "kitty")
        self.assertIsNone(T.remember_terminal({}, path))        # терминал не опознан — прежнюю отметку не трогаем
        self.assertEqual(T.remembered_terminal(path), "kitty")


if __name__ == "__main__":
    unittest.main()
