"""Fixed catalog tabs with independent scrolling and local favorites."""
import flet as ft

from books import Reading

FAVORITE = "#F4C95D"
MUTED = "#9EAEB6"


def catalog_panel(items, open_book, stats_rows, save, *, selected_index=0, on_tab_change=None, on_history_long_press=None):
    items = list(items)
    history_stars = {}
    show_hint = "Un toque: datos · Dos toques: abrir"
    history_hint = (show_hint + " · Mantén pulsado para quitar"
                    if on_history_long_press else show_hint)

    def refresh(control):
        if control.parent is not None:
            control.update()

    def hint(message):
        return ft.Text(message, size=12, color="#B9CBD0")

    def new_list():
        return ft.ListView(expand=True, scroll=ft.ScrollMode.ALWAYS, spacing=8,
                           padding=ft.Padding(0,0,12,2))

    history, favorites = new_list(), new_list()

    def decorate(star, selected):
        star.icon = ft.Icons.STAR_ROUNDED if selected else ft.Icons.STAR_BORDER_ROUNDED
        star.icon_color = FAVORITE if selected else MUTED
        star.tooltip = "Quitar de favoritos" if selected else "Añadir a favoritos"

    def change_favorite(key, item):
        if item.get("favorite") is True:
            item.pop("favorite", None)
        else:
            item["favorite"] = True
        save()
        star = history_stars.get(key)
        if star is not None:
            decorate(star, item.get("favorite") is True)
            refresh(star)
        rebuild_favorites()
        refresh(favorites)

    def make_cards(entries, remember_stars=False):
        details = []

        def toggle(current):
            for detail in details:
                new = detail is current and not detail.visible
                if detail.visible != new:
                    detail.visible = new
                    refresh(detail)

        cards = []
        for key, item in entries:
            title = item.get("title", "Sin título").replace("_", " ")
            label = "EPUB" if item.get("format") == "epub" else "PDF"
            detail = ft.Column(controls=[
                ft.Text(title, size=13, weight=ft.FontWeight.W_500),
                *stats_rows(Reading(item)),
            ], tight=True, spacing=3)
            details_box = ft.Container(content=detail,padding=ft.Padding(0,0,10,8),visible=False)
            details.append(details_box)
            heading = ft.GestureDetector(
                expand=True,
                on_tap=lambda _, panel=details_box: toggle(panel),
                on_double_tap=lambda _, book_key=key: open_book(book_key),
                on_long_press=(lambda _, book_key=key: on_history_long_press(book_key))
                    if remember_stars and on_history_long_press else None,
                content=ft.Row(spacing=8, controls=[
                    ft.Text(title, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
                            weight=ft.FontWeight.W_500),
                    ft.Text(label, color="#9EC9CC", size=11),
                ]),
            )
            star = ft.IconButton(icon_size=22,
                on_click=lambda _, book_key=key, book=item: change_favorite(book_key, book))
            decorate(star, item.get("favorite") is True)
            if remember_stars:
                history_stars[key] = star
            cards.append(ft.Container(
                padding=ft.Padding(12,1,2,1), bgcolor="#26323C", border_radius=8,
                content=ft.Column(spacing=0,controls=[
                    ft.Row(controls=[heading,star],spacing=4),
                    details_box,
                ]),
            ))
        return cards

    def rebuild_favorites():
        entries = [(key,item) for key,item in items if item.get("favorite") is True]
        favorites.controls = ([hint(show_hint), *make_cards(entries)] if entries else
                            [hint("Toca la estrella junto a un libro para guardarlo aquí.")])

    # Each list owns its own detail widgets. The independent star never opens the book.
    entries = [(key,item) for key,item in items if item.get("hidden_from_history") is not True]
    history.controls = ([hint(history_hint), *make_cards(entries, remember_stars=True)] if entries else
                       [hint("Todavía no hay libros en el historial.")])
    rebuild_favorites()
    content = ft.Column(spacing=8, controls=[
        ft.TabBar(scrollable=False,tabs=[ft.Tab(label="Historial"),ft.Tab(label="Favoritos")]),
        ft.TabBarView(expand=True,controls=[history,favorites]),
    ])
    return ft.Container(expand=True,padding=12,bgcolor="#1A242E",border_radius=12,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Tabs(length=2,selected_index=selected_index,content=content,on_change=on_tab_change))
