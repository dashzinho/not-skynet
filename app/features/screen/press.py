"""Their hand on the Yes or No of the card "Needs your yes" (29 Dec 2026: with voice only one way of talking to him,
core/socket.js, a yes must be possible without it).

Such a yes lets something go out or be deleted, so it has to be theirs, never a tool's or a page's. A click in the page
proves nothing: any program can make one. What Windows says of a press does: a copy of the mouse's input (Raw Input, as
in features/presence/escstop.py) names the device it came from, and a press a program made has none (measured, 29 Dec 2026:
SendInput and mouse_event both arrive without one). So the window itself, not the page, sees the press, asks the page
what is under it, and tells the app over its own output, which only the app that started it reads.

Only while a question waits: nothing is asked of Windows otherwise. A precision touchpad's tap may arrive without a
device too: then nothing is taken, and the card says to answer by voice.
"""
import ctypes, json, os, sys, threading, time
from ctypes import wintypes

LEFT, RIGHT = 0x0001, 0x0004                    # (button down, as the raw mouse says it: before "swap the buttons")


class Hand:
    """Whether a question waits. The page says so; the watch below sleeps until it does."""

    def __init__(self):
        self.on = threading.Event()

    def asking(self, on):
        (self.on.set if on else self.on.clear)()
        return True


class _Device(ctypes.Structure):
    _fields_ = [("usUsagePage", wintypes.USHORT), ("usUsage", wintypes.USHORT), ("dwFlags", wintypes.DWORD), ("hwndTarget", wintypes.HWND)]


class _Header(ctypes.Structure):
    _fields_ = [("dwType", wintypes.DWORD), ("dwSize", wintypes.DWORD), ("hDevice", wintypes.HANDLE), ("wParam", wintypes.WPARAM)]


class _Mouse(ctypes.Structure):
    _fields_ = [("header", _Header), ("usFlags", wintypes.USHORT), ("pad", wintypes.USHORT), ("usButtonFlags", wintypes.USHORT), ("usButtonData", wintypes.USHORT),
                ("ulRawButtons", wintypes.ULONG), ("lLastX", wintypes.LONG), ("lLastY", wintypes.LONG), ("ulExtraInformation", wintypes.ULONG)]


def real(kind, device, buttons, main=LEFT):
    """Is this copy of input a press of the main button of a real mouse? (kind 0 is a mouse)"""
    return kind == 0 and bool(device) and bool(buttons & main)


LONG = 0.7                                      # what is pressed must have been there, and seen, this long


class Steady:
    """Has it been true all along for a while? Told several times a second; a gap in being told counts as no."""

    def __init__(self):
        self.since = self.last = None

    def see(self, yes, now):
        if not yes or (self.last is not None and now - self.last > 1.5):
            self.since = None
        if yes and self.since is None:
            self.since = now
        self.last = now

    def long(self, now):
        return self.since is not None and now - self.since >= LONG and now - self.last <= 1.5


class Pointer:
    """Did their hand bring the pointer where it is? A program that moves it (a tool of his) leaves it somewhere the
    mouse did not: the press after that is not taken as an answer."""

    def __init__(self):
        self.at, self.jumped = None, -LONG

    def moved(self, x, y, dx, dy, device, now):
        """one copy of the mouse's input: where the pointer is after it, and how far the hand moved"""
        if self.at is not None:
            far = max(abs(x - self.at[0]), abs(y - self.at[1]))
            if far > 40 + 12 * (abs(dx) + abs(dy)):
                self.jumped = now
        if not device:
            self.jumped = now
        self.at = (x, y)

    def by_hand(self, now):
        return now - self.jumped >= LONG


def presses(on, tick=lambda: None):
    """(x, y) of each real press while `on` is set, in the pixels of the screens. Ends when it is cleared, or when
    Windows refuses. tick: called a few times a second meanwhile."""
    VP = ctypes.c_void_p
    u = ctypes.WinDLL("user32")                 # its own, so the types set here are nobody else's
    u.CreateWindowExW.restype = VP
    u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD] + [ctypes.c_int] * 4 + [VP] * 4
    u.RegisterRawInputDevices.argtypes = [VP, wintypes.UINT, wintypes.UINT]
    u.GetRawInputData.restype = wintypes.UINT
    u.GetRawInputData.argtypes = [VP, wintypes.UINT, VP, VP, wintypes.UINT]
    u.GetMessageW.argtypes = [VP, VP, wintypes.UINT, wintypes.UINT]
    u.SetTimer.argtypes = [VP, VP, wintypes.UINT, VP]
    u.DispatchMessageW.argtypes = [VP]
    u.DestroyWindow.argtypes = [VP]
    hwnd = u.CreateWindowExW(0, "STATIC", None, 0, 0, 0, 0, 0, VP(-3), None, None, None)      # -3: for messages only, never on a screen
    if not hwnd:
        return
    try:
        dev = _Device(1, 2, 0x100, hwnd)        # the mouse; 0x100: also while another program is in front
        if not u.RegisterRawInputDevices(ctypes.byref(dev), 1, ctypes.sizeof(_Device)):
            return
        u.SetTimer(hwnd, None, 200, None)       # (to see that the question is over)
        hand = Pointer()
        if u.GetCursorPos(ctypes.byref(at := wintypes.POINT())):
            hand.at = (at.x, at.y)
        main = RIGHT if u.GetSystemMetrics(23) else LEFT
        msg, raw = wintypes.MSG(), _Mouse()
        while on.is_set() and u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x00FF:           # WM_INPUT
                size = wintypes.UINT(ctypes.sizeof(_Mouse))
                got = u.GetRawInputData(VP(msg.lParam), 0x10000003, ctypes.byref(raw), ctypes.byref(size), ctypes.sizeof(_Header))
                if got not in (0, 0xFFFFFFFF) and raw.header.dwType == 0 and u.GetCursorPos(ctypes.byref(at)):
                    now = time.monotonic()
                    hand.moved(at.x, at.y, raw.lLastX, raw.lLastY, raw.header.hDevice, now)
                    if real(raw.header.dwType, raw.header.hDevice, raw.usButtonFlags, main) and hand.by_hand(now):
                        yield at.x, at.y
            elif msg.message == 0x0113:         # WM_TIMER
                tick()
            u.DispatchMessageW(ctypes.byref(msg))
    finally:
        u.DestroyWindow(hwnd)                   # (and with it what was asked of Windows)


def tell(answer, out=None):
    """One line to the app that started this window. False: it is not there any more."""
    try:
        out = out or sys.stdout
        os.write(out.fileno(), (json.dumps(answer) + "\n").encode("ascii"))
        return True
    except (AttributeError, OSError, ValueError):
        return False


def watch(hand, under, lost=lambda: None, source=presses, say=tell, tick=lambda: None):
    """under(x, y): {"at", "yes"} when the window's own card has an answer at that place, else None. tick: called a few
    times a second while a question waits."""
    while True:
        hand.on.wait()
        for x, y in source(hand.on, tick):
            try:
                a = under(x, y)
            except Exception:
                a = None
            if isinstance(a, dict) and isinstance(a.get("at"), (int, float)) and isinstance(a.get("yes"), bool):
                if not say({"t": "answer", "at": a["at"], "yes": a["yes"]}):
                    lost()
        time.sleep(0.2)
