from test_flet_binding import tab_controls, settings_tabs
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import flet as ft
from main import main
from reader import paginate, line_anchor, last_line_finger_y
from reader_prefs import Preferences

class FakePage:
    width, height = 360, 640
    def __init__(self):
        self.services, self.dialog, self.tasks = [], None, []
    def add(self, root):
        self.root = root
    def show_dialog(self, dialog):
        self.dialog = dialog
    def pop_dialog(self):
        self.dialog = None
    def run_task(self,*task):
        self.tasks.append(task)

class ReopenTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.storage = Path(self.temp.name)
        for manager in (patch.dict(os.environ,{"FLET_APP_STORAGE_DATA":str(self.storage)}),patch.object(ft.SafeArea,"update")):
            manager.start()
            self.addCleanup(manager.stop)
        text = "Primer renglón.\n\nSegundo renglón.\n\nTercer renglón."
        self.anchor = line_anchor(paginate(text,360,640),0,1)
        self.books = {
            "older":{"title":"Viejo","text":"Otro libro.","opened_order":1},
            "latest":{"title":"Reciente","text":text,"opened_order":2,"anchor":self.anchor,"words":2,"seconds":5},
        }

    def write_books(self,data):
        (self.storage/"books.json").write_text(json.dumps(data),encoding="utf-8")

    def test_default_reopens_latest_book_at_saved_line(self):
        self.write_books(self.books)
        page = FakePage()
        main(page)
        self.assertIsInstance(page.root.content,ft.GestureDetector)
        layers = page.root.content.content.controls
        self.assertTrue(layers[0].content.shapes[1].value.strip().startswith("Segundo"))
        dot = layers[1].content.shapes[-1]
        self.assertEqual(dot.y,last_line_finger_y(2))
        self.assertEqual(json.loads((self.storage/"books.json").read_text()),self.books)

    def test_settings_from_catalog_turn_reopen_back_on(self):
        self.write_books(self.books)
        Preferences(self.storage).save({"reopen_last":False})
        page = FakePage()
        main(page)
        settings = next(c for c in page.root.content.controls[0].content.controls[0].controls
                        if getattr(c, "tooltip", "") == "Ajustes de lectura")
        settings.on_click(None)
        dialog = page.dialog
        self.assertEqual([a.content for a in dialog.actions],["Listo"])
        row = tab_controls(dialog, "Inicio")[0]
        toggle, label = row.controls
        self.assertEqual(label.value,"Reabrir el último libro")
        self.assertTrue(label.expand)
        self.assertFalse(toggle.value)
        toggle.value = True
        toggle.on_change(SimpleNamespace(control=toggle))
        self.assertTrue(Preferences(self.storage).values["reopen_last"])
        reopened = FakePage()
        main(reopened)
        self.assertIsInstance(reopened.root.content,ft.GestureDetector)

    def test_empty_catalog_or_ready_external_open_starts_in_catalog(self):
        empty = FakePage()
        main(empty)
        self.assertIsInstance(empty.root.content,ft.Stack)
        self.write_books(self.books)
        (self.storage/"android_pdf_inbox"/"ready-demo").mkdir(parents=True)
        inbox = FakePage()
        async def consumer(handle,error):
            pass
        main(inbox,pdf_consumer=consumer)
        self.assertIsInstance(inbox.root.content,ft.Stack)
        self.assertIs(inbox.tasks[0][0],consumer)
