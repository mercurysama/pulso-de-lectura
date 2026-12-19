"""Preferencias visuales locales y validación de archivos antiguos/dañados."""
import json
from pathlib import Path

THEMES = {
    "Oscuro": ("#101820", "#EDF4F6"),
    "Claro": ("#F3F2EE", "#202328"),
    "Noche cálida": ("#201815", "#F0D3AB"),
    "Cian": ("#0E373D", "#D7FCFA"),
    "Azul": ("#132442", "#DCEAFF"),
}
FONTS = {
    "Monoespaciada": ("GuiaMono", .62),
    "Sans serif": ("GuiaSans", .76),
    "Serif": ("GuiaSerif", .76),
}
MARKERS = {"Rojo":"#FF5353", "Cian":"#49E5E5", "Azul":"#75A9FF", "Ámbar":"#FFBF57"}
GUIDE_POINTS = {"Uno": 1, "Dos": 2}
ORIENTATIONS = ("Vertical", "Horizontal")
TEXT_ALIGNMENTS = ("Izquierda", "Centrado", "Derecha")
POMODORO_SOUNDS = ("Sin sonido", "Activado")
DEFAULTS = dict(snap=True,marker="Rojo",guide_points="Uno",margin=32,opacity=90,theme="Oscuro",
                font="Monoespaciada",text_align="Centrado",font_size=17,padding=20,reopen_last=True,
                locked_reading=False,orientation="Vertical",exit_summary=False,pomodoro=False,focus_minutes=25,break_minutes=5,
                focus_blocks=4,long_break_minutes=15,pomodoro_sound="Sin sonido")

def validate(raw):
    result = dict(DEFAULTS)
    if not isinstance(raw,dict):
        return result
    for key, allowed in {"snap":(True,False), "reopen_last":(True,False), "marker":MARKERS, "guide_points":GUIDE_POINTS, "theme":THEMES, "font":FONTS, "text_align":TEXT_ALIGNMENTS,
                         "opacity":(90,95,100),"margin":range(24,73),
                         "font_size":range(12,33),"padding":range(8,37),"pomodoro":(True,False),"locked_reading":(True,False),
                         "focus_minutes":range(1,61),"break_minutes":range(1,31),
                         "focus_blocks":range(2,9),"long_break_minutes":range(1,61),
                         "pomodoro_sound":POMODORO_SOUNDS,"orientation":ORIENTATIONS,"exit_summary":(True,False)}.items():
        value = raw.get(key)
        if type(value) is type(result[key]) and value in allowed:
            result[key] = value
    if raw.get("pomodoro_sound") in ("Suave", "Doble"):
        result["pomodoro_sound"] = "Activado"
    return result

class Preferences:
    def __init__(self, directory=None):
        self.path = Path(directory) / "reader-settings.json" if directory else None
        self.values = dict(DEFAULTS)
        if self.path:
            try:
                self.values = validate(json.loads(self.path.read_text(encoding="utf-8")))
            except (OSError,ValueError):
                pass

    def save(self, state):
        self.values = validate(state)
        if not self.path:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.values, ensure_ascii=False),encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            # A read-only or full storage must not break an active reading session.
            pass
