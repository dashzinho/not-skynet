"""25 Dec 2026: VS Code's commands typed into whatever had the cursor, ran the palette's top row unseen, could close the window
and asked about things that are put back in one step. Git is tried on real repositories made here, the keys on a window of
paper: VS Code is not opened."""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AB = os.path.join(ROOT, "app", "features", "abilities")


def with_git(check, home, env):
    """what git can put back is done at once, on a real repository; what it cannot, or what runs a program of the repository's, asks"""
    base, tool = os.path.join(home, "beds"), os.path.join(AB, "vscode", "vscode.py")
    repo, other = os.path.join(base, "mine"), os.path.join(base, "robins")
    os.makedirs(base)
    git = lambda at, *a: subprocess.run(["git", "-C", at, "-c", "user.name=x", "-c", "user.email=x@example.com", "-c", "core.autocrlf=false", *a], capture_output=True, text=True, check=True).stdout

    def put(at, name, text):
        with open(os.path.join(at, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def do(*a):
        r = subprocess.run([sys.executable, tool, *a, "--repo", repo], capture_output=True, text=True, encoding="utf-8", timeout=60, env=dict(env, NOTSKYNET_APP_TEST="1"))
        d = json.loads(r.stdout)
        return d.get("result") or d
    git(base, "init", "-q", "--bare", "-b", "main", "shed.git"); git(base, "clone", "-q", "shed.git", "mine")
    put(repo, "plan.py", "bed = 'Tulip'\n"); put(repo, ".env", "KEY=tulip\n"); put(repo, ".gitignore", "notes.txt\n")
    git(repo, "add", "."); git(repo, "commit", "-qm", "One"); git(repo, "push", "-q", "origin", "main"); git(base, "clone", "-q", "shed.git", "robins")
    found = do("search", "tulip")
    check("vscode: where a text is in the project comes back as file and line, and a file with keys in it is not read out",
          found.get("hits") == [{"file": "plan.py", "line": 1, "text": "bed = 'Tulip'"}] or "ripgrep was not found" in str(found), str(found))
    new, back = do("git-new-branch", "early", "spring"), do("git-switch", "main")
    put(repo, "plan.py", "bed = 'Rose'\n")
    staged, dirty = do("git-stage", "plan.py"), do("git-switch", "early-spring")
    put(repo, "plan.py", "bed = 'Iris'\n")
    again = do("git-stage", "plan.py")
    git(repo, "add", "plan.py")
    out = do("git-unstage", "plan.py")
    check("vscode: a new branch, staging and unstaging, and switching with nothing changed need no question",
          new["branch"] == "early-spring" and back["branch"].startswith("main") and staged["files"] == out["files"] == [{"status": "M", "file": "plan.py"}] and "bed = 'Iris'" in open(os.path.join(repo, "plan.py")).read(), str([new, back, staged, out]))
    check("vscode: with changes not committed, or a staged version that would be lost, it asks", "not committed" in dirty.get("ask", "") and "replaced" in again.get("ask", ""), str([dirty, again]))
    git(repo, "checkout", "-q", "plan.py")
    git(repo, "switch", "-q", "early-spring"); git(repo, "rm", "-q", "--cached", ".gitignore"); put(repo, "notes.txt", "theirs\n"); git(repo, "add", "-f", "notes.txt"); git(repo, "commit", "-qm", "Notes")
    git(repo, "switch", "-qf", "main"); put(repo, ".gitignore", "notes.txt\n"); put(repo, "notes.txt", "mine\n")
    over = do("git-switch", "early-spring")
    check("vscode: a branch with a file git ignores here never writes over theirs", "error" in over and open(os.path.join(repo, "notes.txt")).read() == "mine\n", str(over))
    os.remove(os.path.join(repo, "notes.txt"))
    put(os.path.join(repo, ".git", "hooks"), "post-checkout", "#!/bin/sh\ntrue\n")
    hook = do("git-switch", "early-spring"), do("git-new-branch", "late")
    os.remove(os.path.join(repo, ".git", "hooks", "post-checkout"))
    git(repo, "config", "filter.x.clean", "cat"); put(repo, "seed.py", "x\n")
    hook += (do("git-stage", "seed.py"),)
    git(repo, "config", "--unset", "filter.x.clean"); os.remove(os.path.join(repo, "seed.py"))
    check("vscode: a repository that runs a program of its own on it is asked about", all("a program of its own" in x.get("ask", "") for x in hook), str(hook))
    # the pull itself (no question in a repository without programs of its own): a new commit comes in; a branch that went its own way is left as it is
    put(other, "bulbs.py", "n = 3\n"); git(other, "add", "."); git(other, "commit", "-qm", "Bulbs"); git(other, "push", "-q")
    pull = """import importlib.util, json, sys
import appkit as K
s = importlib.util.spec_from_file_location("tool", sys.argv[1]); t = importlib.util.module_from_spec(s); s.loader.exec_module(t)
def never(*a, **k): raise AssertionError("a pull asked")
t.gate.take = t.gate.prepare = never
try:
    print(json.dumps(t.cli.cmds["git-pull"]["fn"](t.cli.parser().parse_args(["git-pull", "--repo", sys.argv[2], "--confirm", "stale"]))))
except K.AppError as e:
    print(json.dumps({"error": str(e)}))"""
    go = lambda: json.loads(subprocess.run([sys.executable, "-c", pull, tool, repo], capture_output=True, text=True, encoding="utf-8", timeout=60, env=env).stdout)
    came = go()
    put(other, "bulbs.py", "n = 4\n"); git(other, "commit", "-qam", "Four"); git(other, "push", "-q")
    put(repo, "plan.py", "bed = 'Fern'\n"); git(repo, "commit", "-qam", "Fern"); head = git(repo, "rev-parse", "HEAD")
    apart = go()
    check("vscode: a pull says what came in, and a branch that went its own way is not touched",
          came.get("new_commits") == 1 and came["commits"][0]["subject"] == "Bulbs" and came["files"] == ["bulbs.py"] and "moves it back" in came.get("undo", "") and "nothing changed here" in apart.get("error", "") and git(repo, "rev-parse", "HEAD") == head, str([came, apart]))


# a VS Code of paper: a file, a terminal and a palette; keys go where the cursor is, as in the real one
PAPER = r"""
import importlib.util, json, sys, time
import appkit as K
time.sleep = lambda s: None
s = importlib.util.spec_from_file_location("tool", sys.argv[1]); t = importlib.util.module_from_spec(s); s.loader.exec_module(t)
KNOWN = ["Terminal: Focus Next Terminal", "View: Focus Active Editor Group", "Terminal: Create New Terminal", "Format Document", "View: Zoom In", "Git: Push", "Change Language Mode", "Terminal: Focus Terminal", "View: Toggle Terminal", "Toggle Line Comment", "Go to Line"]
CLS = {"file": ("notes.md", "inputarea monaco-mouse-cursor-text", 50004, "editor-instance"), "terminal": ("Terminal 1", "xterm-helper-textarea", 50004), "palette": ("Type the name of a command", "input", 50004), "find": ("Find", "input", 50004), "list": ("Select", "input", 50004, "quick-input-widget")}
def case(argv, at="file", dirty=False, tab=True, blind=False, stuck=False, yes=None, behind=False, prompt="PS C:\\\\garden> ", typed="", alone=True, names=(), opts=None, title="notes.md", line=5):
    w = {"at": at, "dirty": dirty, "text": "", "file": "", "ran": [], "row": 0, "keys": [], "name": title, "line": line, "opts": opts}
    t.S.update(h=1, was=None, small=False, blind=False); back = []
    t._front = lambda: None
    t._title = lambda: ("\u25cf " if w["dirty"] else "") + (w["name"] + " - garden" if tab else "garden") + " - Visual Studio Code"
    t._names = lambda: {"garden"}
    t._folder = lambda: None
    t._focused = lambda: None if blind else dict(zip(("name", "cls", "type", "up"), CLS[w["at"]] + ("",)))
    t._named = lambda *types: [(n.replace("LINE", str(w["line"])), bool(on), "") for k, n, *on in names if k in types] or None
    t._find_options = lambda: w["opts"] and dict(w["opts"])
    rows = lambda: [k + ", configured" for k in ("Plain Text", "Python") if w["text"].lower() in k.lower()] if w["at"] == "list" else [k + ", Ctrl+X, recently used" for k in KNOWN if all(x in k.lower() for x in w["text"].lower().split())] or ["Git: Push, near"]
    t._rows = lambda: (rows(), w["row"]) if w["at"] in ("palette", "list") and not blind else ([], 0)
    def press(k):
        w["keys"].append(k)
        if k == "{F1}" and not stuck: w["at"], w["text"], w["row"] = "palette", "", 0
        elif k in ("^f", "^h") and not stuck: w["at"] = "find"
        elif k == "^g": w["at"], w["text"] = "find", ""
        elif k in ("%r", "%w", "%l"): w["opts"][{"%r": "Use Regular Expression", "%w": "Match Whole Word", "%l": "Find in Selection"}[k]] ^= opts != "stuck"
        elif k == "^{F4}" and behind: w["name"], w["dirty"] = "plan.md", True
        elif k.startswith("{DOWN "): w["row"] += int(k[6:-1])
        elif k == "{ESC}": w["at"] = at
        elif k == "^z": w["dirty"] = False
        elif k == "{ENTER}" and w["at"] == "palette":
            c = rows()[w["row"]].split(",")[0]; w["ran"].append(c)
            w["at"], w["text"], w["row"] = "terminal" if "Terminal" in c else "list" if "Language" in c else "file", "", 0
            w["dirty"] |= c in ("Format Document", "Toggle Line Comment")
        elif k == "{ENTER}" and w["at"] == "list": w["ran"].append("picked " + rows()[w["row"]].split(",")[0]); w["at"] = "file"
        elif k == "^%{ENTER}": w["dirty"] = True
        elif k == "{ENTER}":
            w["ran"].append(w["at"] + ": " + w["text"])
            if w["text"].isdigit(): w["line"], w["at"] = min(int(w["text"]), 90), "file"
        elif k[0] in "^{%+" and not k.startswith("^a"): pass
        elif w["at"] == "file": w["file"] += k; w["dirty"] = True
        else: w["text"] = k.replace("^a", "")
    t._press = press
    t._shells = lambda: {7: True, **({8: alone} if "Terminal: Create New Terminal" in w["ran"] else {})}       # (7: a terminal of theirs)
    line_ = lambda: prompt + typed + (w["text"] if w["at"] == "terminal" else "")
    t._console = lambda pid: {"row": line_(), "upto": "PowerShell 7   " + line_(), "after": ""} if pid == 8 and prompt else None
    t.gate.take = lambda pid, do=None: {"do": do, "title": t._title().lstrip("\u25cf "), "path": next((n for k, n, *on in names if on), ""), **yes}
    t.gate.prepare = lambda what, ask, command="": {"prepared": "x", "what": what, "ask": ask}
    t.gate.done = lambda x: back.append("done")
    t.gate.give_back = lambda: bool(yes) and not back.append("given back")
    try:
        r = t.cli.cmds[argv[0]]["fn"](t.cli.parser().parse_args(argv))
    except K.AppError as e:
        r = {"error": str(e)}
    return {"r": r, "yes": back, **w}
print(json.dumps([case(**c) for c in json.loads(sys.argv[2])]))
"""


def with_keys(check, home, env):
    drive = lambda *cases: json.loads(subprocess.run([sys.executable, "-c", PAPER, os.path.join(AB, "vscode", "vscode.py"), json.dumps(cases)], capture_output=True, text=True, encoding="utf-8", timeout=60, env=env).stdout or "[]")
    term = dict(argv=["terminal-run", "--confirm", "x"], yes={"command": "make tea"})
    o = drive(dict(term, dirty=True), dict(term, dirty=True, stuck=True), dict(term, dirty=True, blind=True), dict(argv=["find", "rose"], dirty=True, stuck=True),
            dict(argv=["find", "rose"], blind=True, stuck=True), dict(argv=["close"], tab=False), dict(argv=["close"]), dict(argv=["palette", "View: Toggle Nothing"]),
            dict(argv=["palette", "View: Zoom In"]), dict(argv=["format"]), dict(argv=["undo", "--times", "2"], at="terminal"),
            dict(argv=["palette", "View: Toggle Nothing"], blind=True), dict(argv=["palette", "--confirm", "x"], yes={"palette": "Git: Sync"}), dict(argv=["close"], behind=True),
            dict(term, prompt=""), dict(term, prompt="Password: "), dict(term, alone=False), dict(term, typed="del "))
    if len(o) != 18:
        return check("vscode: the keys on a window of paper", False, str(o))
    ran, stuck, blind, find, stray, none, close, wrong, right, fmt, undo, unread, gone, behind, *shut = o
    check("vscode: a command for the terminal goes to a new terminal, also with an unsaved file showing", ran["ran"] == ["Terminal: Create New Terminal", "terminal: make tea"] and ran["file"] == "" and ran["yes"] == ["done"], str(ran))
    check("vscode: with no prompt to be seen in the new terminal, a question or another program in it, or other words before the command, nothing is run and the yes stays good",
          all(x["ran"] == ["Terminal: Create New Terminal"] and "nothing run" in x["r"].get("error", "") and x["yes"] == ["given back"] for x in shut) and not any("make tea" in k for x in shut[:3] for k in x["keys"]), str(shut)[:900])
    check("vscode: nothing is typed into an unsaved file: where the box did not get the cursor or cannot be seen it stops, and a yes stays good",
          all(x["file"] == "" and "nothing typed" in x["r"].get("error", "") for x in (stuck, blind, find)) and stuck["yes"] == blind["yes"] == ["given back"], str([stuck, blind, find])[:900])
    check("vscode: what still lands in a clean file is taken out again", "undone" in stray["r"].get("error", "") and not stray["dirty"], str(stray))
    check("vscode: with no tab open nothing is closed, and a tab is closed with the key that never closes the window", none["keys"] == [] and "error" in none["r"] and close["keys"] == ["^{F4}"], str([none, close]))
    check("vscode: closing a tab with unsaved work of theirs behind it undoes none of that work", behind["keys"] == ["^{F4}"] and behind["r"].get("closed") and behind["dirty"], str(behind))
    check("vscode: a palette command runs only on its own row, and says so; one it does not have runs nothing",
          right["ran"] == ["View: Zoom In"] and right["r"]["checked"] and all(x["ran"] == [] and "error" in x["r"] for x in (wrong, unread, gone)) and gone["yes"] == ["given back"], str([right, wrong, unread, gone])[:900])
    check("vscode: a file is formatted and stays so, unsaved; an undo goes to the file, not to the terminal",
          fmt["ran"][-1] == "Format Document" and fmt["dirty"] and fmt["r"]["changed"] and undo["ran"] == ["View: Focus Active Editor Group"] and undo["at"] == "file" and undo["keys"][-2:] == ["^z", "^z"], str([fmt, undo])[:900])

    ln, bar = [50000, "Ln LINE, Col 1"], [[50000, x] for x in ("Step Over (F10)", "Stop (Shift+F5)")]
    o = drive(dict(argv=["save"], dirty=True, title="Dear Robin"), dict(argv=["save"], tab=False), dict(argv=["terminal", "show"], at="terminal"), dict(argv=["terminal", "hide"]),
            dict(argv=["sidebar", "sidebar"]), dict(argv=["palette", "Change Language Mode", "--confirm", "x"], yes={"palette": "Change Language Mode"}),
            dict(argv=["palette", "--confirm", "x"], yes={"palette": "Change Language Mode", "pick": "Python"}), dict(argv=["palette", "--confirm", "x"], yes={"palette": "Change Language Mode", "pick": "Cobol"}),
            dict(argv=["replace", "a.c", "b", "--apply"], opts={"Use Regular Expression": True, "Match Whole Word": False, "Match Case": True}), dict(argv=["debug", "breakpoint"], at="terminal", names=[ln]),
            dict(argv=["debug", "step-over"]), dict(argv=["debug", "step-over"], names=[*bar, [50000, "Continue (F5)"], ln]), dict(argv=["debug", "continue"], names=[*bar, [50000, "Pause (F6)"]]),
            dict(argv=["goto-line", "12"], names=[ln]), dict(argv=["goto-line", "200"], names=[ln]), dict(argv=["comment", "12"], names=[ln]), dict(argv=["find", "rose"], names=[[50020, "2 of 7"]]),
            dict(argv=["find", "rose"]), dict(argv=["keys", "f12"]), dict(argv=["preview"], title="plan.py"))
    if len(o) != 20:
        return check("vscode: the new keys on a window of paper", False, str(o))
    letter, empty, show, hide, blindly, opened, picked, unknown, plain, point, start, step, running, there, short, comment, found, unseen, f12, py = o
    r = lambda x: x["r"]
    check("vscode: a new file that is called by its first line and is still unsaved is not told as saved, and nothing showing is no save", r(letter)["unsaved_now"] and "a new file" in r(letter).get("note", "") and "error" in r(empty) and empty["keys"] == [], str([letter, empty])[:900])
    check("vscode: showing the terminal never closes it, hiding what is hidden says so, and a blind toggle says it did not look",
          show["ran"] == ["Terminal: Focus Terminal"] and r(show)["terminal"] == "shown" and hide["ran"] == [] and "already" in r(hide).get("note", "") and r(blindly)["checked"] is False, str([show, hide, blindly])[:900])
    check("vscode: a command that opens a list says nothing is chosen yet; a row is picked only when it is there",
          "waits for a choice" in r(opened).get("note", "") and r(opened)["choices"] == ["Plain Text, configured", "Python, configured"] and picked["ran"][-1] == "picked Python" and picked["yes"] == ["done"]
          and "error" in r(unknown) and unknown["ran"] == ["Change Language Mode"] and unknown["yes"] == ["given back"], str([opened, picked, unknown])[:1200])
    check("vscode: a pattern left on in the find box is turned off before everything is replaced", plain["opts"]["Use Regular Expression"] is False and plain["keys"].index("%r") < plain["keys"].index("^aa.c") and r(plain)["turned_off"] == ["Use Regular Expression"]
          and r(plain).get("only_same_capitals") and r(plain)["replaced"], str(plain)[:900])
    check("vscode: a breakpoint goes to the file, and is not told as seen", point["ran"] == ["View: Focus Active Editor Group"] and point["keys"][-1] == "{F9}" and r(point)["checked"] is False and r(point)["line"] == 5, str(point)[:900])
    check("vscode: a step asks only where it would start the program, and does nothing while it runs", "ask" in r(start) and start["keys"] == [] and step["keys"] == ["{F10}"] and "ask" not in r(step) and "not paused" in r(running).get("error", "") and running["keys"] == [], str([start, step, running])[:900])
    check("vscode: a line is reached or told as not reached, and a comment goes to that line", r(there)["checked"] and not r(short)["checked"] and "line 90" in r(short)["note"] and r(comment)["line"] == 12 and r(comment)["changed"] and comment["ran"][-1] == "Toggle Line Comment", str([there, short, comment])[:900])
    log = os.path.join(home, "state", "logs", "undo.jsonl")
    check("vscode: a comment is noted, so that \"undo that\" does not take back something older instead", os.path.isfile(log) and "the comment in notes.md" in open(log, encoding="utf-8").read(), log)
    check("vscode: what was not seen is told as not seen", r(found) == {"find": "rose", "checked": True, "count": 7, "at": 2} and r(unseen)["checked"] is False and r(f12)["checked"] is False and "error" in r(py) and py["keys"] == [], str([found, unseen, f12, py])[:900])

    here, there = [[50019, "src\\\\notes.md, preview", True], [50019, "notes.md"]], [[50019, "lib\\\\notes.md", True]]
    was, swap = {"title": "notes.md - garden - Visual Studio Code", "path": "src\\\\notes.md"}, ["replace", "--confirm", "x"]
    # (a replace asks nothing since the ask-less rule: `undo` puts it back; a stale --confirm is ignored, and one alone does nothing)
    o = drive(dict(argv=["replace", "a", "b", "--apply"], dirty=True, names=here), dict(argv=["replace", "a", "b", "--apply"], dirty=True), dict(argv=swap, dirty=True, names=there, yes={**was, "file": "notes.md", "find": "a", "with": "b"}),
            dict(argv=["replace", "a", "b", "--apply", "--confirm", "x"], dirty=True, names=here), dict(argv=["palette", "--confirm", "x"], title="other.md", yes={**was, "path": "", "palette": "Git: Push"}),
            dict(argv=["debug", "--confirm", "x"], title="other.md", yes={**was, "path": "", "action": "start"}), dict(argv=["palette", "Git: Push"], names=here))
    if len(o) != 7:
        return check("vscode: a yes is to the file that was showing", False, str(o))
    which, unseen, other, same, far, started, pal = o
    check("vscode: a yes is to the file that was showing, by its whole path: with another one in front nothing is run or started",
          all("something else" in r(x).get("error", "") and x["keys"] == [] for x in (far, started)) and r(pal)["what"].get("path") == "src\\\\notes.md", str(o)[:1500])
    check("vscode: replacing in an unsaved file asks nothing, says how it is put back, and a stale --confirm is ignored",
          all("ask" not in r(x) and "^%{ENTER}" in x["keys"] and "undo" in r(x).get("undo", "") and x["yes"] == [] for x in (which, unseen, same)) and "replace what" in r(other).get("error", "") and other["keys"] == [], str([which, unseen, other, same])[:1500])


LOAD = """import importlib.util, json, os, sys, time
import appkit as K
s = importlib.util.spec_from_file_location("tool", sys.argv[1]); t = importlib.util.module_from_spec(s); s.loader.exec_module(t)
def do(*a):
    try:
        return t.cli.cmds[a[0]]["fn"](t.cli.parser().parse_args(a))
    except K.AppError as e:
        return {"error": str(e), "seen": e.seen}
"""


# a round of commands in one go: "yes" before one gives it the yes to its own question; the recycle bin is a folder here
ROUND = LOAD + """
import contextlib, io, shutil
held = {}
def prepare(what, ask, command=""):
    held["w"] = what
    return {"prepared": "x", **what, "ask": ask}
t.gate.prepare, t.gate.take, t.gate.done = prepare, lambda pid, do=None: held["w"], lambda w: None
t._waits = lambda a, name: bool(a.confirm)                                 # (the question is kept here, not in the gate's file)
K.to_bin = lambda ps: [shutil.move(p, os.path.join(sys.argv[3], os.path.basename(p))) for p in ps]
K.bin_refuses = lambda p: None
t._title = lambda: ""
sys.path.insert(0, os.path.join(K.P.ABILITIES, "pc")) if os.path.isdir(os.path.join(K.P.ABILITIES, "pc")) else None
import undo
out = []
for c in json.loads(sys.argv[2]):
    if c[0] == "write":
        open(c[1], "w", encoding="utf-8", newline="").write(c[2]); continue
    if c[0] == "undo that":
        with contextlib.redirect_stdout(io.StringIO()) as said:
            undo.last(as_json=True)
        out.append(json.loads(said.getvalue().strip().splitlines()[-1])); continue
    yes = c[0] == "yes"
    r = do(*c[yes:])
    if yes and isinstance(r, dict) and "ask" in r:
        r = {"asked": r["ask"], **do(*c[1:], "--confirm", "x")}
    out.append(r)
print(json.dumps(out, default=str))"""


def with_more_git(check, home, env):
    base, tool, bin_ = os.path.join(home, "plots"), os.path.join(AB, "vscode", "vscode.py"), os.path.join(home, "bin")
    repo, other, beds = os.path.join(base, "mine"), os.path.join(base, "robins"), os.path.join(base, "mine", "beds")
    os.makedirs(base); os.makedirs(bin_)
    git = lambda at, *a: subprocess.run(["git", "-C", at, "-c", "user.name=x", "-c", "user.email=x@example.com", "-c", "core.autocrlf=false", *a], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    text = lambda *n: open(os.path.join(repo, *n), encoding="utf-8").read()

    def put(at, name, words):
        os.makedirs(os.path.dirname(os.path.join(at, name)), exist_ok=True)
        with open(os.path.join(at, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(words)

    def do(*cmds, at=repo):
        r = subprocess.run([sys.executable, "-c", ROUND, tool, json.dumps([c if c[0] in ("write", "undo that") else [*c, "--repo", at] for c in cmds]), bin_], capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
        o = json.loads(r.stdout or "[]")
        return o if o else [{"error": r.stderr[-700:]}] * len(cmds)
    git(base, "init", "-q", "--bare", "-b", "main", "shed.git"); git(base, "clone", "-q", "shed.git", "mine")
    for k, v in (("user.name", "Robin"), ("user.email", "robin@example.com"), ("core.autocrlf", "false")):
        git(repo, "config", k, v)
    put(repo, "plan.py", "a = 1\nb = 2\n"); put(repo, "beds/rose.py", "r = 1\n"); put(repo, "README.md", "top\n"); put(repo, "beds/README.md", "beds\n"); put(repo, ".env", "KEY=tulip\n")
    git(repo, "add", "."); git(repo, "commit", "-qm", "One"); git(repo, "push", "-q", "-u", "origin", "main"); git(base, "clone", "-q", "shed.git", "robins")

    # a push: a branch made here has nothing to follow yet
    put(repo, "plan.py", "a = 1\nb = 3\n")
    made, _, _, push, again, nothing = do(["git-new-branch", "early", "spring"], ["git-stage", "plan.py"], ["yes", "git-commit", "Three"], ["yes", "git-push"], ["git-push"], ["git-undo-commit"])
    check("vscode: a new branch is pushed under its own name and followed from then on; with nothing to push it does not ask", "a new branch on origin" in push.get("asked", "") and push.get("checked") and push["to"] == "origin/early-spring"
          and git(repo, "rev-parse", "--abbrev-ref", "@{upstream}").strip() == "origin/early-spring" and "ask" not in again and again.get("pushed", 0) is None, str([made, push, again]))
    check("vscode: a commit that is pushed is not taken back", "pushed already" in nothing.get("error", ""), str(nothing))
    git(repo, "checkout", "-q", "--detach"); loose, = do(["git-push"]); git(repo, "switch", "-q", "main")
    check("vscode: with no branch checked out a push is not even asked about", "error" in loose and "no branch" in loose["error"], str(loose))

    # what changed: new files, names with a space or an accent, a folder inside the repository
    put(repo, "beds/new bed.py", "n = 1\n"); put(repo, "beds/caf\u00e9.py", "c = 1\n")
    state, diff, draft = do(["git-status"], ["git-diff"], ["commit-draft"], at=beds)
    names = ["beds/caf\u00e9.py", "beds/new bed.py"]
    check("vscode: files that are new are part of what changed, each by its own name", sorted(x["file"] for x in state["files"]) == names and sorted(diff.get("new_files", [])) == names and draft.get("draft", 0) is not None and "new files" in draft["stat"], str([state, diff, draft])[:900])
    staged, away, spaced = do(["git-stage", names[0]], ["git-unstage", "caf\u00e9.py"], ["git-stage", "new bed.py"], at=beds)
    st = lambda x: {f["file"]: f["status"] for f in x.get("files", [])}
    check("vscode: a name it gave is taken back by it, also with a folder inside the repository open", st(staged).get(names[0]) == "A" and st(away).get(names[0]) == "??" and st(spaced).get(names[1]) == "A", str([staged, away, spaced])[:900])
    put(repo, "README.md", "top 2\n"); put(repo, "beds/README.md", "beds 2\n")
    two, full, also = do(["git-stage", "README.md"], ["git-stage", os.path.join(beds, "README.md")], ["git-diff"], at=beds)
    check("vscode: a name that two changed files have is asked about, never guessed", "which README.md" in two.get("error", "") and st(full) .get("beds/README.md") == "M" and st(full).get("README.md") == "M" and "staged_too" in also
          and git(repo, "diff", "--cached", "--name-only").split("\n")[0:1] == ["beds/README.md"], str([two, full, also])[:900])

    # putting aside and back, and "undo that"
    before = git(repo, "status", "--porcelain", "-uall")
    aside, kept, back, _, back2 = do(["git-stash", "--untracked"], ["git-stash", "list"], ["undo that"], ["git-stash", "--untracked"], ["git-stash", "pop"])
    check("vscode: changes are put aside and come back as they were, staged or not, also with \"undo that\"", aside.get("checked") and kept["count"] == 1 and back.get("ok") and back2.get("checked") and git(repo, "status", "--porcelain", "-uall") == before and text("README.md") == "top 2\n", str([aside, kept, back, back2, before, git(repo, "status", "--porcelain", "-uall")])[:1200])

    # throwing away
    put(repo, "plan.py", "a = 9\n"); git(repo, "rm", "-q", "--cached", "beds/rose.py"); put(repo, "beds/rose.py", "r = 2\n"); put(repo, "later.py", "x\n")
    asked, = do(["git-discard", "plan.py"])
    late = do(["git-discard", "plan.py"], ["write", os.path.join(repo, "plan.py"), "a = 10\n"], ["git-discard", "plan.py", "--confirm", "x"])[1]
    check("vscode: throwing changes away always asks, and a yes is not to what changed after it", "throw away the changes in plan.py" in asked.get("ask", "") and "changed since" in late.get("error", "") and text("plan.py") == "a = 10\n", str([asked, late]))
    one, = do(["yes", "git-discard", "plan.py"])
    check("vscode: only the file they named goes back, and git keeps a copy of what is thrown away", one.get("checked") and text("plan.py") == "a = 1\nb = 2\n" and text("README.md") == "top 2\n" and git(repo, "show", one["copy"] + ":plan.py") == "a = 10\n", str(one))
    git(repo, "add", "-N", "later.py")                                     # (git cannot keep a copy with a file that is only announced: then nothing is touched)
    whole, = do(["yes", "git-discard", "."])
    same = "only announced to git" in whole.get("error", "") and os.path.isfile(os.path.join(repo, "later.py")) and text("README.md") == "top 2\n"
    git(repo, "reset", "-q", "--", "later.py")
    again, = do(["yes", "git-discard", "."])
    check("vscode: with no copy to go back to nothing is thrown away; new files go to the recycle bin, never for good, and the rest is as last committed", same and again.get("checked") and git(repo, "status", "--porcelain", "-uall") == "" and {"later.py", "new bed.py", "caf\u00e9.py", "rose.py"} <= set(os.listdir(bin_))
          and text("beds", "rose.py") == "r = 1\n" and open(os.path.join(bin_, "rose.py")).read() == "r = 2\n", str([whole, again, os.listdir(bin_)])[:1200])

    # the last commit taken back, and the ways to look at what was done
    git(repo, "mv", "plan.py", "layout.py"); put(repo, "layout.py", "a = 1\nb = 2\nc = 3\n"); put(repo, ".env", "KEY=hidden-rose\n"); git(repo, "commit", "-qam", "Layout | two"); head = git(repo, "rev-parse", "HEAD").strip()
    log, show, blame, held, taken, redo = do(["git-log", "--file", "layout.py"], ["git-show"], ["git-blame", "layout.py", "2", "--to", "3"], ["git-blame", ".env"], ["git-undo-commit"], ["undo that"])
    check("vscode: the commits of one file go back past its old name", [x["subject"] for x in log["commits"]] == ["Layout | two", "One"] and log["commits"][0]["author"] == "x", str(log))
    check("vscode: a commit is shown with its files, those with keys only by name", show["message"] == "Layout | two" and "+c = 3" in show["patch"] and show["not_shown"] == [".env"] and "hidden-rose" not in str([show, held]) and "error" in held, str([show, held])[:900])
    check("vscode: who wrote a line", [(x["line"], x["author"], x["subject"]) for x in blame["lines"]] == [(2, "x", "One"), (3, "x", "Layout | two")], str(blame))
    check("vscode: the last commit is taken back with its changes still staged, and \"undo that\" puts the same one back", taken.get("checked") and taken["taken_back"] == "Layout | two" and {f["file"] for f in taken["files"]} == {"layout.py", ".env"}
          and redo.get("ok") and git(repo, "rev-parse", "HEAD").strip() == head and git(repo, "status", "--porcelain") == "", str([taken, redo])[:900])

    # a branch somebody else made
    git(other, "switch", "-qc", "ponds"); put(other, "pond.py", "p = 1\n"); git(other, "add", "."); git(other, "commit", "-qm", "Pond"); git(other, "push", "-q", "-u", "origin", "ponds")
    unknown, news, over, home_ = do(["git-switch", "ponds"], ["git-fetch"], ["git-switch", "ponds"], ["undo that"])
    check("vscode: a branch that is only on the remote is found after a look there, and switched to", "error" in unknown and news.get("new_branches") == ["origin/ponds"] and over.get("branch", "").startswith("ponds...origin/ponds") and home_.get("ok")
          and git(repo, "branch", "--show-current").strip() == "main", str([unknown, news, over, home_])[:900])
    # (what the tool does in between is a program's, or theirs: an empty commit here stands for it)
    put(repo, "layout.py", "a = 2\n"); git(repo, "add", "."); put(os.path.join(repo, ".git", "hooks"), "pre-commit", "#!/bin/sh\ntrue\n"); cmt = do(["git-commit", "Two"])[0]
    moved = """
t._waits = lambda a, name: True
t.gate.take = lambda pid, do=None: json.loads(os.environ["YES"])
print(json.dumps(do("git-commit", "--confirm", "x")))"""
    yes = {k: cmt.get(k) for k in ("repo", "message", "files", "exactly", "branch", "head")}
    git(repo, "switch", "-q", "-c", "release")
    late = json.loads(subprocess.run([sys.executable, "-c", LOAD + moved, tool], capture_output=True, text=True, encoding="utf-8", timeout=60, env=dict(env, YES=json.dumps(yes))).stdout or "{}")
    check("vscode: a yes to a commit is to the branch it names", "on the branch main in mine" in cmt.get("ask", "") and "no longer main" in late.get("error", "") and git(repo, "rev-parse", "HEAD") == git(repo, "rev-parse", "main"), str([cmt, late])[:900])
    os.remove(os.path.join(repo, ".git", "hooks", "pre-commit"))
    git(repo, "reset", "-q", "--hard"); git(repo, "switch", "-q", "main")

    # a file where a folder was, and the other way round
    put(repo, ".gitignore", "*.log\n"); git(repo, "add", "."); git(repo, "commit", "-qm", "Logs"); shutil.rmtree(beds); put(repo, "beds", "my new work\n")
    a1, a2, a3 = do(["yes", "git-stash"], ["yes", "git-discard", "beds/rose.py"], ["yes", "git-stash", "--untracked"])
    kept = text("beds") == "my new work\n" if os.path.isfile(beds) else False
    git(repo, "clean", "-qfd"); git(repo, "reset", "-q", "--hard"); os.remove(os.path.join(repo, "layout.py")); put(repo, "layout.py/keep.log", "ignored work\n")
    b1, b2 = do(["yes", "git-stash"], ["yes", "git-discard", "layout.py"])
    left = os.path.isfile(os.path.join(repo, "layout.py", "keep.log"))
    shutil.rmtree(os.path.join(repo, "layout.py"), ignore_errors=True); git(repo, "reset", "-q", "--hard")
    check("vscode: a file that stands where git has a folder, or a folder where it has a file, is never lost to a stash or a discard", kept and left and all("would be lost" in x.get("error", "") for x in (a1, a2, a3, b1, b2)), str([kept, left, a1, a2, b1, b2])[:1200])
    # putting back over a file that git ignores by now
    put(repo, "new.log", "one\n"); git(repo, "add", "-f", "new.log"); git(repo, "stash", "push", "-q"); put(repo, "new.log", "two\n")
    over, = do(["yes", "git-stash", "pop"])
    check("vscode: what was put aside is not brought back over a file that is there now", "would write over it" in over.get("error", "") and text("new.log") == "two\n", str(over))
    os.remove(os.path.join(repo, "new.log")); git(repo, "stash", "drop", "-q")

    # in the middle of a merge, a pick, a revert and a rebase
    git(repo, "switch", "-qc", "side"); put(repo, "layout.py", "side\n"); git(repo, "commit", "-qam", "Side"); git(repo, "switch", "-q", "main"); put(repo, "layout.py", "main\n"); git(repo, "commit", "-qam", "Main")
    said = []
    for how in (["merge", "side"], ["cherry-pick", "side"], ["rebase", "side"]):
        subprocess.run(["git", "-C", repo, *how], capture_output=True); put(repo, "layout.py", "both\n"); git(repo, "add", "layout.py")
        said += [(how[0], x.get("error", str(x)), text("layout.py")) for x in do(["yes", "git-stash"], ["yes", "git-discard", "."])]
        git(repo, how[0], "--abort")
    check("vscode: in the middle of a merge, a cherry-pick or a rebase nothing is put aside or thrown away, and it says why", all("is not finished" in e and h in e and now == "both\n" for h, e, now in said), str(said))

    # the way back is a question by now: that is not done
    put(repo, "layout.py", "mine\n")
    do(["git-stash"]); put(repo, "layout.py", "later\n")
    asks, = do(["undo that"])
    check("vscode: \"undo that\" says the question when putting it back needs their yes, never that it is done", asks.get("ok") is False and "Bring back what was put aside" in asks.get("say", "") and "--confirm" in asks.get("next", "") and text("layout.py") == "later\n", str(asks))
    git(repo, "reset", "-q", "--hard"); git(repo, "stash", "clear"); put(repo, "layout.py", "a\n")
    cli = lambda *a: subprocess.run([sys.executable, tool, *a, "--repo", repo], capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
    cli("git-stash"); cli("git-stash", "list"); cli("git-fetch"); looked, = do(["undo that"])
    check("vscode: looking at what is put aside does not stand in the way of \"undo that\"", looked.get("ok") and text("layout.py") == "a\n", str(looked))
    git(repo, "checkout", "-q", "--", "layout.py")

    # odd signs in a file, a program the repository names, and keys in the text
    put(repo, "odd.txt", "a = 1\n\x0cb = 2\rc\n"); put(repo, "conf.py", "API_" + "KEY = 'tulip-one'\nDB_" + "PASS=tulip-two\nn = 1\n"); put(repo, "secrets/bed.txt", "tulip-three\n"); put(repo, ".gitattributes", "*.txt diff=x\n")
    git(repo, "config", "diff.x.textconv", "touch ran-it; cat"); git(repo, "add", "."); git(repo, "commit", "-qm", "Odd"); put(repo, "conf.py", "API_" + "KEY = 'tulip-four'\nDB_" + "PASS=tulip-five\nn = 2\n"); put(repo, "odd.txt", "a = 2\n")
    git(repo, "checkout", "-q", "--", "odd.txt")
    if os.path.exists(os.path.join(repo, "ran-it")):
        os.remove(os.path.join(repo, "ran-it"))
    odd, found, diff, show, held = do(["git-blame", "odd.txt"], ["search", "DB_PASS"], ["git-diff"], ["git-show"], ["git-log"])
    inner, = do(["search", "tulip"], at=os.path.join(repo, "secrets"))
    check("vscode: a file with a form feed or a lone CR is read line by line, and no program of the repository runs for it", odd.get("lines") == 2 and not os.path.exists(os.path.join(repo, "ran-it")), str(odd))
    check("vscode: a key in a file of any name is not read out by search, diff or show, nor a folder of keys by itself", "tulip" not in str([found, diff, show, inner]) and "+n = 2" in diff["patch"] and "+n = 1" in show["patch"] and ("holds keys" in inner.get("error", ""))
          and (found.get("lines") == 1 or "ripgrep was not found" in str(found)), str([found, diff, show, inner])[:1500])
    git(repo, "reset", "-q", "--hard"); git(repo, "remote", "set-url", "origin", "https://robin:tulip-secret@127.0.0.1:9/shed.git")
    gone, = do(["git-fetch"])
    check("vscode: a sign-in in a remote's address is not read out", "error" in gone and "tulip-secret" not in str(gone), str(gone))


def with_unusual_git(check, home, env):
    """what is not the plain case: refused with the reason, or left out and said; and what is promised to be got back is got back"""
    base, tool, bin_ = os.path.join(home, "odd"), os.path.join(AB, "vscode", "vscode.py"), os.path.join(home, "bin2")
    os.makedirs(base); os.makedirs(bin_)
    own = ["-c", "user.name=x", "-c", "user.email=x@example.com", "-c", "core.autocrlf=false", "-c", "protocol.file.allow=always"]
    git = lambda at, *a: subprocess.run(["git", "-C", at, *own, *a], capture_output=True, text=True, encoding="utf-8").stdout

    def put(at, name, words):
        os.makedirs(os.path.dirname(os.path.join(at, name)), exist_ok=True)
        with open(os.path.join(at, name), "w", encoding="utf-8", newline="") as f:
            f.write(words)

    def text(at, name):
        try:
            with open(os.path.join(at, name), encoding="utf-8", newline="") as f:
                return f.read()
        except OSError:
            return None

    def new(name, **files):
        at = os.path.join(base, name); os.makedirs(at); git(at, "init", "-q", "-b", "main")
        for k, v in (("user.name", "Robin"), ("user.email", "robin@example.com"), ("core.autocrlf", "false")):
            git(at, "config", k, v)
        for n, v in files.items():
            put(at, n, v)
        git(at, "add", "-A"); git(at, "commit", "-qm", "One")
        return at

    def do(at, *cmds, extra=""):
        r = subprocess.run([sys.executable, "-c", ROUND.replace("import undo\n", "import undo\n" + extra), tool, json.dumps([c if c[0] in ("write", "undo that") else [*c, "--repo", at] for c in cmds]), bin_], capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
        o = json.loads(r.stdout or "[]")
        return o if o else [{"error": "CRASH " + r.stderr[-700:]}] * len(cmds)
    said = lambda o, words: words in o.get("error", "")
    held = lambda path: f"import ctypes\nk = ctypes.windll.kernel32\nk.CreateFileW.restype = ctypes.c_void_p\nH = k.CreateFileW({path!r}, 0x80000000, 1, None, 3, 0, None)\n"

    # 1 git does not look at it, and would write over it
    r = new("quiet", cfg="1\n", a="1\n"); git(r, "update-index", "--assume-unchanged", "cfg"); put(r, "cfg", "mine\n"); put(r, "a", "2\n")
    one, two = do(r, ["git-stash"], ["yes", "git-discard", "a"])
    check("vscode: a changed file that git was told not to look at is not lost to a stash", said(one, "told not to look at cfg") and two.get("checked") and text(r, "cfg") == "mine\n" and git(r, "stash", "list") == "", str([one, two, text(r, "cfg")]))

    # 2, 9 something is there already
    r = new("back", **{"a": "1\n", "conf": "1\n"}); put(r, "a", "2\n"); put(r, "conf", "put aside\n"); put(r, "n", "new\n"); do(r, ["git-stash", "--untracked"])
    git(r, "rm", "-q", "--cached", "conf"); put(r, ".gitignore", "conf\n"); git(r, "add", ".gitignore"); git(r, "commit", "-qm", "Two"); put(r, "conf", "only here\n")
    one, = do(r, ["yes", "git-stash", "pop"]); os.remove(os.path.join(r, "conf")); put(r, "n", "another\n"); two, = do(r, ["yes", "git-stash", "pop"])
    git(r, "add", "n"); git(r, "commit", "-qm", "Three"); three, = do(r, ["yes", "git-stash", "pop"])
    check("vscode: a file that is there, ignored or new or kept by git since, is never written over by what was put aside, and nothing comes back half", said(one, "conf is there already") and said(two, "n is there already") and said(three, "n is there already")
          and text(r, "n") == "another\n" and text(r, "a") == "1\n" and git(r, "stash", "list"), str([one, two, three, text(r, "a")]))

    # 3 staged here, staged there
    r = new("both", **{"a": "1\n", "b": "1\n", "c": "1\n"}); put(r, "a", "2\n"); git(r, "add", "a"); put(r, "b", "2\n"); do(r, ["git-stash"]); put(r, "c", "staged\n"); git(r, "add", "c"); put(r, "c", "work\n")
    one, = do(r, ["yes", "git-stash", "pop"]); kept = git(r, "show", ":c"), text(r, "c"), text(r, "a"), text(r, "b")
    git(r, "reset", "-q", "--hard"); put(r, "a", "half\n"); git(r, "add", "a"); put(r, "a", "whole\n"); do(r, ["git-stash"]); put(r, "c", "staged\n"); git(r, "add", "c")
    two, = do(r, ["yes", "git-stash", "pop"]); git(r, "reset", "-q", "--hard"); three, = do(r, ["git-stash", "pop"])
    check("vscode: bringing back leaves what is staged now as it is; what was partly staged waits until nothing is", kept == ("staged\n", "work\n", "2\n", "2\n") and "not staged" in one.get("note", "") and said(two, "partly staged") and three.get("checked")
          and git(r, "show", ":a") == "half\n" and text(r, "a") == "whole\n", str([one, kept, two, three]))

    # 4 a folder that is a link to another place
    out = os.path.join(base, "elsewhere"); put(out, "live.txt", "live\n"); r = new("link", b="1\n"); put(r, "b", "2\n")
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(r, "beds"), out], capture_output=True)
    one, two, three = do(r, ["yes", "git-discard", "."], ["yes", "git-stash", "--untracked"], ["yes", "git-discard", "b"])
    check("vscode: what lies behind a link to another folder is not touched, and it says where that is", all(said(x, "beds is a link to") and "elsewhere" in x["error"] for x in (one, two)) and text(out, "live.txt") == "live\n" and three.get("checked"), str([one, two, three]))

    # 5 stopped half-way; and what is changed after that, or is not looked at by git, is not touched by the way back
    back = lambda o: [subprocess.run(x, shell=True, capture_output=True) for x in (o.get("bring_back") or "exit 1").split("; ")]      # (cmd has no ;)

    def later(r):
        put(r, "cfg", "not looked at\n"); put(r, "edited", "since\n"); put(r, "fresh", "fresh\n"); git(r, "add", "fresh")
    since = lambda r: [text(r, n) for n in ("cfg", "edited", "fresh")] == ["not looked at\n", "since\n", "fresh\n"]
    r = new("held", **{"a[1]": "1\n", "b": "1\n", "cfg": "1\n", "edited": "1\n", "gone": "1\n"}); git(r, "update-index", "--assume-unchanged", "cfg"); [put(r, n, "mine\n") for n in ("a[1]", "b", "n")]; os.remove(os.path.join(r, "gone"))
    one, undo = do(r, ["yes", "git-discard", "a[1]", "b", "gone", "n"], ["undo that"], extra=held(os.path.join(r, "b"))); now = text(r, "a[1]"), text(r, "b"); later(r); back(one)
    check("vscode: a discard that stops half-way says what is done and what is in the bin; the command that brings it back writes those files and no others", "half-way" in one.get("stopped", "") and set(one["discarded"]) == {"a[1]", "gone"} and one["in_recycle_bin"] == ["n"] and one["left"] == ["b"] and one["checked"] is False
          and now == ("1\n", "mine\n") and (text(r, "a[1]"), text(r, "b")) == ("mine\n", "mine\n") and one["there_again"] == ["gone"] and since(r) and "not changed since" in one["bring_back_is_right"] and "not changed since" in undo.get("say", ""), str([one, undo, now]))
    r = new("held2", a="1\n", b="1\n", cfg="1\n", edited="1\n", old="x\n" * 30); [put(r, n, "mine\n") for n in ("a", "b", "n")]; git(r, "mv", "old", "moved")
    two, undo = do(r, ["git-stash", "--untracked"], ["undo that"], extra=held(os.path.join(r, "b"))); now = text(r, "a"), text(r, "b"), text(r, "n"); git(r, "update-index", "--assume-unchanged", "cfg"); later(r); back(two)
    check("vscode: so does putting aside, new files included", "half-way" in two.get("stopped", "") and two["put_aside"]["name"] == "stash@{0}" and two["checked"] is False and now == ("1\n", "mine\n", None) and [text(r, n) for n in "abn"] == ["mine\n"] * 3 and text(r, "moved") == "x\n" * 30
          and since(r) and two["there_again"] == ["old"] and "not changed since" in two["note"] and "not changed since" in undo.get("say", ""), str([two, undo, now]))
    r = new("rest", a="1\n", b="1\n", c="1\n"); [put(r, n, "mine\n") for n in ("a", "b", "n")]; os.remove(os.path.join(r, "c")); do(r, ["git-stash", "--untracked"])
    one, = do(r, ["git-stash", "pop"], extra=held(os.path.join(r, "b"))); put(r, "n", "other\n"); two, = do(r, ["yes", "git-stash", "pop"]); put(r, "n", "mine\n"); three, = do(r, ["yes", "git-stash", "pop"])
    check("vscode: bringing back that stopped half-way is finished the next time, but not over a file that is another one now", "half-way" in one.get("error", "") and said(two, "n is there already") and three.get("checked") and [text(r, n) for n in "abnc"] == ["mine\n"] * 3 + [None] and git(r, "stash", "list") == "", str([one, two, three]))
    r = new("again", a="1\n", b="1\n"); [put(r, n, "mine\n") for n in ("a", "n")]; do(r, ["git-stash", "--untracked"]); put(r, "n", "mine\n"); os.chmod(os.path.join(r, "n"), 0o444)
    shut = "real = t._run\ndef run(cmd, *a, **k):\n    return (1, '', 'made up') if 'pop' in cmd else real(cmd, *a, **k)\nt._run = run\n"
    one, = do(r, ["yes", "git-stash", "pop"], extra=shut); off = text(r, "n"); os.chmod(os.path.join(r, "n"), 0o666) if off else None; put(r, "n", "mine\n")
    saved = "room = t._room_for\nn = [0]\ndef there(top, id_):\n    x = room(top, id_); n[0] += 1\n    open(os.path.join(top, 'n'), 'w', newline='').write('saved since\\n') if n[0] == 2 else None\n    return x\nt._room_for = there\n"
    two, = do(r, ["yes", "git-stash", "pop"], extra=saved)
    if two.get("prepared") or text(r, "n") != "saved since\n":
        two = {"error": f"not reached: {two}"}
    check("vscode: a file saved just before it is put back stays; one that was taken off the disk is named, with where its text is", said(one, "n were taken off the disk; their text is in the stash") and off is None and said(two, "n was changed just now") and text(r, "n") == "saved since\n"
          and git(r, "stash", "list") != "", str([one, off, two, text(r, "n")]))
    r = new("many", a="1\n"); [put(r, f"d/f{i}", "1\n") for i in range(120)]
    one, = do(r, ["git-stash", "--untracked"], extra="n = [0]\nreal = t._run\ndef count(cmd, *a, **k):\n    n[0] += 1\n    return real(cmd, *a, **k)\nt._run = count\nimport atexit\natexit.register(lambda: open(os.path.join(sys.argv[3], 'count'), 'w').write(str(n[0])))\n")
    check("vscode: putting many files aside does not start git once for each", one.get("checked") and int(text(bin_, "count") or 999) < 60, str([one, text(bin_, "count")])[:300])

    # 6 what is promised, by really getting it back
    r = new("promise", mm="1\n", md="1\n"); [put(r, n, f"staged {n}\n") for n in ("mm", "md", "am", "ad")]; git(r, "add", "-A"); put(r, "mm", "work mm\n"); put(r, "am", "work am\n"); put(r, "u", "work u\n"); os.remove(os.path.join(r, "md")); os.remove(os.path.join(r, "ad"))
    one, = do(r, ["yes", "git-discard", "."]); got = {}
    clean = git(r, "status", "--porcelain") == ""
    for where, names in (("copy", one.get("in_copy", [])), ("staged_copy", one.get("in_staged_copy", []))):
        for n in names:
            git(r, "restore", "--source=" + one[where], "--", n); got[where, n] = text(r, n)
    check("vscode: every version that was thrown away is where it says: in the copy, in what was staged, or in the bin", clean and got == {("copy", "mm"): "work mm\n", ("copy", "am"): "work am\n", ("copy", "ad"): "staged ad\n", ("staged_copy", "mm"): "staged mm\n",
          ("staged_copy", "md"): "staged md\n", ("staged_copy", "am"): "staged am\n"} and sorted(one["in_recycle_bin"]) == ["am", "u"] and all(text(bin_, n) == f"work {n}\n" for n in ("am", "u")) and "ad, which is not on disk" in one["asked"], str([one, got])[:1500])

    # 7 a project inside
    r = new("outer", a="1\n"); put(r, "a", "2\n"); inner = os.path.join(r, "in"); os.makedirs(inner); git(inner, "init", "-q"); put(inner, "w", "w\n"); git(inner, "add", "."); git(inner, "commit", "-qm", "In"); put(inner, "w", "not committed\n"); git(r, "worktree", "add", "-q", os.path.join(r, "trees", "t"), "-b", "t")
    one, = do(r, ["yes", "git-discard", "."]); put(r, "a", "2\n"); two, three = do(r, ["git-stash", "--untracked"], ["git-discard", "in"])
    check("vscode: a project or a work copy inside this one is never thrown away or put aside, and it says so", sorted(one.get("left_alone", [])) == ["in/", "trees/t/"] and "left alone" in one["asked"] and one["checked"] and sorted(two.get("left_alone", [])) == ["in/", "trees/t/"] and said(three, "a project of its own")
          and text(inner, "w") == "not committed\n" and text(r, "trees/t/a") == "1\n", str([one, two, three]))

    # 8, 12 a file that was moved
    r = new("moved", **{"old": "x\n" * 30}); os.makedirs(os.path.join(r, "src")); git(r, "mv", "old", "src/new"); put(r, "src/new", "x\n" * 30 + "more\n")
    one, two, three, four = do(r, ["yes", "git-stage", "src/new"], ["git-unstage", "src/new"], ["undo that"], ["yes", "git-discard", "src"])
    check("vscode: a file that was moved and then edited is staged, unstaged and staged again, and a discard of its folder puts the old place right", one.get("files") == [{"status": "R", "file": "src/new", "was": "old"}] and "error" not in two and three.get("ok") and four.get("checked")
          and text(r, "old") == "x\n" * 30 and git(r, "status", "--porcelain") == "", str([one, two, three, four, git(r, "status", "--porcelain")]))
    r = new("opened", **{"utils.py": "1\n", "pkg/utils.py": "1\n", "pkg/x.py": "1\n"}); put(r, "utils.py", "2\n"); put(r, "pkg/x.py", "2\n")
    one, two = do(os.path.join(r, "pkg"), ["git-discard", "utils.py"], ["git-discard", "x.py"])
    check("vscode: with a folder inside the project open, a question names the path from the project's top, and a name that is in both is asked about", said(one, "which utils.py") and "In opened: throw away the changes in pkg/x.py" in two.get("ask", ""), str([one, two]))

    # not plain, and clear about it
    r = new("caps", **{"readme.md": "1\n"}); git(r, "mv", "readme.md", "README.md"); put(r, "README.md", "2\n"); one, two = do(r, ["git-stash"], ["yes", "git-discard", "."])
    r2 = os.path.join(base, "first"); os.makedirs(r2); git(r2, "init", "-q"); put(r2, "a", "1\n"); git(r2, "add", "a"); three, four = do(r2, ["git-stash"], ["yes", "git-discard", "a"])
    check("vscode: other capitals in a name, or no commit yet: nothing is done, and it says why", all(said(x, "other capitals") for x in (one, two)) and text(r, "README.md") == "2\n" and all(said(x, "nothing was committed here yet") for x in (three, four)) and text(r2, "a") == "1\n", str([one, two, three, four]))

    # 11 a push goes where they were told, and takes no tags along
    for n in ("shed.git", "far.git"):
        git(base, "init", "-q", "--bare", "-b", "main", n)
    r = new("send", a="1\n"); shed, far = (os.path.join(base, n) for n in ("shed.git", "far.git")); git(r, "remote", "add", "origin", shed); git(r, "tag", "-a", "note", "-m", "private"); git(r, "config", "push.followTags", "true")
    one, = do(r, ["yes", "git-push"]); put(r, "a", "2\n"); git(r, "commit", "-qam", "Two")
    move = "real = t.gate.take\ndef take(*a, **k):\n    import subprocess\n    subprocess.run(['git', '-C', held['w']['repo'], 'remote', 'set-url', 'origin', %r])\n    return held['w']\nt.gate.take = take\n" % far
    two, = do(r, ["yes", "git-push"], extra=move); git(r, "remote", "set-url", "origin", shed); git(r, "remote", "set-url", "--push", "origin", far); three, = do(r, ["git-push"])
    check("vscode: a push takes no tags along, says the address when it is not the usual one, and does not go to another than they said yes to", one.get("checked") and git(shed, "tag") == "" and said(two, "another address") and git(far, "branch") == "" and "far.git" in three.get("ask", "") and "far.git" not in one["asked"], str([one, two, three]))


def with_settings_and_files(check, home, env):
    user, tool = os.path.join(env["APPDATA"], "Code", "User"), os.path.join(AB, "vscode", "vscode.py")
    garden, state = os.path.join(home, "work", "garden"), os.path.join(user, "workspaceStorage", "w1")
    for d in (os.path.join(user, "globalStorage"), state, os.path.join(garden, "sub"), os.path.join(garden, ".vscode"), os.path.join(home, "run", "garden"), os.path.join(home, "run", "app")):
        os.makedirs(d, exist_ok=True)
    uri = lambda p: "file:///" + p.replace("\\", "/").replace(":", "%3A")
    shed = os.path.join(home, "work", "shed.code-workspace")
    theirs = '{\r\n    // big letters\r\n    "editor.fontSize": 14, // was 12\r\n    "x.env": {"A": "https://robin:tulip@example.com"},\r\n    "http.proxy": "http://robin:tulip@example.com:80",\r\n    "y.headers": {\r\n        "Authorization": "Bearer tulip-tulip-tulip"\r\n    },\r\n    "files.autoSave": "off" // mine\r\n}\r\n'
    for p, words in ((os.path.join(user, "settings.json"), theirs), (shed, '{"folders": [{"path": "garden"}, /* the other */ {"path": "garden/sub"}],}'), (os.path.join(state, "workspace.json"), json.dumps({"workspace": uri(shed)})),
                     (os.path.join(user, "globalStorage", "storage.json"), json.dumps({"windowsState": {"lastActiveWindow": {"folder": uri(garden)}}})), (os.path.join(garden, "README.md"), "x"), (os.path.join(garden, "sub", "README.md"), "x"),
                     (os.path.join(garden, ".gitignore"), "x"), (os.path.join(garden, "water it.py"), "x"), (os.path.join(garden, "package.json"), '{"scripts": {"test": "vitest"}}'), (os.path.join(garden, ".vscode", "tasks.json"), '{"tasks": [{"label": "Water all"}] /* one */ }')):
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(words)

    def go(cmds, title="", env=env, more=""):
        more = more + f"""
t._title = lambda: {title!r}
t._hwnd = lambda: 1
opened = []
t._code = lambda *a, **k: (opened.append(a), (0, "", ""))[1]
t._shows = lambda *a, **k: True
K.pids_of, K.top_windows = lambda name: [], lambda pids: []                # (open-path looks whether the folder is showing already: never at their VS Code)
t._rg = lambda folder, *a: "\\n".join(os.path.relpath(os.path.join(d, f), folder) for d, _, fs in os.walk(folder) for f in fs)
t._known = lambda: '"editor.tabSize" "files.autoSave" "window.zoomLevel" "workbench.colorTheme" "git.path" "workbench.externalBrowser" "files.enableTrash" "explorer.confirmDelete" "workbench.localHistory.enabled" "files.hotExit" "editor.formatOnSave":{{type:"boolean",default:!1}},"editor.tabSize":{{type:"number",default:4}} (52,"folding",!0,{{ (152,"wordWrap","off",["off","on"],{{ "files.eol":{{type:"string",enum:["a","b"],default:"a"}}'
t._themes = lambda: ["Dark Modern", "Light+"]
os.chdir({os.path.join(home, "run")!r})
"""
        r = subprocess.run([sys.executable, "-c", ROUND.replace("t._title = lambda: \"\"\n", more).replace("print(json.dumps(out,", "print(json.dumps([out, opened],"), tool, json.dumps(cmds), home], capture_output=True, text=True, encoding="utf-8", timeout=90, env=env)
        return json.loads(r.stdout) if r.stdout else ([{"error": r.stderr[-700:]}] * len(cmds), [])
    read = lambda: open(os.path.join(user, "settings.json"), encoding="utf-8", newline="").read()
    (seen, size, off), _ = go([["settings"], ["set", "editor.fontSize", "16"], ["settings", "--key", "fontsize"]])
    check("vscode: settings are read without the keys in them, whatever their name", "tulip" not in str(seen) and any("autoSave" in x for x in seen["settings"]), str(seen))
    check("vscode: a setting is changed in its place, the rest of the file as it was", size.get("was") == 14 and size["checked"] and read() == theirs.replace("14", "16"), str([size, read()])[:900])
    (_, new, two), _ = go([["undo that"], ["set", "editor.tabSize", "2"], ["undo that"]])
    check("vscode: \"undo that\" puts the settings file back to the letter, also after a new setting", new.get("checked") and two.get("ok") and read() == theirs, str([new, two, read()])[:900])
    (dark, lit, wrong, _), _ = go([["set", "workbench.colorTheme", "dark modern"], ["undo that"], ["set", "workbench.colorTheme", "Dark"], ["settings"]])
    check("vscode: a colour theme is taken by its own name, and one that is not installed is not set", dark.get("value") == "Dark Modern" and lit.get("ok") and wrong.get("seen") == ["Dark Modern", "Light+"] and read() == theirs, str([dark, lit, wrong]))
    (_, late), _ = go([["set", "editor.fontSize", "16"], ["write", os.path.join(user, "settings.json"), theirs.replace("14", "20")], ["undo that"]])
    check("vscode: \"undo that\" leaves a setting they changed since, and says so", late.get("ok") is False and "is 20 by now" in late.get("say", "") and read() == theirs.replace("14", "20"), str([late, read()])[:900])
    with open(os.path.join(user, "settings.json"), "w", encoding="utf-8", newline="") as f:
        f.write(theirs)
    (_, away_), _ = go([["set", "editor.fontSize", "--reset"], ["write", os.path.join(user, "settings.json"), '{"editor.fontSize": 22}'], ["undo that"]])
    check("vscode: a setting they chose themselves after a reset stays, also with \"undo that\"", away_.get("ok") is False and "22 by now" in away_.get("say", "") and read() == '{"editor.fontSize": 22}', str([away_, read()]))
    with open(os.path.join(user, "settings.json"), "w", encoding="utf-8", newline="") as f:
        f.write(theirs)
    kinds, _ = go([["set", "editor.formatOnSave", "on"], ["set", "editor.tabSize", "four"], ["set", "editor.folding", "on"], ["set", "editor.wordWrap", "banana"], ["set", "files.eol", "banana"]])
    check("vscode: a value of another kind than VS Code says the setting takes is not written", ["true or false" in kinds[0].get("error", ""), "a number" in kinds[1].get("error", ""), "true or false" in kinds[2].get("error", ""), "one of off, on" in kinds[3].get("error", ""), "one of a, b" in kinds[4].get("error", "")] == [True] * 5 and read() == theirs, str(kinds))
    (shut,), _ = go([["set", "editor.tabSize", "2"]], more="""
from builtins import open as real
tries = []
def open(p, *a, **k):
    if str(p).lower().endswith("settings.json") and not tries.append(1) and len(tries) == 1:      # (held for a moment)
        raise PermissionError(13, "held")
    return real(p, *a, **k)
t.open = open
""")
    with open(os.path.join(user, "settings.json"), "wb") as f:
        f.write(theirs.encode("utf-16"))
    (wide, look), _ = go([["set", "editor.tabSize", "2"], ["settings"]])
    whole = open(os.path.join(user, "settings.json"), "rb").read() == theirs.encode("utf-16")
    with open(os.path.join(user, "settings.json"), "w", encoding="utf-8", newline="") as f:
        f.write(theirs)
    check("vscode: a settings file that cannot be read is never taken for an empty one", "could not be read" in shut.get("error", "") and "could not be read" in wide.get("error", "") and "could not be read" in look.get("error", "") and whole and read() == theirs, str([shut, wide, whole]))
    gated, _ = go([["set", k, v] for k, v in (("workbench.externalBrowser", "C:/x.exe"), ("files.enableTrash", "false"), ("explorer.confirmDelete", "false"), ("workbench.localHistory.enabled", "false"), ("files.hotExit", "off"), ("http.proxy", "--reset"))])
    check("vscode: a setting that opens a program or lets things be deleted for good is asked about, and so is putting one back", all("ask" in x for x in gated) and read() == theirs, str(gated)[:900])
    r = subprocess.run([sys.executable, "-c", LOAD + """
a = '{\\n    "a.b": /* why */ 1 /* and */, // so\\n    "c.d": 2 // last\\n}'
print(json.dumps([t._with(a, "a.b", None, True), t._with(a, "c.d", None, True), [t._mask(x) for x in json.loads(sys.argv[2])], [x for x in json.loads(sys.argv[3]) if t._mask(x) != x], [x for x in json.loads(sys.argv[4]) if not t._secret(x)]]))""", tool,
        json.dumps(["DB_PASS=tulip", "KEY=tulip", "PRIVATE_KEY=tulip", '"dbPass": "tulip"', "password: tulip two tulip", "https://u:p@tulip@host/x", "curl -u robin:tulip x", "x sk_" + "live_abcdefgh1234tulip", "glpat-" + "abcdefghij12tulip", "npm_" + "abcdefghijklmnopqrstuvwxyztulip",
                    "eyJhbGciOiJ.eyJzdWIiOi.tulip", "-----BEGIN " + "PRIVATE KEY-----\ntulip\n-----END PRIVATE KEY-----", "Authorization: Bearer tuliptulip", "curl -H x: Bearer abcDEF123tulip", 'API_KEY = os.environ.get("API_KEY", "tulip")', 'const k = {apiKey: process.env.KEY || "tulip"}', 'password: str = "tulip"', 'if password == "tulip2025"', 'conf = {"password": {"password": "tulip"}}', "DB_PASSWORD=8374tulip", "password=83749201555tulip",
                    "password = 777777777", "PIN_PASSWORD=7777", 'passwords = {"robin": "tulip", "ann": "tulip"}', 'secrets = ["tulip", "tulip"]', 'credentials=("robin", "tulip")', "+" + "aB3x" * 11 + "tulip" + "aB3x" * 4, '    "' + "Qz7/" * 12 + 'tulip\\n"',
                    "k = SG." + "abc123DEF456.tulip99", "https://hooks.slack." + "com/services/T0/B0/tulip", '<add key="ApiKey" value="tulip"/>', "mysql -u root -ptulip garden", 'cookies = {"session": "tulip12345"}']),
        json.dumps(["sorted(x, key=len)", "token = get_token()", "if password is None:", "def f(password: str, n):", '{"key": 1}', "https://example.com/a?b=c", "tokens = line.split()", "max_tokens = 4096", "max_tokens=128000,", "n_tokens: 512", "cookies = {}", 'password = ""', "token=token,", "'token': token,", "password=password)", 'API_KEY = os.environ["API_KEY"]',
                    "API_KEY=process.env.KEY", 'key = os.getenv("API_KEY")', "password === confirm", 'if token == "end":', "Basic instructions follow here", "the bearer certificate arrived", "- pass: 3, fail: 2", "password_min_length = 12", '"tokenColors": [{"name": "Comment"}]', '"semanticTokenColors": {"enum": "#aabbcc"}', 'token_types = ["bearer", "mac"]', 'token_url = "https://example.com/token"', 'password_errors = ["too short"]', 'cookies = {"theme": "dark"}',
                    "mysql -port 3306", "KEY = crypto.randomBytes(32)", "app/Http/Controllers/Admin/Garden/Beds/RoseController2", "token_count = 200000", "3f786850e387550fdab836ed7e6dc881de23001b", "  3f786850e387550fdab836ed7e6dc881de23001b3f786850e387550fdab836ed7e6dc881de23001b", 'max_tokens = {"small": "12"}', 'colours = ["red", "blue"]', "mysql -u root -p", 'cfg = {"password": os.environ["DB_PASSWORD"]}', '<add key="Theme" value="dark"/>', '"secretary": "Ann"', "headers['Authorization'] = `Bearer ${token}`"]),
        json.dumps([".git-credentials", ".pgpass", "prod.tfvars", "store.jks", "key.ppk"])], capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
    first, last, masked, code, plain = json.loads(r.stdout or "[0, 0, [], [], []]")
    check("vscode: a setting is taken out without what they wrote beside it", first and all(x in first for x in ("/* why */", "/* and */", "// so", "// last")) and '"a.b"' not in first and "// last" in last and "// so" in last, str([first, last, r.stderr[-400:]]))
    check("vscode: keys are known by many names and shapes, and code that only speaks of them stays readable", len(masked) == 33 and "tulip" not in str(masked) and "777" not in str(masked) and code == [] and plain == [], str([masked, code, plain, r.stderr[-400:]]))
    (typo, kind, path, key), _ = go([["set", "editor.tabSise", "2"], ["set", "editor.fontSize", "big"], ["set", "git.path", "C:/x.exe"], ["set", "x.apiToken", "1"]])
    check("vscode: a setting that does not exist, a wrong kind of value or a key is refused; what runs a program asks", "no setting called" in typo.get("error", "") and typo["seen"] and "another kind" in kind.get("error", "") and "ask" in path and "error" in key and read() == theirs, str([typo, kind, path, key]))
    (names, root, dot, sub, far), opened = go([["recent"], ["goto-file", "README.md"], ["goto-file", ".gitignore"], ["goto-file", "sub/README.md"], ["open-path", "garden"]])
    check("vscode: a saved workspace is among their projects", {"shed"} <= {x["name"] for x in names["folders"]}, str(names))
    check("vscode: the file at the top is opened though others have its name, and so is one that starts with a dot", root.get("opened") == "README.md" and root["others_by_that_name"] == 1 and dot.get("opened") == ".gitignore" and sub.get("opened", "").replace("\\", "/") == "sub/README.md", str([root, dot, sub]))
    (one, app_), opened = go([["open-path", "shed"], ["open-path", "app"]])
    check("vscode: a project's name is never a folder where the tool happens to run", one.get("opened") == shed and "error" in app_ and opened == [[shed]], str([one, app_, opened]))
    (which,), _ = go([["git-status"]], title="x.py - shed (Workspace) - Visual Studio Code")
    check("vscode: a window with several folders is asked about by its folders", "2 folders" in which.get("error", "") and len(which["seen"]) == 2, str(which))
    (made, twice, bad, run, tasks, script, own, none), opened = go([["new-file", "src/utils.py"], ["new-file", "src/utils.py"], ["new-file", "a?.py"], ["run-file", "water it.py"], ["task"], ["task", "test"], ["task", "water", "all"], ["task", "dig"]])
    f = os.path.join(garden, "src", "utils.py")
    check("vscode: a new file is made with its folder and shown, and never over one that is there", made.get("made") == f and os.path.getsize(f) == 0 and "already" in twice.get("error", "") and "error" in bad and opened == [["-r", f]], str([made, twice, bad, opened]))
    check("vscode: a file, a script and a task are run only after their yes, and which tasks there are is said", 'Run "python "water it.py""' in run.get("ask", "") and [x["name"] for x in tasks["tasks"]] == ["Water all", "test"] and 'Run "npm run test"' in script.get("ask", "") and "Water all" in own.get("ask", "") and none.get("seen"), str([run, tasks, script, own, none]))
    shutil.rmtree(os.path.join(user, "workspaceStorage")); os.remove(os.path.join(user, "globalStorage", "storage.json")); os.rmdir(os.path.join(user, "globalStorage"))


def with_secrets(check, home, env):
    """files that hold keys: their names, never their text"""
    repo, tool = os.path.join(home, "keys", "garden"), os.path.join(AB, "vscode", "vscode.py")
    os.makedirs(os.path.join(repo, "secrets"))
    git = lambda *a: subprocess.run(["git", "-C", repo, "-c", "user.name=x", "-c", "user.email=x@example.com", *a], capture_output=True, check=True)
    held = [".env", "prod.env", ".env.local", ".envrc", ".npmrc", ".netrc", ".pypirc", "Credentials.json", "secrets.yml", "secrets/bed.txt", "server.pfx", "server.p12", "a.pem", "b.KEY", "id_rsa"]

    def fill(word):
        for n in [*held, "plan.py"]:
            with open(os.path.join(repo, n), "w", encoding="utf-8") as f:
                f.write(f"bed one\nbed two\nbed three\nbed four\n{'open' if n == 'plan.py' else 'hidden'}-{word}\n")
    subprocess.run(["git", "init", "-q", "-b", "main", repo], capture_output=True, check=True)
    fill("tulip"); git("add", "-A"); git("commit", "-qm", "One"); fill("rose")
    script = LOAD + """
t._title = lambda: ""
repo = sys.argv[2]
out = [do("git-diff", "--repo", repo), do("git-diff", "--repo", repo, "--file", ".env"), do("search", "rose", "--repo", repo), do("search", "rose", "--repo", repo, "--in", "*.env")]
import subprocess
subprocess.run(["git", "-C", repo, "add", "-A"], capture_output=True); subprocess.run(["git", "-C", repo, "mv", ".env", "notes.txt"], capture_output=True)
out += [do("git-diff", "--repo", repo, "--staged"), do("git-diff", "--repo", repo, "--staged", "--file", "notes.txt")]
t._title, t._hwnd, t._palette = lambda: ".env - garden - Visual Studio Code", lambda: 1, lambda *a, **k: None
t._named = lambda *types: [("1 problem in file .env of folder garden", False, ""), ("Error: unknown word hidden-rose at line 5 and character 1.", False, "")] if t.TREEITEM in types else [("Errors: 1", False, "")]
print(json.dumps(out + [do("problems"), do("tree"), do("shot")]))"""
    r = subprocess.run([sys.executable, "-c", script, tool, repo], capture_output=True, text=True, encoding="utf-8", timeout=90, env=env)
    o = json.loads(r.stdout or "[]")
    if len(o) != 9:
        return check("vscode: files that hold keys", False, r.stderr[-600:])
    whole, one, found, only, moved, target, marks, tree, shot = o
    check("vscode: a diff names the files that hold keys and shows none of their text, also when one is asked for or got another name",
          "open-rose" in whole.get("patch", "") and set(whole["not_shown"]) == set(held) and one.get("patch") == "" and one["not_shown"] == [".env"] and any(".env" in x for x in one["stat"])
          and "notes.txt" in target.get("not_shown", []) and "hidden-" not in str(o), str([whole.get("not_shown"), one, target])[:900])
    check("vscode: no other command reads them out either", ([x["file"] for x in found.get("hits", [])] == ["plan.py"] and only["hits"] == [] or "ripgrep was not found" in str(found))
          and marks["count"] == 1 and "not shown" in marks["problems"][0]["text"] and "error" in tree and "error" in shot, str([found, only, marks, tree, shot])[:900])


def with_two_projects(check, home, env):
    """a window's title gives a folder's name, not which one: git never guesses"""
    base, tool = os.path.join(home, "twice"), os.path.join(AB, "vscode", "vscode.py")
    a, b, pond = (os.path.join(base, *x) for x in (("one", "garden"), ("two", "garden"), ("one", "pond")))
    for i, d in enumerate((a, b, pond)):
        os.makedirs(d); subprocess.run(["git", "init", "-q", "-b", "main", d], capture_output=True, check=True)
        os.makedirs(os.path.join(env["APPDATA"], "Code", "User", "workspaceStorage", str(i)))
        with open(os.path.join(env["APPDATA"], "Code", "User", "workspaceStorage", str(i), "workspace.json"), "w", encoding="utf-8") as f:
            json.dump({"folder": "file:///" + d.replace("\\", "/").replace(":", "%3A")}, f)
    os.makedirs(os.path.join(env["APPDATA"], "Code", "User", "globalStorage"))
    with open(os.path.join(env["APPDATA"], "Code", "User", "globalStorage", "storage.json"), "w", encoding="utf-8") as f:
        json.dump({"windowsState": {"lastActiveWindow": {"folder": "file:///" + pond.replace("\\", "/")}}, "userDataProfiles": [{"name": "Work"}]}, f)
    script = LOAD + """
out = []
for title in json.loads(sys.argv[2]):
    t._title = lambda: title
    out.append(do("git-status"))
t._title = lambda: "x.py - pond - Visual Studio Code"
t._runs_own = lambda *a: True
open(os.path.join(sys.argv[3], "x.py"), "w").close(); open(os.path.join(sys.argv[4], "x.py"), "w").close()
out += [do("git-stage", "x.py"), do("git-stage", "x.py", "--repo", sys.argv[4]), do("git-new-branch", "early")]
print(json.dumps(out))"""
    titles = [x + "Visual Studio Code" for x in ("x.py - pond - ", "pond - Work - ", "x.py - garden - ", "x.py - pond [WSL: Ubuntu] - ", "pond [SSH: shed] - ", "x.py - meadow - ", "", "x.py - ")] + [""]
    r = subprocess.run([sys.executable, "-c", script, tool, json.dumps(titles), pond, a], capture_output=True, text=True, encoding="utf-8", timeout=90, env=dict(env, NOTSKYNET_APP_TEST="1"))
    o = json.loads(r.stdout or "[]")
    if len(o) != len(titles) + 3:
        return check("vscode: which project git means", False, r.stderr[-600:])
    check("vscode: git takes the project of the window, and says its name", all(x.get("project") == "pond" for x in (o[0], o[1], o[8])), str(o[:2] + o[8:9]))
    check("vscode: with two folders of that name, or one that is not on this PC, it stops and asks which", all("which project?" in x.get("error", "") for x in o[2:8]) and len(o[2]["seen"]) == 2, str(o[2:8])[:900])
    check("vscode: a git question says the project, with its path where two have the name", "in pond?" in o[9].get("ask", "") and f"garden ({a})" in o[10].get("ask", "") and "in pond " in o[11].get("ask", ""), str(o[9:]))


def with_console(check, home, env):
    """the screen of a real shell, in a console nobody sees: its prompt, and what is typed at it"""
    shell = subprocess.Popen(["cmd.exe", "/d", "/k", "prompt bed$G& echo API_TOKEN=tulip-one& echo 3 failed"], creationflags=0x08000000, close_fds=True)
    try:
        r = subprocess.run([sys.executable, "-c", LOAD + """
at = None
for _ in range(40):
    at = t._console(int(sys.argv[2]))
    if at and at["row"] == "bed>":
        break
    time.sleep(0.1)
t._shells = lambda: {int(sys.argv[2]): True}
t._shells = lambda also=(): {int(sys.argv[2]): True}
print(json.dumps([at, t._prompt({}), do("terminal-read")]))""", os.path.join(AB, "vscode", "vscode.py"), str(shell.pid)], capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
        check("vscode: the prompt of a shell is read from its own screen", json.loads(r.stdout or "[{}, 0]")[1] == [shell.pid, "bed>"], r.stdout[-400:] + r.stderr[-400:])
        said = (json.loads(r.stdout or "[0, 0, {}]") + [{}])[2].get("terminals", [{}])[0]
        check("vscode: what a terminal printed is read, a key in it is not", "3 failed" in said.get("lines", []) and said["busy"] is False and "tulip" not in str(said), str(said))
    finally:
        shell.kill()


def run(check):
    # (by its real name: where Windows hands out a short one, RUNNER~1, git and the questions still say the long one)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True, dir=os.path.realpath(tempfile.gettempdir())) as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, APPDATA=os.path.join(home, "appdata"), PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
        with_git(check, home, env)
        with_more_git(check, home, env)
        with_unusual_git(check, home, env)
        with_settings_and_files(check, home, env)
        with_keys(check, home, env)
        with_secrets(check, home, env)
        with_console(check, home, env)
        with_two_projects(check, home, env)                                # (last: it writes the folders VS Code had open)
