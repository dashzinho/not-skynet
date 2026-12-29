"""The display, woken before the screen is looked at or worked. Not a tool itself: elements.py and screen.py call
ensure() first.

16 Dec 2026: after some hours with nobody at the PC Windows had switched the display off. A picture of the screen was
then black, and Chrome, which draws nothing for a dark display, told nothing of its pages: every look came back empty,
and a request spoken from across the room ("press play") could not be done. A person would move the mouse a little;
so does this: one pixel to the right and back, the same thing Windows takes from a hand on the mouse. Nothing is
clicked and no key is pressed.

When: only when nobody has touched the mouse or the keyboard for as long as the power plan in use waits before it
switches the display off (so, when it is off by now), or when a picture has just come out black (dark(), again()).
A plan that never switches it off: nothing is done. It is his own input and is noted as such (hands.py), so that the
next step does not take it for theirs. A run that nobody attends never comes here: the tools that call this refuse
such a run before they do."""
import ctypes
import time
from ctypes import wintypes

SETTLE = 1.2            # s: a display takes about this long to show again, and Chrome to draw


class _LII(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class _GUID(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _POWER(ctypes.Structure):
    _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("pct", ctypes.c_ubyte), ("saver", ctypes.c_ubyte), ("life", wintypes.DWORD), ("full", wintypes.DWORD)]


def _guid(text):
    import uuid
    u = uuid.UUID(text)
    return _GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))


def idle_s():
    """Seconds since anyone last touched the mouse or the keyboard, or None."""
    try:
        li = _LII()
        li.cbSize = ctypes.sizeof(_LII)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li)):
            return None
        return ((int(ctypes.windll.kernel32.GetTickCount()) - int(li.dwTime)) & 0xFFFFFFFF) / 1000
    except Exception:
        return None


def off_after():
    """Seconds the power plan in use waits before it switches the display off (0: never), or None when Windows
    does not say."""
    try:
        pp, k = ctypes.WinDLL("powrprof"), ctypes.windll.kernel32
        scheme = ctypes.POINTER(_GUID)()
        if pp.PowerGetActiveScheme(None, ctypes.byref(scheme)):
            return None
        try:
            st, val = _POWER(), wintypes.DWORD()
            on_mains = not k.GetSystemPowerStatus(ctypes.byref(st)) or st.ac != 0
            read = pp.PowerReadACValueIndex if on_mains else pp.PowerReadDCValueIndex
            if read(None, scheme, ctypes.byref(_guid("7516b95f-f776-4464-8c53-06167f40cc99")), ctypes.byref(_guid("3c0bc021-c8a8-4e07-a973-6b14cbcb2b7e")), ctypes.byref(val)):
                return None
            return int(val.value)
        finally:
            k.LocalFree(scheme)
    except Exception:
        return None


def dark(idle, off):
    """Has the display gone dark by now, as far as can be told: nobody touched anything for as long as the plan waits."""
    return bool(off) and idle is not None and idle >= off


def nudge():
    """The mouse one pixel to the right and back: what wakes a display."""
    u = ctypes.windll.user32
    u.mouse_event(0x0001, 1, 0, 0, 0)
    time.sleep(0.05)
    u.mouse_event(0x0001, -1, 0, 0, 0)


def again(sleep=time.sleep, nudge=nudge, note=None):
    """Wakes it whatever the clocks say (a picture has just come out black). Always True."""
    nudge()
    sleep(SETTLE)
    try:
        if note is None:
            import hands
            note = hands.done
        note()
    except Exception:
        pass
    try:
        import steplog
        steplog.note("wake", "display", time.time() - SETTLE, time.time(), ok=True)
    except Exception:
        pass
    return True


def ensure(sleep=time.sleep, idle=idle_s, off=off_after, nudge=nudge, note=None):
    """Wakes the display when it has gone dark. True when it did."""
    if not dark(idle(), off()):
        return False
    return again(sleep, nudge, note)
