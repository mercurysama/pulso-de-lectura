from io import BytesIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

import flet as ft

from main import main
from test_flet_binding import PageFake, at, settings_tabs
from reader_view import tomato_center
from tools.android_template import CHIMES, chime


class AndroidPomodoroFeedbackTest(unittest.TestCase):
    def test_discrete_chimes_are_six_seconds_and_distinct(self):
        audio = {chime(notes) for notes in CHIMES.values()}
        self.assertEqual(len(audio), 3)
        for data in audio:
            with wave.open(BytesIO(data)) as sound:
                self.assertEqual(sound.getnchannels(), 1)
                self.assertEqual(sound.getnframes() / sound.getframerate(), 6)
                self.assertTrue(any(sound.readframes(100)))

    def test_awaits_tap_and_excludes_entire_break_from_reading_clock(self):
        page = PageFake()
        page.platform = ft.PagePlatform.ANDROID
        now = [10]
        with (patch("main.timer_clock", side_effect=lambda: now[0]),
              patch("main.monotonic", side_effect=lambda: now[0]),
              patch("main.request_schedule", return_value=True) as alarm,
              patch("main.draw_hud", wraps=__import__("reader_view").draw_hud) as draw):
            main(page, start_in_catalog=False)
            gesture = page.root.content
            gesture.on_double_tap(None)
            controls = settings_tabs(page.dialog).content.controls[1].controls[6].content.controls
            switch = controls[0]
            switch.value = True
            switch.on_change(SimpleNamespace(control=switch))
            next(a for a in page.dialog.actions if a.content == "Seguir leyendo").on_click(None)
            def repaint():
                gesture.on_pan_start(at(180,80))
                gesture.on_pan_update(at(180,125))
                gesture.on_pan_end(None)
                return draw.call_args.args[2:5:2]  # seconds, timer UI tuple
            hud = gesture.content.controls[-2].content
            tomato = at(*tomato_center(360,640,32))
            self.assertEqual(alarm.call_args.args[2:], (1510, "lectura", False))
            now[0] = 1511
            self.assertEqual(repaint(), (1501,(0,False,False,True)))
            self.assertIn("Iniciar descanso",[getattr(s,"value",None) for s in hud.shapes])
            self.assertEqual(sum(c.args[3] == "lectura" for c in alarm.call_args_list if len(c.args)>3), 1)
            gesture.on_tap_up(tomato)
            self.assertEqual(alarm.call_args.args[2:], (1811, "descanso", False))
            now[0] = 1700
            self.assertEqual(repaint()[0], 1501)
            now[0] = 1900
            self.assertEqual(repaint(), (1501,(1,True,False,True)))
            self.assertIn("Iniciar lectura",[getattr(s,"value",None) for s in hud.shapes])
            self.assertEqual(sum(c.args[3] == "descanso" for c in alarm.call_args_list if len(c.args)>3), 1)
            gesture.on_tap_up(tomato)
            now[0] = 1905
            self.assertEqual(repaint()[0], 1506)
