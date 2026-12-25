"""Вопрос о доверии к домашней папке: в своём терминале на него отвечает сам пульт, поэтому узнавать его надо в любой
версии Claude Code. Экраны сняты 22.12.2026 с настоящих 2.1.352 и 2.1.353 в терминале 66×9 (размер терминала аудитора)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from claude_panel.auditor import is_trust_dialog  # noqa: E402

V352 = """
 Accessing workspace:
 /home/user
 Quick safety check: Is this a project you created or one you
 trust? (Like your own code, a well-known open source project, or
 work from your team). If not, take a moment to review what's in
 this folder first.
 Claude Code'll be able to read, edit, and execute files here.
 This is your home folder, so Yes lasts for this session only.
 Security guide

 ❯ No, exit

 enter to confirm · esc to cancel
"""
V353 = """
 Trust this folder?
 /home/user
 This is your home folder, so Yes lasts for this session only.
 Files here can run code without asking. Learn more
 ❯ No, exit
 enter to confirm · esc to cancel
 Trusting: /home/user
"""


class TrustDialog(unittest.TestCase):
    def test_known_versions(self):
        for name, screen in (("2.1.352", V352), ("2.1.353", V353)):
            self.assertTrue(is_trust_dialog(screen), name)

    def test_only_bottom_visible(self):
        self.assertTrue(is_trust_dialog(" ❯ No, exit\n enter to confirm · esc to cancel\n"))
        self.assertTrue(is_trust_dialog(" ❯ No, exit\n Enter to confirm · Esc to cancel\n"))  # так писали раньше

    def test_words_without_spaces(self):
        self.assertTrue(is_trust_dialog("Yes,Itrustthisfolder"))

    def test_ordinary_screen(self):
        self.assertFalse(is_trust_dialog("❯ \n  dontAsk mode on · ? for shortcuts"))
        self.assertFalse(is_trust_dialog(""))
        self.assertFalse(is_trust_dialog(None))


if __name__ == "__main__":
    unittest.main()
