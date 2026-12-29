"""The desktop orb: Assistant on your screen, outside the window. Real per-pixel transparency, never takes focus, not in
the taskbar; hidden while the Assistant window is open, and during full-screen games and films unless he is active.
- It is the brain of the screen, small, and shows his state by colour and motion (orb_render.py): listening, thinking,
  speaking (moving with the frequencies of his voice or yours), muted (red), something down (no colour), a background job, and moments:
  a flare on "Hey Assistant", a soft ring when your request is taken, a small shake when nothing was caught.
- When idle it shrinks to half its size instead of disappearing, so you can see he is there.
- Click it to talk (no wake word), double-click for Settings on the brain's screen, drag it anywhere (the place is
  remembered), right-click for mute, quiet mode and the rest.
- Beside it, a second window shows the glance card and live captions (core/card.py). Click the card for the full
  page, right-click to dismiss it. The card goes on whichever side of the orb has room."""
import ctypes, json, math, os, sys, threading, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
from ctypes import wintypes

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # before numpy, which reserves 32 MB for each (tests/cases/helpers_reserve_only_what_they_use.py)
D = P.ROOT
EP = P.ENDPOINT
POS_FILE = P.data("orb.json")
sys.path.insert(0, P.DESKTOP)
import card as cardlib
from orb_render import OrbRenderer

u32, g32, k32 = ctypes.windll.user32, ctypes.windll.gdi32, ctypes.windll.kernel32
try:                          # draw at the screen's real resolution, so text and rings are sharp on scaled displays
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
try:
    SCALE = max(1.0, u32.GetDpiForSystem() / 96)
except Exception:
    SCALE = 1.0
S = int(round(260 * SCALE))   # orb window size in px
R_PX = 0.56 * S / 2           # the orb's radius at full size
DOT = 0.5                     # idle size, as a fraction of full size

VP = ctypes.c_void_p
WS_POPUP = 0x80000000
EX_BASE = 0x80000 | 0x8 | 0x80 | 0x08000000      # layered, topmost, toolwindow, noactivate
EX_THROUGH = 0x20                                 # click-through
SW_HIDE, SW_SHOWNOACTIVATE = 0, 4
ULW_ALPHA = 2
GWL_EXSTYLE = -20
WM_SETCURSOR, WM_MOUSEACTIVATE, WM_MOUSEMOVE = 0x20, 0x21, 0x200
WM_LBUTTONDOWN, WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_RBUTTONUP = 0x201, 0x202, 0x203, 0x205

WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
u32.DefWindowProcW.restype = ctypes.c_ssize_t
k32.GetModuleHandleW.restype = VP; k32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
u32.RegisterClassW.argtypes = [VP]
u32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, VP, wintypes.UINT]
u32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, VP, VP, VP, VP]
u32.CreateWindowExW.restype = VP
u32.GetDC.restype = VP; u32.GetDC.argtypes = [VP]
g32.CreateCompatibleDC.restype = VP; g32.CreateCompatibleDC.argtypes = [VP]
g32.CreateDIBSection.argtypes = [VP, VP, wintypes.UINT, VP, VP, wintypes.DWORD]
g32.CreateDIBSection.restype = VP
g32.SelectObject.restype = VP; g32.SelectObject.argtypes = [VP, VP]
g32.DeleteObject.argtypes = [VP]
u32.UpdateLayeredWindow.argtypes = [VP, VP, VP, VP, VP, VP, wintypes.DWORD, VP, wintypes.DWORD]
u32.ShowWindow.argtypes = [VP, ctypes.c_int]
u32.LoadCursorW.restype = VP; u32.LoadCursorW.argtypes = [VP, VP]
u32.SetCursor.argtypes = [VP]
u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t; u32.GetWindowLongPtrW.argtypes = [VP, ctypes.c_int]
u32.SetWindowLongPtrW.argtypes = [VP, ctypes.c_int, ctypes.c_ssize_t]
u32.SetCapture.argtypes = [VP]
u32.CreatePopupMenu.restype = VP
u32.AppendMenuW.argtypes = [VP, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
u32.TrackPopupMenu.argtypes = [VP, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, VP, VP]
u32.DestroyMenu.argtypes = [VP]
u32.SetForegroundWindow.argtypes = [VP]
u32.PostMessageW.argtypes = [VP, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
u32.MonitorFromPoint.restype = VP
u32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
u32.GetMonitorInfoW.argtypes = [VP, VP]
HAND = u32.LoadCursorW(None, VP(32649))
SIZEALL = u32.LoadCursorW(None, VP(32646))


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", ctypes.c_void_p), ("hIcon", wintypes.HANDLE), ("hCursor", wintypes.HANDLE),
                ("hbrBackground", wintypes.HANDLE), ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


class BLEND(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte), ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", wintypes.LONG), ("cy", wintypes.LONG)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


screen_dc = u32.GetDC(None)


def work_area(cx, cy):
    """The work area (screen minus taskbar) of the monitor at this point."""
    mon = u32.MonitorFromPoint(wintypes.POINT(int(cx), int(cy)), 2)          # nearest monitor
    mi = MONITORINFO(); mi.cbSize = ctypes.sizeof(MONITORINFO)
    if mon and u32.GetMonitorInfoW(mon, ctypes.byref(mi)):
        r = mi.rcWork
        return r.left, r.top, r.right, r.bottom
    r = wintypes.RECT(); u32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


def default_center():
    l, t, r, b = work_area(0, 0)                                     # the main screen, bottom right
    return r - S / 2 - 18, b - S / 2 - 12


def load_center():
    try:
        p = json.load(open(POS_FILE))
        cx, cy = float(p["cx"]), float(p["cy"])
        if u32.MonitorFromPoint(wintypes.POINT(int(cx), int(cy)), 0):     # still on a connected screen
            return cx, cy
    except Exception:
        pass
    return default_center()


def save_center():
    try:
        os.makedirs(os.path.dirname(POS_FILE), exist_ok=True)
        json.dump({"cx": round(O["cx"]), "cy": round(O["cy"])}, open(POS_FILE, "w"))
    except Exception:
        pass


def server_get(path):
    def go():
        p, _, q = path.partition("?")
        P.call_app(p, dict(x.split("=", 1) for x in q.split("&") if "=" in x), timeout=2)
    threading.Thread(target=go, daemon=True).start()


# ---- layered window helper: one window, one DIB that grows as needed ----
class Layered:
    def __init__(self, cls, proc, title, dblclicks=False):
        wc = WNDCLASS()
        wc.style = 0x8 if dblclicks else 0                   # CS_DBLCLKS
        wc.lpfnWndProc = proc
        wc.hInstance = k32.GetModuleHandleW(None)
        wc.lpszClassName = cls
        u32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = u32.CreateWindowExW(EX_BASE | EX_THROUGH, cls, title, WS_POPUP, 0, 0, 10, 10, None, None, wc.hInstance, None)
        self.dc = g32.CreateCompatibleDC(screen_dc)
        self.dib = self.bits = None
        self.size = (0, 0)
        self.shown = False
        self.through = True

    def image(self, buf):
        h, w = buf.shape[:2]
        if self.size != (w, h):
            bi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
            b = ctypes.c_void_p()
            dib = g32.CreateDIBSection(self.dc, ctypes.byref(bi), 0, ctypes.byref(b), None, 0)
            g32.SelectObject(self.dc, dib)
            if self.dib:
                g32.DeleteObject(self.dib)
            self.dib, self.bits, self.size = dib, b, (w, h)
        ctypes.memmove(self.bits, buf.ctypes.data, buf.nbytes)

    def present(self, x, y, opacity):
        w, h = self.size
        blend = BLEND(0, 0, int(max(0, min(255, opacity))), 1)
        pt, sz, src = wintypes.POINT(int(x), int(y)), SIZE(w, h), wintypes.POINT(0, 0)
        u32.UpdateLayeredWindow(self.hwnd, screen_dc, ctypes.byref(pt), ctypes.byref(sz), self.dc, ctypes.byref(src), 0, ctypes.byref(blend), ULW_ALPHA)

    def show(self, on):
        if on != self.shown:
            u32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE if on else SW_HIDE)
            self.shown = on

    def click_through(self, on):
        if on != self.through:
            ex = u32.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
            u32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, (ex | EX_THROUGH) if on else (ex & ~EX_THROUGH))
            self.through = on


# ---- the orb: position, dragging, clicks, menu ----
cx0, cy0 = load_center()
O = {"cx": cx0, "cy": cy0, "size": DOT, "drag": None, "click_at": 0.0, "skip_up": False, "menu": False}


def cursor():
    p = wintypes.POINT(); u32.GetCursorPos(ctypes.byref(p)); return p.x, p.y


def over_orb():
    x, y = cursor()
    return math.hypot(x - O["cx"], y - O["cy"]) <= max(R_PX * O["size"] * 1.05, 14 * SCALE)


MENU = [(1, "Talk now"), (2, "Settings"), (0, None), (3, "mute"), (4, "quiet"), (0, None), (6, "Move back to the corner")]


def show_menu(h):
    m = u32.CreatePopupMenu()
    for i, label in MENU:
        if i == 0:
            u32.AppendMenuW(m, 0x800, 0, None)                   # separator
            continue
        if label == "mute":
            label = "Unmute his voice" if st.get("muted") else "Mute his voice"
        elif label == "quiet":
            label = "Quiet mode off" if st.get("quiet") else "Quiet mode (no unprompted talk)"
        u32.AppendMenuW(m, 0, i, label)
    x, y = cursor()
    O["menu"] = True
    u32.SetForegroundWindow(h)
    cmd = u32.TrackPopupMenu(m, 0x100 | 0x2, x, y, 0, h, None)   # TPM_RETURNCMD | TPM_RIGHTBUTTON
    u32.PostMessageW(h, 0, 0, 0)
    u32.DestroyMenu(m)
    O["menu"] = False
    if cmd == 1:
        server_get("/orbcmd?c=listen")
    elif cmd == 2:
        server_get("/open")
    elif cmd == 3:
        server_get(f"/orbcmd?c=mute&on={0 if st.get('muted') else 1}")
    elif cmd == 4:
        server_get(f"/orbcmd?c=quiet&on={0 if st.get('quiet') else 1}")
    elif cmd == 6:
        O["cx"], O["cy"] = default_center()
        save_center()


def orb_proc(h, m, w, l):
    if m == WM_MOUSEACTIVATE:
        return 3                                                   # MA_NOACTIVATE: never steal focus
    if m == WM_LBUTTONDOWN:
        u32.SetCapture(h)
        x, y = cursor()
        O["drag"] = {"x": x, "y": y, "cx": O["cx"], "cy": O["cy"], "moved": False}
        return 0
    if m == WM_MOUSEMOVE and O["drag"]:
        d = O["drag"]
        x, y = cursor()
        if d["moved"] or math.hypot(x - d["x"], y - d["y"]) > 5 * SCALE:
            d["moved"] = True
            O["cx"], O["cy"] = d["cx"] + x - d["x"], d["cy"] + y - d["y"]
        return 0
    if m == WM_LBUTTONUP:
        u32.ReleaseCapture()
        d, O["drag"] = O["drag"], None
        if d and d["moved"]:
            save_center()
        elif O["skip_up"]:
            O["skip_up"] = False
        else:
            O["click_at"] = time.time()                            # a click, unless a double-click follows
        return 0
    if m == WM_LBUTTONDBLCLK:
        O["click_at"], O["skip_up"] = 0.0, True
        server_get("/open")
        return 0
    if m == WM_RBUTTONUP:
        show_menu(h)
        return 0
    if m == WM_SETCURSOR:
        u32.SetCursor(SIZEALL if O["drag"] and O["drag"]["moved"] else HAND)
        return 1
    return u32.DefWindowProcW(h, m, w, l)


ORB_PROC = WNDPROC(orb_proc)
orb = Layered("AssistantOrbWnd2", ORB_PROC, "Assistant orb", dblclicks=True)
DBL = u32.GetDoubleClickTime() / 1000.0


# ---- the card and captions ----
CW = {"box": None}


def card_proc(h, m, w, l):
    if m == WM_MOUSEACTIVATE:
        return 3
    if m in (WM_LBUTTONUP, WM_RBUTTONUP):
        y = (l >> 16) & 0xFFFF
        b = CW["box"]
        if b and b[1] <= y <= b[3]:
            server_get("/card?do=open" if m == WM_LBUTTONUP else "/card?do=hide")
        return 0
    if m == WM_SETCURSOR and CW["box"]:
        u32.SetCursor(HAND)
        return 1
    return u32.DefWindowProcW(h, m, w, l)


CARD_PROC = WNDPROC(card_proc)
card = Layered("AssistantCardWnd2", CARD_PROC, "Assistant card")


# ---- state from the Assistant server ----
st = {"ear": "standby", "speaking": False, "thinking": False, "vlev": 0.0, "level": 0.0, "main": False, "ok": False,
      "cap": None, "card": None, "fx": None, "at": 0.0}


def poll_wait(s):
    """How long until the next question to the app. Twenty a second while something moves (he talks, listens,
    thinks, a card or a moment shows); at rest often enough that "Hey Assistant" shows without a visible delay; twice a
    second while the orb cannot be seen at all (the stage or the main window stands in for it). 24 Nov 2026: it asked
    twenty times a second all day, hidden behind the stage, and the app answered every one."""
    if not s["ok"]:
        return 1.0
    if s["speaking"] or s["thinking"] or s["ear"] in ("listening", "transcribing") or s.get("fx"):
        return 0.05
    if s["main"]:
        return 0.5
    return 0.05 if s.get("card") else 0.15


def poll():
    while True:
        try:
            d = P.call_app("/orbstate", {"pid": os.getpid()}, timeout=1, as_json=True)
            if d is None:
                raise OSError("the app is not answering")
            st.update(d, ok=True, at=time.time())
            if not d.get("fx"):
                st["fx"] = None
        except Exception:
            st["ok"] = False
        time.sleep(poll_wait(st))


threading.Thread(target=poll, daemon=True).start()

ACCENT = {"idle": (111, 220, 255), "listening": (124, 245, 200), "thinking": (185, 166, 255), "speaking": (255, 194, 122),
          "muted": (255, 90, 102), "down": (140, 149, 165)}
renderer = OrbRenderer(S)
opacity, amp, idle_since, last_render = 0.0, 0.0, time.time(), 0.0
bands = [0.0] * 8
c_op, c_key, c_rev, c_new_at = 0.0, None, None, 0.0
msg = wintypes.MSG()
t0 = time.time()
while True:
    while u32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
        u32.TranslateMessage(ctypes.byref(msg))
        u32.DispatchMessageW(ctypes.byref(msg))
    now = time.time()
    s = st
    if O["click_at"] and now - O["click_at"] > DBL:            # a single click: talk without the wake word
        O["click_at"] = 0.0
        server_get("/orbcmd?c=listen")
    talking = s["speaking"]
    listening = s["ear"] == "listening"
    thinking = (s["thinking"] or s["ear"] == "transcribing") and not talking
    active = talking or listening or thinking
    state = ("speaking" if talking else "listening" if listening else "thinking" if thinking
             else "down" if s.get("down") else "muted" if s.get("muted") else "idle")
    crd = s.get("card") if s["ok"] and not s["main"] else None
    cap = s.get("cap") if s["ok"] and not s["main"] else None
    if not cardlib.has_captions(cap):
        cap = None
    if active or crd or O["drag"] or O["menu"]:
        idle_since = now
    big = active or crd or now - idle_since < 2.5 or O["drag"] or s.get("fx")
    # where it may appear: not over the Assistant window, not over a full-screen game unless he is active
    visible = s["ok"] and not s["main"] and (active or not s.get("full"))

    # ---- motion ----
    if talking:
        tgt_amp, tgt_b = min(1, .12 + s["vlev"] * 1.6), s.get("vb") or []
    elif listening:
        tgt_amp, tgt_b = min(1, .16 + s["level"] * 2.4), s.get("mb") or []
    else:
        tgt_amp, tgt_b = 0.0, []
    amp += (tgt_amp - amp) * .25
    for i in range(8):
        bands[i] += ((tgt_b[i] if i < len(tgt_b) else 0.0) - bands[i]) * .35
    O["size"] += ((1.0 if big else DOT) - O["size"]) * .14
    fx = None
    if s.get("fx"):
        fx = {"kind": s["fx"]["k"], "age": s["fx"]["age"] + (now - s.get("at", now))}

    goal = (255 if big else 175) if visible else 0
    opacity += (goal - opacity) * (.2 if goal > opacity else .12)

    # ---- the orb window ----
    if opacity > 3:
        frame_gap = 1 / 30 if (big or abs(O["size"] - DOT) > .01) else 1 / 12   # idle dot: a slow breath is enough
        if now - last_render >= frame_gap or O["drag"]:
            last_render = now
            buf, shake = renderer.render(now - t0, state, amp, bands, O["size"], fx, bool(s.get("job")),
                                         s.get("tools") if state == "thinking" else None)
            orb.image(buf)
            orb.present(O["cx"] - S / 2 + shake, O["cy"] - S / 2, opacity)
            orb.show(True)
        orb.click_through(not over_orb() and not O["drag"])
    else:
        orb.show(False)
        orb.click_through(True)

    # ---- card + captions, on the side of the orb that has room ----
    if crd and crd.get("rev") != c_rev:
        c_rev, c_new_at = crd.get("rev"), now
    fresh = max(0.0, 1 - (now - c_new_at) / 1.6) if crd else 0.0
    key = (json.dumps(crd, sort_keys=True) if crd else "", json.dumps(cap, sort_keys=True) if cap else "", state, round(fresh, 1))
    c_goal = bool((crd or cap) and visible)
    if c_goal and key != c_key:
        try:
            img, box = cardlib.render(crd, cap, SCALE, ACCENT[state], fresh)
        except Exception:
            img, box = None, None
        if img is not None:
            card.image(cardlib.to_bgra_premultiplied(img))
            CW["box"] = box
        c_key = key
    if not crd:
        CW["box"] = None
    card.click_through(not CW["box"])
    c_op += ((255 if c_goal else 0) - c_op) * (.22 if c_goal else .14)
    if c_op > 3 and card.size[0]:
        w, h = card.size
        l, t, r, b = work_area(O["cx"], O["cy"])
        gap = R_PX * 1.62             # outside the ring of tool icons that orbits the orb (they reach ~1.5 R)
        x = O["cx"] - gap - w if O["cx"] > (l + r) / 2 else O["cx"] + gap
        y = O["cy"] + R_PX * 0.9 - h if O["cy"] > (t + b) / 2 else O["cy"] - R_PX * 0.9
        x, y = min(max(x, l), r - w), min(max(y, t), b - h)
        k = 1 - c_op / 255
        if c_goal:                         # arriving: it rises into place
            card.present(x, y + k * 14 * SCALE, c_op)
        else:                              # leaving: it folds back towards the orb
            card.present(x + (O["cx"] - (x + w / 2)) * k * 0.55, y + (O["cy"] - (y + h / 2)) * k * 0.35, c_op)
        card.show(True)
    elif c_op <= 3:
        card.show(False)
        c_key = None if not c_goal else c_key

    time.sleep(0.02 if (opacity > 3 and big) or c_op > 3 else 0.06)
