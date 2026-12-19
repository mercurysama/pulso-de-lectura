import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pomodoro import Pomodoro, request_alarm, request_schedule
from reader_prefs import validate
from reader_view import tomato_hit, tomato_shapes


class PomodoroTests(unittest.TestCase):
    def test_phase_waits_without_consuming_next_phase(self):
        timer = Pomodoro()
        self.assertEqual(timer.progress(0,25,5), (1,False))
        self.assertEqual(timer.progress(750,25,5), (.5,False))
        self.assertEqual(timer.progress(1500,25,5), (0,False))
        self.assertTrue(timer.waiting)
        self.assertEqual(timer.progress(1800,25,5), (0,False))
        timer.toggle(1800)
        self.assertFalse(timer.waiting)
        self.assertEqual(timer.progress(1800,25,5), (0,True))
        self.assertEqual(timer.progress(1950,25,5), (.5,True))
        self.assertEqual(timer.progress(2100,25,5), (1,True))
        self.assertTrue(timer.waiting)
        timer.toggle(2400)
        self.assertEqual(timer.progress(2400,25,5), (1,False))

    def test_default_cycle_has_three_short_breaks_and_one_long(self):
        timer = Pomodoro()
        for i, minutes in enumerate((25,55,85,115)):
            boundary = minutes * 60
            self.assertEqual(timer.progress(boundary,25,5), (0,False))
            self.assertEqual(timer.cue(4), "lectura")
            timer.toggle(boundary)
            self.assertEqual(timer.cue(4), "descanso" if i < 3 else "sesion")
            length = 5 if i < 3 else 15
            self.assertEqual(timer.progress(boundary+length*30,25,5), (.5,True))
            self.assertEqual(timer.progress(boundary+length*60,25,5), (1,True))
            timer.toggle(boundary+length*60)
        self.assertEqual(timer.progress(130*60,25,5), (1,False))
        self.assertEqual(timer.completed_blocks,0)

    def test_custom_blocks_and_long_break(self):
        timer = Pomodoro()
        for end, rest_end in ((120,180),(300,480)):
            timer.progress(end,2,1,2,3)
            timer.toggle(end,2)
            self.assertEqual(timer.progress((end+rest_end)/2,2,1,2,3), (.5,True))
            timer.progress(rest_end,2,1,2,3)
            timer.toggle(rest_end,2)

    def test_default_is_vibration_only_and_tones_are_allowlisted(self):
        prefs = validate({})
        self.assertEqual((prefs["pomodoro_sound"],prefs["focus_blocks"],prefs["long_break_minutes"]),
                         ("Sin sonido",4,15))
        self.assertEqual(validate({"pomodoro_sound": "Suave"})["pomodoro_sound"], "Activado")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertFalse(request_alarm(tmp,"../not-allowed"))
            self.assertEqual(list(root.iterdir()), [])
            for cue in ("lectura", "descanso", "sesion"):
                self.assertTrue(request_alarm(tmp,cue))
                self.assertEqual(json.loads((root / ".pulso-pomodoro-preview").read_text()), {"cue": cue})
            self.assertEqual(len(list(root.iterdir())), 1)

    def test_native_alarm_protocol_replaces_and_cancels(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / ".pulso-pomodoro-schedule"
            self.assertTrue(request_schedule(tmp, "phase-1", 25.123, "lectura"))
            self.assertEqual(json.loads(output.read_text()),
                             {"cue": "lectura", "due": 25123, "sound": False, "token": "phase-1"})
            self.assertTrue(request_schedule(tmp, "phase-2", 26, "descanso", True))
            self.assertTrue(json.loads(output.read_text())["sound"])
            self.assertTrue(request_schedule(tmp))
            self.assertEqual(json.loads(output.read_text()), {})

    def test_pause_does_not_consume_remaining_time(self):
        timer = Pomodoro()
        timer.toggle(15)
        self.assertTrue(timer.paused)
        self.assertEqual(timer.progress(90,1,1), (.75,False))
        timer.toggle(90)
        self.assertFalse(timer.paused)
        self.assertEqual(timer.progress(135,1,1), (0,False))
        timer.toggle(135)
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
