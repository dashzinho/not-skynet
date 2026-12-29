"""Light activity watcher: remembers which app/window you are in and when you are idle, so Assistant has context.
Stores only app name + window title (never screen images) in activity.jsonl. Sensitive windows are stored as app only."""
import ctypes, json, os, re, time
import psutil
from ctypes import wintypes
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
from micuser import mic_user    # (app/core)

LOG = P.data("activity.jsonl")
IDLE_FILE = P.data("idle.txt")

# one watcher at a time: the server starts one on every launch
_me = os.getpid()
try:
    _mine = {_me, psutil.Process(_me).ppid()}
    for _p in psutil.process_iter(["pid", "ppid", "cmdline"]):
        if _p.info["pid"] in _mine or _p.info["ppid"] == _me:
            continue
        if any((a or "").lower().endswith("activity.py") for a in (_p.info["cmdline"] or [])) and _p.info["ppid"] not in _mine:
            # the venv launcher and its child both show activity.py: only exit for a watcher outside our own pair
            if psutil.Process(_p.info["pid"]).ppid() != _me:
                raise SystemExit
except psutil.Error:
    pass
u = ctypes.windll.user32
u.GetForegroundWindow.restype = ctypes.c_void_p
u.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
u.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
u.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
SENSITIVE_APP = re.compile(r"keepass|1password|bitwarden|lastpass|dashlane|passw", re.I)
SENSITIVE_TITLE = re.compile(r"password|passwort|mot de passe|login|log in|sign in|iban|bank|banque|ubs|revolut|paypal|card number|2fa|verification|secret|private", re.I)
SKIP_TITLE = re.compile(r"^(assistant|assistant orb)$", re.I)


class LII(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def idle_seconds():
    i = LII(ctypes.sizeof(LII), 0)
    u.GetLastInputInfo(ctypes.byref(i))
    return (ctypes.windll.kernel32.GetTickCount() - i.dwTime) / 1000.0


def foreground():
    h = u.GetForegroundWindow()
    if not h:
        return None
    n = u.GetWindowTextLengthW(h)
    buf = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(h, buf, n + 1)
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    try:
        app = psutil.Process(pid.value).name().removesuffix(".exe")
    except psutil.Error:
        app = "?"
    title = re.sub(r"^[^\w\[\(]+", "", buf.value.strip())
    if SENSITIVE_APP.search(app) or SENSITIVE_TITLE.search(title):
        title = ""
    return app, title[:140]


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", wintypes.DWORD)]


u.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(RECT)]
u.MonitorFromWindow.restype = ctypes.c_void_p
u.MonitorFromWindow.argtypes = [ctypes.c_void_p, wintypes.DWORD]
u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
u.GetShellWindow.restype = ctypes.c_void_p
u.GetDesktopWindow.restype = ctypes.c_void_p
u.FindWindowW.restype = ctypes.c_void_p
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]


def fullscreen():
    """The foreground window covers its whole monitor (a game, a film): Assistant should not chime in unprompted."""
    h = u.GetForegroundWindow()
    if not h or h in (u.GetShellWindow(), u.GetDesktopWindow(), u.FindWindowW(None, "Assistant stage")):      # (his own screen is no game)
        return False
    r = RECT()
    if not u.GetWindowRect(h, ctypes.byref(r)):
        return False
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    if not u.GetMonitorInfoW(u.MonitorFromWindow(h, 2), ctypes.byref(mi)):
        return False
    m = mi.rcMonitor
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


def write(app, title, idle, busy):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": int(time.time()), "app": app, "title": title, "idle": idle, **busy}, ensure_ascii=False) + "\n")


# the talk key (features/presence/talkkey.py): a key press that makes him listen. Settings "talkKey", default ctrl+alt+j.
def talk_key():
    try:
        import talkkey
        talkkey.start((P.settings() or {}).get("talkKey", "ctrl+alt+j"), lambda: P.call_app("/orbcmd", {"c": "listen", "s": "key"}, timeout=2))
    except Exception:
        pass


# Escape twice = stop (features/presence/escstop.py): it sees the Escape key only, and holds no key back. Settings "escapeStop".
def esc_stop():
    try:
        import escstop
        escstop.start(P)
    except Exception:
        pass


def main():
    talk_key()
    esc_stop()
    last, wrote = None, 0.0
    mic, n = "", 0
    while True:
        try:
            fg = foreground()
            secs = idle_seconds()
            idle = secs > 180
            try:        # seconds since the last key or mouse input, for the server's "he is back" check
                with open(IDLE_FILE, "w") as f:
                    f.write(str(int(secs)))
            except OSError:
                pass
            if n % 3 == 0:                  # the registry walk every ~9 s is plenty
                try:
                    mic = mic_user()
                except Exception:
                    mic = ""
            n += 1
            busy = {}
            try:
                if fullscreen():
                    busy["fs"] = True       # a game or a film in full screen
            except Exception:
                pass
            if mic:
                busy["mic"] = mic           # on a call or in voice chat
            bkey = tuple(sorted(busy.items()))
            if fg and not SKIP_TITLE.match(fg[1] or "") and fg[0] not in ("pythonw", "python", "AssistantOrb"):
                key = (fg, idle, bkey)
                # (also every ten minutes while nothing changes: three hours in one window is three hours, and a gap
                # with no entry at all means the PC was off or asleep)
                if key != last or time.time() - wrote > 600:
                    last = key; wrote = time.time()
                    write(fg[0], fg[1], idle, busy)
            elif last and (idle, bkey) != (last[1], last[2]):
                last = (last[0], idle, bkey)
                write(last[0][0], last[0][1], idle, busy)
        except Exception:
            pass
        time.sleep(3)


if __name__ == "__main__":
    main()
