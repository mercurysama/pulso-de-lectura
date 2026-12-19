from types import SimpleNamespace
import unittest
from unittest.mock import patch

import flet as ft

from main import main
from test_flet_binding import PageFake, at, settings_tabs
from reader_view import tomato_center


class AndroidPomodoroFeedbackTest(unittest.TestCase):
    def test_each_phase_transition_signals_vibration_once(self):
        page = PageFake()
        page.platform = ft.PagePlatform.ANDROID
        main(page, start_in_catalog=False)
        gesture = page.root.content
        gesture.on_double_tap(None)
        controls = settings_tabs(page.dialog).content.controls[1].controls[6].content.controls
        switch = controls[0]
        switch.value = True
        with patch("main.SessionClock.seconds",return_value=0):
            switch.on_change(SimpleNamespace(control=switch))
        next(a for a in page.dialog.actions if a.content == "Seguir leyendo").on_click(None)
        with patch("main.request_transition", return_value=True) as cue:
            hud = gesture.content.controls[-2].content
            tomato = at(*tomato_center(360,640,32))
            with patch("main.SessionClock.seconds",return_value=1501):
                gesture.on_pan_start(at(180,80))
                gesture.on_pan_update(at(180,125))
                gesture.on_pan_end(None)
                self.assertEqual(cue.call_count,1)
                self.assertIn("Iniciar descanso",[getattr(s,"value",None) for s in hud.shapes])
                gesture.on_tap_up(tomato)
                self.assertNotIn("Iniciar descanso",[getattr(s,"value",None) for s in hud.shapes])
            with patch("main.SessionClock.seconds",return_value=1900):
                gesture.on_pan_start(at(180,80))
                gesture.on_pan_update(at(180,125))
                gesture.on_pan_end(None)
                self.assertIn("Iniciar lectura",[getattr(s,"value",None) for s in hud.shapes])
            self.assertEqual(cue.call_count,2)
            self.assertEqual([c.args[1] for c in cue.call_args_list],["Sin sonido"]*2)
