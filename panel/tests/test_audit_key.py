"""То же замечание с новыми минутами — не новое: иначе оно обходит правила «один раз» и «не старше часа»."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from claude_panel.journal import audit_key  # noqa: E402


def key(iid, text):
    return audit_key({"id": iid, "text": text})


class AuditKey(unittest.TestCase):
    def test_time_does_not_matter(self):
        self.assertEqual(key("a", "Сессия 26 мин ждёт пользователя, с 22:47"),
                         key("a", "Сессия 1 ч 12 мин ждёт пользователя, с 23:05"))
        self.assertEqual(key("a", "Агент молчит 45 минут"), key("a", "Агент молчит 2 дня 3 часа"))

    def test_time_does_not_matter_in_english(self):
        self.assertEqual(key("a", "The session has waited 26 min for the user, since 22:47"),
                         key("a", "The session has waited 1 h 12 min for the user, since 23:05"))
        self.assertEqual(key("a", "Agent silent for 45 minutes"), key("a", "Agent silent for 2 days 3 hours"))
        self.assertEqual(key("a", "Agent silent for 3 d 4 h"), key("a", "Agent silent for 90 s"))

    def test_other_numbers_matter(self):
        self.assertNotEqual(key("a", "На диске 204 МБ"), key("a", "На диске 12 МБ"))
        self.assertNotEqual(key("a", "Диск: 204M"), key("a", "Диск: 12M"))
        self.assertNotEqual(key("a", "3 minor bugs left"), key("a", "5 minor bugs left"))
        self.assertNotEqual(key("a", "В чат выведено 2 секрета"), key("a", "В чат выведено 5 секретов"))
        self.assertNotEqual(key("a", "Сделано 2 части из 7"), key("a", "Сделано 5 частей из 7"))

    def test_new_text_is_new(self):
        self.assertNotEqual(key("a", "Проверки упали"), key("a", "Проверки зелёные"))

    def test_other_id_is_other(self):
        self.assertNotEqual(key("a", "то же"), key("b", "то же"))

    def test_one_reminder_per_fact(self):
        self.assertEqual(key("mem-0a1b2c", "Факт лежит 30 мин"), key("mem-0a1b2c", "Факт лежит больше часа, на столе его нет"))

    def test_broken_item(self):
        """Аудитор пишет audit.json сам: пустое, число вместо текста — не повод уронить пульт."""
        for item in ({}, {"id": None, "text": None}, {"id": 5, "text": 7}):
            self.assertIsInstance(audit_key(item), str)


if __name__ == "__main__":
    unittest.main()
