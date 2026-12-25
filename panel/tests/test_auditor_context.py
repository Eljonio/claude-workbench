"""Контекст аудитора не растёт бесконечно: больше auditor.ctx_max_k — перед следующей проверкой пульт запускает его заново,
а сама проверка уходит уже новому."""
import importlib
import json
import os
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from claude_panel import i18n  # noqa: E402

i18n.set_lang("ru")  # проверки сверяют русские строки

from claude_panel import auditor as A  # noqa: E402
from claude_panel import config as C  # noqa: E402


def transcript(cache_read):
    f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
    with f:
        for line in ({"type": "user", "message": {"content": "тик"}},
                     {"type": "assistant", "message": {"usage": {"input_tokens": 10, "cache_creation_input_tokens": 500,
                                                                 "cache_read_input_tokens": cache_read, "output_tokens": 9}}},
                     {"type": "system", "text": "без usage"}):
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return f.name


class Context(unittest.TestCase):
    def file(self, cache_read):
        path = transcript(cache_read)
        self.addCleanup(os.unlink, path)
        return path

    def panel(self, path, **acfg):
        """Подставной пульт с одним накопленным событием; что он сделал — в self.done."""
        try:
            P = self.P = importlib.import_module("claude_panel.panel")
        except Exception as e:  # нет GTK/Vte — окна здесь не бывает
            self.skipTest(str(e))
        cfg = C.copy.deepcopy(C.DEFAULTS)
        cfg["auditor"].update(acfg)
        cfg["journal"]["enabled"] = False
        done = self.done = []
        for p in (mock.patch.object(P, "log"), mock.patch.object(P.C, "save_state"),
                  mock.patch.object(P.A, "compose_tick", return_value="тик")):
            p.start()
            self.addCleanup(p.stop)
        return types.SimpleNamespace(
            cfg=cfg, acfg=cfg["auditor"], jcfg=cfg["journal"], auditor_alive=True, auditor_pid=77, auditor_seen_at=0,
            stuck_told=False, last_tick_at=1, pending_events=["событие"], first_event_at=1, manual_tick=False, unsynced_due=[],
            unsynced_asked={}, closed_buf=[], sent_at=time.time() - 60, last_typed=0, last_digest="", state={},
            auditor_started=time.time() - 600, aud_status=types.SimpleNamespace(set_text=lambda t: None),
            collector=types.SimpleNamespace(transcript_path=lambda cwd, sid: path if sid == "s" else None),
            tick_extra=lambda *a: {}, restart_auditor=lambda: done.append("заново"),
            send_to_auditor=lambda m: done.append("тик"))

    def step(self, fake, now=None, pid=77, sid="s"):
        board = {"auditor": {"pid": pid, "sid": sid, "status": "idle"}, "sessions": [], "digest": "d", "warnings": []}
        self.P.Panel.auditor_step(fake, board, now or time.time())
        return self.done

    def test_reads_last_usage(self):
        self.assertEqual(A.context_tokens(self.file(70000)), 70510)
        self.assertEqual(A.context_tokens("/нет/такого"), 0)
        self.assertEqual(A.context_tokens(None), 0)

    def test_small_context_gets_tick(self):
        self.assertEqual(self.step(self.panel(self.file(30000))), ["тик"])

    def test_big_context_restarts_and_keeps_events(self):
        fake = self.panel(self.file(150000))
        self.assertEqual(self.step(fake), ["заново"])
        self.assertEqual(fake.pending_events, ["событие"])

    def test_can_be_switched_off(self):
        self.assertEqual(self.step(self.panel(self.file(150000), ctx_max_k=0)), ["тик"])

    def test_forgets_the_oldest_reminders(self):
        """О каких фактах летописи уже напомнили — список на 300 штук. Лишними выпадают самые старые, а не первые по алфавиту:
        иначе про одни и те же факты напоминание шло бы снова и снова."""
        fake = self.panel(self.file(30000))
        fake.unsynced_asked = dict.fromkeys([f"z{n}" for n in range(300)] + ["a-new"])
        self.step(fake)
        kept = fake.state["unsynced_asked"]
        self.assertEqual((len(kept), kept[0], kept[-1]), (300, "z1", "a-new"))

    def test_first_check_is_never_skipped(self):
        """Контекст велик с самого старта (например, extra_args: ["--continue"]): перезапускать до первой проверки нельзя —
        так пульт перезапускал бы аудитора без конца."""
        fake = self.panel(self.file(150000))
        fake.sent_at = fake.auditor_started - 1.5
        self.assertEqual(self.step(fake), ["тик"])

    def test_tick_goes_to_the_new_auditor(self):
        """Прежний процесс ещё доживает со статусом «ждёт»: проверка не должна уйти ему и пропасть вместе с ним."""
        fake, now = self.panel(self.file(150000)), time.time()
        fake.restart_auditor = lambda: self.P.Panel.restart_auditor(fake)
        fake.stop_auditor = lambda: self.done.append("стоп") or True
        fake.start_auditor = None
        with mock.patch.object(self.P.GLib, "timeout_add") as later:
            self.assertEqual(self.step(fake, now), ["стоп"])
            later.assert_called_once()
            self.assertEqual(self.step(fake, now + 1.4), ["стоп"])  # та же сводка: старый pid, «ждёт»
        self.assertEqual(fake.pending_events, ["событие"])
        fake.auditor_pid, fake.auditor_started = 78, now + 1.5
        self.assertEqual(self.step(fake, now + 20, pid=78, sid="новая"), ["стоп", "тик"])
        self.assertEqual(fake.pending_events, [])


if __name__ == "__main__":
    unittest.main()
