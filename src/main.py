from __future__ import annotations
import asyncio
import os
from pathlib import Path
from time import monotonic
from books import Library, Reading, words
import flet as ft
import flet.canvas as cv
from reader import (FONT, ROW, X_PAD, TOP, FINGER, MARGIN, MIN_MARGIN, MAX_MARGIN,
                    SAMPLE, paginate, next_page, aperture, in_control_margin, last_line_finger_y)

BG = "#101820"
INK = "#EDF4F6"
ACCENT = "#4DD5CF"
MARKERS = {"Rojo":"#FF5353", "Cian":"#49E5E5", "Azul":"#75A9FF", "Ámbar":"#FFBF57"}
START_Y = TOP + ROW + FINGER
POINT_RADIUS, POINT_OFFSET, MASK_OPACITY = 9, 12, 90

def main(page: ft.Page, start_in_catalog=True, pdf_consumer=None):
    page.title = "Pulso de Lectura · Prueba"
    page.bgcolor = BG
    page.padding = 0
    page.spacing = 0
    page.fonts = {"GuiaMono": "DejaVuSansMono.ttf"}
    page.theme = ft.Theme(color_scheme_seed=ACCENT, font_family="GuiaMono")
    page.dark_theme = ft.Theme(color_scheme_seed=ACCENT, font_family="GuiaMono")
    page.theme_mode = ft.ThemeMode.DARK
    state = dict(width=360, height=640, pages=[], index=0, snap=True, finger=START_Y, point=None, dragging=False, marker="Rojo", margin=MARGIN, opacity=MASK_OPACITY, menu=False)
    library = Library(os.environ.get("FLET_APP_STORAGE_DATA") if start_in_catalog else None)
    record = {"title":"Texto de prueba", "text":SAMPLE}
    meter = Reading(record)
    state.update(catalog=False, finished=False, reached_last=False)
    style = ft.TextStyle(size=FONT, color=INK, font_family="GuiaMono")
    sheet = cv.Canvas(expand=True, shapes=[])
    shade = cv.Canvas(expand=True, shapes=[])
    menu_title = ft.Text()
    layer = ft.Stack(expand=True, fit=ft.StackFit.EXPAND, controls=[
        ft.Container(bgcolor=BG, expand=True, content=sheet),
        ft.TransparentPointer(expand=True, content=shade),
    ])

    def stats_rows(reading):
        return [ft.Text(f"{label}: {value}", size=13) for label,value in reading.stats()]

    final_note = ft.Column(tight=True, spacing=2, controls=[])
    footer = ft.Container(visible=False, left=18, right=18, bottom=8, padding=12, bgcolor=BG,
                          content=ft.Column(spacing=2, scroll=ft.ScrollMode.AUTO, controls=[
                              ft.Text("Fin del texto", size=18),
                              final_note,
                              ft.TextButton("Volver a mis libros", on_click=lambda _: show_catalog()),
                          ]))
    layer.controls.append(footer)

    def persist():
        meter.persist()
        record["page"] = state["index"]
        library.save()

    def line_index(y):
        count = len(state["pages"][state["index"]])
        return max(0, min(count-1, int((aperture(y,count,True)[0]-TOP)//ROW)))

    def track(y):
        if in_control_margin(y,state["height"],state["margin"]):
            meter.observe(None, 0, monotonic())
        else:
            index = line_index(y)
            absolute = sum(map(len,state["pages"][:state["index"]])) + index
            meter.observe(absolute, words(state["pages"][state["index"]][index]), monotonic())

    def update_footer():
        footer.visible = state["finished"] and state["height"] >= 300
        footer.top = TOP + ROW*len(state["pages"][state["index"]]) + 4
        final_note.controls = stats_rows(meter)
        if footer.parent is not None:
            footer.update()

    def redraw():
        sheet.shapes = [
            cv.Text(x=X_PAD, y=TOP + ROW*i + ROW/2, value=line, style=style,
                    alignment=ft.Alignment.CENTER_LEFT, max_lines=1)
            for i, line in enumerate(state["pages"][state["index"]])
        ]
        if sheet.parent is not None:
            sheet.update()
        paint_mask()
        update_footer()

    def paint_mask():
        y = state["finger"]
        items = []
        if y is not None:
            count = len(state["pages"][state["index"]])
            opaque = ft.Paint(color=ft.Colors.BLACK)
            translucent = ft.Paint(color=ft.Colors.with_opacity(state["opacity"]/100, ft.Colors.BLACK))
            if in_control_margin(y, state["height"], state["margin"]):
                items = [cv.Rect(x=0, y=0, width=state["width"], height=state["height"], paint=opaque)]
            else:
                a, b = aperture(y, count, state["snap"])
                items = [cv.Rect(x=0, y=0, width=state["width"], height=a, paint=translucent),
                         cv.Rect(x=0, y=b, width=state["width"], height=max(0,state["height"]-b), paint=translucent)]
            x, point_y = state["point"] or (state["width"]/2, START_Y)
            x = max(POINT_RADIUS, min(state["width"]-POINT_RADIUS, x))
            point_y = max(POINT_RADIUS, min(state["height"]-POINT_RADIUS, point_y))
            items.append(cv.Circle(x=x, y=point_y, radius=POINT_RADIUS,
                                   paint=ft.Paint(color=MARKERS[state["marker"]])))
        shade.shapes = items
        if shade.parent is not None:
            shade.update()

    def size(w, h, update=True):
        old_rows = state["pages"]
        old_i = state["index"]
        anchor = sum(map(len,old_rows[:old_i])) + (max(0,int((aperture(state["finger"], len(old_rows[old_i]), True)[0]-TOP)//ROW)) if old_rows and state["finger"] is not None else 0)
        pages = paginate(record["text"],w,h,state["margin"])
        if h >= 300:
            capacity = max(1,int((h-TOP-252)//ROW))
            if len(pages[-1]) > capacity:
                pages[-1:] = [pages[-1][:-capacity],pages[-1][-capacity:]]
        state.update(width=w, height=h, pages=pages, index=0, finger=START_Y, point=None, dragging=False)
        while state["index"] < len(state["pages"])-1 and anchor >= len(state["pages"][state["index"]]):
            anchor -= len(state["pages"][state["index"]])
            state["index"] += 1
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

    def pan_start(e):
        state["reached_last"] = False
        follow(e)

    def pan_update(e):
        if not state["menu"] and not state["finished"]:
            state["dragging"] = True
            y = e.local_position.y
            track(y)
            if not in_control_margin(y,state["height"],state["margin"]) and line_index(y) == len(state["pages"][state["index"]])-1:
                state["reached_last"] = True
            follow(e)

    def start_page():
        state.update(finger=START_Y, point=None, dragging=False, finished=False)
        redraw()

    def pan_end(_):
        was_dragging = state["dragging"]
        state["dragging"] = False
        reached_last = state["reached_last"]
        state["reached_last"] = False
        line_count = len(state["pages"][state["index"]])
        if not state["menu"] and not state["finished"] and was_dragging:
            meter.observe(None,0,monotonic())
            at_margin = in_control_margin(state["finger"], state["height"], state["margin"])
            if state["index"]+1 == len(state["pages"]) and line_count and reached_last and (at_margin or line_index(state["finger"]) == line_count-1):
                state["finger"] = last_line_finger_y(line_count)
                state["finished"] = True
                record["finished"] = True
                paint_mask()
                update_footer()
                if state["height"] < 300:
                    def leave(_):
                        page.pop_dialog()
                        show_catalog()
                    page.show_dialog(ft.AlertDialog(title=ft.Text("Fin del texto"),
                        content=ft.Column(tight=True, scroll=ft.ScrollMode.AUTO, controls=stats_rows(meter)), actions=[ft.TextButton("Volver a mis libros",on_click=leave)]))
            elif at_margin and state["index"]+1 < len(state["pages"]):
                state["index"] += 1
                start_page()
            persist()

    def tap(e):
        if not state["menu"] and not state["finished"]:
            meter.current = None
            state["index"] = next_page(state["index"],len(state["pages"]),e.local_position.x,state["width"])
            start_page()
            persist()

    def dismissed(_=None):
        state["menu"] = False
        paint_mask()

    def close_menu(_=None):
        dismissed()
        page.pop_dialog()

    def switch_mode(e):
        state["snap"] = e.control.value
        paint_mask()

    def set_marker(e):
        state["marker"] = e.control.value or "Rojo"
        paint_mask()

    def set_opacity(e):
        state["opacity"] = int(e.control.value)
        paint_mask()

    def set_margin(e):
        state["margin"] = int(e.control.value)
        size(state["width"], state["height"])

    def restart(_):
        state["index"] = 0
        close_menu()
        start_page()

    def double_tap(_):
        if state["menu"]:
            return
        state["menu"] = True
        paint_mask()
        menu_title.value = f"Pantalla {state['index'] + 1} de {len(state['pages'])} · {record['title']}"
        page.show_dialog(ft.AlertDialog(
            modal=True,
            on_dismiss=dismissed,
            title=ft.Text("Prueba de lectura"),
            content=ft.Column(tight=True, scroll=ft.ScrollMode.AUTO, controls=[
                menu_title,
                ft.Switch(label="Autoenfoque",value=state["snap"],on_change=switch_mode),
                ft.Dropdown(label="Color del punto",value=state["marker"], options=[ft.DropdownOption(key=name) for name in MARKERS],on_select=set_marker),
                ft.Text("Altura del margen de control"),
                ft.Slider(min=MIN_MARGIN,max=MAX_MARGIN,divisions=12,value=state["margin"],label="{value} dp",on_change_end=set_margin),
                ft.Text("Opacidad de la máscara negra"),
                ft.Slider(min=90,max=100,divisions=2,value=state["opacity"],label="{value} %",on_change_end=set_opacity),
                ft.Text("Al soltar en el margen negro, empieza la página siguiente."),
            ]),
            actions=[ft.TextButton("Volver al inicio",on_click=restart), ft.TextButton("Mis libros",on_click=lambda _: (close_menu(),show_catalog())), ft.TextButton("Seguir leyendo",on_click=close_menu)],
        ))

    picker = ft.FilePicker()
    gesture = ft.GestureDetector(expand=True, content=layer, drag_interval=16, on_pan_start=pan_start,
        on_pan_update=pan_update, on_pan_end=pan_end, on_tap_up=tap, on_double_tap=double_tap)
    safe = ft.SafeArea(expand=True, content=gesture)

    def open_book(key=None):
        nonlocal record, meter
        record = library.books[key] if key else {"title":"Texto de prueba","text":SAMPLE}
        meter = Reading(record)
        state.update(catalog=False, pages=[], index=0, finished=False)
        size(state["width"],state["height"],update=False)
        state["index"] = min(len(state["pages"])-1,record.get("page",0))
        safe.content = gesture
        safe.update()
        redraw()

    import_lock = asyncio.Lock()

    def report_error(error):
        message = str(error) if isinstance(error,(str,ValueError)) else "No se pudo abrir ese PDF."
        page.show_dialog(ft.AlertDialog(title=ft.Text("No se pudo importar"), content=ft.Text(message),
                                       actions=[ft.TextButton("Cerrar",on_click=lambda _: page.pop_dialog())]))

    async def handle_pdf(name, data):
        try:
            if len(data) > 35*1024*1024:
                raise ValueError("Para esta prueba elige un PDF de hasta 35 MB.")
            async with import_lock:
                key = await asyncio.to_thread(library.add, name, data)
                open_book(key)
        except Exception as exc:
            report_error(exc)
            return False
        return True

    async def import_pdf(_):
        try:
            files = await picker.pick_files(dialog_title="Elegir PDF", file_type=ft.FilePickerFileType.CUSTOM,
                                            allowed_extensions=["pdf"], with_data=True)
            if not files:
                return
            file = files[0]
            if file.size > 35*1024*1024:
                raise ValueError("Para esta prueba elige un PDF de hasta 35 MB.")
            data = bytes(file.bytes) if file.bytes else await asyncio.to_thread(Path(file.path).read_bytes)
            await handle_pdf(file.name, data)
        except Exception as exc:
            report_error(exc)

    def show_catalog():
        state["catalog"] = True
        entries = []
        for key, item in library.books.items():
            details = ft.Column(controls=stats_rows(Reading(item)), tight=True, spacing=2, visible=False)
            def toggle(_, detail=details):
                detail.visible = not detail.visible
                detail.update()
            entries.append(ft.GestureDetector(on_tap=toggle,on_double_tap=lambda _, k=key: open_book(k),
                content=ft.Container(padding=8, content=ft.Column(controls=[ft.Text(item["title"]),details]))))
        safe.content = ft.Stack(expand=True, fit=ft.StackFit.EXPAND, controls=[
            ft.Container(padding=ft.Padding(20,20,20,80), content=ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, controls=[
                ft.Text("Mis libros", size=24),
                ft.TextButton("Abrir texto de prueba",on_click=lambda _: open_book()),
                *([ft.Text("Toca un título para ver sus datos. Doble toque para abrir.")] if entries else []),
                *entries,
            ])),
            ft.Container(bottom=16, right=16, content=ft.FloatingActionButton(
                icon=ft.Icons.ADD, tooltip="Abrir PDF",on_click=import_pdf)),
        ])
        safe.update()

    sheet.on_resize = on_resize
    size(page.width or 360, page.height or 640, update=False)
    redraw()
    if start_in_catalog:
        page.services.append(picker)
    page.add(safe)
    if start_in_catalog:
        show_catalog()
    if pdf_consumer is not None:
        page.run_task(pdf_consumer, handle_pdf, report_error)

if __name__ == "__main__":
    from android_inbox import consume_android_pdfs
    ft.run(lambda page: main(page, pdf_consumer=consume_android_pdfs))
