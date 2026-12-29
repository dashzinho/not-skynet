"""15 Dec 2026, the first screen benchmark in real windows: five of the pilot's seven tasks failed because their app
was open behind another window. `elements.py front "App"` puts it in front. Windows refuses that to a program started
in the background at times, so there are three ways; and a page ABOUT an app is never taken for the app. No real
window is touched here."""
import contextlib, io, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    for p in ("app/features/abilities/pc", "app/core/engine/settings"):
        sys.path.insert(0, os.path.join(ROOT, *p.split("/")))
    import ctypes
    import elements as E, pointed as T, screenrisk as S, steplog

    # which windows count as an app's
    wins = {1: ("chrome.exe", "How to use Notepad - Google Chrome"), 2: ("Notepad.exe", "Untitled - Notepad"), 3: ("ApplicationFrameHost.exe", "Calculator"),
            4: ("chrome.exe", "A page - Google Chrome"), 5: ("chrome.exe", "New private window")}

    class U:
        def EnumWindows(self, f, _):
            for h in wins:
                f(h, 0)

        def IsWindowVisible(self, h):
            return 1

        def IsIconic(self, h):
            return 1                                     # (its place is not asked)
    w = object.__new__(E.Real)
    keep = {n: getattr(T, n) for n in ("title_of", "proc_of", "is_private")}
    mine = E.Real.__dict__.get("u32")
    try:
        T.title_of, T.proc_of = lambda h: wins[int(h)][1], lambda h: wins[int(h)][0]
        T.is_private = lambda app, title: "private" in title
        w.u32 = U()
        got = {n: [h for h, _, _ in w.of_app(n)] for n in ("Notepad", "Calculator", "browser", "Word", "use")}
        check("an app is found by its program or by a title that ends in its name; a page about it is not it", got["Notepad"] == [2] and got["Calculator"] == [3], str(got))
        check("the browser is any browser's window, never a private one; a word within a title finds nothing", got["browser"] == [1, 4] and got["Word"] == [] and got["use"] == [], str(got))
    finally:
        for n, v in keep.items():
            setattr(T, n, v)

    # the ways, one after the other
    class Win(E.Real):
        def __init__(self, works):
            self.now, self.works, self.tried = 9, works, []
            me = self

            class V:
                def IsIconic(self, h): return 0
                def GetWindowThreadProcessId(self, h, p): return 1
                def AttachThreadInput(self, a, b, c): return 1
                def BringWindowToTop(self, h): pass
                def SetForegroundWindow(self, h): me.tried.append("tied"); me.now = 2 if me.works == "tied" else 9
                def SwitchToThisWindow(self, h, b): me.tried.append("switch"); me.now = 2 if me.works == "switch" else 9
            self.u32 = V()

        def front(self): return self.now
        def sleep(self, s): pass
    uia = T.uia
    try:
        res = {}
        for works in ("tied", "focus", "switch", "none"):
            x = Win(works)

            class El:
                def SetFocus(self): x.tried.append("focus"); x.now = 2 if x.works == "focus" else 9
            T.uia = lambda: (type("A", (), {"ElementFromHandle": lambda s, h: El()})(), None)
            res[works] = (x.bring(2), x.tried, x.way)
        check("refused one way, it is tried the next, and no further than needed", res["tied"][:2] == (True, ["tied"]) and res["focus"][:2] == (True, ["tied", "focus"]) and res["switch"][:2] == (True, ["tied", "focus", "switch"]), str(res))
        check("...and refused all of them, it says so", res["none"][0] is False, str(res["none"]))
    finally:
        T.uia = uia

    # what is said of it
    class Off:
        def stopped(self): return "Stopped: you pressed Escape twice."
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        c = E.front(Off(), "Notepad", 0, 10)
    check("a stop holds for it too", c == 3 and "Escape" in out.getvalue(), str([c, out.getvalue()]))

    class None_:
        t = 0.0
        def stopped(self): return ""
        def clock(self): return self.t
        def sleep(self, s): self.t += s
        def of_app(self, n): return []
    out, n = io.StringIO(), None_()
    with contextlib.redirect_stdout(out):
        c = E.front(n, "Notepad", 2, 10)
    check("no window of it: waited for as long as asked, then exit 1", c == 1 and 2 <= n.t < 2.3 and "No window of Notepad" in out.getvalue(), str([c, n.t, out.getvalue()]))
    # 22 Dec 2026: --peek lists the window as bringing it up would, and does neither that nor keep it for a press
    kids = [{"type": 50000, "name": n, "aid": n, "rect": (0, 0, 50, 20)} for n in ("Bold", "Italic", "Send", "Search")]

    class Peek:
        t = 0.0
        def __init__(self): self.brought = 0
        def stopped(self): return ""
        def clock(self): return self.t
        def sleep(self, s): self.t += s
        def of_app(self, n): return [(7, "Notepad.exe", "Untitled - Notepad")]
        def bring(self, h): self.brought += 1; return True
        def root(self, h): return {"type": 50032}
        def children(self, n, e=None): return kids if n.get("type") == 50032 else []
    kept, saving = [], E.save
    E.save = lambda *a: kept.append(a)
    try:
        pk, fr = Peek(), Peek()
        with contextlib.redirect_stdout(io.StringIO()) as a:
            c1 = E.front(pk, "Notepad", 0, 10, peek=True)
        with contextlib.redirect_stdout(io.StringIO()) as b:
            c2 = E.front(fr, "Notepad", 0, 10)
    finally:
        E.save = saving
    check("front --peek: never brought up, and kept for no press", c1 == 0 and pk.brought == 0 and fr.brought == 1 and len(kept) == 1, str([c1, pk.brought, fr.brought, len(kept)]))
    check("...and listed just as bringing it up lists it", a.getvalue() == b.getvalue() and "Bold" in a.getvalue(), a.getvalue()[:300])
    check("--peek is read as an option", E.options(["front", "Notepad", "--peek"])[0]["peek"] is True)
    check("its way is a kind the step log knows", all(k in steplog.KINDS for k in ("there", "tied", "focus", "switch")) and "front" in steplog.TOOLS, "")
    check("putting an app in front is no press: nothing to ask about it", not S.command_reason('python app/features/abilities/pc/elements.py front "Notepad" --wait 6'), str(S.command_reason('python app/features/abilities/pc/elements.py front "Notepad" --wait 6')))
    check("...and a press in the same command is still looked at", bool(S.command_reason('python app/features/abilities/pc/elements.py front "Notepad" && python app/features/abilities/pc/elements.py press "Delete"')), "")

    # the window's headings: what tells the state it is in
    kids = [{"type": 50020, "name": "Scientific Calculator mode", "aid": "Header", "level": 80050}, {"type": 50020, "name": "Display is 0", "aid": "x", "level": 80051},
            {"type": 50020, "name": "just a text of the page", "aid": "p1", "level": 80050}, {"type": 50020, "name": "Secret title", "aid": "Title", "offscreen": True},
            {"type": 50000, "name": "Scientific notation", "aid": "b"}]
    for k in kids:
        k["rect"] = (0, 0, 50, 20)
    says = []
    items, _ = E.collect({"type": 50032}, lambda n, e: kids if n.get("type") == 50032 else [], says=says)
    check("a window's headings are told, its other texts are not", says == ["Scientific Calculator mode", "Display is 0"] and [i["name"] for i in items] == ["Scientific notation"], str([says, items]))
    out = E.render("CalculatorApp.exe", "Calculator", items, 0, False, 1, says)
    check("...on a line of their own after the list", out.split("\n")[-1] == 'Its headings: "Scientific Calculator mode"; "Display is 0"', out)
    many = []
    E.collect({"type": 50032}, lambda n, e: [{"type": 50020, "name": f"Heading {i}", "level": 80051, "rect": (0, 0, 50, 20)} for i in range(9)] if n.get("type") == 50032 else [], says=many)
    check("three at most", len(many) == 3, str(many))
