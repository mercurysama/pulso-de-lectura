import asyncio
import json
from unittest.mock import patch
from test_flet_binding import at
import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

from reading_goals import DAILY_WORDS, add_words, progress
from reading_goals_view import show_goals
from test_reopen import FakePage


class GoalsTest(unittest.TestCase):
    def test_monday_reset_retains_earned_trophies_across_books(self):
        books = [{}, {}]
        monday = date(2026, 12, 14)
        for i in range(7):
            day = monday + timedelta(days=i)
            for record in books:
                add_words(record, DAILY_WORDS//2, day)
        add_words(books[0], -500, monday)
        count, week, trophies = progress(books, date(2026, 12, 21))
        self.assertEqual((count, week), (0, 0))
        self.assertEqual([(t.period,t.rank) for t in trophies],
            [("Metas diarias",0),("Metas diarias",1),("Reto semanal",0),
             ("Reto semanal",1),("Reto semanal",2)])

    def test_guide_measures_new_lines_and_shows_progress_in_library(self):
        from reader import last_line_finger_y
        from test_reader_navigation import ReaderNavigationTest
        case = ReaderNavigationTest()
        self.addCleanup(case.doCleanups)
        case.setUp()
        page, reader, layers = case.app()
        with patch("main.monotonic") as clock:
            for start in (1, 4):
                clock.return_value = start
                marker = layers[1].content.shapes[-1]
                reader.on_pan_down(at(marker.x, marker.y))
                reader.on_pan_start(at(marker.x, marker.y))
                reader.on_pan_update(at(marker.x,last_line_finger_y(1)))
                clock.return_value += 1
                reader.on_pan_update(at(marker.x,last_line_finger_y(2)))
                reader.on_pan_end(None)
        saved = json.loads(case.books.read_text())["demo"]
        measured = sum(saved["goal_words_by_day"].values())
        self.assertGreater(measured, 0)
        self.assertEqual(saved["words"], measured)
        reader.on_double_tap(None)
        next(a for a in page.dialog.actions if a.content == "Mis libros").on_click(None)
        header = page.root.content.controls[0].content.controls[0].controls
        next(c for c in header if getattr(c, "tooltip", "") == "Logros").on_click(None)
        self.assertEqual(page.dialog.content.content.controls[0].value,
                         f"Meta de hoy: {measured}/{DAILY_WORDS} palabras")

    def test_share_only_after_approval_and_uses_title_selection(self):
        page = FakePage()
        record = {}
        for i in range(3):
            add_words(record, DAILY_WORDS, date(2026, 12, 14)+timedelta(days=i))
        share = AsyncMock()
        show_goals(page, [record], "Mi libro", share)
        trophy = page.dialog.content.content.controls[3]
        trophy.controls[-1].on_click(None)
        desc, checkbox = page.dialog.content.controls
        self.assertIn("Mi libro", desc.value)
        share.assert_not_called()
        checkbox.value = False
        checkbox.on_change(SimpleNamespace(control=checkbox))
        self.assertNotIn("Mi libro", desc.value)
        asyncio.run(page.dialog.actions[-1].on_click(None))
        share.assert_awaited_once_with(desc.value)
