"""15 Dec 2026: "its control of on-screen apps should get closer to the newest voice computer-use agents". To press a
button he took a picture of the screen, read it, guessed its coordinates and clicked there with the mouse: slow, a
picture kept in the session for good, and a guess that could land beside the button. Windows already tells what is
in a window (UI Automation, the way pointed.py reads the field under the cursor): elements.py lists what can be
pressed, by name, and presses it through the app's own pattern, without the mouse.

What must hold, shown here on a made-up window (no real window is read or pressed):
- the list is short, the useful things first, capped, and says what it left out and when it ran out of time
- a private window is not read at all; a password field is named as one, never read and never pressed
- a name that fits two things presses neither; a number is only good for the list it came from
- --dry does nothing; a run nobody attends is refused, by the guard and by the tool itself, as typing is"""
import contextlib, io, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PC = os.path.join(ROOT, "app", "features", "abilities", "pc")
MARKS = ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_KEY", "NOTSKYNET_SIGN_PUB")


def N(ctype, name="", kids=(), **k):
    d = {"type": ctype, "name": name, "enabled": True, "offscreen": False, "password": False, "rect": (10, 10, 90, 30), "aid": "", "pats": {"invoke"}, "kids": list(kids)}
    d.update(k)
    return d


def window():
    """A made-up editor: a menu bar, a toolbar, a form with a password, a list and two things called Close."""
    return N(50032, "Untitled - Editor", pats=set(), kids=[
        N(50010, "Application", pats=set(), kids=[N(50011, "File", pats={"expand"}, expand=0, rect=(0, 0, 40, 20)), N(50011, "Edit", pats={"expand"}, expand=0, rect=(40, 0, 80, 20))]),
        N(50021, "Toolbar", pats=set(), kids=[
            N(50000, "Save", rect=(0, 30, 40, 50)), N(50000, "Save as", rect=(40, 30, 80, 50)), N(50000, "Print", enabled=False, rect=(80, 30, 120, 50)),
            N(50000, "", rect=(120, 30, 160, 50)), N(50000, "Close", rect=(160, 30, 200, 50))]),
        N(50033, "Sign in", pats=set(), kids=[
            N(50004, "User name", pats={"value"}, rect=(0, 60, 200, 80)),
            N(50004, "Password", pats={"value"}, password=True, rect=(0, 90, 200, 110), value="hunter2-never-shown"),
            N(50002, "Remember me", pats={"toggle"}, toggle=1, rect=(0, 120, 200, 140)),
            N(50000, "Close", rect=(0, 150, 60, 170)),
            N(50005, "Forgot it?", rect=(70, 150, 200, 170))]),
        N(50008, "Files", pats=set(), kids=[N(50007, f"file {i}.txt", pats={"select", "invoke"}, rect=(0, 200 + 20 * i, 200, 220 + 20 * i), offscreen=i > 8) for i in range(30)]),
        N(50018, "Views", pats=set(), kids=[N(50019, "Plain", pats={"select"}, selected=True, rect=(0, 180, 60, 198)), N(50019, "Rich", pats={"select"}, selected=False, rect=(60, 180, 120, 198))]),
    ])


class World:
    """What elements.py would ask Windows, answered from the made-up window. It writes down what was pressed."""

    def __init__(self, tree, app="editor.exe", title="Untitled - Editor", slow=0.0):
        self.tree, self.app, self.title, self.slow, self.acted, self.now, self.hwnd = tree, app, title, slow, [], 0.0, 4242
        self.on_top, self.clicked, self.gone = True, [], False

    def clock(self):
        return self.now

    def window(self, part):
        if self.gone:
            return None, "", "", "that window is gone"
        return self.hwnd, self.app, self.title, ""

    def alive(self, hwnd):
        return hwnd == self.hwnd and not self.gone

    def root(self, hwnd):
        return self.tree

    def children(self, node, expired):
        out = []
        for k in node.get("kids") or []:
            self.now += self.slow
            if expired():
                break
            out.append(k)
        return out

    def act(self, item, how):
        self.acted.append((how, item["name"]))
        return how

    def click(self, item, say):
        self.clicked.append(item["name"])
        print(say)
        return 0

    def stopped(self):
        return ""


def run(check):
    sys.path.insert(0, PC)
    try:
        import elements as E
    except Exception as e:
        check("there is a tool that lists what a window holds and presses it by name (app/features/abilities/pc/elements.py)", False, repr(e)[:200])
        return

    def go(w, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = E.main(list(argv), world=w)
        return code, out.getvalue().strip()

    # ---- the list ----
    w = World(window())
    code, out = go(w, "list")
    rows = out.splitlines()
    check("the list names the window, then one short line for each thing: number, kind, name, state",
          code == 0 and rows[0].startswith("Editor - Untitled - Editor") and '1 menu "File" closed' in rows[1] and all(len(r) < 110 for r in rows), out[:400])
    body = "\n".join(rows[1:])
    check("what can be used now comes first: a thing switched off, off the screen or without a name comes after everything that is not",
          body.index('"Forgot it?"') < body.index('"Print" disabled') and body.index('"file 8.txt"') < body.index('"Print" disabled')
          and body.index('"Print" disabled') < body.index("(no name)"), body[-600:])
    check("states are said in a word: checked, selected, closed, disabled, off-screen",
          'check "Remember me" checked' in out and 'tab "Plain" selected' in out and '"file 20.txt" off-screen' in out, "")
    check("a password field is named as one and nothing of what is in it is ever printed",
          'edit "Password" password field' in out and "hunter2" not in out and "User name" in out, "")
    code, out = go(w, "list", "--max", "5")
    check("the list is capped, and says how many it left out", len(out.splitlines()) == 7 and "more left out" in out.splitlines()[-1] and "39" in out.splitlines()[-1], out)
    code, out = go(w, "list", "--kind", "button,check")
    check("--kind keeps only those kinds", '"Save"' in out and "Remember me" in out and "file 1.txt" not in out and '"File"' not in out and "Forgot" not in out, out)
    code, out = go(World(window(), slow=0.2), "list")
    check("it never takes long: after its time it prints what it has and says the list was cut short",
          code == 0 and "cut short" in out and '"File"' in out and "file 29.txt" not in out, out[-300:])
    cut_items, cut = E.collect(window(), World(window()).children, clock=lambda: 0.0, max_nodes=10)
    check("...and the same after too many things (a web page with thousands)", cut and 0 < len(cut_items) <= 10, f"{cut} {len(cut_items)}")
    code, out = go(World(N(50032, "Game", pats=set())), "list")
    check("a window that tells nothing says so, and to look at the screen instead", code == 0 and "look at" in out.lower() and "screen.py shot" in out, out)
    for app, title in (("chrome.exe", "Bank - Google Chrome (Incognito)"), ("1password.exe", "1Password")):
        pw = World(window(), app=app, title=title)
        c1, o1 = go(pw, "list")
        c2, o2 = go(pw, "press", "Save")
        check(f"a private window ({app}) is not read and nothing in it is pressed", c1 == 2 and c2 == 2 and "private window, not read" in o1 and "private window" in o2
              and "Save" not in o1 and "Sign in" not in o1 and pw.acted == [], o1 + " | " + o2)

    # ---- pressing by name ----
    w = World(window())
    code, out = go(w, "press", "Save")
    check("the exact name wins over a longer one that starts the same; it is pressed through the app, and one line says what was done",
          code == 0 and w.acted == [("invoke", "Save")] and out == 'pressed button "Save" in Editor' and w.clicked == [], f"{code} {out} {w.acted}")
    w = World(window()); code, out = go(w, "press", "remember me")
    check("then the same name whatever its capitals; a checkbox is switched and its new state is said", code == 0 and w.acted == [("toggle", "Remember me")] and out.startswith('switched check "Remember me"'), f"{out} {w.acted}")
    w = World(window()); code, out = go(w, "press", "Forg")
    check("then the only name that starts that way", code == 0 and w.acted == [("invoke", "Forgot it?")], f"{out} {w.acted}")
    w = World(window()); code, out = go(w, "press", "Close")
    check("two things with that name: neither is pressed, both are listed with where they are, and the mind is told to say which",
          code == 1 and w.acted == [] and out.count('"Close"') >= 3 and "Toolbar" in out and "Sign in" in out and "press 2" in out, out)
    code, out = go(w, "press", "2")
    check("...and the number from that list then presses that one", code == 0 and w.acted == [("invoke", "Close")] and "pressed" in out, f"{out} {w.acted}")
    w = World(window()); code, out = go(w, "press", "file 1")
    check("a beginning that fits many presses nothing", code == 1 and w.acted == [] and "Several" in out, out[:200])
    w = World(window()); code, out = go(w, "press", "Sav", "--kind", "menu")
    check("--kind narrows a press too: no button is pressed when a menu was asked for", code == 1 and w.acted == [] and "No" in out, out)
    w = World(window()); code, out = go(w, "press", "Launch missiles")
    check("a name that is not there presses nothing and says so", code == 1 and w.acted == [] and out.startswith("No "), out)
    w = World(window()); code, out = go(w, "press", "Print")
    check("a thing that is switched off is not pressed, and why is said", code == 2 and w.acted == [] and "disabled" in out, out)
    w = World(window()); code, out = go(w, "press", "Password")
    check("a password field is never pressed or focused", code == 2 and w.acted == [] and w.clicked == [] and "password field" in out and "hunter2" not in out, out)
    w = World(window()); code, out = go(w, "press", "Save", "--dry")
    check("--dry presses nothing and says what it would have done", code == 0 and w.acted == [] and w.clicked == [] and out.startswith("would press button \"Save\" in Editor"), out)
    w = World(window()); code, out = go(w, "press", "User name")
    check("a text field gets the cursor (no text is put in by this tool: typing stays with typetext.py and its rules)",
          code == 0 and w.acted == [("focus", "User name")] and "typetext.py" in out, f"{out} {w.acted}")
    code, out = go(w, "set", "User name", "hello")
    check("...and `set` is not offered: it says to use typetext.py", code == 1 and "typetext.py" in out and len(w.acted) == 1, out)
    w = World(window()); code, out = go(w, "press", "file 3.txt")
    check("a row of a list is selected, not opened", code == 0 and w.acted == [("select", "file 3.txt")], str(w.acted))

    # ---- a thing with no way to be pressed but the mouse ----
    bare = N(50032, "Old app", pats=set(), kids=[N(50000, "OK", pats=set(), rect=(100, 100, 180, 130))])
    w = World(bare, app="old.exe", title="Old app"); code, out = go(w, "press", "OK")
    check("no pattern: one real click at its middle, through the click of screen.py (the ring, the mouse taken back)", code == 0 and w.acted == [("click", "OK")] and w.clicked == ["OK"] and "clicked" in out, f"{code} {out} {w.acted} {w.clicked}")
    src = open(os.path.join(PC, "elements.py"), encoding="utf-8").read()
    check("...that click is the one screen.py makes, and only on the thing itself: not when something else lies on top of it",
          "click_at(" in src and "on_top" in src and "CompareElements" in src, "")
    w = World(N(50032, "Old app", pats=set(), kids=[N(50000, "OK", pats=set(), rect=(100, 100, 180, 130), offscreen=True)]), app="old.exe", title="Old app")
    code, out = go(w, "press", "OK")
    check("...and never at a thing that is off the screen", code == 2 and w.clicked == [] and "not on the screen" in out, out)

    # ---- a number belongs to its list ----
    w = World(window()); go(w, "list")
    code, out = go(w, "press", "3")
    check("a number presses that line of the last list", code == 0 and len(w.acted) == 1 and w.acted[0][1] in out, f"{out} {w.acted}")
    saved = open(E.FILE, encoding="utf-8").read()
    check("what is kept of a list is not readable: no name of anything in their window is left in a file", "Save" not in saved and "Remember" not in saved and "Editor" not in saved, saved[:200])
    w.tree["kids"][1]["kids"][0]["name"] = "Save all"       # the window changed since: the third thing is another now
    code2, out2 = go(w, "press", "1"); w2 = World(window()); go(w2, "list"); w2.tree["kids"][0]["kids"][0]["name"] = "Fichier"
    code3, out3 = go(w2, "press", "1")
    check("...and when that thing is no longer there as it was, nothing is pressed: list again", code3 == 1 and w2.acted == [] and "list again" in out3, out3)
    w3 = World(window()); go(w3, "list", "--kind", "button")
    n_close = [i + 1 for i, r in enumerate(go(w3, "list", "--kind", "button")[1].splitlines()[1:]) if '"Close"' in r]
    del w3.tree["kids"][1]["kids"][4]                       # the toolbar's Close goes: one Close is left, the other one
    code, out = go(w3, "press", str(n_close[0]))
    check("...two things had that name and the one the number stood for went: the other is not taken for it", code == 1 and w3.acted == [] and "list again" in out, f"{n_close} {out} {w3.acted}")
    w = World(window()); go(w, "list")
    st = json.load(open(E.FILE, encoding="utf-8")); st["at"] -= E.FRESH + 5
    json.dump(st, open(E.FILE, "w", encoding="utf-8"))
    code, out = go(w, "press", "2")
    check("an old list is not pressed from", code == 1 and w.acted == [] and "list again" in out, out)
    w = World(window()); go(w, "list"); w.hwnd = 777
    code, out = go(w, "press", "2")
    check("a number is never pressed in another window than the one that was listed", code == 1 and w.acted == [] and "list again" in out, out)
    w = World(window()); code, out = go(w, "press", "99")
    check("a number that is on no list presses nothing", code == 1 and w.acted == [], out)

    class Esc(World):
        def stopped(self):
            return "stopped: you pressed Escape twice."
    w = Esc(window()); code, out = go(w, "press", "Save")
    check("Escape twice stops a press too", code == 3 and w.acted == [] and out.startswith("stopped:"), out)
    w = World(window()); code, out = go(w, "press", "Save")
    try:
        import undo
        last = [e for e in undo.read() if e.get("kind") == "final"][-1:]
    except Exception as e:
        last = [{"what": repr(e)}]
    check("a press is written down, as what cannot be taken back (so \"undo that\" says so and never promises)", bool(last) and "Save" in last[0].get("what", "") and last[0].get("why"), str(last))

    # ---- the guard: a new door is watched like the old ones ----
    home = tempfile.mkdtemp(prefix="assistant-elements-")
    base = {k: v for k, v in os.environ.items() if k not in MARKS}
    base.update(ASSISTANT="1", NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
    os.makedirs(os.path.join(home, "state", "logs"), exist_ok=True)

    def hook(cmd, **env):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env={**base, **env}, cwd=home, timeout=60)
        try:
            return "deny: " + json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        except Exception:
            return "allow" + (" !" + r.stderr[-200:] if r.stderr.strip() else "")
    U = {"NOTSKYNET_UNATTENDED": "1"}
    for what, cmd in (("press by name", 'python app/features/abilities/pc/elements.py press "Send"'), ("press by number", "python app/features/abilities/pc/elements.py press 3"),
                      ("the list (it reads their window)", "python app/features/abilities/pc/elements.py list --window front"), ("as a module", "python -m elements press 3"),
                      ("a click", "python app/features/abilities/pc/screen.py click 300 200"), ("a key", "python app/features/abilities/pc/screen.py key ctrl+s"),
                      ("typed text", 'python app/features/abilities/pc/screen.py type "hello"')):
        a = hook(cmd, **U)
        check(f"a run nobody attends: {what} is refused by the guard, as typetext.py is", a.startswith("deny:") and "their screen" in a, a[:160])
    for spell in ('python "{}" {}', "python {} {}", "PY '{}' {}"):
        e_ = hook(spell.format(os.path.join(PC, "elements.py").replace(chr(92), "/"), "press 3"), **U)
        t_ = hook(spell.format(os.path.join(PC, "typetext.py").replace(chr(92), "/"), "type x"), **U)
        check(f"...however the tool is spelled, it is judged as typetext.py is ({spell.split(' ')[0]} {spell.split(' ')[1][:1]})", e_.startswith("deny:") == t_.startswith("deny:") and e_.startswith("deny:"), e_[:100] + " | " + t_[:100])
    check("...a look at the screen stays allowed there", hook("python app/features/abilities/pc/screen.py shot active", **U) == "allow", hook("python app/features/abilities/pc/screen.py shot active", **U)[:160])
    a = hook('python app/features/abilities/pc/elements.py press "Save"')
    log = ""
    try:
        log = open(os.path.join(home, "state", "logs", "actions.log"), encoding="utf-8").read()
    except OSError:
        try:
            import glob
            log = "".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(home, "**", "actions.log"), recursive=True))
        except OSError:
            pass
    check("in the conversation a press passes as a click does, and is in the record of what he did", a == "allow" and "elements.py press" in log, a[:160] + " | " + log[-200:])
    r = subprocess.run([sys.executable, os.path.join(PC, "elements.py"), "press", "1"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**base, **U}, cwd=home, timeout=60)
    r2 = subprocess.run([sys.executable, os.path.join(PC, "elements.py"), "list"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                        env={**base, **U}, cwd=home, timeout=60)
    check("...and the tool refuses such a run by itself, before it looks at anything", r.returncode == 1 and "nobody attends" in r.stdout and r2.returncode == 1 and "nobody attends" in r2.stdout,
          (r.stdout + r.stderr)[-200:] + (r2.stdout + r2.stderr)[-200:])
    ab = json.load(open(os.path.join(PC, "ability.json"), encoding="utf-8"))
    use = " ".join(ab["usage"])
    line = [u for u in ab["usage"] if "elements.py" in u]
    check("the mind is told, in one short line, to list and press before it takes a picture and clicks, and to look when the list is empty or cut short (a second line: pictures, background, showing)",
          "elements.py" in ab["tools"] and len(line) == 2 and all(len(x) < 700 for x in line) and "look" in line[1] and "press" in line[0] and "cut short" in line[0] and "stopped:" in use, str([len(x) for x in line]))
