"""25 Dec 2026: "I don't feel that he can properly use the apps when docked". With his own screen in front he said that
it is in front and did nothing, though an app of theirs was docked on it; and in a docked app that did not have the
keyboard he could not type, press a key or scroll. What must hold, on made-up windows (no real window is looked at,
moved or typed into; what is docked is made up too):
- with his own screen in front, the window in front is the docked app, the topmost of several; with none, the refusal
- a name that fits several windows means the docked one, and the app itself before a page about it; one parked off
  every screen is none
- a step that types, presses a key, scrolls or clicks brings the named window forward first, and that ends nothing;
  never in a dry run, never in the background, never once they took the mouse back
- with his own screen in front a key or a text is done only in an app that was named: it may be a terminal's there
- no picture that can hold a private docked window shows it, and "stage" is the screen his own page is on
- private windows, password fields and what needs a yes are held in a docked window as anywhere"""
import contextlib, io, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PC = os.path.join(ROOT, "app", "features", "abilities", "pc")
STAGE, CHROME, SPOTIFY, OTHER, WORD, HIDDEN, PRIVATE = 1, 2, 3, 4, 5, 6, 7


class User32:
    """The windows of a desktop with two screens, his own on the left one. top: from the top one down."""
    def __init__(self, wins, front, mouse=0):
        self.wins, self.fg, self.mouse = wins, front, mouse
        self.GetForegroundWindow = lambda: self.fg       # (a function: its restype is set by the tools)
        self.WindowFromPoint = lambda pt: self.mouse
        self.GetAncestor = lambda h, _: getattr(h, "value", h)

    def EnumWindows(self, f, _):
        for h in self.wins:
            f(h, 0)

    def IsWindowVisible(self, h): return 1
    def IsIconic(self, h): return 0
    def GetSystemMetrics(self, i): return {76: -1920, 77: 0, 78: 3840, 79: 1080}[i]
    def GetCursorPos(self, p): return 1

    def GetWindowRect(self, h, r):
        r._obj.left, r._obj.top, r._obj.right, r._obj.bottom = self.wins[h.value][2]
        return 1


def run(check):
    for d in (PC, os.path.join(ROOT, "app", "core", "engine", "settings"), os.path.dirname(os.path.abspath(__file__))):
        if d not in sys.path:
            sys.path.insert(0, d)
    import batch, elements as E, hands as H, pcctl, pointed as T, screen as SC, screenrisk as R, typetext as TT
    import several_steps_in_one_call as S
    left, right = (-1500, 30, -40, 1050), (100, 100, 900, 700)
    wins = {STAGE: ("pythonw.exe", "Assistant stage", (-1920, 0, 0, 1080)), OTHER: ("chrome.exe", "Claude pricing - Google Chrome", right),
            CHROME: ("chrome.exe", "News - Google Chrome", left), SPOTIFY: ("spotify.exe", "Spotify Premium", left),
            WORD: ("claude.exe", "Claude", right), HIDDEN: ("chrome.exe", "Hidden - Google Chrome", (2500, 0, 3300, 700)),
            PRIVATE: ("chrome.exe", "Bank - Google Chrome (Incognito)", left)}
    entry = lambda h, name: {"hwnd": h, "pid": 1, "proc": wins[h][0], "name": name}
    num = lambda h: int(getattr(h, "value", h) or 0)
    on = []
    kept = [(o, n, getattr(o, n)) for o, n in ((T, "docked"), (T, "title_of"), (T, "proc_of"), (T, "u32"), (T, "uia"), (T, "browser_url"),
                                              (E, "save"), (E, "load"), (E, "noted"), (R, "grant"), (R, "hint"), (R, "_hints"), (TT, "refusal"),
                                              (H, "check"), (H, "done"), (pcctl, "tap"), (pcctl, "note"), (pcctl, "front_window"))]
    had_gui = sys.modules.get("pyautogui")
    try:
        T.docked, T.title_of, T.proc_of = lambda: list(on), lambda h: wins.get(num(h), ("", ""))[1], lambda h: wins.get(num(h), ("", ""))[0]
        E.save, E.load, E.noted = (lambda *a: None), (lambda: None), (lambda *a: None)
        R.grant, R.hint, R._hints = (lambda *a, **k: None), (lambda *a, **k: None), (lambda now=None: [])
        w = object.__new__(E.Real)
        w.framed = lambda hits: hits

        def ask(part, front, *docked, only=None):
            on[:] = docked
            w.u32 = User32({h: wins[h] for h in (only or wins) if h != PRIVATE or only}, front)
            return w.window(part)
        chrome, spotify = entry(CHROME, "Chrome"), entry(SPOTIFY, "Spotify")

        # ---- which window is meant ----
        got = ask(None, STAGE, chrome)
        check("his own screen in front and an app docked on it: that app is the window in front", got[0] == CHROME and not got[3] and w.on_stage, str(got))
        check("...the topmost of several", ask("front", STAGE, spotify, chrome)[0] == SPOTIFY)
        got = ask(None, STAGE)
        check("...and with nothing docked it is refused as before", got[0] is None and "own screen is in front" in got[3], str(got))
        got = ask(None, OTHER, chrome)
        check("another app in front stays the window in front", got[0] == OTHER and not w.on_stage, str(got))
        check("an app's name that fits several windows is the docked one", ask("Chrome", STAGE, chrome)[0] == CHROME)
        check("...also with another window of that app in front", ask("Chrome", OTHER, chrome)[0] == CHROME)
        got = ask("Chrome", STAGE)
        check("...and nothing docked: two that fit are still not guessed between", got[0] is None and "2 windows fit" in got[3], str(got))
        check("a window parked off every screen is not one of them", ask("Chrome", STAGE, only=(STAGE, CHROME, HIDDEN))[0] == CHROME and ask("Hidden", STAGE)[0] is None)
        check("the app called Claude, not a page about Claude, though that page is in front", ask("Claude", OTHER)[0] == WORD and ask("Claude", STAGE)[0] == WORD)
        check("...and the page is still found by its own title", ask("Claude pricing", STAGE)[0] == OTHER)
        check("words of a title: the window in front before the docked one", ask("Google Chrome -", OTHER, chrome)[0] is None and ask("- Google", OTHER, chrome)[0] == OTHER)
        ask(None, STAGE, chrome)
        check("an app put in front by its name: the docked window first, never a parked one", [h for h, _, _ in w.of_app("Chrome")] == [CHROME, OTHER], str(w.of_app("Chrome")))
        check("a name that people say for an app is known where dock.py knows it", ask("google chrome", STAGE, chrome)[0] == CHROME)

        # ---- the steps ----
        class W(S.World):
            """Chrome docked; another window, or his own screen, has the keyboard."""
            def __init__(self, front=STAGE, comes=True, **k):
                super().__init__(S.N(50032, "News", pats=set(), kids=[S.N(50000, "Go"), S.N(50000, "Odd", pats=set()), S.N(50004, "Search", pats={"value"}), S.N(50000, "Send"),
                                                                 S.N(50004, "Pin", password=True), S.N(50000, "Source Control (Ctrl+Shift+G)"), S.N(50000, "Two (Ctrl+1)"), S.N(50000, "Two (Ctrl+2)"),
                                                                 S.N(50000, "Don't Save (Ctrl+D)", kids=[])]), "chrome.exe", "News")
                self.fg, self.start, self.comes, self.brought, self.did, self.on_stage = front, front, comes, [], [], front == STAGE
                self.__dict__.update(k)
            def window(self, part):
                self.on_stage = part in (None, "", "front") and self.fg == STAGE
                return (self.hwnd, self.app, self.title, "") if part or self.fg in (STAGE, self.hwnd) else (self.fg, "word.exe", "Theirs", "")
            def bring(self, hwnd):
                self.brought.append(hwnd)
                if self.comes:
                    self.fg = hwnd
                return self.comes
            def picture(self, hwnd):
                from PIL import Image
                return Image.new("RGB", (400, 300), "#336"), (0, 0, 400, 300)
            def window_at(self, x, y): return self.hwnd
            def point(self, verb, x, y, to=None, by=0):
                self.did.append((verb, by))
                return 0, ""

        def go(w, steps, *more):
            out = io.StringIO()
            o, _ = E.options(list(more))
            with contextlib.redirect_stdout(out):
                code = batch.run(E, w, o, steps)
            return code, out.getvalue()
        named = ("--window", "Chrome")
        w = W(); code, t = go(w, "focus 'Search'; type 'hello'; key ctrl+t; scroll down 3", *named)
        check("a docked app without the keyboard: brought forward once, then the field, the text, the key and the wheel, and nothing is \"the window changed\"",
              code == 0 and w.brought == [w.hwnd] and w.typed == ["hello"] and w.keyed == ["ctrl+t"] and w.did == [("down", 3)] and "not run" not in t, t)
        for steps, did in (("type 'x'", lambda w: w.typed), ("key ctrl+t", lambda w: w.keyed), ("scroll down 2", lambda w: w.did), ("press 'Odd'", lambda w: w.clicked)):
            a, b = W(front=OTHER), W(front=OTHER, comes=False)
            ca, ta = go(a, steps, *named); cb, tb = go(b, steps + "; wait 1", *named)
            check(f"{steps}: brought forward from behind another window first", ca == 0 and did(a) and a.brought == [a.hwnd], ta)
            check("...and when Windows refuses that, one failed line and nothing done", cb == 1 and not did(b) and tb.startswith("1 failed: Chrome is not the window in front") and "2 not run" in tb, tb)
        w = W(); code, t = go(w, "scroll down 3")
        check("no app named and his own screen in front: the docked app all the same", code == 0 and w.did == [("down", 3)] and w.brought == [w.hwnd], t)
        w = W(); code, t = go(w, "press 'Go'; press 'Odd'")
        check("...pressed in by name too", code == 0 and w.acted and w.clicked and w.brought == [w.hwnd], t)
        on[:] = [chrome, spotify]
        for steps in ("key enter", "key ctrl+c", "type 'ls'", "press 'Go'; key escape", "focus 'Search'; type 'x'"):
            for more in ((), ("--window", "front"), ("--dry",)):
                w = W(); code, t = go(w, steps, *more)
                check(f"{steps} {' '.join(more)}: with no app named nothing is done or brought forward, and it says how to name it",
                      code == 1 and not (w.brought or w.typed or w.keyed or w.acted or w.clicked) and '--window "Chrome" (or Spotify)' in t and "Nothing was run" in t, t)
        w = W(front=S.World(S.N(50032, "x")).hwnd); code, t = go(w, "key ctrl+t")
        check("...the docked app itself in front takes a key as any window does", code == 0 and w.keyed == ["ctrl+t"], t)
        r = subprocess.run(["node", "-e", "const {compile}=require('./app/core/mind/pilot.js');const t={elements:'E'};console.log(JSON.stringify([compile([{verb:'key',key:'enter'}],{app:'Chrome',title:'News',rows:new Map()},t).argv,compile([{verb:'key',key:'enter'}],null,t).argv]))"],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        n = json.loads(r.stdout or "[[], []]")
        check("the pilot names the window it listed, so its keys go there; one it did not list is held here", n[0][3:5] == ["--window", "News"] and n[1][:3] == ["E", "do", "key enter"] and "--window" not in n[1], str(n) + r.stderr[-300:])
        w = W(front=OTHER); code, t = go(w, "press 'Go'", *named)
        check("a press through the app itself brings nothing forward", code == 0 and w.acted and not w.brought, t)
        w = W(front=OTHER); w.after["Go"] = lambda x: setattr(x, "fg", x.hwnd); code, t = go(w, "press 'Go'; type 'x'", *named)
        check("...and when that press itself brings the window forward, the steps go on", code == 0 and w.typed == ["x"], t)
        w = W(front=OTHER); w.after["Go"] = lambda x: setattr(x, "fg", 99); code, t = go(w, "press 'Go'; type 'x'", *named)
        check("...any other window coming in front ends it as before", not w.typed and not w.brought and "2 not run: the window changed" in t, t)
        w = W(stops=["stopped: you took the mouse back."]); code, t = go(w, "type 'x'", *named)
        check("they have the mouse: not brought forward, stopped with the code 3", code == 3 and not w.brought and not w.typed, t)
        w = W(); code, t = go(w, "focus 'Search'; type 'x'; scroll down 2; press 'Odd'", "--dry", *named)
        check("a dry run brings nothing forward", code == 0 and not w.brought and not w.typed, t)
        w = W(front=OTHER); code, t = go(w, "press 'Go'; press 'Odd'", "--back", *named)
        check("nor does the background", not w.brought and not w.clicked and w.fg == OTHER, t)
        # ---- the guards, in a docked window ----
        w = W(title="Bank (Incognito)"); code, t = go(w, "type 'x'", *named)
        check("a private window is refused and stays where it is", code == 2 and not w.brought and not w.typed and "private window" in t, t)
        w = W(); code, t = go(w, "focus 'Pin'; type 'x'", *named)
        check("a password field is never typed in", code == 2 and not w.typed and not w.brought, t)
        w = W(); code, t = go(w, "press 'Send'", *named)
        check("what sends waits for their yes", code == 2 and not w.acted, t)
        # ---- names with a shortcut in brackets ----
        w = W(); code, t = go(w, "press 'source control'", *named)
        check("a name is found without the shortcut an app writes after it", code == 0 and [n for _, n in w.acted] == ["Source Control (Ctrl+Shift+G)"], t)
        w = W(); code, t = go(w, "press 'Two'", *named)
        check("...only when one fits", code == 1 and not w.acted and "2 things" in t, t)
        check("...what else stands in brackets is part of the name", E.plain("Inbox (3)") == "Inbox (3)" and E.plain("Delete (all)") == "Delete (all)" and E.plain("Rename (F2)") == "Rename")
        check("...and it hides nothing from the question whether a press can be taken back",
              E.needs_yes({"name": "Don't Save (Ctrl+D)", "kind": "button", "dialog": ["Do you want to save changes?"]}, "invoke") == "discard" and E.needs_yes({"name": "Delete (Ctrl+D)", "kind": "button"}, "invoke"))

        # ---- the note of what is in front, and typing ----
        T.uia, T.browser_url = (lambda: (None, None)), (lambda *a: "")
        T.u32 = User32(wins, STAGE); on[:] = [spotify, chrome]
        o = T.gather(copy=True)
        check("\"this\" with his own screen in front is the docked app, and the others are named", o["title"] == "Spotify Premium" and o["docked"] == ["Spotify", "Chrome"] and "assistant" not in o, str(o))
        check("...said in plain words too", "docked on your own screen" in "\n".join(T.lines(o)) and "Chrome" in "\n".join(T.lines(o)))
        on[:] = [entry(PRIVATE, "Chrome")]
        check("...a private one is named private and no more", T.gather() == {"app": "chrome.exe", "private": True}, str(T.gather()))
        on[:] = []
        check("...with nothing docked it is his own page", T.gather().get("assistant") is True)
        r = subprocess.run(["node", "-e", "const P=require('./app/features/screen/pointing.js');console.log(JSON.stringify([P.note({app:'spotify.exe',title:'Spotify Premium',docked:['Spotify','Chrome']}),P.note({app:'x',title:'y'})]))"],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        n = json.loads(r.stdout or '["", ""]')
        check("the mind's note says that it is docked and under which name", 'docked on your own screen as "Spotify" (docked there too: Chrome)' in n[0] and "no text selected" not in n[0] and "docked" not in n[1], str(n) + r.stderr[-200:])

        TT.refusal = lambda: (STAGE, "pythonw.exe", "Assistant stage", "my own screen is in front")
        on[:] = [chrome]
        said = []
        for a in (["type", "x"], ["type", "x", "--json"]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                said.append((TT.main(a), out.getvalue().strip()))
        check("typing on his own screen is refused with the command that brings the app forward", said[0][0] == 2 and 'elements.py front "Chrome"' in said[0][1], str(said))
        check("...which dictation, that says the reason aloud, is not given", said[1] == (2, "REFUSED: my own screen is in front"), str(said))

        # ---- the wheel, the picture and the window keys ----
        class Gui:
            def scroll(self, n): self.n = n
        gui = sys.modules["pyautogui"] = Gui()
        H.check = H.done = lambda *a, **k: None
        T.u32 = User32(wins, OTHER, mouse=CHROME)
        def scroll(n):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                SC.main(["scroll", n])
            return gui.n, out.getvalue().strip()
        check("screen.py scroll counts notches of 120 and says where", scroll("-5") == (-600, "scrolled down 5 notches where the mouse is: chrome.exe - News - Google Chrome"), str(scroll("-5")))
        check("...ten at most", scroll("50")[0] == 1200 and scroll("1") == (120, "scrolled up 1 notch where the mouse is: chrome.exe - News - Google Chrome"))
        T.u32.mouse = PRIVATE
        check("...a private window is not named", scroll("1")[1].endswith("a private window"), scroll("1")[1])
        T.u32 = User32(wins, STAGE)
        on[:] = [chrome, entry(PRIVATE, "Chrome")]
        check("a private window that is docked is painted over in the picture of that screen", SC.private_docked() == [left], str(SC.private_docked()))

        tapped = []
        pcctl.tap, pcctl.note, pcctl.front_window = (lambda *a, **k: tapped.append(a)), (lambda *a, **k: None), (lambda: None)
        def keys(arg, front, *docked):
            T.u32, on[:], tapped[:] = User32(wins, front), docked, []
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = pcctl.main(["window", arg])
            return code, bool(tapped), out.getvalue()
        got = [keys(a, f, chrome) for a in ("max", "left", "right") for f in (CHROME, STAGE)]
        check("a docked app is not pulled out of its place by the window keys, nor is his own screen", all(c == 1 and not t and "Chrome is docked" in s for c, t, s in got), str(got))
        check("...any other window is moved as before, and a docked one can still be minimised", keys("max", OTHER, chrome)[:2] == (0, True) and keys("max", STAGE)[:2] == (0, True) and keys("min", CHROME, chrome)[:2] == (0, True))
    finally:
        for o, n, v in kept:
            setattr(o, n, v)
        if had_gui is None:
            sys.modules.pop("pyautogui", None)
        else:
            sys.modules["pyautogui"] = had_gui

    # ---- which screen is pictured ----
    import ctypes, psutil
    keep = (T.docked, T.title_of, ctypes.windll, psutil.Process)

    class Dll:
        user32 = type("U", (), {})()
    u = Dll.user32
    u.GetForegroundWindow = lambda: STAGE
    u.GetWindowThreadProcessId = lambda h, p: 1
    u.MonitorFromWindow = lambda h, f: 9

    def info(mon, p):
        r = p._obj.rcMonitor
        r.left, r.top, r.right, r.bottom = -1920, 0, 0, 1080
        return 1
    u.GetMonitorInfoW = info
    try:
        ctypes.windll = Dll
        psutil.Process = lambda pid: type("P", (), {"cmdline": lambda s: ["pythonw.exe", "app/features/screen/stage.pyw"]})()
        T.title_of, T.docked = lambda h: "Assistant stage", lambda: [{"hwnd": CHROME, "name": "Chrome"}]
        check("a picture of the active screen is of his own when an app is docked there", SC.active_screen() == (-1920, 0, 0, 1080), str(SC.active_screen()))
        T.docked = lambda: []
        check("...and of the main one when none is", SC.active_screen() is None)
        T.docked, T.title_of = (lambda: [{"hwnd": CHROME, "name": "Chrome"}]), (lambda h: "Assistant")
        check("...nor for his orb or a pop-up", SC.active_screen() is None)
    finally:
        T.docked, T.title_of, ctypes.windll, psutil.Process = keep

    # ---- what is in the picture: a made-up desktop, blue where a private window is docked ----
    from PIL import Image, ImageGrab
    kept = [(o, n, getattr(o, n)) for o, n in ((SC, "real_pixels"), (SC, "virtual_origin"), (SC, "main_screen"), (SC, "active_screen"), (SC, "private_docked"), (SC, "save"), (SC, "keep_grid"),
                                              (SC, "last"), (SC, "locked"), (ImageGrab, "grab"), (ctypes, "windll"))]
    BLUE, pics, there = (0, 0, 255), [], [True]

    def pictured(which, screens, stage, secret, active=None):
        """(code, what it said, the picture's size, its left and top, is anything private in it)"""
        x0, y0 = min(s[0] for s in screens), min(s[1] for s in screens)
        size = (max(s[2] for s in screens) - x0, max(s[3] for s in screens) - y0)
        main = next(s for s in screens if s[:2] == (0, 0))
        im = Image.new("RGB", size, "red")
        im.paste(BLUE, (secret[0] - x0, secret[1] - y0, secret[2] - x0, secret[3] - y0))
        def info(mon, p):
            r = p._obj.rcMonitor
            r.left, r.top, r.right, r.bottom = stage
            return 1
        u.GetMonitorInfoW = info
        u.FindWindowW = lambda c, title: STAGE if there[0] and title == T.STAGE else 0
        u.IsWindowVisible = lambda h: 1
        SC.virtual_origin, SC.main_screen, SC.active_screen, SC.private_docked = lambda: (x0, y0), lambda: main, lambda: active, lambda: [secret]
        ImageGrab.grab = lambda *a, **k: im.copy() if k.get("all_screens") else im.crop((main[0] - x0, main[1] - y0, main[2] - x0, main[3] - y0))
        pics.clear()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = SC.zoom(*which) if isinstance(which, tuple) else SC.shot(which)
        if not pics:
            return code or 0, out.getvalue(), None, None, None
        im2, m = pics[0]
        return code or 0, out.getvalue(), (round(m["w"] * m["scale"]), round(m["h"] * m["scale"])), (m["ox"], m["oy"]), any(b > 200 for b in im2.getchannel("B").getdata())
    try:
        ctypes.windll = Dll
        SC.real_pixels, SC.locked, SC.keep_grid = (lambda f: f()), (lambda: False), (lambda *a: "x")
        SC.save = lambda im, m: pics.append((im.copy(), m)) or "p.png"
        SC.last = lambda: {"ox": 0, "oy": 0, "scale": 1}
        one = [(0, 0, 2560, 1440)]
        three = [(-1920, 0, 0, 1080), (0, 0, 1920, 1080), (1920, 0, 3840, 1080)]
        for name, screens, stage in (("one wide screen", one, one[0]), ("three, his on the left one", three, three[0]), ("...on the main one", three, three[1]), ("...on the right one", three, three[2])):
            secret = (stage[0] + 1300, 100, stage[0] + 1800, 700)
            got = pictured("stage", screens, stage, secret)
            check(f"a picture of his own screen, {name}: that screen whole, the private window grey", got[0] == 0 and got[2:] == ((stage[2] - stage[0], stage[3] - stage[1]), stage[:2], False), str(got))
            for which in ("all", "second", "primary", "active", (stage[0] + 1200, 50, 400, 400)):
                got = pictured(which, screens, stage, secret, stage)
                check(f"...{which if isinstance(which, str) else 'a close-up'}: nothing private in it", got[4] is False, str(got))
        there[0] = False
        got = pictured("stage", one, one[0], (0, 0, 9, 9))
        check("...with his screen not open: no picture, a plain sentence and an error code", got[:3] == (1, "Your own screen is not open, so there is no picture of it.\n", None), str(got))
        check("the tool tells of it", "active|stage]" in SC.__doc__)
    finally:
        for o, n, v in kept:
            setattr(o, n, v)
