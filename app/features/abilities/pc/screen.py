"""Eyes and hands for Assistant.
  screen.py shot [primary|second|all|active|stage]  -> saves a screenshot, prints its path and size (then Read the PNG to see it)
                                            (active: the screen the window they are working in is on; yours, when it
                                            is in front and an app is docked on it; stage: the one
                                            your own page is on; a private window docked there is grey)
  screen.py zoom X Y W H                 -> a sharp close-up of that part of the last screenshot (its coordinates)
  screen.py click X Y [double|right]     -> clicks there
  screen.py move X Y | scroll N          -> moves the mouse / scrolls N notches, 10 at most (negative = down), where the
                                            mouse is; in an app by its name: elements.py do "scroll down 3" --window "APP"
  screen.py type "text"                  -> types text into the focused app (typetext.py is the way to write for them;
                                            never a password field or a private window, here as there)
  screen.py key ctrl+s                   -> presses a key or combination
  screen.py windows                      -> lists visible windows (title)
  screen.py changed [--since ID]         -> one line: unchanged | caret only | changed: N regions, the largest WxH at X,Y
                                            (against the last capture, or the one with that id; text, never a picture)
  screen.py wait-change [--max 1.5]      -> the same line as soon as the screen has changed, or after that many seconds

X and Y are always coordinates in the last screenshot or close-up, as you see them: they are turned into screen
coordinates here (a screenshot is smaller than the screen, and the second screen is offset).

Before a click a small ring shows for a third of a second where it will land ("clickMarker": false in the settings
turns it off). Every click, key, scroll and typed text first looks whether the mouse and the keyboard are still his
(hands.py): when they took them back it does nothing, prints "stopped: ..." and ends with the code 3.

A screenshot stays in the conversation for the rest of the session and is read again with every later step, so it
is kept small (1280 wide, about 1,200 tokens); zoom in for small text instead of taking a bigger one."""
import ctypes, json, os, re, sys, tempfile, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

MAX_W, MAX_H = 1280, 800
LAST = P.data("screen-shot.json")     # how the last image maps onto the screen


def real_pixels(fn):
    """Run fn as a per-monitor-aware thread: Pillow grabs real pixels, and on a screen scaled above 100% Windows would
    otherwise answer in scaled ones, so the wrong part of the picture would be cut out."""
    u, old = ctypes.windll.user32, None
    try:
        u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        old = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-3))
    except Exception:
        pass
    try:
        return fn()
    finally:
        if old:
            try:
                u.SetThreadDpiAwarenessContext(ctypes.c_void_p(old))
            except Exception:
                pass


def virtual_origin():
    """Top-left of the whole desktop in screen coordinates (negative when a screen is left of the main one)."""
    try:
        import ctypes
        m = ctypes.windll.user32.GetSystemMetrics
        return m(76), m(77)
    except Exception:
        return 0, 0


def to_screen(x, y, meta):
    """A point in the last image -> a point on the screen."""
    if not meta:
        return int(x), int(y)
    return int(round(meta["ox"] + x * meta["scale"])), int(round(meta["oy"] + y * meta["scale"]))


def save(im, meta):
    p = os.path.join(tempfile.gettempdir(), f"assistant-screen-{int(time.time() * 1000)}.png")
    sweep()
    im.save(p)
    os.makedirs(P.STATE, exist_ok=True)
    with open(LAST, "w", encoding="utf-8") as f:
        json.dump(meta, f)
    return p


def sweep(keep=3600):
    """Pictures of the screen are private and are only good for an hour (last()): older ones go (24 Nov 2026: 59 of
    them, 30 MB, had gathered in the temp folder since the first day)."""
    import glob
    for f in glob.glob(os.path.join(tempfile.gettempdir(), "assistant-screen-*.*g")):
        try:
            if time.time() - os.path.getmtime(f) > keep:
                os.remove(f)
        except OSError:
            pass


def last():
    try:
        with open(LAST, encoding="utf-8") as f:
            m = json.load(f)
        return m if time.time() - m.get("at", 0) < 3600 else None
    except Exception:
        return None


def monitor_of(h):
    """(left, top, right, bottom) of the screen a window is on, or None."""
    from ctypes import wintypes as W
    u = ctypes.windll.user32

    class MI(ctypes.Structure):
        _fields_ = [("cbSize", W.DWORD), ("rcMonitor", W.RECT), ("rcWork", W.RECT), ("dwFlags", W.DWORD)]
    u.MonitorFromWindow.restype = ctypes.c_void_p
    mon = u.MonitorFromWindow(W.HWND(h), 2)                 # 2: the nearest screen
    mi = MI(); mi.cbSize = ctypes.sizeof(MI)
    if not mon or not u.GetMonitorInfoW(ctypes.c_void_p(mon), ctypes.byref(mi)):
        return None
    r = mi.rcMonitor
    return (r.left, r.top, r.right, r.bottom) if r.right > r.left and r.bottom > r.top else None


def main_screen():
    m = ctypes.windll.user32.GetSystemMetrics
    return 0, 0, m(0), m(1)


def stage_screen():
    """The screen his own page is on, whichever that is; None when it is not shown."""
    u = ctypes.windll.user32
    h = u.FindWindowW(None, pointing().STAGE)
    return monitor_of(h) if h and u.IsWindowVisible(h) else None


def active_screen():
    """(left, top, right, bottom) of the screen the foreground window is on, or None for the main one: when nothing is
    in front, or what is in front is Assistant's own (his stage, orb or pop-ups are not what the person is looking at).
    His stage with an app docked on it is: that app is there (25 Dec 2026: the picture was of the other screen)."""
    try:
        import ctypes, psutil
        from ctypes import wintypes as W
        u = ctypes.windll.user32
        h = u.GetForegroundWindow()
        if not h:
            return None
        pid = W.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        try:
            cmd = " ".join(psutil.Process(pid.value).cmdline()).lower().replace("\\", "/")
        except Exception:
            cmd = ""
        if any(x in cmd for x in ("stage.pyw", "orb.pyw", "popup.pyw", "--app=http://127.0.0.1")):      # (the last: his own windows)
            T = pointing()
            if T.title_of(W.HWND(h)) != T.STAGE or not T.docked():
                return None
        return monitor_of(h)
    except Exception:
        return None


def pointing():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import pointed                                       # (which windows are private, and what is docked)
    return pointed


def private_docked():
    """Where a private window is docked, in real pixels."""
    out = []
    try:
        from ctypes import wintypes as W
        T = pointing()
        for d in T.docked():
            h, r = W.HWND(d["hwnd"]), W.RECT()
            if T.is_private(T.proc_of(h), T.title_of(h)) and T.u32.GetWindowRect(h, ctypes.byref(r)):
                out.append((r.left, r.top, r.right, r.bottom))
    except Exception:
        pass
    return out


def desktop():
    """(picture, left, top): the whole desktop as it is now, in real pixels. A private window docked on his screen is
    painted over here, so that no picture, close-up or comparison has it (25 Dec 2026: only `active` hid it)."""
    from PIL import ImageGrab
    (x, y), hide = real_pixels(lambda: (virtual_origin(), private_docked()))
    im = ImageGrab.grab(all_screens=True)                        # its pixels start at the desktop's top-left
    if hide:
        import look
        im = look.blank(im, (x, y), hide)
    return im, x, y


def shot(which):
    box = real_pixels({"primary": main_screen, "active": lambda: active_screen() or main_screen(), "stage": stage_screen}.get(which, lambda: None))
    if which == "stage" and not box:
        print("Your own screen is not open, so there is no picture of it.")
        return 1
    im, ox, oy = desktop()
    if box:
        im, ox, oy = im.crop((box[0] - ox, box[1] - oy, box[2] - ox, box[3] - oy)), box[0], box[1]
    elif which == "second" and im.width > 2000:
        w = im.width // 2
        x0 = 0 if ox < 0 else im.width - w               # the half that is not the main screen
        im = im.crop((x0, 0, x0 + w, im.height)); ox += x0
    full, whole = im.size, im.copy()
    note = black_note(im)
    im.thumbnail((MAX_W, MAX_H))
    meta = {"at": time.time(), "ox": ox, "oy": oy, "scale": full[0] / im.width, "w": im.width, "h": im.height}
    p = save(im, meta)
    try:                                                 # (what `changed` compares the screen with later)
        gid = f"; id {keep_grid(whole, (ox, oy, ox + full[0], oy + full[1]), meta)} for `changed`"
    except Exception:
        gid = ""
    print(f"{p} ({im.width}x{im.height} of a {full[0]}x{full[1]} screen; click and zoom take this image's coordinates{gid})" + note)


def locked():
    """True while Windows shows its lock screen (the foreground window is LockApp's)."""
    try:
        import ctypes, psutil
        from ctypes import wintypes as W
        u = ctypes.windll.user32
        pid = W.DWORD()
        u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
        return bool(pid.value) and psutil.Process(pid.value).name().lower() == "lockapp.exe"
    except Exception:
        return False


def black_note(im):
    """Say why a picture shows nothing (the PC is locked; a screen Windows gives no picture of) rather than hand over a
    lock screen or a black image to be read as 'nothing there'."""
    if locked():
        return (". NOTE: the PC is locked, so this is the lock screen (other screens black), not his desktop. Apps still "
                "work: use their CLIs, and their `shot` (it captures the window itself, even now).")
    halves = [(0, im.width)] if im.width < 1000 or im.width / max(1, im.height) < 2.5 else [(0, im.width // 2), (im.width // 2, im.width)]
    black = [i for i, (a, b) in enumerate(halves) if max(hi for _, hi in _bands(im.crop((a, 0, b, im.height)).getextrema())) < 8]
    if not black:
        return ""
    where = "this screen" if len(halves) == 1 else ("both screens" if len(black) == 2 else ("the left screen" if black[0] == 0 else "the right screen"))
    return (f". NOTE: {where} came out all black: Windows gave no picture of it (it may be off, asleep or protected "
            "content), which does not mean it is empty. For an app there use its CLI's `shot` (it captures the window itself).")


def _bands(ext):
    return ext if isinstance(ext[0], tuple) else (ext,)


def zoom(x, y, w, h):
    m = last()
    if not m:
        print("No recent screenshot: take one with screen.py shot first."); return
    x0, y0 = to_screen(x, y, m)
    x1, y1 = to_screen(x + w, y + h, m)
    im = grab_box((x0, y0, x1, y1))
    full = im.size
    im.thumbnail((MAX_W, MAX_H))
    p = save(im, {"at": time.time(), "ox": x0, "oy": y0, "scale": full[0] / max(1, im.width), "w": im.width, "h": im.height})
    print(f"{p} ({im.width}x{im.height} close-up; click and zoom now take this image's coordinates)")


# ---------------- has the screen changed? (told in a line, never shown) ----------------
# 15 Dec 2026: to learn whether a click had done anything he took another picture and read it: about 1,200 tokens
# that stay in the session, to learn "nothing happened". `changed` compares the screen with the last capture and
# says so in one line. What is kept of a capture is a coarse grid of brightness (one number for every 4 x 4
# pixels: no colour, and ordinary text cannot be read from it), for ten minutes, the last three.
CELL, THRESH, BLOCK = 4, 12, 4          # pixels a cell stands for; how far its brightness must move; cells a block is wide
CARET = (12, 24)                        # a change no larger than this (pixels) is the cursor of a text field blinking
GRIDS, GRID_FOR = 3, 600


def luma(im, cell=CELL):
    """The picture as a grid of brightness, one value for every cell x cell pixels."""
    from PIL import Image
    g = im.convert("L")
    return g.resize((max(1, g.width // cell), max(1, g.height // cell)), Image.BOX)


def regions(a, b, thresh=THRESH, block=BLOCK):
    """Where two grids of the same size differ: [(x0, y0, x1, y1)] in cells, the largest first. Cells that changed
    and lie in neighbouring blocks are one region."""
    from PIL import Image, ImageChops
    if a.size != b.size:
        return [(0, 0, a.width, a.height)]
    mask = ImageChops.difference(a, b).point(lambda v: 255 if v >= thresh else 0)
    if not mask.getbbox():
        return []
    bw, bh = -(-mask.width // block), -(-mask.height // block)
    coarse = mask.resize((bw, bh), Image.BOX).tobytes()
    todo = {i for i, v in enumerate(coarse) if v}
    out = []
    while todo:
        start = todo.pop()
        stack, xs, ys = [start], [start % bw], [start // bw]
        while stack:
            i = stack.pop()
            x, y = i % bw, i // bw
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    j = (y + dy) * bw + (x + dx)
                    if 0 <= x + dx < bw and 0 <= y + dy < bh and j in todo:
                        todo.discard(j); stack.append(j); xs.append(x + dx); ys.append(y + dy)
        box = (min(xs) * block, min(ys) * block, min(mask.width, (max(xs) + 1) * block), min(mask.height, (max(ys) + 1) * block))
        fine = mask.crop(box).getbbox()                       # the cells themselves, inside those blocks
        if fine:
            out.append((box[0] + fine[0], box[1] + fine[1], box[0] + fine[2], box[1] + fine[3]))
    return sorted(out, key=lambda r: -(r[2] - r[0]) * (r[3] - r[1]))


def caret_only(found, cell=CELL):
    """One small change and nothing else: a text cursor blinking."""
    return len(found) == 1 and (found[0][2] - found[0][0]) * cell <= CARET[0] and (found[0][3] - found[0][1]) * cell <= CARET[1]


def verdict(found, cell=CELL, place=None):
    """The one line. place(x, y, w, h) in screen pixels -> how the largest rectangle is said (the coordinates of the
    last screenshot, when there is one of the same screen)."""
    if not found:
        return "unchanged"
    if caret_only(found, cell):
        return "caret only"
    x0, y0, x1, y1 = (v * cell for v in found[0])
    where = place(x0, y0, x1 - x0, y1 - y0) if place else f"{x1 - x0}x{y1 - y0} at {x0},{y0}"
    return f"changed: {len(found)} region{'' if len(found) == 1 else 's'}, the largest {where}"


def _grid_file(gid):
    return os.path.join(os.path.dirname(P.data("screen-grid.json")), f"screen-grid-{gid}.bin")      # (beside the note of the last one)


def keep_grid(im_full, box, shot_meta=None):
    """Keeps the grid of a capture and returns its id. box: (left, top, right, bottom) of it on the screen."""
    import glob
    g = luma(im_full)
    gid = format(int(time.time() * 1000) % (36 ** 5), "x")
    os.makedirs(os.path.dirname(_grid_file(gid)), exist_ok=True)
    with open(_grid_file(gid), "wb") as f:
        f.write(g.tobytes())
    with open(P.data("screen-grid.json"), "w", encoding="utf-8") as f:
        json.dump({"id": gid, "at": time.time(), "box": list(box), "w": g.width, "h": g.height, "shot": shot_meta}, f)
    with open(_grid_file(gid) + ".json", "w", encoding="utf-8") as f:
        json.dump({"id": gid, "at": time.time(), "box": list(box), "w": g.width, "h": g.height, "shot": shot_meta}, f)
    old = sorted(glob.glob(_grid_file("*")), key=os.path.getmtime)
    for f in old[:-GRIDS] + [f for f in old if time.time() - os.path.getmtime(f) > GRID_FOR]:
        for x in (f, f + ".json"):
            try:
                os.remove(x)
            except OSError:
                pass
    return gid


def load_grid(gid=None):
    """(meta, grid image) of the capture with that id, or of the last one; (None, None) when it is gone or too old."""
    from PIL import Image
    try:
        if gid and not re.fullmatch(r"[0-9a-z]{1,12}", str(gid)):
            return None, None                                 # (an id is a few letters and figures, never a path)
        with open(_grid_file(gid) + ".json" if gid else P.data("screen-grid.json"), encoding="utf-8") as f:
            m = json.load(f)
        if time.time() - m.get("at", 0) > GRID_FOR or not re.fullmatch(r"[0-9a-z]{1,12}", str(m.get("id", ""))):
            return None, None
        with open(_grid_file(m["id"]), "rb") as f:
            return m, Image.frombytes("L", (m["w"], m["h"]), f.read())
    except Exception:
        return None, None


def grab_box(box):
    """A part of the desktop as it is now."""
    im, vx, vy = desktop()
    return im.crop((box[0] - vx, box[1] - vy, box[2] - vx, box[3] - vy))


def _place(m):
    """How a rectangle of the capture is said: in the coordinates of the screenshot it was taken with, while that is
    still the last one (click takes those); else in screen pixels, said as such."""
    shot_, now = m.get("shot"), last()
    if shot_ and now and all(now.get(k) == shot_.get(k) for k in ("at", "ox", "oy", "scale")):
        s = shot_["scale"]
        return lambda x, y, w, h: f"{int(w / s)}x{int(h / s)} at {int(x / s)},{int(y / s)} (the last screenshot's coordinates)"
    return lambda x, y, w, h: f"{w}x{h} at {m['box'][0] + x},{m['box'][1] + y} (screen pixels)"


def changed(a, wait=False):
    """`changed [--since ID]`: one line. `wait-change [--max 1.5]`: the same, as soon as something but a text cursor
    has changed, or after that many seconds."""
    since = a[a.index("--since") + 1] if "--since" in a and a.index("--since") + 1 < len(a) else None
    try:
        most = min(5.0, max(0.1, float(a[a.index("--max") + 1]))) if "--max" in a else 1.5
    except (ValueError, IndexError):
        most = 1.5
    m, base = load_grid(since)
    if base is None:
        box = real_pixels(main_screen)
        gid = keep_grid(grab_box(box), box)
        print(("No capture with that id is kept any more" if since else "No earlier capture to compare with") + f": the screen as it is now is kept (id {gid}).")
        return 0
    t0 = time.time()
    while True:
        im = grab_box(m["box"])
        found = regions(base, luma(im))
        if not wait or (found and not caret_only(found)) or time.time() - t0 >= most:
            break
        time.sleep(0.15)
    line = verdict(found, place=_place(m))
    gid = keep_grid(im, m["box"], m.get("shot"))
    print(line + (f" after {time.time() - t0:.1f} s" if wait else "") + f" (id {gid})")
    return 0


def main(a):
    if not a:
        print(__doc__); return
    cmd = a[0]
    if cmd == "shot":
        if os.environ.get("NOTSKYNET_UNATTENDED") != "1":       # (a display gone dark gives a black picture: awake.py)
            try:
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                import awake
                awake.ensure()
            except Exception:
                pass
        return shot(a[1] if len(a) > 1 else "primary")
    if cmd == "zoom":
        return zoom(*[int(float(v)) for v in a[1:5]])
    if cmd in ("changed", "wait-change"):
        return changed(a[1:], wait=cmd == "wait-change")
    if cmd == "windows":
        import subprocess
        print(subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Process | Where-Object MainWindowTitle | Select-Object -ExpandProperty MainWindowTitle"], capture_output=True, text=True).stdout)
        return
    # (15 Dec 2026: a run nobody attends could click and type here though typetext.py refused it: the same door)
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1" and cmd in ("click", "move", "type", "key", "scroll"):
        print("Not from a run that nobody attends.")
        return 1
    if cmd not in ("click", "move", "type", "key", "scroll"):
        print(__doc__); return
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import hands
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.05
    began = time.time()

    def clocked(kind, ok=True):
        # (15 Dec 2026: when each click and typed text began and ended, as numbers only: steplog.py)
        try:
            import steplog
            steplog.note("click" if kind == "click" else "type", kind, began, time.time(), ok=ok)
        except Exception:
            pass
    # 15 Dec 2026: he clicked and typed on after they had taken the mouse back, and nothing showed where a click
    # would land. Each of these first asks hands.py whether the mouse and keyboard are still his.
    try:
        if cmd == "click":
            x, y = to_screen(float(a[1]), float(a[2]), last())
            code = click_at(x, y, a[3] if len(a) > 3 else "", gui=pyautogui)
            clocked("click", code == 0)
            return code
        hands.check()
        if cmd == "move":
            x, y = to_screen(float(a[1]), float(a[2]), last())
            pyautogui.moveTo(x, y); said = "moved"
        elif cmd == "type":
            # (16 Dec 2026: this older door typed where typetext.py refuses to: a password field, a private window,
            # his own screen. The same refusals, asked of the same function.)
            import typetext
            why = typetext.refusal()[3]
            if why:
                print(f"Not typed: {why}.")
                return 2
            pyautogui.write(" ".join(a[1:]), interval=0.01); said = "typed"
        elif cmd == "key":
            pyautogui.hotkey(*a[1].split("+")); said = "pressed"
        else:
            # (25 Dec 2026: N went to Windows as it was, where one notch is 120: "scroll -5" moved nothing and said it had)
            n = max(-10, min(10, int(a[1])))
            pyautogui.scroll(120 * n)
            said = f"scrolled {'down' if n < 0 else 'up'} {abs(n)} notch{'' if abs(n) == 1 else 'es'} where the mouse is: {under_mouse()}"
    except hands.Stopped as e:
        print(e)
        return hands.CODE
    hands.done()
    if cmd in ("type", "key"):
        clocked(cmd)
    print(said)


def under_mouse():
    """The window the mouse is over, in a few words."""
    try:
        from ctypes import wintypes as W
        T, pt = pointing(), W.POINT()
        T.u32.GetCursorPos(ctypes.byref(pt))
        T.u32.WindowFromPoint.restype = T.u32.GetAncestor.restype = W.HWND
        h = W.HWND(T.u32.GetAncestor(W.HWND(T.u32.WindowFromPoint(pt)), 2))
        app, title = T.proc_of(h), T.title_of(h)
        return "your own screen" if title == T.STAGE else "a private window" if T.is_private(app, title) else f"{app} - {title[:60]}"
    except Exception:
        return "cannot tell over what"


def click_at(x, y, mode="", gui=None, say=None):
    """One real click at a point of the SCREEN (not of a picture), for `click` here and for elements.py when a thing
    has no other way to be pressed: the ring first (hands.py), nothing at all when they took the mouse back.
    Prints what it did (or `say`); returns 0, or the code of a stop."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import hands
    if gui is None:
        import pyautogui as gui
        gui.FAILSAFE = True
        gui.PAUSE = 0.05
    x, y = int(x), int(y)
    try:
        hands.click(x, y, gui.doubleClick if mode == "double" else gui.rightClick if mode == "right" else gui.click)
    except hands.Stopped as e:
        print(e)
        return hands.CODE
    print(say or f"clicked (screen {x},{y})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) or 0)
