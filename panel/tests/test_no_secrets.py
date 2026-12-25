"""Пароль из запроса, команды или сводки Claude Code вычищен до того, как попадёт в окно, к аудитору, в другие сессии
и в лог."""
import copy
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from claude_panel import i18n  # noqa: E402

i18n.set_lang("ru")  # проверки сверяют русские строки

from claude_panel import auditor as A  # noqa: E402
from claude_panel import collector as K  # noqa: E402
from claude_panel import config as C  # noqa: E402
from claude_panel import hookprompt as H  # noqa: E402
from claude_panel.journal import scrub  # noqa: E402

PASSWORD = "Qwerty-12345"


class NoSecrets(unittest.TestCase):
    """Одна живая сессия — этот самый процесс; пароль стоит в запросе, в команде и в сводке."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="panel-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for name in ("SESSIONS_DIR", "PROJECTS_DIR"):
            p = mock.patch.object(C, name, os.path.join(self.tmp, name))
            p.start()
            self.addCleanup(p.stop)
        self.now = time.time()
        sid, stamp = "5b1f0c2e-0000-4000-8000-000000000001", datetime.fromtimestamp(self.now, timezone.utc).isoformat()
        os.makedirs(C.SESSIONS_DIR)
        with open(os.path.join(C.SESSIONS_DIR, f"{os.getpid()}.json"), "w") as f:
            json.dump({"pid": os.getpid(), "sessionId": sid, "cwd": self.tmp, "kind": "interactive", "entrypoint": "cli",
                       "status": "idle"}, f)
        d = os.path.join(C.PROJECTS_DIR, C.slug_for_cwd(self.tmp))
        os.makedirs(d)
        command = f"echo '{PASSWORD}' | sudo -S rm -rf /srv/api/cache"
        with open(os.path.join(d, sid + ".jsonl"), "w", encoding="utf-8") as f:
            for row in ({"type": "last-prompt", "lastPrompt": f"зайди по паролю {PASSWORD} и проверь выкладку api"},
                        {"type": "assistant", "timestamp": stamp, "message": {
                            "content": [{"type": "tool_use", "name": "Bash", "input": {"command": command}}]}},
                        {"type": "system", "subtype": "away_summary", "timestamp": stamp,
                         "content": f"Проверяю выкладку, пароль: {PASSWORD}"}):
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.collector = K.Collector(copy.deepcopy(C.DEFAULTS))
        self.board = self.collector.collect()

    def test_board(self):
        s = self.board["sessions"][0]
        self.assertEqual(s["last_prompt"], "зайди по паролю *** и проверь выкладку api")
        self.assertIn("rm -rf /srv/api/cache", s["recent_actions"][0]["what"])
        self.assertIn("Проверяю выкладку", s["away"]["text"])
        self.assertNotIn(PASSWORD, json.dumps(self.board))

    def test_check_for_the_auditor(self):
        """Начало этого же текста пульт пишет в лог."""
        events = K.diff_events(self.board, dict(self.board, sessions=[]))
        tick = A.compose_tick(self.board, "проверка", events, self.now - 60, self.now)
        self.assertIn("проверь выкладку api", tick)
        self.assertIn("rm -rf /srv/api/cache", tick)
        self.assertNotIn(PASSWORD, tick)

    def test_other_sessions(self):
        text = H.build("другая", self.board, [], copy.deepcopy(C.DEFAULTS), now=self.now)
        self.assertIn("проверь выкладку api", text)
        self.assertNotIn(PASSWORD, text)

    def test_huge_prompt(self):
        """Вставленный целиком файл не тормозит сводку: чистим и храним только начало."""
        next(iter(self.collector.tails.values())).last_prompt = f"пароль: {PASSWORD} " + "слово " * 50_000
        prompt = self.collector.collect()["sessions"][0]["last_prompt"]
        self.assertEqual(len(prompt), 700)
        self.assertNotIn(PASSWORD, prompt)


class Scrub(unittest.TestCase):
    """Как ни запиши пароль, наружу он не выходит; безобидный текст цел."""

    def test_every_spelling(self):
        p = "Qwerty-12"
        for t in (f"- **Пароль:** {p}", f"**Пароль:** `{p}`", f"**Пароль** — `{p}`", f"Password: **{p}**", f"| Пароль | {p} |",
                  f"| Сервис | Логин | Пароль |\n|---|---|---|\n| сайт | admin | {p} |", f"пароль от кабинета: {p}",
                  f"пароль Wi-Fi: **`{p}`**", f"пароль от роутера — {p}", f"логин/пароль: admin / {p}", f"логин и пароль admin {p}",
                  f"логин/пароль {p}", f"DB_PASSWORD={p}", f"export WA_TOKEN='{p}'", f'{{"password": "{p}"}}', f"'password': '{p}',",
                  f"https://bob:{p}@host.example/x", f"прокси bob:{p}@1.2.3.4:8000", f"echo '{p}' | sudo -S ls",
                  f"sshpass -p {p} ssh host", f"**Token:** {p}"):
            with self.subTest(t):
                self.assertNotIn(p, scrub(t))

    def test_harmless_text_is_intact(self):
        for t in ("слово «пароль» в тексте", "| Код | Назначение |", "логин и пароль от сайта, потом", "Claude Code 2.1.354",
                  "пароль от кабинета: https://site.example/kabinet", "пароль лежит в заметке reference_x", "MAX_TOKENS=4096",
                  "логин через Google", "забыл пароль, помоги"):
            with self.subTest(t):
                self.assertEqual(scrub(t), t)


if __name__ == "__main__":
    unittest.main()
