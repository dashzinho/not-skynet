"""An app can keep a window nobody sees, just over its own, to catch its clicks (chat apps built on a web view do). When
this screen comes between the two, that sheet lies over it: the screen looks well, and no click reaches it. Its place is
right over its own window, so there it goes back, whichever of the two this screen stands on."""
import ctypes
from ctypes import wintypes

NEAR = 24                       # pixels a sheet's edges may lie inside those of its window
KEEP = 0x0010 | 0x0002 | 0x0001 | 0x4000        # not activated, not moved, not sized, not waited for


def torn(order, us):
    """order: the windows from the top, each (handle, (left, top, right, bottom), is it a sheet). [(sheet, its window)] of
    those with `us` between them."""
    at = next((i for i, w in enumerate(order) if w[0] == us), None)
    if at is None:
        return []
    out = []
    for i, (h, r, sheet) in enumerate(order):
        if not sheet:
            continue
        its = [j for j, (_, w, s) in enumerate(order) if not s and j != at
               and all(0 <= d <= NEAR for d in (r[0] - w[0], r[1] - w[1], w[2] - r[2], w[3] - r[3]))]
        if its and all((i < at) != (j < at) for j in its):
            out.append((h, order[its[0]][0]))
    return out


def _windows(u32):
    """What is visible, from the top."""
    out, h = [], u32.GetTopWindow(None)
    while h and len(out) < 500:
        if u32.IsWindowVisible(h) and not u32.IsIconic(h):
            r, ex = wintypes.RECT(), u32.GetWindowLongW(h, -20)
            u32.GetWindowRect(h, ctypes.byref(r))
            alpha, flags = ctypes.c_ubyte(255), wintypes.DWORD()
            sheet = bool(ex & 0x80000 and not ex & 0x20 and u32.GetLayeredWindowAttributes(h, None, ctypes.byref(alpha), ctypes.byref(flags))
                         and flags.value & 2 and alpha.value == 0)
            if r.right - r.left > 40 and r.bottom - r.top > 40:
                out.append((h, (r.left, r.top, r.right, r.bottom), sheet))
        h = u32.GetWindow(h, 2)
    return out


def mend(us, log=lambda m: None):
    """Every sheet this screen (its handle) has come between goes back over its own window. How many there were."""
    u32 = ctypes.WinDLL("user32")
    for f in (u32.GetTopWindow, u32.GetWindow):
        f.restype = wintypes.HWND
    u32.GetTopWindow.argtypes, u32.GetWindow.argtypes = [wintypes.HWND], [wintypes.HWND, wintypes.UINT]
    u32.GetWindowLongW.argtypes, u32.IsWindowVisible.argtypes, u32.IsIconic.argtypes = [wintypes.HWND, ctypes.c_int], [wintypes.HWND], [wintypes.HWND]
    u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    u32.GetLayeredWindowAttributes.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(wintypes.DWORD)]
    u32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]
    done = torn(_windows(u32), us)
    for sheet, its in done:
        over = u32.GetWindow(its, 3)                 # (the one just over its window; none: the top)
        if over != sheet:
            u32.SetWindowPos(sheet, over, 0, 0, 0, 0, KEEP)
    if done:
        log(f"{len(done)} sheet(s) of other apps put back over their own window")
    return len(done)
