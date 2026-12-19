import unittest

from books import words
from screen_pace import ScreenPace


class ScreenPaceTest(unittest.TestCase):
    def test_pause_preserves_time_and_completion_publishes_once(self):
        pace = ScreenPace()
        a, b, c = [["palabra " * count] for count in (20, 50, 30)]
        pace.sync(a, True, 0)
        pace.sync(a, False, 3)
        pace.sync(a, True, 99)
        self.assertEqual(pace.last, (0, None))
        pace.complete(a, words, 102)
        self.assertEqual(pace.last, (6, 200))
        pace.sync(b, True, 102)
        pace.complete(b, words, 102.5)
        self.assertEqual(pace.last, (0, 6000))
        pace.complete(b, words, 103)
        self.assertEqual(pace.last, (0, None))
        pace.sync(a, True, 103)
        pace.discard()
        pace.sync(a, True, 104)
        pace.sync(c, True, 107)
        pace.complete(c, words, 109)
        self.assertEqual(pace.last, (2, 900))
        pace.reset()
        self.assertEqual(pace.last, (0, None))

    def test_only_rows_from_entry_and_same_screen_are_counted(self):
        pace = ScreenPace()
        screen = ["No se lee", "Se lee", "Esta línea también"]
        pace.sync(screen, False, 0, entry_row=1)
        pace.sync(screen, True, 5, entry_row=1)
        pace.sync(screen, False, 8, entry_row=1)
        pace.sync(screen, True, 20, entry_row=2)
        pace.complete(screen, words, 22)
        self.assertEqual(pace.last, (5, 60))
        pace.sync(screen, True, 25)
        pace.complete(list(screen), words, 30)
        self.assertEqual(pace.last, (0, None))
