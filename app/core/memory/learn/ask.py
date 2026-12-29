"""The brain's own question, in a window of Windows itself: may it read this? The screen shows what there is and what they
picked, but it can only look; what is decided is decided here (__main__.py: ask).

An AI that works the mouse and the keyboard could press Yes as well as they can. So a press only counts when Windows says
that it came from a device and it was on Yes itself: what a program sends is marked as such, and a button pressed without any
input has no origin, also not while they press another one.
Voice access and the on-screen keyboard of Windows count, as they are allowed to stand in for a hand."""
import ctypes
import os
import time

YES, NO, WAIT = 101, 102, 1200          # its buttons, and the ms before Yes can be pressed: nobody agrees to what just jumped up
CREATED, CLICKED, TIMER = 0, 2, 4       # what the window tells (TDN_*)
ENABLE, CANCEL, BY_TIMER, OWN_WIDTH = 0x400 + 111, 0x8, 0x800, 260
HARDWARE = 1
KEYS, POINTS = {0x100, 0x101, 0x104, 0x105}, {0x201, 0x202, 0x203, 0x246, 0x247}       # a key; the left button, a finger or a pen: down and up
PRESS, MOVE = {0x0D, 0x20}, {0x09, 0x25, 0x26, 0x27, 0x28}      # Enter and Space; Tab and the arrows


def origin():
    """Where the input that is being handled now came from (IMO_*): 1 a device, 2 a program, 4 Windows, 0 no input at all."""
    source = (ctypes.c_int * 2)()
    return source[1] if ctypes.windll.user32.GetCurrentInputMessageSource(source) else 0


def pressed(last, key, on_yes, from_, now, by_hand):
    """What the last input was, after one more: [where the press on Yes came from, when, where the last key came from that
    went from one button to another]. By the keyboard they must have gone to Yes themselves: a program can put it there, right
    under their Space. Any other input undoes a press on Yes."""
    moved = from_ if key in MOVE else last[2]
    return [from_, now, moved] if on_yes and (not key or key in PRESS and by_hand(moved)) else [0, 0, moved]


def yes(title, head, text, button, by_hand=lambda from_: from_ == HARDWARE):
    """Whether they pressed Yes with their own hand. None where such a window cannot be shown."""
    if os.name != "nt":
        return None
    from ctypes import wintypes as w
    callback = ctypes.WINFUNCTYPE(ctypes.c_long, w.HWND, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t, ctypes.c_ssize_t)

    class Button(ctypes.Structure):
        _pack_, _fields_ = 1, [("id", ctypes.c_int), ("text", w.LPCWSTR)]

    class Config(ctypes.Structure):
        _pack_, _fields_ = 1, [("size", w.UINT), ("parent", w.HWND), ("instance", w.HINSTANCE), ("flags", ctypes.c_int), ("common", ctypes.c_int),
                               ("title", w.LPCWSTR), ("icon", ctypes.c_void_p), ("head", w.LPCWSTR), ("text", w.LPCWSTR),
                               ("n", w.UINT), ("buttons", ctypes.POINTER(Button)), ("default", ctypes.c_int),
                               ("n_radio", w.UINT), ("radio", ctypes.c_void_p), ("radio_default", ctypes.c_int),
                               ("check", w.LPCWSTR), ("more", w.LPCWSTR), ("more_open", w.LPCWSTR), ("more_shut", w.LPCWSTR),
                               ("foot_icon", ctypes.c_void_p), ("foot", w.LPCWSTR), ("callback", callback), ("data", ctypes.c_ssize_t), ("width", w.UINT)]
    user = ctypes.WinDLL("user32")
    user.SendMessageW.argtypes = [w.HWND, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
    user.SetWindowPos.argtypes = [w.HWND, w.HWND, *[ctypes.c_int] * 4, w.UINT]
    user.SetForegroundWindow.argtypes = [w.HWND]
    user.SetWindowsHookExW.argtypes, user.SetWindowsHookExW.restype = [ctypes.c_int, ctypes.c_void_p, w.HINSTANCE, w.DWORD], ctypes.c_void_p
    user.CallNextHookEx.argtypes, user.CallNextHookEx.restype = [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t], ctypes.c_ssize_t
    user.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
    user.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
    ready, last = [], [0, 0, 0]

    # The window tells of its button only later, when the origin is gone: it is asked for as the input comes in.
    @ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t)
    def comes(code, taken, at):
        if code == 0 and taken and (m := w.MSG.from_address(at)).message in KEYS | POINTS:
            on, key = ctypes.create_unicode_buffer(200), m.message in KEYS and m.wParam
            user.GetWindowTextW(m.hWnd, on, 200)
            last[:] = pressed(last, key, on.value == button, origin(), time.monotonic(), by_hand)
        return user.CallNextHookEx(None, code, taken, at)

    @callback
    def told(window, what, a, b, _):
        if what == CREATED:
            user.SendMessageW(window, ENABLE, YES, 0)
            user.SetWindowPos(window, w.HWND(-1), 0, 0, 0, 0, 0x3)      # (over the others: it is asked for from another window)
            user.SetForegroundWindow(window)
        elif what == TIMER and a >= WAIT and not ready:
            ready.append(1)
            user.SendMessageW(window, ENABLE, YES, 1)
        elif what == CLICKED and a == YES and not (ready and time.monotonic() - last[1] < .5 and by_hand(last[0])):
            return 1                    # (it stays as it is)
        return 0
    both = (Button * 2)(Button(YES, button), Button(NO, "Leave it as it is"))
    config = Config(size=ctypes.sizeof(Config), flags=CANCEL | BY_TIMER, title=title, head=head, text=text, n=2, buttons=both, default=NO,
                    callback=told, width=OWN_WIDTH)
    chosen = ctypes.c_int()
    try:
        show = ctypes.WinDLL("comctl32").TaskDialogIndirect
    except (OSError, AttributeError):
        return None
    hook = user.SetWindowsHookExW(3, ctypes.cast(comes, ctypes.c_void_p), None, ctypes.windll.kernel32.GetCurrentThreadId())
    try:
        return chosen.value == YES if hook and show(ctypes.byref(config), ctypes.byref(chosen), None, None) == 0 else None
    finally:
        user.UnhookWindowsHookEx(hook)


def folder():
    """A folder they pick in the window Windows has for that, or "". It is only pointed at."""
    from tkinter import Tk, filedialog
    top = Tk()
    top.withdraw()
    top.attributes("-topmost", True)
    try:
        return filedialog.askdirectory(parent=top, mustexist=True, title="A folder the brain may read") or ""
    finally:
        top.destroy()
