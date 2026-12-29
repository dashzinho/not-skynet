"""16 Dec 2026: someone who had not written the screen pilot read it to break it, the day it was merged. What they
found, each as a check: a dialog that writes over a file or throws changes away was answered without a yes; a text and
a press of "OK" ran a program from the Run box; names that move money or bind him were nobody's word; a letter could
answer a dialog; the look for what was typed never happened (it raised, and the raise was caught); --app was not read by
`do`; and a path was typed with an Enter in the middle of it. Nothing real is pressed or typed."""
import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    for d in (os.path.join(ROOT, "app", "features", "abilities", "pc"), os.path.join(ROOT, "app", "core", "engine", "settings")):
        if d not in sys.path:
            sys.path.insert(0, d)
    import elements as E
    import screenrisk as R
    keep = R._hints
    R._hints = lambda now=None: []
    try:
        save = "Do you want to save changes to Untitled?"
        over = "Confirm Save As notes.txt already exists. Do you want to replace it?"
        leave = "Leave site? Changes you made may not be saved."
        check("writing over a file that is there waits for a yes", R.around("Yes", "button", "", over) == "overwrite")
        check("...and saying no to it does not", R.around("No", "button", "", over) == "" and R.around("Cancel", "button", "", over) == "")
        check("not saving what was changed waits for a yes", all(R.around(n, "button", "", save) == "discard" for n in ("Don't save", "No", "Ne pas enregistrer", "Não guardar")))
        check("...saving it, or going back, does not", all(R.around(n, "button", "", save) == "" for n in ("Save", "Yes", "Cancel")))
        check("leaving a page that was not saved waits for a yes", R.around("Leave", "button", "", leave) == "discard" and R.around("Cancel", "button", "", leave) == "")
        check("a dialog about nothing of the kind is answered as before", all(R.around(n, "button", "", "Open the file in a new tab?") == "" for n in ("Yes", "No", "OK")))
        asks = ["Transfer", "Withdraw", "Donate", "Subscribe", "Unsubscribe", "Book now", "Place bid", "Accept all", "I agree", "Move to trash", "Move to Bin",
                "Merge pull request", "Commit changes", "Löschen", "Senden", "Kaufen", "Zahlungspflichtig bestellen", "SendMessage", "DeleteAll"]
        check("names that move money, bind him or throw away wait for a yes", [n for n in asks if not R.consequential(n, "button")] == [], [n for n in asks if not R.consequential(n, "button")])
        free = ["Reply", "Forward", "Share", "Bookmarks", "Archive board", "Show details", "Save", "Search", "Clear samples", "Yes", "No", "OK", "Booking history", "Binary", "Agreements list of 3"]
        check("...and the names of every day do not", [n for n in free if R.consequential(n, "button")] == [], [n for n in free if R.consequential(n, "button")])

        def risks(t):
            s, e = R.parse_steps(t)
            return [(i, k) for i, k, _n, _w in R.risks(s)], e
        check("a text and a press of OK is a text and Enter", risks("type 'cmd /c calc'; press 'OK'")[0] == [(1, "press")] and risks("put 'Open:' = 'x'; press 'Run'")[0] == [(1, "press")])
        check("a pasted text and Enter is a typed one", risks("key ctrl+v; key enter")[0] == [(1, "enter")])
        check("a field filled and a button that is not Enter's: no question", risks("type 'Porto'; press 'Save'")[0] == [] and risks("press 'OK'")[0] == [])
        check("a path keeps its backslash and n", R.newlines(r"C:\data\notes.txt") == r"C:\data\notes.txt" and R.newlines(r"\\box\new\n.txt") == r"\\box\new\n.txt")
        check("...and a written new line elsewhere is still one", R.newlines(r"one\ntwo in C:\new\n") == "one\ntwo in C:\\new\\n" and R.parse_steps(r"type 'a\nb'")[0][0]["arg"] == "a\nb")

        # the look for what was typed: with the real method, and a window made of nothing
        class P:
            def __init__(self, v): self.CurrentValue = v
            def QueryInterface(self, _i): return self
        class El:
            CurrentIsPassword = False
            def __init__(self, v): self.v = v
            def GetCurrentPattern(self, n): return P(self.v) if n == 10002 else None
        class A:
            def __init__(self, v): self.v = v
            def GetFocusedElement(self): return El(self.v)
        class U:
            IUIAutomationTextPattern = IUIAutomationValuePattern = object
        old = E.T.uia, E.T.proc_of, E.T.title_of
        try:
            w = object.__new__(E.Real)
            w.front = lambda: 5
            E.T.proc_of, E.T.title_of = (lambda h: "notepad.exe"), (lambda h: "Untitled")
            E.T.uia = lambda: (A("a sentence that was typed here"), U)
            check("what was typed is looked for, and found", w.shows("that was typed here") is True and getattr(w, "looked", False))
            check("...and missed when it is not there", w.shows("another sentence altogether") is False)
            E.T.title_of = lambda h: "Bank - InPrivate"
            check("...and a private window is not looked into", w.shows("that was typed here") is None)
        finally:
            E.T.uia, E.T.proc_of, E.T.title_of = old

        class W:
            def window(self, part): return (None, "", "", f"No window with \"{part}\" in its title.") if part != "Chart" else (7, "tv.exe", "Chart", "")
            def of_app(self, name): return [(9, "tradingview.exe", "BTC 104,221")]
        check("a step finds the window by its program when its title has changed", E.window_of(W(), {"window": "BTC 104,220", "app": "TradingView"})[0] == 9 and E.window_of(W(), {"window": "Chart", "app": "x"})[0] == 7)
        check("...and only then", E.window_of(W(), {"window": "BTC", "app": ""})[0] is None)
        src = open(os.path.join(ROOT, "app", "features", "abilities", "pc", "batch.py"), encoding="utf-8").read()
        check("a batch finds its window the same way, and a letter does not answer a dialog", "E.window_of(w, o)" in src and "lettered" in src)
    finally:
        R._hints = keep
    js = r"""const P=require(process.argv[1]);const p=(l)=>P.parse(l)||{};
const a=p('type "C:\\new\\notes.txt"'),b=p('type "one\\ntwo"');console.log(JSON.stringify([a.verb||null,a.text||null,!!b.rejected]));"""
    try:
        out = subprocess.run(["node", "-e", js, os.path.join(ROOT, "app", "core", "mind", "pilot.js")], capture_output=True, text=True, timeout=30)
        check("the pilot may type a path, and still no new line", out.stdout.strip() == '["type","C:\\\\new\\\\notes.txt",true]', (out.stdout + out.stderr)[-300:])
    except Exception as e:
        check("the pilot may type a path, and still no new line", False, repr(e))
