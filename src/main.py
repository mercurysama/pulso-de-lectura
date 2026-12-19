from __future__ import annotations
import asyncio
import os
from datetime import datetime
from pathlib import Path
from time import monotonic
from uuid import uuid4
from books import Library, Reading, words
from android_reader_gestures import AndroidReaderGestures, request_orientation
from catalog_view import catalog_panel
from reader_prefs import Preferences, FONTS, THEMES
from screen_pace import ScreenPace
from reading_goals import add_words
from reading_goals_view import show_goals
from pomodoro import (Pomodoro, delivery_ack, locked_snapshot, request_alarm,
                      request_schedule, restore_locked, timer_clock)
from locked_reading import accept_result, arm
from document_intake import DocumentIntake, has_pending_document, request_android_document_picker
from reader_interactions import SessionClock, SessionSummary, TAP_WINDOW, TapSequence
from reader_view import (POINT_RADIUS, draw_hud, draw_mask, draw_sheet,
                         end_panel, guide_anchors, guide_hit, settings_dialog, stats_rows, tomato_hit, update_end_panel)
import flet as ft
import flet.canvas as cv
from reader import (ROW, TOP, FINGER, MARGIN,
                    SAMPLE, paginate, next_page, aperture, focus_clearance, in_back_gesture_edge, in_control_margin, last_line_finger_y, line_anchor, resolve_anchor, resolve_chapter, text_units)

BG = "#101820"
INK = "#EDF4F6"
ACCENT = "#4DD5CF"
START_Y = TOP + ROW + FINGER
POINT_OFFSET, MASK_OPACITY = 12, 90
CATALOG_PLUS_SIZE, CATALOG_PLUS_BOTTOM, CATALOG_PLUS_GAP = 56, 16, 12

def main(page: ft.Page, start_in_catalog=True, pdf_consumer=None, *, enable_multitap=None):
    multitap = isinstance(page,ft.Page) if enable_multitap is None else enable_multitap
    page.title = "Pulso de Lectura"
    page.bgcolor = BG
    page.padding = 0
    page.spacing = 0
    page.fonts = {"GuiaMono": "DejaVuSansMono.ttf", "GuiaSans": "DejaVuSans.ttf", "GuiaSerif": "DejaVuSerif.ttf"}
    page.theme = ft.Theme(color_scheme_seed=ACCENT, font_family="GuiaMono")
    page.dark_theme = ft.Theme(color_scheme_seed=ACCENT, font_family="GuiaMono")
    page.theme_mode = ft.ThemeMode.DARK
    state = dict(width=360, height=640, pages=[], index=0, snap=True, finger=START_Y, point=None, dragging=False, marker="Rojo", margin=MARGIN, opacity=MASK_OPACITY, menu=False)
    storage = os.environ.get("FLET_APP_STORAGE_DATA") if start_in_catalog else None
    library = Library(storage)
    prefs = Preferences(storage)
    state.update(prefs.values, row=ROW)
    record = {"title":"Texto de prueba", "text":SAMPLE}
    meter = Reading(record)
    current_book_key = None
    state.update(catalog=False, finished=False, reached_last=False, margin_feedback=False)
    sheet = cv.Canvas(expand=True, shapes=[])
    shade = cv.Canvas(expand=True, shapes=[])
    layer = ft.Stack(expand=True, fit=ft.StackFit.EXPAND, controls=[
        ft.Container(bgcolor=BG, expand=True, content=sheet),
        ft.TransparentPointer(expand=True, content=shade),
    ])

    footer, final_note, end_position = end_panel(state["margin"], BG, lambda _: detach_reader())
    hud = cv.Canvas(expand=True, shapes=[])
    layer.controls.extend([ft.TransparentPointer(expand=True, content=hud), footer])
    session = SessionClock()
    screen_pace = ScreenPace()
    summary = SessionSummary()
    session_words, session_seconds = meter.words, meter.seconds
    screen_words = meter.words
    screen_contact = False

    def complete_screen(reached_last=False):
        lines = state["pages"][state["index"]]
        summary.complete(line_anchor(state["pages"], state["index"], 0),
                         reached_last=reached_last, measured_words=meter.words - screen_words)
        screen_pace.complete(lines, words, monotonic())

    pomodoro = Pomodoro()
    pomodoro.reset(timer_clock())
    pomodoro_run = uuid4().hex
    native_schedule = None
    cue_generation = 0
    foreground = True
    locked_session = None
    locked_pomodoro_owned = False
    resume_locked_pomodoro = False
    pomodoro_has_book_context = False
    state["android"] = getattr(page,"platform",None) == ft.PagePlatform.ANDROID

    reader_gestures = AndroidReaderGestures(storage if state["android"] else None)

    def rest_active():
        return state["pomodoro"] and pomodoro.resting

    def pomodoro_settings():
        return (state["focus_minutes"], state["break_minutes"],
                state["focus_blocks"], state["long_break_minutes"])

    def sync_pomodoro_alarm(active):
        nonlocal native_schedule
        if locked_pomodoro_owned or (active and pomodoro.waiting):
            return False
        wanted = ()
        if active and not pomodoro.paused:
            wanted = (f"{pomodoro_run}-{pomodoro.revision}",
                      pomodoro.deadline(*pomodoro_settings()),
                      pomodoro.cue(state["focus_blocks"]),
                      state["pomodoro_sound"] != "Sin sonido")
        if not state["android"]:
            return False
        if wanted != native_schedule:
            if not request_schedule(storage, *wanted):
                return False
            native_schedule = wanted
        return True

    def silence_pomodoro():
        nonlocal cue_generation
        cue_generation += 1
        sync_pomodoro_alarm(False)

    def sync_session():
        nonlocal screen_contact, screen_words
        running = foreground and not (rest_active() or state["catalog"] or state["menu"] or state["finished"])
        now = monotonic()
        reader_gestures.set_enabled(foreground and not (state["catalog"] or state["menu"] or state["finished"]))
        session.sync(running, now)
        visible = state["pages"][state["index"]] if state["pages"] else None
        if visible is not screen_pace.page:
            screen_words = meter.words
            state["layout_page_anchor"] = line_anchor(state["pages"], state["index"], 0)
            state["layout_prev_rows"] = sum(map(len, state["pages"][:state["index"]]))
        if not running:
            screen_contact = False
            meter.observe(None, 0, now)
        entry = line_index(state["finger"]) if visible and visible is not screen_pace.page else 0
        screen_pace.sync(visible, running and screen_contact, now, entry)

    def end_screen_contact():
        nonlocal screen_contact
        screen_contact = False
        sync_session()

    def touches_marker(pos):
        return guide_hit(state, pos) is not None

    def update_hud():
        sync_session()
        active = state["pomodoro"] and not (state["catalog"] or state["finished"])
        sync_pomodoro_alarm(active)
        if not state["catalog"]:
            seconds = session.seconds(monotonic())
            timer = None
            if active:
                already_waiting = pomodoro.waiting
                fill, resting = pomodoro.progress(timer_clock(), *pomodoro_settings())
                if pomodoro.waiting and not already_waiting and haptic is not None:
                    if state["android"]:
                        token = f"{pomodoro_run}-{pomodoro.revision}"
                        # A written request is not proof that Android played the cue.
                        request_schedule(storage, token, timer_clock(), pomodoro.cue(state["focus_blocks"]),
                                         state["pomodoro_sound"] != "Sin sonido", fire=True)
                        page.run_task(wait_for_pomodoro_feedback, cue_generation, pomodoro.revision, token)
                    else:
                        page.run_task(pomodoro_tick, cue_generation)
                timer = fill, resting, pomodoro.paused, pomodoro.waiting
            draw_hud(hud, state, seconds, datetime.now().strftime("%H:%M"), timer,
                     screen=screen_pace.last)

    async def refresh_hud():
        while True:
            if foreground:
                update_hud()
            await asyncio.sleep(1)

    async def refresh_reader_gestures():
        while True:
            if reader_gestures.take_catalog() and foreground and not (
                    state["catalog"] or state["menu"] or state["finished"]):
                invalidate_taps()
                detach_reader()
            await asyncio.sleep(.12)

    def on_app_state(e):
        nonlocal foreground, locked_session, locked_pomodoro_owned, resume_locked_pomodoro
        foreground = e.state == ft.AppLifecycleState.RESUME
        if foreground and storage and locked_session is not None:
            def resume_phase(phase):
                nonlocal resume_locked_pomodoro
                resume_locked_pomodoro = state["pomodoro"] and restore_locked(
                    pomodoro, phase, pomodoro_run, timer_clock(), state["focus_blocks"])
            if accept_result(storage, locked_session, library.books, on_pomodoro=resume_phase):
                library.save()
            locked_pomodoro_owned = False
            locked_session = None
        update_hud()


    def persist():
        meter.persist()
        record["page"] = state["index"]
        record["anchor"] = current_anchor()
        library.save()

    def line_index(y):
        count = len(state["pages"][state["index"]])
        clearance = focus_clearance(state["row"]) if state["snap"] else FINGER
        top, _ = aperture(y,count,True,state["row"],clearance=clearance)
        return max(0, min(count-1, int((top-TOP)//state["row"])))

    def current_anchor():
        return line_anchor(state["pages"],state["index"],line_index(state["finger"]))

    def observe_line(row, tokens, *, completed_guide=False):
        now = monotonic()
        if not rest_active():
            before = meter.words
            previous = meter.current
            meter.observe(row, tokens, now)
            delta = meter.words - before
            if current_book_key and delta > 0 and previous and (screen_contact or completed_guide):
                previous_row = previous[0] - state.get("layout_prev_rows", 0)
                visible_lines = state["pages"][state["index"]]
                if 0 <= previous_row < len(visible_lines):
                    first = state.get("layout_page_anchor", 0) + sum(
                        text_units(line) for line in visible_lines[:previous_row])
                    last = first + text_units(visible_lines[previous_row])
                    add_words(record, delta, span=(first, last))

    def track(y):
        if in_control_margin(y,state["height"],state["margin"]):
            observe_line(None, 0)
        else:
            index = line_index(y)
            absolute = sum(map(len,state["pages"][:state["index"]])) + index
            observe_line(absolute, words(state["pages"][state["index"]][index]))

    def update_footer():
        update_end_panel(footer, final_note, end_position, state, meter, end_navigation)

    def redraw():
        draw_sheet(layer, sheet, state)
        paint_mask()
        update_footer()
        update_hud()

    def paint_mask():
        draw_mask(shade, state)

    def size(w, h, update=True):
        anchor = current_anchor() if state["pages"] else 0
        if state["pages"]:
            end_screen_contact()
            state.pop("pan_previous", None)
            state.update(edge_pan=False, reached_last=False, margin_feedback=False)
        row = max(24, state["font_size"] + 15)
        pages = paginate(record["text"],w,h,state["margin"],font_size=state["font_size"],
                         padding=state["padding"],row_height=row,cell_factor=FONTS[state["font"]][1],
                         chapters=record.get("chapter_index", ()))
        index, line = resolve_anchor(pages,anchor)
        if state["finished"]:
            index,line = len(pages)-1,max(0,len(pages[-1])-1)
        state.update(width=w,height=h,pages=pages,index=index,row=row,
                     finger=last_line_finger_y(line+1,row,state["snap"]),point=None,dragging=False,pan_line=None)
        if update:
            redraw()

    def on_resize(e):
        if e.width and e.height and (e.width,e.height) != (state["width"],state["height"]):
            size(e.width,e.height)

    def follow(e):
        if not state["menu"] and not state["finished"]:
            state["finger"] = e.local_position.y
            x = e.local_position.x
            if state.get("active_guide") is None:
                anchors = guide_anchors(state["width"], state["guide_points"])
                state["active_guide"] = min(range(len(anchors)), key=lambda i: abs(anchors[i]-x))
            state["point"] = (x, e.local_position.y + POINT_OFFSET)
            paint_mask()

    haptic = ft.HapticFeedback() if start_in_catalog else None

    async def next_page_tick():
        try:
            await haptic.medium_impact()
        except Exception:
            # Haptics may be disabled or unavailable; reading must still work.
            pass

    async def line_tick():
        try:
            await haptic.light_impact()
        except Exception:
            pass

    async def wait_for_pomodoro_feedback(generation, revision, token):
        await asyncio.sleep(.65)
        if (foreground and generation == cue_generation and revision == pomodoro.revision
                and pomodoro.waiting and delivery_ack(storage, token).get("vibration_started") is not True):
            await pomodoro_tick(generation, revision)

    async def pomodoro_tick(generation, revision=None):
        for _ in range(6):
            if generation != cue_generation or (revision is not None and revision != pomodoro.revision):
                return
            await next_page_tick()
            await asyncio.sleep(1)

    async def end_of_book_ticks():
        await next_page_tick()
        await asyncio.sleep(0.15)
        await next_page_tick()

    def outside_reader(pos):
        return in_back_gesture_edge(pos.x,state["width"]) or in_control_margin(pos.y,state["height"],state["margin"])

    def pan_down(e):
        nonlocal screen_contact
        pos = e.local_position
        hit = touches_marker(pos)
        # A released marker can overlap the control strip by POINT_OFFSET.
        # Its hit area still belongs to the guide, not to a page-tap/swipe.
        state["edge_pan"] = (in_back_gesture_edge(pos.x,state["width"]) or
                             (not hit and in_control_margin(pos.y,state["height"],state["margin"])))
        state["pan_previous"] = (state["finger"],state["point"])
        state["active_guide"] = guide_hit(state, e.local_position)
        screen_contact = (not state["edge_pan"] and foreground and
                          not (state["catalog"] or state["menu"] or state["finished"]) and hit)
        state["pan_from_guide"] = screen_contact
        sync_session()

    def pan_cancel(_):
        end_screen_contact()
        previous = state.pop("pan_previous",None)
        moved = state["dragging"] or state.get("pan_line") is not None
        state.update(edge_pan=False, dragging=False, pan_line=None, reached_last=False, margin_feedback=False)
        meter.current = None
        if previous is not None and moved:
            state["finger"],state["point"] = previous
            state["active_guide"] = None
            paint_mask()

    def pan_start(e):
        if state.get("edge_pan") or ("pan_previous" not in state and
                outside_reader(e.local_position)):
            state["edge_pan"] = True
            return
        state["reached_last"] = False
        state["margin_feedback"] = False
        y = e.local_position.y
        state["pan_line"] = None if in_control_margin(y,state["height"],state["margin"]) else line_index(y)
        follow(e)

    def pan_update(e):
        if not state.get("edge_pan") and not state["menu"] and not state["finished"]:
            state["dragging"] = True
            y = e.local_position.y
            track(y)
            at_margin = in_control_margin(y,state["height"],state["margin"])
            if at_margin:
                state["pan_line"] = None
            else:
                line = line_index(y)
                prior = state.get("pan_line")
                if haptic is not None and prior is not None and line != prior:
                    page.run_task(line_tick)
                state["pan_line"] = line
                if line == len(state["pages"][state["index"]])-1:
                    state["reached_last"] = True
            follow(e)
            if (at_margin and state["index"] < len(state["pages"])-1
                    and not state["margin_feedback"] and haptic is not None):
                state["margin_feedback"] = True
                page.run_task(next_page_tick)

    def start_page():
        state.update(finger=last_line_finger_y(1,state["row"],state["snap"]), point=None, dragging=False, finished=False, pan_line=None)
        redraw()

    def pan_end(_):
        completed_guide = screen_contact
        end_screen_contact()
        state.pop("pan_previous",None)
        state.pop("pan_from_guide",None)
        if state.pop("edge_pan",False):
            return
        was_dragging = state["dragging"]
        state["dragging"] = False
        state["pan_line"] = None
        reached_last = state["reached_last"]
        state["reached_last"] = False
        state["margin_feedback"] = False
        line_count = len(state["pages"][state["index"]])
        if not state["menu"] and not state["finished"] and was_dragging:
            if state["point"] is not None:
                _, y = state["point"]
                state["point"] = state["width"]/2, y
            state["active_guide"] = None
            observe_line(None,0,completed_guide=completed_guide)
            update_hud()
            at_margin = in_control_margin(state["finger"], state["height"], state["margin"])
            if state["index"]+1 == len(state["pages"]) and line_count and reached_last and (at_margin or line_index(state["finger"]) == line_count-1):
                state["finger"] = last_line_finger_y(line_count,state["row"],state["snap"])
                complete_screen(reached_last=completed_guide)
                state["finished"] = True
                silence_pomodoro()
                sync_session()
                update_hud()
                record["finished"] = True
                if haptic is not None:
                    page.run_task(end_of_book_ticks)
                paint_mask()
                update_footer()
            elif at_margin and state["index"]+1 < len(state["pages"]):
                complete_screen(reached_last=reached_last and completed_guide)
                state["index"] += 1
                start_page()
            else:
                paint_mask()
            persist()

    taps = TapSequence()
    invalidate_taps = taps.cancel

    def reading_pan_start(e):
        invalidate_taps()
        pan_start(e)

    def deliver_taps(action):
        from types import SimpleNamespace
        if state["menu"] or state["catalog"] or action.context != (id(record),state["index"]):
            return
        pos = ft.Offset(action.x,action.y)
        if action.count == 1:
            tap(SimpleNamespace(local_position=pos))
        elif action.count == 2:
            double_tap(None)
        elif action.count == 3:
            bookmark_here(pos)

    async def settle_taps(token):
        await asyncio.sleep(TAP_WINDOW)
        action = taps.settle(token)
        if action:
            deliver_taps(action)

    def toggle_tomato(pos):
        if (state["pomodoro"] and not (state["menu"] or state["catalog"] or state["finished"])
                and tomato_hit(pos.x,pos.y,state["width"],state["height"],state["margin"])):
            update_hud()  # Settle a deadline before interpreting the tap.
            if not rest_active():
                observe_line(None, 0)
            silence_pomodoro()
            pomodoro.toggle(timer_clock(), state["focus_blocks"])
            update_hud()
            return True
        return False

    async def collect_tap(e):
        end_screen_contact()
        pos = e.local_position
        if state.pop("pan_from_guide",False) or touches_marker(pos):
            invalidate_taps()
            return
        if toggle_tomato(pos):
            invalidate_taps()
            return
        if state["menu"] or state["catalog"] or outside_reader(pos):
            invalidate_taps()
            return
        now = monotonic()
        expired = taps.flush_before(pos.x,pos.y,now)
        if expired:
            deliver_taps(expired)
            if state["menu"] or state["catalog"]:
                return
        action, token = taps.add(pos.x,pos.y,now,(id(record),state["index"]))
        if action:
            deliver_taps(action)
        else:
            page.run_task(settle_taps,token)

    def tap(e):
        end_screen_contact()
        if state.pop("pan_from_guide",False) or touches_marker(e.local_position):
            return
        if toggle_tomato(e.local_position):
            return
        if not state["menu"] and not state["finished"] and not outside_reader(e.local_position):
            meter.current = None
            destination = next_page(state["index"],len(state["pages"]),e.local_position.x,state["width"])
            if destination > state["index"]:
                complete_screen()
            state["index"] = destination
            start_page()
            persist()

    def jump(index, row=0):
        end_screen_contact()
        invalidate_taps()
        screen_pace.reset()
        state.pop("pan_from_guide",None)
        meter.current = None
        index = max(0,min(len(state["pages"])-1,index))
        state.update(index=index,finished=False,point=None,dragging=False,
                     reached_last=False,pan_line=None,edge_pan=False)
        state["finger"] = last_line_finger_y(row+1,state["row"],state["snap"])
        redraw()
        persist()

    def page_slider(close_dialog=False):
        total = len(state["pages"])
        label = ft.Text(f'Posición  ·  Pantalla {state["index"]+1}/{total}',size=12)
        def preview(e):
            label.value = f'Posición  ·  Pantalla {round(e.control.value)}/{total}'
            if label.parent is not None:
                label.update()
        def choose(e):
            if state["menu"]:
                close_menu()
            elif close_dialog:
                page.pop_dialog()
            jump(round(e.control.value)-1)
        extent = meter.document_extent() if record.get("format") or "pdf_pages" in record else None
        source_note = [ft.Text(f"{extent[0]}: {extent[1]}", size=12)] if extent else []
        return ft.Column(tight=True,spacing=0,controls=[label,
            ft.Slider(min=1,max=max(2,total),value=state["index"]+1,disabled=total<2,
                      label="Pantalla {value}",on_change=preview,on_change_end=choose),*source_note])

    def end_navigation(close_dialog=False):
        if len(state["pages"]) > 1:
            return [page_slider(close_dialog)]
        def reread(_):
            if close_dialog:
                page.pop_dialog()
            jump(0)
        return [ft.TextButton("Releer",on_click=reread)]

    def bookmark_here(pos):
        if state["catalog"] or state["menu"] or not (
            TOP <= pos.y < min(state["height"]-state["margin"],
                              TOP+state["row"]*len(state["pages"][state["index"]]))):
            return
        anchor = current_anchor()
        marks = record.setdefault("bookmarks",[])
        if anchor in marks:
            message = "Este renglón ya tiene marcador"
        elif len(marks) >= 500:
            message = "Límite de marcadores alcanzado"
        else:
            marks.append(anchor)
            persist()
            message = "Marcador guardado"
        if isinstance(page,ft.Page):
            page.show_dialog(ft.SnackBar(content=ft.Text(message),duration=1200))

    def jump_to_anchor(anchor):
        close_menu()
        jump(*resolve_anchor(state["pages"],anchor))

    def chapter_controls():
        if state["catalog"]:
            return [ft.Text("Abre un libro para ver sus capítulos.")]
        index = record.get("chapter_index")
        if index is None:
            return [ft.Text("Vuelve a importar este archivo para leer su índice.", size=12)]
        if not index:
            return [ft.Text("Este libro no tiene un índice compatible.", size=12)]
        def go(anchor):
            close_menu()
            jump(*resolve_chapter(state["pages"],anchor))
        return [ft.TextButton(content=ft.Text(title, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                              on_click=lambda _,a=anchor: go(a)) for title,anchor in index]

    def bookmark_controls():
        if state["catalog"]:
            return [ft.Text("Abre un libro para ver sus marcadores.")]
        controls = [ft.Text("Toca tres veces el texto para guardar el renglón visible.",size=12)]
        marks = sorted(set(a for a in record.get("bookmarks",[]) if type(a) is int and a >= 0))
        if not marks:
            controls.append(ft.Text("Todavía no hay marcadores.",size=12))
        for anchor in marks:
            idx,row = resolve_anchor(state["pages"],anchor)
            excerpt = state["pages"][idx][row].strip() if state["pages"][idx] else ""
            controls.append(ft.TextButton(f"Pantalla {idx+1} · {excerpt}",on_click=lambda _,a=anchor: jump_to_anchor(a)))
        return controls

    def dismissed(_=None):
        state["menu"] = False
        sync_session()
        paint_mask()

    def close_menu(_=None):
        dismissed()
        page.pop_dialog()

    def set_pref(key, value, reflow=False, redraw_text=False):
        old_line = line_index(state["finger"]) if key == "snap" and not state["catalog"] else None
        if key in {"pomodoro","focus_minutes","break_minutes","focus_blocks","long_break_minutes"} and state[key] != value:
            silence_pomodoro()
            pomodoro.reset(timer_clock())
        state[key] = value
        prefs.save(state)
        state.update(prefs.values)
        if old_line is not None:
            state["finger"] = last_line_finger_y(old_line+1,state["row"],state["snap"])
            state["point"] = None
        if key == "orientation" and state["android"]:
            if not state["catalog"]:
                persist()
            request_orientation(storage)
        elif reflow:
            meter.current = None
            size(state["width"],state["height"])
            persist()
        elif key == "locked_reading" and state["catalog"]:
            show_catalog()
        elif redraw_text:
            redraw()
        else:
            paint_mask()
        if key in {"pomodoro","focus_minutes","break_minutes","focus_blocks","long_break_minutes",
                   "pomodoro_sound"}:
            update_hud()

    def detach_reader(to="catalog"):
        if not state["catalog"]:
            invalidate_taps()
            pan_cancel(None)
            if ("seen" in record or meter.seen or meter.words != record.get("words", 0)
                    or meter.seconds != record.get("seconds", 0)
                    or current_anchor() != record.get("anchor", 0)):
                persist()
        if to == "catalog":
            show_catalog()

    async def finish_app():
        silence_pomodoro()
        if getattr(page,"platform",None) == ft.PagePlatform.ANDROID and storage:
            from tempfile import NamedTemporaryFile
            temp = None
            try:
                root = Path(storage)
                with NamedTemporaryFile(prefix=".pulso-exit-",dir=root,delete=False) as request:
                    temp = Path(request.name)
                temp.replace(root/".pulso-exit")
            except OSError:
                if temp is not None:
                    temp.unlink(missing_ok=True)
                page.show_dialog(ft.SnackBar(ft.Text("No se pudo salir. Usa el gesto de Android.")))
        else:
            await page.window.close()

    async def exit_app(_):
        detach_reader("app")
        used_words = meter.words - session_words
        used_seconds = meter.seconds - session_seconds
        close_menu()
        if state["catalog"] or not state["exit_summary"]:
            await finish_app()
            return
        state["menu"] = True
        sync_session()

        def cancel(_):
            close_menu()

        async def leave(_):
            page.pop_dialog()
            await finish_app()

        page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text("Resumen de esta sesión"), on_dismiss=dismissed,
            content=ft.Column(tight=True, scroll=ft.ScrollMode.AUTO, controls=[
                ft.Row(wrap=True, alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                       controls=[ft.Text(label), ft.Text(value)])
                for label, value in summary.rows(used_words, used_seconds)
            ]),
            actions=[ft.TextButton("Seguir leyendo", on_click=cancel), ft.TextButton("Salir", on_click=leave)],
        ))

    def preview_pomodoro_sound(cue):
        if not request_alarm(storage,cue):
            page.show_dialog(ft.SnackBar(ft.Text("No se pudo solicitar el sonido.")))

    def double_tap(_):
        if state["menu"]:
            return
        state["menu"] = True
        sync_session()
        paint_mask()
        page.show_dialog(settings_dialog(
            state, set_pref=set_pref, bookmark_controls=bookmark_controls, page_slider=page_slider,
            chapter_controls=chapter_controls, open_source=open_source,
            dismissed=dismissed, close_menu=close_menu,
            show_catalog=lambda _: (close_menu(),detach_reader()), exit_app=exit_app,
            preview_alarm=preview_pomodoro_sound if state.get("android") else None,
        ))

    picker = ft.FilePicker()
    source_launcher = ft.UrlLauncher()
    achievement_share = ft.Share()

    async def share_achievement(message):
        await achievement_share.share_text(message, title="Pulso de Lectura")

    def open_achievements(_):
        title = record.get("title", "") if current_book_key else ""
        show_goals(page, library.books.values(), title,
                   share_achievement if state["android"] else None)

    async def open_source(url):
        try:
            await source_launcher.launch_url(url, mode=ft.LaunchMode.EXTERNAL_APPLICATION)
        except Exception:
            page.show_dialog(ft.SnackBar(ft.Text("No se pudo abrir el navegador.")))
    gesture = ft.GestureDetector(expand=True, content=layer, drag_interval=16, on_pan_down=pan_down, on_pan_cancel=pan_cancel, on_pan_start=reading_pan_start,
        on_pan_update=pan_update, on_pan_end=pan_end, on_tap_up=collect_tap if multitap else tap,
        on_double_tap=None if multitap else double_tap)
    safe = ft.SafeArea(expand=True, content=gesture)

    def open_book(key=None, remember=True):
        nonlocal record, meter, session_words, session_seconds, current_book_key
        nonlocal resume_locked_pomodoro, pomodoro_has_book_context
        end_screen_contact()
        invalidate_taps()
        if key and remember:
            library.mark_opened(key)
        current_book_key = key
        record = library.books[key] if key else {"title":"Texto de prueba","text":SAMPLE}
        meter = Reading(record)
        state.update(catalog=False, pages=[], index=0, finished=False)
        session.reset()
        summary.reset()
        session_words, session_seconds = meter.words, meter.seconds
        screen_pace.reset()
        silence_pomodoro()
        if not resume_locked_pomodoro:
            pomodoro.reset(timer_clock())
        resume_locked_pomodoro = False
        pomodoro_has_book_context = True
        size(state["width"],state["height"],update=False)
        if isinstance(record.get("anchor"),int):
            state["index"], line = resolve_anchor(state["pages"],max(0,record["anchor"]))
            state["finger"] = last_line_finger_y(line+1,state["row"],state["snap"])
        else:
            state["index"] = min(len(state["pages"])-1,record.get("page",0))
        safe.content = gesture
        safe.update()
        redraw()

    def report_error(error):
        message = str(error) if isinstance(error,(str,ValueError)) else "No se pudo abrir ese libro."
        page.show_dialog(ft.AlertDialog(title=ft.Text("No se pudo importar"), content=ft.Text(message),
                                       actions=[ft.TextButton("Cerrar",on_click=lambda _: page.pop_dialog())]))

    intake = DocumentIntake(library.add, open_book, report_error)

    async def import_pdf(_):
        if getattr(page,"platform",None) == ft.PagePlatform.ANDROID:
            if not storage or pdf_consumer is None:
                report_error("Android no pudo preparar el selector de libros.")
                return
            try:
                request_android_document_picker(storage)
            except OSError as exc:
                report_error(exc)
            return
        await intake.from_picker(lambda: picker.pick_files(
            dialog_title="Elegir libro", file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["pdf","epub"], with_data=True))

    def open_locked_picker(_):
        nonlocal locked_session
        if not storage or not state["android"] or not state["locked_reading"]:
            return
        if not library.books:
            page.show_dialog(ft.SnackBar(ft.Text("Primero agrega un PDF o EPUB a tu biblioteca.")))
            return
        options = [(key, item["title"], ft.Checkbox(value=False, tooltip=item["title"]))
                   for key, item in library.ordered_items()]
        rows = [ft.Row(controls=[
            check,
            ft.Text(title, expand=True, size=14, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
        ]) for _,title,check in options]
        notice = ft.Text("Elige de uno a cinco libros. Su contenido quedará visible sin PIN.", size=12)

        def begin(_):
            nonlocal locked_session, locked_pomodoro_owned, pomodoro_has_book_context
            selected = [key for key, _, check in options if check.value]
            try:
                width = page.width or 360
                height = page.height or 640
                settings = {**state, "cell_factor": FONTS[state["font"]][1], "theme": THEMES[state["theme"]]}
                phase = None
                if state["pomodoro"]:
                    if not (pomodoro_has_book_context or resume_locked_pomodoro):
                        pomodoro.reset(timer_clock())
                    phase = locked_snapshot(pomodoro, pomodoro_run, pomodoro_settings(),
                                            state["pomodoro_sound"] != "Sin sonido")
                locked_session = arm(storage, library.books, selected,
                                     width=width, height=height, settings=settings, pomodoro=phase)
                locked_pomodoro_owned = phase is not None
            except (OSError, ValueError) as error:
                notice.value = str(error) if isinstance(error, ValueError) else "No se pudo preparar la sesión."
                if notice.parent is not None:
                    notice.update()
                return
            page.pop_dialog()

        page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text("Modo Cacomixtle"),
            content=ft.Container(width=370,height=270,content=ft.Column(
                controls=[notice,*rows],scroll=ft.ScrollMode.AUTO)),
            actions=[ft.TextButton("Cancelar",on_click=lambda _: page.pop_dialog()),
                     ft.TextButton("Preparar",on_click=begin)],
        ))

    def history_menu(key):
        def remove(_):
            library.hide_from_history(key)
            page.pop_dialog()
            show_catalog()

        page.show_dialog(ft.AlertDialog(
            modal=False,
            actions=[ft.TextButton("Quitar del historial", on_click=remove)],
        ))

    def show_catalog():
        state["catalog"] = True
        silence_pomodoro()
        invalidate_taps()
        sync_session()
        bottom = CATALOG_PLUS_SIZE + CATALOG_PLUS_BOTTOM + CATALOG_PLUS_GAP
        safe.content = ft.Stack(expand=True, fit=ft.StackFit.EXPAND, controls=[
            ft.Container(padding=ft.Padding(20,20,20,bottom), content=ft.Column(expand=True, controls=[
                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                    ft.Column(expand=True, tight=True, spacing=2, controls=[
                        ft.Text("Pulso de Lectura", size=24, weight=ft.FontWeight.W_600),
                        ft.Text("Biblioteca", size=13, color="#A3ADB5"),
                    ]),
                    *([ft.IconButton(icon=ft.Icons.LOCK_OUTLINE, tooltip="Modo Cacomixtle",
                                     on_click=open_locked_picker)]
                      if state["android"] and state["locked_reading"] else []),
                    ft.IconButton(icon=ft.Icons.EMOJI_EVENTS_OUTLINED, tooltip="Logros",on_click=open_achievements),
                    ft.IconButton(icon=ft.Icons.SETTINGS, tooltip="Ajustes de lectura",on_click=double_tap),
                ]),
                catalog_panel(library.ordered_items(), open_book, stats_rows, library.save,
                              selected_index=state.get("catalog_tab",0),
                              on_history_long_press=history_menu,
                              on_tab_change=lambda e: state.update(catalog_tab=e.control.selected_index)),
            ])),
            ft.Container(bottom=CATALOG_PLUS_BOTTOM, right=16, content=ft.FloatingActionButton(
                width=CATALOG_PLUS_SIZE,height=CATALOG_PLUS_SIZE,
                icon=ft.Icons.ADD, tooltip="Abrir PDF o EPUB",on_click=import_pdf)),
        ])
        safe.update()

    sheet.on_resize = on_resize
    size(page.width or 360, page.height or 640, update=False)
    redraw()
    if start_in_catalog:
        page.services.extend([picker,haptic,source_launcher,achievement_share])
    page.add(safe)
    if start_in_catalog:
        has_pending_book = bool(pdf_consumer and has_pending_document(storage))
        last = next((key for key, item in library.ordered_items()
                     if isinstance(item.get("opened_order"), int) and item["opened_order"] > 0), None)
        if state["reopen_last"] and last and not has_pending_book:
            # Startup is restoration only. In-flight Android imports still take priority
            # through the consumer and become the true most recently opened book.
            open_book(last,remember=False)
        else:
            show_catalog()
    if isinstance(page, ft.Page):
        page.on_app_lifecycle_state_change = on_app_state
        page.run_task(refresh_hud)
        if reader_gestures.root is not None:
            page.run_task(refresh_reader_gestures)
    if pdf_consumer is not None:
        page.run_task(pdf_consumer, intake.handle_document, report_error)

if __name__ == "__main__":
    from android_inbox import consume_android_pdfs
    ft.run(lambda page: main(page, pdf_consumer=consume_android_pdfs))
