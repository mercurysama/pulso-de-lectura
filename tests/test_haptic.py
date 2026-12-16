import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import flet as ft
from main import main
from test_books import sample_pdf
from test_flet_binding import at
from reader import last_line_finger_y


class HapticAdvanceTest(unittest.TestCase):
    def build(self):
        page = SimpleNamespace(
            width=360, height=640, services=[],
            run_task=lambda fn, *args: asyncio.run(fn(*args)),
        )
        page.add = lambda root: setattr(page,"root",root)
        main(page)
        return page

    def open_long_book(self, page):
        pdf = sample_pdf([["Esta línea es suficientemente larga para envolver el texto."] * 18])
        selected = [SimpleNamespace(name="Prueba.pdf",size=len(pdf),bytes=pdf)]
        with patch.object(ft.FilePicker,"pick_files",return_value=selected):
            asyncio.run(page.root.content.controls[-1].content.on_click(None))

    def test_tick_once_before_release_and_does_not_advance_on_its_own(self):
        with patch.object(ft.SafeArea,"update"), patch.object(ft.HapticFeedback,"medium_impact") as tick:
            page = self.build()
            self.open_long_book(page)
            self.assertTrue(any(isinstance(service,ft.HapticFeedback) for service in page.services))
            gesture = page.root.content
            sheet = gesture.content.controls[0].content
            before = [line.value for line in sheet.shapes]
            gesture.on_pan_start(at(180,95))
            gesture.on_pan_update(at(180,250))
            tick.assert_not_awaited()
            gesture.on_pan_update(at(180,625))
            tick.assert_awaited_once()
            gesture.on_pan_update(at(180,630))
            gesture.on_pan_update(at(180,550))
            gesture.on_pan_update(at(180,630))
            tick.assert_awaited_once()
            self.assertEqual(before,[line.value for line in sheet.shapes])
            gesture.on_pan_end(None)
            self.assertNotEqual(before,[line.value for line in sheet.shapes])

    def test_last_page_does_not_signal_an_unavailable_next_page(self):
        pdf = sample_pdf([["Último renglón."]])
        selected = [SimpleNamespace(name="Fin.pdf",size=len(pdf),bytes=pdf)]
        with patch.object(ft.SafeArea,"update"), patch.object(ft.FilePicker,"pick_files",return_value=selected), patch.object(ft.HapticFeedback,"medium_impact") as tick:
            page = self.build()
            asyncio.run(page.root.content.controls[-1].content.on_click(None))
            gesture = page.root.content
            gesture.on_pan_start(at(180,95))
            gesture.on_pan_update(at(180,630))
            tick.assert_not_awaited()

    def test_last_line_on_release_emits_two_taps_once(self):
        pdf = sample_pdf([["Último renglón."]])
        selected = [SimpleNamespace(name="Fin.pdf",size=len(pdf),bytes=pdf)]
        with patch.object(ft.SafeArea,"update"), patch.object(ft.FilePicker,"pick_files",return_value=selected), patch.object(ft.HapticFeedback,"medium_impact") as tick:
            page = self.build()
            asyncio.run(page.root.content.controls[-1].content.on_click(None))
            gesture = page.root.content
            y = last_line_finger_y(1)
            gesture.on_pan_start(at(180,95))
            gesture.on_pan_update(at(180,y))
            tick.assert_not_awaited()
            gesture.on_pan_end(None)
            self.assertEqual(tick.await_count,2)
            self.assertTrue(gesture.content.controls[-1].visible)
            gesture.on_pan_end(None)
            self.assertEqual(tick.await_count,2)

    def test_line_feedback_is_distinct_from_page_feedback(self):
        with (patch.object(ft.SafeArea, "update"),
              patch.object(ft.HapticFeedback, "light_impact") as line_tick,
              patch.object(ft.HapticFeedback, "medium_impact") as page_tick):
            page = self.build()
            self.open_long_book(page)
            gesture = page.root.content
            gesture.on_pan_start(at(180,95))
            gesture.on_pan_update(at(180,100))
            line_tick.assert_not_awaited()
            gesture.on_pan_update(at(180,125))
            line_tick.assert_awaited_once()
            gesture.on_pan_update(at(180,130))
            line_tick.assert_awaited_once()
            page_tick.assert_not_awaited()
            gesture.on_pan_update(at(180,625))
            gesture.on_pan_end(None)
            line_tick.assert_awaited_once()
            page_tick.assert_awaited_once()
