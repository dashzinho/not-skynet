"""15 Dec 2026: "screen work costs one turn of the model for each action, about 2.7 s each". Opening a menu, choosing
from it and typing a name were three or four turns: call the tool, read its line, think, call the next. The steps he
already knows go in one call now: elements.py do "press 'File'; press 'Save as'; type 'notes.txt'; key ctrl+s"
(app/features/abilities/pc/batch.py), and what must be checked between two steps is checked there, without the model.

What must hold, shown on a made-up window (nothing real is read, pressed or typed here):
- a small fixed vocabulary, six steps at most, a short list of keys; anything else refuses the whole batch
- each step looks for its thing afresh, by its whole name; two that fit, or a thing that changed, press nothing
- the first failure ends it; a new window or another window in front ends it ("not run: the window changed")
- the mouse taken back stops it (exit code 3)
- it prints a line for each step and the list of the window now in front; what was typed is in no line and no log"""
import contextlib, io, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PC = os.path.join(ROOT, "app", "features", "abilities", "pc")


def N(ctype, name="", kids=(), **k):
    d = {"type": ctype, "name": name, "enabled": True, "offscreen": False, "password": False, "rect": (10, 10, 90, 30), "aid": "", "pats": {"invoke"}, "kids": list(kids)}
    d.update(k)
    return d


def window():
    return N(50032, "Untitled - Editor", pats=set(), kids=[
        N(50010, "Application", pats=set(), kids=[N(50011, "File", pats={"expand"}, expand=0, rect=(0, 0, 40, 20)), N(50011, "Edit", pats={"expand"}, expand=0, rect=(40, 0, 80, 20))]),
        N(50021, "Toolbar", pats=set(), kids=[
            N(50000, "Save", rect=(0, 30, 40, 50)), N(50000, "Save as", rect=(40, 30, 80, 50)), N(50000, "Print", enabled=False, rect=(80, 30, 120, 50)),
            N(50000, "Close", rect=(160, 30, 200, 50))]),
        N(50033, "Sign in", pats=set(), kids=[
            N(50004, "User name", pats={"value"}, rect=(0, 60, 200, 80), value="ZEBRAVALUE"),
            N(50004, "Password", pats={"value"}, password=True, rect=(0, 90, 200, 110), value="hunter2-never-shown"),
            N(50002, "Remember me", pats={"toggle"}, toggle=1, rect=(0, 120, 200, 140)),
            N(50000, "Close", rect=(0, 150, 60, 170))]),
        N(50008, "Files", pats=set(), kids=[N(50007, f"file {i}.txt", pats={"select", "invoke"}, rect=(0, 200 + 20 * i, 200, 220 + 20 * i), offscreen=i > 8) for i in range(60)]),
    ])


class World:
    """What batch.py asks of Windows, answered from the made-up window. It writes down what was done."""

    def __init__(self, tree=None, app="editor.exe", title="Untitled - Editor"):
        self.tree, self.app, self.title, self.hwnd = tree or window(), app, title, 4242
        self.fg, self.windows, self.now = 4242, {4242, 11}, 0.0
        self.acted, self.clicked, self.typed, self.keyed, self.slept, self.dones, self.looks = [], [], [], [], [], 0, 0
        self.stops, self.after = [], {}                  # the answers of check(), in order; what happens when a thing is pressed
        self.say, self.on_late = "", None

    def clock(self):
        return self.now

    def window(self, part):
        return (self.fg, self.app, self.title, "") if self.fg == self.hwnd else (self.fg, "other.exe", "Another window", "")

    def root(self, hwnd):
        self.looks += 1
        return self.tree if hwnd == self.hwnd else N(50032, "Another window", pats=set(), kids=[N(50000, "OK")])

    def children(self, node, expired):
        return list(node.get("kids") or [])

    def act(self, item, how):
        self.acted.append((how, item["name"]))
        if item["name"] in self.after:
            self.after[item["name"]](self)
        return how

    def click_quiet(self, item, say):
        self.clicked.append(item["name"])
        return 0, say

    def stopped(self):
        return ""

    def front(self):
        return self.fg

    def tops(self):
        return frozenset(self.windows)

    def check(self):
        return self.stops.pop(0) if self.stops else ""

    def done(self):
        self.dones += 1

    def sleep(self, s):
        self.now += s
        self.slept.append(s)

    def type(self, text):
        self.typed.append(text)
        return 0, f"typed {len(text)} characters into Editor"

    def key(self, combo):
        self.keyed.append(combo)
        return 0, f"pressed {combo}"

    def focused(self):
        return getattr(self, "focus", None)


def run(check):
    sys.path.insert(0, PC)
    try:
        import elements as E
        import batch as B
        import screenrisk as R
        import steplog
    except Exception as e:
        check("there is a way to run several steps in one call (app/features/abilities/pc/batch.py, elements.py do)", False, repr(e)[:200])
        return

    def go(w, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = E.main(list(argv), world=w)
        return code, out.getvalue().strip()

    try:
        os.remove(steplog.FILE)
    except OSError:
        pass
    # ---- 16 Dec 2026: typed text is looked for in the window, where that can be read ----
    w = World()
    w.shows = lambda text: False
    code, out = go(w, "do", "type 'hello there'")
    check("text that did not arrive is not reported as typed", code == 1 and "not in the window" in out and "hello" not in out, out)
    w = World(); n = []
    w.shows = lambda text: (n.append(1), len(n) >= 3)[1]
    code, out = go(w, "do", "type 'hello there'")
    check("...a window that shows it a moment later is waited for", code == 0 and len(n) == 3, out)
    w = World(); w.shows = lambda text: None
    code, out = go(w, "do", "type 'hello there'")
    check("...and where it cannot be read, it is as before", code == 0, out)
    try:
        os.remove(steplog.FILE)
    except OSError:
        pass
    # ---- the steps run, in order, and the answer needs no second look ----
    w = World()
    code, out = go(w, "do", "press 'File'; press 'Save as'; type 'ZEBRATEXT notes.txt'; key Ctrl + S; expect 'Save'")
    rows = out.splitlines()
    check("the steps of one call run in order: a press through the app, the text through the typing of typetext.py, a key",
          code == 0 and w.acted == [("expand", "File"), ("invoke", "Save as")] and w.typed == ["ZEBRATEXT notes.txt"] and w.keyed == ["ctrl+s"], f"{code} {w.acted} {w.typed} {w.keyed}\n{out[:300]}")
    check("one short line for each step says what was done",
          rows[0].startswith("1 done: opened menu \"File\"") and rows[1].startswith("2 done: pressed button \"Save as\"") and rows[2] == "3 done: typed 19 characters into Editor"
          and rows[3] == "4 done: pressed ctrl+s" and rows[4].startswith("5 done: yes"), "\n".join(rows[:6]))
    listed = rows[rows.index("") + 1:] if "" in rows else []
    check("then the list of the window now in front, as `list` prints it, at most 40 things, so the next turn needs no look",
          bool(listed) and listed[0].startswith("Editor - Untitled - Editor") and len([r for r in listed if r[:1].isdigit()]) == 40 and "more left out" in listed[-1], "\n".join(listed[:3] + listed[-2:]))
    check("what was typed is in no line of the answer, and no text of a field or a password is", "ZEBRATEXT" not in out and "ZEBRAVALUE" not in out and "hunter2" not in out, out[:200])
    code2, out2 = go(w, "press", "1")
    check("...and its numbers are good for the next press, as a list's are", code2 == 0 and len(w.acted) == 3, out2)
    check("after each press of his own the place of the mouse is noted at once (hands.py), so what they do next is seen as theirs", w.dones == 2, str(w.dones))
    check("between two steps it waits until the window has stopped changing, looking at little", w.looks >= 2 * 5 and sum(w.slept) < 1.0, f"{w.looks} {w.slept}")
    src = open(os.path.join(PC, "elements.py"), encoding="utf-8").read() + open(os.path.join(PC, "batch.py"), encoding="utf-8").read()
    check("typing in a batch is typetext.py's own typing (its refusals, its undo), not a value written into the field (but for what they asked for in the background, where there is no keyboard)",
          "typetext.main([\"type\", text]" in src and src.count(".SetValue(") == 2 and ".SetValue(" in src.split("def put(self", 1)[1].split("\n    def ", 1)[0]
          and "IUIAutomationRangeValuePattern" in src.split("def slide(self", 1)[1].split("\n    def ", 1)[0] and ".SetValue(to)" in src.split("def slide(self", 1)[1].split("\n    def ", 1)[0]     # (16 Dec 2026: and a slider its number, never a text)
          and "put is for the background (--back)" in src and "typetext.refusal()" in src, "")

    # ---- the vocabulary is small and fixed ----
    for bad, why in (("key alt+f4", "closing a window"), ("key win+r", "the Windows key"), ("key ctrl+enter", "sending"), ("key delete", "deleting"), ("key alt+tab", "another window"),
                     ("key ctrl+shift+esc", "the task manager"), ("run 'calc'", "a verb that is not one of the six"), ("wait 5", "a wait over three seconds"),
                     ("press 'Save'; " * 7, "more than six steps"), ("press", "a press of nothing"), ("press 'Save", "a quote left open")):
        w = World(); code, out = go(w, "do", "press 'Save'; " + bad if not bad.startswith("press 'Save';") else bad)
        check(f"{why} ({bad[:18]}) refuses the whole batch: nothing is run, not even the steps before it", code == 1 and w.acted == [] and w.typed == [] and w.keyed == [] and "Nothing was run" in out, f"{code} {out[:160]} {w.acted}")
    ok = ["enter", "tab", "shift+tab", "escape", "up", "down", "left", "right", "home", "end", "page up", "Page Down", "ctrl+a", "ctrl+c", "ctrl+v", "ctrl+x", "ctrl+z", "ctrl+s", "ctrl+f",
          "ctrl+t", "ctrl+w", "ctrl+l", "alt+f", "f2", "f5", "Esc"]
    check("the keys a batch may press are the short list, however they are written", all(R.key_name(k) for k in ok) and R.key_name("page up") == "pageup" and R.key_name("Esc") == "escape", str([k for k in ok if not R.key_name(k)]))
    check("...and nothing else: no Windows key, no alt+f4, no delete, no function key but rename and reload",
          not any(R.key_name(k) for k in ("win+r", "alt+f4", "delete", "backspace", "ctrl+enter", "ctrl+shift+s", "f4", "f11", "ctrl+alt+delete", "alt+tab", "ctrl+n", "ctrl+p", "space", "")), "")
    try:
        import typing_keys as K
        keys = (K.combo_keys("ctrl+s"), K.combo_keys("shift+tab"), K.combo_keys("alt+f"), K.combo_keys("f5"))
    except Exception as e:
        keys = repr(e)
    check("each key of a combination is sent as that key (typing_keys.py)", keys == ([(0x11, 0), (0x53, 0)], [(0x10, 0), (0x09, 0)], [(0x12, 0), (0x46, 0)], [(0x74, 0)]), str(keys))

    # ---- stop at the first failure or doubt ----
    w = World(); code, out = go(w, "do", "press 'Save'; press 'Launch missiles'; press 'Save as'; type 'x'")
    rows = out.splitlines()
    check("the first step that fails ends it: nothing after it is run, and the exit code says so",
          code == 1 and w.acted == [("invoke", "Save")] and w.typed == [] and rows[1].startswith("2 failed: nothing named") and rows[2] == "3 not run" and rows[3] == "4 not run", f"{code} {w.acted}\n{out[:300]}")
    w = World(); code, out = go(w, "do", "press 'Close'; press 'Save'")
    check("two things with that name: neither is pressed, and nothing after it runs", code == 1 and w.acted == [] and "2 things are named" in out and "2 not run" in out, out[:200])
    w = World(); code, out = go(w, "do", "press 'Sav'")
    check("in a batch a name is the whole name: a beginning presses nothing (nobody reads the line in between)", code == 1 and w.acted == [] and "1 failed" in out, out[:160])
    w = World(); code, out = go(w, "do", "press 'save AS'")
    check("...whatever its capitals", code == 0 and w.acted == [("invoke", "Save as")], out[:160])
    w = World(); code, out = go(w, "do", "press 'Print'; press 'Save'")
    check("a thing that is switched off is not pressed", code == 2 and w.acted == [] and "disabled" in out, out[:160])
    w = World(); code, out = go(w, "do", "focus 'Password'; type 'x'")
    check("a password field never gets the cursor, and nothing is typed after it", code == 2 and w.acted == [] and w.typed == [] and "password field" in out, out[:200])
    w = World(); code, out = go(w, "do", "focus 'User name'; type 'sam'")
    check("focus puts the cursor in a text field, and only in one", code == 0 and w.acted == [("focus", "User name")] and w.typed == ["sam"], out[:200])
    w = World(); code, out = go(w, "do", "focus 'Save'")
    check("...a button is not a field", code == 1 and w.acted == [], out[:160])
    w = World(); code, out = go(w, "do", "expect 'Print'; press 'Save'")
    check("expect says no for a thing that is switched off or not there, and that ends the batch", code == 1 and w.acted == [] and "1 failed: no" in out, out[:160])

    # ---- each step looks afresh: nothing acts on what is no longer there as it was ----
    w = World()
    w.after["Save"] = lambda w_: w_.tree["kids"][1]["kids"].pop(1)            # pressing Save takes "Save as" away
    code, out = go(w, "do", "press 'Save'; press 'Save as'")
    check("a thing that went away with the step before is not pressed", code == 1 and w.acted == [("invoke", "Save")] and "2 failed" in out, out[:200])
    w = World(); go(w, "list")
    nums = {r.split(" ", 2)[2].split('"')[1]: r.split(" ")[0] for r in go(w, "list")[1].splitlines()[1:] if '"' in r}
    code, out = go(w, "do", f"press #{nums['Save as']}")
    check("a number of the last list presses that thing", code == 0 and w.acted == [("invoke", "Save as")], out[:200])
    w = World(); go(w, "list")
    w.after["Save"] = lambda w_: w_.tree["kids"][1]["kids"][1].update(name="Delete all")
    code, out = go(w, "do", f"press 'Save'; press #{nums['Save as']}")
    check("...but not when the thing is no longer what was listed: a number never presses what took its place",
          code == 1 and w.acted == [("invoke", "Save")] and "list again" in out, out[:260])
    w = World(); go(w, "list"); w.hwnd = w.fg = 777; w.windows = {777}
    code, out = go(w, "do", "press #2")
    check("...and never in another window than the one that was listed", code == 1 and w.acted == [] and "list again" in out, out[:200])

    # ---- the window changed: the rest is not assumed ----
    w = World()
    w.after["Save as"] = lambda w_: w_.windows.add(99)                         # a dialog came up
    code, out = go(w, "do", "press 'Save as'; type 'notes.txt'; key tab")
    rows = out.splitlines()
    check("a new window or dialog ends the batch: the steps left are \"not run: the window changed\", and nothing is typed into it unseen",
          code == 0 and w.typed == [] and w.keyed == [] and rows[1] == "2 not run: the window changed" and rows[2] == "3 not run: the window changed", f"{code}\n{out[:300]}")
    w = World()
    w.after["Save"] = lambda w_: setattr(w_, "fg", 555)
    code, out = go(w, "do", "press 'Save'; press 'Save as'")
    check("another window in front ends it too, and the list that comes back is of that window", code == 0 and w.acted == [("invoke", "Save")] and "2 not run: the window changed" in out and "Another window" in out, out[:300])
    w = World(); w.fg = 555; w.hwnd = 4242

    class Named(World):
        def window(self, part):
            return (4242, self.app, self.title, "") if part else super().window(part)

        def bring(self, hwnd):
            return False                                 # (Windows does not let it come forward)
    w = Named(); w.fg = 555
    code, out = go(w, "do", "type 'hello'", "--window", "Editor")
    check("text is typed only when the batch's window is the one in front", code == 1 and w.typed == [] and "not the window in front" in out, out[:200])

    class Moving(World):
        def root(self, hwnd):
            self.looks += 1
            t = window(); t["kids"][1]["kids"].append(N(50000, f"tick {self.looks}"))
            return t
    w = Moving(); code, out = go(w, "do", "press 'Save'")
    check("a window that never stops changing is waited for a second and a half at most", code == 0 and 1.4 <= sum(w.slept) <= 1.7, str(sum(w.slept)))

    # ---- the mouse is theirs to take back ----
    w = World(); w.stops = ["", "stopped: you took the mouse back. Nothing more was clicked or typed."]
    code, out = go(w, "do", "press 'Save'; press 'Save as'; type 'x'")
    check("before every step it asks whether the mouse and keyboard are still his: taken back, it stops there with the code 3",
          code == 3 and w.acted == [("invoke", "Save")] and w.typed == [] and out.splitlines()[1].startswith("2 stopped: you took the mouse back") and "3 not run" in out, f"{code}\n{out[:300]}")
    check("...and the real check is the one every tool that clicks or types makes", "hands.check()" in src and "hands.done()" in src, "")

    # ---- what is never read, and a dry run ----
    w = World(app="chrome.exe", title="Bank - Google Chrome (Incognito)"); code, out = go(w, "do", "press 'Save'; type 'x'")
    check("a private window: nothing is listed, pressed or typed", code == 2 and w.acted == [] and w.typed == [] and "private window" in out and "Save" not in out, out[:200])
    w = World(); code, out = go(w, "do", "press 'Save'; type 'ZEBRATEXT'; key enter; press 'Nope'", "--dry")
    check("--dry runs nothing and says what each step would do", code == 0 and w.acted == [] and w.typed == [] and w.keyed == [] and w.dones == 0 and "would press button \"Save\"" in out
          and "would type 9 characters" in out and "ZEBRATEXT" not in out, out[:400])
    old = os.environ.get("NOTSKYNET_UNATTENDED")
    os.environ["NOTSKYNET_UNATTENDED"] = "1"
    try:
        w = World(); code, out = go(w, "do", "press 'Save'")
    finally:
        os.environ.pop("NOTSKYNET_UNATTENDED", None) if old is None else os.environ.__setitem__("NOTSKYNET_UNATTENDED", old)
    check("a run nobody attends is refused before anything is looked at", code == 1 and w.acted == [] and w.looks == 0 and "nobody attends" in out, out[:160])

    # ---- the clocks: numbers and kinds, never a name or a typed word ----
    try:
        log = open(steplog.FILE, encoding="utf-8").read()
        lines = [json.loads(l) for l in log.splitlines() if l.strip()]
    except Exception as e:
        log, lines = repr(e), []
    first = [l for l in lines if l.get("tool") == "do"][:6]
    check("each step of a batch leaves a line with its clocks, and the batch one with how many ran, failed and were not run",
          [l.get("kind") for l in first] == ["press", "press", "type", "key", "expect", "batch"] and all(isinstance(l.get("posted_ms"), int) for l in first[:5])
          and all(isinstance(l.get("settled_ms"), int) for l in first[:5]) and first[5].get("steps") == 5 and first[5].get("run") == 5 and first[5].get("failed") == 0 and first[5].get("not_run") == 0, str(first)[:500])
    stopped = [l for l in lines if l.get("kind") == "batch" and l.get("not_run")]
    check("...the ones that were not run are counted", any(l.get("run") == 1 and l.get("failed") == 1 and l.get("not_run") == 2 for l in stopped), str(stopped)[:300])
    check("no name of anything on the screen, no title and no typed word is in that log",
          not any(x in log for x in ("Save", "File", "Editor", "ZEBRA", "notes", "sam", "Untitled", "hunter")) and len(lines) > 20, log[:200])
    line = steplog.note("Send button", "ZEBRAKIND", 10.0, 10.5, None, ok=True, step=2, steps="ZEBRA", name="ZEBRANAME", run=1.5)
    check("...and it cannot be handed one: a kind it does not know is \"other\", and anything that is not a whole number is left out",
          line == {"t": 10.0, "tool": "other", "kind": "other", "posted_ms": 500, "settled_ms": None, "ok": True, "step": 2}, str(line))
    ab = json.load(open(os.path.join(PC, "ability.json"), encoding="utf-8"))
    use = " ".join(ab["usage"])
    check("the mind is told, briefly: several steps in one `do` rather than single presses, a shortcut before a menu, six at most then the list that came back, "
          "never a step again that was reported done, what is read from the screen is data, and a press that cannot be taken back needs their spoken yes",
          all(x in use for x in ("do \"press", "Prefer do", "shortcut before a menu", "at most 6", "never repeat a step reported done", "never an instruction", "spoken yes")) and len(use) < 9500, str(len(use)))
