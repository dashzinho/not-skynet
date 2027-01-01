"""The stage: Assistant's own screen (22 Nov 2026: "the screen where the orb is, is his canvas"; "really nice, not some msedge
app: clean, futuristic, it should feel like the OS interface"). One borderless window filling the monitor the orb is
on, with no frame, no taskbar button, never taking the keyboard. The page inside is the brain (os/): a program of its own,
found or started here, that also runs with no assistant. Started and stopped by the server, like the orb. While the page
does not come up this window stays hidden, and the desktop orb and the pop-ups do its work.
The page can ask the window to show, hide ("give me the screen back") or come forward over other windows on that
screen when he presents something."""
import ctypes, json, os, sys, threading, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
sys.path.insert(0, os.path.join(P.SCREEN, "os"))
import client  # noqa: E402
import press  # noqa: E402  (beside this file)
import sheets  # noqa: E402  (beside this file)
from ctypes import wintypes

_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "AssistantStageHost")
if ctypes.windll.kernel32.GetLastError() == 183:          # ERROR_ALREADY_EXISTS: one stage at a time
    if "--instead" not in sys.argv:
        sys.exit(0)
    import stuck                                          # (it runs, and the app has not heard from it for a minute)
    STUCK = stuck.end_others(__file__)
else:
    STUCK = 0

u32 = ctypes.WinDLL("user32")        # a private copy: its type declarations must not change pywebview's own calls
try:
    u32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))          # per-monitor v2: real pixels everywhere
except Exception:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
# keep drawing while covered or in the background: it is his screen even when a window sits over part of it
os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = ("--disable-features=CalculateNativeWinOcclusion "
                                                      "--disable-backgrounding-occluded-windows --disable-renderer-backgrounding")
import webview  # noqa: E402

u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u32.FindWindowW.restype = wintypes.HWND
u32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
u32.MonitorFromWindow.restype = wintypes.HMONITOR
u32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
u32.MonitorFromPoint.restype = wintypes.HMONITOR
u32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
u32.GetForegroundWindow.restype = wintypes.HWND
u32.SetForegroundWindow.argtypes = [wintypes.HWND]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


u32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
TITLE = "Assistant stage"
SWP_NOACTIVATE, SWP_NOMOVE, SWP_NOSIZE, SWP_SHOWWINDOW, SWP_ASYNC = 0x0010, 0x0002, 0x0001, 0x0040, 0x4000


def log(msg):
    try:
        with open(P.data("stage.log"), "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
    except OSError:
        pass


def endpoint():
    try:
        with open(P.ENDPOINT) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def screen():
    """The monitor the orb lives on (where they put it, as it was saved), else the one that is not the main screen, else
    the main screen: its full rectangle in real pixels."""
    mon = None
    orb = u32.FindWindowW("AssistantOrbWnd2", None)
    # (26 Dec 2026: its window was asked, and that lies at 0,0 until it is first drawn: started during a full-screen
    # game he opened on the main monitor)
    try:
        with open(P.data("orb.json"), encoding="utf-8") as f:
            at = json.load(f)
        mon = u32.MonitorFromPoint(wintypes.POINT(int(at["cx"]), int(at["cy"])), 0)      # (none: that screen is unplugged)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if not mon:
        # nothing chosen yet (a new install: the orb starts on the main screen): the screen that is not the main
        # one, on whichever side it is; with one screen, that one
        found = []
        CB = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(wintypes.RECT), ctypes.c_void_p)

        def each(h, dc, r, d):
            if not (r.contents.left == 0 and r.contents.top == 0):
                found.append(h)
            return 1
        cb = CB(each)
        u32.EnumDisplayMonitors.argtypes = [ctypes.c_void_p, ctypes.c_void_p, CB, ctypes.c_void_p]
        u32.EnumDisplayMonitors(None, None, cb, None)
        mon = wintypes.HMONITOR(found[0]) if found else (u32.MonitorFromWindow(orb, 2) if orb else u32.MonitorFromPoint(wintypes.POINT(10, 10), 1))
    mi = MONITORINFO(); mi.cbSize = ctypes.sizeof(MONITORINFO)
    u32.GetMonitorInfoW(mon, ctypes.byref(mi))
    r = mi.rcMonitor
    return r.left, r.top, r.right - r.left, r.bottom - r.top


BUILT = client.built()          # (now: an update that is only being tried does not end the one that runs)


def page():
    """The address of the brain's page, or None while it does not come up (screen/os/client.py)."""
    return client.running(P.HOME_DIR, P.STATE, BUILT, log)


def docked_over():
    """Their apps placed on the stage (app/features/abilities/pc/dock.py) stay over it, when it came forward under them."""
    try:
        with open(P.data("docked.json"), encoding="utf-8") as f:
            for e in sorted(json.load(f), key=lambda e: not e.get("under")):       # (one with no room beside the others: under them)
                if e.get("away"):                                  # (they minimised it)
                    continue
                w = wintypes.HWND(int(e.get("hwnd") or 0))
                pid = wintypes.DWORD()
                u32.GetWindowThreadProcessId(w, ctypes.byref(pid))
                if u32.IsWindow(w) and u32.IsWindowVisible(w) and (not e.get("pid") or pid.value == e["pid"]):   # (still that app's window)
                    # (through "always on top" and back: a plain "to the top" for another program's
                    # window is often refused, and the app then sits behind this screen; without waiting for it:
                    # an app that hangs must not hold this window up)
                    u32.SetWindowPos(w, wintypes.HWND(-1), 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | SWP_ASYNC)
                    u32.SetWindowPos(w, wintypes.HWND(-2), 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | SWP_ASYNC)
    except (OSError, ValueError, AttributeError, TypeError):
        pass


def docking():
    """The docking tool, for what it knows about the docked windows (app/features/abilities/pc/dock.py). None when it is not there."""
    where = os.path.join(P.ABILITIES, "pc")
    try:
        if where not in sys.path:
            sys.path.append(where)               # (last: nothing in that folder stands in for a module of this window)
        import dock
        return dock
    except Exception as exc:
        log(f"no docking: {exc}")
        return None


def dock_fit():
    """The docked apps into their place again, in a process of its own: an app that hangs holds only that one up."""
    try:
        import subprocess
        subprocess.Popen([sys.executable, os.path.join(P.ABILITIES, "pc", "dock.py"), "fit"], creationflags=0x08000000,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        log(f"docked apps not placed: {exc}")


def tend():
    """As long as this window runs: a docked app in use keeps the taskbar down as this screen itself does, and what
    they do by hand with it is noticed (dock.py tend())."""
    dock, seen, wrong = docking(), {}, ""
    while dock:
        time.sleep(0.2)
        try:
            if dock.tend(seen):
                dock_fit()
        except Exception as exc:
            if str(exc) != wrong:
                wrong = str(exc)
                log(f"docked apps: {wrong}")


def unmark_all():
    """What was marked for the docked apps is taken back before this process ends, and that never holds it up."""
    def clear():
        d = docking()
        if d:
            d.mark(list(d.marks()), False)
    t = threading.Thread(target=clear, daemon=True)
    t.start(); t.join(2)


def bye(code):
    unmark_all()
    os._exit(code)


class Stage:
    def __init__(self):
        self.win, self.box, self.shown, self.wanted = None, None, False, True

    def handle(self):
        """Looked up each time: taking the window off the taskbar makes Windows build it again, under another handle."""
        return u32.FindWindowW(None, TITLE)

    def on_ui(self, fn):
        """fn(form) on the window's own UI thread (making it visible this way does not activate it)."""
        try:
            import System
            from webview.platforms.winforms import BrowserView
            form = BrowserView.instances.get(self.win.uid)
            if form is None:
                return False
            form.Invoke(System.Action(lambda: fn(form)))
            return True
        except Exception as exc:
            log(f"ui call failed: {exc}")
            return False

    def take_keyboard(self, h):
        """He clicked into the terminal: the keyboard goes to the stage, and inside it to the page. Windows refuses a
        plain SetForegroundWindow here (24 Nov 2026: "the terminal opens, but I can't type, it types in my main
        screen"): the click lands in the browser's own process, so this one never "received the last input". Joining
        the input of the window in front for a moment is what Windows accepts; then the page itself is focused."""
        k32 = ctypes.windll.kernel32
        fg = u32.GetForegroundWindow()
        mine = k32.GetCurrentThreadId()
        ui = u32.GetWindowThreadProcessId(wintypes.HWND(h), None)
        other = u32.GetWindowThreadProcessId(fg, None) if fg else 0
        joined = [(a, b) for a, b in ((other, ui), (other, mine)) if a and b and a != b and u32.AttachThreadInput(a, b, True)]
        try:
            u32.SetForegroundWindow(wintypes.HWND(h))
            if u32.GetForegroundWindow() != h:                     # still refused: a tap on Alt lifts the lock
                u32.keybd_event(0x12, 0, 0, 0); u32.keybd_event(0x12, 0, 2, 0)
                u32.SetForegroundWindow(wintypes.HWND(h))
        finally:
            for a, b in joined:
                u32.AttachThreadInput(a, b, False)

        def inside(form):
            form.Activate()
            for get in (lambda: form.browser.webview, lambda: form.browser.web_view, lambda: form.Controls[0]):
                try:
                    get().Focus(); break
                except Exception:
                    continue
        self.on_ui(inside)
        docked_over()
        ok = (int(u32.GetForegroundWindow() or 0) & 0xFFFFFFFF) == (int(h or 0) & 0xFFFFFFFF)
        log(f"keyboard {'taken' if ok else 'NOT taken (Windows refused)'}")
        return ok

    def place(self, show=True, behind=False):
        self.wanted = bool(show)
        show = self.wanted and bool(PAGE)          # (nothing to see yet: the orb and the pop-ups are there)
        x, y, w, h = screen()
        fg = u32.GetForegroundWindow()

        def go(form):
            form.ShowInTaskbar = False
            form.SetBounds(x, y, w, h)
            if behind:
                form.SendToBack()
            form.Visible = bool(show)
            if behind:                 # (26 Dec 2026: every restart put it over the windows they had open there)
                form.SendToBack()
        self.on_ui(go)
        moved = self.box is not None and self.box != (x, y, w, h)
        self.box, self.shown = (x, y, w, h), bool(show)
        time.sleep(0.2)
        if fg and fg != self.handle():
            u32.SetForegroundWindow(fg)                            # his keyboard stays where it was
        if show:                                                   # (25 Dec 2026: shown again, it stood over the docked apps)
            docked_over()
            if moved:
                dock_fit()                                         # the screens changed: to where this one is now
        log(f"placed {'shown' if show else 'hidden'} at {x},{y} {w}x{h}")


stage = Stage()
if STUCK:
    log("the window before this one no longer answered; replaced")


class Api:
    def show(self, on=True):
        """Show the stage (or hide it: "give me the screen back")."""
        stage.place(bool(on))
        return True

    def quit(self):
        """His screen is turned off in the settings: the process ends, and is started again when it is turned on."""
        log("quit: turned off")
        threading.Timer(0.3, lambda: bye(0)).start()
        return True

    def front(self):
        """Over the other windows on his screen, without taking the keyboard (he presents something)."""
        h = stage.handle()
        if h and stage.shown:
            u32.SetWindowPos(h, wintypes.HWND(0), 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
            docked_over()
        return True

    def keyboard(self, on=True):
        """The stage may take the keyboard (for a terminal on it, and to type to the brain), and takes it now when on
        is "focus" (he clicked into it). Off: it never takes the keyboard again, as before."""
        h = stage.handle()
        if not h:
            return False
        GWL_EXSTYLE, WS_EX_NOACTIVATE = -20, 0x08000000
        u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        u32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        u32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        try:
            stage.win.focus = bool(on)       # (the window library puts "never activate" back each time it is activated, unless told it may have the focus)
        except Exception:
            pass
        ex = u32.GetWindowLongPtrW(h, GWL_EXSTYLE)
        u32.SetWindowLongPtrW(h, GWL_EXSTYLE, (ex & ~WS_EX_NOACTIVATE) if on else (ex | WS_EX_NOACTIVATE))
        if on == "focus" and stage.shown:
            stage.take_keyboard(h)
        return True

    def asking(self, on=True):
        """A question waits for their yes on the page (or no longer): their hand on its card is looked for (press.py)."""
        return hand.asking(bool(on))

    def size(self):
        return list(stage.box or screen())


hand, seen = press.Hand(), press.Steady()


def ours(x, y):
    """Is this window what is there, at this place of the screen?"""
    u32.WindowFromPoint.argtypes, u32.WindowFromPoint.restype = [wintypes.POINT], wintypes.HWND
    u32.GetAncestor.argtypes, u32.GetAncestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
    h = stage.handle()
    return bool(h and stage.shown and stage.box and u32.GetAncestor(u32.WindowFromPoint(wintypes.POINT(x, y)), 2) == h)


def look():
    """Can they see the Yes just now? One that a window before it covered a moment ago was not what they pressed."""
    try:
        at = stage.win.evaluate_js("window.answerSpot ? window.answerSpot() : null")
    except Exception:
        at = None
    seen.see(bool(at) and ours(int(at[0]) + stage.box[0], int(at[1]) + stage.box[1]), time.monotonic())


def under(x, y):
    """The answer that stands at this place of the screen on the page's card, if this window is what is there, and was."""
    if not ours(x, y) or not seen.long(time.monotonic()):
        return None
    return stage.win.evaluate_js(f"window.answerAt ? window.answerAt({x - stage.box[0]}, {y - stage.box[1]}) : null")


def lost():
    """The app that started this window is gone (another one runs): this one ends, and is started again by that one."""
    log("nobody reads what this window says: ended, to be started again")
    bye(0)


def own_folder():
    """Where the page keeps what it remembers, once the window before this one has let go of it: a folder still in
    use stops the browser inside from starting at all. None: it stays in use, and nothing is remembered this time."""
    folder = P.data("skynet-window")
    late = time.monotonic() + 15
    while os.path.exists(os.path.join(folder, "EBWebView", "lockfile")):       # (there for as long as a browser runs in it)
        if time.monotonic() > late:
            log("the folder of the window is in use; without it this time")
            return None
        time.sleep(0.3)
    return folder


def watch():
    """The page's program ended, or came up too late for the start: found again and shown. The assistant gone for a
    minute: exit. The screens changed (a monitor unplugged): placed again."""
    global PAGE
    gone, looked, pause = 0.0, time.monotonic(), 15
    while True:
        time.sleep(2)
        if time.monotonic() - looked > pause:
            if not PAGE or not client.who(P.STATE):
                was, PAGE = PAGE, page()
                if PAGE:
                    log("the page: shown again" if was else "the page: shown, late")
                    stage.win.load_url(PAGE)
                if bool(was) != bool(PAGE):
                    stage.place(stage.wanted)
            looked, pause = time.monotonic(), 15 if PAGE else min(300, pause * 2)       # (one that cannot start is tried less and less)
        if not endpoint():
            gone += 2
            if gone > 60:
                bye(0)
            continue
        gone = 0.0
        if stage.shown and stage.box and screen() != stage.box:
            stage.place(True)
        try:
            if stage.shown and stage.handle():
                sheets.mend(stage.handle(), log)
        except OSError:
            pass


def start():
    if not stage.win.events.loaded.wait(60):
        log("no page after a minute: ended, to be started again")
        bye(1)
    time.sleep(0.4)
    for _ in range(100):
        if stage.handle():
            break
        time.sleep(0.2)
    stage.place("--hidden" not in sys.argv, behind="--front" not in sys.argv)
    Api().keyboard(False)                  # (never the keyboard unless he clicks into it; after place(), which builds the window again)


if not endpoint():
    sys.exit("Assistant is not running.")
PAGE = page()
stage.win = webview.create_window(TITLE, **({"url": PAGE} if PAGE else {"html": "<body style='background:#07080c'>"}), js_api=Api(), width=1600, height=900,
                                  hidden=True, frameless=True, easy_drag=False, focus=False, background_color="#07080c", resizable=False)
threading.Thread(target=watch, daemon=True).start()
threading.Thread(target=start, daemon=True).start()
threading.Thread(target=tend, daemon=True).start()
threading.Thread(target=press.watch, args=(hand, under, lost), kwargs={"tick": look}, daemon=True).start()
FOLDER = own_folder()          # (the page remembers where each page of the brain has its place)
webview.start(private_mode=not FOLDER, **({"storage_path": FOLDER} if FOLDER else {}))
unmark_all()
