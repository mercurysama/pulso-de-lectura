import unittest

from reader_view import end_panel, update_end_panel


class EndSummaryTests(unittest.TestCase):
    def test_overlays_full_last_screen_and_fits_landscape(self):
        class Meter:
            def stats(self):
                return [("Palabras", 42)]

        for width, height in ((360, 640), (640, 235)):
            footer, note, navigation = end_panel(70, "#101820", lambda _: None)
            self.assertFalse(footer.visible)
            state = {"finished": True, "width": width, "height": height,
                     "margin": 70, "row": 32, "pages": [["texto"] * 18], "index": 0}
            update_end_panel(footer, note, navigation, state, Meter(), lambda: [])
            self.assertTrue(footer.visible)
            self.assertLess(footer.top, 32 * 18)
            self.assertLessEqual(footer.top + footer.height, height)
            self.assertEqual(note.controls[0].value, "Palabras: 42")
            state["finished"] = False
            update_end_panel(footer, note, navigation, state, Meter(), lambda: [])
            self.assertFalse(footer.visible)
