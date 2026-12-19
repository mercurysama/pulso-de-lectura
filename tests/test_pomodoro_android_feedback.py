import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
import wave

import flet as ft

from main import main
from test_flet_binding import tab_controls, PageFake, at, settings_tabs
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
            controls = tab_controls(page.dialog, "Pomodoro")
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


    def test_foreground_completion_reissues_cue_without_waiting_for_android_resume(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root / "books.json").write_text(json.dumps({"id": {
                "title": "Prueba", "text": "Texto de prueba para el temporizador. " * 100,
                "opened_order": 1}}))
            (root / "reader-settings.json").write_text(json.dumps({
                "pomodoro": True, "focus_minutes": 1, "pomodoro_sound": "Activado"}))
            page = PageFake()
            page.platform = ft.PagePlatform.ANDROID
            page.services = []
            tasks = []
            page.run_task = lambda function, *args: tasks.append((function, args))
            now = [100]
            with (patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": d}),
                  patch.object(ft.SafeArea, "update", return_value=None),
                  patch("main.timer_clock", side_effect=lambda: now[0]),
                  patch("main.monotonic", side_effect=lambda: now[0]),
                  patch("main.request_schedule", return_value=True) as request,
                  patch.object(ft.HapticFeedback, "medium_impact", new_callable=AsyncMock) as vibrate):
                main(page)
                gesture = page.root.content
                self.assertEqual(request.call_args.args[2:], (160,"lectura",True))
                now[0] = 160
                gesture.on_pan_down(at(165, 150))
                gesture.on_pan_cancel(None)
                gesture.on_pan_start(at(180, 161))
                gesture.on_pan_update(at(180, 190))
                gesture.on_pan_end(None)
                due = [c for c in request.call_args_list if c.kwargs.get("fire")]
                self.assertEqual(len(due), 1)
                self.assertEqual(due[0].args[2:], (160,"lectura",True))
                fallback, args = next(t for t in tasks if t[0].__name__ == "wait_for_pomodoro_feedback")
                with patch("main.asyncio.sleep", new_callable=AsyncMock):
                    (root / ".pulso-pomodoro-delivery").write_text(
                        json.dumps({"token": due[0].args[1], "vibration_started": True}))
                    asyncio.run(fallback(*args))
                    self.assertEqual(vibrate.await_count, 0)
                    (root / ".pulso-pomodoro-delivery").unlink()
                    asyncio.run(fallback(*args))
                    self.assertEqual(vibrate.await_count, 6)
