"""15 Dec 2026: "its control of on-screen apps should get closer to the newest voice computer-use agents". Two things
those do that he did not, both about whose mouse it is:
- a click came from nowhere: nothing showed where he was about to click, so there was no moment to pull away;
- he went on clicking and typing after the person had taken the mouse or the keyboard back, and text meant for one
  window went into the one they had just clicked into.
Now a small ring shows for a third of a second where a real click will land ("clickMarker", on unless set false; a
marker that fails never stops the click), and every tool that clicks or types first looks whether the mouse is where
he left it and whether any key or button was pressed that was not his own: then it stops with "stopped: ..." and a
code that is not 0, and stays stopped until they speak again.
Nothing here moves the mouse, presses a key or shows a window: the Win32 calls are replaced by fakes."""
import contextlib, io, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PC = os.path.join(ROOT, "app", "features", "abilities", "pc")


class FakeGui:
    """Stands where pyautogui would: it only writes down what it was asked."""
    FAILSAFE = True
    PAUSE = 0

    def __init__(self):
        self.did = []

    def __getattr__(self, name):
        return lambda *a, **k: self.did.append((name, a))


def run(check):
    sys.path.insert(0, PC)
    real_gui = sys.modules.get("pyautogui")
    gui = FakeGui()
    sys.modules["pyautogui"] = gui                      # whatever happens below, no real click can be made
    try:
        import hands as H
        import typing_keys as K
    except Exception as e:
        check("the tools that click and type share one module that knows when to stop (app/features/abilities/pc/hands.py)", False, repr(e)[:200])
        sys.modules.pop("pyautogui", None)
        if real_gui:
            sys.modules["pyautogui"] = real_gui
        return
    keep = {n: getattr(H, n) for n in ("cursor", "last_input", "tick", "settings")}
    keepK = {n: getattr(K, n) for n in ("_send", "u32", "password_focused")}
    world = {"cur": (100, 100), "li": 1000, "tick": 1000, "settings": {}}
    H.cursor, H.last_input, H.tick, H.settings = (lambda: world["cur"]), (lambda: world["li"]), (lambda: world["tick"]), (lambda: world["settings"])
    sent = []
    K._send = lambda inputs: sent.append(len(inputs)) or len(inputs)
    K.password_focused = lambda: False

    def stopped(fn):
        try:
            fn()
            return ""
        except H.Stopped as e:
            return str(e)

    try:
        # ---- the rule itself: was that theirs? ----
        st = {"x": 100, "y": 100, "tick": 1000, "at": 50.0}
        check("nothing noted yet: the first action of a request is never refused (they had the mouse while they spoke)", H.taken(None, (5, 5), 99999, 60.0) == "", "")
        check("the mouse where he left it and no input since: he goes on", H.taken(st, (102, 99), 1000, 60.0) == "", H.taken(st, (102, 99), 1000, 60.0))
        check("the mouse somewhere else: they took it back", H.taken(st, (300, 100), 1000, 60.0).startswith("stopped: you took the mouse back"), H.taken(st, (300, 100), 1000, 60.0))
        check("a key or a button pressed after his own last input: theirs, though the mouse did not move",
              H.taken(st, (100, 100), 1900, 60.0).startswith("stopped: you pressed a key"), H.taken(st, (100, 100), 1900, 60.0))
        check("...his own input, a few milliseconds late in Windows' count, is not theirs", H.taken(st, (100, 100), 1030, 60.0) == "", "")
        check("...and the count that starts again from nothing after 49 days is read right",
              H.taken(dict(st, tick=0xFFFFFF00), (100, 100), 0x200, 60.0).startswith("stopped: you pressed") and H.taken(dict(st, tick=0x200), (100, 100), 0xFFFFFF00, 60.0) == "", "")
        check("what he did long ago is no sequence: nothing is held against a mouse that moved since", H.taken(st, (900, 900), 99999, 50.0 + H.LIVE + 1) == "", "")
        check("Escape twice, a moment ago, stops; an old one does not", H.escaped(100.0, 103.0) and H.escaped(100.0, 99.99) and not H.escaped(100.0, 90.0) and not H.escaped(100.0, 100.0 + H.ESC_FOR + 1) and not H.escaped(None, 5.0), "")

        # ---- before and after each action, with the files in a throwaway home ----
        H.reset()
        check("a first click passes", stopped(H.check) == "", stopped(H.check))
        H.done()
        check("...and what he did is noted: where the mouse was left and when", (H.read() or {}).get("x") == 100 and (H.read() or {}).get("tick") == 1000, str(H.read()))
        check("the next one passes while nothing of theirs happened", stopped(H.check) == "", "")
        world["cur"] = (400, 260)
        why = stopped(H.check)
        check("they move the mouse: the next action is refused, in words the mind can say", why.startswith("stopped: you took the mouse back") and "ask" in why.lower(), why)
        world["cur"] = (100, 100)
        check("...and it stays refused for a moment even with the mouse back in place (no blind second try)", stopped(H.check).startswith("stopped:"), "")
        H.reset()
        check("...until they speak again (the app clears it with each request)", stopped(H.check) == "", "")
        H.done(); world["li"] = 5000; world["tick"] = 5000
        check("a key of theirs between two actions stops the second", stopped(H.check).startswith("stopped: you pressed a key"), "")
        H.reset(); H.done(); world["li"] = 9000; world["tick"] = 9000
        H.mine()
        check("an input of his own outside the sequence (a volume key, a backspace of undo) is not taken for theirs", stopped(H.check) == "", stopped(H.check))
        world["cur"] = (700, 700)
        check("their own words typed as they speak are a fresh instruction each time: no check of the mouse", stopped(lambda: H.check(his=True)) == "", "")
        world["settings"] = {"takeBack": False}
        check("\"takeBack\": false turns the check off", stopped(H.check) == "", "")
        world["settings"] = {}
        os.makedirs(os.path.dirname(H.STOP), exist_ok=True)
        open(H.STOP, "w").write("x")
        check("Escape twice stops every tool, their own dictation too", stopped(lambda: H.check(his=True)).startswith("stopped: you pressed Escape twice"), stopped(lambda: H.check(his=True)))
        H.reset()
        check("...and that is cleared with the rest", not os.path.exists(H.STOP) and stopped(H.check) == "", "")

        # ---- a real click: the ring first, then the click ----
        world["cur"] = (100, 100); order = []
        H.click(640, 360, lambda x, y: order.append(("click", x, y)), show=lambda x, y, ms: order.append(("ring", x, y, ms)))
        check("the ring is shown where the click will land, for about a third of a second, before the click",
              [o[0] for o in order] == ["ring", "click"] and order[0][1:3] == (640, 360) and 250 <= order[0][3] <= 500 and order[1][1:] == (640, 360), str(order))
        H.reset(); order = []

        def broken(x, y, ms):
            raise OSError("no window to be had")
        H.click(10, 20, lambda x, y: order.append("click"), show=broken)
        check("a ring that cannot be shown never stops the click", order == ["click"], str(order))
        H.reset(); order = []; world["settings"] = {"clickMarker": False}
        H.click(10, 20, lambda x, y: order.append("click"), show=lambda x, y, ms: order.append("ring"))
        check("\"clickMarker\": false: the click with no ring and no wait", order == ["click"] and H.marker_on() is False, str(order))
        world["settings"] = {}; H.reset(); order = []

        def pulled(x, y, ms):
            world["cur"] = (900, 500)                    # they pull the mouse away while the ring shows
        why = stopped(lambda: H.click(10, 20, lambda x, y: order.append("click"), show=pulled))
        check("the mouse pulled away while the ring shows: no click", why.startswith("stopped: you took the mouse back") and order == [], why + str(order))
        px = H.ring(44)
        mid, edge = (22 * 44 + 22) * 4, (22 * 44 + 22 + 15) * 4
        check("the ring is a ring: nothing in its middle (what is clicked stays visible), opaque on its line", len(px) == 44 * 44 * 4 and px[mid + 3] == 0 and px[edge + 3] > 200, f"{len(px)} {px[mid + 3]} {px[edge + 3]}")

        # ---- screen.py: every click, key and scroll goes through it ----
        world["cur"] = (100, 100); H.reset()
        import importlib.util
        spec = importlib.util.spec_from_file_location("screen_hands", os.path.join(PC, "screen.py"))
        S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
        S.last = lambda: None                            # image coordinates are screen coordinates here
        shown = []
        keep_show = H._show
        H._show = lambda x, y, ms: shown.append((x, y))
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = S.main(["click", "300", "200"])
            check("screen.py click: the ring, then the click, and it says what it did", code in (0, None) and shown == [(300, 200)] and gui.did and gui.did[-1][0] == "click" and "clicked" in out.getvalue(), f"{code} {shown} {gui.did} {out.getvalue()}")
            gui.did.clear(); world["cur"] = (800, 40); out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = S.main(["click", "300", "200"])
            check("...and after they moved the mouse it clicks nothing, says why and ends with a code that is not 0",
                  code == H.CODE and code != 0 and gui.did == [] and out.getvalue().startswith("stopped: you took the mouse back"), f"{code} {gui.did} {out.getvalue()}")
            H.reset(); world["cur"] = (100, 100); H.done(); world["li"] = world["tick"] = 20000; out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = S.main(["type", "hello"])
            check("screen.py type after a key of theirs: nothing typed", code == H.CODE and gui.did == [] and "stopped:" in out.getvalue(), f"{code} {gui.did} {out.getvalue()}")
            H.reset(); shown.clear(); out = io.StringIO()
            with contextlib.redirect_stdout(out):
                S.main(["key", "ctrl+s"])
            check("a key press shows no ring (there is no click to announce)", shown == [] and gui.did and gui.did[-1][0] == "hotkey", f"{shown} {gui.did}")
            gui.did.clear(); os.environ["NOTSKYNET_UNATTENDED"] = "1"; out = io.StringIO()
            try:
                with contextlib.redirect_stdout(out):
                    code = S.main(["click", "300", "200"])
            finally:
                os.environ.pop("NOTSKYNET_UNATTENDED", None)
            check("a run nobody attends does not click or type on their screen (it could look, as before)", code == 1 and gui.did == [] and "nobody attends" in out.getvalue(), f"{code} {gui.did} {out.getvalue()}")
        finally:
            H._show = keep_show

        # ---- typing: into the window it started in, and only while they leave it alone ----
        class U32:
            def __init__(self, fronts):
                self.fronts, self.n = fronts, 0

            def GetForegroundWindow(self):
                self.n += 1
                return self.fronts[min(self.n - 1, len(self.fronts) - 1)]

        text = "x" * 100                                 # five chunks of 24
        sent.clear(); K.u32 = U32([7, 7, 9])
        n = K.type_text(text, 7)
        check("typing stops before the chunk when another window came in front (they clicked elsewhere): nothing goes into it",
              n == 48 and len(sent) == 2 and "window" in K.STOPPED, f"{n} {sent} {K.STOPPED}")
        sent.clear(); K.u32 = U32([7])
        calls = []
        n = K.type_text(text, 7, stop=lambda: calls.append(1) or ("stopped: you pressed Escape twice" if len(calls) > 3 else ""))
        check("...and when the tool is told to stop between two chunks (Escape twice, the mouse taken back)", n == 72 and K.STOPPED.startswith("stopped: you pressed Escape"), f"{n} {K.STOPPED}")
        sent.clear()
        n = K.type_text("hello", 7)
        check("a text typed whole says so", n == 5 and K.STOPPED == "", f"{n} {K.STOPPED}")

        import typetext as TT
        keep_ref = TT.refusal
        TT.refusal = lambda: (7, "notepad.exe", "Untitled - Notepad", "")
        try:
            H.reset(); world["cur"] = (100, 100); world["li"] = world["tick"] = 30000
            H.done(); world["cur"] = (640, 480); sent.clear(); out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = TT.main(["type", "to the wrong place"])
            check("typetext after they took the mouse back: not one character, \"stopped: ...\", a code that is not 0",
                  code == H.CODE and sent == [] and out.getvalue().startswith("stopped: you took the mouse back"), f"{code} {sent} {out.getvalue()}")
            sent.clear(); out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = TT.main(["type", "what they dictate", "--json"])
            o = json.loads(out.getvalue() or "{}")
            check("...while what they dictate themselves is still typed (the app's dictation: every sentence is their own instruction)", code == 0 and o.get("typed") == 17 and o.get("all") is True, out.getvalue())
            H.reset(); sent.clear(); K.u32 = U32([7, 7, 9]); out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = TT.main(["type", text])
            check("typetext cut short by a window that changed says how far it got and ends with a code that is not 0 (it said so and ended with 0: the mind went on)",
                  code == H.CODE and out.getvalue().startswith("stopped:") and "48" in out.getvalue(), f"{code} {out.getvalue()}")
        finally:
            TT.refusal = keep_ref
        src = open(os.path.join(ROOT, "app", "features", "screen", "desktop.js"), encoding="utf-8").read()
        check("the app clears what was stopped when they speak again", "J.on('request'" in src and "hands.json" in src and "hands.stop" in src, "")
        det = open(os.path.join(ROOT, "docs", "DETAILS.md"), encoding="utf-8").read()
        check("the settings are written down where the others are", '"clickMarker"' in det and '"takeBack"' in det, "")
    finally:
        for n, v in keep.items():
            setattr(H, n, v)
        for n, v in keepK.items():
            setattr(K, n, v)
        H.reset()
        sys.modules.pop("pyautogui", None)
        if real_gui:
            sys.modules["pyautogui"] = real_gui
