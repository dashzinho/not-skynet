"""Prints monitor rectangles as JSON: [{x,y,w,h,primary}]. Used to open the Assistant window on the second screen."""
import ctypes, json
from ctypes import wintypes
out = []
MON = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(wintypes.RECT), ctypes.c_void_p)
def cb(h, dc, r, d):
    r = r.contents
    out.append({"x": r.left, "y": r.top, "w": r.right - r.left, "h": r.bottom - r.top, "primary": r.left == 0 and r.top == 0})
    return 1
ctypes.windll.user32.EnumDisplayMonitors.argtypes = [ctypes.c_void_p, ctypes.c_void_p, MON, ctypes.c_void_p]
ctypes.windll.user32.EnumDisplayMonitors(None, None, MON(cb), None)
print(json.dumps(out))
