from __future__ import annotations
import asyncio
import os
from datetime import datetime
from pathlib import Path
from time import monotonic
from books import Library, Reading, words
from catalog_view import catalog_panel
from reader_prefs import Preferences, FONTS
from document_intake import DocumentIntake, has_pending_document
from reader_interactions import SessionClock, TAP_WINDOW, TapSequence
from reader_view import (POINT_RADIUS, draw_hud, draw_mask, draw_sheet,
                         end_panel, settings_dialog, stats_rows, update_end_panel)
import flet as ft
import flet.canvas as cv
from reader import (ROW, TOP, FINGER, MARGIN,
                    SAMPLE, paginate, next_page, aperture, in_control_margin, last_line_finger_y, line_anchor, resolve_anchor)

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
    state.update(catalog=False, finished=False, reached_last=False, margin_feedback=False)
    sheet = cv.Canvas(expand=True, shapes=[])
    shade = cv.Canvas(expand=True, shapes=[])
    layer = ft.Stack(expand=True, fit=ft.StackFit.EXPAND, controls=[
        ft.Container(bgcolor=BG, expand=True, content=sheet),
        ft.TransparentPointer(expand=True, content=shade),
    ])

    footer, final_note, end_position = end_panel(state["margin"], BG, lambda _: show_catalog())
    hud = cv.Canvas(expand=True, shapes=[])
    layer.controls.extend([ft.TransparentPointer(expand=True, content=hud), footer])
    session = SessionClock()
    foreground = True

    def sync_session():
        running = foreground and not (state["catalog"] or state["menu"] or state["finished"])
        session.sync(running, monotonic())

    def update_hud():
        sync_session()
        if not state["catalog"]:
            draw_hud(hud, state, session.seconds(monotonic()), datetime.now().strftime("%H:%M"))

    async def refresh_hud():
        while True:
            if foreground:
                update_hud()
            await asyncio.sleep(1)

    def on_app_state(e):
        nonlocal foreground
        foreground = e.state == ft.AppLifecycleState.RESUME
        update_hud()


    def persist():
        meter.persist()
        record["page"] = state["index"]
        record["anchor"] = current_anchor()
        library.save()

    def line_index(y):
        count = len(state["pages"][state["index"]])
        return max(0, min(count-1, int((aperture(y,count,True,state["row"])[0]-TOP)//state["row"])))

    def current_anchor():
        return line_anchor(state["pages"],state["index"],line_index(state["finger"]))

    def track(y):
        if in_control_margin(y,state["height"],state["margin"]):
            meter.observe(None, 0, monotonic())
        else:
            index = line_index(y)
            absolute = sum(map(len,state["pages"][:state["index"]])) + index
            meter.observe(absolute, words(state["pages"][state["index"]][index]), monotonic())

    def update_footer():
        update_end_panel(footer, final_note, end_position, state, meter, end_navigation)

    def redraw():
        draw_sheet(layer, sheet, state)
        paint_mask()
        update_footer()
        update_hud()

    def paint_mask():
        draw_mask(shade, state)

    def margin_reserve():
        return state["margin"] + 210

    def size(w, h, update=True):
        anchor = current_anchor() if state["pages"] else 0
        row = max(24, state["font_size"] + 15)
        pages = paginate(record["text"],w,h,state["margin"],font_size=state["font_size"],
                         padding=state["padding"],row_height=row,cell_factor=FONTS[state["font"]][1])
        if h >= 300:
            capacity = max(1,int((h-TOP-max(276,margin_reserve()))//row))
            if len(pages[-1]) > capacity:
                pages[-1:] = [pages[-1][:-capacity],pages[-1][-capacity:]]
        index, line = resolve_anchor(pages,anchor)
        if state["finished"]:
            index,line = len(pages)-1,max(0,len(pages[-1])-1)
        state.update(width=w,height=h,pages=pages,index=index,row=row,
                     finger=last_line_finger_y(line+1,row),point=None,dragging=False,pan_line=None)
        if update:
            redraw()

    def on_resize(e):
        if e.width and e.height:
            size(e.width,e.height)

    def follow(e):
        if not state["menu"] and not state["finished"]:
            state["finger"] = e.local_position.y
            state["point"] = (e.local_position.x, e.local_position.y + POINT_OFFSET)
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

    async def end_of_book_ticks():
        await next_page_tick()
        await asyncio.sleep(0.15)
        await next_page_tick()

    def pan_down(e):
        # The control strip advances only when a drag has come from the text.
        # An Android swipe starting there belongs to the system, not the reader.
        state["edge_pan"] = in_control_margin(e.local_position.y,state["height"],state["margin"])
        state["pan_previous"] = (state["finger"],state["point"])

    def pan_cancel(_):
        previous = state.pop("pan_previous",None)
        moved = state["dragging"] or state.get("pan_line") is not None
        state.update(edge_pan=False, dragging=False, pan_line=None, reached_last=False, margin_feedback=False)
        meter.current = None
        if previous is not None and moved:
            state["finger"],state["point"] = previous
            paint_mask()

    def pan_start(e):
        if state.get("edge_pan") or ("pan_previous" not in state and
                in_control_margin(e.local_position.y,state["height"],state["margin"])):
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
        state.update(finger=last_line_finger_y(1,state["row"]), point=None, dragging=False, finished=False, pan_line=None)
        redraw()

    def pan_end(_):
        state.pop("pan_previous",None)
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
            meter.observe(None,0,monotonic())
            at_margin = in_control_margin(state["finger"], state["height"], state["margin"])
            if state["index"]+1 == len(state["pages"]) and line_count and reached_last and (at_margin or line_index(state["finger"]) == line_count-1):
                state["finger"] = last_line_finger_y(line_count,state["row"])
                state["finished"] = True
                sync_session()
                record["finished"] = True
                if haptic is not None:
                    page.run_task(end_of_book_ticks)
                paint_mask()
                update_footer()
                if state["height"] < 300:
                    def leave(_):
                        page.pop_dialog()
                        show_catalog()
                    page.show_dialog(ft.AlertDialog(title=ft.Text("Fin del texto"),
                        content=ft.Column(tight=True,scroll=ft.ScrollMode.AUTO,
                            controls=stats_rows(meter)+end_navigation(close_dialog=True)),
                        actions=[ft.TextButton("Volver a mis libros",on_click=leave)]))
            elif at_margin and state["index"]+1 < len(state["pages"]):
                state["index"] += 1
                start_page()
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

    async def collect_tap(e):
        pos = e.local_position
        if state["menu"] or state["catalog"] or in_control_margin(pos.y,state["height"],state["margin"]):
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
        if not state["menu"] and not state["finished"]:
            meter.current = None
            state["index"] = next_page(state["index"],len(state["pages"]),e.local_position.x,state["width"])
            start_page()
            persist()

    def jump(index, row=0):
        invalidate_taps()
        meter.current = None
        index = max(0,min(len(state["pages"])-1,index))
        state.update(index=index,finished=False,point=None,dragging=False,
                     reached_last=False,pan_line=None,edge_pan=False)
        state["finger"] = last_line_finger_y(row+1,state["row"])
        redraw()
        persist()

    def page_slider(close_dialog=False):
        total = len(state["pages"])
        label = ft.Text(f'Posición  ·  Pág. {state["index"]+1}/{total}',size=12)
        def preview(e):
            label.value = f'Posición  ·  Pág. {round(e.control.value)}/{total}'
            if label.parent is not None:
                label.update()
        def choose(e):
            if state["menu"]:
                close_menu()
            elif close_dialog:
                page.pop_dialog()
            jump(round(e.control.value)-1)
        return ft.Column(tight=True,spacing=0,controls=[label,
            ft.Slider(min=1,max=max(2,total),value=state["index"]+1,disabled=total<2,
                      label="Pág. {value}",on_change=preview,on_change_end=choose)])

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
            controls.append(ft.TextButton(f"Pág. {idx+1} · {excerpt}",on_click=lambda _,a=anchor: jump_to_anchor(a)))
        return controls

    def dismissed(_=None):
        state["menu"] = False
        sync_session()
        paint_mask()

    def close_menu(_=None):
        dismissed()
        page.pop_dialog()

    def set_pref(key, value, reflow=False, redraw_text=False):
        state[key] = value
        prefs.save(state)
        state.update(prefs.values)
        if reflow:
            meter.current = None
            size(state["width"],state["height"])
            persist()
        elif redraw_text:
            redraw()
        else:
            paint_mask()

    async def exit_app(_):
        if not state["catalog"]:
            persist()
        close_menu()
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

    def double_tap(_):
        if state["menu"]:
            return
        state["menu"] = True
        sync_session()
        paint_mask()
        page.show_dialog(settings_dialog(
            state, set_pref=set_pref, bookmark_controls=bookmark_controls, page_slider=page_slider,
            dismissed=dismissed, close_menu=close_menu,
            show_catalog=lambda _: (close_menu(),show_catalog()), exit_app=exit_app,
        ))

    picker = ft.FilePicker()
    gesture = ft.GestureDetector(expand=True, content=layer, drag_interval=16, on_pan_down=pan_down, on_pan_cancel=pan_cancel, on_pan_start=reading_pan_start,
        on_pan_update=pan_update, on_pan_end=pan_end, on_tap_up=collect_tap if multitap else tap,
        on_double_tap=None if multitap else double_tap)
    safe = ft.SafeArea(expand=True, content=gesture)

    def open_book(key=None, remember=True):
        nonlocal record, meter
        invalidate_taps()
        if key and remember:
            library.mark_opened(key)
        record = library.books[key] if key else {"title":"Texto de prueba","text":SAMPLE}
        meter = Reading(record)
        state.update(catalog=False, pages=[], index=0, finished=False)
        session.reset()
        size(state["width"],state["height"],update=False)
        if isinstance(record.get("anchor"),int):
            state["index"], line = resolve_anchor(state["pages"],max(0,record["anchor"]))
            state["finger"] = last_line_finger_y(line+1,state["row"])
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
        await intake.from_picker(lambda: picker.pick_files(
            dialog_title="Elegir libro", file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["pdf","epub"], with_data=True))

    def show_catalog():
        state["catalog"] = True
        invalidate_taps()
        sync_session()
        bottom = CATALOG_PLUS_SIZE + CATALOG_PLUS_BOTTOM + CATALOG_PLUS_GAP
        safe.content = ft.Stack(expand=True, fit=ft.StackFit.EXPAND, controls=[
            ft.Container(padding=ft.Padding(20,20,20,bottom), content=ft.Column(expand=True, controls=[
                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                    ft.Text("Mis libros", size=24),
                    ft.IconButton(icon=ft.Icons.SETTINGS, tooltip="Ajustes de lectura",on_click=double_tap),
                ]),
                ft.TextButton("Abrir texto de prueba",on_click=lambda _: open_book()),
                catalog_panel(library.ordered_items(), open_book, stats_rows, library.save,
                              selected_index=state.get("catalog_tab",0),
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
        page.services.extend([picker,haptic])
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
    if pdf_consumer is not None:
        page.run_task(pdf_consumer, intake.handle_document, report_error)

if __name__ == "__main__":
    from android_inbox import consume_android_pdfs
    ft.run(lambda page: main(page, pdf_consumer=consume_android_pdfs))
