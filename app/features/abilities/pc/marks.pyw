"""Boxes with a number and a few words, drawn over one window to show where something is: "show me where the History tab
is". Started by elements.py show with a file that says what to draw; it takes no click, no key and no focus, follows
the window when that is moved, and goes when its time is up, when the window is closed, hidden or no longer in front, or
when the next ones are drawn. Screenshots do not see it. (15 Dec 2026.)"""
import ctypes
import json
import os
import sys
import time
from ctypes import wintypes

from PIL import Image, ImageChops, ImageDraw, ImageFont

VP, BLUE, DARK = ctypes.c_void_p, (64, 196, 255, 255), (6, 32, 44, 255)


def draw(J):
    """(picture, left, top on the screen): the boxes and their words, clear everywhere else."""
    size = max(16, int(17 * J.get("scale", 1)))
    try:
        font = ImageFont.truetype("segoeuib.ttf", size)
    except OSError:
        font = ImageFont.load_default()
    X0, Y0, X1, Y1 = J["screen"]
    todo = []
    for i, m in enumerate(J["marks"]):
        a, b, d, e = m["rect"]
        a, b, d, e = max(X0, a - 6), max(Y0, b - 6), min(X1, d + 6), min(Y1, e + 6)
        words = (f"{i + 1}  " if len(J["marks"]) > 1 else "") + m["text"]
        t = font.getbbox(words)
        w, k = int(t[2]) + 24, int(t[3]) + 14
        px, py = max(X0 + 4, min(a, X1 - w - 4)), e + 8
        if py + k > Y1 - 4:
            py = max(Y0 + 4, b - 8 - k)
        for _, _, q in todo:                             # (never over the words of the one before)
            if px < q[2] and q[0] < px + w and py < q[3] and q[1] < py + k:
                py = q[3] + 4
        todo.append(((a, b, d, e), words, (px, py, px + w, py + k)))
    l, t = min(min(r[0], q[0]) for r, _, q in todo), min(min(r[1], q[1]) for r, _, q in todo)
    r_, b_ = max(max(r[2], q[2]) for r, _, q in todo) + 2, max(max(r[3], q[3]) for r, _, q in todo) + 2
    im = Image.new("RGBA", (r_ - l, b_ - t), (0, 0, 0, 0))
    g = ImageDraw.Draw(im)
    for r, words, q in todo:
        g.rounded_rectangle([r[0] - l, r[1] - t, r[2] - l, r[3] - t], 8, outline=BLUE, width=4)
    for r, words, q in todo:
        g.rounded_rectangle([q[0] - l, q[1] - t, q[2] - l, q[3] - t], 8, fill=BLUE)
        g.text((q[0] - l + 12, q[1] - t + 5), words, font=font, fill=DARK)
    return im, l, t


def main(spec):
    with open(spec, encoding="utf-8") as f:
        J = json.load(f)
    try:
        os.remove(spec)
    except OSError:
        pass
    u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    try:
        u.SetProcessDpiAwarenessContext(VP(-4))
    except Exception:
        pass
    u.GetForegroundWindow.restype = wintypes.HWND
    u.CreateWindowExW.restype = u.GetDC.restype = g.CreateCompatibleDC.restype = g.CreateDIBSection.restype = g.SelectObject.restype = VP
    u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, VP, VP, VP, VP]
    u.GetDC.argtypes, u.DestroyWindow.argtypes, g.CreateCompatibleDC.argtypes = [VP], [VP], [VP]
    u.ShowWindow.argtypes, u.SetWindowDisplayAffinity.argtypes = [VP, ctypes.c_int], [VP, wintypes.DWORD]
    u.SetWindowPos.argtypes = [VP, VP, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    u.UpdateLayeredWindow.argtypes = [VP, VP, VP, VP, VP, VP, wintypes.DWORD, VP, wintypes.DWORD]
    g.CreateDIBSection.argtypes, g.SelectObject.argtypes = [VP, VP, wintypes.UINT, VP, VP, wintypes.DWORD], [VP, VP]
    import hands                                         # (the two structures of its click marker)
    hw = wintypes.HWND(J["hwnd"])

    def place():
        r = wintypes.RECT()
        return (r.left, r.top, r.right, r.bottom) if u.IsWindowVisible(hw) and not u.IsIconic(hw) and u.GetWindowRect(hw, ctypes.byref(r)) else None
    home = place()
    if not home:
        return
    im, x, y = draw(J)
    W, H = im.size
    r, gr, b, a = im.split()
    px = Image.merge("RGBA", [ImageChops.multiply(c, a) for c in (b, gr, r)] + [a]).tobytes()
    # layered, click-through, topmost, no taskbar button, never activated; WS_POPUP
    h = u.CreateWindowExW(0x80000 | 0x20 | 0x8 | 0x80 | 0x08000000, "STATIC", None, 0x80000000, x, y, W, H, None, None, None, None)
    if not h:
        return
    if os.environ.get("NOTSKYNET_MARKS_SEEN") != "1":
        u.SetWindowDisplayAffinity(h, 0x11)              # (not in a screenshot: he would take it for part of the window)
    sdc = u.GetDC(None)
    dc, bits = g.CreateCompatibleDC(sdc), VP()
    bi = hands._BMI(ctypes.sizeof(hands._BMI), W, -H, 1, 32, 0, 0, 0, 0, 0, 0)
    dib = g.CreateDIBSection(dc, ctypes.byref(bi), 0, ctypes.byref(bits), None, 0)
    if not dib or not bits.value:
        return
    ctypes.memmove(bits, px, len(px))
    g.SelectObject(dc, dib)
    blend = hands._BLEND(0, 0, 255, 1)
    u.UpdateLayeredWindow(h, sdc, ctypes.byref(wintypes.POINT(x, y)), ctypes.byref(wintypes.SIZE(W, H)), dc, ctypes.byref(wintypes.POINT(0, 0)), 0, ctypes.byref(blend), 2)
    u.ShowWindow(h, 4)                                   # shown without being activated
    end, was, msg = time.time() + J["seconds"], home, wintypes.MSG()
    while time.time() < end:
        while u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
            u.DispatchMessageW(ctypes.byref(msg))
        now = place()
        try:
            with open(J["now"], encoding="utf-8") as f:
                latest = f.read().strip()
        except OSError:
            latest = J["id"]
        if not now or (now[2] - now[0], now[3] - now[1]) != (home[2] - home[0], home[3] - home[1]) or latest != J["id"] or int(u.GetForegroundWindow() or 0) not in (0, J["hwnd"]):
            break
        if now != was:
            was = now
            u.SetWindowPos(h, None, x + now[0] - home[0], y + now[1] - home[1], 0, 0, 0x1 | 0x4 | 0x10)
        time.sleep(0.05)
    u.DestroyWindow(h)


if __name__ == "__main__":
    main(sys.argv[1])
