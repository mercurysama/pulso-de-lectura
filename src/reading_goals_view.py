"""Flet dialogs for private trophies and opt-in native sharing."""
import flet as ft
from reading_goals import COLORS, DAILY_WORDS, progress, share_message


def show_goals(page, records, title, send_share=None):
    today, week, trophies = progress(records)

    def preview(trophy):
        include = ft.Checkbox(label="Incluir el título del libro", value=True) if title else None
        text = ft.Text(share_message(trophy, title))

        def refresh(_):
            text.value = share_message(trophy, title if include.value else "")
            if text.parent is not None:
                text.update()

        if include is not None:
            include.on_change = refresh

        async def share(_):
            try:
                await send_share(share_message(trophy, title if include and include.value else ""))
            except Exception:
                page.show_dialog(ft.SnackBar(ft.Text("No se pudo abrir el menú para compartir.")))

        page.pop_dialog()
        page.show_dialog(ft.AlertDialog(title=ft.Text("Vista previa"), modal=True,
            content=ft.Column(tight=True, controls=[text] + ([include] if include else [])),
            actions=[ft.TextButton("Cancelar", on_click=lambda _:page.pop_dialog()),
                     ft.TextButton("Compartir", on_click=share)]))

    rows = [ft.Text(f"Meta de hoy: {today}/{DAILY_WORDS} palabras"),
            ft.Text(f"Semana actual: {week}/7 días con meta cumplida"),
            ft.Text("Trofeos", weight=ft.FontWeight.BOLD)]
    if not trophies:
        rows.append(ft.Text("Todavía no hay trofeos. Empieza leyendo a tu ritmo."))
    for trophy in trophies:
        description = f"{trophy.name} · {trophy.days} días"
        if trophy.week:
            description += f" · {trophy.week}"
        rows.append(ft.Row(controls=[
            ft.Icon(ft.Icons.EMOJI_EVENTS, color=COLORS[trophy.rank]),
            ft.Text(description, expand=True),
            *([ft.IconButton(icon=ft.Icons.SHARE, tooltip="Compartir logro",
                             on_click=lambda _, tr=trophy:preview(tr))] if send_share else []),
        ]))
    page.show_dialog(ft.AlertDialog(title=ft.Text("Logros"), modal=True,
        content=ft.Container(width=390, height=350,
                             content=ft.Column(controls=rows, scroll=ft.ScrollMode.AUTO)),
        actions=[ft.TextButton("Cerrar", on_click=lambda _:page.pop_dialog())]))
