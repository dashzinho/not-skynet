"""Pop-ups: Assistant's visual answers as a borderless glass window over whatever he is doing, instead of the Assistant app.
The page inside (app/web/popup.html) gets its content from the server; this file is only the window around it:
always on top, never takes the keyboard, on the screen the orb is on (else where the mouse is), big (most of that screen,
centred) or small: floaters, up to three at once, stacked from the bottom right, each as tall as what it shows. Started and stopped by the server, like the orb.
The window is solid dark (pywebview's see-through mode shows and focuses the window by itself on Windows), with the
system's rounded corners and shadow; it is placed, shown and hidden through Windows directly, so it never takes the
keyboard from what he is doing."""
import ctypes, os, sys, threading, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
from ctypes import wintypes

D = P.ROOT
EP = P.ENDPOINT

# one pop-up host at a time
_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "AssistantPopupHost")
if ctypes.windll.kernel32.GetLastError() == 183:          # ERROR_ALREADY_EXISTS
    sys.exit(0)

u32 = ctypes.WinDLL("user32")        # a private copy: its type declarations must not change pywebview's own calls
try:      # real pixels everywhere: the screen sizes read here and the window placed here use the same units
    u32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))          # per-monitor v2
except Exception:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

# The browser inside must keep drawing while the window waits off screen (otherwise it decides it is hidden, stops
# painting, and the pop-up comes up blank)
os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] =  ("--disable-features=CalculateNativeWinOcclusion "
                                                      "--disable-backgrounding-occluded-windows --disable-renderer-backgrounding")
import webview  # noqa: E402  (after the single-instance check: loading it is slow)

# 64-bit handles: declare the types, or ctypes cuts them to 32 bits
u32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
u32.MonitorFromPoint.restype = wintypes.HMONITOR
u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u32.FindWindowW.restype = wintypes.HWND
u32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
u32.SetWindowPos.restype = wintypes.BOOL
u32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
u32.GetForegroundWindow.restype = wintypes.HWND
u32.SetForegroundWindow.argtypes = [wintypes.HWND]
u32.GetSystemMetrics.argtypes = [ctypes.c_int]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


u32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
u32.GetMonitorInfoW.restype = wintypes.BOOL


u32.FindWindowW.restype = wintypes.HWND
u32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
u32.MonitorFromWindow.restype = wintypes.HMONITOR


def work_area():
    """The work area (no taskbar) of the screen the orb is on (22 Nov 2026: his visuals belong with him), in screen
    pixels, and that screen's scale. Without the orb (hidden, or not started), the screen the mouse is on."""
    orb = u32.FindWindowW("AssistantOrbWnd2", None)
    if orb:
        mon = u32.MonitorFromWindow(orb, 2)
    else:
        pt = wintypes.POINT()
        u32.GetCursorPos(ctypes.byref(pt))
        mon = u32.MonitorFromPoint(pt, 2)
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    u32.GetMonitorInfoW(mon, ctypes.byref(mi))
    try:
        dx, dy = wintypes.UINT(), wintypes.UINT()
        ctypes.windll.shcore.GetDpiForMonitor.argtypes = [wintypes.HMONITOR, ctypes.c_int, ctypes.POINTER(wintypes.UINT), ctypes.POINTER(wintypes.UINT)]
        ctypes.windll.shcore.GetDpiForMonitor(mon, 0, ctypes.byref(dx), ctypes.byref(dy))
        scale = dx.value / 96
    except Exception:
        scale = 1.0
    r = mi.rcWork
    return r.left, r.top, r.right - r.left, r.bottom - r.top, scale


endpoint = P.endpoint


TITLE = "Assistant pop-up"
SLOTS = 3                     # pop-up windows: slot 0 is the big pop-up or a floater, 1 and 2 are floaters
HWND_TOPMOST, SWP_NOACTIVATE, SWP_SHOWWINDOW, SW_HIDE, SW_SHOWNOACTIVATE = -1, 0x0010, 0x0040, 0, 4
GAP, MARGIN = 12, 40          # between stacked floaters, and from the screen's edge (CSS pixels)
SMALL_W, WIDE_W = 520, 760    # a floater's width, and when what it shows is wide (a table with many columns)
_lock = threading.RLock()


def log(msg):
    try:
        with open(P.data("popup.log"), "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
    except OSError:
        pass


class Slot:
    """One pop-up window: its title (to find it), its webview window, and where it wants to be."""
    def __init__(self, k):
        self.k, self.title, self.win, self.hwnd = k, TITLE if k == 0 else f"{TITLE} {k + 1}", None, None
        self.size, self.shown, self.order, self.css_h, self.css_w, self.box = "small", False, 0, 0, SMALL_W, None

    def handle(self):
        if not self.hwnd:
            h = u32.FindWindowW(None, self.title)
            if h:
                self.hwnd = h
                try:   # Windows 11: rounded corners and a thin border
                    dwm = ctypes.windll.dwmapi
                    dwm.DwmSetWindowAttribute(h, 33, ctypes.byref(ctypes.c_int(2)), 4)
                    dwm.DwmSetWindowAttribute(h, 34, ctypes.byref(ctypes.c_uint(0x00302B2A)), 4)
                except Exception:
                    pass
        return self.hwnd

    def on_ui(self, fn):
        """Run fn(form) on the window's own UI thread. Making the form visible this way (not with Windows' ShowWindow)
        tells the browser inside that it is on screen, so it draws; and unlike pywebview's show() it does not activate
        the window, so his keyboard stays where it was."""
        try:
            import System
            from webview.platforms.winforms import BrowserView
            form = BrowserView.instances.get(self.win.uid)
            if form is None:
                return False
            form.Invoke(System.Action(lambda: fn(form)))
            return True
        except Exception as exc:
            log(f"slot {self.k}: ui call failed: {exc}")
            return False

    def move_to(self, x, y, w=None, h=None):
        """Move (and size) the window on its own UI thread, keep it on top, never activate it."""
        if self.box == (x, y, w, h):
            return
        self.box = (x, y, w, h)

        def go(form):
            if w and h:
                form.SetBounds(x, y, w, h)
            else:
                form.Location = __import__("System").Drawing.Point(x, y)
            form.TopMost = True
        self.on_ui(go)
        hw = self.handle()
        if hw:
            u32.SetWindowPos(hw, wintypes.HWND(HWND_TOPMOST), 0, 0, 0, 0, SWP_NOACTIVATE | 0x0001 | 0x0002)   # no move, no size

    def prepare(self):
        """Once, at start: make the window really visible (so the browser inside draws) but parked off screen, with no
        taskbar button, then hand the keyboard straight back. Only once the page has loaded: changing the window while
        the browser inside is still starting makes it give up (WebView2 E_ABORT)."""
        self.win.events.loaded.wait(60)
        time.sleep(0.5 + 0.4 * self.k)
        for _ in range(100):
            if self.handle():
                break
            time.sleep(0.2)
        fg = u32.GetForegroundWindow()
        px, py = park_xy()

        def go(form):
            form.ShowInTaskbar = False
            form.SetBounds(px, py + 900 * self.k, 1200, 800)
            form.Visible = True
        self.on_ui(go)
        time.sleep(0.3)
        if fg:
            u32.SetForegroundWindow(fg)


slots = [Slot(k) for k in range(SLOTS)]


def park_xy():
    """Just past the right edge of all the screens: where the windows wait while hidden."""
    return u32.GetSystemMetrics(76) + u32.GetSystemMetrics(78) + 400, u32.GetSystemMetrics(77) + 50


CAPTION_W = 400              # the orb's caption panel beside it (screen/card.py: 372 + shadow), kept clear


def orb_box():
    """The orb window's rectangle (screen pixels), or None when it is not there."""
    h = u32.FindWindowW("AssistantOrbWnd2", None)
    if not h:
        return None
    r = wintypes.RECT()
    if not u32.GetWindowRect(h, ctypes.byref(r)) or r.right - r.left < 10:
        return None
    return (r.left, r.top, r.right, r.bottom)


def layout():
    """Where every shown pop-up goes (22 Nov 2026: "he should create multiple floaters, and they should fit all the
    info"): the big one centred; the floaters beside the orb, flowing away from it, each as tall as what it shows."""
    with _lock:
        x, y, w, h, s = work_area()
        for sl in slots:
            if sl.shown and sl.size == "big":
                ww, hh = int(min(w * 0.72, 1500 * s)), int(min(h * 0.86, 1040 * s))
                want = int(sl.css_h * s) if sl.css_h else hh
                nh = max(int(220 * s), min(hh, want))
                sl.move_to(x + (w - ww) // 2, y + (h - nh) // 2, ww, nh)
        small = sorted([sl for sl in slots if sl.shown and sl.size == "small"], key=lambda sl: sl.order)
        if not small:
            return
        # the screen the orb is on is his canvas (22 Nov 2026), and the floaters start beside the orb and its captions,
        # flowing away from it ("it should be integrated with the orb"): on the side of the screen with room, down from
        # the orb when it sits high, up when it sits low. The first (oldest) is next to the orb, the next follow; a column
        # that is full starts the next one further out. Only a floater taller than the screen is squeezed (its page then
        # scales down to fit: it never scrolls).
        ob = orb_box()
        if ob:
            ocx, ocy = (ob[0] + ob[2]) / 2, (ob[1] + ob[3]) / 2
        else:
            ocx, ocy = x + w, y + h
        rightward = ocx < x + w / 2                 # the orb on the left: floaters go to its right
        downward = ocy < y + h / 2                  # the orb high up: floaters flow down
        clear = int(CAPTION_W * s) + int(GAP * s)   # room for the captions panel beside the orb
        if ob:
            start = (ob[2] + clear) if rightward else (ob[0] - clear)
        else:
            start = x + w - int(MARGIN * s)
        start = min(max(start, x + int(MARGIN * s)), x + w - int(MARGIN * s))
        top_room = h - int(2 * MARGIN * s)
        y0 = (max(y + int(MARGIN * s), ob[1]) if ob and downward else y + int(MARGIN * s)) if downward else \
             (min(y + h - int(MARGIN * s), ob[3]) if ob else y + h - int(MARGIN * s))
        edge, cursor, col_w = start, y0, 0
        for sl in small:                            # oldest first, nearest the orb
            ww = int((WIDE_W if sl.css_w > SMALL_W else SMALL_W) * s)
            hh = min(top_room, max(int(140 * s), int((sl.css_h or 400) * s)))
            full = (cursor + hh > y + h - int(MARGIN * s)) if downward else (cursor - hh < y + int(MARGIN * s))
            if full and col_w:                      # the next column, further from the orb
                edge = edge + col_w + int(GAP * s) if rightward else edge - col_w - int(GAP * s)
                cursor, col_w = (y + int(MARGIN * s)) if downward else (y + h - int(MARGIN * s)), 0
            col_w = max(col_w, ww)
            left = edge if rightward else edge - ww
            left = min(max(left, x), x + w - ww)
            top = cursor if downward else cursor - hh
            sl.move_to(left, top, ww, hh)
            sl.fit_h = hh / s                       # what it got, in CSS pixels: the page scales down when it is less
            cursor = top + hh + int(GAP * s) if downward else top - int(GAP * s)


class Api:
    """What a pop-up page can ask of its window. Each window has its own Api (its slot)."""
    def __init__(self, k):
        self.k = k

    def quit(self):
        """The stage is up: the pop-ups are not needed (23 Nov 2026: 100 MB idle); the server starts them again when he
        gives the screen back."""
        log("quit: the stage is up")
        threading.Timer(0.3, lambda: os._exit(0)).start()
        return True

    def place(self, size="big", order=0):
        sl = slots[self.k]
        with _lock:
            sl.size, sl.shown, sl.order = ("big" if size == "big" else "small"), True, float(order or time.time())
        layout()
        x, y, w, h, s = work_area()
        log(f"slot {self.k} {size}: screen {x},{y} {w}x{h} scale {s:.2f}")

    def fit(self, css_height, css_width=None):
        """The height (and width) its page needs, in CSS pixels: the stack is laid out again."""
        sl = slots[self.k]
        with _lock:
            sl.css_h = int(css_height or 0)
            if css_width:
                sl.css_w = int(css_width)
        if sl.shown:
            layout()
        return getattr(sl, "fit_h", None)

    def room(self):
        """The height this window got (CSS pixels), so its page can scale down to it instead of scrolling."""
        return getattr(slots[self.k], "fit_h", None)

    def hide(self):
        sl = slots[self.k]
        with _lock:
            sl.shown, sl.css_h, sl.css_w = False, 0, SMALL_W
        x, y = park_xy()
        sl.move_to(x, y + 900 * self.k, None, None)
        layout()


def watch_endpoint():
    """The server restarted (new port and token): load the pages from the new one. No server for a minute: exit."""
    last, gone = endpoint(), 0.0
    while True:
        time.sleep(2)
        e = endpoint()
        if not e:
            gone += 2
            if gone > 60:
                os._exit(0)
            continue
        gone = 0.0
        if last and (e["port"], e["token"]) != (last["port"], last["token"]):
            for sl in slots:
                sl.win.load_url(f"http://127.0.0.1:{e['port']}/popup?t={e['token']}&slot={sl.k}")
        last = e


e = endpoint()
if not e:
    sys.exit("Assistant is not running.")
for sl in slots:
    sl.win = webview.create_window(sl.title, f"http://127.0.0.1:{e['port']}/popup?t={e['token']}&slot={sl.k}", js_api=Api(sl.k),
                                   width=1200, height=800, hidden=True, frameless=True, easy_drag=False, on_top=True, focus=False,
                                   transparent=False, shadow=True, background_color="#0d0e12", resizable=True)
threading.Thread(target=watch_endpoint, daemon=True).start()
for sl in slots:
    threading.Thread(target=sl.prepare, daemon=True).start()
webview.start(private_mode=True)
