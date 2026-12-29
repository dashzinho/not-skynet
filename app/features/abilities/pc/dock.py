"""Their apps on Assistant's screen ("dock Spotify", "put Chrome and WhatsApp on your screen", "take Spotify off"): the
app's own window is placed over the free part of the screen, beside the brain, and put back where it was when they are
done. It is the real app (their logins, their keyboard and mouse), not a copy of it: nothing is re-parented or drawn
over, so every app works, and closing Assistant leaves it as an ordinary window.

    dock.py put APP [APP ...] [--off APP ... | --off others]
                                  place these apps on the screen (up to three, side by side), the --off ones going back
                                  first. An app that is not running is opened, and docks itself when its window is there
                                  (the answer comes at once: nothing to wait for).
    dock.py only APP [APP ...]    these on the screen and nothing else: what else is docked goes back
    dock.py off [--asleep] [APP ...]
                                  put them back where they were (no name: all of them); --asleep: minimised, out of sight
    dock.py back [APP ...|all]    to the back of the space: the window is minimised, and a still picture of it floats far
                                  off (no name: the one on top). It stays docked.
    dock.py front [APP ...|all]   from the back into their place again (no name: the one sent back last). What has no
                                  room beside them goes to the back
    dock.py put|front APP [APP ...] --back [APP ...]
                                  the last ones to the back first (no name: the one on top)
    dock.py close APP             close the app itself (it may still ask to save: that is said)
    dock.py list                  what is on the screen now
    dock.py fit                   into the free part of the screen again, when that has changed
    dock.py raise                 over the screen again, without taking the keyboard (the screen calls it after it comes forward)
Prints one sentence to say; ends with 1 when nothing of what was asked could be done. State: <state>/docked.json. One at the back has
"away", "back" (when it was sent there) and "from" (where it lay: parts of the screen's window), and its picture is
depth/<hwnd>.jpg, when there is one."""
import ctypes, json, os, re, subprocess, sys, threading, time, zlib
from ctypes import wintypes
import notskynet_paths as P  # noqa: E402

if sys.stdout:                                       # (the screen itself, which has no output, uses this file too)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
u32, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
try:
    u32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))          # real pixels on every monitor
except Exception:
    pass
FILE = P.data("docked.json")
MARKS = P.data("docked-marks.json")                  # the windows Windows was told are full screen (mark(), below)
MAX = 3
STAGE_TITLE = "Assistant stage"
# what people call an app -> part of its process name. A name that is not here is looked for in process names, then in titles (called()).
ALIAS = {"whatsapp": "whatsapp", "spotify": "spotify", "music": "spotify", "chrome": "chrome", "google chrome": "chrome", "edge": "msedge", "tradingview": "tradingview",
         "trading view": "tradingview", "discord": "discord", "vs code": "code", "vscode": "code", "visual studio code": "code", "code": "code",
         "explorer": "explorer", "files": "explorer", "file explorer": "explorer",
         "notepad": "notepad", "stremio": "stremio", "stremio-shell-ng": "stremio", "steam": "steam", "teams": "teams", "word": "winword", "excel": "excel", "outlook": "outlook",
         "firefox": "firefox", "windows terminal": "windowsterminal", "telegram": "telegram", "slack": "slack", "obsidian": "obsidian",
         "claude": "claude", "claude desktop": "claude", "claude app": "claude", "powerpoint": "powerpnt", "calculator": "calculator", "settings": "systemsettings"}
# one program that has the windows of many apps (every Store app's frame; File Explorer is also the taskbar): there a
# window belongs to an app only by itself, never by its program
STORE = "applicationframehost.exe"
SHARED = (STORE, "explorer.exe")
SW_SHOWNOACTIVATE, SW_SHOWMINNOACTIVE, SW_SHOWMAXIMIZED = 4, 7, 3
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE, SWP_ASYNC = 0x0001, 0x0002, 0x0004, 0x0010, 0x4000


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class PLACEMENT(ctypes.Structure):
    _fields_ = [("length", wintypes.UINT), ("flags", wintypes.UINT), ("showCmd", wintypes.UINT), ("ptMin", wintypes.POINT), ("ptMax", wintypes.POINT), ("rc", RECT)]


class MONITOR(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("rc", RECT), ("work", RECT), ("flags", wintypes.DWORD)]


u32.GetForegroundWindow.restype = wintypes.HWND
u32.SetForegroundWindow.argtypes = [wintypes.HWND]
u32.FindWindowW.restype = wintypes.HWND
u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
for f in ("IsWindowVisible", "IsWindow", "IsIconic", "IsZoomed", "IsHungAppWindow"):
    getattr(u32, f).argtypes = [wintypes.HWND]
u32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
u32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
u32.GetWindow.restype = wintypes.HWND
u32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
u32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
u32.GetWindowPlacement.argtypes = [wintypes.HWND, ctypes.POINTER(PLACEMENT)]
u32.SetWindowPlacement.argtypes = [wintypes.HWND, ctypes.POINTER(PLACEMENT)]
ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)          # (BOOL: with c_bool a "stop here" is not heard, 25 Dec 2026)
u32.EnumWindows.argtypes = [ENUM, wintypes.LPARAM]
u32.ShowWindow.argtypes = u32.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
u32.WindowFromPoint.argtypes, u32.WindowFromPoint.restype = [wintypes.POINT], wintypes.HWND
u32.GetAncestor.argtypes, u32.GetAncestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
u32.MonitorFromPoint.argtypes, u32.MonitorFromPoint.restype = [wintypes.POINT, wintypes.DWORD], wintypes.HMONITOR
u32.MonitorFromWindow.argtypes, u32.MonitorFromWindow.restype = [wintypes.HWND, wintypes.DWORD], wintypes.HMONITOR
u32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITOR)]
MONITORS = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM)
u32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.c_void_p, MONITORS, wintypes.LPARAM]
u32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
u32.GetAsyncKeyState.restype = ctypes.c_short
u32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
u32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
k32.CreateMutexW.argtypes, k32.CreateMutexW.restype = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE
k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
k32.ReleaseMutex.argtypes = k32.CloseHandle.argtypes = [wintypes.HANDLE]
try:
    dwm = ctypes.WinDLL("dwmapi")
    dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
except OSError:
    dwm = None


def cloaked(h):
    """Hidden by Windows though "visible" (a background app window, another virtual desktop): never one to move."""
    if not dwm:
        return False
    v = wintypes.DWORD(0)
    return dwm.DwmGetWindowAttribute(h, 14, ctypes.byref(v), ctypes.sizeof(v)) == 0 and v.value != 0


def pid_of(h):
    pid = wintypes.DWORD(); u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    return pid.value


def proc_name(pid):
    try:
        import psutil
        return psutil.Process(pid).name().lower()
    except Exception:
        return ""


def age(pid):
    """How many seconds a program has been running; 0 when that cannot be known."""
    try:
        import psutil
        return time.time() - psutil.Process(pid).create_time()
    except Exception:
        return 0


def log(msg):
    """Into the screen's own log: what the half of this tool that answers nobody has to say (put --wait)."""
    try:
        with open(P.data("stage.log"), "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} docking: {msg}\n")
    except OSError:
        pass


class locked:
    """One run at a time reads, moves and writes (25 Dec 2026: a page that opened during "undock" put the app back on
    the screen, and the old list over the new one). After `wait` seconds it goes on all the same: an app that hangs
    in the other run must not stop this one. `with` gives whether it was had."""
    def __init__(self, what="", wait=5.0):
        self.name, self.ms = f"AssistantDock{what}-{zlib.crc32(FILE.lower().encode('utf-8')):08x}", int(wait * 1000)

    def __enter__(self):
        self.h = k32.CreateMutexW(None, False, self.name)
        self.got = bool(self.h) and k32.WaitForSingleObject(self.h, self.ms) in (0, 0x80)      # (0x80: the run that had it was killed)
        return self.got

    def __exit__(self, *_):
        if self.got:
            k32.ReleaseMutex(self.h)
        if self.h:
            k32.CloseHandle(self.h)


# ---------------- where things are ----------------
def rect(h):
    r = RECT(); u32.GetWindowRect(h, ctypes.byref(r))
    return [r.left, r.top, r.right, r.bottom]


def edges(h):
    """How far the window reaches beyond what one sees of it, on each side: Windows gives most windows an invisible
    border, and an app placed without counting it leaves a strip of the screen free."""
    f = RECT()
    if not dwm or dwm.DwmGetWindowAttribute(h, 9, ctypes.byref(f), ctypes.sizeof(f)) != 0:
        return [0, 0, 0, 0]
    r = rect(h)
    d = [f.left - r[0], f.top - r[1], r[2] - f.right, r[3] - f.bottom]
    return d if all(0 <= v <= 40 for v in d) else [0, 0, 0, 0]


def seen_rect(h):
    r, d = rect(h), edges(h)
    return [r[0] + d[0], r[1] + d[1], r[2] - d[2], r[3] - d[3]]


def monitor_at(rc):
    return u32.MonitorFromPoint(wintypes.POINT((rc[0] + rc[2]) // 2, (rc[1] + rc[3]) // 2), 2)


def stage():
    """The screen's window and where it is, shown or not: (hwnd, rectangle), or (None, None)."""
    h = u32.FindWindowW(None, STAGE_TITLE)
    return (h, rect(h)) if h else (None, None)


def on_stage(h):
    """Is this window on the monitor of the screen, while that is shown?"""
    s = stage()[0]
    return bool(s and u32.IsWindowVisible(s) and not u32.IsIconic(h) and monitor_at(rect(h)) == u32.MonitorFromWindow(s, 2))


def mouse_down():
    """Is the button one drags with held down? (the other one, when they swapped them)"""
    return bool(u32.GetAsyncKeyState(2 if u32.GetSystemMetrics(23) else 1) & 0x8000)


def monitors():
    """(monitor, work area, is it the main one) of each."""
    out = []

    def each(m, *_):
        i = MONITOR(); i.size = ctypes.sizeof(MONITOR); u32.GetMonitorInfoW(m, ctypes.byref(i))
        out.append((m, [i.work.left, i.work.top, i.work.right, i.work.bottom], bool(i.flags & 1)))
        return 1
    u32.EnumDisplayMonitors(None, None, MONITORS(each), 0)
    return out


# ---------------- the taskbar stays down over a docked app ----------------
# 25 Dec 2026: with a docked app in use, the taskbar came over the bottom of the screen: Windows keeps it down only for
# a window that fills the monitor. The shell can be told that a window counts as one (ITaskbarList2). That stays with
# the window until it is taken back, so what is marked is kept in a file: whoever comes next clears what a killed
# process left, and a window that leaves the screen's monitor never keeps the taskbar there away.
_taskbar = None


def shell_mark(h, on):
    global _taskbar
    first = "comtypes" not in sys.modules
    import comtypes, comtypes.client
    if first:                                            # (its first import puts the thread in COM, and leaves it there)
        comtypes.CoUninitialize()
    from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
    if _taskbar is None:
        H = (["in"], wintypes.HWND)

        class TaskbarList2(IUnknown):
            _iid_ = GUID("{602D4995-B13A-429B-A66E-1935E44F4317}")
            _methods_ = [COMMETHOD([], HRESULT, "HrInit")] + [COMMETHOD([], HRESULT, n, H) for n in ("AddTab", "DeleteTab", "ActivateTab", "SetActiveAlt")] \
                + [COMMETHOD([], HRESULT, "MarkFullscreenWindow", H, (["in"], wintypes.BOOL))]
        _taskbar = TaskbarList2
    try:                                                 # (for this call only: a thread that stays in COM must answer Windows' messages)
        comtypes.CoInitialize(); mine = True
    except OSError:
        mine = False
    t = None
    try:
        t = comtypes.client.CreateObject(GUID("{56FDF344-FD6D-11d0-958A-006097C9A090}"), interface=_taskbar)
        t.HrInit(); t.MarkFullscreenWindow(h, bool(on))
    finally:
        t = None
        if mine:
            comtypes.CoUninitialize()


def marks():
    """{window: its process} of what is marked."""
    try:
        with open(MARKS, encoding="utf-8") as f:
            return {int(h): int(p) for h, p in json.load(f)}
    except (OSError, ValueError, TypeError):
        return {}


def mark(hwnds, on=True):
    """These windows count as full screen, or no longer. Only what is on the screen's monitor is ever marked. A shell
    that does not answer costs the taskbar's place, never the docking."""
    hwnds = [int(h) for h in hwnds if not on or on_stage(h)]
    if not hwnds:
        return
    with locked("Marks", 1):
        have = marks()
        if on and any(h not in have for h in hwnds):     # (written down first: a kill in between leaves a note, not a mark nobody knows)
            write(MARKS, list({**have, **{h: pid_of(h) for h in hwnds}}.items()))
        for h in hwnds:
            if on or (u32.IsWindow(h) and have.get(h, pid_of(h)) == pid_of(h)):
                try:
                    shell_mark(h, on)
                except Exception:
                    pass
        if not on and any(h in have for h in hwnds):
            write(MARKS, [(h, p) for h, p in have.items() if h not in hwnds])


def belongs(h, items):
    """Is this window a docked app's: the docked one, a dialog of it, or another window of the same program?"""
    top, pid = int(u32.GetAncestor(h, 3) or h), pid_of(h)
    return any(e["hwnd"] in (int(h), top) or (pid and pid == e.get("pid") and e.get("proc") not in SHARED) for e in items)


def bar_over():
    """Does a taskbar lie over the screen? Not one that is tucked away at the edge, nor one the mouse is on: they may
    have called it up."""
    s, box = stage()
    if not s:
        return False
    pt, over = wintypes.POINT(), []
    u32.GetCursorPos(ctypes.byref(pt))

    def each(h, _):                                      # (topmost first: no further than the screen itself)
        if h == s:
            return False
        b = ctypes.create_unicode_buffer(40); u32.GetClassNameW(h, b, 40)
        if b.value in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd") and u32.IsWindowVisible(h):
            r = rect(h)
            if min(r[2], box[2]) - max(r[0], box[0]) > 8 and min(r[3], box[3]) - max(r[1], box[1]) > 8 and not (r[0] <= pt.x < r[2] and r[1] <= pt.y < r[3]):
                over.append(h)
        return not over
    u32.EnumWindows(ENUM(each), 0)
    return bool(over)


def unmark(e):
    mark({e["hwnd"]} | {h for h in marks() if belongs(h, [e])}, False)


def canvas():
    """The free part of the screen, in real pixels: right of the brain's column, inside the page's margins. None when
    the screen is not there (then there is nothing to put an app on)."""
    h = u32.FindWindowW(None, STAGE_TITLE)
    if not h or not u32.IsWindowVisible(h):
        return None
    r = RECT(); u32.GetWindowRect(h, ctypes.byref(r))
    w, hh = r.right - r.left, r.bottom - r.top
    if w < 900 or hh < 500:
        return None
    # the page says itself what is free (app/features/screen/skynet.js)
    try:
        with open(P.data("canvas.json"), encoding="utf-8") as f:
            x0, y0, x1, y1 = (float(v) for v in json.load(f))
        return (r.left + int(w * x0), r.top + int(hh * y0), r.left + int(w * x1), r.top + int(hh * y1))
    except (OSError, ValueError, TypeError):
        pass
    side = int(w * 400 / 1920)                                    # beside the small brain (screen/os/web/base.js: column)
    return (r.left + side + 12, r.top + int(hh * 0.06), r.right - 28, r.bottom - int(hh * 0.04))


def placement(h):
    p = PLACEMENT(); p.length = ctypes.sizeof(PLACEMENT); u32.GetWindowPlacement(h, ctypes.byref(p))
    return {"show": p.showCmd, "flags": p.flags, "rc": [p.rc.left, p.rc.top, p.rc.right, p.rc.bottom]}


def windows():
    """Every ordinary top-level window someone could be looking at: (hwnd, title, process name, size as a normal window)."""
    out = []
    vx, vy = u32.GetSystemMetrics(76), u32.GetSystemMetrics(77)
    vw, vh = u32.GetSystemMetrics(78), u32.GetSystemMetrics(79)

    def each(h, _):
        if not u32.IsWindowVisible(h) or u32.GetWindow(h, 4) or cloaked(h):      # hidden, owned by another window (a dialog), or cloaked
            return True
        if u32.GetWindowLongW(h, -20) & 0x80:                         # a tool window
            return True
        b = ctypes.create_unicode_buffer(300); u32.GetWindowTextW(h, b, 300)
        if not b.value or b.value == STAGE_TITLE:
            return True
        rc = placement(h)["rc"]                                       # its size as a normal window, even while minimised
        if rc[2] <= vx or rc[0] >= vx + vw or rc[3] <= vy or rc[1] >= vy + vh:
            return True                                               # parked off every screen (a browser Assistant drives out of sight)
        out.append((h, b.value, proc_name(pid_of(h)), max(0, rc[2] - rc[0]) * max(0, rc[3] - rc[1])))
        return True
    u32.EnumWindows(ENUM(each), 0)
    return out


def plain(app):
    """A spoken name without the words around it: "the Claude app" is claude."""
    a = re.sub(r"^(?:the|my) (?=.)", "", " ".join(str(app).lower().split()).strip(" .,!?"))
    while a not in ALIAS and re.search(r". (?:app|application|window|desktop|browser)$", a):
        a = a.rsplit(" ", 1)[0]
    return a


def key_of(app):
    """What to look for in process names, for a spoken name. The one place that knows how people call their apps."""
    a = plain(app)
    return ALIAS.get(a, a.replace(" ", ""))


def program(proc):
    p = str(proc or "").replace(".exe", "").replace(".root", "")
    # (the new Outlook; Stremio, 27 Dec 2026: runs() takes no "-shell-ng" behind a name, so "dock Stremio" found no window)
    return {"olk": "outlook", "stremio-shell-ng": "stremio"}.get(p, p)


def runs(key, p):
    """Is p the program of the app this key stands for, or one of its parts: "ms-teams", "steamwebhelper". Notepad++ is
    not Notepad, and "ea" is not Steam."""
    return bool(key and re.fullmatch(r"(?:.*[-_. ])?" + re.escape(key) + "[a-z0-9]*", p))


def big(h):
    rc = placement(h)["rc"]
    return rc[2] - rc[0] >= 400 and rc[3] - rc[1] >= 300


def called(name, w):
    """Does its title say that this window is the app of that name? A title ends in its app ("Untitled - Paint"), or is
    its name; one that begins with it counts unless the rest says whose window it is ("Photos - Google Chrome")."""
    parts = re.split(r"\s+[-\u2013\u2014|]\s+", w[1].lower().strip())
    parts[-1] = parts[-1].removeprefix("microsoft ")
    whose = key_of(parts[-1])
    if w[2] == "explorer.exe" or whose in ALIAS.values():                      # (File Explorer: named after the folder it shows)
        return w[2] != "explorer.exe" and whose == key_of(name)
    if parts[-1] == name or parts[-1].startswith(name + " "):
        return True
    return parts[0] == name and not any(x in program(w[2]) for x in re.findall(r"\w{3,}", " ".join(parts[1:])))


def windows_of(app, ws=None):
    """The windows of an app by the name people use, topmost first. By process first: the program of that name, else
    one that is a part of it. By title only for a name that is
    not a known app, or for a Store app, whose window belongs to Windows' own frame (25 Dec 2026: "dock the
    calculator" took a browser with a page about calculators)."""
    key = key_of(app)
    ws = [w for w in (windows() if ws is None else ws) if w[2] not in ("pythonw.exe", "python.exe")]          # never one of Assistant's own windows
    for fits in (key.__eq__, lambda p: runs(key, p)):
        hit = [w for w in ws if key and fits(program(w[2]))]
        if hit:
            return hit
    known, name = key in ALIAS.values(), title_name(app)
    return [w for w in ws if name and (not known or w[2] == STORE) and called(name, w)]


def find(app, ws=None):
    """The window of an app, or None: the docked one, else the one they used last (not the largest: with three Chrome
    windows that was another one than they meant), and never the picture an app shows while it starts."""
    hit, items = windows_of(app, ws), load()
    docked = {e["hwnd"] for e in items}
    named = [e for e in items if key_of(e.get("name") or "") == key_of(app)]
    if named:                                            # (docked under this name, whatever its title says by now)
        return next((w for w in (windows() if ws is None else ws) if w[0] == named[0]["hwnd"]), None) or (named[0]["hwnd"], named[0]["name"], named[0]["proc"], 0)

    def whole(h):                                                              # (small, but with a title bar or an edge to pull: a small app)
        style = u32.GetWindowLongW(h, -16)
        return style & 0x40000 or style & 0xC00000 == 0xC00000 or age(pid_of(h)) > 20
    for good in (lambda h: h in docked, lambda h: big(h) and not u32.IsIconic(h), big, whole):
        w = next((w for w in hit if good(w[0])), None)
        if w:
            return w
    return None


# (a terminal is Assistant's own, on its screen: "claude terminal" is never the Claude app)
def terminal(app):
    return re.search(r"^(?:(?:the|my) )?(?:claude|bash|powershell|cmd|shell) terminal$", " ".join(app.lower().split())) is not None


def shortcut(name):
    """Is there an app of this name in the Start Menu, whole or as the first words of its name?"""
    if shortcut.names is None:
        shortcut.names = set()
        for base in (os.environ.get("APPDATA"), os.environ.get("ProgramData")):
            for _, _, files in os.walk(os.path.join(base or "", "Microsoft", "Windows", "Start Menu", "Programs")) if base else ():
                shortcut.names |= {f[:-4].lower() for f in files if f.lower().endswith(".lnk")}
    return any(n == name or n.startswith(name + " ") for n in shortcut.names)


shortcut.names = None


def title_name(app):
    """The name an app has for Windows: without the words around it, unless they are a part of it ("remote desktop")."""
    name, whole = plain(app), " ".join(str(app).lower().split())
    return whole if name != whole and shortcut(whole) else name


def names_in(words):
    """The apps in what was typed, quoted or not: `claude desktop chrome` is two, not three."""
    docked = {str(e.get("name") or "").lower() for e in entries() or []}

    def one(n):
        n = n.lower()
        return n in ALIAS or n in docked or plain(n) in ALIAS or " " not in plain(n) or terminal(n) or shortcut(n)
    words, out = [w.strip() for w in words if w.strip()], []
    while words:
        n = 1
        if " " not in words[0]:
            n = next((k for k in range(min(4, len(words)), 1, -1) if not any(" " in w for w in words[1:k]) and one(" ".join(words[:k]))), 1)
        name, words = " ".join(words[:n]), words[n:]
        if name.lower() not in ("and", "the", "my", "app", "apps", "window"):
            out.append(name)
    return out


def hidden_main(app):
    """The main window of an app that is running with its window put away (WhatsApp, Discord or Spotify closed to the
    tray): a hidden top-level window of that process, with a title and the size of a real window. None otherwise.
    (1 Dec 2026: "dock WhatsApp" said "opening" and nothing came: it was running in the tray all along.)"""
    key, out = key_of(app), []

    def each(h, _):
        if u32.IsWindowVisible(h) or u32.GetWindow(h, 4) or (u32.GetWindowLongW(h, -20) & 0x80):
            return True
        name = proc_name(pid_of(h))
        if not runs(key, program(name)) or name in ("pythonw.exe", "python.exe"):
            return True
        b = ctypes.create_unicode_buffer(300); u32.GetClassNameW(h, b, 300)
        if b.value == "mpv-smtc":                        # (Stremio's helper for the media keys: hidden, with a title, at times the larger one)
            return True
        u32.GetWindowTextW(h, b, 300)
        rc = placement(h)["rc"]
        if b.value and rc[2] - rc[0] >= 400 and rc[3] - rc[1] >= 300:
            out.append((h, b.value, name, (rc[2] - rc[0]) * (rc[3] - rc[1])))
        return True
    u32.EnumWindows(ENUM(each), 0)
    return max(out, key=lambda w: w[3]) if out else None


def launch_of(app):
    """How an app Assistant has learnt is started (its ability says: a Store app has no program to run by name)."""
    try:
        base = os.path.join(P.BRAIN, "abilities")
        for d in os.listdir(base):
            with open(os.path.join(base, d, "ability.json"), encoding="utf-8-sig") as f:
                a = (json.load(f).get("app") or {})
            if key_of(app) in (key_of(d), key_of(str(a.get("name") or ""))):
                for l in a.get("launch") or []:
                    if str(l).startswith("appid:"):
                        return ["explorer.exe", "shell:AppsFolder\\" + str(l)[6:]]
    except (OSError, ValueError, AttributeError):
        pass
    return None


def entries():
    """What docked.json says, nothing left out; None when it cannot be read this moment (another run is writing it)."""
    for _ in range(3):
        try:
            with open(FILE, encoding="utf-8-sig") as f:
                d = json.load(f)
            return [e for e in d if isinstance(e, dict) and e.get("hwnd")] if isinstance(d, list) else []
        except (FileNotFoundError, ValueError):
            return []
        except OSError:
            time.sleep(0.02)
    return None


def alive(e):
    """Is it still that app's window: not closed, not a handle another program has now, not sent to the tray?"""
    h = e["hwnd"]
    return bool(u32.IsWindow(h) and u32.IsWindowVisible(h) and (not e.get("pid") or pid_of(h) == e["pid"]))


def load():
    """What is docked, without what is gone or on another desktop of Windows."""
    return [e for e in entries() or [] if alive(e) and not cloaked(e["hwnd"])]


def docked_now():
    """The docked windows one can see on the screen now, topmost first: [{hwnd, pid, proc, name}]. For the other
    tools: never raises, prints nothing."""
    try:
        items = [e for e in load() if on_stage(e["hwnd"])]
        if not items:
            return []
        order = []
        u32.EnumWindows(ENUM(lambda h, _: order.append(int(h)) or True), 0)
        items.sort(key=lambda e: order.index(e["hwnd"]) if e["hwnd"] in order else len(order))
        return [{"hwnd": e["hwnd"], "pid": pid_of(e["hwnd"]), "proc": e.get("proc") or "", "name": e.get("name") or ""} for e in items]
    except Exception:
        return []


def write(file, d):
    """True when it is written."""
    tmp = f"{file}.{os.getpid()}.tmp"                # (its own: two runs of this tool never share one)
    try:
        os.makedirs(os.path.dirname(file), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        for _ in range(6):                           # (the screen reads the file now and then: a moment later it is free)
            try:
                os.replace(tmp, file); return True
            except OSError:
                time.sleep(0.1)
        os.remove(tmp)
    except OSError:
        pass
    return False


def save(items):
    """What is docked from now on. One on another desktop of Windows is in no list (sync()), and stays docked."""
    here = {e["hwnd"] for e in items}
    items = [e for e in entries() or [] if e["hwnd"] not in here and alive(e) and cloaked(e["hwnd"])] + items
    write(FILE, items)
    sweep(items)


# ---------------- the back of the space ----------------
def picture_of(h):
    return P.data(f"depth/{h}.jpg")


def sweep(items):
    """A picture of somebody's app lies on the disk only while that app is at the back. Inside the lock."""
    keep, d = {os.path.basename(picture_of(e["hwnd"])) for e in items if e.get("back")}, os.path.dirname(picture_of(0))
    for f in os.listdir(d) if os.path.isdir(d) else []:
        if f not in keep:
            try:
                os.remove(os.path.join(d, f))
            except OSError:                              # (being read this moment: the next run has it)
                pass


def behind(e):
    """Is it out of sight: minimised, or still on its way to the back ("going": as long as it hangs; Windows calls it
    hanging only after five seconds)?"""
    return bool(u32.IsIconic(e["hwnd"]) or (e.get("going") and (u32.IsHungAppWindow(e["hwnd"]) or 0 <= time.time() - e["back"] < 10)))


def forward(e):
    for k in ("away", "back", "from", "going"):
        e.pop(k, None)


def quickly(f, seconds):
    """What f gives, or None when it takes longer (it asks another program, which may hang) or goes wrong."""
    got = []

    def run():
        try:
            got.append(f())
        except Exception as exc:
            log(f"no picture: {type(exc).__name__}")
    t = threading.Thread(target=run, daemon=True)
    t.start(); t.join(seconds)
    return got[0] if got else None


def is_browser(h, proc):
    """Any browser: one that is well known, of Firefox's family, or that Windows has on its list of them."""
    import pointed, winreg
    c = ctypes.create_unicode_buffer(64); u32.GetClassNameW(h, c, 64)
    if proc in pointed.BROWSERS or c.value == "MozillaWindowClass":
        return True
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(root, r"Software\Clients\StartMenuInternet") as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    if "\\" + proc in winreg.QueryValue(k, winreg.EnumKey(k, i) + r"\shell\open\command").lower():
                        return True
        except OSError:
            pass
    return False


def picture(e):
    """Its still, for as long as it is at the back. None of a private window or a password manager (a Store app's
    program is Windows' own frame: its name counts too), nor of one whose program is not known. A browser says it is
    private in the person's language, or not at all in its title: a picture only when it is surely open."""
    h, b = e["hwnd"], ctypes.create_unicode_buffer(5000)
    u32.GetWindowTextW(h, b, 5000)                       # (all of it: "(Incognito)" is its last word)
    proc = proc_name(pid_of(h))
    if u32.IsIconic(h) or u32.IsHungAppWindow(h) or not proc or not all(title_kept(p, b.value) for p in (proc, key_of(e["name"]) + ".exe")):
        return
    try:
        if is_browser(h, proc):
            from chromium import surely_open
            if not quickly(lambda: surely_open(proc, h, b.value), 0.3):
                return
        from appkit import window_image
        im, d, file = quickly(lambda: window_image(h), 1), edges(h), picture_of(h)         # (the app draws it itself)
        if not im:
            return
        im = im.crop((d[0], d[1], im.width - d[2], im.height - d[3]))
        im.thumbnail((960, im.height))
        os.makedirs(os.path.dirname(file), exist_ok=True)
        im.save(file + ".tmp", "JPEG", quality=72)
        os.replace(file + ".tmp", file)                  # (never half a picture for the space)
    except Exception as exc:
        log(f"no picture of {e['name']}: {type(exc).__name__}")


def send(es, items):
    """These of the docked apps to the back: picture and state first, so that the space has it as the window goes."""
    es, s = [e for e in es if not e.get("back")], stage()[1]
    for e in es:
        picture(e)
        r = placement(e["hwnd"])["rc"] if u32.IsIconic(e["hwnd"]) else seen_rect(e["hwnd"])
        e["from"] = [round(min(1, max(0, (v - s[i % 2]) / (s[i % 2 + 2] - s[i % 2]))), 4) for i, v in enumerate(r)]
        e["away"], e["back"], e["going"] = True, time.time(), True
        e.pop("under", None)
    save(items)
    for e in es:
        u32.ShowWindowAsync(e["hwnd"], SW_SHOWMINNOACTIVE)     # (async: one that hangs goes when it wakes)
    end = time.time() + 1
    while time.time() < end and any(not u32.IsIconic(e["hwnd"]) and not u32.IsHungAppWindow(e["hwnd"]) for e in es):
        time.sleep(0.02)
    for e in es:
        if u32.IsIconic(e["hwnd"]):
            del e["going"]
    save(items)


def strayed(e):
    """Is it on another monitor than the screen it was placed on? Not when it is the screen itself that moved since (a
    monitor unplugged, the orb put elsewhere): then the app follows it. Not said of one they are still dragging, or
    of one that hangs: it moves when it wakes."""
    s, box = stage()
    return bool(s and e.get("stage") == box and not mouse_down() and not u32.IsIconic(e["hwnd"]) and not u32.IsHungAppWindow(e["hwnd"])
                and monitor_at(rect(e["hwnd"])) != u32.MonitorFromWindow(s, 2))


def moved(e):
    """Has the screen itself moved since this one came to rest on it (a monitor that went to sleep, a cable)? Then where
    the app is now says nothing about them."""
    return bool(e.get("here")) and stage()[0] and e.get("stage") != stage()[1]


def taken(e, by_hand=()):
    """Did they drag it away? Only one that had come to rest on the screen ("here"), or that the mouse moved (25 Dec
    2026: an app that was slow to come, or put itself back while it started, was struck off the list)."""
    return bool(e.get("here") or e["hwnd"] in by_hand) and strayed(e)


def rested(e):
    """Has it now been on the screen for some seconds since it was placed?"""
    return not e.get("here") and e.get("stage") == stage()[1] and not 0 <= time.time() - e.get("placed", 0) <= 3 and not u32.IsHungAppWindow(e["hwnd"]) and on_stage(e["hwnd"])


def title_kept(proc, title):
    """What is written down of a window's title: nothing of a private window."""
    try:
        import pointed
        return "" if pointed.is_private(proc or "", title) else title[:120]
    except Exception:
        return ""


def sync(titles=False, by_hand=()):
    """What they did by hand (25 Dec 2026: it went unnoticed, and the next page that opened pulled the window back out
    of their hands): closed or dragged to another monitor, it is no longer docked and is left where it is; minimised,
    it stays docked and is passed over ("away") until it is there again. Returns what is docked. Inside the lock."""
    old = entries()
    if old is None:
        return []
    was, keep, came = json.dumps(old), [], []
    for e in old:
        if not alive(e) or taken(e, by_hand):
            unmark(e); continue
        if moved(e):
            del e["here"]
        elif rested(e):
            e["here"] = True
        if behind(e):
            e["away"] = True
            if u32.IsIconic(e["hwnd"]):
                e.pop("going", None)
        else:
            came += [e] if e.get("away") else []
            forward(e)
        if titles:                                       # (for the note with each request: skynet.js)
            b = ctypes.create_unicode_buffer(300); u32.GetWindowTextW(e["hwnd"], b, 300)
            e["title"] = title_kept(e.get("proc"), b.value)
        keep.append(e)
    if came and sum(not behind(e) for e in keep) > MAX:  # (they called it up themselves: another one makes room, in fit())
        keep.sort(key=lambda e: e in came)
    if json.dumps(keep) != was:
        save(keep)
    else:
        sweep(keep)
    return [e for e in keep if not cloaked(e["hwnd"])]


def tend(was):
    """One look, some times a second, by the screen's own process (stage.pyw), as long as it runs. `was`: a dict, what
    it saw the last time. The docked window in front, its dialogs and its other windows are marked; what left the
    screen's monitor, was undocked, or lost the screen under it no longer is; what they do by hand is noticed.
    Returns True when `dock.py fit` is due."""
    items = entries()
    have = marks()
    if items == []:
        sweep([])                                        # (a picture that was being read as its app left)
    if items is None or not (items or have):
        return False
    gone_back = any(e.get("back") and not alive(e) for e in items)       # (closed at the back: its picture goes now)
    items = [e for e in items if alive(e)]
    front = int(u32.GetForegroundWindow() or 0)
    if front and (front != was.get("front") or front not in have) and belongs(front, items):
        mark([front])                                    # (again each time it comes in front: a shell that was restarted has forgotten)
        was["looked"] = time.time()
    elif front in have and abs(time.time() - was.get("looked", 0)) >= 1:
        was["looked"] = time.time()                      # (25 Dec 2026: the taskbar lay over the screen for 16 seconds, the marked app in front)
        if belongs(front, items) and bar_over():
            mark([front])
    was["front"] = front
    gone = [h for h in have if not (u32.IsWindow(h) and belongs(h, items) and on_stage(h))]
    if gone:
        mark(gone, False)
    by_hand, again = was.setdefault("by hand", set()), was.setdefault("again", {})
    if mouse_down():                                     # they may be dragging the one in front
        by_hand.add(front)
        return False
    back = [e for e in items if e.get("away") and not behind(e)]
    # one that left before it had come to rest is placed once more, and is let go when that does not hold it
    lost = [e for e in items if not e.get("here") and e["hwnd"] not in by_hand and strayed(e)]
    by_hand |= {e["hwnd"] for e in lost if e["hwnd"] in again and time.time() - 3 > e.get("placed", 0) >= again[e["hwnd"]]}      # (the same tick of the clock counts: it is a coarse one)
    lost = [e["hwnd"] for e in lost if e["hwnd"] not in again]
    for h in [h for h in again if not any(e["hwnd"] == h and not e.get("here") for e in items)]:
        del again[h]
    again.update(dict.fromkeys(lost, time.time()))
    if back or gone_back or any(taken(e, by_hand) or rested(e) or moved(e) or (u32.IsIconic(e["hwnd"]) and (e.get("going") or not e.get("away"))) for e in items):
        with locked(wait=0) as got:
            if got:
                sync(by_hand=by_hand); by_hand.clear()
            else:
                back = []
    else:
        by_hand.clear()
    # maximised, it lies over the brain: into its place again, once (an app that insists is left alone)
    full = {e["hwnd"] for e in items if u32.IsZoomed(e["hwnd"]) and on_stage(e["hwnd"])}
    new, was["full"] = full - was.get("full", set()), full
    return bool(back or new or lost)


OFF_STAMP = P.data("docked.off")                     # written when apps are taken off: an app still on its way is then not docked
# the name pcctl opens an app by, where it differs from what people call it ("music" would open the Music folder)
OPEN_AS = {"music": "spotify", "files": "explorer", "file explorer": "explorer", "trading view": "tradingview", "google chrome": "chrome",
           "claude desktop": "claude", "claude app": "claude", "vscode": "vs code", "visual studio code": "vs code", "code": "vs code"}


def off_since(t, app=None):
    """Were apps taken off after t: all of them ("but" those it was done for), or this one by name?"""
    try:
        with open(OFF_STAMP, encoding="utf-8") as f:
            d = json.load(f)
        if float(d.get("t") or 0) <= t:
            return False
        keys = d.get("keys")
        return (keys is None and (app is None or key_of(app) not in (d.get("but") or []))) or (keys is not None and app is not None and key_of(app) in keys)
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def stamp(apps, but=()):
    try:                                                 # (which ones: taking Spotify off does not stop Chrome that is still opening)
        with open(OFF_STAMP, "w", encoding="utf-8") as f:
            json.dump({"t": time.time(), "keys": [key_of(a) for a in apps] if apps else None, "but": [key_of(a) for a in but]}, f)
    except OSError:
        pass


def place(h, rc, show, flags=None):
    """The window at this rectangle in this state, without giving it the keyboard."""
    p = PLACEMENT(); p.length = ctypes.sizeof(PLACEMENT); u32.GetWindowPlacement(h, ctypes.byref(p))
    p.showCmd = show
    p.flags = (0 if flags is None else flags) | (4 if u32.IsHungAppWindow(h) else 0)     # (4: do not wait for an app that hangs)
    # (docked: a plain window; put back: as it was, "maximised when restored" included)
    p.rc = RECT(*rc)
    u32.SetWindowPlacement(h, ctypes.byref(p))


def home(rc):
    """Where it goes back to: (rectangle, "back"). A place on the monitor of the screen is no place to go back to
    (25 Dec 2026: an app that had stood there was "undocked" onto the screen again): the same size on the main
    monitor then ("main"), or on the "other" one when the screen is on the main one, or minimised when it is the only
    one ("small")."""
    s = stage()[0]
    if not s or not u32.IsWindowVisible(s):
        return rc, "back"
    mine = u32.MonitorFromWindow(s, 2)
    if monitor_at(rc) != mine:
        return rc, "back"
    others = sorted((m for m in monitors() if m[0] != mine), key=lambda m: not m[2])
    if not others:
        return rc, "small"
    x0, y0, x1, y1 = others[0][1]
    w, h = min(rc[2] - rc[0], x1 - x0), min(rc[3] - rc[1], y1 - y0)
    x, y = x0 + (x1 - x0 - w) // 2, y0 + (y1 - y0 - h) // 2
    return [x, y, x + w, y + h], "main" if others[0][2] else "other"


def restore(e, asleep=False):
    """Back where it was; asleep: minimised. Returns how (home())."""
    unmark(e)                                            # (first: marked, it would keep the taskbar down on the monitor it goes to)
    h, was, flags = e["hwnd"], e["was"]["show"], e["was"].get("flags")
    rc, how = home(e["was"]["rc"])
    if e["was"].get("hidden"):                       # it was put away in the tray: back to its place, and away again
        place(h, rc, SW_SHOWNOACTIVATE, flags)
        u32.ShowWindow(h, 0)
        return "back"
    front = u32.GetForegroundWindow()
    show = SW_SHOWMINNOACTIVE if was == 2 or asleep or how == "small" else SW_SHOWMAXIMIZED if was == 3 else SW_SHOWNOACTIVATE
    if show == SW_SHOWMINNOACTIVE and was == 3:
        flags = (flags or 0) | 2                     # (maximised again when they open it)
    place(h, rc, show, flags)
    if show == SW_SHOWNOACTIVATE:                    # (again, now that it is on that monitor: one with another scaling changed its size on the way)
        place(h, rc, show, flags)
    if show == SW_SHOWMAXIMIZED and front and int(front) != h:    # maximising takes the keyboard: it goes back to what they were typing in
        u32.SetForegroundWindow(front)
    return "small" if asleep else "back" if was == 2 else how


def on_top(e):
    """Is this docked window, or a dialog of it, what one sees where it was put (and not Assistant's own screen, or
    something else, over it: another window of the same program is something else)?"""
    r = rect(e["hwnd"])
    seen = 0
    for fx, fy in ((0.5, 0.5), (0.25, 0.3), (0.75, 0.7)):
        pt = wintypes.POINT(int(r[0] + (r[2] - r[0]) * fx), int(r[1] + (r[3] - r[1]) * fy))
        top = u32.GetAncestor(u32.WindowFromPoint(pt), 2)
        if e["hwnd"] in (top, u32.GetAncestor(top, 3)):
            seen += 1
    return seen >= 2


def redraw(items):
    """They draw themselves again, now that they are over the screen (26 Dec 2026: Spotify and Claude stayed dark until the
    mouse went over them). An app built on Chrome's engine draws nothing while it thinks it is covered. It is put in its
    place under this screen, and is not told when it then comes over it: only a window that moves, changes size or gets
    the keyboard makes it look again. So each gets one pixel lower and has its own size again."""
    there = [(e["hwnd"], rect(e["hwnd"])) for e in items if not u32.IsHungAppWindow(e["hwnd"]) and not u32.IsIconic(e["hwnd"])]
    for less in (1, 0):
        for h, r in there:
            u32.SetWindowPos(h, wintypes.HWND(0), r[0], r[1], r[2] - r[0], r[3] - r[1] - less, SWP_NOACTIVATE | SWP_NOZORDER)
        time.sleep(0.05)


def raise_all(items):
    """Over the screen, without taking the keyboard. A plain "to the top" from a background program is often refused
    by Windows (1 Dec 2026: Spotify sat exactly in place, behind the screen's window, and he was told it was on screen), so a
    window still covered is passed through "always on top" and back, which Windows does allow."""
    HWND_TOPMOST, HWND_NOTOPMOST = wintypes.HWND(-1), wintypes.HWND(-2)
    items = sorted((e for e in items if not behind(e)), key=lambda e: not e.get("under"))     # (one with no room beside the others: under them)
    for e in items:
        h = e["hwnd"]
        flags = SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | (SWP_ASYNC if u32.IsHungAppWindow(h) else 0)
        u32.SetWindowPos(h, wintypes.HWND(0), 0, 0, 0, 0, flags)
        if not on_top(e):
            u32.SetWindowPos(h, HWND_TOPMOST, 0, 0, 0, 0, flags)
            u32.SetWindowPos(h, HWND_NOTOPMOST, 0, 0, 0, 0, flags)
    redraw(items)
    time.sleep(0.05)
    return [e for e in items if not e.get("under") and not u32.IsHungAppWindow(e["hwnd"]) and not on_top(e)]


def layout(items, box):
    """Side by side over the canvas, without taking the keyboard. Returns the ones that did not move (an app running
    as administrator cannot be moved by Assistant)."""
    x0, y0, x1, y1 = box
    n, gap = len(items), 10
    stuck, where = [], stage()[1]
    # Each gets an equal share first. An app that will not go that narrow (Spotify stops at 800) keeps what it needs,
    # and the others share the rest: side by side, never one over the other (1 Dec 2026).
    widths = [(x1 - x0 - gap * (n - 1)) // max(1, n)] * n
    x = x0
    for attempt in range(2):
        x, real = x0, []
        for i, e in enumerate(items):
            h = e["hwnd"]
            hung = bool(u32.IsHungAppWindow(h))
            place(h, [x, y0, x + widths[i], y1], SW_SHOWNOACTIVATE)  # (also brings a maximised or minimised one back to a normal window)
            d = edges(h)                                             # what one sees of it fills the place, not its invisible border
            u32.SetWindowPos(h, wintypes.HWND(0), x - d[0], y0 - d[1], widths[i] + d[0] + d[2], y1 - y0 + d[1] + d[3], SWP_NOACTIVATE | (SWP_ASYNC if hung else 0))
            r = seen_rect(h)
            if attempt == 0 and not hung and (abs(r[0] - x) > 60 or abs(r[1] - y0) > 60):
                stuck.append(e)
            real.append(widths[i] if hung else r[2] - r[0])
            e["stage"], e["placed"] = where, time.time()             # (strayed(), rested())
            e.pop("here", None)
            x += max(widths[i], real[-1]) + gap
        wide = [i for i in range(n) if real[i] > widths[i] + 8]
        if attempt or not wide or len(wide) == n:
            break
        left = (x1 - x0 - gap * (n - 1)) - sum(real[i] for i in wide)
        share = max(320, left // (n - len(wide)))
        widths = [real[i] if i in wide else share for i in range(n)]
    layout.over = bool(items) and x - gap > x1 + 8          # they do not all fit side by side at the widths they need
    # Too wide: over a part of this screen, to the left, and not over the edge onto the monitor beside it (25 Dec 2026)
    shift = min(x - gap - x1, x0 - where[0]) if layout.over and where else 0
    for e in items if shift > 0 else []:
        if e not in stuck:
            r = rect(e["hwnd"])
            u32.SetWindowPos(e["hwnd"], wintypes.HWND(0), r[0] - shift, r[1], 0, 0, SWP_NOACTIVATE | SWP_NOSIZE | (SWP_ASYNC if u32.IsHungAppWindow(e["hwnd"]) else 0))
    # what still sticks out of the canvas after all that (an app that will not go as small as the space there is)
    layout.sticks = []
    for e in items:
        r = seen_rect(e["hwnd"])
        if e not in stuck and not u32.IsHungAppWindow(e["hwnd"]) and (r[0] < x0 - 12 or r[2] > x1 + 12 or r[3] > y1 + 12):
            layout.sticks.append(e)
    return stuck


def names(items):
    ns = [e["name"] if isinstance(e, dict) else e for e in items]
    return ns[0] if len(ns) == 1 else ", ".join(ns[:-1]) + " and " + ns[-1]


def nice(app):
    a, k = plain(app), key_of(app)
    if k in a.split():                                   # ("google chrome", "claude desktop")
        a = k
    return {"whatsapp": "WhatsApp", "tradingview": "TradingView", "code": "VS Code", "spotify": "Spotify", "powerpnt": "PowerPoint", "stremio": "Stremio"}.get(k, a[:1].upper() + a[1:])


def add(items, app, w, hidden=False):
    if any(e["hwnd"] == w[0] for e in items):
        return
    was = placement(w[0])
    if hidden:
        was["hidden"] = True
    items.append({"hwnd": w[0], "pid": pid_of(w[0]), "proc": w[2], "name": nice(app), "title": title_kept(w[2], w[1]), "was": was})


def settle(items, box, asked=(), aside=False):
    """Keep three, lay them out, save. Returns (docked, could not be moved). One that cannot be moved never costs
    another its place: the oldest goes back only for an app that really docked, and one that was asked for just now
    (its window in `asked`) goes last. What they minimised stays docked and minimised, unless it was asked for. aside: what has no room goes to
    the back of the space and stays docked, the last of `asked` (a list then) before the others in it."""
    asleep = [e for e in items if behind(e) and e["hwnd"] not in asked]
    keep, stuck_all = [e for e in items if e not in asleep], []
    for e in keep:
        forward(e); e.pop("under", None)
    settle.bumped = []

    def out(e):
        if aside:
            send([e], items); asleep.append(e); settle.bumped.append(e)
        else:
            restore(e)

    def three():
        return sorted(sorted(keep, key=lambda e: e["hwnd"] in asked)[-MAX:], key=keep.index)
    for _ in range(4):
        cur = three()
        stuck = layout(cur, box) if cur else []
        if not stuck:
            break
        for e in stuck:
            restore(e)
        stuck_all += stuck
        keep = [e for e in keep if e not in stuck]
    cur = three()
    for e in [e for e in keep if e not in cur]:                      # room for three: the oldest goes back
        out(e)
    # apps that will not go narrow enough to sit side by side: the oldest goes back until the rest fit
    while len(cur) > 1 and getattr(layout, "over", False):
        old = max(cur, key=lambda e: asked.index(e["hwnd"]) if e["hwnd"] in asked else MAX) if aside else next((e for e in cur if e["hwnd"] not in asked), cur[0])
        out(old); cur = [e for e in cur if e is not old]
        settle.bumped += [] if aside else [old]
        layout(cur, box)
    small = [] if aside else [e for e in asleep if not e.get("back")]          # (what is at the back takes no room)
    for e in small[:max(0, len(cur) + len(small) - MAX)]:
        restore(e, asleep=True); asleep = [x for x in asleep if x is not e]
    save(asleep + cur)
    mark([e["hwnd"] for e in cur])
    return cur, stuck_all


def fit(items, box):
    """The same apps in the room there is now. Nobody is taken off for it (25 Dec 2026: a page that opened beside two
    apps undocked one for good, in silence): one with no room beside the others waits under them for the next time."""
    row, under = [e for e in items if not behind(e)], []
    if len(row) > MAX:                                   # (they called one up from the back beside three)
        send(row[:-MAX], items); row = row[-MAX:]
    if row:
        layout(row, box)
    while len(row) > 1 and layout.over:                  # (never the one they have just called up, or work in)
        under.append(row.pop(int(row[0]["hwnd"] == int(u32.GetForegroundWindow() or 0))))
        layout(row, box)
    for e in row:
        e.pop("under", None)
    for e in under:
        e["under"] = True
        layout([e], box)
    save(items)
    mark([e["hwnd"] for e in row + under])
    raise_all(items)


def start(app):
    """Start an app that is not running. True when Windows could."""
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "creationflags": 0x08000000}
    how, name = launch_of(app), title_name(app)
    name = OPEN_AS.get(name, name)
    if not how:
        tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pcctl.py")
        if not subprocess.run([sys.executable, tool, "open", name], timeout=12, **quiet).returncode:
            return True
        # a Store app has no shortcut on disk: Windows' own list of apps has it (Claude's own app is one)
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding = [Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=12, creationflags=0x08000000)
        try:
            d = json.loads(r.stdout or "[]")
        except ValueError:
            d = []
        hit = next((x.get("AppID") for x in (d if isinstance(d, list) else [d]) if str(x.get("Name") or "").lower() == name), None)
        if not hit:
            return False                                 # nothing by that name on this PC: said, not "opening"
        how = ["explorer.exe", "shell:AppsFolder\\" + hit]
    subprocess.Popen(how, **quiet)
    return True


def matching(app, items):
    """The docked ones a name means: docked under it, else of that program. "#123": that very window (skynet.js)."""
    if app.startswith("#"):
        return [e for e in items if app == f"#{e['hwnd']}"]
    k = key_of(app)
    return [e for e in items if k and key_of(e.get("name") or "") == k] or [e for e in items if k and k == program(e.get("proc"))]


NO_STAGE = "My screen is not up, so I have nowhere to put it. Say take the screen first."
TERMINALS = "The terminals on my screen are not docked apps: terminal.py close closes one."


def troubles(items, covered, stuck, room):
    """What did not go as it should, in sentences. room: the one for what had to make room."""
    wrong = []
    if getattr(settle, "bumped", None):
        b = settle.bumped
        wrong.append(room.format(names(b)))
    if getattr(layout, "sticks", None) and items:
        st = [e for e in layout.sticks if e in items]
        if st:
            wrong.append(f"{names(st)} will not go small enough to fit entirely, so it covers more of my screen.")
    if covered:
        wrong.append(f"{names(covered)} {'is' if len(covered) == 1 else 'are'} in place but something is still covering {'it' if len(covered) == 1 else 'them'}: I could not bring {'it' if len(covered) == 1 else 'them'} to the front.")
    if stuck:
        wrong.append(f"I can't move {names(stuck)}: {'it is' if len(stuck) == 1 else 'they are'} probably running as administrator.")
    return wrong


def put(apps, wait=False, away=()):
    """away: what goes back first, names or "others" (everything docked that is not asked for)."""
    started = time.time()
    if not canvas():
        print(NO_STAGE); return 1
    found, tray = {}, set()
    opening, missing = [], []
    for app in apps:
        if terminal(app):
            missing.append(nice(app)); continue
        w = find(app)
        if not w and wait:                                           # (the background half: its window is on its way)
            for _ in range(60):
                time.sleep(0.5)
                w = find(app)
                if w:
                    time.sleep(1.2); w = find(app) or w               # its window settles
                    break
        if not w and not windows_of(app):                           # running with its window put away (the tray): that window, shown
            hw = hidden_main(app)
            if hw:
                found[app] = hw; tray.add(app)
                continue
        if not w and not wait:
            # not running, or still starting: opened now, and docked by a second run of this tool when its window is there, so the
            # answer never waits for a slow app (25 Nov 2026 review: fifteen seconds of silence, then a second launch)
            try:
                if not windows_of(app) and not start(app):
                    missing.append(nice(app)); continue
                subprocess.Popen([sys.executable, os.path.abspath(__file__), "put", "--wait", app], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=0x00000008 | 0x08000000)        # detached, no window
                opening.append(app)
            except (OSError, subprocess.SubprocessError):
                missing.append(nice(app))
            continue
        if not w:
            missing.append(nice(app)); continue
        found[app] = w
    if wait and missing:                                 # (nobody hears this half: the log at least says why nothing came)
        log(f"no window of {names(missing)} after half a minute, so not docked")
    # What is docked and where the screen is are read now, after any wait: what they did meanwhile counts ("undock
    # everything", "give me the screen back"), and an app that arrives after that is left where it opened.
    with locked():
        box = canvas()
        if wait:
            found = {a: w for a, w in found.items() if not off_since(started, a)}
            if not found or not box:
                return 1
        if not box:
            print(NO_STAGE); return 1
        items, asked = sync(), {w[0] for w in found.values()}
        had, gone, old = {e["hwnd"] for e in items}, [], list(items)
        if away and (found or opening):                  # (nothing to put in their place: they stay)
            gone = [e for e in items if e["hwnd"] not in asked and (away == "others" or any(e in matching(a, items) for a in away))]
            items = [e for e in items if e not in gone]
        for app, w in found.items():
            add(items, app, w, hidden=app in tray)
        if found:
            items, stuck = settle(items, box, asked)
            if gone and not opening and not any(e["hwnd"] in asked for e in items):
                gone, items = [], settle(old, box)[0]        # (none of them could be moved: what was there stays)
        if gone:                                         # (only now that the other one is there: 25 Dec 2026)
            stamp([] if away == "others" else away, but=apps if away == "others" else ())
            for e in gone:
                restore(e)
        if found:
            covered = raise_all(items)                       # seen, not assumed: whatever is still covered is said
        else:                                            # nothing arrives: the others only take the room that came free
            stuck, covered, settle.bumped, layout.sticks = [], [], [], []
            if gone:
                fit(items, box)
    new = [e for e in items if e["hwnd"] not in had]
    if new or gone:                                      # noted for "undo that" (undo.py)
        try:
            import undo
            undo.note("docked", f"putting {names(new)} on my screen" if new else f"taking {names(gone)} off my screen", apps=[e["name"] for e in new], back=[e["name"] for e in gone])
        except Exception:
            pass
    bits, wrong = [], []
    items = [e for e in items if not e.get("back")]      # (nothing arrived: what is at the back is still in the list)
    if gone:
        bits.append(f"{names(gone)} went back.")
    slow = [e for e in items if u32.IsHungAppWindow(e["hwnd"]) and not on_stage(e["hwnd"])]
    here = [e for e in items if e not in slow]
    if here:
        bits.append(f"{names(here)} {'is' if len(here) == 1 else 'are'} on my screen.")
    if slow:
        wrong.append(f"{names(slow)} {'does' if len(slow) == 1 else 'do'} not answer just now, and will be on my screen as soon as {'it does' if len(slow) == 1 else 'they do'}.")
    if opening:
        bits.append(f"Opening {names([nice(a) for a in opening])}: {'it' if len(opening) == 1 else 'they'} will be there in a moment.")
    wrong += troubles(items, covered, stuck, "There isn't room for more that wide, so {} went back.")
    if wait and wrong:
        log(" ".join(wrong))
    if missing:
        wrong.append(TERMINALS if all(terminal(a) for a in missing) else f"I couldn't find {' or '.join(missing)}.")
    print(" ".join(bits + wrong) or "Nothing to put there.")
    return 0 if opening or any(e["hwnd"] in asked for e in items) else 1


def off(apps, asleep=False):
    stamp(apps)
    with locked():
        items = sync()
        if not items:
            print("Nothing of yours is on my screen."); return 1 if apps else 0
        go = list(items)
        if apps:
            hit = [e for a in apps if not terminal(a) for e in matching(a, items)]
            go = [e for e in items if e in hit]
        if not go:
            print(TERMINALS if any(terminal(a) for a in apps) else f"That one isn't on my screen. I have {names(items)}."); return 1
        how = [(restore(e, asleep), e) for e in go]
        keep, box = [e for e in items if e not in go], canvas()
        save(keep)
        if keep and box:
            fit(keep, box)
    bits = []
    for way, said in (("back", "back where {} {}"), ("main", "on your main screen now"), ("other", "on your other screen now"), ("small", "off my screen, minimised")):
        es = [e for w, e in how if w == way]
        if es:
            bits.append(f"{names(es)} {'is' if len(es) == 1 else 'are'} {said.format(*(('it', 'was') if len(es) == 1 else ('they', 'were')))}.")
    print(" ".join(bits)); return 0


def pick(apps, items):
    """The docked ones they named; None, and it is said, when that is none of them."""
    go = [e for e in items if any(e in matching(a, items) for a in apps if not terminal(a))]
    if apps and not go:
        print(TERMINALS if any(terminal(a) for a in apps) else f"That one isn't on my screen. I have {names(items)}." if items else "Nothing of yours is on my screen.")
        return None
    return go


def note_undo(what, *run):
    """For "undo that" (undo.py): the way back is this tool again."""
    try:
        import undo
        undo.note("command", what, run=[os.path.abspath(__file__), *run])
    except Exception:
        pass


def back(apps, every=False):
    back.sent = []
    with locked():
        box, items = canvas(), sync()
        if not box:
            print(NO_STAGE); return 1
        go = pick(apps, items)
        if go is None:
            return 1
        if not apps:
            top = docked_now()[:1]
            go = items if every else [e for e in items if top and e["hwnd"] == top[0]["hwnd"]]
        if not go:
            print("Nothing of yours is at the front of my screen."); return 1
        back.sent = [e for e in go if not e.get("back")]
        send(go, items)
        if any(not behind(e) for e in items):            # the others take the room
            fit(items, box)
    if back.sent:
        note_undo(f"sending {names(back.sent)} to the back", "front", *wins(back.sent))
    slow = [e for e in go if not u32.IsIconic(e["hwnd"])]
    there = [e for e in go if e not in slow]
    print(" ".join(([f"{names(there)} {'is' if len(there) == 1 else 'are'} at the back."] if there else [])
                   + ([f"{names(slow)} {'does' if len(slow) == 1 else 'do'} not answer just now, and will go to the back as soon as {'it does' if len(slow) == 1 else 'they do'}."] if slow else [])))
    return 0


back.sent = []                                           # what this run sent there


def wins(es):
    return [f"#{e['hwnd']}" for e in es]


def front(apps, every=False):
    with locked():
        box, items = canvas(), sync()
        if not box:
            print(NO_STAGE); return 1
        go, far = pick(apps, items), sorted((e for e in items if e.get("back")), key=lambda e: -e["back"])
        if go is None:
            return 1
        far_was = {e["hwnd"] for e in far}
        go = go or (far if every else far[:1])
        if not go:
            print("Nothing of yours is at the back."); return 1
        n = max(0, MAX - sum(not behind(e) for e in items)) if every else MAX        # (all: nobody at the front makes room)
        come, left, stuck, covered, settle.bumped = go[:n], go[n:], [], [], []
        if come:
            stay = [e for e in items if every and not behind(e)]
            items, stuck = settle(items, box, [e["hwnd"] for e in stay + come], aside=True)
            covered = raise_all(items)
            came, went = [e for e in come if e["hwnd"] in far_was and e in items], back.sent + settle.bumped
            if came:                                     # (what made room for it comes back with it)
                note_undo(f"bringing {names(came)} to the front", *(["front", *wins(went), "--back"] if went else ["back"]), *wins(came))
            if every:
                left, settle.bumped = left + settle.bumped, []
    slow = [e for e in come if u32.IsHungAppWindow(e["hwnd"]) and not on_stage(e["hwnd"])]
    there = [e for e in come if e in items and e not in slow]
    bits = [f"{names(there)} {'is' if len(there) == 1 else 'are'} at the front."] if there else []
    if slow:
        bits.append(f"{names(slow)} {'does' if len(slow) == 1 else 'do'} not answer just now, and will be at the front as soon as {'it does' if len(slow) == 1 else 'they do'}.")
    if left:
        bits.append(f"There isn't room for {names(left)} as well.")
    if come:
        bits += troubles(items, covered, stuck, "There isn't room for more, so {} went to the back.")
    print(" ".join(bits)); return 0 if there or slow else 1


def close(apps):
    """The app's own window is asked to close, as its X does: it may still ask to save. Until it is really gone it
    stays in the list, so that it can still be taken off; what is closed leaves the list by itself (sync())."""
    items, ws, ask, missing, others = load(), windows(), [], [], []
    for a in apps:
        hit = [] if terminal(a) else matching(a, items)
        w = None if hit or terminal(a) else find(a, ws)
        if w and w[2] != STORE and not runs(key_of(a), program(w[2])):       # (only its title says so: that is no ground to close a program)
            others.append((nice(a), nice(program(w[2])))); continue
        ask += [e for e in hit if e not in ask] or ([{"hwnd": w[0], "name": nice(a), "pid": pid_of(w[0])}] if w else [])
        if not hit and not w:
            missing.append(a)
    for e in ask:
        u32.PostMessageW(e["hwnd"], 0x0010, 0, 0)        # WM_CLOSE
    end = time.time() + 3
    while time.time() < end and any(alive(e) for e in ask):
        time.sleep(0.1)
    open_ = [e for e in ask if alive(e)]
    done = [e for e in ask if e not in open_]
    with locked():
        keep, box = sync(), canvas()
        if keep and box and any(e in items for e in done):
            fit(keep, box)
    bits = []
    if done:
        bits.append(f"Closed {names(done)}.")
    if open_:
        bits.append(f"{names(open_)} {'is' if len(open_) == 1 else 'are'} still open: {'it may be' if len(open_) == 1 else 'they may be'} asking whether to save.")
    if missing:
        bits.append(TERMINALS if any(terminal(a) for a in missing) else f"I see no window of {' or '.join(nice(a) for a in missing)}.")
    bits += [f"The window called {a} is one of {p}, so I left it open." for a, p in others]
    print(" ".join(bits)); return 0 if ask else 1


def main(a):
    if not a or a[0] not in ("put", "only", "off", "back", "front", "close", "list", "raise", "fit"):
        print(__doc__.strip()); return 2
    if a[0] in ("put", "front") and "--back" in a:
        i = a.index("--back")
        back(names_in(a[i + 1:])); a = a[:i]
    if a[0] in ("put", "only"):
        rest = [x for x in a[1:] if x != "--wait"]
        i = rest.index("--off") if "--off" in rest else len(rest)
        apps, away = names_in(rest[:i]), names_in(rest[i + 1:])
        if a[0] == "only" or [x.lower() for x in away] == ["others"]:
            away = "others"
        if not apps:
            print("Which app?"); return 1
        return put(apps, "--wait" in a, away)
    if a[0] == "off":
        rest = [x for x in a[1:] if x != "--asleep"]
        apps = names_in(rest)
        if rest and not apps:
            print("Which app?"); return 1
        return off(apps, "--asleep" in a)
    if a[0] in ("back", "front"):
        every = [x.lower() for x in a[1:]] == ["all"]
        apps = [] if every else names_in(a[1:])
        if a[1:] and not apps and not every:
            print("Which app?"); return 1
        return (back if a[0] == "back" else front)(apps, every)
    if a[0] == "close":
        apps = names_in(a[1:])
        if not apps:
            print("Which app?"); return 1
        return close(apps)
    if a[0] == "fit" and not any(not mouse_down() or time.sleep(0.1) for _ in range(100)):
        return 0                                         # (never pulled out of their hand: after ten seconds it is left alone)
    with locked():
        items = sync(titles=a[0] == "list")
        if a[0] == "fit":                                # the free part of the screen has changed
            box = canvas()
            if items and box:
                fit(items, box)
            return 0
    if a[0] == "raise":
        left = raise_all(items)
        if left:
            print(f"Still covered: {names(left)}.")
        return 0
    there, far = [e for e in items if not e.get("away")], [e for e in items if e.get("back")]
    small = [e for e in items if e.get("away") and e not in far]
    print(" ".join(([f"On my screen: {names(there)}."] if there else []) + ([f"Docked but minimised: {names(small)}."] if small else []) + ([f"At the back: {names(far)}."] if far else [])) or "Nothing of yours is on my screen.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
