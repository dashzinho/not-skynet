"""The window in front as a picture, and clicks at a point of that picture: for windows that do not tell what is in
them (games, drawing programs, some old or home-made apps). Not a tool itself: elements.py hands `look`, `do ... --look`
and the steps click, double, right, drag and scroll to it.

15 Dec 2026: the screen pilot gave every such window back to the conversation. A picture is the fallback of a list.
A click at a point says nothing of what it presses, so:
- each one carries the name of what it is meant for, and that name is judged as the name of a press is (the guard
  before it runs, engine/guard/screenrisk.py; and here again), with more words than a list needs: "trash icon", "OK"
- what the window does tell of the thing at that point is judged too, and a password field is never clicked
- the point is of the last picture, of this very window, at the same place and size, less than 45 seconds old, and
  what stood at that point then still stands there: else nothing is clicked
- another window lying over the point: nothing is clicked
16 Dec 2026: the picture was the piece of the screen where the window is, so whatever lay over it was in it: a
notification, a chat, a private window. Where another window lies over this one the picture is now grey (shot()), in
the picture that is handed out and in the one a click is checked against; the window's own menus and dialogs stay.
A picture is of one window only, never of a private one; the file is removed by whoever asked for it, and within the
hour by screen.py's sweep. What is kept to compare with is a grid of brightness (4 x 4 pixels a number), no picture."""
import base64
import json
import os
import tempfile
import time

import notskynet_paths as P

MAX_W, MAX_H, CELL, FRESH = 1280, 800, 4, 45
FILE = P.data("screen-look.json")


def luma(im):
    from PIL import Image
    g = im.convert("L")
    return g.resize((max(1, g.width // CELL), max(1, g.height // CELL)), Image.BOX)


GREY = (118, 118, 118)


def blank(im, rect, boxes):
    """The picture with every place another window lies over painted grey. boxes: real pixels of the screen."""
    if not boxes:
        return im
    from PIL import ImageDraw
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    for l, t, r, b in boxes:
        d.rectangle((l - rect[0], t - rect[1], r - rect[0] - 1, b - rect[1] - 1), fill=GREY)
    return im


def shot(w, hwnd):
    """(the picture of this window with nothing of another window in it, its place, how many places were greyed)."""
    im, rect = w.picture(hwnd)
    above = getattr(w, "above", None)
    try:
        boxes = above(hwnd, rect) if above else []
    except Exception:
        boxes = []
    return blank(im, rect, boxes), rect, len(boxes)


def take(w, hwnd, near=None):
    """The picture of this window: its line for the planner. Raises when Windows gives none. near: a point of the last
    picture: the quarter of the window around it, from the screen's own pixels, not a picture made larger."""
    im, rect, grey = shot(w, hwnd)
    if max(hi for _, hi in im.convert("RGB").getextrema()) < 8 and hasattr(w, "wake"):
        import awake                                     # (all black: the display has gone dark. Woken, and taken once more)
        awake.again(w.sleep)
        im, rect, grey = shot(w, hwnd)
    m, _ = last(hwnd) if near else (None, "")
    part = None
    if m and list(rect) == m["rect"]:
        cw, ch, x, y = im.width // 2, im.height // 2, (m.get("ox", 0) + near[0] * m["scale"]), (m.get("oy", 0) + near[1] * m["scale"])
        part = (int(max(0, min(im.width - cw, x - cw / 2))), int(max(0, min(im.height - ch, y - ch / 2))))
        im = im.crop((*part, part[0] + cw, part[1] + ch))
        if im.width < 900:
            from PIL import Image
            im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
            cw = cw or 1
    full = cw if part else im.width
    im = im.convert("RGB")
    im.thumbnail((MAX_W, MAX_H))
    if max(hi for _, hi in im.getextrema()) < 8:
        raise RuntimeError("the picture came out all black")
    import screen
    screen.sweep()
    path = os.path.join(tempfile.gettempdir(), f"assistant-screen-{int(time.time() * 1000)}.jpg")
    im.save(path, quality=82)
    g = luma(im)
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump({"hwnd": int(hwnd), "rect": list(rect), "scale": full / im.width, "ox": part[0] if part else 0, "oy": part[1] if part else 0, "w": im.width, "h": im.height, "at": time.time(),
                   "gw": g.width, "gh": g.height, "grid": base64.b64encode(g.tobytes()).decode()}, f)
    return f"picture: {path} {im.width}x{im.height}" + ("\nThe grey in it is where another window lies over this one: nothing of that window is shown." if grey else "")


def last(hwnd, now=None):
    """(the last picture's record, '') or (None, why)."""
    try:
        with open(FILE, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        return None, "there is no picture of this window yet: look first"
    if m.get("hwnd") != int(hwnd):
        return None, "the last picture is of another window: look again"
    if not 0 <= (now or time.time()) - m["at"] <= FRESH:
        return None, "the last picture is too old: look again"
    return m, ""


def moved(a, b):
    """How much of two small grids differs, 0 to 1."""
    x, y = a.tobytes(), b.tobytes()
    return 1.0 if len(x) != len(y) else sum(abs(p - q) > 24 for p, q in zip(x, y)) / max(1, len(x))


def point(w, hwnd, m, x, y, same=True):
    """((screen x, screen y), '') or (None, why): where that point of the picture is now, if it is still what it was."""
    from PIL import Image
    if not (0 <= x < m["w"] and 0 <= y < m["h"]):
        return None, f"{x},{y} is outside the picture ({m['w']}x{m['h']})"
    im, rect, _ = shot(w, hwnd)
    if list(rect) != m["rect"]:
        return None, "the window was moved or resized since the picture: look again"
    if same:
        ox, oy = m.get("ox", 0), m.get("oy", 0)
        im = im.convert("RGB").crop((ox, oy, ox + int(round(m["w"] * m["scale"])), oy + int(round(m["h"] * m["scale"])))).resize((m["w"], m["h"]))
        old = Image.frombytes("L", (m["gw"], m["gh"]), base64.b64decode(m["grid"]))
        cx, cy = x // CELL, y // CELL
        box = (max(0, cx - 4), max(0, cy - 3), min(m["gw"], cx + 5), min(m["gh"], cy + 4))
        if moved(old.crop(box), luma(im).crop(box)) > 0.5:
            return None, "what stood at that point has changed since the picture: look again"
    sx, sy = int(round(rect[0] + m.get("ox", 0) + x * m["scale"])), int(round(rect[1] + m.get("oy", 0) + y * m["scale"]))
    if w.window_at(sx, sy) != int(hwnd):
        return None, "another window lies over that point"
    return (sx, sy), ""


def under(items, sx, sy):
    """The smallest thing the window tells of at that point of the screen, or None."""
    hit = [it for it in items if it["rect"][0] <= sx < it["rect"][2] and it["rect"][1] <= sy < it["rect"][3]]
    return min(hit, key=lambda it: (it["rect"][2] - it["rect"][0]) * (it["rect"][3] - it["rect"][1])) if hit else None


def gist(w, hwnd):
    """The window as coarse numbers, six pixels each: to tell that it has stopped changing, or that nothing changed.
    (Coarser than that, a button whose word went from Play to Stop looked the same.)"""
    try:
        im, rect = w.picture(hwnd)
        im = im.convert("L")
        from PIL import Image
        return rect, im.resize((max(1, im.width // 6), max(1, im.height // 6)), Image.BOX).tobytes()
    except Exception:
        return None


def alike(a, b):
    return bool(a and b and a[0] == b[0] and (a[1] == b[1] or sum(abs(p - q) > 8 for p, q in zip(a[1], b[1])) <= 4))          # (four: a text cursor)
