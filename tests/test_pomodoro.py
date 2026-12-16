import unittest

from pomodoro import Pomodoro
from reader_prefs import validate
from reader_view import tomato_shapes


class PomodoroTests(unittest.TestCase):
    def test_phase_boundaries_and_reset(self):
        timer = Pomodoro()
        self.assertEqual(timer.progress(0,25,5), (1,False))
        self.assertEqual(timer.progress(750,25,5), (.5,False))
        self.assertEqual(timer.progress(1500,25,5), (1,True))
        self.assertEqual(timer.progress(1650,25,5), (.5,True))
        self.assertEqual(timer.progress(1800,25,5), (1,False))
        timer.reset(900)
        self.assertEqual(timer.progress(900,1,1), (1,False))

    def test_off_for_older_settings_and_duration_validation(self):
        cfg = validate({"theme":"Azul","focus_minutes":0})
        self.assertEqual((cfg["pomodoro"],cfg["focus_minutes"],cfg["break_minutes"]), (False,25,5))

    def test_tomato_empties_from_the_top(self):
        def fill(fraction, resting=False):
            color = "#8AC47B" if resting else "#F07870"
            return [part for part in tomato_shapes(180,620,fraction,resting)
                    if part.paint.color == color and part.y >= 615]
        full, half = fill(1), fill(.5)
        self.assertFalse(fill(0))
        self.assertGreater(len(full), len(half))
        self.assertGreater(min(p.y for p in half), min(p.y for p in full))
        self.assertTrue(fill(.5,True))
