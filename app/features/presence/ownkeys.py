"""Whose keys were the last ones? Windows counts the keys a program sends as input like any other, so a WhatsApp note typed
while the person was out made them "at the PC" for five minutes: the next thing was said to an empty room, and a day out
fell into pieces. Whatever sends real keys marks it here, and activity.py leaves those out when it says how long the
person has touched nothing.

    with ownkeys.typing(): ...        around the keys        ownkeys.marked(f)     the same around every call of f

The mark holds two moments: the last input that was the person's, and until when input is his. Any input later than that
is theirs, so a touch right after his keys, or between two bursts of them, counts at once; a mouse that moved during a
burst counts too. A key of theirs in the middle of one, a second or two, cannot be told apart and counts with their next."""
import contextlib, ctypes, functools, json, time
from ctypes import wintypes
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("live", "own-keys.json")
SLACK = 0.3              # s: his last key may be counted a little after he noted the time
MOST = 60                # s: a burst that never ended (the tool was stopped in the middle) is over after this


class _LII(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def last_input():
    """When the last key or mouse input was, anyone's."""
    li = _LII(ctypes.sizeof(_LII), 0)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li))
    return time.time() - ((ctypes.windll.kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF) / 1000


def cursor():
    pt = wintypes.POINT()
    return (pt.x, pt.y) if ctypes.windll.user32.GetPhysicalCursorPos(ctypes.byref(pt)) else None


def persons(last, mark):
    """When the person's own last input was. last: anyone's; mark: what was noted around his keys, if anything."""
    return mark["person"] if mark and mark["person"] < last <= mark["until"] + SLACK else last


def person_last():
    last = last_input()                          # (before the mark is read: his keys come after it was written)
    try:
        with open(FILE, encoding="utf-8") as f:
            mark = json.load(f)
        return persons(last, {k: float(mark[k]) for k in ("person", "until")})
    except (OSError, ValueError, KeyError, TypeError):
        return last


def person_idle():
    """Seconds since the person touched a key or the mouse."""
    return max(0.0, time.time() - person_last())


@contextlib.contextmanager
def typing():
    person = at = None
    try:                                         # (a mark that cannot be written never stops the typing)
        person, at = person_last(), cursor()
        P.write_kept(FILE, {"person": person, "until": time.time() + MOST})
    except Exception:
        pass
    try:
        yield
    finally:
        try:
            now = time.time()
            if person is not None:
                P.write_kept(FILE, {"person": person if cursor() == at else now, "until": now})
        except Exception:
            pass


def marked(f):
    @functools.wraps(f)
    def run(*a, **k):
        with typing():
            return f(*a, **k)
    return run
