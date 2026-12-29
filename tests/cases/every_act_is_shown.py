"""19 Dec 2026: a real mouse click was announced by a small ring where it would land, but most of what he does on a
screen is not a mouse click: a button pressed, a box ticked, a field filled through the app's own way. Those happened
with nothing to see. Every act now shows the same ring where it happens (hands.acting), beside the act and never
holding it, only when the thing is really what lies at that spot, and no picture he takes of the screen sees it."""
import os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PC = os.path.join(ROOT, "app", "features", "abilities", "pc")


def run(check):
    sys.path.insert(0, PC)
    import hands as H
    keep = H.settings
    world = {"settings": {}}
    H.settings = lambda: world["settings"]
    try:
        seen = []
        ok = H.acting(640, 360, show=lambda x, y, ms: seen.append((x, y, ms)), wait=True)
        check("an act that is no mouse click shows the ring where it happens, for the same third of a second", ok is True and seen == [(640, 360, H.MARK_MS)], str(seen))

        def slow(x, y, ms):
            time.sleep(0.4)
            seen.append("late")
        t0 = time.time()
        H.acting(10, 20, show=slow)
        took = time.time() - t0
        check("it is shown beside the act: the act never waits for it", took < 0.15 and "late" not in seen, f"{took:.3f}")

        def broken(x, y, ms):
            raise OSError("no window")
        check("a ring that cannot be shown changes nothing", H.acting(10, 20, show=broken, wait=True) is True, "")
        world["settings"] = {"clickMarker": False}
        n = len(seen)
        check("the setting that turns the click's ring off turns this one off", H.acting(10, 20, show=lambda *a: seen.append(a), wait=True) is False and len(seen) == n, "")
        world["settings"] = {}

        import elements as E
        calls = []
        real = H.acting
        H.acting = lambda x, y, **k: calls.append((x, y)) or True

        class W:
            def __init__(self, top):
                self.top = top

            def on_top(self, it, x, y):
                return self.top
        it = {"name": "Save", "rect": (100, 200, 180, 230), "offscreen": False}
        a = E.show_act(W(True), it)
        b = E.show_act(W(False), it)
        c = E.show_act(W(True), dict(it, offscreen=True))
        d = E.show_act(W(True), dict(it, rect=(0, 0, 0, 0)))
        e = E.show_act(object(), it)
        H.acting = real
        check("the ring is at the middle of the thing, and only when the thing is what lies there: not for one covered by another window, scrolled away, with no place, or in a world that cannot tell",
              a is True and calls == [(140, 215)] and not (b or c or d or e), str([a, b, c, d, e, calls]))
    finally:
        H.settings = keep
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    el, ba, ha = src("app", "features", "abilities", "pc", "elements.py"), src("app", "features", "abilities", "pc", "batch.py"), src("app", "features", "abilities", "pc", "hands.py")
    check("a press, alone or among the steps of a batch, a field filled and a slider set all go through it",
          "show_act(w, it)" in el and ba.count("E.show_act(w, it)") >= 3, str(ba.count("E.show_act(w, it)")))
    check("no picture he takes of the screen sees the ring", "SetWindowDisplayAffinity" in ha.split("def _show")[1].split("def mark")[0], "")
    # 21 Dec 2026: since the ring came (19 Dec), a press took 0.49 s to settle where it took 0.2 s: the ring's window
    # stood on a thread that slept and answered no message, and the next look at the window (UI Automation asks every
    # window of the process) waited the ring's whole third of a second. The ring's thread answers while it shows.
    import ctypes, threading
    from ctypes import wintypes
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    tid, found = [], []
    def ring():
        tid.append(k.GetCurrentThreadId())
        H._show(-200, -200, 900)                     # (off every screen: nothing of it is seen)
    t = threading.Thread(target=ring, daemon=True); t.start()
    t0 = time.time()
    while time.time() - t0 < 2 and not found:
        time.sleep(0.02)
        if tid:
            cb = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(lambda h, _: found.append(h) or True)
            u.EnumThreadWindows(wintypes.DWORD(tid[0]), cb, 0)
    res = ctypes.c_size_t()
    u.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM, wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
    a = time.time(); answered = bool(found) and bool(u.SendMessageTimeoutW(found[0], 0, 0, 0, 2, 300, ctypes.byref(res))); took = time.time() - a
    t.join(3)
    check("while the ring shows, its window answers at once: the look after a press does not wait for it", answered and took < 0.15, f"window {bool(found)}, answered {answered} in {took:.3f} s")
