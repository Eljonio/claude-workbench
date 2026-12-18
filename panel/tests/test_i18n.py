"""Язык интерфейса: у каждой строки есть английский перевод с теми же подстановками, язык берётся из окружения,
конфига и системы, множественное число и слова состояний следуют языку."""
import ast
import glob
import os
import string
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from claude_panel import i18n  # noqa: E402

SOURCES = sorted(glob.glob(os.path.join(ROOT, "claude_panel", "*.py"))) + [os.path.join(ROOT, "bin", "claude-panel")]


def source_keys():
    """Все строки, которые код отдаёт в tr(), plural() и Words()."""
    keys = {}
    for path in SOURCES:
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name == "tr":
                args = node.args[:1]
            elif name == "plural":
                args = node.args[1:4]
            elif name == "Words" and node.args and isinstance(node.args[0], ast.Dict):
                args = node.args[0].values
            else:
                continue
            for a in args:
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    keys.setdefault(a.value, os.path.basename(path))
    return keys


def fields(text):
    return sorted({f[1].split("!")[0].split(":")[0] for f in string.Formatter().parse(text) if f[1]})


class Dictionary(unittest.TestCase):
    def test_every_string_has_translation(self):
        missing = [f"{where}: {key!r}" for key, where in source_keys().items() if key not in i18n.EN]
        self.assertEqual(missing, [])

    def test_no_stale_translations(self):
        self.assertEqual(sorted(set(i18n.EN) - set(source_keys())), [])

    def test_placeholders_match(self):
        bad = [k for k, v in i18n.EN.items() if "{" in k and fields(k) != fields(v)]
        self.assertEqual(bad, [])

    def test_translations_have_no_cyrillic(self):
        bad = [k for k, v in i18n.EN.items() if any("а" <= c.lower() <= "я" or c in "ёЁ" for c in v)]
        self.assertEqual(bad, [])


class Language(unittest.TestCase):
    def tearDown(self):
        i18n.set_lang("ru")

    def test_detect_order(self):
        self.assertEqual(i18n.detect("ru", env={"CLAUDE_PANEL_LANG": "en", "LANG": "ru_RU.UTF-8"}), "en")
        self.assertEqual(i18n.detect("en", env={"LANG": "ru_RU.UTF-8"}), "en")
        self.assertEqual(i18n.detect("auto", env={"LANG": "ru_RU.UTF-8"}), "ru")
        self.assertEqual(i18n.detect(None, env={"LANG": "en_US.UTF-8"}), "en")
        self.assertEqual(i18n.detect(None, env={"LANGUAGE": "ru:en", "LANG": "en_US.UTF-8"}), "ru")
        self.assertEqual(i18n.detect(None, env={"LANG": "de_DE.UTF-8"}), "en")
        self.assertEqual(i18n.detect(None, env={"LANG": "C.UTF-8"}, sys_locale="Russian_Russia"), "ru")
        self.assertEqual(i18n.detect(None, env={}, sys_locale=""), "en")

    def test_tr_and_plural(self):
        i18n.set_lang("ru")
        self.assertEqual(i18n.tr("замечаний: {n}", n=3), "замечаний: 3")
        self.assertEqual([i18n.plural(n, "{n} ждёт тебя", "{n} ждут тебя", "{n} ждут тебя").format(n=n) for n in (1, 2, 5, 21)],
                         ["1 ждёт тебя", "2 ждут тебя", "5 ждут тебя", "21 ждёт тебя"])
        i18n.set_lang("en")
        self.assertEqual(i18n.tr("замечаний: {n}", n=3), "notes: 3")
        self.assertEqual(i18n.plural(2, "{n} ждёт тебя", "{n} ждут тебя", "{n} ждут тебя").format(n=2), "2 waiting for you")
        self.assertEqual(i18n.tr("строка без перевода"), "строка без перевода")

    def test_words_follow_language(self):
        from claude_panel.collector import STATUS_WORDS, fmt_dur
        i18n.set_lang("en")
        self.assertEqual(STATUS_WORDS["idle"], "waiting for you")
        self.assertEqual(STATUS_WORDS.get("нет такого", "x"), "x")
        self.assertEqual(fmt_dur(3700), "1 h 1 min")
        i18n.set_lang("ru")
        self.assertEqual(STATUS_WORDS["idle"], "ждёт тебя")
        self.assertEqual(fmt_dur(3700), "1 ч 1 мин")


if __name__ == "__main__":
    unittest.main()
