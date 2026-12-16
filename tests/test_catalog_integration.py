from test_flet_binding import settings_tabs
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import flet as ft

from main import main
from test_epub import sample_epub
from test_books import sample_pdf


def catalog_lists(page):
    panel = page.root.content.controls[0].content.controls[2]
    return panel.content.content.controls[1].controls


def book_heading(card):
    return card.content.controls[0].controls[0]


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
            return catalog_lists(page)[0].controls[1:]

        with patch.object(ft.SafeArea,"update"), patch.object(ft.FilePicker,"pick_files",side_effect=pick):
            main(page)
            for _ in sources:
                asyncio.run(page.root.content.controls[-1].content.on_click(None))
                leave_reader()
            self.assertEqual([book_heading(card).content.controls[0].value for card in cards()],
                             ["El mapa de Lucía","Primero"])
            self.assertEqual(book_heading(cards()[0]).content.controls[1].value, "EPUB")
            book_heading(cards()[1]).on_double_tap(None)
            leave_reader()
            self.assertEqual([book_heading(card).content.controls[0].value for card in cards()],
                             ["Primero","El mapa de Lucía"])

    def test_fixed_history_owns_scroll_and_reserves_space_for_add_button(self):
        page = SimpleNamespace(width=360,height=640,services=[])
        page.add = lambda root: setattr(page,"root",root)
        with patch.dict("os.environ",{"FLET_APP_STORAGE_DATA":""}), patch.object(ft.SafeArea,"update"):
            main(page)
        body, add = page.root.content.controls
        panel = body.content.controls[-1]
        tabbar = panel.content.content.controls[0]
        self.assertEqual([tab.label for tab in tabbar.tabs],["Historial","Favoritos"])
        history, favorites = catalog_lists(page)
        self.assertEqual(favorites.scroll,ft.ScrollMode.ALWAYS)
        self.assertTrue(favorites.expand)
        self.assertIsNone(body.content.scroll)
        self.assertTrue(panel.expand)
        self.assertIsInstance(history,ft.ListView)
        self.assertTrue(history.expand)
        self.assertFalse(history.horizontal)
        self.assertEqual(history.scroll,ft.ScrollMode.ALWAYS)
        self.assertGreater(body.padding.bottom,add.bottom+add.content.height)
        self.assertTrue(callable(add.content.on_click))

    def test_favorite_status_survives_a_new_session_and_keeps_full_title(self):
        title = "Título muy largo " + "que sigue durante bastante espacio " * 5
        def app():
            page = SimpleNamespace(width=360,height=640,services=[])
            page.add = lambda root: setattr(page,"root",root)
            main(page)
            return page
        with TemporaryDirectory() as directory, patch.dict("os.environ",{"FLET_APP_STORAGE_DATA":directory}), patch.object(ft.SafeArea,"update"):
            db = Path(directory)/"books.json"
            db.write_text(json.dumps({"k":{"title":title,"text":"Contenido","format":"epub"}}))
            page = app()
            history, favorites = catalog_lists(page)
            card = history.controls[1]
            heading = book_heading(card)
            text, kind = heading.content.controls
            self.assertEqual((text.value,text.max_lines,text.overflow),(title,1,ft.TextOverflow.ELLIPSIS))
            self.assertEqual(kind.value,"EPUB")
            star = card.content.controls[0].controls[-1]
            self.assertEqual(star.icon,ft.Icons.STAR_BORDER_ROUNDED)
            self.assertEqual(len(favorites.controls),1)
            star.on_click(None)
            self.assertIsInstance(page.root.content,ft.Stack)
            self.assertEqual(star.icon,ft.Icons.STAR_ROUNDED)
            self.assertEqual(star.icon_color,"#F4C95D")
            self.assertEqual(len(favorites.controls),2)
            self.assertEqual(book_heading(favorites.controls[1]).content.controls[0].max_lines,1)
            self.assertTrue(json.loads(db.read_text())["k"]["favorite"])
            refreshed_history, refreshed_favorites = catalog_lists(app())
            self.assertEqual(len(refreshed_favorites.controls),2)
            self.assertEqual(json.loads(db.read_text())["k"]["title"],title)
            mark = refreshed_favorites.controls[1].content.controls[0].controls[-1]
            mark.on_click(None)
            self.assertEqual(len(refreshed_favorites.controls),1)
            self.assertEqual(refreshed_history.controls[1].content.controls[0].controls[-1].icon,ft.Icons.STAR_BORDER_ROUNDED)
            self.assertEqual(len(catalog_lists(app())[1].controls),1)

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
