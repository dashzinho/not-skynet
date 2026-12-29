"""His hands on their screen, and when he takes them off. For the tools that click and type (screen.py, typetext.py,
elements.py); not a tool itself.

15 Dec 2026: he clicked with no warning, and went on clicking and typing after the person had taken the mouse or the
keyboard back, so text meant for one window could land in the one they had just clicked into. Now:

- The click marker. Before a real mouse click a small ring shows for a third of a second where it will land, then
  the click is made. A window of its own that takes no click and no focus, gone before the click. A ring that cannot
  be shown never stops the click. Settings: "clickMarker": false turns it off.
- The mouse is theirs to take back. After each action of his own he notes where he left the mouse and the moment of
  his own last input (state/hands.json). Before the next one he looks: the mouse somewhere else, or a key or button
  pressed after his own last input (Windows counts every input, his and theirs, in one clock: an input later than his
  own was not his), means they took over. The tool then ends with "stopped: ..." and the code 3, and stays stopped
  for a few seconds, so nothing is tried again blindly; the app clears it when they speak again. No hook is
  installed for this and no key is read: only where the mouse is and when the last input was.
  Settings: "takeBack": false turns it off.
- Escape twice (app/features/presence/escstop.py) leaves a mark (state/hands.stop) that every tool here obeys at once, their
  own dictation too.

The first action of a request is never refused: they had the mouse while they spoke."""
import ctypes, json, math, os, time
from ctypes import wintypes
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("hands.json")                   # where he left the mouse and when his own last input was
STOP = P.data("hands.stop")                   # Escape was pressed twice (its time is the file's)
TOL = 4                                       # pixels the mouse may be off (a hand resting on it)
SLACK = 60                                    # ms: his own input may be counted a little after he noted the time
LIVE = 120                                    # s: longer than this after his last action, nothing is held against them
HOLD = 8                                      # s: after a stop every further action is refused, until they speak
ESC_FOR = 10                                  # s: how long an Escape-twice holds for a tool that starts just after it
MARK_MS = 350
CODE = 3                                      # the exit code of a tool that stopped for them
ASK = " Nothing more was clicked or typed. Say that you stopped and ask how to go on; do not try it again by yourself."
MOUSE = "stopped: you took the mouse back." + ASK
KEYS = "stopped: you pressed a key or a mouse button yourself." + ASK
ESC = "stopped: you pressed Escape twice." + ASK


class Stopped(Exception):
    """They took over. The text is the one line the tool prints."""


# ---------------- what Windows tells (replaced by fakes in the tests) ----------------
class _LII(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def cursor():
    try:
        pt = wintypes.POINT()
        return (pt.x, pt.y) if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)) else None
    except Exception:
        return None


def last_input():
    """The tick of the last key or mouse input of anyone, his own included."""
    try:
        li = _LII(); li.cbSize = ctypes.sizeof(_LII)
        return int(li.dwTime) if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li)) else None
    except Exception:
        return None


def tick():
    try:
        return int(ctypes.windll.kernel32.GetTickCount()) & 0xFFFFFFFF
    except Exception:
        return None


def settings():
    return P.settings() or {}


# ---------------- the rule ----------------
def taken(st, cur, li, now, tol=TOL):
    """'' or why he must stop. st: what he noted after his own last action; cur: where the mouse is; li: the tick of
    the last input; now: the time."""
    if not st:
        return ""
    if st.get("held") and 0 <= now - st["held"] < HOLD:
        return st.get("why") or MOUSE
    if "at" not in st or not 0 <= now - st["at"] <= LIVE:
        return ""
    if cur and st.get("x") is not None and (abs(cur[0] - st["x"]) > tol or abs(cur[1] - st["y"]) > tol):
        return MOUSE
    if li is not None and st.get("tick") is not None:
        later = (int(li) - int(st["tick"])) & 0xFFFFFFFF          # (the count starts again from nothing after 49 days)
        if SLACK < later < 0x80000000:
            return KEYS
    return ""


def escaped(at, now):
    # (19 Dec 2026: the file's time can be a few milliseconds ahead of the clock's; that Escape was then ignored)
    return at is not None and -2 <= now - at < ESC_FOR


def read():
    try:
        with open(FILE, encoding="utf-8") as f:
            st = json.load(f)
        return st if isinstance(st, dict) else None
    except (OSError, ValueError):
        return None


def write(st):
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        tmp = f"{FILE}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(st, f)
        os.replace(tmp, FILE)
    except OSError:
        pass


def stop_at():
    try:
        return os.path.getmtime(STOP)
    except OSError:
        return None


def on():
    return settings().get("takeBack", True) is not False


def check(his=False):
    """Before every action. Raises Stopped. his: their own words typed as they speak (the app's dictation): each is
    a fresh instruction of theirs, so only Escape stops it."""
    now = time.time()
    if escaped(stop_at(), now):
        raise Stopped(ESC)
    if his or not on():
        return
    why = taken(read(), cursor(), last_input(), now)
    if why:
        hold(why)
        raise Stopped(why)


def during(at, his=False):
    """Between two chunks of a text being typed: '' or why to stop. at: where the mouse was when the typing began."""
    if escaped(stop_at(), time.time()):
        return ESC
    if his or not on():
        return ""
    cur = cursor()
    if at and cur and (abs(cur[0] - at[0]) > TOL or abs(cur[1] - at[1]) > TOL):
        hold(MOUSE)
        return MOUSE
    return ""


def done():
    """After every action of his own: where the mouse is now and when the last input (his) was."""
    cur = cursor()
    write({"x": cur[0] if cur else None, "y": cur[1] if cur else None, "tick": tick(), "at": time.time()})


def mine():
    """An input of his own that is no step of the sequence (a volume key, a backspace of undo): the next check must
    not take it for theirs. Only the time is moved, and only while a sequence is noted."""
    st = read()
    if st and st.get("tick") is not None and not st.get("held"):
        st["tick"] = tick()
        write(st)


def hold(why):
    write({"held": time.time(), "why": why})


def reset():
    """They spoke again (the app does this with each request), or a test begins."""
    for f in (FILE, STOP):
        try:
            os.remove(f)
        except OSError:
            pass


# ---------------- the click marker ----------------
def marker_on():
    return settings().get("clickMarker", True) is not False


def ring(size=44, radius=15, width=3, rgb=(64, 196, 255)):
    """The ring's picture: size x size pixels, blue, green, red, alpha (already multiplied in), clear in the middle."""
    px, c = bytearray(size * size * 4), size // 2
    for y in range(size):
        for x in range(size):
            a = max(0.0, min(1.0, width / 2 + 0.5 - abs(math.hypot(x - c, y - c) - radius)))
            if a > 0:
                i = (y * size + x) * 4
                px[i], px[i + 1], px[i + 2], px[i + 3] = int(rgb[2] * a), int(rgb[1] * a), int(rgb[0] * a), int(255 * a)
    return bytes(px)


class _BMI(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


class _BLEND(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte), ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


def _show(x, y, ms):
    """The ring on the screen for ms milliseconds, the way the orb is drawn (app/features/screen/orb.pyw): a layered window
    that takes no click, no focus and no place in the taskbar. Libraries of its own, so that the types set here
    change nothing for anyone else in the process."""
    VP, size = ctypes.c_void_p, 44
    u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    u.CreateWindowExW.restype = VP
    u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, VP, VP, VP, VP]
    u.GetDC.restype = VP; u.GetDC.argtypes = [VP]
    u.ReleaseDC.argtypes = [VP, VP]
    u.UpdateLayeredWindow.argtypes = [VP, VP, VP, VP, VP, VP, wintypes.DWORD, VP, wintypes.DWORD]
    u.ShowWindow.argtypes = [VP, ctypes.c_int]
    u.DestroyWindow.argtypes = [VP]
    g.CreateCompatibleDC.restype = VP; g.CreateCompatibleDC.argtypes = [VP]
    g.CreateDIBSection.restype = VP; g.CreateDIBSection.argtypes = [VP, VP, wintypes.UINT, VP, VP, wintypes.DWORD]
    g.SelectObject.restype = VP; g.SelectObject.argtypes = [VP, VP]
    g.DeleteObject.argtypes = [VP]
    g.DeleteDC.argtypes = [VP]
    # layered, click-through, topmost, no taskbar button, never activated; WS_POPUP
    hwnd = u.CreateWindowExW(0x80000 | 0x20 | 0x8 | 0x80 | 0x08000000, "STATIC", None, 0x80000000, int(x) - size // 2, int(y) - size // 2, size, size, None, None, None, None)
    if not hwnd:
        raise OSError("no window")
    # (19 Dec 2026) not in a picture of the screen: a look taken while it shows would take it for part of the window
    if os.environ.get("NOTSKYNET_MARKS_SEEN") != "1":
        try:
            u.SetWindowDisplayAffinity.argtypes = [VP, wintypes.DWORD]
            u.SetWindowDisplayAffinity(hwnd, 0x11)
        except Exception:
            pass
    sdc = u.GetDC(None)
    dc = g.CreateCompatibleDC(sdc)
    dib = old = None
    try:
        bi, bits = _BMI(ctypes.sizeof(_BMI), size, -size, 1, 32, 0, 0, 0, 0, 0, 0), VP()
        dib = g.CreateDIBSection(dc, ctypes.byref(bi), 0, ctypes.byref(bits), None, 0)
        if not dib or not bits.value:
            raise OSError("no picture")
        px = ring(size)
        ctypes.memmove(bits, px, len(px))
        old = g.SelectObject(dc, dib)
        pt, sz, src = wintypes.POINT(int(x) - size // 2, int(y) - size // 2), wintypes.SIZE(size, size), wintypes.POINT(0, 0)
        blend = _BLEND(0, 0, 255, 1)
        if not u.UpdateLayeredWindow(hwnd, sdc, ctypes.byref(pt), ctypes.byref(sz), dc, ctypes.byref(src), 0, ctypes.byref(blend), 2):
            raise OSError("not drawn")
        u.ShowWindow(hwnd, 4)                               # shown without being activated
        # 21 Dec 2026: not a sleep. A window whose thread answers no message holds every look at a window that UI
        # Automation takes from this process (it asks each window of it), and the look after a press waited the
        # ring's whole third of a second: 0.49 s to settle where it was 0.2 s. Its messages are answered while it shows.
        u.MsgWaitForMultipleObjects.argtypes = [wintypes.DWORD, VP, wintypes.BOOL, wintypes.DWORD, wintypes.DWORD]
        u.PeekMessageW.argtypes = [VP, VP, wintypes.UINT, wintypes.UINT, wintypes.UINT]
        u.TranslateMessage.argtypes = [VP]
        u.DispatchMessageW.argtypes = [VP]
        msg, end = wintypes.MSG(), time.monotonic() + ms / 1000
        while True:
            left = end - time.monotonic()
            if left <= 0:
                break
            u.MsgWaitForMultipleObjects(0, None, False, max(1, int(left * 1000)), 0x04FF)     # (QS_ALLINPUT)
            while u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):                          # (PM_REMOVE)
                u.TranslateMessage(ctypes.byref(msg))
                u.DispatchMessageW(ctypes.byref(msg))
    finally:
        u.DestroyWindow(hwnd)
        if old:
            g.SelectObject(dc, old)
        if dib:
            g.DeleteObject(dib)
        g.DeleteDC(dc)
        u.ReleaseDC(None, sdc)


def mark(x, y, show=None):
    """Show where the click will land. True if it was shown; never raises (the click is made all the same)."""
    if not marker_on():
        return False
    try:
        (show or _show)(int(x), int(y), MARK_MS)
        return True
    except Exception:
        return False


def acting(x, y, show=None, wait=False):
    """An act that is no mouse click (a press through the app's own way, a field filled, a slider set): the same
    ring where it happens. Beside the act, on a thread of its own: the act never waits for it, and nothing it does
    or fails to do changes the act. True when a ring was asked for. (19 Dec 2026: only real clicks were shown, and
    most of what he does on a screen is not one.) wait: for the checks."""
    if not marker_on():
        return False

    def run():
        try:
            (show or _show)(int(x), int(y), MARK_MS)
        except Exception:
            pass
    import threading
    t = threading.Thread(target=run, daemon=True)
    t.start()
    if wait:
        t.join(2)
    return True


def click(x, y, press, show=None):
    """One real mouse click at a point of the screen: is the mouse still his to move, the ring, did they pull it away
    while the ring showed, then press(x, y) (the click itself), then the note of where he left it. Raises Stopped."""
    check()
    at = cursor()
    mark(x, y, show)
    cur = cursor()
    if on() and at and cur and (abs(cur[0] - at[0]) > TOL or abs(cur[1] - at[1]) > TOL):
        hold(MOUSE)
        raise Stopped(MOUSE)
    if escaped(stop_at(), time.time()):
        raise Stopped(ESC)
    press(x, y)
    done()
