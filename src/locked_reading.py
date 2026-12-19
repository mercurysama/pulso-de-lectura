"""One-shot handoff of explicitly selected books to the restricted Android view."""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from reader import paginate, resolve_anchor
from reader_prefs import GUIDE_POINTS, MARKERS

REQUEST = ".pulso-lock-request"
RESULT = ".pulso-lock-result"
MAX_BOOKS = 5
MAX_BYTES = 8 * 1024 * 1024


def arm(directory, books, selected, *, width, height, settings, pomodoro=None):
    keys = tuple(dict.fromkeys(selected))
    if not 1 <= len(keys) <= MAX_BOOKS or any(key not in books for key in keys):
        raise ValueError("Elige de uno a cinco libros de tu biblioteca.")
    root = Path(directory)
    token = uuid4().hex
    output = []
    for key in keys:
        item = books[key]
        pages = paginate(item["text"], width, height, row_height=settings["row"],
                         margin=settings["margin"], font_size=settings["font_size"],
                         padding=settings["padding"], cell_factor=settings["cell_factor"])
        index, line = resolve_anchor(pages, max(0, item.get("anchor", 0) or 0))
        output.append(dict(id=key, title=item["title"], pages=pages, index=index, line=line))
    payload = dict(token=token, books=output, theme=settings["theme"],
                              font_size=settings["font_size"], font=settings["font"],
                              text_align=settings["text_align"],
                              mask_opacity=settings["opacity"], marker=MARKERS[settings["marker"]],
                              guide_points=GUIDE_POINTS.get(settings.get("guide_points"), 1),
                              snap=settings["snap"], margin=settings["margin"],
                              padding=settings["padding"], row_height=settings["row"])
    if pomodoro is not None:
        payload["pomodoro"] = pomodoro
    payload = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if len(payload) > MAX_BYTES:
        raise ValueError("Los libros elegidos son muy grandes para esta prueba. Elige menos.")
    staging = None
    try:
        with NamedTemporaryFile(prefix=".pulso-arm-", dir=root, delete=False) as f:
            staging = Path(f.name)
            f.write(payload)
        staging.replace(root / REQUEST)
    finally:
        if staging is not None:
            staging.unlink(missing_ok=True)
    return token, frozenset(keys)


def accept_result(directory, session, books, *, on_pomodoro=None):
    """Apply position only to previously approved local book IDs."""
    path = Path(directory) / RESULT
    try:
        if path.stat().st_size > 4096:
            return False
        document = json.loads(path.read_text(encoding="utf-8"))
        token, keys = session
        if document["token"] != token or not isinstance(document["positions"], dict):
            return False
        changed = False
        if on_pomodoro is not None and isinstance(document.get("pomodoro"), dict):
            on_pomodoro(document["pomodoro"])
        for key, anchor in document["positions"].items():
            if key in keys and key in books and type(anchor) is int and 0 <= anchor <= len(books[key]["text"]):
                record = books[key]
                if record.get("anchor") != anchor:
                    record["anchor"] = anchor
                    changed = True
        return changed
    except (OSError, ValueError, TypeError, KeyError):
        return False
    finally:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
