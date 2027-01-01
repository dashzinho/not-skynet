"""appkit: the base every app CLI stands on (the ones Assistant writes when it learns an app; app/features/abilities/apps).

A learnt app is one small CLI, `<app>.py <command> [args]`, next to a `selectors.json` that says how to find each
control. This module gives every one of them the same guarantees, so none has to get them right by itself:

- One answer, always: a single line of JSON on stdout, {"ok": true, "result": ...} or {"ok": false, "error",
  "hint", "seen"}; exit code 0 (done), 1 (the app said no / not found), 2 (bad arguments), 3 (timed out), 4 (a bug).
- Never hangs: a watchdog ends the run with a timeout answer (a stuck app cannot freeze Assistant).
- One at a time: a lock per app, so two commands never interleave their clicks.
- Finds the app: running window by process or title, launched if needed (exe, Start-menu app id or link), waited
  for, restored if minimised.
- Finds controls robustly: each selector is a list of alternatives (automation id first, then name, then position),
  each waited for. When a later alternative is the one that worked, the run is logged as a "fallback", so the nightly
  repair can promote it before the first one breaks for good. When none works, the answer lists what IS there.
- Acts without the mouse where it can: Invoke / Toggle / Select / Expand / Value patterns first; a real click or keys
  only as a fallback (they need the window in front).
- Every run is logged to <state>/apps/<app>.jsonl (command, ok, time, error; the arguments of read-only commands),
  which `onboard.py health` and `onboard.py repair-begin` read.
- Works in the background (Background): an app in the tray or behind his windows is driven without the mouse, without
  taking his focus, and put back as it was; web pages are read whole through their text (page_text).
- Acts for him only on his own yes (Confirm): prepared, asked, and done exactly as prepared, once, only if his
  recorded answer after the question is a clear yes.

Usage in a learnt app's CLI:

    import appkit as K
    app = K.App("notepad", process="Notepad.exe", title_re=".*Notepad", launch=["exe:notepad.exe"])
    cli = K.Cli(app, __file__)

    @cli.command("text", "the text in the open tab", safe=True, example=[])
    def text(a):
        return {"text": app.read("editor")}

    if __name__ == "__main__":
        cli.run()
"""
import argparse, json, os, re, subprocess, sys, threading, time, traceback
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

LOGS = os.path.join(P.STATE, "apps")
DEFAULT_TIMEOUT = 45          # seconds for a whole run
FIND_TIMEOUT = 8              # seconds to wait for one control


def _utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


class AppError(Exception):
    """The app could not do it: said plainly, with a hint and what was seen instead."""
    def __init__(self, message, hint="", seen=None, code=1):
        super().__init__(message)
        self.hint, self.seen, self.code = hint, seen or [], code


# ---------------------------------------------------------------- the answer

class _Run:
    """One run: exactly one answer, whatever happens (done, error, timeout, crash)."""
    def __init__(self, app, command):
        self.app, self.command, self.t0 = app, command, time.time()
        self.lock = threading.Lock(); self.done = False
        self.fallbacks = []
        self.args = None                                         # logged for read-only commands only (a repair reruns them)

    def answer(self, body, code, logged=None):
        with self.lock:
            if self.done:
                return
            self.done = True
        if _reached:
            code, body = NEEDS_SCREEN, {"error": "this needs the screen", "needs_screen": True}
        body = {"ok": code == 0, "app": self.app, "command": self.command, **body, "ms": int((time.time() - self.t0) * 1000)}
        try:
            sys.stdout.write(json.dumps(body, ensure_ascii=False, default=str) + "\n"); sys.stdout.flush()
        except Exception:
            pass
        _log(self.app, {"cmd": self.command, "ok": code == 0, "code": code, "ms": body["ms"],
                        "error": (logged or body.get("error", ""))[:200], "fallback": self.fallbacks[:5],
                        **({"seen": len(body.get("seen") or [])} if body.get("seen") else {}),
                        **({"args": self.args} if self.args is not None else {})})


def _log(app, entry):
    try:
        os.makedirs(LOGS, exist_ok=True)
        entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **entry}
        if os.environ.get("NOTSKYNET_APP_CHECK"):               # a run made by the check or a repair, not by a request of his
            entry["check"] = True
        with open(os.path.join(LOGS, f"{app}.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


class _Lock:
    """One command per app at a time (a file lock; released by the OS if the process dies)."""
    def __init__(self, app, wait=30):
        self.path, self.wait, self.f = os.path.join(LOGS, f"{app}.lock"), wait, None

    def __enter__(self):
        import msvcrt
        os.makedirs(LOGS, exist_ok=True)
        self.f = open(self.path, "a+")
        end = time.time() + self.wait
        while True:
            try:
                self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1); return self
            except OSError:
                if os.environ.get("NOTSKYNET_APP_NO_SCREEN") == "1":        # (what has the app is on the screen: wait there, not here)
                    self.f.close()
                    _reached.append("the app, in use")
                    raise AppError("this needs the screen", code=NEEDS_SCREEN)
                if time.time() > end:
                    raise AppError("another command for this app is still running", "wait a moment and try again")
                time.sleep(0.2)

    def __exit__(self, *a):
        try:
            import msvcrt
            self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
        except Exception:
            pass
        try:
            self.f.close()
        except Exception:
            pass


# ---------------------------------------------------------------- the app

def pids_of(process):
    """Process ids whose executable name is one of `process` (a name or a list; case does not matter)."""
    import psutil
    names = {p.lower() for p in ([process] if isinstance(process, str) else process or [])}
    out = []
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if (p.info["name"] or "").lower() in names:
                out.append(p.info["pid"])
        except Exception:
            pass
    return out


def top_windows(pids):
    """[(hwnd, title)] of the visible, titled top-level windows of these processes: the fast way (milliseconds, where
    a UI Automation walk of the desktop takes a second or more)."""
    import ctypes
    from ctypes import wintypes as W
    u, want, out = ctypes.windll.user32, set(pids or []), []

    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(h, _):
        pid = W.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value in want and u.IsWindowVisible(h) and not u.GetWindow(h, 4):     # 4 = GW_OWNER: main windows only
            n = u.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1)
                out.append((h, b.value))
        return True
    if want:
        u.EnumWindows(each, 0)
    return out


def search_stuck(limit=6):
    """True when Windows Search runs but no longer answers. Apps that ask Windows for a folder as they start then wait for
    ever, with no window (26 Dec 2026: WhatsApp, "restarted" twice for nothing)."""
    ask = "import comtypes; comtypes.CoCreateInstance(comtypes.GUID('{7D096C5F-AC08-4F1F-BEB7-5C22C517CE39}'), clsctx=4)"
    try:
        subprocess.run([sys.executable, "-c", ask], capture_output=True, timeout=limit, creationflags=0x08000000)
    except subprocess.TimeoutExpired:
        return True
    except Exception:
        pass
    return False


SEARCH_FIX = ("taskkill /f /im SearchIndexer.exe; Start-Sleep 3; Start-Service WSearch")


class App:
    """process: exe name(s) of the app's window owner; title_re: its window title (needed for apps whose window
    belongs to another process, like Store apps under ApplicationFrameHost.exe); launch: ways to start it, tried in
    order: "exe:<path or name on PATH>", "appid:<Start-menu AppID>", "uri:<scheme:...>", "link:<.lnk path>"."""

    def __init__(self, name, process=None, title_re=None, launch=None, selectors=None, start_wait=25, restart_stuck=False):
        self.name, self.process, self.title_re = name, process, title_re
        self.launch_ways = launch or []
        self.start_wait = start_wait
        self.restart_stuck = restart_stuck      # running with no window at all: end it and start it again, unasked (nothing is open in it)
        self.selectors_file = selectors
        self._sel = None
        self._run = None
        self._win = None
        self.began = False                      # this command started it (looked, below)

    # -- selectors: name -> [alternatives]; kept in selectors.json so a repair is a data edit, not a code edit
    def selectors(self):
        if self._sel is None:
            self._sel = {}
            if self.selectors_file and os.path.exists(self.selectors_file):
                with open(self.selectors_file, encoding="utf-8") as f:
                    self._sel = json.load(f)
        return self._sel

    # -- the window
    def windows(self):
        from pywinauto import Desktop
        d = Desktop(backend="uia")
        found = []
        if self.process:
            for pid in pids_of(self.process):
                try:
                    found += d.windows(process=pid, visible_only=True)
                except Exception:
                    pass
        elif self.title_re:
            try:
                found = d.windows(title_re=self.title_re, visible_only=True)
            except Exception:
                found = []
        if self.title_re:
            rx = re.compile(self.title_re)
            titled = [w for w in found if rx.search(_safe(w.window_text))]
            found = titled or ([] if not self.process else found)
        found = [w for w in found if _safe(w.window_text) or self.title_re is None]

        def area(w):
            try:
                r = w.rectangle(); return r.width() * r.height()
            except Exception:
                return 0
        return sorted(found, key=area, reverse=True)

    def running(self):
        if self.process and not self.title_re:
            return bool(top_windows(pids_of(self.process)))
        return bool(self.windows())

    def start(self):
        """Start the app the first way that works; True when one was tried."""
        for way in self.launch_ways:
            kind, _, target = str(way).partition(":")
            try:
                if kind == "exe":
                    subprocess.Popen([os.path.expandvars(target)], creationflags=0x00000008 | 0x00000200, close_fds=True)
                elif kind == "appid":
                    subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{target}"])
                elif kind in ("uri", "link"):
                    os.startfile(os.path.expandvars(target))
                else:
                    continue
                self.began = True
                return True
            except Exception:
                continue
        return False

    def unstick(self, find):
        """It runs and shows no window, however long it is waited for: why, or a fresh start (once). What `find` finds."""
        pids = pids_of(self.process) if self.process else []
        if not pids:
            return None
        if search_stuck():
            raise AppError(f"{self.name} cannot open: Windows Search has stopped answering, and {self.name} waits for it",
                           "starting the app again does not help, do not try. Tell them; restarting the PC cures it, or, with one administrator click of "
                           f"theirs, this in an elevated PowerShell: {SEARCH_FIX}")
        if not self.restart_stuck or find():
            return find()
        import psutil
        for pid in pids:
            try:
                psutil.Process(pid).kill()
            except Exception:
                pass
        time.sleep(1.0)
        return self._wait_for(find, self.start_wait) if self.start() else None

    @staticmethod
    def _wait_for(find, secs):
        end = time.time() + secs
        while True:
            got = find()
            if got or time.time() >= end:
                return got
            time.sleep(0.5)

    def window(self, launch=True, timeout=None):
        """The app's main window (restored if minimised); started and waited for when `launch`."""
        if self._win is not None:
            return self._win
        ws = self.windows()
        if not ws and launch:
            if not self.start():
                raise AppError(f"{self.name} is not running and could not be started", "check the launch ways in the CLI (onboard.py find)")
            ws = self._wait_for(self.windows, timeout or self.start_wait) or self.unstick(self.windows) or []
            if ws:
                time.sleep(1.0)                 # let it finish drawing its controls
        if not ws:
            if launch:
                raise AppError(f"{self.name} did not open a window in time", "it may be slow to start, or its window title changed (onboard.py find)")
            return None
        w = ws[0]
        try:
            if w.is_minimized():
                w.restore()
        except Exception:
            pass
        self._win = w
        return w

    def focus(self):
        w = self.window()
        try:
            w.set_focus()
        except Exception:
            try:
                import ctypes
                ctypes.windll.user32.SetForegroundWindow(w.handle)
            except Exception:
                pass
        time.sleep(0.15)
        return w

    # -- controls
    def find(self, what, timeout=FIND_TIMEOUT, within=None):
        """A control, by selector name (from selectors.json) or a criteria dict / list of dicts:
        {"auto_id", "title", "title_re", "control_type", "class_name", "found_index"}."""
        alts = self.selectors().get(what) if isinstance(what, str) else what
        if alts is None:
            raise AppError(f"no selector called {what!r}", "add it to selectors.json (onboard.py tree to see the controls)", code=4)
        if isinstance(alts, dict):
            alts = [alts]
        base = within or self.window()
        from pywinauto import Desktop
        spec_root = Desktop(backend="uia").window(handle=base.handle) if within is None else None
        per = max(1.0, timeout / max(1, len(alts)))
        for i, crit in enumerate(alts):
            crit = {k: v for k, v in crit.items() if k in ("auto_id", "title", "title_re", "control_type", "class_name", "found_index")}
            try:
                if spec_root is not None:
                    el = spec_root.child_window(**crit).wait("exists", timeout=per if i else max(per, 2.0), retry_interval=0.25)
                else:
                    el = base.descendants(**{k: v for k, v in crit.items() if k != "found_index"})[crit.get("found_index", 0)]
                if i and self._run is not None:
                    self._run.fallbacks.append({"selector": what if isinstance(what, str) else "inline", "used": i})
                return el
            except Exception:
                continue
        ct = (alts[0] or {}).get("control_type")
        raise AppError(f"could not find {what if isinstance(what, str) else alts[0]}",
                       "the app may have changed: compare with `tree` and fix selectors.json",
                       seen=self.nearby(ct))

    def exists(self, what, timeout=1.5):
        try:
            self.find(what, timeout=timeout); return True
        except AppError:
            return False

    def nearby(self, control_type=None, limit=25):
        """What is actually there: named controls (of that type first), for an error answer."""
        out = []
        try:
            for info in walk(self.window().element_info, max_nodes=600):
                if control_type and info.control_type != control_type:
                    continue
                label = describe(info)
                if label and (info.name or info.automation_id):
                    out.append(label)
                if len(out) >= limit:
                    break
        except Exception:
            pass
        return out

    # -- actions (patterns first: no mouse, no focus needed)
    def click(self, what, timeout=FIND_TIMEOUT):
        el = self.find(what, timeout)
        for how in ("invoke", "toggle", "select", "expand"):
            try:
                {"invoke": lambda: el.iface_invoke.Invoke(), "toggle": lambda: el.iface_toggle.Toggle(),
                 "select": lambda: el.iface_selection_item.Select(), "expand": lambda: el.iface_expand_collapse.Expand()}[how]()
                return how
            except Exception:
                continue
        self.focus()
        el.click_input()
        return "click"

    def set_text(self, what, text, timeout=FIND_TIMEOUT):
        el = self.find(what, timeout)
        try:
            el.iface_value.SetValue(str(text)); return "value"
        except Exception:
            pass
        self.focus()
        try:
            el.set_focus()
        except Exception:
            el.click_input()
        el.type_keys("^a{BACKSPACE}", set_foreground=False)
        el.type_keys(_keys_literal(str(text)), with_spaces=True, with_newlines=True, set_foreground=False)
        return "keys"

    def read(self, what, timeout=FIND_TIMEOUT):
        el = self.find(what, timeout)
        return read_element(el)

    def keys(self, keys):
        """Keys to the app's window, pywinauto syntax: ^s (ctrl+s), %{F4} (alt+F4), {ENTER}, plain text."""
        w = self.focus()
        w.type_keys(keys, with_spaces=True, set_foreground=True)

    def wait_until(self, test, timeout=10, every=0.3, what="the app to be ready"):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if test():
                    return True
            except Exception:
                pass
            time.sleep(every)
        raise AppError(f"timed out waiting for {what}")

    def shot(self):
        """A small picture of the app's window (to check how it looks); its path."""
        import tempfile
        w = self.window()
        im = window_image(w.handle) or w.capture_as_image()
        im.thumbnail((1280, 800))
        p = os.path.join(tempfile.gettempdir(), f"assistant-{self.name}-{int(time.time() * 1000)}.png")
        im.save(p)
        return p


def window_image(hwnd):
    """The window's own pixels (PrintWindow, full content): right even when it is behind other windows or the PC is
    locked (a desktop screenshot then shows the lock screen). None when that fails or comes out blank."""
    try:
        import ctypes
        from ctypes import wintypes as W
        from PIL import Image
        u, g = ctypes.windll.user32, ctypes.windll.gdi32
        r = W.RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(r)):
            return None
        w, h = r.right - r.left, r.bottom - r.top
        if w <= 0 or h <= 0:
            return None
        hdc = u.GetWindowDC(hwnd); mdc = g.CreateCompatibleDC(hdc); bmp = g.CreateCompatibleBitmap(hdc, w, h)
        try:
            g.SelectObject(mdc, bmp)
            if not u.PrintWindow(hwnd, mdc, 2):            # PW_RENDERFULLCONTENT: web views and GPU windows too
                return None

            class BIH(ctypes.Structure):
                _fields_ = [("size", ctypes.c_uint32), ("w", ctypes.c_int32), ("h", ctypes.c_int32), ("planes", ctypes.c_uint16),
                            ("bits", ctypes.c_uint16), ("comp", ctypes.c_uint32), ("img", ctypes.c_uint32), ("xp", ctypes.c_int32),
                            ("yp", ctypes.c_int32), ("used", ctypes.c_uint32), ("imp", ctypes.c_uint32)]
            bi = BIH(40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
            buf = ctypes.create_string_buffer(w * h * 4)
            if not g.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0):
                return None
            im = Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)
            return None if im.getextrema() == ((0, 0), (0, 0), (0, 0)) else im
        finally:
            g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
    except Exception:
        return None


def _safe(f):
    try:
        return f() or ""
    except Exception:
        return ""


def _keys_literal(text):
    # pywinauto's key syntax gives + ^ % ~ ( ) { } [ ] a meaning: type them as themselves
    return re.sub(r"([+^%~(){}\[\]])", r"{\1}", text)


def read_element(el):
    for get in (lambda: el.iface_value.CurrentValue, lambda: el.iface_text.DocumentRange.GetText(-1), lambda: el.window_text(),
                lambda: el.legacy_properties().get("Value"), lambda: el.element_info.name):
        try:
            v = get()
            if v:
                return v
        except Exception:
            continue
    return ""


# ---------------------------------------------------------------- the control tree (for onboarding and repairs)

def walk(info, max_depth=12, max_nodes=1500):
    """Every control under `info` (an element_info), breadth first, bounded."""
    seen, queue = 0, [(info, 0)]
    while queue and seen < max_nodes:
        node, d = queue.pop(0)
        if d:
            yield node
        seen += 1
        if d < max_depth:
            try:
                queue += [(c, d + 1) for c in node.children()]
            except Exception:
                pass


def describe(info):
    try:
        bits = [info.control_type or "?"]
        if info.name:
            bits.append(json.dumps(info.name[:60], ensure_ascii=False))
        if info.automation_id:
            bits.append(f"#{info.automation_id[:50]}")
        return " ".join(bits)
    except Exception:
        return ""


def tree_lines(info, depth=8, max_nodes=400, filt=None):
    """The control tree as short indented lines (ControlType "name" #auto_id); with filt, only matching lines with
    their path."""
    lines, count = [], [0]
    rx = re.compile(re.escape(filt), re.I) if filt else None

    def rec(node, d, path):
        if count[0] >= max_nodes or d > depth:
            return
        try:
            kids = node.children()
        except Exception:
            kids = []
        for c in kids:
            if count[0] >= max_nodes:
                return
            label = describe(c)
            count[0] += 1
            if rx is None:
                lines.append("  " * d + label)
            elif rx.search(label):
                lines.append(" > ".join(path + [label]))
            rec(c, d + 1, path + [label] if rx else path)
    rec(info, 0, [])
    if count[0] >= max_nodes:
        lines.append(f"... (stopped at {max_nodes} controls: narrow it with a filter or a smaller depth)")
    return lines


def tree_stats(info, max_nodes=1500):
    """How well the app describes itself to UI Automation: how many controls, how many named, how many with ids."""
    n = named = ids = 0
    types = {}
    for c in walk(info, max_nodes=max_nodes):
        n += 1
        try:
            if c.name:
                named += 1
            if c.automation_id:
                ids += 1
            types[c.control_type] = types.get(c.control_type, 0) + 1
        except Exception:
            pass
    verdict = "none" if n < 5 else "good" if (named + ids) / max(1, n) > 0.5 and n >= 15 else "sparse"
    return {"controls": n, "named": named, "with_ids": ids, "verdict": verdict,
            "types": dict(sorted(types.items(), key=lambda x: -x[1])[:8])}


# what a person can act on in a screen: the raw material of an app's feature map (onboard.py survey)
ACTIONABLE = {"Button", "SplitButton", "MenuItem", "TabItem", "CheckBox", "RadioButton", "ComboBox", "Edit", "Slider", "Hyperlink"}


def controls(info, max_nodes=30000, limit=400):
    """The controls of a window a person could use, each once: [{"type", "name", "id"}]. Rows of data (chats, tracks,
    files) are not controls; a long link is content, not a feature; "3 unread" and "5 unread" are one control."""
    out, seen = [], set()
    for n in walk(info, max_depth=60, max_nodes=max_nodes):
        try:
            t, name, aid = n.control_type, re.sub(r"\s+", " ", n.name or "").strip(), n.automation_id or ""
        except Exception:
            continue
        if t not in ACTIONABLE or not (name or aid) or (t == "Hyperlink" and len(name) > 40):
            continue
        label = name[:60] or "#" + aid[:40]
        key = (t, fold(re.sub(r"\d+", "#", label)))
        if key in seen:
            continue
        seen.add(key)
        out.append({"type": t, "name": label, **({"id": aid[:40]} if aid and name else {})})
        if len(out) >= limit:
            break
    return out


import contextlib


@contextlib.contextmanager
def shown(app):
    """The app's window, for a command that only looks (tree, controls, shot, probe-selectors): the one on screen, or,
    when the app sits in the tray, its hidden one shown behind his windows for the moment and put back (23 Nov 2026:
    these answered "whatsapp is not running" while WhatsApp was in the tray, so a repair there could not even look)."""
    w = app.window(launch=False)
    if w is not None:
        yield w
        return
    if not (app.process and pids_of(app.process)):
        raise AppError(f"{app.name} is not running", "run `open` first")
    with Background(app, ready_timeout=6.0) as b:
        app._win = b.w
        try:
            yield b.w
        finally:
            app._win = None


# ---------------------------------------------------------------- the CLI

class _Unread(Exception):
    """What was wrong with the arguments, in argparse's words."""


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _Unread(message)


def takes(args):
    """The arguments of a command in one line, choices named: a missing value is then one more call, not a look at --help first."""
    out = []
    for flag, kw in args:
        value = kw.get("metavar") or ("|".join(map(str, kw["choices"])) if kw.get("choices") else flag.strip("-").upper())
        one = (value if not flag.startswith("-") else flag if "store_" in str(kw.get("action", "")) else f"{flag} {value}") + ("..." if kw.get("nargs") in ("+", "*") else "")
        out.append(one if not flag.startswith("-") and kw.get("nargs") not in ("?", "*") or kw.get("required") else f"[{one}]")
    return " ".join(out)


class Cli:
    """The command line of a learnt app. Commands are registered with @cli.command(name, help, args=[...],
    safe=True|False, launch=True|False, example=[...]). `safe` means read-only (changes nothing: the validator may
    run it on its own, with `example` as its arguments); `launch` means it needs the app running (started if not).
    Built in: commands, status, open, tree, controls, shot, probe-selectors."""

    def __init__(self, app, file=None, timeout=DEFAULT_TIMEOUT):
        self.app, self.timeout, self.cmds = app, timeout, {}
        self.file = os.path.basename(file) if file else f"{app.name}.py"      # (what is typed: nvidia_app.py, not nvidia-app.py)
        if file and app.selectors_file is None:
            app.selectors_file = os.path.join(os.path.dirname(os.path.abspath(file)), "selectors.json")
        self._builtins()

    def command(self, name, help="", args=None, safe=False, launch=True, example=None, timeout=None):
        def reg(fn):
            self.cmds[name] = {"fn": fn, "help": help, "args": args or [], "safe": safe, "launch": launch,
                               "example": example, "timeout": timeout}
            return fn
        return reg

    def _builtins(self):
        app = self.app

        @self.command("commands", "every command, its arguments and whether it is read-only", safe=True, launch=False, example=[])
        def _commands(a):
            return [{"name": n, "help": c["help"], "args": [x[0] for x in c["args"]], "safe": c["safe"],
                     **({"example": c["example"]} if c["example"] is not None else {})} for n, c in self.cmds.items()]

        @self.command("status", "is it running, and its window title", safe=True, launch=False, example=[])
        def _status(a):
            pids = pids_of(app.process) if app.process else []
            if app.process and not app.title_re:
                ws = top_windows(pids)
                return {"running": bool(pids), "title": ws[0][1] if ws else None, **({"in_tray": True} if pids and not ws else {})}
            w = app.window(launch=False)
            if not w and pids:                                   # running, but with no window shown: in the tray
                return {"running": True, "title": None, "in_tray": True}
            return {"running": bool(w), "title": _safe(w.window_text) if w else None}

        @self.command("open", "start it (or bring it back) and wait for its window", launch=True)
        def _open(a):
            w = app.window(); app.focus()
            return {"title": _safe(w.window_text)}

        @self.command("tree", "its controls, to find or repair selectors", safe=True, launch=False,
                      args=[("--filter", {"help": "only controls matching this text"}), ("--depth", {"type": int, "default": 8}),
                            ("--max", {"type": int, "default": 300})], example=["--max", "40"])
        def _tree(a):
            with shown(app) as w:
                return {"title": _safe(w.window_text), "tree": tree_lines(w.element_info, a.depth, a.max, a.filter)}

        @self.command("controls", "what the screen it shows now lets a person do (its buttons, menus, tabs, fields): for the feature map",
                      safe=True, launch=False, args=[("--max", {"type": int, "default": 400})], example=["--max", "30"])
        def _controls(a):
            with shown(app) as w:
                return {"title": _safe(w.window_text), "controls": controls(w.element_info, limit=a.max)}

        @self.command("shot", "a small picture of its window (path); Read it to see it", launch=False)
        def _shot(a):
            with shown(app):
                return {"path": app.shot()}

        @self.command("probe-selectors", "which selectors still find their control (and with which alternative)", safe=True, launch=False, example=[])
        def _probe(a):
            out = {}
            with shown(app):
                for name, alts in app.selectors().items():
                    alts = [alts] if isinstance(alts, dict) else alts
                    hit = None
                    for i, crit in enumerate(alts):
                        if app.exists([crit], timeout=1.0):
                            hit = i; break
                    out[name] = "missing" if hit is None else "ok" if hit == 0 else f"fallback {hit}"
            return out

    def parser(self):
        p = _Parser(prog=self.file, description=f"{self.app.name}: every command prints one line of JSON")
        sub = p.add_subparsers(dest="cmd")
        for n, c in self.cmds.items():
            sp = sub.add_parser(n, help=c["help"])
            for flag, kw in c["args"]:
                sp.add_argument(flag, **kw)
        return p

    def run(self, argv=None):
        _utf8()
        argv = sys.argv[1:] if argv is None else argv
        p = self.parser()
        cmd = argv[0] if argv else ""
        if cmd in ("--help", "-h", "help") and "commands" in self.cmds:      # asked the usual way: the same answer as `commands`
            cmd, argv = "commands", ["commands"]
        run = _Run(self.app.name, cmd or "?")
        if cmd not in self.cmds:
            run.answer({"error": f"unknown command {cmd!r}" if cmd else "no command given",
                        "hint": "commands: " + ", ".join(self.cmds)}, 2)
            sys.exit(2)
        c = self.cmds[cmd]
        if argv[1:] in (["--help"], ["-h"]):
            run.answer({"result": {"help": c["help"], "takes": takes(c["args"]), "about": {f: k["help"] for f, k in c["args"] if k.get("help")}}}, 0)
            sys.exit(0)
        try:
            a = p.parse_args(argv)
        except _Unread as e:
            run.answer({"error": f"{cmd}: {e}", "hint": f"{self.file} {cmd} {takes(c['args'])}".rstrip()}, 2, logged="bad arguments")      # (what they said is not written to the log)
            sys.exit(2)
        if c["safe"]:
            run.args = [str(x)[:80] for x in argv[1:]][:8]
        limit = c["timeout"] or self.timeout

        def expire():
            looked(self.app, cmd, c["safe"])
            run.answer({"error": f"timed out after {limit} s", "hint": "the app may be stuck or showing a dialog: `shot` to look"}, 3)
            os._exit(3)
        dog = threading.Timer(limit, expire); dog.daemon = True; dog.start()
        self.app._run = run
        looked(self.app, cmd, c["safe"])         # (before it, too: it is not closed while a command is at work in it)
        code, began = 0, time.time()
        try:
            if _reached:
                raise AppError("this needs the screen", code=NEEDS_SCREEN)
            _running.append(cmd)
            if c["launch"]:
                with _Lock(self.app.name):
                    self.app.window()
                    result = c["fn"](a)
            else:
                result = c["fn"](a)
            if not c["safe"] and not (c["args"] and not argv[1:]):   # (without a value a command that could change something only looks)
                _no_way_back(self.app.name, cmd, began, result)
            run.answer({"result": result}, 0)
        except AppError as e:
            code = e.code
            run.answer({"error": str(e), **({"hint": e.hint} if e.hint else {}), **({"seen": e.seen} if e.seen else {})}, code)
        except Exception as e:
            code = 4
            tb = traceback.format_exc().strip().splitlines()
            _log(self.app.name, {"cmd": cmd, "bug": tb[-6:]})
            run.answer({"error": f"{type(e).__name__}: {str(e)[:200]}", "hint": "a bug in this CLI: see the log in state/apps"}, 4)
        dog.cancel()
        looked(self.app, cmd, c["safe"])
        sys.stdout.flush()
        os._exit(code)          # no lingering COM or UIA threads keep the process alive


def looked(app, cmd, safe):
    """An app that was started only to look something up is closed again when it is not needed any more (leave.py: some
    seconds later, so that a second look need not start it anew). A command that does something, or `open`, means it is
    wanted: then it stays. One with a window open already is never closed; one that sat in the tray goes back there."""
    if cmd in ("commands", "status") or os.name != "nt":
        return
    mark = os.path.join(LOGS, f"{app.name}.looked")
    try:
        there = os.path.exists(mark) and time.time() - os.path.getmtime(mark) < 120      # (an older one is left by a watcher that was stopped)
        if not (safe or cmd == "shot"):
            if os.path.exists(mark):
                os.remove(mark)
        elif there:
            os.utime(mark)
        elif app.began and app.process:
            os.makedirs(LOGS, exist_ok=True)
            with open(mark, "w", encoding="utf-8") as f:
                json.dump({"process": app.process}, f)
            subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "leave.py"), mark],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000 | 0x00000200, close_fds=True)
    except Exception:
        pass                                    # (an app left open is no reason to lose the answer)


def _no_way_back(name, cmd, began, result):
    """A command changed something and noted no way back: that is noted too, once, so "undo that" says so plainly instead
    of taking back something older and calling it this. (25 Dec 2026: of 24 learnt apps 14 left no note at all.)"""
    if testing() or cmd in ("open", "undo") or isinstance(result, dict) and ("prepared" in result or "nothing_changed_yet" in result):
        return
    try:
        import notskynet_paths as _P
        sys.path.insert(0, os.path.join(_P.ABILITIES, "pc"))
        import undo
        if not any(float(e.get("t") or 0) >= began - 0.1 for e in undo.read()[-5:]):
            undo.note("final", f"the last thing I did in {name.replace('-', ' ').title()} ({cmd.replace('-', ' ')})", why="it has no way back of its own; tell me what it should be")
    except Exception:
        pass


# ---------------- working in the background, and acting for him only on his own yes ----------------
# Learnt with WhatsApp (22 Nov 2026), for every app that comes after it:
# - An app closed to the tray has a hidden window whose page is not exposed to UI Automation. Show it behind his
#   windows without activating it (Background), and put it back exactly as it was afterwards.
# - Opening things in a web page (WebView2, Electron) can activate the app: anything he types in that moment lands in
#   it. While a command works, the app may not become the active window (no-activate style plus a guard that hands
#   his focus straight back). The focus can sit in a child process (msedgewebview2.exe), not the main window: "the
#   app is in front" means any window of its process family.
# - In web pages: rows open with the accessible default action (no mouse); inputs take text through the Value pattern;
#   rich editors ignore it and need real keys, after the accessible "take focus" selection (UIA SetFocus does not
#   reach them); text is read whole through the page's Text pattern (RangeFromChild), and lists are virtualised (only
#   what is on screen exists).
# - Anything that acts for him (send, post, buy, delete) is two steps (Confirm): prepare it, ask him, and do it only
#   if his own recorded answer after the question is a yes. The tool checks that itself; a flag the model could set
#   is not enough.

def family(process):
    """The process ids of an app and of every process it started (the WebView2 / Electron page lives in a child)."""
    import psutil
    out = set()
    for pid in pids_of(process):
        out.add(pid)
        try:
            out.update(c.pid for c in psutil.Process(pid).children(recursive=True))
        except psutil.Error:
            pass
    return out


def main_window(process, window_class=None, title_prefix=None, title_re=None):
    """The app's main window, visible or hidden (an app in the tray keeps a hidden one): unowned, top-level, of its
    process, optionally of this class and starting with this title. With neither given, the largest one (whose
    title matches title_re, if any does). None if there is none."""
    import ctypes
    from ctypes import wintypes as W
    u, pids, found = ctypes.windll.user32, set(pids_of(process)), []

    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(h, _):
        pid = W.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value in pids and not u.GetWindow(h, 4):
            c = ctypes.create_unicode_buffer(256); u.GetClassNameW(h, c, 256)
            t = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, t, 256)
            if (not window_class or c.value == window_class) and (not title_prefix or t.value.startswith(title_prefix)) and t.value:
                found.append(h)
        return True
    if pids:
        u.EnumWindows(each, 0)
    if len(found) > 1 and not (window_class or title_prefix):
        def title(h):
            t = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, t, 256); return t.value

        def area(h):
            r = W.RECT(); u.GetWindowRect(h, ctypes.byref(r)); return (r.right - r.left) * (r.bottom - r.top)
        if title_re:
            rx = re.compile(title_re)
            found = [h for h in found if rx.search(title(h))] or found
        found.sort(key=area, reverse=True)
    return found[0] if found else None


def give_focus(hwnd):
    """Bring a window to the front (an ALT tap lets SetForegroundWindow through). True if it is in front."""
    import ctypes
    u = ctypes.windll.user32
    if not hwnd:
        return False
    if u.GetForegroundWindow() == hwnd:
        return True
    u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)
    u.SetForegroundWindow(hwnd)
    time.sleep(0.15)
    return u.GetForegroundWindow() == hwnd


class Background:
    """An app's window, readable and usable without disturbing him:

        with K.Background(app, window_class="WinUIDesktopWin32WindowClass", title_prefix="WhatsApp") as b:
            for n in b.nodes(): ...           # the UIA tree (element infos)
            b.let_activate()                  # only for a step he approved that needs real keys (a confirmed send)
            b.in_front()                      # is any window of the app's process family in front?

    On entry: found even when hidden in the tray (started if not running at all, the one case it comes up in front),
    shown behind his windows without activation if it was hidden or minimised, kept from becoming the active window,
    and his focus handed straight back if it moves to the app. On exit: hidden or minimised again as it was, and his
    window given the focus back."""

    def __init__(self, app, window_class=None, title_prefix=None, ready=None, ready_timeout=9.0):
        self.app, self.window_class, self.title_prefix = app, window_class, title_prefix
        self.ready, self.ready_timeout = ready, ready_timeout

    def __enter__(self):
        import ctypes
        u = self.u = ctypes.windll.user32
        h = main_window(self.app.process, self.window_class, self.title_prefix, self.app.title_re)
        if not h:
            find = lambda: main_window(self.app.process, self.window_class, self.title_prefix, self.app.title_re)
            ran = pids_of(self.app.process)                      # (it runs: asked for its window, it shows it at once or not at all)
            self.app.start()
            h = self.app._wait_for(find, min(5, self.app.start_wait) if ran else self.app.start_wait) or self.app.unstick(find)
        if not h:
            raise AppError(f"{self.app.name}'s window was not found", hint=f"open {self.app.name} once by hand, then retry")
        self.h, self.fg, self.pids = h, u.GetForegroundWindow(), family(self.app.process)
        self.hidden, self.minimised = not u.IsWindowVisible(h), bool(u.IsIconic(h))
        self.ex = u.GetWindowLongW(h, -20)
        u.SetWindowLongW(h, -20, self.ex | 0x08000000)          # WS_EX_NOACTIVATE while the command works
        self.guarding = not self.owns(self.fg)
        threading.Thread(target=self._guard, daemon=True).start()
        if self.hidden or self.minimised:
            u.ShowWindow(h, 4)                                   # SW_SHOWNOACTIVATE
            u.SetWindowPos(h, 1, 0, 0, 0, 0, 0x13)               # HWND_BOTTOM, no move, no size, no activate
        from pywinauto import Desktop
        self.w = Desktop(backend="uia").window(handle=h).wrapper_object()
        test = self.ready or (lambda b: any(n.control_type in ("Edit", "Document") for n in b.nodes(max_nodes=4000)))
        end = time.time() + self.ready_timeout
        while time.time() < end:                                 # a page takes a moment to be exposed
            try:
                if test(self):
                    break
            except Exception:
                pass
            time.sleep(0.3)
        return self

    def nodes(self, max_nodes=30000, max_depth=60):
        return walk(self.w.element_info, max_depth=max_depth, max_nodes=max_nodes)

    def owns(self, hwnd):
        if not hwnd:
            return False
        if hwnd == self.h:
            return True
        import ctypes
        from ctypes import wintypes as W
        pid = W.DWORD(); self.u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value in self.pids

    def in_front(self):
        return self.owns(self.u.GetForegroundWindow())

    def _guard(self):
        while self.guarding:
            if self.fg and self.in_front():
                give_focus(self.fg)
            time.sleep(0.01)

    def let_activate(self):
        """Only for a step he approved that needs real keys: the app may take the focus now."""
        self.guarding = False
        self.u.SetWindowLongW(self.h, -20, self.ex)

    def keep_open(self):
        """He wants to see it: leave it open and in front at the end."""
        self.let_activate()
        self.hidden = self.minimised = False
        self.fg = None
        self.u.ShowWindow(self.h, 9)
        give_focus(self.h)

    def __exit__(self, *a):
        self.guarding = False
        self.u.SetWindowLongW(self.h, -20, self.ex)
        if self.hidden:
            self.u.ShowWindow(self.h, 0)                         # back to the tray
        elif self.minimised:
            self.u.ShowWindow(self.h, 7)                         # SW_SHOWMINNOACTIVE
        if self.fg and not self.owns(self.fg) and self.u.GetForegroundWindow() != self.fg:
            give_focus(self.fg)


def pattern(el, name):
    """A UIA pattern of a raw element (node.element): value, invoke, legacy, text, scroll, selectionitem, expand, toggle.
    None if not."""
    from pywinauto.uia_defines import IUIA
    D = IUIA().UIA_dll
    pid, iface = {"value": (D.UIA_ValuePatternId, D.IUIAutomationValuePattern),
                  "invoke": (D.UIA_InvokePatternId, D.IUIAutomationInvokePattern),
                  "legacy": (D.UIA_LegacyIAccessiblePatternId, D.IUIAutomationLegacyIAccessiblePattern),
                  "text": (D.UIA_TextPatternId, D.IUIAutomationTextPattern),
                  "scroll": (D.UIA_ScrollPatternId, D.IUIAutomationScrollPattern),
                  "selectionitem": (D.UIA_SelectionItemPatternId, D.IUIAutomationSelectionItemPattern),
                  # a web page's menu button (attach, "more", a row's menu) opens with Expand() where its default action
                  # does nothing (23 Nov 2026, WhatsApp), in the background, without the mouse
                  "expand": (D.UIA_ExpandCollapsePatternId, D.IUIAutomationExpandCollapsePattern),
                  "toggle": (D.UIA_TogglePatternId, D.IUIAutomationTogglePattern)}[name]
    try:
        p = el.GetCurrentPattern(pid)
        return p.QueryInterface(iface) if p else None
    except Exception:
        return None


def press(node):
    """Press a button, a menu item, a link of a web page without the mouse: Invoke, else its accessible default
    action. True if one of them was done."""
    p = pattern(node.element, "invoke")
    if p:
        try:
            p.Invoke()
            return True
        except Exception:
            pass
    return default_action(node)


def expand(node, collapse=False):
    """Open (or close) a menu button of a web page: "more", attach, a filter. Its default action often does nothing
    there, and Expand works with the window behind others. True if done."""
    p = pattern(node.element, "expand")
    try:
        (p.Collapse if collapse else p.Expand)()
        return True
    except Exception:
        return False


def context_menu(node):
    """What a right-click on the middle of an element shows (a message's reply / forward / star menu, a row's menu),
    asked for through UI Automation: no mouse, and the window can stay behind his. True if asked. The menu belongs
    to whatever lies at the element's middle: pick an element that sits wholly inside the thing you mean, and check
    the menu's items before using one."""
    from pywinauto.uia_defines import IUIA
    try:
        node.element.QueryInterface(IUIA().UIA_dll.IUIAutomationElement3).ShowContextMenu()
        return True
    except Exception:
        return False


def toggle_on(node, on=True):
    """Set a tab, a switch or a check box to on (or off) through its Toggle pattern. True if it is in that state now."""
    p = pattern(node.element, "toggle")
    try:
        if bool(p.CurrentToggleState == 1) != bool(on):
            p.Toggle()
            time.sleep(0.3)
        return bool(p.CurrentToggleState == 1) == bool(on)
    except Exception:
        return False


def click_in_front(b, node):
    """The last resort for a control no pattern moves (a web page's tick box that ignores Toggle, its default action,
    selection and Space): one real click at its middle. Only inside a step he approved (`b.let_activate()` first), only
    while the app is in front and the point really is the app's, and the pointer is put back where it was at once.
    True if the click was made. `b` is the Background the command works in."""
    import ctypes
    from ctypes import wintypes as W
    u = ctypes.windll.user32
    try:
        r = node.element.CurrentBoundingRectangle
    except Exception:
        return False
    x, y = (r.left + r.right) // 2, (r.top + r.bottom) // 2
    if r.right <= r.left or not give_focus(b.h) or not b.in_front():
        return False
    u.WindowFromPoint.restype = W.HWND
    u.GetAncestor.restype = W.HWND
    top = u.GetAncestor(u.WindowFromPoint(W.POINT(x, y)), 2)          # GA_ROOT: whose window is at that point
    if not b.owns(top):
        return False
    was = W.POINT()
    u.GetCursorPos(ctypes.byref(was))
    try:
        u.SetCursorPos(x, y)
        time.sleep(0.05)
        if not b.in_front():
            return False
        u.mouse_event(0x0002, 0, 0, 0, 0)                             # left down, up
        u.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(0.05)
        return True
    finally:
        u.SetCursorPos(was.x, was.y)


def pick_file(nodes, path, timeout=6.0):
    """Answer Windows' own "Open" dialog (an app's attach / import / upload) with a file, without keys: `nodes` is a
    function returning the app window's controls (the dialog is among them). The dialog itself shows on screen for
    that moment. True when the dialog took the file and closed; otherwise the dialog is cancelled (never left open on
    his screen: 23 Nov 2026, a path with forward slashes was refused with a message box, and the dialog stayed up,
    in the way of every later command)."""
    path = os.path.normpath(path)

    def parts():
        ns = list(nodes())
        return (next((n for n in ns if n.control_type == "Edit" and n.automation_id == "1148"), None),
                next((n for n in ns if n.automation_id == "1" and n.control_type in ("Button", "SplitButton")), None))
    end = time.time() + timeout
    box = ok = None
    while time.time() < end and not (box and ok):
        box, ok = parts()
        if not (box and ok):
            time.sleep(0.3)
    if not (box and ok):
        return False
    pattern(box.element, "value").SetValue(path)
    time.sleep(0.2)
    press(ok)
    end = time.time() + timeout
    while time.time() < end:
        time.sleep(0.4)
        if parts()[0] is None:
            return True
    cancel_file_dialog(nodes)
    return False


def cancel_file_dialog(nodes):
    """Close Windows' file dialog if it is open (and the message box it may be showing first). True if none is left."""
    for _ in range(3):
        ns = list(nodes())
        if not any(n.control_type == "Edit" and n.automation_id == "1148" for n in ns):
            return True
        said = next((n for n in ns if n.control_type == "Button" and (n.name or "") in ("OK", "Ok") and n.automation_id in ("2", "1", "CommandButton_1")
                     and any(m.control_type == "Window" and m.class_name == "#32770" for m in ns)), None)
        boxes = [n for n in ns if n.control_type == "Window" and n.class_name == "#32770"]
        if len(boxes) > 1 and said is not None:               # its "this file name is not valid" box, over the dialog
            press(said)
            time.sleep(0.4)
            continue
        for n in ns:
            if n.automation_id == "2" and n.control_type == "Button":
                press(n)
                break
        time.sleep(0.6)
    return not any(n.control_type == "Edit" and n.automation_id == "1148" for n in nodes())


def page_text(nodes, node, limit=8000):
    """The whole text under a node of a web page (links, quotes, captions included), through the page document's Text
    pattern: in WebView2 and Electron apps the visible text is often not in any control's name."""
    doc = next((n for n in nodes if n.control_type == "Document"), None)
    tp = pattern(doc.element, "text") if doc else None
    if not tp:
        return ""
    try:
        return tp.RangeFromChild(node.element).GetText(limit)
    except Exception:
        return ""


def default_action(node):
    """Open / press a web page element without the mouse (rows, items): its accessible default action. True if done."""
    la = pattern(node.element, "legacy")
    try:
        la.DoDefaultAction()
        return True
    except Exception:
        return False


def open_item(row, opened, name=None, wait=3.6):
    """Open a list row (a chat, a file, a playlist) without the mouse, and prove it opened: tries each way a web page
    or app accepts, in turn, until `opened()` (a check of what really changed: the header shows that name) is true.
    Returns the way that worked; raises AppError if none did. Ways: the row's own name line selected (take focus +
    selection), the row's default action, its Invoke, the row selected, its name line's default action.
    22 Nov 2026: WhatsApp's rows stopped opening with the default action (a "Double Click" that did nothing), and only
    selecting the "<chat> <when>" line inside the row worked: one way is never enough."""
    want = fold(name) if name else None
    lines = [c for c in walk(row, max_depth=4, max_nodes=40) if c is not row and c.name
             and (not want or fold(c.name).startswith(want))]
    # the name line, not a copy of the whole row: the shortest name, and among equals the innermost (23 Nov 2026: a
    # contact with no chat yet is "<name>" four levels deep, and only the innermost one opens it)
    order = [c for _, c in sorted(enumerate(lines), key=lambda x: (len(x[1].name), -x[0]))]
    line = order[0] if order else None

    def sel(n, flags=3):                                                # SELFLAG_TAKEFOCUS | SELFLAG_TAKESELECTION
        pattern(n.element, "legacy").Select(flags)

    ways = []
    if line is not None:
        ways.append(("select name line", lambda: sel(line)))
    ways += [("default action", lambda: pattern(row.element, "legacy").DoDefaultAction()),
             ("invoke", lambda: pattern(row.element, "invoke").Invoke()),
             ("select row", lambda: sel(row))]
    if line is not None:
        ways.append(("name line default action", lambda: pattern(line.element, "legacy").DoDefaultAction()))
    for other in order[1:3]:
        ways.append(("select another name line", lambda o=other: sel(o)))
    for how, do in ways:
        try:
            do()
        except Exception:
            continue
        end = time.time() + wait
        while time.time() < end:
            time.sleep(0.3)
            try:
                if opened():
                    return how
            except Exception:
                pass
    raise AppError(f"'{name or (row.name or '')[:40]}' did not open (every way was tried)",
                   hint="repair with `tree --filter <name>`: see what the row holds and what changes when it opens")


def take_focus(node):
    """Give the keyboard focus to an element of a web page (a rich editor ignores UIA SetFocus; the accessible
    take-focus selection works). True if it has the focus now."""
    la = pattern(node.element, "legacy")
    try:
        la.Select(1)                                             # SELFLAG_TAKEFOCUS
    except Exception:
        try:
            node.element.SetFocus()
        except Exception:
            pass
    time.sleep(0.3)
    try:
        return bool(node.element.CurrentHasKeyboardFocus)
    except Exception:
        return False


def type_text(text, still_ok, newline="+{ENTER}", chunk=24):
    """Type text with real keys, a few characters at a time, checking still_ok() (for example Background.in_front)
    before each piece, so nothing is ever typed into another window. A newline is shift+Enter by default (Enter
    sends in most chat apps). True if all of it was typed."""
    from pywinauto import keyboard
    esc = lambda c: newline if c == chr(10) else "{%s}" % c if c in "+^%~(){}[]" else c
    # (a key press has room for 16 bits: an emoji goes as its two halves, else another sign comes out; 25 Dec 2026)
    text = "".join(c if ord(c) < 0x10000 else chr(0xD7C0 + (ord(c) >> 10)) + chr(0xDC00 + (ord(c) & 0x3FF)) for c in text)
    for i in range(0, len(text), chunk):
        if not still_ok():
            return False
        keyboard.send_keys("".join(esc(c) for c in text[i:i + chunk]), with_spaces=True, with_tabs=True, with_newlines=False, pause=0.005)
    return still_ok()


def fold(s):
    """A name as heard: no accents, no case ("Zoe" finds "Zoë", "rene" finds "René")."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if not unicodedata.combining(c)).casefold().strip()


# ---- acting for him: prepared, asked, and done only on his own recorded yes ----
import consent  # noqa: E402  (his yes: the same rules as the safety guard)
said_yes = consent.said_yes


def user_turns_since(t0, brain=None):
    """What he said after the time t0 (seconds), from the raw record, oldest first."""
    return consent.user_turns_since(t0, os.path.join(brain, "raw") if brain else None)


def testing():
    """Is this a command of a test round (onboard.py try)? Then nothing that acts for him may happen, whatever was
    allowed before: a CLI that sends on a standing permission asks this before its last press."""
    return os.environ.get("NOTSKYNET_APP_TEST") == "1"


# 24 Dec 2026: several testers use an app at once, but there is one screen. What only reads files or the web may run side
# by side; whatever touches the screen waits its turn. Nobody has to say which is which: a command is run with the
# screen out of reach first (onboard.py try), and the moment it reaches for a window, another program or something on
# this PC that answers for the app, it is stopped, and run again when the screen is free.
NEEDS_SCREEN = 5                                             # the exit code that says so
_SCREEN_MODULES = {"pywinauto", "uiautomation", "comtypes", "pythoncom", "win32com", "win32gui", "win32ui", "win32api", "pyautogui", "pynput", "keyboard", "mouse"}
_running, _reached = [], []                                                # (what it reached for: its answer is worth nothing then, even if it caught the error)


def _screen_out_of_reach(event, args):
    what = ""
    if event in ("os.startfile", "os.startfile/2", "subprocess.Popen", "os.system"):
        what = event
    elif event == "import" and str(args[0]).split(".")[0] in _SCREEN_MODULES:
        what = str(args[0])
    elif event == "ctypes.dlopen" and "user32" in str(args[0]).lower():
        what = "a window"
    elif event == "socket.connect" and isinstance(args[1], tuple) and str(args[1][0]) in ("127.0.0.1", "::1", "localhost"):
        what = "a program on this PC"
    if what:
        _reached.append(what)
        if _running:                                         # (while the CLI is still being loaded it is only noted: run() says so)
            raise AppError("this needs the screen", code=NEEDS_SCREEN)


if os.environ.get("NOTSKYNET_APP_NO_SCREEN") == "1":
    _reached += _SCREEN_MODULES & set(sys.modules)           # (what was there before this file)
    if "ctypes" in sys.modules and "user32" in sys.modules["ctypes"].windll.__dict__:
        _reached.append("a window")
    sys.addaudithook(_screen_out_of_reach)


# ---------------------------------------------------------------- the recycle bin

def bin_refuses(path):
    """Why this file or folder cannot go to the recycle bin (words for a person), or None. Windows deletes a folder with a
    too long path in it, and anything on a drive without a bin, for good, and calls that done (found 25 Dec 2026)."""
    p = os.path.abspath(path)
    import ctypes
    if ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(os.path.splitdrive(p)[0] + os.sep)) != 3:
        return "that drive has no recycle bin: deleting there is for good"
    long = "its path is too long for the recycle bin: Windows would delete it for good"
    if len(p) > 255:
        return long
    if os.path.isdir(p) and not os.path.islink(p) and not os.path.isjunction(p):
        room = 245 - max(0, 75 - len(p))                         # (in the bin it lies under a name of about 75 letters)
        for d, dirs, files in os.walk(p):
            dirs[:] = [n for n in dirs if not os.path.isjunction(os.path.join(d, n))]
            for n in dirs + files:
                if len(d) + 1 + len(n) > room:
                    return f"in it is a path that is too long for the recycle bin ({n[:40]}): Windows would delete it for good"
    return None


class _BinSink:
    """Asked by Windows before each thing goes: refuses what would be deleted for good, and hears what reached the bin."""
    _public_methods_ = ("StartOperations FinishOperations PreRenameItem PostRenameItem PreMoveItem PostMoveItem PreCopyItem PostCopyItem "
                        "PreDeleteItem PostDeleteItem PreNewItem PostNewItem UpdateProgress ResetTimer PauseTimer ResumeTimer").split()
    arrived = 0

    def PreDeleteItem(self, flags, item):
        return None if flags & 0x80 else -2147467260              # (it can go to the bin; else: stop, E_ABORT)

    def PostDeleteItem(self, flags, item, hr, new):
        self.arrived += new is not None


for _n in _BinSink._public_methods_:
    if _n not in vars(_BinSink):
        setattr(_BinSink, _n, lambda self, *a: None)


def to_bin(paths):
    """Files and folders to the recycle bin, many at once, without a window or question. Returns the ones that are in it now;
    what is held by a program or `bin_refuses` stays in its place. AppError when something vanished that did not arrive."""
    import pythoncom
    from win32com.server.policy import DesignatedWrapPolicy
    from win32com.shell import shell

    class Sink(_BinSink, DesignatedWrapPolicy):
        _com_interfaces_ = [shell.IID_IFileOperationProgressSink]

        def __init__(self):
            self._wrap_(self)
    todo, done = [], []
    for p in dict.fromkeys(os.path.abspath(x) for x in ([paths] if isinstance(paths, str) else paths)):
        if os.path.lexists(p) and not bin_refuses(p):
            todo.append(p)
    pythoncom.CoInitialize()
    while todo:
        some, sink = todo[:200], Sink()
        op = pythoncom.CoCreateInstance(shell.CLSID_FileOperation, None, pythoncom.CLSCTX_ALL, shell.IID_IFileOperation)
        op.SetOperationFlags(0x40 | 0x10 | 0x4 | 0x400 | 0x200 | 0x80000)      # (undo kept, to the bin, silent, no questions, no error windows)
        op.Advise(pythoncom.WrapObject(sink, shell.IID_IFileOperationProgressSink))
        asked = []
        for p in some:
            try:
                op.DeleteItem(shell.SHCreateItemFromParsingName(p, None, shell.IID_IShellItem)); asked.append(p)
            except pythoncom.com_error:                          # (a name Windows cannot handle: it stays)
                pass
        try:
            if asked:
                op.PerformOperations()
        except pythoncom.com_error:
            pass
        gone = [p for p in asked if not os.path.lexists(p)]
        done += gone
        if sink.arrived < len(gone):
            raise AppError(f"{len(gone) - sink.arrived} of {len(gone)} left their place, but did not arrive in the recycle bin", hint="say so: they may be gone for good", seen=[os.path.basename(p) for p in gone][:20])
        todo = [p for p in asked if os.path.lexists(p)][1:] + todo[200:]      # (it stops at one that is held: that one stays, the rest goes on)
    return done


class Confirm:
    """Two steps for anything that acts for him (send a message, post, buy, delete):

        gate = K.Confirm("whatsapp")
        gate.prepare({"chat": c, "text": t}, ask=f'Send "{t}" to {c}?')   -> {"prepared": id, "ask", "next"}
        what = gate.take(id)     # their yes to that question (engine/guard/consent.py); raises AppError otherwise

    The app itself says the question and tells the answer (engine/guard/asks.js).

    Exactly what was prepared is what gets done, once, within `minutes`. Every action taken is logged to
    <state>/<name>-done.jsonl with the words that approved it.

    free: the actions ("do") that need no yes (engine/guard/act.py says what does): prepared, and taken at once. A tool made
    when everything asked says so in this one place."""

    def __init__(self, name, minutes=10, brain=None, state=None, free=()):
        self.free = {f for f in free if not re.search(r"(?i)install|send|mess|post|publish|share|pay|buy|sell|order|forever|for good", f)}
        self.name, self.minutes, self.brain = name, minutes, brain
        base = state or P.STATE
        self.file = os.path.join(base, f"{name}-pending.json")
        self.log = os.path.join(base, f"{name}-done.jsonl")
        self.state = state

    def prepare(self, what, ask, command=""):
        W = P.person()
        # a tester goes as far as the question and no further: it is not noted as asked (24 Dec 2026: it would stand on
        # his screen, replace what really waits for his yes, and take a yes meant for something else)
        if testing():
            return {"prepared": "test", **what, "ask": ask, "next": "a test round ends here: nothing waits for a yes and nothing will be done"}
        import hashlib
        pid = hashlib.sha1(f"{json.dumps(what, sort_keys=True, ensure_ascii=False)}\n{time.time()}".encode()).hexdigest()[:8]
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"id": pid, "what": what, "ask": ask, "at": time.time()}, f, ensure_ascii=False)
        if isinstance(what, dict) and what.get("do") in self.free:
            return {"prepared": pid, **what, "next": f"this needs no yes: do not ask, run now: {command or '<command>'} --confirm {pid}"}
        # a message they have just told him, in so many words, to send to this person is not asked about again
        if self._ordered(what)[0]:
            return {"prepared": pid, **what, "ordered": True,
                    "next": f"{W['he']} told you to do exactly this just now: do not ask, run now: {command or '<command>'} --confirm {pid}"}
        # (within a job they said yes to: engine/guard/consent.py)
        if consent.given(self._key(what), self._acts(what), raw_dir=self._raw(), state=self.state):
            return {"prepared": pid, **what, "next": f"{W['he']} said yes to this already: do not ask, run now: {command or '<command>'} --confirm {pid}"}
        consent.note_ask(self.name, text=ask, minutes=self.minutes, state=self.state, key=self._key(what), acts=self._acts(what))
        return {"prepared": pid, **what, "ask": ask,
                "next": f"the app is asking {W['him']} now: say nothing about it and end your turn. You are told the answer; after a yes: {command or '<command>'} --confirm {pid}"}

    def _raw(self):
        return os.path.join(self.brain, "raw") if self.brain else None

    def _key(self, what):
        return f"{self.name} {json.dumps(what, sort_keys=True, ensure_ascii=False)}"

    def _acts(self, what):
        """what it does, for the question and what its yes covers (engine/guard/act.py)"""
        what = what if isinstance(what, dict) else {}
        who = what.get("chat") or what.get("to") or what.get("group")
        if who and what.get("do") in (None, "send", "send-file", "reply"):
            return [{"kind": "send", "target": str(w).strip().lower()} for w in (who if isinstance(who, list) else [who])]
        return [{"kind": "run", "target": "", "what": str(what.get("do") or "act in " + self.name), "once": True}]

    def _ordered(self, what, now=None):
        """their own order, read from the record of what they said (never from a file): only for a message to a person"""
        if not isinstance(what, dict) or not what.get("text") or not (what.get("chat") or what.get("to")) or what.get("at"):
            return False, ""
        try:
            return consent.ordered(what.get("chat") or what.get("to"), what["text"], os.path.join(self.brain, "raw") if self.brain else None, now=now)
        except Exception:
            return False, ""

    def take(self, pid, do=None):
        """do: the action the caller is about to take. What was prepared says its own ("do"); a yes to one is none to another."""
        W = P.person()
        if testing():
            raise AppError("a test round never goes past the question: nothing done", hint="the step after the yes is read in the code, not run")
        # a run nobody attends cannot be given a yes: one said meanwhile to something else is not for it
        if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
            raise AppError(f"this run cannot be given {W['his']} yes: nothing done", hint="prepare it and report that it needs their yes; the conversation asks and does it")
        try:
            with open(self.file, encoding="utf-8") as f:
                p = json.load(f)
        except (OSError, ValueError):
            raise AppError(f"nothing is waiting for {W['his']} yes", hint="prepare it first")
        if p.get("id") != pid:
            raise AppError(f"that id is not what is waiting for {W['his']} yes", hint="prepare it again")
        if do and p["what"].get("do") != do:
            raise AppError(f"what waits for {W['his']} yes is {p['what'].get('do') or 'something else'}, not {do}: nothing done", hint="run the command that asked")
        if time.time() - p["at"] > self.minutes * 60:
            os.remove(self.file)
            raise AppError(f"the approval window passed ({self.minutes} minutes): nothing done", hint=f"prepare it again and ask {W['him']}")
        if p["what"].get("do") in self.free:
            os.remove(self.file)
            self._taken, self.approved_by = (p, None), "it needs no yes"
            return p["what"]
        if not os.environ.get("NOTSKYNET_SIGN_PUB"):             # (what they said cannot be told from a line anyone wrote: engine/guard/consent.py)
            raise AppError(f"I can only take {W['his']} yes while the app is running me: nothing done", hint=f"start the app and ask {W['him']} there")
        self._taken = None
        q = consent.given(self._key(p["what"]), self._acts(p["what"]), raw_dir=self._raw(), state=self.state)
        words = q["words"] if q else ""
        if not q:
            told, words = self._ordered(p["what"], now=p["at"])                  # (as it stood when it was prepared)
            if not told:
                said = consent.answered_yes_since(p["at"], self._raw(), mine=lambda key: key == self._key(p["what"]), state=self.state)[1]
                if said:
                    raise AppError(f"{W['his']} answer was no yes to this ({said[:60]!r}): nothing done", hint=f"drop it, or prepare it anew if {W['he']} want{W['s']} it another way")
                raise AppError(f"{W['he']} {'have' if W['he'] == 'they' else 'has'} not answered the question yet: nothing done", hint="the app has asked: end your turn, you are told the answer")
        os.remove(self.file)                                     # one yes, one action
        if q:
            consent.spend(q, state=self.state)
        w = consent.waiting(self.state)
        if w and w.get("key") == self._key(p["what"]):
            consent.clear_ask(self.state)
        self._taken = (p, q)                                     # (only now: a refused try has nothing to give back)
        self.approved_by = words
        return p["what"]

    def give_back(self):
        """The action they said yes to could not be done at all (the app did not take the text, a window lost the focus)
        and nothing went out: the yes stands for the same action, so it can be tried again with the same id. Three tries at
        most, for as long as a yes is good. True if it was given back. (1 Dec 2026: a message he had approved failed on a
        focus change; it was prepared again and he was asked again, and that second yes was misheard twice.)"""
        p, q = getattr(self, "_taken", None) or (None, None)
        if not p or int(p.get("tries") or 0) >= 2:
            return False
        try:
            if q:
                consent.unspend(q, state=self.state)
            with open(self.file, "w", encoding="utf-8") as f:
                json.dump(dict(p, tries=int(p.get("tries") or 0) + 1), f, ensure_ascii=False)
            self._taken = None
            return True
        except OSError:
            return False

    def done(self, what, **extra):
        with open(self.log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M:%S"), **what, **extra,
                                "approved_by": getattr(self, "approved_by", "")[:80]}, ensure_ascii=False) + "\n")
        # It is out of his hands now: "undo that" says so plainly (app/features/abilities/pc/undo.py). Not for something only
        # set for later, which its own tool can still cancel.
        if "scheduled" not in what:
            try:
                import notskynet_paths as _P
                sys.path.insert(0, os.path.join(_P.ABILITIES, "pc"))
                import undo
                who = what.get("chat") or what.get("group") or what.get("to") or ""
                undo.note("final", f"what I just did in {self.name.capitalize()}" + (f" with {who}" if who else ""), why="it went out on your yes and cannot be recalled from here")
            except Exception:
                pass
