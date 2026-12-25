"""Страж аудитора: только чтение и без секретов. Команды здесь только разбираются, ни одна не выполняется."""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from claude_panel.guard import check_bash, decide  # noqa: E402

FORBIDDEN = {
    "запись, запуск программ, подстановки": [
        "git -C ~/p log --output=/tmp/x", "git diff --output /tmp/x", "git diff --ext-diff", "git show --textconv HEAD",
        "git -c alias.log=x log", "find ~ -delete", "ls > /tmp/x", "ls $(id)",
    ],
    "секреты": [
        "cat .env", "cat secrets.env", "cat ~/.config/backup.env", "head ~/p/.env.local", "cat ~/.bash_history",
        "cat /proc/self/environ",
    ],
    "вторая программа в той же строке": [
        "cat a & rm b", "cat a&rm b", "cat a |& tee b", "cat a >/dev/null&rm b", "ls # x\nrm b", "ls; (rm b)", "! rm b",
    ],
    "запись в файл в обход «>»": [
        "cat a >&/tmp/x", "cat a &>>/tmp/x", "cat a >| /tmp/x", "cat a <>/tmp/x", "cat a 2>&1\r", "cat a >/dev/null\r",
        "sort -uo /tmp/x a", "sort a --outp=/tmp/x", "file -C -m x",
    ],
    "чужая программа под знакомым именем или из ключа": [
        "./ls", "/tmp/ls", "~/bin/git log", "sort --compress-program=sh a", "rg --pre sh x", "rg --hostname-bin=sh x",
        "git cat-file --filters HEAD:a",
    ],
    "git, который меняет репозиторий": [
        "git branch new", "git branch -v new", "git tag v1", "git tag -a v1", "git remote add x y", "git remote remove origin",
        "git remote set-url origin y", "git remote update", "git reflog expire --all", "git reflog delete HEAD@{0}",
    ],
    "секрет, записанный по-другому": [
        "cat ~/.env|head", "cat ~/.env;ls", "cat <.env", "cat *.env", "cat a+b.env", "git show HEAD:.env",
        "cat ~/.e''nv", 'cat ~/."env"', "cat ~/.e\\nv", "cat ~/.en*", "cat ~/.e?v", "cat <.e*", "cat ~/'.e'*",
        "cat ~/{.env,x}", "cat ~/{.e,x}nv", "cat ~/{\r,.e}nv", "cat ~/.$'env'", "cat ~/.env$''", "cat ~/.${x:-env}",
        "cat ~/.git-credentials", "cat ~/.aws/config", "cat ~/.config/gh/hosts.yml", "cat ~/.docker/config.json",
        "cat ~/.zsh_history", "cat ~/p/server.pem", "cat ~/.claude.json",
    ],
    "переменные окружения: в них бывают ключи": [
        "echo $TOKEN", 'echo "$TOKEN"', "jq -n env", "jq -n '$ENV.TOKEN'", "cat /proc/1/environ", "FOO=1 ls",
    ],
}
ALLOWED = [
    "git -C ~/p log --oneline -5", "git diff --stat", "grep -ril deploy ~/claude-vault/project",
    "tail -c 150000 ~/a.jsonl", "ls ~/projects/env-tools", "cat ~/claude-vault/MEMORY.md",
    "grep -n environment ~/a.md 2>/dev/null",
    # страж стал строже, а обычная работа аудитора — нет
    "tail -c 9000 ~/.claude/projects/-home-u/aaaaaaaa.jsonl | grep -o '\"text\":\"[^\"]*\"' | tail -20",
    "ls -t ~/.claude/projects/*/*.jsonl | head -5", "grep -n deploy ~/claude-vault/project/*.md || echo none",
    "grep -n '\\.env' ~/a.md", "grep -c 'foo$' ~/a.md", 'grep -n "bar$" ~/a.md', "cat a 2>&1", "ls &>/dev/null", "wc -l < a.md",
    'git -C ~/p log --since="2 hours ago" --format="%h %s (%cr)"', "git log @{u}..HEAD", "git show HEAD:README.md",
    "git branch -vv", "git branch --list 'a*'", "git tag -l 'v*'", "git remote -v", "git remote get-url origin", "git reflog -5",
    "find ~/p -name '*.md' -newermt '2026-01-01' | sort | head", "sort -k2 -t, -n a.csv", "rg --pretty foo ~/p",
    "date -Iseconds", "/usr/bin/date +%H:%M", "jq -r '.sessions[].title' board.json", "cat ~/p/.github/workflows/test.yml",
    "cat ~/a/credentials-policy.md", "cat /proc/loadavg",
]


class Guard(unittest.TestCase):
    def test_forbidden(self):
        for kind, commands in FORBIDDEN.items():
            with self.subTest(kind):
                self.assertEqual([c for c in commands if check_bash(c) is None], [])

    def test_allowed(self):
        self.assertEqual([(c, check_bash(c)) for c in ALLOWED if check_bash(c)], [])

    def test_read_tool(self):
        self.assertIsNotNone(decide({"tool_name": "Read", "tool_input": {"file_path": "/home/u/.config/backup.env"}}))
        self.assertIsNone(decide({"tool_name": "Read", "tool_input": {"file_path": "/home/u/claude-vault/MEMORY.md"}}))

    def test_grep_tool(self):
        """У Grep имя файла бывает и в glob: поиск «=» по *.env печатает сами пароли."""
        for glob in (".env", "*.env", "**/.env.*", "{.env,x}"):
            self.assertIsNotNone(decide({"tool_name": "Grep", "tool_input": {"pattern": "=", "path": "/home/u", "glob": glob}}), glob)
        self.assertIsNone(decide({"tool_name": "Grep", "tool_input": {"pattern": "deploy", "path": "/home/u/p", "glob": "*.md"}}))

    def test_answers_fast(self):
        """Не успел ответить — хук прерывают, и команда идёт дальше без проверки: длинная строка не должна его вешать."""
        start = time.perf_counter()
        for junk in (".env", '"', "{", "/a.", "credentials.", "/proc/x", "a"):
            decide({"tool_name": "Bash", "tool_input": {"command": ("cat " + junk * 2000)[:2000]}})
            decide({"tool_name": "Grep", "tool_input": {"pattern": junk * 20_000 + "~"}})
        self.assertLess(time.perf_counter() - start, 5)


if __name__ == "__main__":
    unittest.main()
