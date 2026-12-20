import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bot.ui import render_card, section_card

class TelegramUiTests(unittest.TestCase):
    def test_menu_card_is_png(self):
        self.assertTrue(render_card().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_each_section_card_is_png(self):
        for section in ("profile","signals","calculator","analytics","pricing","settings","help"):
            with self.subTest(section=section):
                self.assertTrue(section_card(section).startswith(b"\x89PNG\r\n\x1a\n"))

if __name__ == "__main__":
    unittest.main()
