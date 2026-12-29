"""Escape twice = stop. While Assistant is speaking, working or using the mouse and keyboard, pressing Escape twice
within 0.6 s stops him, the way a spoken "stop" does (the app decides: with nothing of his going on, nothing
happens). Settings: "escapeStop": false turns it off (read when the app starts). Run by the activity watcher
(features/presence/activity.py), which is always there and is the app's own (it has the key of this run; no tool has).

15 Dec 2026: a wrong click sequence could only be stopped by voice, and a voice is slow while a mouse is moving.

How the key is seen, and what is not done:
- Windows is asked to send this program a copy of keyboard input (Raw Input, a message-only window). It is NOT a
  keyboard hook and not a hot key: a copy cannot hold a key back or slow it, so Escape reaches the app they are in
  exactly as before, and so does every other key.
- Of each copy one number is read, the key's code, and compared with Escape's (27). Any other key ends there: it is
  not counted, not timed, not kept, not logged, and never leaves raw_keys(). Nothing typed can be rebuilt from what
  this program holds: it holds the time of the last Escape and whether Escape is down.
- Only a key from a real keyboard counts. One sent by a program (Assistant's own `typetext.py key escape` included)
  arrives without a device and is ignored. A held Escape is one press, however long it repeats."""
import ctypes, os, threading, time
from ctypes import wintypes

VK_ESCAPE = 0x1B
WITHIN = 0.6
ACTING = 20           # s: a tool of his clicked or typed this recently (state/hands.json): leave it the mark to stop at


class Twice:
    """The second press of Escape within WITHIN seconds of the first. Nothing but Escape changes anything here."""

    def __init__(self, within=WITHIN):
        self.within, self.last, self.down = within, None, False

    def key(self, vk, down, t, physical=True):
        if vk != VK_ESCAPE:
            return False                      # (not looked at any further)
        if not physical:
            return False                      # a program's Escape, his own included
        if not down:
            self.down = False
            return False
        if self.down:
            return False                      # held down: its repeats are one press
        self.down = True
        if self.last is not None and 0 <= t - self.last <= self.within:
            self.last = None                  # a third press begins again: one stop for one double press
            return True
        self.last = t
        return False


def watch(source, fire, clock=time.monotonic):
    """source gives (key code, down?, from a real keyboard?) for each key event; fire() on a double Escape."""
    tw = Twice()
    for vk, down, physical in source:
        if tw.key(vk, down, clock(), physical):
            try:
                fire()
            except Exception:
                pass


# ---------------- Windows: a copy of keyboard input (Raw Input) ----------------
class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [("usUsagePage", wintypes.USHORT), ("usUsage", wintypes.USHORT), ("dwFlags", wintypes.DWORD), ("hwndTarget", wintypes.HWND)]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [("dwType", wintypes.DWORD), ("dwSize", wintypes.DWORD), ("hDevice", wintypes.HANDLE), ("wParam", wintypes.WPARAM)]


class RAWKEYBOARD(ctypes.Structure):
    _fields_ = [("MakeCode", wintypes.USHORT), ("Flags", wintypes.USHORT), ("Reserved", wintypes.USHORT), ("VKey", wintypes.USHORT),
                ("Message", wintypes.UINT), ("ExtraInformation", wintypes.ULONG)]


class RAWKEY(ctypes.Structure):
    _fields_ = [("header", RAWINPUTHEADER), ("keyboard", RAWKEYBOARD)]


def raw_keys():
    """Escape's presses and releases, as (27, down?, from a real keyboard?), for as long as this thread lives. Every
    other key is dropped here, unread but for its code. Ends at once (nothing given) when Windows refuses."""
    VP = ctypes.c_void_p
    u = ctypes.WinDLL("user32")                # its own, so the types set here are nobody else's
    u.CreateWindowExW.restype = VP
    u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, VP, VP, VP, VP]
    u.RegisterRawInputDevices.argtypes = [VP, wintypes.UINT, wintypes.UINT]
    u.GetRawInputData.restype = wintypes.UINT
    u.GetRawInputData.argtypes = [VP, wintypes.UINT, VP, VP, wintypes.UINT]
    u.GetMessageW.argtypes = [VP, VP, wintypes.UINT, wintypes.UINT]
    u.DispatchMessageW.argtypes = [VP]
    u.DestroyWindow.argtypes = [VP]
    hwnd = u.CreateWindowExW(0, "STATIC", None, 0, 0, 0, 0, 0, VP(-3), None, None, None)      # -3: a window for messages only, never on any screen
    if not hwnd:
        return
    # the keyboard (usage page 1, usage 6); 0x100: also while another program is in front
    dev = RAWINPUTDEVICE(1, 6, 0x100, hwnd)
    if not u.RegisterRawInputDevices(ctypes.byref(dev), 1, ctypes.sizeof(RAWINPUTDEVICE)):
        u.DestroyWindow(hwnd)
        return
    try:
        msg, raw = wintypes.MSG(), RAWKEY()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x00FF:                                     # WM_INPUT
                size = wintypes.UINT(ctypes.sizeof(RAWKEY))
                got = u.GetRawInputData(VP(msg.lParam), 0x10000003, ctypes.byref(raw), ctypes.byref(size), ctypes.sizeof(RAWINPUTHEADER))
                esc = got not in (0, 0xFFFFFFFF) and raw.header.dwType == 1 and raw.keyboard.VKey == VK_ESCAPE
                down, real = not (raw.keyboard.Flags & 1), bool(raw.header.hDevice)
                ctypes.memset(ctypes.byref(raw), 0, ctypes.sizeof(RAWKEY))     # the copy is wiped, whatever key it was
                if esc:
                    yield VK_ESCAPE, down, real
            u.DispatchMessageW(ctypes.byref(msg))                         # (Windows tidies the copy up itself)
    finally:
        u.DestroyWindow(hwnd)


def stop(P):
    """Escape was pressed twice. A tool of his that is clicking or typing right now is left a mark it obeys before
    its next step (app/features/abilities/pc/hands.py reads state/hands.stop); the app is told, and stops what he is saying and
    doing if anything is."""
    try:
        if time.time() - os.path.getmtime(P.data("hands.json")) < ACTING:
            with open(P.data("hands.stop"), "w") as f:
                f.write(str(int(time.time())))
    except OSError:
        pass
    P.call_app("/orbcmd", {"c": "stop", "s": "esc"}, timeout=2)


def start(P, source=None):
    """Watch on a thread of its own. False (and nothing is asked of Windows) when the setting turns it off."""
    try:
        if (P.settings() or {}).get("escapeStop", True) is False:
            return False
    except Exception:
        pass
    threading.Thread(target=lambda: watch(source() if source else raw_keys(), lambda: stop(P)), daemon=True).start()
    return True
