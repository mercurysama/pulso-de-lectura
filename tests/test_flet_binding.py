import unittest
from types import SimpleNamespace
from unittest.mock import patch
import flet as ft
import flet.canvas as cv
from main import main
from reader import TOP, ROW, last_line_finger_y

class PageFake:
    width, height = 360, 640
    def add(self, control):
        self.root = control
    def show_dialog(self, dialog):
        self.dialog = dialog
    def pop_dialog(self):
        self.dialog = None

def at(x,y):
    return SimpleNamespace(local_position=ft.Offset(x,y))

class FletBindingTest(unittest.TestCase):
    def setUp(self):
        self.page = PageFake()
        self.page.dialog = None
        main(self.page)
        self.gesture = self.page.root.content
        self.text = self.gesture.content.controls[0].content
        self.mask = self.gesture.content.controls[1].content
    def current_text(self):
        return [s.value for s in self.text.shapes]
    def test_reconocedores_cableados(self):
        before = self.current_text()
        self.gesture.on_pan_down(at(40,150))
        self.gesture.on_pan_update(at(210,220))
        self.assertEqual(self.current_text(),before)
        self.assertEqual(self.mask.shapes[1].y-self.mask.shapes[0].height,ROW)
        self.gesture.on_double_tap(None)
        self.assertIsNotNone(self.page.dialog)
        self.assertEqual(self.current_text(),before)
        self.page.dialog.actions[-1].on_click(None)
        self.gesture.on_tap_up(at(330,80))
        self.assertNotEqual(self.current_text(),before)
        self.gesture.on_tap_up(at(40,80))
        self.assertEqual(self.current_text(),before)
    def test_dismissal_does_not_block_next_tap(self):
        before = self.current_text()
        self.gesture.on_double_tap(None)
        self.page.dialog.on_dismiss(None)
        self.gesture.on_tap_up(at(330,80))
        self.assertNotEqual(self.current_text(),before)
    def test_guide_and_auto_advance_only_at_end(self):
        before = self.current_text()
        self.assertIsInstance(self.mask.shapes[-1], cv.Circle)
        self.gesture.on_pan_down(at(180,80))
        self.gesture.on_pan_update(at(180,150))
        self.gesture.on_pan_end(None)
        self.assertEqual(self.current_text(),before)
        self.assertFalse(any(isinstance(item,cv.Circle) for item in self.mask.shapes))
        last_y = last_line_finger_y(len(self.text.shapes))
        self.gesture.on_pan_update(at(180,last_y))
        self.assertEqual(len(self.mask.shapes),2)
        self.gesture.on_pan_end(None)
        self.assertEqual(self.current_text(),before)
        self.gesture.on_pan_update(at(180,630))
        self.assertEqual(len(self.mask.shapes),1)
        self.assertEqual(self.current_text(),before)
        self.gesture.on_pan_end(None)
        self.assertNotEqual(self.current_text(),before)
        self.assertIsInstance(self.mask.shapes[-1], cv.Circle)
        for _ in range(15):
            self.gesture.on_pan_update(at(180,1000))
            self.gesture.on_pan_end(None)
        last = self.current_text()
        self.gesture.on_pan_update(at(180,1000))
        self.gesture.on_pan_end(None)
        self.assertEqual(self.current_text(),last)
    def test_margin_setting_reflows_and_moves_trigger(self):
        self.gesture.on_double_tap(None)
        slider = next(c for c in self.page.dialog.content.controls if isinstance(c,ft.Slider))
        slider.value = 72
        slider.on_change_end(SimpleNamespace(control=slider))
        self.page.dialog.actions[-1].on_click(None)
        self.gesture.on_pan_update(at(40,575))
        self.assertEqual(len(self.mask.shapes),1)
        self.gesture.on_pan_update(at(40,567))
        self.assertEqual(len(self.mask.shapes),2)
    def test_resize_and_last_line(self):
        self.text.on_resize(SimpleNamespace(width=710,height=350))
        self.gesture.on_pan_update(at(40,last_line_finger_y(len(self.text.shapes))))
        start = TOP + ROW*(len(self.text.shapes)-1)
        self.assertEqual(self.mask.shapes[0].height,start)
        self.assertEqual(self.mask.shapes[1].y,start+ROW)

if __name__ == "__main__":
    unittest.main()
