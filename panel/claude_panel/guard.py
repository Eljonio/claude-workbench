"""PreToolUse-страж сессии аудитора. Срабатывает ДО правил разрешений (exit 2 = запрет, даже если что-то разрешено).

Аудитору можно:
  * Write/Edit/MultiEdit — только audit.json;
  * Bash — только чтение: ls/cat/head/tail/grep/wc/stat/find/du/date/git (log|status|show|diff|…), без записи и сети;
  * Read/Grep/Glob — всё, кроме секретов.

Разобрать команду точно как оболочка страж не может, поэтому сомнительное запрещает: лишний отказ стоит аудитору одной
попытки, а пропуск — чужой команды от его имени.
"""
import json
import os
import re
import shlex
import sys

from . import config as C
from .i18n import tr

SECRET_RE = re.compile(
    r"((?<!\\)\.env(\.[^/\s]*)?|/proc/[^/\s]+/[^/\s]*|"   # любое имя на .env и .env.*; «\.env» — это уже поиск по тексту
    r"(^|[/\s\"'=:,{}<*?\]])(\.envrc|environ|\.secrets|\.ssh|id_rsa|id_ed25519|id_ecdsa|\.gnupg|vault\.age|"
    r"[\w.\-]*credentials(\.json)?|[\w.\-]+\.(pem|p12|pfx|kdbx)|\.netrc|\.pgpass|\.npmrc|\.pypirc|\.aws|\.kube|"
    r"\.docker/config\.json|gh/hosts\.yml|\.claude\.json|settings\.local\.json|\.\w+_history|fish_history))"
    r"(/|$|[\s\"';|&<>,}*?])", re.I)
READ_CMDS = {"ls", "cat", "head", "tail", "grep", "egrep", "rg", "wc", "stat", "find", "du", "date", "file", "sort",
             "cut", "tr", "jq", "basename", "dirname", "realpath", "readlink", "pwd", "echo", "true", "diff",
             "column", "nl", "tac", "zcat"}
GIT_READ = {"log", "status", "show", "diff", "rev-parse", "branch", "ls-files", "blame", "shortlog", "describe", "tag",
            "remote", "reflog", "cat-file", "ls-tree", "whatchanged"}
FIND_BAD = {"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprint0", "-fprintf", "-fls"}
# ключи, с которыми программа для чтения пишет в файл или запускает другую; длинные ключи можно сокращать, короткие — склеивать
BAD_FLAGS = {"sort": re.compile(r"-[^-]*o|--o|--co"), "rg": re.compile(r"--(pre|hostname-bin)(=|$)"),
             "file": re.compile(r"-[^-]*C|--co"), "date": re.compile(r"-[uR]*s|--s")}
# единственные разрешённые перенаправления: в /dev/null и одного потока в другой. Здесь и ниже — [ \t\n], а не \s: для
# оболочки «\r» и неразрывный пробел — обычные буквы, и «2>&1\r» — это запись в файл «1\r»
QUIET_RE = re.compile(r"(?:\d*|&)>>?[ \t]*/dev/null(?=[ \t\n;|&]|$)|\d*>&\d(?=[ \t\n;|&]|$)")
QUOTED_RE = re.compile(r"'([^']*)'|\"((?:\\.|[^\"\\])*)\"|\\(.)", re.S)
# что оболочка развернёт сама, а страж не увидит: переменные, скобки, {a,b}, шаблон в скрытом имени (~/.e* — это и .env)
EXPANDS_RE = re.compile(r"[$()]|\{[^{} \t\n]*(?:,|\.\.)|(?:^|[\s/=:,<])\.[^/ \t\n]*[*?\[]")


def _real(p):
    try:
        return os.path.realpath(os.path.expanduser(p))
    except (TypeError, ValueError):
        return ""


def _allowed_edit_targets():
    return {_real(C.AUDIT_JSON)}


def _bare(cmd):
    """Команда без кавычек: «.e''nv» и «.e\\nv» для программы — тот же .env. Служебные знаки из кавычек — «_»: там это просто
    буквы. Знак $ в двойных кавычках действует, если он не последний."""
    def plain(m):
        text = m[m.lastindex]
        if m.lastindex == 2 and "$" in text[:-1]:
            return "$"
        return re.sub(r"[*?\[\]{}()$\s]", "_", text)
    return QUOTED_RE.sub(plain, cmd)


def check_bash(cmd):
    """None — можно; строка — причина запрета."""
    if not cmd or len(cmd) > 2000:
        return tr("слишком длинная или пустая команда")
    bare = _bare(cmd)
    if SECRET_RE.search(cmd) or SECRET_RE.search(bare):
        return tr("секреты не читаем")
    if re.search(r"`|\$\(|<\(|>\(", cmd):
        return tr("подстановки команд запрещены")
    if EXPANDS_RE.search(bare):
        return tr("переменные, скобки и шаблоны в скрытых именах запрещены — напиши путь целиком, шаблон поиска возьми в кавычки")
    cmd = QUIET_RE.sub(" ", cmd)
    if ">" in cmd:
        return tr("запись в файлы через > запрещена")
    parts = re.split(r"[;|&\n]", cmd)  # кавычки не в счёт: лишний кусок не пройдёт проверку, а пропустить программу нельзя
    for part in parts:
        part = part.strip()
        if not part:
            continue
        try:
            words = shlex.split(part)
        except ValueError:
            return tr("не разобрал команду")
        while words and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0]):
            return tr("переменные окружения в команде запрещены")
        if not words:
            continue
        where, prog = os.path.split(words[0])
        if where not in ("", "/bin", "/usr/bin") or (prog != "git" and prog not in READ_CMDS):
            return tr("«{prog}» не входит в список команд только для чтения", prog=words[0])
        if prog == "git":
            args = words[1:]
            while args and args[0] in ("-C", "-c", "--no-pager", "--git-dir", "--work-tree"):
                if args[0] == "-c":
                    return tr("git -c запрещён")
                args = args[2:] if args[0] in ("-C", "--git-dir", "--work-tree") else args[1:]
            if not args or args[0] not in GIT_READ:
                return tr("git {a} — только чтение (log/status/show/diff/…)", a=args[0] if args else '')
            if any(a.split("=", 1)[0] in ("--output", "--ext-diff", "--textconv", "--filters") for a in args[1:]):
                return tr("git --output пишет в файл, --ext-diff, --textconv и --filters запускают программы")
            if not _git_only_lists(args[0], args[1:]):
                return tr("git branch/tag/remote/reflog — только просмотр")
            continue
        if prog == "find" and any(w in FIND_BAD for w in words):
            return tr("find только для поиска, без -exec/-delete")
        bad = next((w for w in words[1:] if prog in BAD_FLAGS and BAD_FLAGS[prog].match(w)), None)
        if bad:
            return tr("{prog} {flag} пишет в файл или запускает программу", prog=prog, flag=bad)
        if prog == "jq" and any(re.search(r"\$ENV\b|(?<![.\w\"-])env\b", w) for w in words[1:]):
            return tr("секреты не читаем")  # окружение аудитора — это и ключи, которые в нём лежат
    return None


def _git_only_lists(sub, args):
    """branch, tag, remote и reflog без лишних слов показывают список, а с именем — создают, удаляют и меняют."""
    names = [a for a in args if not a.startswith("-")]
    if sub == "reflog":
        return names[:1] not in (["expire"], ["delete"], ["drop"], ["write"])
    if sub not in ("branch", "tag", "remote"):
        return True
    if any(a.startswith("-") and a not in ("-a", "-v", "-vv", "-r", "--list", "-l") for a in args):
        return False
    return not names or (names[0] == "get-url" if sub == "remote" else "--list" in args or "-l" in args)


def decide(data):
    tool = data.get("tool_name") or ""
    inp = data.get("tool_input") or {}
    if tool == "Write":
        if _real(inp.get("file_path", "")) == _real(C.AUDIT_JSON):
            return None
        return tr("Write разрешён только для {a}", a=C.AUDIT_JSON)
    if tool in ("Edit", "MultiEdit"):
        if _real(inp.get("file_path", "")) in _allowed_edit_targets():
            return None
        return tr("Edit разрешён только для {a}", a=C.AUDIT_JSON)
    if tool == "NotebookEdit":
        return tr("NotebookEdit запрещён")
    if tool == "Bash":
        return check_bash(str(inp.get("command", "")))
    if tool in ("Read", "Grep", "Glob"):
        if SECRET_RE.search(" ".join(str(inp.get(k) or "") for k in ("file_path", "path", "glob", "pattern"))):
            return tr("секреты не читаем")
        return None
    if tool.startswith("mcp__") or tool in ("WebFetch", "WebSearch", "Agent", "Task", "SendMessage", "Skill"):
        return tr("{tool} аудитору запрещён", tool=tool)
    return None


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        sys.stderr.write(tr("Пульт: не разобрал запрос инструмента — запрещено.\n"))
        sys.exit(2)
    reason = decide(data)
    if reason:
        sys.stderr.write(tr("Пульт: запрещено аудитору — {reason}.\n", reason=reason))
        sys.exit(2)
    sys.exit(0)
