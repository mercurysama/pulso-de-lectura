"""A synthetic pre-1.0 profile must round-trip without changing book identity."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import flet as ft

from main import main
from reader import SAMPLE
from test_epub import sample_epub
from test_flet_binding import tab_controls, at, settings_tabs
from test_reopen import FakePage


class ProfileCompatibilityTest(unittest.TestCase):
    def test_existing_favorite_bookmark_metrics_and_settings_survive_reopen_and_exit(self):
        with TemporaryDirectory() as directory, patch.dict(
            os.environ, {"FLET_APP_STORAGE_DATA":directory}
        ), patch.object(ft.SafeArea,"update"):
            root = Path(directory)
            original = {"title":"Lector de prueba", "text":SAMPLE, "format":"epub",
                        "epub_chapters":2, "opened_order":9, "anchor":55, "page":0,
                        "favorite":True, "bookmarks":[55], "finished":True,
                        "seen":[0,1], "seconds":4.5, "words":20}
            prefs = {"snap":False,"marker":"Ámbar","margin":56,"opacity":95,
                     "theme":"Noche cálida","font":"Serif","font_size":20,
                     "padding":24,"reopen_last":True}
            db, settings = root/"books.json", root/"reader-settings.json"
            db.write_text(json.dumps({"id-previo":original}),encoding="utf-8")
            settings.write_text(json.dumps(prefs),encoding="utf-8")
            page = FakePage()
            page.platform = ft.PagePlatform.ANDROID
            main(page)
            gesture = page.root.content
            gesture.on_double_tap(None)
            tabs = settings_tabs(page.dialog).content.controls[1].controls
            self.assertFalse(next(c.value for c in tab_controls(page.dialog, "Texto", "Máscara") if isinstance(c, ft.Switch)))
            self.assertEqual(next(c.value for c in tab_controls(page.dialog, "Texto", "Máscara") if isinstance(c, ft.Dropdown) and c.label == "Color del punto"),"Ámbar")
            self.assertEqual(tabs[3].content.controls[0].value,"Noche cálida")
            marker = tabs[1].content.controls[1]
            marker.on_click(None)
            self.assertIsNone(page.dialog)
            gesture.on_double_tap(None)
            asyncio.run(next(x for x in page.dialog.actions if x.content=="Salir").on_click(None))
            self.assertTrue((root/".pulso-exit").is_file())
            record = json.loads(db.read_text(encoding="utf-8"))["id-previo"]
            self.assertEqual({k:record[k] for k in ("favorite","bookmarks","finished","seen","seconds","words","opened_order")},
                             {k:original[k] for k in ("favorite","bookmarks","finished","seen","seconds","words","opened_order")})
            self.assertEqual(json.loads(settings.read_text(encoding="utf-8")),prefs)

    def test_pending_same_epub_keeps_id_data_and_precedence(self):
        with TemporaryDirectory() as directory, patch.dict(
            os.environ, {"FLET_APP_STORAGE_DATA":directory}
        ), patch.object(ft.SafeArea,"update"):
            root = Path(directory)
            data = sample_epub()
            key = hashlib.sha256(data).hexdigest()
            record = {"title":"Libro guardado","text":SAMPLE,"format":"epub","epub_chapters":2,
                      "favorite":True,"anchor":0,"bookmarks":[0],"opened_order":1}
            db = root/"books.json"
            db.write_text(json.dumps({key:record}),encoding="utf-8")
            (root/"android_pdf_inbox"/"ready-test").mkdir(parents=True)
            async def receive(handle,error):
                self.assertTrue(await handle("mismo.epub",data))
            page = FakePage()
            main(page,pdf_consumer=receive)
            self.assertIsInstance(page.root.content,ft.Stack)
            consumer, handle, error = page.tasks[0]
            asyncio.run(consumer(handle,error))
            self.assertIsInstance(page.root.content,ft.GestureDetector)
            current = json.loads(db.read_text(encoding="utf-8"))
            self.assertEqual(list(current),[key])
            self.assertTrue(current[key]["favorite"])
            self.assertEqual(current[key]["bookmarks"],[0])
            self.assertEqual(current[key]["opened_order"],2)
