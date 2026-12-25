"""Страж аудитора: только чтение и без секретов."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from claude_panel.guard import check_bash, decide  # noqa: E402

FORBIDDEN = [
    # запись, запуск программ, подстановки
    "git -C ~/p log --output=/tmp/x", "git diff --output /tmp/x", "git diff --ext-diff", "git show --textconv HEAD",
    "git -c alias.log=x log", "find ~ -delete", "ls > /tmp/x", "ls $(id)",
    # секреты
    "cat .env", "cat secrets.env", "cat ~/.config/backup.env", "head ~/p/.env.local", "cat ~/.bash_history",
    "cat /proc/self/environ",
]
ALLOWED = [
    "git -C ~/p log --oneline -5", "git diff --stat", "grep -ril deploy ~/claude-vault/project",
    "tail -c 150000 ~/a.jsonl", "ls ~/projects/env-tools", "cat ~/claude-vault/MEMORY.md",
    "grep -n environment ~/a.md 2>/dev/null",
]


class Guard(unittest.TestCase):
    def test_forbidden(self):
        self.assertEqual([c for c in FORBIDDEN if check_bash(c) is None], [])

    def test_allowed(self):
        self.assertEqual([(c, check_bash(c)) for c in ALLOWED if check_bash(c)], [])

    def test_read_tool(self):
        self.assertIsNotNone(decide({"tool_name": "Read", "tool_input": {"file_path": "/home/u/.config/backup.env"}}))
        self.assertIsNone(decide({"tool_name": "Read", "tool_input": {"file_path": "/home/u/claude-vault/MEMORY.md"}}))


if __name__ == "__main__":
    unittest.main()
