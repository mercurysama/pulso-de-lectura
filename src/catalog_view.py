"""Compact, scrollable history contents for the catalog."""
import flet as ft

from books import Reading

def history_panel(items, open_book, stats_rows):
    cards = []
    details = []

    def toggle(current):
        for detail in details:
            new = detail is current and not detail.visible
            if detail.visible != new:
                detail.visible = new
                detail.update()

    for key, item in items:
        item_stats = ft.Column(controls=stats_rows(Reading(item)), tight=True, spacing=3, visible=False)
        details.append(item_stats)
        title = item.get("title", "Sin título").replace("_", " ")
        label = "EPUB" if item.get("format") == "epub" else "PDF"
        heading = ft.Row(controls=[
            ft.Text(title, expand=True, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS,
                    weight=ft.FontWeight.W_500),
            ft.Text(label, color="#9EC9CC", size=11),
        ])
        cards.append(ft.GestureDetector(
            on_tap=lambda _, detail=item_stats: toggle(detail),
            on_double_tap=lambda _, book_key=key: open_book(book_key),
            content=ft.Container(
                padding=ft.Padding(12, 9, 12, 9), bgcolor="#26323C",
                border_radius=8, content=ft.Column(controls=[heading, item_stats], spacing=5),
            ),
        ))

    hint = (ft.Text("Un toque: datos · Dos toques: abrir", size=12, color="#B9CBD0")
            if cards else ft.Text("Agrega un PDF o EPUB con el botón +.", size=13, color="#B9CBD0"))
    history = ft.ListView(expand=True, scroll=ft.ScrollMode.ALWAYS, spacing=8,
                          padding=ft.Padding(0,0,12,2), controls=[hint, *cards])
    return ft.Container(
        expand=True, padding=12, bgcolor="#1A242E", border_radius=12,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Column(controls=[
            ft.Text("Historial de lectura", size=16, weight=ft.FontWeight.W_600),
            history,
        ], spacing=8),
    )
