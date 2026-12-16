"""Geometría y navegación independientes de Flet."""
import math
import textwrap

FONT, ROW, X_PAD, TOP, FINGER = 17, 32, 20, 28, 20
MARGIN, MIN_MARGIN, MAX_MARGIN, GAP = 32, 24, 72, 8
BOTTOM = MARGIN + FINGER + GAP
# Anchura de celda de DejaVu Sans Mono; un poco de margen adicional.
CELL = FONT * 0.62
SAMPLE = """La madrugada encontró el sendero cubierto de niebla. Inés levantó la lámpara y escuchó tres notas entre los árboles. No corría viento, pero una rama temblaba como si alguien acabara de pasar.

En la orilla del camino había una piedra gris. La niña la guardó en el bolsillo y siguió hacia el claro. Un pájaro cruzó la luz y desapareció detrás del árbol más antiguo.

A la vuelta del sendero, el bosque quedó en silencio. Allí había una huella que no se parecía a ninguna otra. Inés se agachó y descubrió que bajo la tierra brillaba una semilla pequeña.

Volvió entonces la luz. Las hojas dibujaban figuras sobre el agua, y cada figura duraba apenas un instante. Inés las miró sin moverse hasta que el sol asomó por el cerro.

Al regresar a casa, la piedra seguía en su bolsillo. La dejó junto a la ventana y abrió el cuaderno. Escribió el nombre del sendero, la fecha y una sola palabra: mañana."""


def paginate(text, width, height, margin=MARGIN, *, font_size=FONT, padding=X_PAD, row_height=ROW, cell_factor=.62):
    cols = max(8, math.floor((width - 2 * padding) / (font_size * cell_factor)))
    rows = max(1, math.floor((height - TOP - FINGER - GAP - margin) / row_height))
    lines = []
    for paragraph in text.split("\n\n"):
        if lines:
            # Separación discreta: no agregar un renglón vacío al autoenfoque.
            paragraph = "  " + paragraph
        lines += textwrap.wrap(paragraph, cols)
    return [lines[i:i + rows] for i in range(0, len(lines), rows)] or [[]]


def next_page(index, count, local_x, width):
    return min(count - 1, max(0, index + (1 if local_x >= width / 2 else -1)))


def focus_clearance(row_height):
    return max(8, min(FINGER, row_height - 12))


def aperture(finger_y, line_count, snap, row_height=ROW, *, clearance=None):
    if not line_count:
        return TOP, TOP
    maximum = TOP + (line_count - 1) * row_height
    if clearance is None:
        clearance = focus_clearance(row_height) if snap else FINGER
    start = min(maximum, max(TOP, finger_y - clearance - row_height))
    if snap:
        start = TOP + int((start - TOP) // row_height) * row_height
    return start, start + row_height


def last_line_finger_y(line_count, row_height=ROW, snap=True):
    return TOP + line_count * row_height + (focus_clearance(row_height) if snap else FINGER)

def in_back_gesture_edge(x, width, edge=32):
    return width > 2 * edge and (x < edge or x >= width - edge)


def in_control_margin(finger_y, height, margin=MARGIN):
    return finger_y is not None and finger_y >= height - margin


def text_units(line):
    """Non-space offsets survive wraps and paragraph indentation."""
    return sum(not char.isspace() for char in line)


def line_anchor(pages, page_index, row_index):
    return (sum(text_units(line) for page in pages[:page_index] for line in page)
            + sum(text_units(line) for line in pages[page_index][:row_index])) if pages else 0


def resolve_anchor(pages, anchor):
    for page_index,page in enumerate(pages):
        for row_index,line in enumerate(page):
            length = text_units(line)
            if anchor < length:
                return page_index,row_index
            anchor -= length
    return len(pages)-1,max(0,len(pages[-1])-1)
