"""Typing at the cursor, for the tools (typetext.py, undo.py): any character of any language, sent as text and not as
key presses, so the keyboard layout does not matter. Never into a password field."""
import ctypes, time
from ctypes import wintypes

u32 = ctypes.windll.user32
u32.GetForegroundWindow.restype = wintypes.HWND
ULONG_PTR = ctypes.c_size_t


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _U(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


KEYUP, UNICODE = 0x0002, 0x0004
VK = {"enter": 0x0D, "backspace": 0x08, "tab": 0x09, "escape": 0x1B, "delete": 0x2E, "space": 0x20, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
      "home": 0x24, "end": 0x23, "ctrl": 0x11, "shift": 0x10, "alt": 0x12}


def _send(inputs):
    arr = (INPUT * len(inputs))(*inputs)
    return u32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _key(vk=0, scan=0, flags=0):
    return INPUT(type=1, u=_U(ki=KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)))


def units(text):
    """The UTF-16 units of a text, a new line as the Enter key (a character 10 does nothing in most apps)."""
    out = []
    for ch in text.replace("\r\n", "\n"):
        if ch == "\n":
            out.append(("vk", VK["enter"]))
        elif ch == "\t":
            out.append(("vk", VK["tab"]))
        else:
            b = ch.encode("utf-16-le")
            for i in range(0, len(b), 2):
                out.append(("u", int.from_bytes(b[i:i + 2], "little")))
    return out


def held_modifiers():
    return any(u32.GetAsyncKeyState(vk) & 0x8000 for vk in (0x11, 0x12, 0x5B, 0x5C))


STOPPED = ""        # why the last type_text ended before its text did ('' when all of it went in)


def _mine():
    """These were his own keys: the next look at "did they take the keyboard back" must not count them as theirs."""
    try:
        import hands
        hands.mine()
    except Exception:
        pass


# 15 Dec 2026, the first screen benchmark in real windows: "The quick brown fox jumps ..." came out in Windows 11's
# Notepad as "The quick brown pppppppps ......", and was reported as typed. Characters sent as text faster than it
# reads them are all read as the last one. Measured there, four tries each: 24 at once, 8, 4, and one every 4 ms or
# less: never intact; one every 8 ms: intact each time. A browser's fields took 24 at once without a fault.
SLOW = {"notepad.exe": 0.010}                         # seconds after each character, for the apps known to need it


def pace(hwnd):
    """(how many at once, seconds after them) for the app this window belongs to."""
    try:
        import pointed
        app = (pointed.proc_of(hwnd) or "").lower()
    except Exception:
        app = ""
    return (1, SLOW[app]) if app in SLOW else (24, 0.012)


def type_text(text, hwnd=None, stop=None):
    """Types the text. Stops if the window in front changes while it types (he clicked elsewhere): returns how many
    characters went in, as the app counts them for a backspace (a new line is one). Before each chunk of 24 it looks
    again, so nothing goes into a window it did not start in. stop: asked before each chunk too, '' or the reason to
    end here (15 Dec 2026: Escape twice, the mouse taken back). Why it ended early is left in STOPPED."""
    global STOPPED
    STOPPED = ""
    hwnd = hwnd or u32.GetForegroundWindow()
    us, sent, chars = units(text), 0, 0
    at_once, gap = pace(hwnd)
    for i in range(0, len(us), 24):
        if int(u32.GetForegroundWindow() or 0) != int(hwnd or 0):
            STOPPED = "the window in front changed"
            break
        if i and password_focused():      # a Tab in the text, or a click, moved the cursor into a password field: stop
            STOPPED = "the cursor went into a password field"
            break
        why = stop() if stop else ""
        if why:
            STOPPED = why
            break
        chunk = us[i:i + 24]
        for j in range(0, len(chunk), at_once):
            if j and int(u32.GetForegroundWindow() or 0) != int(hwnd or 0):     # (a slow chunk lasts a quarter of a second: looked at all along)
                STOPPED = "the window in front changed"
                break
            batch = []
            for kind, v in chunk[j:j + at_once]:
                if kind == "vk":
                    batch += [_key(vk=v), _key(vk=v, flags=KEYUP)]
                else:
                    batch += [_key(scan=v, flags=UNICODE), _key(scan=v, flags=UNICODE | KEYUP)]
            _send(batch)
            sent += len(chunk[j:j + at_once])
            time.sleep(gap)
        if STOPPED:
            break
    # counted in characters: a pair of surrogates is one backspace
    done = us[:sent]
    chars = sum(1 for k, v in done if k == "vk" or not (0xDC00 <= v <= 0xDFFF))
    _mine()
    return chars


def press(name, n=1):
    vk = VK[name]
    for i in range(0, n, 20):
        k = min(20, n - i)
        _send([x for _ in range(k) for x in (_key(vk=vk), _key(vk=vk, flags=KEYUP))])
        time.sleep(0.01)
    _mine()


# 15 Dec 2026: a batch of steps (batch.py) presses a few combinations by itself. Which ones is decided where the steps
# are read (engine/guard/screenrisk.py, KEYS); this only knows how each key is sent.
MORE_VK = {"plus": 0x6B, "minus": 0x6D, "pageup": 0x21, "pagedown": 0x22, "f2": 0x71, "f5": 0x74}
EXTENDED = 0x0001                                     # the arrows and their block, so that they are not the number pad's
_EXT = {"left", "up", "right", "down", "home", "end", "pageup", "pagedown"}


def combo_keys(name):
    """[(virtual key, flags)] of "ctrl+s", "shift+tab", "alt+f", "f5", "pagedown"; KeyError for a key not known here."""
    out = []
    for p in str(name).lower().split("+"):
        vk = VK.get(p) or MORE_VK.get(p) or (ord(p.upper()) if len(p) == 1 and p.isascii() and p.isalnum() else None)
        if vk is None or p in ("backspace", "delete", "space"):
            raise KeyError(name)
        out.append((vk, EXTENDED if p in _EXT else 0))
    return out


def combo(name):
    """Presses the keys of a combination, down in their order and up in the other."""
    ks = combo_keys(name)
    _send([_key(vk=v, flags=f) for v, f in ks] + [_key(vk=v, flags=f | KEYUP) for v, f in reversed(ks)])
    time.sleep(0.01)
    _mine()


def backspace(n):
    press("backspace", max(0, int(n)))


def password_focused():
    """Is the cursor in a password field? (True also means: do not type, do not read.) False when it cannot be told."""
    try:
        import pointed as T
        a, U = T.uia()
        if a is None:
            return False
        return T.is_password(a.GetFocusedElement())
    except Exception:
        return False
