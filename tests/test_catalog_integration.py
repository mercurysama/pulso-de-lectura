from test_flet_binding import settings_tabs
import asyncio
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import flet as ft

from main import main
from test_epub import sample_epub
from test_books import sample_pdf


class CatalogIntegrationTest(unittest.TestCase):
    def test_import_both_formats_and_reopen_recent_first(self):
        sources = [
            ("Primero.pdf", sample_pdf([["Página del libro inicial."]])),
            ("otro.epub", sample_epub()),
        ]
        page = SimpleNamespace(width=360,height=640,services=[],
                               add=lambda root: setattr(page,"root",root))
        inbox = iter(sources)

        async def pick(*_, **options):
            self.assertEqual(options["allowed_extensions"], ["pdf", "epub"])
            name,data = next(inbox)
            return [SimpleNamespace(bytes=data,size=len(data),name=name)]

        def leave_reader():
            page.root.content.content.controls[-1].content.controls[-1].on_click(None)

        def cards():
            return page.root.content.controls[0].content.controls[2].content.controls[1].controls[1:]

        with patch.object(ft.SafeArea,"update"), patch.object(ft.FilePicker,"pick_files",side_effect=pick):
            main(page)
            for _ in sources:
                asyncio.run(page.root.content.controls[-1].content.on_click(None))
                leave_reader()
            self.assertEqual([card.content.content.controls[0].controls[0].value for card in cards()],
                             ["El mapa de Lucía","Primero"])
            self.assertEqual(cards()[0].content.content.controls[0].controls[1].value, "EPUB")
            cards()[1].on_double_tap(None)
            leave_reader()
            self.assertEqual([card.content.content.controls[0].controls[0].value for card in cards()],
                             ["Primero","El mapa de Lucía"])

    def test_fixed_history_owns_scroll_and_reserves_space_for_add_button(self):
        page = SimpleNamespace(width=360,height=640,services=[])
        page.add = lambda root: setattr(page,"root",root)
        with patch.dict("os.environ",{"FLET_APP_STORAGE_DATA":""}), patch.object(ft.SafeArea,"update"):
            main(page)
        body, add = page.root.content.controls
        panel = body.content.controls[-1]
        history = panel.content.controls[-1]
        self.assertIsNone(body.content.scroll)
        self.assertTrue(panel.expand)
        self.assertIsInstance(history,ft.ListView)
        self.assertTrue(history.expand)
        self.assertFalse(history.horizontal)
        self.assertEqual(history.scroll,ft.ScrollMode.ALWAYS)
        self.assertGreater(body.padding.bottom,add.bottom+add.content.height)
        self.assertTrue(callable(add.content.on_click))

    def test_settings_survive_new_app_session(self):
        def new_reader():
            class TestPage:
                width, height = 360, 640
                def __init__(self): self.services = []
                def add(self, root): self.root = root
                def show_dialog(self, dialog): self.dialog = dialog
            page = TestPage()
            main(page)
            page.root.content.controls[0].content.controls[1].on_click(None)
            page.root.content.on_double_tap(None)
            return page

        def mask_sliders(page):
            mask = settings_tabs(page.dialog).content.controls[1].controls[0]
            return [el for el in mask.content.controls if isinstance(el, ft.Slider)]

        with TemporaryDirectory() as directory, patch.dict("os.environ", {"FLET_APP_STORAGE_DATA":directory}), patch.object(ft.SafeArea,"update"):
            first = new_reader()
            for slider, value in zip(mask_sliders(first), [60, 95]):
                slider.value = value
                slider.on_change_end(SimpleNamespace(control=slider))
            second = new_reader()
            self.assertEqual([slider.value for slider in mask_sliders(second)], [60,95])
