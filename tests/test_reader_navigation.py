import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import flet as ft

from main import main
from reader import SAMPLE, last_line_finger_y, line_anchor, paginate
from test_flet_binding import at, settings_tabs
from test_reopen import FakePage


class ReaderNavigationTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.books = self.root/"books.json"
        self.books.write_text(json.dumps({"demo":{"title":"Demo","text":SAMPLE,"opened_order":1}}))
        for manager in (patch.dict(os.environ,{"FLET_APP_STORAGE_DATA":str(self.root)}),
                        patch.object(ft.SafeArea,"update")):
            manager.start()
            self.addCleanup(manager.stop)

    def app(self, real_taps=False):
        page = FakePage()
        main(page, enable_multitap=real_taps)
        return page, page.root.content, page.root.content.content.controls

    def test_swipe_starting_in_control_strip_does_not_move_reading_point(self):
        page, reader, layers = self.app()
        original = layers[1].content.shapes[-1]
        reader.on_pan_down(at(175,637))
        # Flutter may report pan_start only after the finger has left the strip.
        reader.on_pan_start(at(175,525))
        reader.on_pan_update(at(175,430))
        reader.on_pan_end(None)
        self.assertEqual(layers[1].content.shapes[-1],original)
        self.assertFalse(page.tasks)
        self.assertNotIn("anchor",json.loads(self.books.read_text())["demo"])
        reader.on_pan_down(at(175,95))
        reader.on_pan_start(at(175,105))
        reader.on_pan_update(at(175,625))
        reader.on_pan_end(None)
        self.assertRegex(layers[-2].content.shapes[2].value,r"^Pant\. 2/")

    def test_system_cancel_restores_anchor_before_drag(self):
        _, reader, layers = self.app()
        original = layers[1].content.shapes[-1]
        reader.on_pan_down(at(175,95))
        reader.on_pan_start(at(175,105))
        reader.on_pan_update(at(175,240))
        reader.on_pan_cancel(None)
        guide = layers[1].content.shapes[-1]
        self.assertEqual((guide.x,guide.y),(original.x,original.y))
        self.assertNotIn("anchor",json.loads(self.books.read_text())["demo"])

    def test_bar_jumps_from_settings_and_from_completion(self):
        page, reader, layers = self.app()
        reader.on_double_tap(None)
        slider = page.dialog.content.content.controls[0].controls[1]
        self.assertEqual([a.content for a in page.dialog.actions],["Seguir leyendo","Mis libros","Salir"])
        slider.value = slider.max
        slider.on_change_end(SimpleNamespace(control=slider))
        self.assertIsNone(page.dialog)
        reader.on_pan_start(at(175,85))
        reader.on_pan_update(at(175,last_line_finger_y(len(layers[0].content.shapes))))
        reader.on_pan_end(None)
        finish = layers[-1]
        self.assertTrue(finish.visible)
        slider = finish.content.controls[1].controls[1].controls[0].controls[1]
        slider.value = 1
        slider.on_change_end(SimpleNamespace(control=slider))
        self.assertFalse(finish.visible)
        self.assertRegex(layers[-2].content.shapes[2].value,r"^Pant\. 1/")
        self.assertTrue(json.loads(self.books.read_text())["demo"]["finished"])

    def test_guide_hold_does_not_page_and_saved_middle_row_sets_word_count(self):
        from books import words
        book = json.loads(self.books.read_text())
        row = 3
        book["demo"]["anchor"] = line_anchor(paginate(SAMPLE, 360, 640), 0, row)
        self.books.write_text(json.dumps(book))
        _, reader, layers = self.app(real_taps=True)
        mask, hud = layers[1].content, layers[-2].content
        count = sum(words(item.value) for item in layers[0].content.shapes[row:])
        marker = mask.shapes[-1]
        self.assertEqual(marker.y, last_line_finger_y(row + 1))
        with patch("main.monotonic") as clock:
            clock.return_value = 10
            reader.on_pan_down(at(marker.x, marker.y))
            clock.return_value = 12
            reader.on_pan_cancel(None)
            asyncio.run(reader.on_tap_up(at(marker.x + 8, marker.y)))
            self.assertTrue(hud.shapes[2].value.startswith("Pant. 1/"))
            clock.return_value = 30
            reader.on_pan_down(at(marker.x, marker.y))
            reader.on_pan_start(at(marker.x, marker.y))
            clock.return_value = 33
            reader.on_pan_update(at(marker.x, 630))
            reader.on_pan_end(None)
        self.assertTrue(hud.shapes[2].value.startswith("Pant. 2/"))
        self.assertEqual(hud.shapes[3].value, f"0:05 · {count*12} ppm")

    def test_virtual_screens_do_not_replace_original_pdf_page_count(self):
        from test_books import sample_pdf
        from books import Library
        self.books.unlink()
        lib = Library(self.root)
        key = lib.add("Una página.pdf", sample_pdf([["Párrafo de prueba." for _ in range(100)]]))
        lib.mark_opened(key)
        page, reader, layers = self.app()
        reader.on_double_tap(None)
        position = page.dialog.content.content.controls[0].controls
        self.assertGreater(position[1].max,1)
        self.assertRegex(position[0].value,r"Posición  ·  Pantalla 1/[2-9]\d*")
        self.assertEqual(position[2].value, "Páginas del PDF: 1")
        self.assertRegex(layers[-2].content.shapes[2].value,r"^Pant\. 1/")

    def test_one_page_book_can_replay_after_finishing(self):
        self.books.write_text(json.dumps({"demo":{"title":"Demo","text":"Un renglón.","opened_order":1}}))
        page, reader, layers = self.app()
        reader.on_pan_start(at(175,85))
        reader.on_pan_update(at(175,last_line_finger_y(1)))
        reader.on_pan_end(None)
        finish = layers[-1]
        self.assertTrue(finish.visible)
        reread = finish.content.controls[1].controls[1].controls[0]
        self.assertEqual(reread.content,"Releer")
        reread.on_click(None)
        self.assertFalse(finish.visible)

    def test_single_double_triple_stay_distinct_and_mark_persists(self):
        page, reader, layers = self.app(real_taps=True)
        async def settle():
            fn,*args = page.tasks.pop()
            await fn(*args)
        async def exercise():
            self.assertIsNone(reader.on_double_tap)
            await reader.on_tap_up(at(300,45))
            await settle()
            self.assertRegex(layers[-2].content.shapes[2].value,r"^Pant\. 2/")
            for _ in range(2):
                await reader.on_tap_up(at(175,45))
            await settle()
            self.assertIsNotNone(page.dialog)
            next(a for a in page.dialog.actions if a.content == "Seguir leyendo").on_click(None)
            for _ in range(3):
                await reader.on_tap_up(at(175,45))
            self.assertIsNone(page.dialog)
            await settle()
            self.assertRegex(layers[-2].content.shapes[2].value,r"^Pant\. 2/")
        asyncio.run(exercise())
        record = json.loads(self.books.read_text())["demo"]
        self.assertEqual(record["bookmarks"],[record["anchor"]])
        reopened, gesture, layers2 = self.app()
        # Font/width may reflow but the stored text anchor remains immutable.
        layers2[0].content.on_resize(SimpleNamespace(width=245,height=540))
        gesture.on_double_tap(None)
        tab = settings_tabs(reopened.dialog).content.controls[1].controls[1]
        marker = tab.content.controls[1]
        self.assertTrue(marker.content.startswith("Pantalla "))
        marker.on_click(None)
        self.assertIsNone(reopened.dialog)
        self.assertEqual(json.loads(self.books.read_text())["demo"]["bookmarks"],record["bookmarks"])

    def test_android_exit_requests_close_and_keeps_position(self):
        page, reader, layers = self.app()
        page.platform = ft.PagePlatform.ANDROID
        reader.on_tap_up(at(300,80))
        reader.on_double_tap(None)
        leave = next(a for a in page.dialog.actions if a.content == "Salir")
        asyncio.run(leave.on_click(None))
        self.assertIsNone(page.dialog)
        self.assertTrue((self.root/".pulso-exit").is_file())
        self.assertEqual(json.loads(self.books.read_text())["demo"]["page"],1)
