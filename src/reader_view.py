"""Flet rendering for the guide, indicators, and reader dialogs."""
import flet as ft
import flet.canvas as cv

from reader import Heading, TOP, MIN_MARGIN, MAX_MARGIN, aperture, in_control_margin
from pulso_version import VERSION
from reader_prefs import FONTS, GUIDE_POINTS, MARKERS, ORIENTATIONS, POMODORO_SOUNDS, TEXT_ALIGNMENTS, THEMES

POINT_RADIUS = 9
FOCUS_SLIDER_COLOR = "#F07870"
REST_SLIDER_COLOR = "#8AC47B"
HUD_STYLE = ft.TextStyle(size=11, color="#A3ADB5", font_family="GuiaMono")

def stats_rows(reading):
    return [ft.Text(f"{label}: {value}", size=13) for label,value in reading.stats()]


def end_panel(margin, background, leave):
    final_note = ft.Column(tight=True, spacing=2, controls=[])
    end_position = ft.Column(tight=True, spacing=0, controls=[])
    footer = ft.Container(
        visible=False, left=18, right=18, padding=12, bgcolor=background,
        border=ft.Border.all(1, "#394650"), border_radius=14,
        content=ft.Column(spacing=4, controls=[
            ft.Text("Fin del texto", size=18),
            ft.Column(expand=True, spacing=4, scroll=ft.ScrollMode.AUTO,
                      controls=[final_note, end_position]),
            ft.TextButton("Volver a mis libros", on_click=leave),
        ]),
    )
    return footer, final_note, end_position


def update_end_panel(footer, final_note, end_position, state, meter, end_navigation):
    footer.visible = state["finished"]
    if footer.visible:
        height = state["height"]
        # Place the card over the page, not in the leftover space below its text.
        usable = max(1, height - min(state["margin"], height * 0.15))
        footer.height = min(300, max(1, usable - 16))
        footer.top = (usable - footer.height) / 2
        footer.left = footer.right = max(8, (state["width"] - 440) / 2)
        final_note.controls = stats_rows(meter)
        end_position.controls = end_navigation()
    if footer.parent is not None:
        footer.update()


def draw_sheet(layer, sheet, state):
    background, ink = THEMES[state["theme"]]
    style = ft.TextStyle(size=state["font_size"], color=ink, font_family=FONTS[state["font"]][0])
    bold = ft.TextStyle(size=state["font_size"], color=ink, font_family=FONTS[state["font"]][0], weight=ft.FontWeight.BOLD)
    layer.controls[0].bgcolor = background
    row = state["row"]
    x, alignment = {
        "Izquierda": (state["padding"], ft.Alignment.CENTER_LEFT),
        "Centrado": (state["width"]/2, ft.Alignment.CENTER),
        "Derecha": (state["width"]-state["padding"], ft.Alignment.CENTER_RIGHT),
    }[state["text_align"]]
    sheet.shapes = [
        cv.Text(x=x, y=TOP + row*i + row/2, value=line, style=bold if isinstance(line, Heading) else style,
                alignment=alignment, max_lines=1)
        for i, line in enumerate(state["pages"][state["index"]])
    ]
    if sheet.parent is not None:
        layer.controls[0].update()


def guide_anchors(width, mode):
    if mode == "Dos" and width >= 144:
        inset = max(48, width * .20)
        return inset, width - inset
    return (width / 2,)


def guide_positions(state):
    anchors = guide_anchors(state["width"], state.get("guide_points", "Uno"))
    point = state["point"]
    active = state.get("active_guide")
    y = point[1] if point else state["finger"]
    y = max(POINT_RADIUS, min(state["height"]-POINT_RADIUS, y))
    return tuple(
        (max(POINT_RADIUS, min(state["width"]-POINT_RADIUS, point[0])),
         y) if point and active == i else (anchor, y)
        for i, anchor in enumerate(anchors)
    )


def guide_hit(state, pos):
    if state["finger"] is None:
        return None
    positions = guide_positions(state)
    distances = [(pos.x-x)**2 + (pos.y-y)**2 for x, y in positions]
    idx = min(range(len(distances)), key=distances.__getitem__)
    return idx if distances[idx] <= 22**2 else None


def draw_mask(shade, state):
    y = state["finger"]
    items = []
    if y is not None:
        count = len(state["pages"][state["index"]])
        opaque = ft.Paint(color=ft.Colors.BLACK)
        translucent = ft.Paint(color=ft.Colors.with_opacity(state["opacity"]/100, ft.Colors.BLACK))
        if in_control_margin(y, state["height"], state["margin"]):
            items = [cv.Rect(x=0, y=0, width=state["width"], height=state["height"], paint=opaque)]
        else:
            a, b = aperture(y, count, state["snap"], state["row"])
            items = [cv.Rect(x=0, y=0, width=state["width"], height=a, paint=translucent),
                     cv.Rect(x=0, y=b, width=state["width"], height=max(0,state["height"]-b), paint=translucent)]
            items.append(cv.Rect(x=0,y=state["height"]-state["margin"],width=state["width"],
                                 height=state["margin"],paint=opaque))
        items.extend(cv.Circle(x=x, y=point_y, radius=POINT_RADIUS,
                               paint=ft.Paint(color=MARKERS[state["marker"]]))
                     for x, point_y in guide_positions(state))
    shade.shapes = items
    if shade.parent is not None:
        shade.update()


TOMATO_ROWS = (
    (5, 4), (3, 8), (2, 10), (1, 12), (0, 14), (0, 14), (0, 14),
    (1, 12), (1, 12), (2, 10), (3, 8), (5, 4),
)


def hud_center_y(height, margin):
    # Anchor to the upper edge of the strip, not its center. Leave the
    # remaining space below the indicators for the Android navigation bar.
    return height - margin + 12


def tomato_center(width, height, margin):
    return width / 2 + 34, hud_center_y(height, margin)


def tomato_hit(x, y, width, height, margin):
    cx, cy = tomato_center(width, height, margin)
    return abs(x - cx) <= 20 and max(height - margin, cy - 16) <= y <= min(height, cy + 16)


def tomato_shapes(x, y, fill, resting, paused=False, waiting=False):
    left, top = x - 7, y - 5
    live = "#8AC47B" if resting else "#F07870"
    base = ft.Paint(color="#6A4D4C")
    middle = ft.Paint(color="#281B1C")
    active = ft.Paint(color=live)
    leaf = ft.Paint(color="#8AC47B")
    result = [cv.Rect(x=x-1,y=top-3,width=2,height=3,paint=leaf),
              cv.Rect(x=x-4,y=top-2,width=8,height=1,paint=leaf)]
    line = len(TOMATO_ROWS) * (1 - max(0, min(1, fill)))
    for i, (start, width) in enumerate(TOMATO_ROWS):
        result.append(cv.Rect(x=left+start,y=top+i,width=width,height=1,paint=base))
        if width > 2:
            result.append(cv.Rect(x=left+start+1,y=top+i,width=width-2,height=1,paint=middle))
        filled = max(0, min(1, i+1-line))
        if filled > 0:
            result.append(cv.Rect(x=left+start+1,y=top+i+1-filled,
                                  width=width-2,height=filled,paint=active))
    if waiting:
        for offset, height in ((-2,7),(-1,7),(0,5),(1,3),(2,1)):
            result.append(cv.Rect(x=x+offset,y=y-height//2,width=1,height=height,
                                  paint=ft.Paint(color="#F0F2F5")))
    elif paused:
        for offset in (-3, 1):
            result.append(cv.Rect(x=x+offset,y=y-2,width=2,height=5,
                                  paint=ft.Paint(color="#F0F2F5")))
    return result


def draw_hud(hud, state, seconds, local_time, timer=None, *, screen=None):
    y = hud_center_y(state["height"], state["margin"])
    values = (
        (10, local_time, ft.Alignment.CENTER_LEFT),
        (state["width"] / 2 - (10 if timer else 0), f"{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}", ft.Alignment.CENTER),
        (state["width"] - 10, f"Pant. {state['index']+1}/{len(state['pages'])}", ft.Alignment.CENTER_RIGHT),
    )
    items = [cv.Text(x=x, y=y-(5 if screen is not None and i==2 else 0), value=value,
                     style=HUD_STYLE, alignment=align, max_lines=1)
             for i,(x,value,align) in enumerate(values)]
    if screen is not None:
        spent, rate = screen
        label = f"{spent//60}:{spent%60:02d} · {rate if rate is not None else '—'} ppm"
        size = min(9, max(6, (state["width"]/2-(50 if timer else 33))/(.64*len(label))))
        items.append(cv.Text(x=state["width"]-10,y=y+6,value=label,
            style=ft.TextStyle(size=size,color="#A3ADB5",font_family="GuiaMono"),
            alignment=ft.Alignment.CENTER_RIGHT,max_lines=1))
    if timer:
        if len(timer) > 3 and timer[3]:
            resting = timer[1]
            items.append(cv.Text(x=state["width"]/2-10,y=y+6,
                value="Iniciar lectura" if resting else "Iniciar descanso",
                style=ft.TextStyle(size=8,color="#E4B680",font_family="GuiaMono"),
                alignment=ft.Alignment.CENTER,max_lines=1))
            items[1].y = y-5
        items.extend(tomato_shapes(*tomato_center(state["width"],state["height"],state["margin"]), *timer))
    if items != hud.shapes:
        hud.shapes = items
        if hud.parent is not None:
            hud.update()


def settings_dialog(state, *, set_pref, bookmark_controls, page_slider,
                    dismissed, close_menu, show_catalog, exit_app,
                    chapter_controls=lambda: (), preview_alarm=None, open_source=None):
    def dropdown(label,key,options,reflow=False,redraw_text=False):
        return ft.Dropdown(label=label,value=state[key],
            options=[ft.DropdownOption(key=name) for name in options],
            on_select=lambda e: set_pref(key,e.control.value,reflow,redraw_text))

    def slider(key,low,high,divisions,unit,reflow=False):
        return ft.Slider(min=low,max=high,divisions=divisions,value=state[key],label="{value} "+unit,
            on_change_end=lambda e: set_pref(key,int(e.control.value),reflow))

    def duration(label, key, high, color):
        amount = ft.Text(f"{state[key]} min", color=color, size=13)
        def show_amount(value):
            amount.value = f"{round(value)} min"
            if amount.parent is not None:
                amount.update()

        def save_duration(e):
            minutes = round(e.control.value)
            show_amount(minutes)
            set_pref(key, minutes)

        return ft.Column(spacing=0, controls=[
            ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Text(label, expand=True, size=13), amount,
            ]),
            ft.Slider(min=1, max=high, divisions=high-1, value=state[key],
                      label="{value} min", round=0,
                      active_color=color, thumb_color=color,
                      on_change=lambda e: show_amount(e.control.value),
                      on_change_end=save_duration),
        ])

    def wrapping_switch(label, key):
        # Flet's inline Switch label can overflow in narrow Android dialogs.
        return ft.Row(controls=[
            ft.Switch(value=state[key], tooltip=label,
                      on_change=lambda e: set_pref(key,e.control.value)),
            ft.Text(label, expand=True, size=14),
        ])

    def body(*controls):
        return ft.Container(padding=10,content=ft.Column(scroll=ft.ScrollMode.AUTO,controls=list(controls)))

    def source_button(label, url):
        if open_source is None:
            return ft.TextButton(label, url=url)

        async def open_in_browser(_):
            await open_source(url)

        return ft.TextButton(label, on_click=open_in_browser)

    def section(title, *controls):
        return ft.Container(bgcolor="#192229", border_radius=9, padding=10,
                            content=ft.Column(spacing=8, controls=[
                                ft.Text(title, size=15, weight=ft.FontWeight.W_600),
                                *controls]))

    tabs = ft.Tabs(length=8,selected_index=0,content=ft.Column(expand=True,spacing=4,controls=[
        ft.TabBar(scrollable=True,label_padding=8,label_text_style=ft.TextStyle(size=12),
            unselected_label_text_style=ft.TextStyle(size=12),
            tabs=[ft.Tab(label=name) for name in ("Texto","Marcadores","Capítulos","Temas","Inicio","Pomodoro","Fuentes","Acerca de")]),
        ft.TabBarView(expand=True,controls=[
            body(section("Texto", dropdown("Tipografía","font",FONTS,reflow=True),
                 dropdown("Alineación","text_align",TEXT_ALIGNMENTS,redraw_text=True),
                 ft.Text("Tamaño de la letra"),slider("font_size",12,32,20,"sp",True),
                 ft.Text("Margen lateral"),slider("padding",8,36,14,"dp",True),
                 *([dropdown("Orientación de pantalla","orientation",ORIENTATIONS)] if state.get("android") else [])),
                 section("Máscara", ft.Switch(label="Autoenfoque",value=state["snap"],on_change=lambda e: set_pref("snap",e.control.value)),
                 dropdown("Color del punto","marker",MARKERS),
                 dropdown("Puntos de guía","guide_points",GUIDE_POINTS),
                 ft.Text("Altura del margen de control"),slider("margin",MIN_MARGIN,MAX_MARGIN,12,"dp",True),
                 ft.Text("Opacidad de la máscara negra"),slider("opacity",90,100,2,"%"))),
            body(*bookmark_controls()),
            body(*chapter_controls()),
            body(dropdown("Tema de lectura","theme",THEMES,redraw_text=True),
                 ft.Text("El tema solo cambia el área del texto.")),
            body(wrapping_switch("Reabrir el último libro","reopen_last"),
                 ft.Text("Si lo desactivas, Pulso abre en Mis libros."),
                 wrapping_switch("Mostrar resumen de lectura antes de salir","exit_summary"),
                 *([wrapping_switch("Modo Cacomixtle","locked_reading"),
                    ft.Text("Lee con Android bloqueado. En Biblioteca, toca el candado para elegir libros. Requiere Android 8.1 y bloqueo seguro.")] if state.get("android") else [])),
            body(ft.Switch(label="Activar Pomodoro",value=state["pomodoro"],
                          on_change=lambda e: set_pref("pomodoro",e.control.value)),
                 ft.Text("El tomate se vacía al leer y se llena al descansar. Tócalo para pausar o reanudar. Al terminar cada fase, Pulso avisa y espera a que toques el tomate para iniciar la siguiente."),
                 duration("Lectura (cada pomodoro)", "focus_minutes", 60, FOCUS_SLIDER_COLOR),
                 duration("Descanso corto", "break_minutes", 30, REST_SLIDER_COLOR),
                 duration("Descanso largo", "long_break_minutes", 60, REST_SLIDER_COLOR),
                 ft.Text("Bloques de lectura antes del descanso largo"),slider("focus_blocks",2,8,6,""),
                 dropdown("Sonido en Android","pomodoro_sound",POMODORO_SOUNDS),
                 *([ft.Text("Los timbres usan el volumen de alarmas. Solo en el lector normal."),
                    ft.Row(wrap=True, controls=[ft.TextButton(label, on_click=lambda _, cue=cue: preview_alarm(cue))
                        for label, cue in (("Probar fin de lectura","lectura"), ("Probar fin de descanso","descanso"),
                                           ("Probar fin de sesión","sesion"))])] if preview_alarm else [])),
            body(ft.Text("Proyecto Gutenberg",size=18),
                 ft.Text("Biblioteca gratuita de libros electrónicos. Descarga un EPUB y ábrelo desde la Biblioteca de Pulso."),
                 source_button("Abrir Proyecto Gutenberg", "https://www.gutenberg.org/"),
                 source_button("Ver libros en español", "https://www.gutenberg.org/browse/languages/es"),
                 ft.Divider(),
                 ft.Text("Biblioteca PruébaT",size=18),
                 ft.Text("Biblioteca digital de Fundación Carlos Slim, con libros en PDF y EPUB."),
                 source_button("Abrir Biblioteca PruébaT", "https://pruebat.org/biblioteca-digital")),
            body(ft.Text("Pulso de Lectura",size=18),
                 ft.Text(f"Versión {VERSION}",size=14,selectable=True),
                 ft.Text("Lector para PDF y EPUB con guía por renglón.")),
        ]),
    ]))
    panel = ft.Container(expand=True,bgcolor="#212931",border_radius=12,padding=6,content=tabs)
    settings = ft.Column(spacing=8,controls=([page_slider()] if not state["catalog"] else [])+[panel])
    return ft.AlertDialog(
        modal=True,on_dismiss=dismissed,title=ft.Text("Ajustes de lectura",size=18),
        content=ft.Container(width=430,height=max(145,min(420,state["height"]-180)),
                             content=settings),
        actions=([ft.TextButton("Listo",on_click=close_menu)] if state["catalog"] else [
            ft.TextButton("Seguir leyendo",on_click=close_menu),
            ft.TextButton("Mis libros",on_click=show_catalog),
            ft.TextButton("Salir",on_click=exit_app),
        ]),
    )
