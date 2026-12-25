"""Аудитор: промпт, права, команда запуска и текст «тика», который панель вставляет в его ввод."""
import json
import os
import re
import sys
from datetime import datetime

from . import config as C
from . import i18n
from .collector import cut, fmt_dur, short_path, status_word, AGENT_WORDS
from .i18n import tr

PROMPT_TEMPLATE = os.path.join(C.APP_DIR, "auditor", "prompt.md")        # русский — исходный
PROMPT_TEMPLATE_EN = os.path.join(C.APP_DIR, "auditor", "prompt.en.md")


def prompt_template():
    """Промпт аудитора на языке интерфейса: аудитор пишет замечания и факты на том же языке."""
    if i18n.lang() == "en" and os.path.exists(PROMPT_TEMPLATE_EN):
        return PROMPT_TEMPLATE_EN
    return PROMPT_TEMPLATE

RISKY = [
    r"--go\b", r"IG_STORIES_GO", r"armed[\"']?\s*[:=]\s*true", r"\bdeploy", r"git\s+push",
    r"graph\.(facebook|instagram)\.com", r"-X\s*(POST|DELETE|PUT)\b", r"systemctl\s+(restart|stop)",
    r"rm\s+-rf?\b", r"\.env\b", r"\bsec\s+(show|get|print|cat)\b", r"DROP\s+TABLE|TRUNCATE", r"\bpublish",
    r"git\s+commit", r"scp\s",
]
RISKY_RE = re.compile("|".join(RISKY), re.I)


def risky_re(cfg=None):
    """Общий список + свои шаблоны из auditor.risky_extra (например, вход на свой прод-сервер)."""
    extra = [str(x) for x in ((cfg or C.load_config())["auditor"].get("risky_extra") or []) if x]
    if not extra:
        return RISKY_RE
    try:
        return re.compile("|".join(RISKY + extra), re.I)
    except re.error:
        return RISKY_RE


def write_files():
    """Сгенерировать промпт и настройки аудитора в RUN_DIR (пути подставляются)."""
    C.ensure_run_dir()
    with open(prompt_template(), encoding="utf-8") as f:
        text = f.read()
    cfg = C.load_config()
    text = (text.replace("{BOARD_TXT}", C.BOARD_TXT).replace("{BOARD_JSON}", C.BOARD_JSON)
            .replace("{AUDIT_JSON}", C.AUDIT_JSON).replace("{DELTA_TXT}", C.DELTA_TXT)
            .replace("{REVIEW_DIR}", C.REVIEW_DIR).replace("{JOURNAL_AUTO}", C.jpath(cfg, "auto"))
            .replace("{JOURNAL_SESSIONS}", C.jpath(cfg, "sessions"))
            .replace("{VAULT_PROJECT}", os.path.dirname(C.jpath(cfg, "auto")))
            .replace("{UNSYNCED_MIN}", str(cfg["journal"]["unsynced_min"])))
    C.write_atomic(C.AUDITOR_PROMPT, text)
    guard_cmd = f"{sys.executable} {os.path.join(C.APP_DIR, 'bin', 'claude-panel')} guard"
    settings = {
        # Пользовательские настройки пользователя аудитору НЕ грузятся (--setting-sources=): ни его allow-правила
        # (curl, python3, ssh…), ни его хуки. Всё, что можно аудитору, — здесь.
        "permissions": {
            "defaultMode": "dontAsk",   # всё, что не разрешено явно и требует спроса, — сразу отказ
            "allow": [
                f"Edit(/{C.AUDIT_JSON})",   # единственный файл, который аудитор может писать
                f"Read(/{C.RUN_DIR}/**)",
                "Read(~/.claude/projects/**)",
                # папка заметок: «~/…» как есть, абсолютный путь в правилах Claude Code пишется с «//»
                f"Read({C.VAULT_DIR if C.VAULT_DIR.startswith('~') else '/' + os.path.abspath(C.VAULT_DIR)}/**)",
            ],
            "deny": [
                "WebFetch", "WebSearch", "Agent", "Task", "NotebookEdit", "SendMessage", "Skill", "mcp__*",
                f"Edit(/{C.RUN_DIR}/board*)", f"Edit(/{C.RUN_DIR}/auditor-*)", f"Edit(/{C.RUN_DIR}/panel*)",
                "Read(~/**/.env)", "Read(~/**/.env.*)", "Read(~/.secrets/**)", "Read(~/.ssh/**)",
                "Read(~/.claude/.credentials.json)", "Read(~/.claude/settings.local.json)",
            ],
        },
        # страж срабатывает раньше правил: Write/Edit — только audit.json, Bash — только чтение
        "hooks": {
            "PreToolUse": [{
                "matcher": "Write|Edit|MultiEdit|NotebookEdit|Bash|Read|Grep|Glob|WebFetch|WebSearch|Agent|Task|SendMessage|Skill|mcp__.*",
                "hooks": [{"type": "command", "command": guard_cmd, "timeout": 10}],
            }],
        },
        "language": "russian",
        "theme": "dark",
    }
    C.write_atomic(C.AUDITOR_SETTINGS, json.dumps(settings, ensure_ascii=False, indent=1))


def is_trust_dialog(text):
    """На экране терминала аудитора — вопрос о доверии к папке? Пробелы и регистр не сравниваем: TUI ставит слова
    курсором, а сами слова меняются между версиями Claude Code (2.1.353: «Trust this folder?» и «enter to confirm» вместо
    «Accessing workspace:» и «Enter to confirm»). Из-за одной заглавной буквы аудитор переставал запускаться."""
    flat = re.sub(r"\s+", "", text or "").lower()
    return ("trustthisfolder" in flat or "accessingworkspace" in flat
            or ("no,exit" in flat and "entertoconfirm" in flat))


def context_tokens(path, tail_kb=512):
    """Размер контекста сессии в токенах — по usage последнего ответа в конце переписки. 0 — узнать не вышло."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - tail_kb * 1024))
            lines = f.read().split(b"\n")
    except (OSError, TypeError):
        return 0
    for ln in reversed(lines):
        if b'"usage"' not in ln:
            continue
        try:
            u = json.loads(ln)["message"]["usage"]
            return sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return 0


def argv(cfg):
    a = cfg["auditor"]
    cmd = [os.path.expanduser(a["claude_bin"]),
           "--name", C.AUDITOR_NAME,
           "--append-system-prompt-file", C.AUDITOR_PROMPT,
           "--settings", C.AUDITOR_SETTINGS,
           "--setting-sources=",          # без user/project/local настроек пользователя
           "--permission-mode", "dontAsk",
           "--tools", "Read,Grep,Glob,Write,Edit,Bash",
           "--strict-mcp-config"]
    # RUN_DIR не передаём через --add-dir: с Claude Code 2.1.35x на него выскакивает второй диалог доверия
    # («Adding a new directory»), и аудитор висит на нём. Доступ к RUN_DIR дают allow-правила в write_files().
    if a.get("model"):
        cmd += ["--model", a["model"]]
    if a.get("effort"):
        cmd += ["--effort", a["effort"]]
    cmd += list(a.get("extra_args") or [])
    return cmd


def env():
    e = {k: v for k, v in os.environ.items()
         if not (k.startswith("CLAUDE") or k in ("NoDefaultCurrentDirectoryInExePath",))}
    e[C.AUDITOR_ENV] = "1"
    e["TERM"] = "xterm-256color"
    e["COLORTERM"] = "truecolor"
    return [f"{k}={v}" for k, v in e.items()]


def risky_steps(board, since):
    out = []
    rx = risky_re()
    for s in board["sessions"]:
        for act in s.get("recent_actions", []):
            if (act.get("ts") or 0) > since and rx.search(act.get("what", "")):
                out.append(f"«{cut(s['title'], 30)}» [{s['short']}]: {cut(act['what'], 150)}")
    return out[-6:]


def session_line(s, now):
    st = status_word(s)
    dur = fmt_dur(now - s["status_since"]) if s.get("status_since") else ""
    line = f"«{cut(s['title'], 45)}» [{s['short']} pid {s['pid']}] {st} {dur}"
    if s.get("repo"):
        line += tr("; правит {a}", a=short_path(s['repo']))
    if s.get("agents"):
        line += tr("; агенты: ") + ", ".join(f"{a['type']} «{cut(a['desc'], 25)}» {AGENT_WORDS.get(a['state'], a['state'])}"
                                         for a in s["agents"][:3])
    if s.get("last_prompt"):
        line += tr("; запрос: «{a}»", a=cut(s['last_prompt'], 60))
    return line


def build_delta(board, since, now, closed=(), last_facts=(), limit_kb=8):
    """Новые реплики пользователя и Claude и отчёты агентов с прошлого тика — в DELTA_TXT, для летописи фактов.
    Вернёт число реплик (0 — файл не нужен). closed — сессии, закрывшиеся с прошлого тика (их уже нет в board)."""
    blocks, n = [], 0
    for s in list(board.get("sessions", [])) + list(closed):
        rows = []
        for m in s.get("msgs") or []:
            if (m.get("ts") or 0) > since:
                lim = 300 if m.get("who") == C.USER_LABEL else 600
                rows.append((m["ts"], f"{datetime.fromtimestamp(m['ts']):%H:%M} {m['who']}: {cut(m.get('text'), lim)}"))
        for a in s.get("agents") or []:
            if a.get("ended") and a["ended"] > since and a.get("state") in ("done", "failed", "killed", "blocked"):
                word = AGENT_WORDS.get(a["state"], a["state"])
                rows.append((a["ended"], tr("{a:%H:%M} агент {b} «{c}» — {word}: {d}",
                                            a=datetime.fromtimestamp(a['ended']), b=a['type'], c=cut(a.get('desc'), 50), word=word, d=cut(a.get('report') or '', 600))))
        if rows:
            rows.sort()
            n += len(rows)
            blocks.append((f"## «{cut(s.get('title'), 60)}» [{s.get('short') or str(s.get('sid', ''))[:8]}]",
                           [r for _, r in rows]))
    if not n:
        return 0
    head = [tr("# Новые реплики с {a:%d.%m %H:%M} по {b:%H:%M}",
               a=datetime.fromtimestamp(since), b=datetime.fromtimestamp(now))]
    tail = ["", tr("# Последние строки летописи (эти факты уже записаны — не повторяй)")] + (list(last_facts) or [tr("(пусто)")])
    limit = limit_kb * 1024

    def render():
        out = list(head)
        for h, rows in blocks:
            out += ["", h] + rows
        return "\n".join(out + tail) + "\n"
    text = render()
    while len(text.encode()) > limit:
        # не влезает — выкидываем самые старые реплики самой длинной сессии
        h, rows = max(blocks, key=lambda b: len(b[1]))
        if len(rows) <= 1:
            break
        rows.pop(0)
        text = render()
    C.ensure_run_dir()
    C.write_atomic(C.DELTA_TXT, text)
    return n


def compose_tick(board, reason, events, since, now, extra=None):
    """Одна строка (без переводов строк — чтобы Enter не отправил сообщение по частям).
    extra: delta_n, reviews [(title, sid8, path)], unsynced [(id, body)], dropped [ids], delivered [ids]."""
    extra = extra or {}
    parts = [tr("[ТИК АУДИТА {a:%H:%M} · {reason}]", a=datetime.fromtimestamp(now), reason=reason)]
    if events:
        parts.append(tr("События: ") + cut("; ".join(events), 600))
    if extra.get("delta_n"):
        parts.append(tr("Новые реплики и отчёты агентов ({a}): {b} — прочитай и выпиши факты в facts.",
                        a=extra['delta_n'], b=C.DELTA_TXT))
    if extra.get("reviews"):
        parts.append(tr("Оборвавшиеся сессии к разбору (незакрытое → facts, вид «незакрыто»): ") + "; ".join(
            f"«{cut(t, 40)}» [{sid}] {p}" for t, sid, p in extra["reviews"]))
    if extra.get("unsynced"):
        parts.append(tr("Не перенесены в память дольше срока — сверь со столами и open_tasks: ") + cut("; ".join(
            f"#{i} {cut(b, 90)}" for i, b in extra["unsynced"]), 700))
    if extra.get("dropped"):
        parts.append(tr("Сняты пультом по давности (>1 ч без изменений), не возвращай без нового факта: ")
                     + ", ".join(extra["dropped"][:10]))
    if extra.get("delivered"):
        parts.append(tr("Уже показаны в своей сессии (после этого там был ответ) — сними, если нового нет: ")
                     + ", ".join(extra["delivered"][:10]))
    risky = risky_steps(board, since)
    if risky:
        parts.append(tr("Рискованные шаги с прошлой проверки: ") + cut("; ".join(risky), 700))
    if board["warnings"]:
        parts.append(tr("Предупреждения панели: ") + cut("; ".join(w["text"] for w in board["warnings"]), 400))
    lines = [session_line(s, now) for s in board["sessions"]]
    parts.append(tr("Сессии: ") + (cut(" ¦ ".join(lines), 900) if lines else tr("нет")))
    parts.append(tr("Подробно: {a}. Перепиши {b} (items, facts, carried) и ответь одной строкой.",
                    a=C.BOARD_JSON, b=C.AUDIT_JSON))
    msg = " ".join(parts)
    return " ".join(msg.split())  # никаких \n и \r внутри
