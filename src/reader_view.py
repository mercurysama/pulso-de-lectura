"""Flet rendering for the guide, indicators, and reader dialogs."""
import flet as ft
import flet.canvas as cv

from reader import TOP, MIN_MARGIN, MAX_MARGIN, aperture, in_control_margin
from reader_prefs import FONTS, MARKERS, THEMES

POINT_RADIUS = 9
HUD_STYLE = ft.TextStyle(size=11, color="#A3ADB5", font_family="GuiaMono")

def stats_rows(reading):
    return [ft.Text(f"{label}: {value}", size=13) for label,value in reading.stats()]


def end_panel(margin, background, leave):
    final_note = ft.Column(tight=True, spacing=2, controls=[])
    end_position = ft.Column(tight=True,spacing=0,controls=[])
    footer = ft.Container(visible=False, left=18, right=18, bottom=margin + 4, padding=12, bgcolor=background,
                          content=ft.Column(spacing=2, scroll=ft.ScrollMode.AUTO, controls=[
                              ft.Text("Fin del texto", size=18),
                              final_note,
                              end_position,
                              ft.TextButton("Volver a mis libros", on_click=leave),
                          ]))
    return footer, final_note, end_position


def update_end_panel(footer, final_note, end_position, state, meter, end_navigation):
    footer.visible = state["finished"] and state["height"] >= 300
    footer.top = TOP + state["row"]*len(state["pages"][state["index"]]) + 4
    footer.bottom = state["margin"] + 4
    final_note.controls = stats_rows(meter)
    end_position.controls = end_navigation() if state["finished"] else []
    if footer.parent is not None:
        footer.update()


def draw_sheet(layer, sheet, state):
    background, ink = THEMES[state["theme"]]
    style = ft.TextStyle(size=state["font_size"], color=ink, font_family=FONTS[state["font"]][0])
    layer.controls[0].bgcolor = background
    row = state["row"]
    sheet.shapes = [
        cv.Text(x=state["padding"], y=TOP + row*i + row/2, value=line, style=style,
                alignment=ft.Alignment.CENTER_LEFT, max_lines=1)
        for i, line in enumerate(state["pages"][state["index"]])
    ]
    if sheet.parent is not None:
        layer.controls[0].update()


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
        x, point_y = state["point"] or (state["width"]/2, y)
        x = max(POINT_RADIUS, min(state["width"]-POINT_RADIUS, x))
        point_y = max(POINT_RADIUS, min(state["height"]-POINT_RADIUS, point_y))
        items.append(cv.Circle(x=x, y=point_y, radius=POINT_RADIUS,
                               paint=ft.Paint(color=MARKERS[state["marker"]])))
    shade.shapes = items
    if shade.parent is not None:
        shade.update()


def draw_hud(hud, state, seconds, local_time):
    y = state["height"] - state["margin"] / 2
    values = (
        (10, local_time, ft.Alignment.CENTER_LEFT),
        (state["width"] / 2, f"{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}", ft.Alignment.CENTER),
        (state["width"] - 10, f"Pág. {state['index']+1}/{len(state['pages'])}", ft.Alignment.CENTER_RIGHT),
    )
    items = [cv.Text(x=x, y=y, value=value, style=HUD_STYLE, alignment=align, max_lines=1)
             for x, value, align in values]
    if items != hud.shapes:
        hud.shapes = items
        if hud.parent is not None:
            hud.update()


def settings_dialog(state, *, set_pref, bookmark_controls, page_slider,
                    dismissed, close_menu, show_catalog, exit_app):
    def dropdown(label,key,options,reflow=False,redraw_text=False):
        return ft.Dropdown(label=label,value=state[key],
            options=[ft.DropdownOption(key=name) for name in options],
            on_select=lambda e: set_pref(key,e.control.value,reflow,redraw_text))

    def slider(key,low,high,divisions,unit,reflow=False):
        return ft.Slider(min=low,max=high,divisions=divisions,value=state[key],label="{value} "+unit,
            on_change_end=lambda e: set_pref(key,int(e.control.value),reflow))

    def body(*controls):
        return ft.Container(padding=10,content=ft.Column(scroll=ft.ScrollMode.AUTO,controls=list(controls)))

    tabs = ft.Tabs(length=5,selected_index=0,content=ft.Column(expand=True,spacing=4,controls=[
        ft.TabBar(scrollable=True,label_padding=8,label_text_style=ft.TextStyle(size=12),
            unselected_label_text_style=ft.TextStyle(size=12),
            tabs=[ft.Tab(label=name) for name in ("Máscara","Marcadores","Temas","Texto","Inicio")]),
        ft.TabBarView(expand=True,controls=[
            body(ft.Switch(label="Autoenfoque",value=state["snap"],on_change=lambda e: set_pref("snap",e.control.value)),
                 dropdown("Color del punto","marker",MARKERS),
                 ft.Text("Altura del margen de control"),slider("margin",MIN_MARGIN,MAX_MARGIN,12,"dp",True),
                 ft.Text("Opacidad de la máscara negra"),slider("opacity",90,100,2,"%")),
            body(*bookmark_controls()),
            body(dropdown("Tema de lectura","theme",THEMES,redraw_text=True),
                 ft.Text("El tema solo cambia el área del texto.")),
            body(dropdown("Tipografía","font",FONTS,reflow=True),
                 ft.Text("Tamaño de la letra"),slider("font_size",12,32,20,"sp",True),
                 ft.Text("Margen lateral"),slider("padding",8,36,14,"dp",True)),
            body(ft.Switch(label="Reabrir el último libro",value=state["reopen_last"],
                          on_change=lambda e: set_pref("reopen_last",e.control.value)),
                 ft.Text("Si lo desactivas, Pulso abre en Mis libros.")),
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
