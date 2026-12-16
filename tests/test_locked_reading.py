import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import flet as ft

from locked_reading import REQUEST, RESULT, accept_result, arm
from main import main
from reader_prefs import DEFAULTS
from test_flet_binding import PageFake, settings_tabs


SETTINGS = dict(DEFAULTS, row=32, cell_factor=.62, theme=("#101820","#EDF4F6"))

class LockedReadingTest(unittest.TestCase):
    def test_only_selected_existing_books_and_one_shot_positions(self):
        books = {
            "demo": {"title": "Elegido", "text": "Érase una vez un bosque.", "anchor": 5},
            "private": {"title": "No elegido", "text": "No debe ir al modo Cacomixtle.", "anchor": 4},
        }
        with TemporaryDirectory() as target:
            session = arm(target, books, ["demo"], width=360, height=540, settings=SETTINGS)
            payload = json.loads((Path(target) / REQUEST).read_text())
            self.assertEqual([row["id"] for row in payload["books"]], ["demo"])
            self.assertEqual(payload["token"], session[0])
            self.assertNotIn("No elegido", json.dumps(payload, ensure_ascii=False))
            with self.assertRaises(ValueError):
                arm(target, books, ["unavailable"], width=360, height=540, settings=SETTINGS)
            result = Path(target) / RESULT
            result.write_text(json.dumps(dict(token="bad", positions={"demo": 9})))
            self.assertFalse(accept_result(target, session, books))
            self.assertFalse(result.exists())
            result.write_text(json.dumps(dict(token=session[0], positions={"demo": 7, "private": 9})))
            self.assertTrue(accept_result(target, session, books))
            self.assertEqual((books["demo"]["anchor"], books["private"]["anchor"]), (7,4))
            self.assertFalse(result.exists())

    def test_disabled_by_default_then_catalog_selection(self):
        with TemporaryDirectory() as storage:
            books = {"chosen":{"title":"Elegido","text":"Texto de lectura."},
                     "hidden":{"title":"No elegido","text":"Texto privado."}}
            (Path(storage)/"books.json").write_text(json.dumps(books))
            page = PageFake()
            page.services = []
            page.platform = ft.PagePlatform.ANDROID
            with patch.object(ft.SafeArea,"update",lambda _: None), patch.dict(os.environ,{"FLET_APP_STORAGE_DATA":storage}):
                main(page)
                def header():
                    return page.root.content.controls[0].content.controls[0].controls
                self.assertEqual(len(header()),2)
                header()[-1].on_click(None)
                tabs = settings_tabs(page.dialog).content.controls[1]
                row = tabs.controls[4].content.controls[2]
                toggle, title = row.controls
                self.assertEqual(title.value,"Modo Cacomixtle")
                self.assertTrue(title.expand)
                self.assertFalse(toggle.value)
                toggle.value = True
                toggle.on_change(SimpleNamespace(control=toggle))
                self.assertTrue(json.loads((Path(storage)/"reader-settings.json").read_text())["locked_reading"])
                page.dialog.actions[0].on_click(None)
                self.assertEqual(header()[1].tooltip,"Modo Cacomixtle")
                header()[1].on_click(None)
                checkbox = next(c for c in page.dialog.content.content.controls
                                if isinstance(c,ft.Checkbox) and c.label=="Elegido")
                checkbox.value = True
                page.dialog.actions[1].on_click(None)
                payload = json.loads((Path(storage)/REQUEST).read_text())
                self.assertEqual([b["id"] for b in payload["books"]],["chosen"])
                self.assertEqual(payload["theme"], ["#101820", "#EDF4F6"])

if __name__ == "__main__":
    unittest.main()
