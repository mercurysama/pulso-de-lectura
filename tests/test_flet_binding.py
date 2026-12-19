import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import flet as ft
import flet.canvas as cv
from main import main, POINT_OFFSET, START_Y, POINT_RADIUS
from reader import TOP, ROW, last_line_finger_y
from reader_view import FOCUS_SLIDER_COLOR, REST_SLIDER_COLOR, settings_dialog, tomato_center, tomato_hit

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

def settings_tabs(dialog):
    return dialog.content.content.controls[-1].content

def tab_controls(dialog, label, section=None):
    bar, view = settings_tabs(dialog).content.controls
    index = next(i for i, tab in enumerate(bar.tabs) if tab.label == label)
    controls = view.controls[index].content.controls
    if section is not None:
        controls = next(panel.content.controls for panel in controls
                        if panel.content.controls[0].value == section)
    return controls


class FletBindingTest(unittest.TestCase):
    def setUp(self):
        self.page = PageFake()
        self.page.dialog = None
        main(self.page, start_in_catalog=False)
        self.gesture = self.page.root.content
        self.text = self.gesture.content.controls[0].content
        self.mask = self.gesture.content.controls[1].content
    def current_text(self):
        return [s.value for s in self.text.shapes]
    def test_reconocedores_cableados(self):
        before = self.current_text()
        self.gesture.on_pan_start(at(40,150))
        self.gesture.on_pan_update(at(210,220))
        self.assertEqual(self.current_text(),before)
        self.assertEqual(self.mask.shapes[1].y-self.mask.shapes[0].height,ROW)
        self.gesture.on_double_tap(None)
        self.assertIsNotNone(self.page.dialog)
        self.assertEqual(self.current_text(),before)
        next(a for a in self.page.dialog.actions if a.content == "Seguir leyendo").on_click(None)
        self.gesture.on_tap_up(at(320,80))
        self.assertNotEqual(self.current_text(),before)
        self.gesture.on_tap_up(at(40,80))
        self.assertEqual(self.current_text(),before)
    def test_side_edge_swipes_leave_line_and_screen_unchanged(self):
        self.gesture.on_pan_down(at(180,155))
        self.gesture.on_pan_start(at(180,155))
        self.gesture.on_pan_update(at(180,155))
        self.gesture.on_pan_end(None)
        initial = (self.current_text(), self.mask.shapes[0].height, self.mask.shapes[-1].y)
        for x in (4, 356):
            for stop in (self.gesture.on_pan_cancel, self.gesture.on_pan_end):
                self.gesture.on_pan_down(at(x,155))
                self.gesture.on_pan_start(at(180,230))
                self.gesture.on_pan_update(at(180,630))
                stop(None)
                self.assertEqual((self.current_text(), self.mask.shapes[0].height,
                                  self.mask.shapes[-1].y), initial)
            self.gesture.on_tap_up(at(x,155))
            self.assertEqual(self.current_text(), initial[0])

    def test_small_font_waits_until_entire_next_line_clears_finger(self):
        self.gesture.on_double_tap(None)
        view = settings_tabs(self.page.dialog).content.controls[1]
        size = next(c for c in tab_controls(self.page.dialog, "Texto", "Texto") if isinstance(c,ft.Slider))
        size.value = 12
        size.on_change_end(SimpleNamespace(control=size))
        next(a for a in self.page.dialog.actions if a.content == "Seguir leyendo").on_click(None)
        y = last_line_finger_y(2,27)
        self.gesture.on_pan_start(at(180,y-1))
        self.assertEqual(self.mask.shapes[0].height, TOP)
        self.gesture.on_pan_update(at(180,y))
        self.assertEqual(self.mask.shapes[0].height, TOP+27)
        self.assertLess(self.mask.shapes[1].y, y)

    def test_dismissal_does_not_block_next_tap(self):
        before = self.current_text()
        self.gesture.on_double_tap(None)
        self.page.dialog.on_dismiss(None)
        self.gesture.on_tap_up(at(320,80))
        self.assertNotEqual(self.current_text(),before)
    def test_guide_and_auto_advance_only_at_end(self):
        before = self.current_text()
        self.assertIsInstance(self.mask.shapes[-1], cv.Circle)
        self.gesture.on_pan_start(at(180,80))
        self.gesture.on_pan_update(at(180,150))
        self.gesture.on_pan_end(None)
        self.assertEqual(self.current_text(),before)
        self.assertIsInstance(self.mask.shapes[-1], cv.Circle)
        self.assertEqual((self.mask.shapes[-1].x, self.mask.shapes[-1].y),(180,150+POINT_OFFSET))
        last_y = last_line_finger_y(len(self.text.shapes))
        self.gesture.on_pan_update(at(180,last_y))
        self.assertEqual(len(self.mask.shapes),4)
        self.gesture.on_pan_end(None)
        self.assertEqual(self.current_text(),before)
        self.gesture.on_pan_update(at(180,630))
        self.assertEqual(len(self.mask.shapes),2)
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
    def test_point_follows_both_axes_and_clamps_to_viewport(self):
        self.gesture.on_pan_start(at(50,100))
        self.gesture.on_pan_update(at(100,200))
        dot = self.mask.shapes[-1]
        self.assertEqual((dot.x,dot.y),(100,200+POINT_OFFSET))
        self.gesture.on_pan_end(None)
        self.assertEqual((self.mask.shapes[-1].x,self.mask.shapes[-1].y),(self.page.width/2,dot.y))
        self.gesture.on_pan_update(at(750,650))
        self.assertEqual(self.mask.shapes[-1].x,self.page.width-POINT_RADIUS)
        self.assertEqual(self.mask.shapes[-1].y,self.page.height-POINT_RADIUS)
        self.gesture.on_pan_end(None)
        self.assertEqual((self.mask.shapes[-1].x,self.mask.shapes[-1].y),(self.page.width/2,START_Y))
    def test_black_mask_opacity_does_not_change_margin(self):
        self.assertEqual(self.mask.shapes[0].paint.color,ft.Colors.with_opacity(.90,ft.Colors.BLACK))
        self.gesture.on_double_tap(None)
        knob=next(c for c in tab_controls(self.page.dialog, "Texto", "Máscara") if isinstance(c,ft.Slider) and c.min==90)
        knob.value=95
        knob.on_change_end(SimpleNamespace(control=knob))
        next(a for a in self.page.dialog.actions if a.content == "Seguir leyendo").on_click(None)
        self.assertEqual(self.mask.shapes[0].paint.color,ft.Colors.with_opacity(.95,ft.Colors.BLACK))
        self.gesture.on_pan_update(at(180,630))
        self.assertEqual(self.mask.shapes[0].paint.color,ft.Colors.BLACK)
        self.assertIsInstance(self.mask.shapes[-1], cv.Circle)
    def test_margin_setting_reflows_and_moves_trigger(self):
        self.gesture.on_double_tap(None)
        slider = next(c for c in tab_controls(self.page.dialog, "Texto", "Máscara") if isinstance(c,ft.Slider) and c.min == 24)
        slider.value = 72
        slider.on_change_end(SimpleNamespace(control=slider))
        next(a for a in self.page.dialog.actions if a.content == "Seguir leyendo").on_click(None)
        self.gesture.on_pan_update(at(40,575))
        self.assertEqual(len(self.mask.shapes),2)
        self.gesture.on_pan_update(at(40,567))
        self.assertEqual(len(self.mask.shapes),4)
    def test_real_tabs_themes_do_not_recolor_mask(self):
        self.gesture.on_double_tap(None)
        tabs = settings_tabs(self.page.dialog)
        self.assertIsInstance(tabs,ft.Tabs)
        self.assertEqual([tab.label for tab in tabs.content.controls[0].tabs],["Texto","Marcadores","Capítulos","Temas","Inicio","Pomodoro","Fuentes","Acerca de"])
        view = tabs.content.controls[1]
        theme = view.controls[3].content.controls[0]
        theme.value = "Noche cálida"
        theme.on_select(SimpleNamespace(control=theme))
        self.assertEqual(self.gesture.content.controls[0].bgcolor,"#201815")
        self.assertEqual(self.text.shapes[0].style.color,"#F0D3AB")
        self.assertEqual(self.mask.shapes[-2].paint.color,ft.Colors.BLACK)
        size = next(c for c in tab_controls(self.page.dialog, "Texto", "Texto") if isinstance(c,ft.Slider))
        size.value=24
        size.on_change_end(SimpleNamespace(control=size))
        self.assertEqual(self.text.shapes[0].style.size,24)
        self.assertEqual(self.mask.shapes[1].y-self.mask.shapes[0].height,39)

    def test_catalog_header_names_pulso_and_library(self):
        page = PageFake()
        page.services = []
        with patch.object(ft.SafeArea, "update", lambda _: None):
            main(page, start_in_catalog=True)
        header = page.root.content.controls[0].content.controls[0].controls[0]
        self.assertEqual([label.value for label in header.controls], ["Pulso de Lectura", "Biblioteca"])
        self.assertFalse(any(isinstance(control,ft.TextButton)
                             for control in page.root.content.controls[0].content.controls))

    def test_about_shows_the_same_version_as_the_apk_build(self):
        import tomllib
        from pathlib import Path
        self.gesture.on_double_tap(None)
        tabs = settings_tabs(self.page.dialog)
        self.assertEqual(tabs.content.controls[0].tabs[-1].label, "Acerca de")
        config = Path(__file__).resolve().parents[1] / "pyproject.toml"
        version = tomllib.loads(config.read_text(encoding="utf-8"))["project"]["version"]
        about = tabs.content.controls[1].controls[-1].content.controls
        self.assertIn(f"Versión {version}", [line.value for line in about])

    def test_tomato_tap_pauses_resumes_without_moving_screen(self):
        info = self.gesture.content.controls[-2].content
        self.assertEqual(len(info.shapes),4)
        self.gesture.on_double_tap(None)
        switch = tab_controls(self.page.dialog, "Pomodoro")[0]
        self.assertFalse(switch.value)
        switch.value = True
        switch.on_change(SimpleNamespace(control=switch))
        next(a for a in self.page.dialog.actions if a.content == "Seguir leyendo").on_click(None)
        before = self.current_text()
        self.gesture.on_tap_up(at(*tomato_center(360,640,32)))
        self.assertTrue(any(isinstance(s,cv.Rect) and s.paint.color == "#F0F2F5" for s in info.shapes))
        self.assertEqual(self.current_text(),before)
        self.gesture.on_tap_up(at(*tomato_center(360,640,32)))
        self.assertFalse(any(isinstance(s,cv.Rect) and s.paint.color == "#F0F2F5" for s in info.shapes))
        self.assertEqual(self.current_text(),before)

    def test_footer_stays_inside_the_adjustable_control_strip(self):
        pointer = self.gesture.content.controls[-2]
        self.assertIsInstance(pointer, ft.TransparentPointer)
        info = pointer.content
        clock, session, page_number = info.shapes[:3]
        self.assertEqual([clock.x, session.x, page_number.x], [10, 180, 350])
        self.assertRegex(clock.value, r"^\d{2}:\d{2}$")
        self.assertRegex(session.value, r"^\d{2}:\d{2}:\d{2}$")
        self.assertRegex(page_number.value, r"^Pant\. 1/\d+$")
        self.gesture.on_tap_up(at(300,100))
        self.assertRegex(info.shapes[2].value, r"^Pant\. 2/\d+$")
        self.gesture.on_double_tap(None)
        slider = next(c for c in tab_controls(self.page.dialog, "Texto", "Máscara") if isinstance(c,ft.Slider) and c.min == 24)
        slider.value = 72
        slider.on_change_end(SimpleNamespace(control=slider))
        self.assertEqual([item.y for item in info.shapes], [580, 580, 575, 586])

    def test_pomodoro_sliders_display_and_save_minutes_independently(self):
        from tempfile import TemporaryDirectory
        from reader_prefs import Preferences
        with TemporaryDirectory() as directory:
            prefs = Preferences(directory)
            state = {**prefs.values, "catalog": True, "height": 640}
            def save(key, value):
                state[key] = value
                prefs.save(state)
            def controls():
                dialog = settings_dialog(
                    state, set_pref=save, bookmark_controls=lambda: [],
                    page_slider=None, dismissed=None, close_menu=None,
                    show_catalog=None, exit_app=None)
                return tab_controls(dialog, "Pomodoro")
            for index, value, color in ((2, 31, FOCUS_SLIDER_COLOR),
                                        (3, 8, REST_SLIDER_COLOR),
                                        (4, 21, REST_SLIDER_COLOR)):
                label, knob = controls()[index].controls
                self.assertEqual((knob.active_color, knob.thumb_color), (color, color))
                knob.value = value
                event = SimpleNamespace(control=knob)
                knob.on_change(event)
                self.assertEqual(label.controls[1].value, f"{value} min")
                knob.on_change_end(event)
            restarted = Preferences(directory)
            self.assertEqual([restarted.values[k] for k in
                             ("focus_minutes","break_minutes","long_break_minutes")], [31,8,21])
            self.assertFalse(restarted.values["pomodoro"])
            state.update(restarted.values)
            self.assertEqual([controls()[i].controls[0].controls[1].value for i in (2,3,4)],
                             ["31 min","8 min","21 min"])

    def test_tomato_touch_area_tracks_top_of_strip(self):
        for margin in (24, 32, 72):
            x, y = tomato_center(360,640,margin)
            self.assertEqual(y,640-margin+12)
            self.assertTrue(tomato_hit(x,y,360,640,margin))
            self.assertFalse(tomato_hit(x,639-margin,360,640,margin))
        self.assertFalse(tomato_hit(x,639,360,640,72))

    def test_screen_metrics_measure_visible_guide_and_reset_after_paging(self):
        with patch("main.monotonic") as reading_clock:
            reading_clock.return_value = 10.0
            self.text.on_resize(SimpleNamespace(width=360,height=640))
            f = last_line_finger_y(1)
            # Waiting with the screen open, and holding elsewhere, do not count.
            reading_clock.return_value = 20
            self.gesture.on_pan_down(at(110,f))
            reading_clock.return_value = 30
            self.gesture.on_pan_cancel(None)
            # A stationary hold on the point still counts, even without a drag.
            reading_clock.return_value = 40
            self.gesture.on_pan_down(at(180,f))
            reading_clock.return_value = 41
            self.gesture.on_pan_cancel(None)
            # A later valid hold adds to the same screen, without the idle gap.
            reading_clock.return_value = 60
            self.gesture.on_pan_down(at(180,f))
            self.gesture.on_pan_start(at(180,f))
            self.gesture.on_pan_update(at(180,last_line_finger_y(2)))
            reading_clock.return_value = 61.5
            self.gesture.on_pan_end(None)
            reading_clock.return_value = 100
            hud = self.gesture.content.controls[-2].content
            self.assertEqual(hud.shapes[3].value,"0:00 · — ppm")
            from books import words
            screen_words = sum(words(item.value) for item in self.text.shapes)
            self.gesture.on_tap_up(at(320,100))
            self.assertEqual(hud.shapes[3].value, f"0:02 · {round(screen_words*60/2.5)} ppm")
            self.gesture.on_tap_up(at(40,100))
            self.assertEqual(hud.shapes[3].value, f"0:02 · {round(screen_words*60/2.5)} ppm")

    def test_pace_refreshes_after_four_consecutive_drag_advances(self):
        width, height = 320, 290
        self.text.on_resize(SimpleNamespace(width=width,height=height))
        hud = self.gesture.content.controls[-2].content
        from books import words
        with patch("main.monotonic") as clock:
            for ordinal, duration in enumerate((3.0, .65, 2.25, 4.5)):
                start = 100 + ordinal * 15
                clock.return_value = start
                marker = self.mask.shapes[-1]
                screen_words = sum(words(item.value) for item in self.text.shapes)
                self.assertGreater(screen_words, 0)
                self.gesture.on_pan_down(at(marker.x,marker.y))
                self.gesture.on_pan_start(at(marker.x,marker.y))
                # An identical layout notification should not reset an active hold.
                self.text.on_resize(SimpleNamespace(width=width,height=height))
                clock.return_value = start + duration
                self.gesture.on_pan_update(at(marker.x,height-2))
                self.gesture.on_pan_end(None)
                self.assertTrue(hud.shapes[2].value.startswith(f"Pant. {ordinal+2}/"))
                self.assertEqual(hud.shapes[3].value,
                    f"0:{int(duration):02d} · {round(screen_words*60/duration)} ppm")

            # Skipping a screen without guide contact must not reuse the previous score.
            self.gesture.on_tap_up(at(width-40,100))
            self.assertEqual(hud.shapes[3].value, "0:00 · — ppm")

    def test_sources_before_credits_links_to_gutenberg(self):
        self.gesture.on_double_tap(None)
        tabs = settings_tabs(self.page.dialog)
        bar, view = tabs.content.controls
        self.assertEqual([tab.label for tab in bar.tabs[-2:]], ["Fuentes", "Acerca de"])
        self.assertEqual(tabs.length, len(view.controls))
        links = [item for item in view.controls[-2].content.controls
                 if isinstance(item, ft.TextButton)]
        with patch.object(ft.UrlLauncher, "launch_url") as launch:
            for button in links:
                asyncio.run(button.on_click(None))
        self.assertEqual([call.args[0] for call in launch.await_args_list],
                         ["https://www.gutenberg.org/",
                          "https://www.gutenberg.org/browse/languages/es",
                          "https://pruebat.org/biblioteca-digital"])
        self.assertTrue(all(call.kwargs["mode"] is ft.LaunchMode.EXTERNAL_APPLICATION
                            for call in launch.await_args_list))

    def test_text_alignment_changes_anchor_without_reflow(self):
        self.assertTrue(all(item.alignment == ft.Alignment.CENTER and item.x == 180
                            for item in self.text.shapes))
        before = [item.value for item in self.text.shapes]
        self.gesture.on_double_tap(None)
        tab = tab_controls(self.page.dialog, "Texto", "Texto")
        control = next(c for c in tab if isinstance(c,ft.Dropdown) and c.label=="Alineación")
        self.assertEqual(control.value,"Centrado")
        for choice, x, align in (("Derecha",340,ft.Alignment.CENTER_RIGHT),
                                  ("Izquierda",20,ft.Alignment.CENTER_LEFT)):
            control.value = choice
            control.on_select(SimpleNamespace(control=control))
            self.assertTrue(all(item.alignment == align and item.x == x for item in self.text.shapes))
            self.assertEqual([item.value for item in self.text.shapes],before)

    def test_resize_and_last_line(self):
        self.text.on_resize(SimpleNamespace(width=710,height=350))
        self.gesture.on_pan_update(at(40,last_line_finger_y(len(self.text.shapes))))
        start = TOP + ROW*(len(self.text.shapes)-1)
        self.assertEqual(self.mask.shapes[0].height,start)
        self.assertEqual(self.mask.shapes[1].y,start+ROW)

if __name__ == "__main__":
    unittest.main()
