from __future__ import annotations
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

def main(page: ft.Page):
    page.title = "Pulso de Lectura · Prueba"
    page.bgcolor = BG
    page.padding = 0
    page.spacing = 0
    page.fonts = {"GuiaMono": "DejaVuSansMono.ttf"}
    page.theme = ft.Theme(color_scheme_seed=ACCENT, font_family="GuiaMono")
    page.dark_theme = ft.Theme(color_scheme_seed=ACCENT, font_family="GuiaMono")
    page.theme_mode = ft.ThemeMode.DARK
    state = dict(width=360, height=640, pages=[], index=0, snap=True, finger=START_Y, point=None, dragging=False, marker="Rojo", margin=MARGIN, opacity=MASK_OPACITY, menu=False)
    style = ft.TextStyle(size=FONT, color=INK, font_family="GuiaMono")
    sheet = cv.Canvas(expand=True, shapes=[])
    shade = cv.Canvas(expand=True, shapes=[])
    menu_title = ft.Text()
    layer = ft.Stack(expand=True, fit=ft.StackFit.EXPAND, controls=[
        ft.Container(bgcolor=BG, expand=True, content=sheet),
        ft.TransparentPointer(expand=True, content=shade),
    ])

    def redraw():
        sheet.shapes = [
            cv.Text(x=X_PAD, y=TOP + ROW*i + ROW/2, value=line, style=style,
                    alignment=ft.Alignment.CENTER_LEFT, max_lines=1)
            for i, line in enumerate(state["pages"][state["index"]])
        ]
        if sheet.parent is not None:
            sheet.update()
        paint_mask()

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
        # Bloque 0 usa líneas ficticias; ubicar de nuevo el inicio aproximado al rotar.
        state.update(width=w, height=h, pages=paginate(SAMPLE,w,h,state["margin"]), index=0, finger=START_Y, point=None, dragging=False)
        while state["index"] < len(state["pages"])-1 and anchor >= len(state["pages"][state["index"]]):
            anchor -= len(state["pages"][state["index"]])
            state["index"] += 1
        if update:
            redraw()

    def on_resize(e):
        if e.width and e.height:
            size(e.width,e.height)

    def follow(e):
        if not state["menu"]:
            state["finger"] = e.local_position.y
            state["point"] = (e.local_position.x, e.local_position.y + POINT_OFFSET)
            paint_mask()

    def pan_update(e):
        if not state["menu"]:
            state["dragging"] = True
            follow(e)

    def start_page():
        state.update(finger=START_Y, point=None, dragging=False)
        redraw()

    def pan_end(_):
        was_dragging = state["dragging"]
        state["dragging"] = False
        line_count = len(state["pages"][state["index"]])
        if not state["menu"] and was_dragging and in_control_margin(state["finger"], state["height"], state["margin"]):
            if state["index"]+1 < len(state["pages"]):
                state["index"] += 1
                start_page()
            else:
                # Fin del texto: devolver el último renglón, sin volver al inicio.
                state["finger"] = last_line_finger_y(line_count)
                paint_mask()

    def tap(e):
        if not state["menu"]:
            state["index"] = next_page(state["index"],len(state["pages"]),e.local_position.x,state["width"])
            start_page()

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
        menu_title.value = f"Pantalla {state['index'] + 1} de {len(state['pages'])} · Texto ficticio"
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
            actions=[ft.TextButton("Volver al inicio",on_click=restart), ft.TextButton("Seguir leyendo",on_click=close_menu)],
        ))

    sheet.on_resize = on_resize
    size(page.width or 360, page.height or 640, update=False)
    redraw()
    page.add(ft.SafeArea(expand=True, content=ft.GestureDetector(
        expand=True, content=layer, drag_interval=16, on_pan_start=follow,
        on_pan_update=pan_update, on_pan_end=pan_end, on_tap_up=tap, on_double_tap=double_tap,
    )))

if __name__ == "__main__":
    ft.run(main)
