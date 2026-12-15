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


def paginate(text, width, height, margin=MARGIN):
    cols = max(8, math.floor((width - 2 * X_PAD) / CELL))
    rows = max(1, math.floor((height - TOP - FINGER - GAP - margin) / ROW))
    lines = []
    for paragraph in text.split("\n\n"):
        if lines:
            # Separación discreta: no agregar un renglón vacío al autoenfoque.
            paragraph = "  " + paragraph
        lines += textwrap.wrap(paragraph, cols)
    return [lines[i:i + rows] for i in range(0, len(lines), rows)] or [[]]


def next_page(index, count, local_x, width):
    return min(count - 1, max(0, index + (1 if local_x >= width / 2 else -1)))


def aperture(finger_y, line_count, snap):
    if not line_count:
        return TOP, TOP
    maximum = TOP + (line_count - 1) * ROW
    start = min(maximum, max(TOP, finger_y - FINGER - ROW))
    if snap:
        start = TOP + int((start - TOP) // ROW) * ROW
    return start, start + ROW


def last_line_finger_y(line_count):
    return TOP + line_count * ROW + FINGER

def in_control_margin(finger_y, height, margin=MARGIN):
    return finger_y is not None and finger_y >= height - margin
