"""The settings and both visible touch handles drive the same reader."""
import tempfile
import unittest
from types import SimpleNamespace

import flet as ft
import flet.canvas as cv

from reader_prefs import Preferences
from reader_view import guide_anchors
import test_flet_binding as binding_tools
from test_flet_binding import settings_tabs, at


class GuidePointsTest(unittest.TestCase):
    def test_setting_persists_and_old_preferences_default_to_center(self):
        with tempfile.TemporaryDirectory() as directory:
            prefs = Preferences(directory)
            self.assertEqual(prefs.values["guide_points"], "Uno")
            prefs.save({"guide_points": "Dos"})
            self.assertEqual(Preferences(directory).values["guide_points"], "Dos")
            prefs.save({"guide_points": 2})
            self.assertEqual(Preferences(directory).values["guide_points"], "Uno")
        for width in (144, 360, 640, 1024):
            a, b = guide_anchors(width, "Dos")
            self.assertGreaterEqual(a, 48)
            self.assertEqual(b, width - a)
            self.assertGreater(b - a, 44)

    def test_either_dot_drags_one_mask_and_restores_its_side(self):
        binding = binding_tools.FletBindingTest()
        binding.setUp()
        gesture = binding.gesture

        def dots():
            return [part for part in binding.mask.shapes if isinstance(part, cv.Circle)]

        def set_mode(mode):
            gesture.on_double_tap(None)
            tab = settings_tabs(binding.page.dialog).content.controls[1].controls[0]
            setting = next(c for c in tab.content.controls
                           if isinstance(c, ft.Dropdown) and c.label == "Puntos de guía")
            setting.value = mode
            setting.on_select(SimpleNamespace(control=setting))
            next(a for a in binding.page.dialog.actions if a.content == "Seguir leyendo").on_click(None)

        self.assertEqual([p.x for p in dots()], [180])
        set_mode("Dos")
        self.assertEqual([p.x for p in dots()], [72, 288])
        for i, side in enumerate((72, 288)):
            y = dots()[i].y
            gesture.on_pan_down(at(side, y))
            gesture.on_pan_start(at(side, y))
            gesture.on_pan_update(at(side + 16, y + 30))
            self.assertEqual(dots()[i].x, side + 16)
            self.assertEqual(dots()[1-i].x, 360 - side)
            self.assertEqual(dots()[0].y, dots()[1].y)
            gesture.on_pan_end(None)
            self.assertEqual([p.x for p in dots()], [72, 288])
        set_mode("Uno")
        self.assertEqual([p.x for p in dots()], [180])
