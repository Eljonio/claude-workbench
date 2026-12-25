"""Что пульт показывает — словами и числами, без привязки к оболочке. Этим пользуются и окно GTK (panel.py),
и версия в терминале (tui.py): значки состояний, строка сессии, шапка, подписи аудитора."""
import time
from datetime import datetime

from .collector import AGENT_WORDS, cut, fmt_dur, short_path, status_word
from .i18n import plural, tr

# значок и вид строки по состоянию сессии: цвет получает только то, что ждёт человека
MARKS = {"busy": ("●", ""), "shell": ("●", ""), "idle": ("●", "attn"), "waiting": ("▲", "attn"), "dead": ("○", "dimmer")}
STATUS_CLS = {"busy": "dim", "shell": "dim", "idle": "attn", "waiting": "attn-strong", "dead": "dimmer"}
AGENT_CLS = {"running": ("", "dim"), "stale": ("attn", "attn"), "blocked": ("attn", "attn"), "done": ("dim", "dimmer"),
             "failed": ("bad", "bad"), "killed": ("bad", "bad")}  # (значок, хвост)
LEVEL_CLS = {"high": ("!", "bad"), "warn": ("!", "attn"), "info": ("·", "dim")}


def summary_parts(board):
    """Шапка: [(текст, класс)] — сколько сессий работают, сколько ждут человека (единственное цветное место), ⚠."""
    sess = board["sessions"]
    busy = sum(1 for s in sess if s["status"] in ("busy", "shell"))
    waiting = sum(1 for s in sess if s["status"] in ("idle", "waiting"))
    parts = [] if sess else [(tr("сессий нет"), "")]
    if busy:
        parts.append((plural(busy, "{n} работает", "{n} работают", "{n} работают").format(n=busy), ""))
    if waiting:
        parts.append((plural(waiting, "{n} ждёт тебя", "{n} ждут тебя", "{n} ждут тебя").format(n=waiting), "attn"))
    if board["warnings"]:
        parts.append((f"⚠ {len(board['warnings'])}", ""))
    return parts


def card_model(s, now):
    """Что показать о сессии: всё уже словами и числами, без привязки к GTK или терминалу."""
    since = fmt_dur(now - s["status_since"]) if s.get("status_since") else ""
    place = short_path(s["repo"]) if s.get("repo") else short_path(s["cwd"])
    # на карточке — только папка, и только если она о чём-то говорит (репо, который правят, или не домашняя);
    # pid и терминал нужны редко — они в подсказке
    where = tr("правит {place}", place=place) if s.get("repo") else place if place != "~" else ""
    meta = f"{short_path(s['cwd'])} · pid {s['pid']}"
    if s.get("tty"):
        meta += f" · {s['tty']}"
    if s.get("kind") and s["kind"] != "interactive":
        meta += f" · {s['kind']}"
    agents = []
    for a in s["agents"]:
        if a["state"] in ("running", "stale"):
            when = f"{fmt_dur(now - (a['started'] or now))}"
            if a["state"] == "stale":
                when = tr("молчит {dur}", dur=fmt_dur(now - a['last_activity']))
            word = tr("работает {when}", when=when) if a["state"] == "running" else when
            mark = "▸"
        else:
            word = (tr("{word} {dur} назад", word=AGENT_WORDS.get(a['state'], a['state']), dur=fmt_dur(now - a['ended']))
                    if a["ended"] else a["state"])
            mark = "✓" if a["state"] == "done" else "✗"
        agents.append({"state": a["state"], "mark": mark, "type": a["type"], "desc": a["desc"],
                       "word": word, "model": a.get("model") or "", "depth": a.get("depth") or 1})
    away = s.get("away") or {}
    return {
        "title": s["title"] or s["short"], "status": s["status"], "word": status_word(s), "since": since,
        "meta": meta, "where": where, "prompt": cut(s.get("last_prompt"), 220) if s.get("last_prompt") else "",
        "away": cut(away.get("text"), 150) if away.get("text") and not away.get("stale") else "",
        "warnings": [(w["level"], w["text"]) for w in s["warnings"]], "agents": agents,
    }


def audit_meta(on, n, updated_hm, checked):
    """Подпись про замечания аудитора: сколько и когда обновлены."""
    if not on:
        return ""
    if n and updated_hm:
        return tr("замечаний: {n} · {when}", n=n, when=updated_hm)
    if n:
        return tr("замечаний: {n}", n=n)
    return tr("замечаний нет") if checked else tr("ещё не проверял")


def when_short(ts, now=None):
    """ЧЧ:ММ, а не сегодня — с датой: иначе «проверка 01:53» трёхдневной давности читается как сегодняшняя."""
    d = datetime.fromtimestamp(ts)
    if d.date() == datetime.fromtimestamp(now or time.time()).date():
        return f"{d:%H:%M}"
    return tr("{d:%d.%m %H:%M}", d=d)


def with_last_check(text, last_tick_at):
    return text + tr(" · проверка {when}", when=when_short(last_tick_at)) if last_tick_at else text


def auditor_status(status, last_tick_at, queued):
    """Что сейчас делает аудитор (по файлу его сессии) + когда была проверка и сколько событий ждут."""
    text = {"idle": tr("ждёт"), "busy": tr("проверяет…"), "waiting": tr("ждёт ответа в диалоге"),
            None: tr("запускается…")}.get(status, status)
    text = with_last_check(text, last_tick_at)
    if queued:
        text += tr(" · событий в очереди: {n}", n=queued)
    return text
