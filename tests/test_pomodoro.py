import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pomodoro import Pomodoro, request_alarm
from reader_prefs import validate
from reader_view import tomato_hit, tomato_shapes


class PomodoroTests(unittest.TestCase):
    def test_phase_boundaries_and_reset(self):
        timer = Pomodoro()
        self.assertEqual(timer.progress(0,25,5), (1,False))
        self.assertEqual(timer.progress(750,25,5), (.5,False))
        self.assertEqual(timer.progress(1500,25,5), (0,True))
        self.assertEqual(timer.progress(1650,25,5), (.5,True))
        self.assertEqual(timer.progress(1800,25,5), (1,False))
        timer.reset(900)
        self.assertEqual(timer.progress(900,1,1), (1,False))

    def test_default_cycle_has_three_short_breaks_and_one_long(self):
        timer = Pomodoro()
        for minutes in (25,55,85):
            self.assertEqual(timer.progress(minutes*60,25,5), (0,True))
            self.assertEqual(timer.progress(minutes*60+150,25,5), (.5,True))
        self.assertEqual(timer.progress(115*60,25,5), (0,True))
        self.assertEqual(timer.progress(115*60+450,25,5), (.5,True))
        self.assertEqual(timer.progress(130*60,25,5), (1,False))

    def test_custom_blocks_and_long_break(self):
        timer = Pomodoro()
        self.assertEqual(timer.progress(300,2,1,2,3), (0,True))
        self.assertEqual(timer.progress(390,2,1,2,3), (.5,True))
        self.assertEqual(timer.progress(480,2,1,2,3), (1,False))

    def test_default_is_vibration_only_and_tones_are_allowlisted(self):
        prefs = validate({})
        self.assertEqual((prefs["pomodoro_sound"],prefs["focus_blocks"],prefs["long_break_minutes"]),
                         ("Sin sonido",4,15))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            request_alarm(tmp,prefs["pomodoro_sound"])
            request_alarm(tmp,"../not-allowed")
            self.assertEqual(list(root.iterdir()), [])
            request_alarm(tmp,"Suave")
            request_alarm(tmp,"Doble")
            self.assertEqual({f.name for f in root.iterdir()}, {".pulso-tone-soft",".pulso-tone-double"})

    def test_pause_does_not_consume_remaining_time(self):
        timer = Pomodoro()
        timer.toggle(15)
        self.assertTrue(timer.paused)
        self.assertEqual(timer.progress(90,1,1), (.75,False))
        timer.toggle(90)
        self.assertFalse(timer.paused)
        self.assertEqual(timer.progress(135,1,1), (0,True))
        self.assertEqual(timer.progress(165,1,1), (.5,True))

    def test_hud_hit_target_does_not_consume_paging_taps(self):
        self.assertTrue(tomato_hit(214,624,360,640,32))
        self.assertFalse(tomato_hit(180,624,360,640,32))
        self.assertFalse(tomato_hit(214,600,360,640,32))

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
