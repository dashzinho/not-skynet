"""Closes an app that was started only to look something up (appkit.py looked). Run by itself, with the mark that says so:

  leave.py MARK

The mark is touched by every further look and removed by a command that does something. Once it has been left alone for a
while the app's windows are asked to close, as their X does (it may still ask to save, or go to the tray): never by force.
It stays open when the person has taken it up: brought to the front meanwhile, used while it is in front (the mouse in its
window, or a key), or docked on the screen."""
import json, os, sys, time

AFTER = 40              # seconds without another look
USED = 3                # seconds of use that make it theirs


class Hand:
    """what the person does with these windows, asked once a second: "up" (brought to the front since), "used", or ''"""

    def __init__(self):
        self.front = self.last = self.at = None

    def look(self):
        """(the window in front, the time of the last key or mouse, where the pointer is, is it in that window)"""
        import ctypes
        from ctypes import wintypes as W

        class Last(ctypes.Structure):
            _fields_ = [("size", W.UINT), ("time", W.DWORD)]
        u, at, r, last = ctypes.windll.user32, W.POINT(), W.RECT(), Last(8, 0)
        u.GetForegroundWindow.restype = W.HWND
        h = u.GetForegroundWindow()
        u.GetLastInputInfo(ctypes.byref(last)); u.GetCursorPos(ctypes.byref(at)); u.GetWindowRect(W.HWND(h), ctypes.byref(r))
        return h, last.time, (at.x, at.y), r.left <= at.x < r.right and r.top <= at.y < r.bottom

    def __call__(self, windows):
        h, last, at, within = self.look()
        front, before, moved, touched = h in windows, self.front, self.at is not None and at != self.at, self.last is not None and last != self.last
        self.front, self.last, self.at = front, last, at
        if front and before is False:
            return "up"
        return "used" if front and touched and (within or not moved) else ""          # (the mouse on its way elsewhere is no use of it)


def docked(windows):
    import notskynet_paths as P
    sys.path.insert(0, os.path.join(P.ABILITIES, "pc"))
    import dock
    return any(e.get("hwnd") in windows for e in dock.load())


def ask_to_close(windows):
    import ctypes
    for h in windows:
        ctypes.windll.user32.PostMessageW(ctypes.wintypes.HWND(h), 0x0010, 0, 0)        # WM_CLOSE


def wait(mark, windows_of, in_hand=None, docked=docked, close=ask_to_close, sleep=time.sleep, now=time.time):
    """what came of it: closed, wanted (a command took it up), theirs (the person did), gone (it is closed already)"""
    used, in_hand = 0, in_hand or Hand()
    while True:
        sleep(1)
        try:
            at = os.path.getmtime(mark)
        except OSError:
            return "wanted"
        windows = windows_of()
        hand = in_hand(windows) if windows else ""
        used += USED if hand == "up" else bool(hand)
        over = now() - at >= AFTER
        if used >= USED or (over and windows and docked(windows)):
            why = "theirs"
        elif over:
            why = "closed" if windows else "gone"
        else:
            continue
        try:
            os.remove(mark)                      # (taken up in this very second: then it is not there any more)
        except OSError:
            return "wanted"
        if why == "closed":
            close(windows)
        return why


if __name__ == "__main__":
    import ctypes.wintypes  # noqa: F401
    import appkit as K
    with open(sys.argv[1], encoding="utf-8") as f:
        process = json.load(f)["process"]
    name, came = os.path.basename(sys.argv[1]).rsplit(".", 1)[0], "error"
    try:
        came = wait(sys.argv[1], lambda: [h for h, _ in K.top_windows(K.pids_of(process))])
    finally:
        if os.path.exists(sys.argv[1]):
            os.remove(sys.argv[1])               # (a mark nobody watches would keep the next one from being made)
        K._log(name, {"cmd": "leave", "came": came})
