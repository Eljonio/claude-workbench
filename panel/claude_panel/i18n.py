"""Язык интерфейса. Строки в коде — русские, они же ключи; английский — словарь EN.
Язык: переменная CLAUDE_PANEL_LANG → "lang" в разделе panel config.json ("auto" | "ru" | "en") → язык системы
(русский язык системы — русский интерфейс, любой другой — английский)."""
import locale
import os
import sys

LANGS = ("ru", "en")
_lang = None


def system_locale(env=None, platform=None):
    env = os.environ if env is None else env
    platform = platform or sys.platform
    for key in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):  # порядок gettext
        v = (env.get(key) or "").split(":")[0]
        if v and v not in ("C", "POSIX") and not v.startswith("C."):
            return v
    try:
        if platform == "win32":
            import ctypes
            return locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
        return locale.getlocale()[0] or ""
    except Exception:
        return ""


def detect(cfg_lang=None, env=None, sys_locale=None):
    env = os.environ if env is None else env
    for v in (env.get("CLAUDE_PANEL_LANG"), cfg_lang):
        v = (v or "").strip().lower()[:2]
        if v in LANGS:
            return v
    loc = system_locale(env) if sys_locale is None else sys_locale
    return "ru" if (loc or "").lower().startswith(("ru", "russian")) else "en"


def lang():
    global _lang
    if _lang is None:
        try:
            from . import config as C
            cfg = C.load_config()["panel"].get("lang")
        except Exception:
            cfg = None
        _lang = detect(cfg)
    return _lang


def set_lang(code=None):
    """Задать язык явно (тесты, перечитывание конфига); None — определить заново при следующем обращении."""
    global _lang
    _lang = code if code in LANGS else None


def tr(text, **kw):
    s = EN.get(text, text) if lang() == "en" else text
    return s.format(**kw) if kw else s


def plural(n, one, few, many):
    """1 сессия · 2 сессии · 5 сессий; по-английски — 1 session · 2 sessions."""
    if lang() == "en":
        return tr(one if abs(n) == 1 else many)
    n10, n100 = abs(n) % 10, abs(n) % 100
    if n10 == 1 and n100 != 11:
        return one
    if 2 <= n10 <= 4 and not 12 <= n100 <= 14:
        return few
    return many


class Words(dict):
    """Словарь слов, который отдаёт значение на языке интерфейса в момент обращения."""

    def __getitem__(self, key):
        return tr(dict.__getitem__(self, key))

    def get(self, key, default=None):
        return tr(dict.__getitem__(self, key)) if key in self else default


EN = {
    "работает": "working",
    "ждёт тебя": "waiting for you",
    "ждёт ответа": "needs an answer",
    "фоновая команда": "background command",
    "нужно разрешение": "needs permission",
    "задал вопрос": "asked a question",
    "открыт диалог": "dialog open",
    "просит сеть": "asks for network",
    "запрос воркера": "worker request",
    "молчит": "silent",
    "готово": "done",
    "упал": "failed",
    "остановлен": "stopped",
    "ждёт ввода": "waiting for input",
    "закончил": "finished",
    "{d} д {h} ч": "{d} d {h} h",
    "<1 мин": "<1 min",
    "{m} мин": "{m} min",
    "{h} ч {m} мин": "{h} h {m} min",
    "{h} ч": "{h} h",
    "Пульт Claude · {a} · сессий: {b}": "Claude Panel · {a} · sessions: {b}",
    "Агент «{a}» {b} {c} назад{more}, а ответа в чате нет":
        "Agent “{a}” {b} {c} ago{more}, but there is no reply in the chat",
    "сессия «{a}» закрыта (последний запрос: «{b}»)": "session “{a}” closed (last request: “{b}”)",
    "Один чат открыт в {a} терминалах (pid {pids}) — ответы перемешаются, закрой лишний":
        "One chat is open in {a} terminals (pid {pids}) — replies will get mixed up, close the extra one",
    " (+ещё {a})": " (+{a} more)",
    "агент {a} «{b}» в сессии «{c}» — {d}": "agent {a} “{b}” in session “{c}” — {d}",
    "    запрос: «{a}»": "    request: “{a}”",
    "    агент {a} «{b}»: {c} {when}": "    agent {a} “{b}”: {c} {when}",
    "{a} правят одновременно: {b}": "{a} is being edited at the same time by: {b}",
    "{a} назад": "{a} ago",
    "сессия": "session",
    "{a} правит ещё {b}": "{a} is also being edited by {b}",
    "дубль чата: ": "duplicate chat: ",
    "конфликт: ": "conflict: ",
    "агент {a}": "agent {a}",
    "Этот чат открыт ещё в терминале: pid {a}": "This chat is also open in another terminal: pid {a}",
    "Пользователь": "User",
    "{file}: раздел {section} — не объект": "{file}: section {section} is not an object",
    "Пульт Claude": "Claude Panel",
    "правит {place}": "editing {place}",
    "замечаний: {n} · {when}": "notes: {n} · {when}",
    "замечаний: {n}": "notes: {n}",
    "замечаний нет": "no notes",
    "ещё не проверял": "not checked yet",
    " · проверка {when}": " · checked {when}",
    "{d:%d.%m %H:%M}": "{d:%Y-%m-%d %H:%M}",
    " · событий в очереди: {n}": " · events queued: {n}",
    "сессий нет": "no sessions",
    "молчит {dur}": "silent {dur}",
    "работает {when}": "running {when}",
    "{word} {dur} назад": "{word} {dur} ago",
    "ждёт": "idle",
    "проверяет…": "checking…",
    "ждёт ответа в диалоге": "waiting for an answer in a dialog",
    "запускается…": "starting…",
    "не запустился — ждёт ответа в своём окне": "did not start: it waits for an answer in its window",
    "аудитор:": "auditor:",
    "аудитор: контекст {n} тыс. токенов — начинаю с чистого": "auditor: context is {n}k tokens, starting afresh",
    "Аудитор сессий Claude не запустился": "The session auditor did not start",
    "Открой пульт и ответь в окне аудитора внизу.": "Open the panel and answer in the auditor's window at the bottom.",
    "{n} работает": "{n} working",
    "{n} работают": "{n} working",
    "{n} ждёт тебя": "{n} waiting for you",
    "{n} ждут тебя": "{n} waiting for you",
    "Развернуть пульт": "Expand the panel",
    "Убрать пульт с экрана (он продолжит работать)\nВернуть: Ctrl+Alt+P":
        "Hide the panel (it keeps running)\nBring it back: Ctrl+Alt+P",
    "Свернуть в полоску у края экрана": "Collapse to a strip at the screen edge",
    "Аудитор": "Auditor",
    "Попросить аудитора проверить сессии прямо сейчас": "Ask the auditor to check the sessions right now",
    "проверить": "check",
    "Перезапустить аудитора": "Restart the auditor",
    "аудитор закрыт": "auditor closed",
    "Запустить аудитора заново": "Start the auditor again",
    "запустить": "start",
    "Пульт закреплён: развёрнутые окна заканчиваются у его края.\nНажмите — будет снова висеть поверх окон":
        "The panel is pinned: maximized windows end at its edge.\nClick to let it float above windows again",
    "Закрепить: развёрнутые окна не будут уходить под пульт": "Pin: maximized windows will not go under the panel",
    "открытых сессий Claude нет": "no open Claude sessions",
    "Перейти к окну этого терминала": "Go to this terminal window",
    "не удалось переключить окно: {e}": "could not switch to the window: {e}",
    "общее": "general",
    "не удалось записать в конфиг: {e}": "could not write the config: {e}",
    "● вкл": "● on",
    "○ выкл": "○ off",
    "Аудитор включён — нажмите, чтобы выключить": "The auditor is on — click to turn it off",
    "Аудитор выключен — нажмите, чтобы включить": "The auditor is off — click to turn it on",
    "выключен": "off",
    "Показать терминал аудитора (сам аудитор работает и без него)":
        "Show the auditor's terminal (the auditor works without it too)",
    "Убрать терминал аудитора; сам аудитор продолжит работать":
        "Hide the auditor's terminal; the auditor keeps working",
    "закрыт": "closed",
    "ручная проверка": "manual check",
    "события": "events",
    "разбор оборвавшихся сессий": "review of interrupted sessions",
    "сверка летописи с памятью": "reconciling the fact log with memory",
    "плановая проверка": "scheduled check",
    "стартовая проверка": "startup check",
    "пульт запущен, pid": "panel started, pid",
    "пульт закрыт": "panel closed",
    "вид:": "look:",
    "старт аудитора:": "auditor start:",
    "аудитор pid": "auditor pid",
    "аудитор завершился, код": "auditor exited, code",
    "тик аудитору:": "tick to the auditor:",
    "пульт скрыт": "panel hidden",
    "пульт показан": "panel shown",
    "вид сменился:": "look changed:",
    "аудитор не вышел по SIGTERM за 5 с — SIGKILL": "the auditor did not exit on SIGTERM within 5 s — SIGKILL",
    "аудитор: диалог доверия за 120 с не распознан — отвечать не стал":
        "auditor: the trust dialog was not recognised within 120 s — did not answer it",
    "аудитор не запустился:": "the auditor failed to start:",
    "пульт уже запущен": "the panel is already running",
    "закрепить пульт не удалось:": "could not pin the panel:",
    "пульт закреплён": "panel pinned",
    "пульт откреплён": "panel unpinned",
    "летопись: +{a} факт(ов)": "fact log: +{a} fact(s)",
    "летопись: {n} факт(ов) уже в памяти — [x]": "fact log: {n} fact(s) already in memory — [x]",
    "летопись:": "fact log:",
    "сессий Claude не осталось — закрываюсь": "no Claude sessions left — closing",
    "аудитор включён": "auditor on",
    "аудитор выключен": "auditor off",
    "окно аудитора показано": "auditor window shown",
    "окно аудитора скрыто": "auditor window hidden",
    "журнал: оборвались без SessionEnd:": "journal: interrupted without SessionEnd:",
    "аудитор: подтверждаю доверие к домашней папке в своём терминале":
        "auditor: confirming trust for the home folder in its own terminal",
    "нет X-экрана": "no X screen",
    "окно не найдено — сессия, видимо, в неактивной вкладке":
        "window not found — the session is probably in an inactive tab",
    "окон с таким названием несколько — выбрал по порядку открытия":
        "several windows share this title — picked by opening order",
    "окон с таким названием несколько — выбор приблизительный":
        "several windows share this title — the pick is approximate",
    "цвета": "colours",
    "палитра": "palette",
    "шрифт": "font",
    "сигнальные": "signal colours",
    "оформление GNOME": "GNOME appearance",
    "оформление macOS": "macOS appearance",
    "оформление Windows": "Windows appearance",
    "оформление KDE": "KDE appearance",
    "янтарный и красный пульта, проверены на этом фоне": "the panel's amber and red, checked against this background",
    "профиль GNOME Terminal": "GNOME Terminal profile",
    "профиль Konsole": "Konsole profile",
    "профиль iTerm2": "iTerm2 profile",
    "профиль Terminal.app": "Terminal.app profile",
    "конфиг Ghostty": "Ghostty config",
    "Tango (запасная)": "Tango (fallback)",
    "фон {a} · текст {b} · «ждёт тебя» {c} · «беда» {d}":
        "background {a} · text {b} · “waiting for you” {c} · “trouble” {d}",
    "шрифт {a} {b:g} · терминал: {c}": "font {a} {b:g} · terminal: {c}",
    ": значения терминала по умолчанию": ": the terminal's defaults",
    "запасные значения": "fallback values",
    "запасной": "fallback",
    "тема GTK: окно терминала": "GTK theme: terminal window",
    ": светлая": ": light",
    ": тёмная": ": dark",
    "не определён": "not detected",
    "[Летопись пульта: факты, которых ещё нет в памяти — перенеси в стол агента / project_open_tasks и поставь [x] в {path}]":
        "[Panel fact log: facts that are not in memory yet — move them into your notes or task list and tick [x] in {path}]",
    "ждёт пользователя": "waiting for the user",
    "ждёт пользователя, в фоне команда": "waiting for the user, a command runs in the background",
    "[Пульт Claude: другие открытые сессии пользователя — справка для координации, не пересказывай без повода]":
        "[Claude Panel: the user's other open sessions — for coordination only, do not retell without a reason]",
    "⚠ Этот же чат открыт ещё в {a} терминале(ах) (pid {b}): ответы могут перемешаться, скажи пользователю закрыть лишний.":
        "⚠ This same chat is open in {a} more terminal(s) (pid {b}): replies may get mixed up, tell the user to close the extra one.",
    " ({a} терминала)": " ({a} terminals)",
    "; результат агента ещё не принят": "; the agent's result has not been picked up yet",
    "⚠ {a} — перед правкой git status, чужое не трогать.":
        "⚠ {a} — run git status before editing, do not touch other sessions' changes.",
    "; правит {a}": "; editing {a}",
    "; запрос: «{a}»": "; request: “{a}”",
    "; агенты: ": "; agents: ",
    "# Новые реплики с {a:%d.%m %H:%M} по {b:%H:%M}": "# New messages from {a:%d.%m %H:%M} to {b:%H:%M}",
    "[ТИК АУДИТА {a:%H:%M} · {reason}]": "[AUDIT TICK {a:%H:%M} · {reason}]",
    "Подробно: {a}. Перепиши {b} (items, facts, carried) и ответь одной строкой.":
        "Details: {a}. Rewrite {b} (items, facts, carried) and answer in one line.",
    "# Последние строки летописи (эти факты уже записаны — не повторяй)":
        "# Last lines of the fact log (these facts are already recorded — do not repeat them)",
    "Новые реплики и отчёты агентов ({a}): {b} — прочитай и выпиши факты в facts.":
        "New messages and agent reports ({a}): {b} — read them and write the facts into facts.",
    "Сессии: ": "Sessions: ",
    "(пусто)": "(empty)",
    "События: ": "Events: ",
    "Оборвавшиеся сессии к разбору (незакрытое → facts, вид «незакрыто»): ":
        "Interrupted sessions to review (what was left open → facts, kind “open”): ",
    "Не перенесены в память дольше срока — сверь со столами и open_tasks: ":
        "Not moved to memory for longer than allowed — check them against the notes and task lists: ",
    "Сняты пультом по давности (>1 ч без изменений), не возвращай без нового факта: ":
        "Dropped by the panel as stale (>1 h unchanged), do not bring them back without a new fact: ",
    "Уже показаны в своей сессии (после этого там был ответ) — сними, если нового нет: ":
        "Already shown in their own session (a reply followed) — drop them unless there is something new: ",
    "Рискованные шаги с прошлой проверки: ": "Risky steps since the last check: ",
    "Предупреждения панели: ": "Panel warnings: ",
    "нет": "none",
    "{a:%H:%M} агент {b} «{c}» — {word}: {d}": "{a:%H:%M} agent {b} “{c}” — {word}: {d}",
    "слишком длинная или пустая команда": "the command is too long or empty",
    "секреты не читаем": "secrets are not to be read",
    "подстановки команд запрещены": "command substitution is not allowed",
    "Write разрешён только для {a}": "Write is allowed only for {a}",
    "Edit разрешён только для {a}": "Edit is allowed only for {a}",
    "NotebookEdit запрещён": "NotebookEdit is not allowed",
    "{tool} аудитору запрещён": "{tool} is not allowed for the auditor",
    "запись в файлы через > запрещена": "writing to files with > is not allowed",
    "переменные окружения в команде запрещены": "environment variables in the command are not allowed",
    "«{prog}» не входит в список команд только для чтения": "“{prog}” is not on the list of read-only commands",
    "find только для поиска, без -exec/-delete": "find is for searching only, no -exec/-delete",
    "{prog} {flag} пишет в файл или запускает программу": "{prog} {flag} writes a file or runs a program",
    "Пульт: запрещено аудитору — {reason}.\n": "Panel: not allowed for the auditor — {reason}.\n",
    "не разобрал команду": "could not parse the command",
    "git {a} — только чтение (log/status/show/diff/…)":
        "git {a} — only read-only git is allowed (log/status/show/diff/…)",
    "git branch/tag/remote/reflog — только просмотр": "git branch/tag/remote/reflog — listing only",
    "git --output пишет в файл, --ext-diff, --textconv и --filters запускают программы":
        "git --output writes a file, --ext-diff, --textconv and --filters run programs",
    "переменные, скобки и шаблоны в скрытых именах запрещены — напиши путь целиком, шаблон поиска возьми в кавычки":
        "no variables, brackets or wildcards in hidden names — write the path in full, quote search patterns",
    "Пульт: не разобрал запрос инструмента — запрещено.\n": "Panel: could not parse the tool request — denied.\n",
    "git -c запрещён": "git -c is not allowed",
    "процесс умер без SessionEnd": "the process died without SessionEnd",
    "оборвалась": "interrupted",
    "закрыто окно": "window closed",
    "# Оборвавшаяся сессия «{a}» [{b}]": "# Interrupted session “{a}” [{b}]",
    "Конец: {a:%Y-%m-%d %H:%M} · {b}": "Ended: {a:%Y-%m-%d %H:%M} · {b}",
    "Переписка: {tp} (хвост {a} КБ разобран ниже)": "Transcript: {tp} (the last {a} KB are digested below)",
    "вопрос ассистента без ответа (AskUserQuestion)":
        "the assistant's question was left unanswered (AskUserQuestion)",
    "возобновлена после обрыва": "resumed after an interruption",
    "закрыта": "closed",
    "без отметки (до журнала)": "unmarked (before the journal)",
    "⏳ агенты не сдали отчёт: {a}": "⏳ agents did not report: {a}",
    "Незакрытое по последним репликам: ": "Left open, judging by the last messages: ",
    "Агенты не сдали отчёт: ": "Agents that did not report: ",
    "Сводка Claude Code: ": "Claude Code summary: ",
    "другое": "other",
    "работа по запросу пользователя прервана, ответа не было":
        "work on the user's request was cut off, no reply was given",
    "запрос пользователя без ответа": "the user's request was left unanswered",
    "вопрос ассистента без ответа": "the assistant's question was left unanswered",
    "# {name} — архив {month}\n\nСтроки, уехавшие из ~/claude-vault/project/{name}.md по размеру.\n\n":
        "# {name} — archive {month}\n\nLines moved out of {name}.md because of its size.\n\n",
    "прервана на ходу": "cut off mid-work",
    "[запустил агента {a}: {b}]": "[started agent {a}: {b}]",
    "значок «Пульт Claude» добавлен в панель слева": "the “Claude Panel” icon was added to the dock",
    "ярлык обновлён, значок уже в панели": "launcher updated, the icon is already in the dock",
    "ярлык записан, но избранное GNOME прочитать не удалось: {e}":
        "launcher written, but GNOME favourites could not be read: {e}",
    "пульт работает (pid {pid}), но скрыт — показать: claude-panel show":
        "the panel is running (pid {pid}) but hidden — to show it: claude-panel show",
    "Пульт: страж аудитора не сработал ({e}) — действие запрещено.\n":
        "Panel: the auditor guard failed ({e}) — the action is denied.\n",
    "hook-stop sid={sid} reason={a} журнал {b:.0f} мс": "hook-stop sid={sid} reason={a} journal {b:.0f} ms",
    "пульт уже работает (pid {pid}) — развернул": "the panel is already running (pid {pid}) — expanded it",
    "пульт не запущен": "the panel is not running",
    " пульт возвращён на экран": " panel brought back to the screen",
    "пульт запущен, pid {pid}": "panel started, pid {pid}",
    "пульт скрыт (работает, окна нет) — вернуть: Ctrl+Alt+P или claude-panel show":
        "panel hidden (running, no window) — to bring it back: Ctrl+Alt+P or claude-panel show",
    " (скрипт — пульт не трогаю)": " (script session — leaving the panel alone)",
    "не удалось запустить пульт (нет DISPLAY?) — см. ": "could not start the panel (no DISPLAY?) — see ",
    "пульт на экране": "the panel is on the screen",
    "пульт закреплён: развёрнутые окна заканчиваются у его края": "panel pinned: maximized windows end at its edge",
    "пульт откреплён: висит поверх окон": "panel unpinned: it floats above windows",
    "аудитор выключен — включить: claude-panel auditor on":
        "the auditor is off — to turn it on: claude-panel auditor on",
    "свернул": "collapsed",
    "развернул": "expanded",
    "переключил": "toggled",
    "аудитор перезапускается": "the auditor is restarting",
    "тик отправлен (уйдёт, когда аудитор освободится)": "tick sent (it goes out when the auditor is free)",
    "окно аудитора скрыто (аудитор работает)": "auditor window hidden (the auditor keeps working)",
    "аудитор: {a}, окно: {b}": "auditor: {a}, window: {b}",
    "конфиг: {a}\nлог: {b}\nданные: {c}": "config: {a}\nlog: {b}\ndata: {c}",
    " (пульт не запущен — применится при запуске)": " (the panel is not running — applies on start)",
    "пульт: {a}": "panel: {a}",
    " · окно скрыто (показать: claude-panel show)": " · window hidden (to show it: claude-panel show)",
    "аудитор: выключен": "auditor: off",
    "аудитор: {a}": "auditor: {a}",
    "оборвавшихся сессий нет": "no interrupted sessions",
    "добавлено строк: {a}": "lines added: {a}",
    "включён": "on",
    "показано": "shown",
    "скрыто": "hidden",
    "нашлось бы": "would find",
    "убрано": "removed",
    "не запущен": "not running",
    "{path}: {verb} строк бот-сессий: {a}": "{path}: {verb} script-session lines: {a}",
    "строк бот-сессий нет": "no script-session lines",
    "работает, pid ": "running, pid ",
    "не найден": "not found",
    "q — выход · r — обновить · ↑↓ — прокрутка": "q quit · r refresh · ↑↓ scroll",
    "аудитор работает в окне пульта (Linux, X11); его замечания видны здесь, пока окно запущено":
        "the auditor runs inside the panel window (Linux, X11); its notes show up here while that window is running",
    "окно пульта есть только на Linux с X11 — здесь пульт открывается в терминале: claude-panel tui":
        "the panel window exists only on Linux with X11 — here the panel runs in the terminal: claude-panel tui",
}
