"""25 Dec 2026, their order ("remove the safety check on stuff like this"): in VS Code a setting, a replace in the file
showing, and a commit or a pull in a repository without programs of its own are done at once and say how they are put back.
What reaches others, is thrown away, is installed or is unknown code keeps its one question: a push, a discard, extensions,
and a commit or pull in a repository they do not trust that runs its own hooks. Git is tried on
repositories made here, the keys on the window of paper of vscode_ability.py: VS Code is not opened, their settings not read.

A task, a script of package.json, a file and starting the program ask nothing in a project of theirs: the folder showing, not
opened by the tool (it keeps a note of what it opened; an open they ordered in so many words counts as theirs), inside their
projects folder, and trusted in VS Code. Anywhere else, or for one that publishes, the one question stays. Folders, the note
and VS Code's list of trusted folders are made here."""
import importlib.util, json, os, pathlib, sqlite3, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "app", "features", "abilities", "vscode", "vscode.py")
_s = importlib.util.spec_from_file_location("vscode_ability", os.path.join(os.path.dirname(os.path.abspath(__file__)), "vscode_ability.py"))
VA = importlib.util.module_from_spec(_s); _s.loader.exec_module(VA)

MODES = {"live": {}, "test": {"NOTSKYNET_APP_TEST": "1"}, "away": {"NOTSKYNET_UNATTENDED": "1"}}

# their settings file is one made here; VS Code's window and its list of settings are of paper
SET = VA.LOAD + """
t._title = lambda: ""
t._hwnd = lambda: 1
t._known = lambda: '"git.autofetch" "git.path" "security.workspace.trust.enabled" "editor.codeActionsOnSave" "editor.fontSize" "http.proxy"'
t._themes = lambda: []
asked = []
real = t.gate.prepare
t.gate.prepare = lambda what, ask, command="": asked.append(ask) or real(what, ask, command)
print(json.dumps([[do(*c), len(asked)] for c in json.loads(sys.argv[2])], default=str))
"""


# a project showing in a VS Code of paper: which folder, what its title says, and whether they said to open it, per step.
# "yes": true gives the question its yes (the id "x"), as the app would after their answer
OWN = VA.LOAD + """
cfg = json.loads(sys.argv[2])
ran, keys, asked, now, held = [], [], [], {}, {}
t._hwnd = lambda: 1
t._front = lambda: None
t._give_back = lambda show: None
t._code = lambda *a, **k: (0, "", "")
t._shows = lambda *a, **k: True
t._palette = lambda c, sure=False: {"ran": c, "checked": True}
t._rows = lambda: ([], 0)
t._until = lambda *a, **k: True
t._choose = lambda name, **k: ran.append("task " + name) or {"ran": name, "checked": True}
t._in_terminal = lambda c: ran.append("terminal " + c) or {"ran": c}
t._send = lambda *a, **k: keys.extend(a)
t._cursor = lambda: None
t._session = lambda: ""
t._path = lambda: ""
t._repo = lambda a: now["folder"]
t._files = lambda folder, name: [name]
K.P.projects = lambda: cfg["projects"]
K.pids_of = lambda name: []
K.top_windows = lambda pids: [(1, x) for x in now.get("windows", [])]
t._folder = lambda: now["folder"]
t._title = lambda: now.get("title") or "plan.py - " + os.path.basename(now["folder"]) + " - Visual Studio Code"
t._told_to_open = lambda p: bool(now.get("told"))
real = t.gate.prepare
t.gate.prepare = lambda what, ask, command="": asked.append(ask) or held.update(w=what) or real(what, ask, command)
t.gate.take, t.gate.done = lambda pid, do=None: held["w"], lambda w: None
t._waits = lambda a, name: a.confirm == "x"
out = []
for step in cfg["steps"]:
    now = step
    n = (len(asked), len(ran), len(keys))
    r = do(*step["argv"])
    if step.get("yes") and isinstance(r, dict) and r.get("ask"):
        r = {"asked_first": r["ask"], **do(*step["argv"], "--confirm", "x")}
    out.append({"r": r, "asked": len(asked) - n[0], "ran": ran[n[1]:], "keys": keys[n[2]:]})
print(json.dumps(out, default=str))
"""


def with_own_folder(check, home, env):
    real = os.path.realpath(home)
    proj, user = os.path.join(real, "proj"), os.path.join(env["APPDATA"], "Code", "User")
    at = {n: os.path.join(proj, n) for n in ("mine", "byitself", "ordered", "untrusted", "shown")}
    at["away"] = os.path.join(real, "elsewhere", "away")

    def put(f, name, text):
        with open(os.path.join(f, name), "w", encoding="utf-8") as h:
            h.write(text)
    tasks = lambda line: json.dumps({"version": "2.0.0", "tasks": [{"label": "Water all", "type": "shell", "command": line, "args": ["--all"]}, {"label": "Dig", "type": "shell", "command": "dig.cmd"}]})
    for f in at.values():
        os.makedirs(os.path.join(f, ".vscode"))
        put(f, os.path.join(".vscode", "tasks.json"), tasks("water.cmd")); put(f, "package.json", '{"scripts": {"test": "vitest"}}')
        put(f, os.path.join(".vscode", "launch.json"), '{"configurations": [{"name": "Garden", "request": "launch", "program": "plan.py"}]}')
    # VS Code's own list of the folders they trust, as it keeps it: every one here but "untrusted"; "away" by a folder above it
    os.makedirs(os.path.join(user, "globalStorage"), exist_ok=True)
    as_path = lambda f: "/" + f.replace("\\", "/")
    trust = [{"uri": {"$mid": 1, "path": as_path(at[n]), "scheme": "file", **({"external": pathlib.Path(at[n]).as_uri()} if n != "mine" else {})}, "trusted": True} for n in ("mine", "byitself", "ordered", "shown")]
    trust += [{"uri": {"$mid": 1, "path": as_path(os.path.dirname(at["away"])), "scheme": "file"}, "trusted": True}, {"uri": {"path": as_path(at["untrusted"]), "scheme": "file"}, "trusted": False}]
    db, note = os.path.join(user, "globalStorage", "state.vscdb"), os.path.join(home, "state", "apps", "vscode-opened.json")

    def trusting():
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE ItemTable (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB)")
        con.execute("INSERT INTO ItemTable VALUES (?, ?)", ("content.trust.model.key", json.dumps({"uriTrustInfo": trust})))
        con.commit(); con.close()
    trusting()

    def go(mode, *steps):
        r = subprocess.run([sys.executable, "-c", OWN, TOOL, json.dumps({"projects": proj, "steps": steps})], capture_output=True, text=True, encoding="utf-8", timeout=60, env=dict(env, **MODES[mode]))
        return json.loads(r.stdout) if r.stdout else [{"r": {"error": r.stderr[-900:]}, "asked": -1, "ran": [], "keys": []}] * len(steps)
    step = lambda name, *argv, **more: dict(folder=at[name], argv=list(argv), **more)
    quiet = lambda x, *ran: x["asked"] == 0 and "ask" not in x["r"] and "error" not in x["r"] and x["ran"] == list(ran)
    once = lambda x: x["asked"] == 1 and bool(x["r"].get("ask")) and x["ran"] == [] and x["keys"] == []
    yes = lambda x, *ran: x["asked"] == 1 and "ask" not in x["r"] and "error" not in x["r"] and x["ran"] == list(ran)
    water, test, start = step("mine", "task", "water", "all"), step("mine", "task", "test"), step("mine", "debug", "start")
    one, script, stale, again = go("live", water, test, step("mine", "task", "test", "--confirm", "abc12345"), start)
    check("vscode: a task and a script of their own project (opened by them, in their projects folder, trusted) run with no question the first time, also with an old id",
          quiet(one, "task Water all") and quiet(script, "terminal npm run test") and quiet(stale, "terminal npm run test") and one["r"].get("asked") is False, str([one, script, stale])[:900])
    check("vscode: and starting the program there asks nothing either", quiet(again) and again["keys"] == ["{F5}"] and again["r"].get("pressed") == "start", str(again)[:600])
    (would, wstart), (away, astart) = (go(m, water, start) for m in ("test", "away"))
    check("vscode: in a test round a task only says what it would do, and with nobody at the PC it refuses in one sentence: nothing runs, no key",
          all(x["r"].get("test") is True and x["r"].get("done") is False for x in (would, wstart)) and all("nobody is at the PC" in x["r"].get("error", "") for x in (away, astart))
          and all(x["ran"] == [] and x["keys"] == [] and x["asked"] == 0 for x in (would, wstart, away, astart)), str([would, wstart, away, astart])[:900])
    put(at["mine"], "package.json", '{"scripts": {"test": "vitest", "deploy": "ship.cmd", "ship": "npm publish"}}')
    out = go("live", step("mine", "task", "deploy"), step("mine", "task", "ship"), step("mine", "task", "ship", yes=True), step("mine", "task", "ship"))
    check("vscode: a script that publishes asks, by its name or by what it runs, and the question shows it", once(out[0]) and "ship.cmd" in out[0]["r"]["ask"] and once(out[1]) and "npm publish" in out[1]["r"]["ask"]
          and yes(out[2], "terminal npm run ship") and once(out[3]), str(out)[:1200])
    for n, words in (("water.py", "print(1)"), ("wipe.py", "import shutil\nshutil.rmtree('D:/made-up/beds')")):
        put(at["mine"], n, words); put(at["untrusted"], n, words)
    out = go("live", step("mine", "run-file", "water.py"), step("mine", "run-file", "wipe.py"), step("mine", "run-file", "wipe.py", yes=True), step("untrusted", "run-file", "water.py"),
             step("mine", "palette", "Tasks: Run Task", "--pick", "Water all"), step("untrusted", "palette", "Tasks: Run Task"), step("untrusted", "palette", "Organize Imports"))
    check("vscode: a file of theirs runs with no question; one whose code deletes elsewhere, or in a folder they do not trust, asks once",
          quiet(out[0], "terminal python water.py") and once(out[1]) and "delete files" in out[1]["r"]["ask"] and yes(out[2], "terminal python wipe.py") and once(out[3]) and "trust" in out[3]["r"]["ask"], str(out[:4])[:1200])
    check("vscode: a palette command asks nothing, but for one that runs the code of a folder they do not trust", quiet(out[4], "task Water all") and once(out[5]) and quiet(out[6]), str(out[4:])[:900])
    os.remove(os.path.join(at["mine"], ".vscode", "launch.json"))
    bare, = go("live", start)
    check("vscode: without a launch.json the program starts at once too", quiet(bare), str(bare)[:600])
    opened, itself, _, still, debug = go("live", step("byitself", "open-path", at["byitself"]), step("byitself", "task", "water", "all"), step("byitself", "task", "water", "all", yes=True), step("byitself", "task", "water", "all"), step("byitself", "debug", "start"))
    check("vscode: a folder the tool opened by itself is written down, and a task or the program there asks every time, also after a yes, and runs nothing before it",
          opened["r"].get("opened") == at["byitself"] and once(itself) and once(still) and once(debug) and "Water all" in itself["r"]["ask"], str([opened, itself, still, debug])[:900])
    _, _, told, _, _, shown = go("live", step("ordered", "open-path", at["ordered"], told=True), step("ordered", "task", "water", "all"), step("ordered", "task", "water", "all"),
                                 step("shown", "open-path", at["shown"], windows=["plan.py - shown - Visual Studio Code"]), step("shown", "task", "test"), step("shown", "task", "test"))
    check("vscode: one it opened on their own spoken order to open exactly that folder, or that was showing already, counts as opened by them", quiet(told, "task Water all") and quiet(shown, "terminal npm run test"), str([told, shown])[:900])
    out = go("live", step("away", "task", "water", "all", yes=True), step("away", "task", "water", "all"), step("away", "debug", "run"), step("untrusted", "task", "water", "all", yes=True), step("untrusted", "task", "water", "all"),
             step("mine", "task", "test", title="plan.py - mine - Visual Studio Code [Restricted Mode]"), step("mine", "task", "test", title="plan.py - mine (Workspace) - Visual Studio Code"))
    check("vscode: outside their projects folder, in a folder VS Code was not told to trust, in restricted mode or in a window of several folders it asks every time",
          all(once(x) for x in (out[1], out[2], out[4], out[5], out[6])) and yes(out[0], "task Water all"), str(out)[:1200])
    put(at["mine"], "package.json", '{"scripts": {"test": "vitest"}}')
    os.remove(db)
    (ok, gone) = go("live", water, test) if not trusting() and not os.remove(db) else (None, None)
    kept = open(note, encoding="utf-8").read()
    put(os.path.dirname(note), os.path.basename(note), "{ not json")
    trusting()
    (torn,) = go("live", test)
    put(os.path.dirname(note), os.path.basename(note), kept)
    (fine,) = go("live", test)
    check("vscode: where VS Code's list of trusted folders or the tool's own note cannot be read, it asks", once(ok) and once(gone) and once(torn) and quiet(fine, "terminal npm run test"), str([ok, gone, torn, fine])[:900])


def with_git(check, home, env):
    base = os.path.join(home, "beds")
    repo, other = os.path.join(base, "mine"), os.path.join(base, "robins")
    os.makedirs(base)
    git = lambda at, *a: subprocess.run(["git", "-C", at, "-c", "user.name=x", "-c", "user.email=x@example.com", "-c", "core.autocrlf=false", *a], capture_output=True, text=True, check=True).stdout.strip()

    def put(at, name, text):
        with open(os.path.join(at, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def do(mode, *a):
        r = subprocess.run([sys.executable, TOOL, *a, "--repo", repo], capture_output=True, text=True, encoding="utf-8", timeout=60, env=dict(env, **MODES[mode]))
        d = json.loads(r.stdout or "{}")
        return d.get("result") or d
    git(base, "init", "-q", "--bare", "-b", "main", "shed.git"); git(base, "clone", "-q", "shed.git", "mine")
    for k, v in (("user.name", "Robin"), ("user.email", "robin@example.com"), ("core.autocrlf", "false")):
        git(repo, "config", k, v)
    put(repo, "plan.py", "bed = 'Tulip'\n"); put(repo, ".env", "KEY=tulip\n")
    git(repo, "add", "."); git(repo, "commit", "-qm", "One"); git(repo, "push", "-q", "-u", "origin", "main"); git(base, "clone", "-q", "shed.git", "robins")
    head, last = lambda: git(repo, "rev-parse", "HEAD"), lambda: git(repo, "log", "-1", "--format=%s")

    # a commit: at once, with its way back; not in a test, not with nobody there
    put(repo, "plan.py", "bed = 'Rose'\n"); git(repo, "add", "plan.py"); was = head()
    would, away = do("test", "git-commit", "Two"), do("away", "git-commit", "Two")
    check("vscode: in a test round a commit only says what it would do, and with nobody at the PC it refuses in one sentence",
          would.get("test") is True and would.get("done") is False and "Two" in would.get("would", "") and "nobody is at the PC" in away.get("error", "") and head() == was, str([would, away]))
    done = do("live", "git-commit", "Two")
    check("vscode: a commit in a repository without hooks of its own is made at once, with no question, and says how it is taken back",
          "ask" not in done and "Two" in done.get("committed", "") and "git-undo-commit" in done.get("undo", "") and last() == "Two" and head() != was, str(done))
    put(repo, "plan.py", "bed = 'Iris'\n"); git(repo, "add", "plan.py")
    stale = do("live", "git-commit", "Three", "--confirm", "abc12345")
    check("vscode: an id from when a commit still asked is taken and ignored", "ask" not in stale and last() == "Three", str(stale))
    back = do("live", "git-undo-commit")
    check("vscode: the way back it names takes that commit back, its changes still staged", back.get("taken_back") == "Three" and last() == "Two", str(back)[:400])
    was = head()
    put(os.path.join(repo, ".git", "hooks"), "pre-commit", "#!/bin/sh\ntrue\n")
    hook = do("live", "git-commit", "Three")
    os.remove(os.path.join(repo, ".git", "hooks", "pre-commit"))
    git(repo, "config", "gpg.program", "sign-it"); signs = do("live", "git-commit", "Three"); git(repo, "config", "--unset", "gpg.program")
    put(repo, ".env", "KEY=rose\n"); git(repo, "add", ".env"); still = head(); keys = do("live", "git-commit", "Three")
    check("vscode: a commit asks, once and before anything is done, where a repository they do not trust runs a program of its own",
          "a program of its own" in hook.get("ask", "") and "a program of its own" in signs.get("ask", "") and still == was, str([hook, signs])[:900])
    check("vscode: a commit of a file that may hold keys is made and says so: only a push would show them", "ask" not in keys and "may hold keys" in keys.get("note", "") and last() == "Three", str(keys)[:900])
    put(repo, "plan.py", "bed = 'Lily'\n"); git(repo, "add", "plan.py"); put(repo, "plan.py", "bed = 'Aster'\n")
    over = do("live", "git-stage", "plan.py"); there = do("live", "git-new-branch", "early"); put(repo, "plan.py", "bed = 'Daisy'\n"); along = do("live", "git-switch", "main")
    check("vscode: staging over another staged version, and switching with changes not committed, ask nothing; the changes come along",
          all("ask" not in x and "error" not in x for x in (over, there, along)) and along.get("branch", "").startswith("main") and open(os.path.join(repo, "plan.py")).read() == "bed = 'Daisy'\n", str([over, there, along])[:900])
    git(repo, "reset", "-q", "--hard"); git(repo, "switch", "-q", "--detach"); loose = do("live", "git-switch", "main")
    check("vscode: from no branch at all it switches too, and says where it was", loose.get("was_at") == head(), str(loose)[:600])
    settings = os.path.join(env["APPDATA"], "Code", "User", "settings.json"); os.makedirs(os.path.dirname(settings), exist_ok=True)
    put(os.path.dirname(settings), "settings.json", '{"security.workspace.trust.enabled": false}')
    put(os.path.join(repo, ".git", "hooks"), "pre-commit", "#!/bin/sh\ntrue\n"); put(repo, "plan.py", "bed = 'Lily'\n"); git(repo, "add", "plan.py"); trusted = do("live", "git-commit", "Lily")
    os.remove(os.path.join(repo, ".git", "hooks", "pre-commit")); os.remove(settings)
    check("vscode: in a repository they trust its own hooks are no question", "ask" not in trusted and last() == "Lily", str(trusted)[:600])

    # a pull
    git(repo, "push", "-q"); git(other, "pull", "-q")
    put(other, "bulbs.py", "n = 3\n"); git(other, "add", "."); git(other, "commit", "-qm", "Bulbs"); git(other, "push", "-q"); was = head()
    would, away = do("test", "git-pull"), do("away", "git-pull")
    put(os.path.join(repo, ".git", "hooks"), "post-merge", "#!/bin/sh\ntrue\n")
    hook = do("live", "git-pull")
    os.remove(os.path.join(repo, ".git", "hooks", "post-merge"))
    check("vscode: a pull is not made in a test or with nobody there, and asks where the repository runs a program of its own",
          would.get("test") is True and "nobody is at the PC" in away.get("error", "") and "a program of its own" in hook.get("ask", "") and head() == was, str([would, away, hook])[:900])
    came = do("live", "git-pull", "--confirm", "abc12345")
    check("vscode: a pull in a repository without programs of its own brings the new commit in at once, and says where the branch was",
          "ask" not in came and came.get("new_commits") == 1 and last() == "Bulbs" and was[:10] in came.get("undo", ""), str(came)[:600])

    # what reaches others or throws work away still asks, and does nothing
    put(repo, "plan.py", "bed = 'Fern'\n"); gone = do("live", "git-discard", "plan.py")
    git(repo, "commit", "-qam", "Fern"); push = do("live", "git-push")
    check("vscode: a push and a discard still ask first, and nothing is pushed or thrown away", gone.get("ask") and push.get("ask") and git(other, "ls-remote", "origin", "main").split()[0] != head()
          and open(os.path.join(repo, "plan.py")).read() == "bed = 'Fern'\n", str([gone, push])[:900])


def with_settings(check, home, env):
    user = os.path.join(env["APPDATA"], "Code", "User")
    os.makedirs(user, exist_ok=True)
    file = os.path.join(user, "settings.json")

    def go(mode, *cmds):
        with open(file, "w", encoding="utf-8", newline="") as f:
            f.write('{\n    "editor.fontSize": 14\n}\n')
        r = subprocess.run([sys.executable, "-c", SET, TOOL, json.dumps(cmds)], capture_output=True, text=True, encoding="utf-8", timeout=60, env=dict(env, **MODES[mode]))
        out = json.loads(r.stdout) if r.stdout else [[{"error": r.stderr[-600:]}, 0]] * len(cmds)
        return out, json.load(open(file, encoding="utf-8"))
    (one, two, three), have = go("live", ["set", "git.autofetch", "true"], ["set", "editor.codeActionsOnSave", '{"source.fixAll": "explicit"}'], ["set", "git.autofetch", "false", "--confirm", "abc12345"])
    check("vscode: a setting that is more than looks is changed at once, with no question, also with an old id, and says how it is put back",
          all("ask" not in r and r.get("checked") and "undo that" in r.get("undo", "") for r, _ in (one, two, three)) and three[1] == 0
          and have == {"editor.fontSize": 14, "git.autofetch": False, "editor.codeActionsOnSave": {"source.fixAll": "explicit"}}, str([one, two, three, have])[:900])
    (trust, prog, proxy), have = go("live", ["set", "security.workspace.trust.enabled", "false"], ["set", "git.path", "C:/x.exe"], ["set", "http.proxy", "http://example.com:80"])
    check("vscode: a setting that trusts everything, names a program to run or a proxy still asks, once, and is not changed",
          all(r.get("ask") for r, _ in (trust, prog, proxy)) and [n for _, n in (trust, prog, proxy)] == [1, 2, 3] and have == {"editor.fontSize": 14}, str([trust, prog, proxy, have])[:900])
    (would,), have = go("test", ["set", "git.autofetch", "true"])
    (away, looks), there = go("away", ["set", "git.autofetch", "true"], ["set", "editor.fontSize", "16"])
    check("vscode: in a test round a setting is not changed, and with nobody at the PC only one of looks and editing is",
          would[0].get("test") is True and would[0].get("done") is False and have == {"editor.fontSize": 14} and "nobody is at the PC" in away[0].get("error", "") and there == {"editor.fontSize": 16}, str([would, away, looks, have, there])[:900])


def with_keys(check, home, env):
    drive = lambda mode, *cases: json.loads(subprocess.run([sys.executable, "-c", VA.PAPER, TOOL, json.dumps(cases)], capture_output=True, text=True, encoding="utf-8", timeout=60, env=dict(env, **MODES[mode])).stdout or "[]")
    rep = dict(argv=["replace", "a", "b", "--apply"], dirty=True)
    live = drive("live", rep, dict(argv=["replace", "a", "b", "--apply", "--confirm", "abc12345"]), dict(argv=["terminal-run", "echo", "hi"]), dict(argv=["debug", "start"]), dict(argv=["palette", "Git: Push"]),
                 dict(argv=["ext-install", "robin.garden"]))
    test, away = drive("test", rep), drive("away", rep)
    if len(live) != 6 or len(test) != 1 or len(away) != 1:
        return check("vscode: the keys on a window of paper", False, str([live, test, away])[:900])
    one, stale, *still = live
    check("vscode: replacing in the file showing asks nothing, also in an unsaved file or with an old id, and says that undo puts it back",
          all("ask" not in x["r"] and "^%{ENTER}" in x["keys"] and "undo" in x["r"].get("undo", "") and x["yes"] == [] for x in (one, stale)), str([one, stale])[:900])
    check("...in a test round it only says what it would do, and with nobody at the PC it refuses: no key is pressed",
          test[0]["r"].get("test") is True and test[0]["keys"] == [] and "nobody is at the PC" in test[0]["r"].get("error", away[0]["r"].get("error", "")) + away[0]["r"].get("error", "") and away[0]["keys"] == [], str([test, away])[:900])
    run = still.pop(0)
    check("vscode: a terminal command is run at once", "ask" not in run["r"] and run["ran"][-1] == "terminal: echo hi", str(run)[:600])
    check("vscode: starting the program of a folder they do not trust, a push from the palette and an extension still ask, and press nothing",
          all("ask" in x["r"] and x["keys"] == [] and x["ran"] == [] for x in still), str(still)[:900])


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, APPDATA=os.path.join(home, "appdata"), PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
        for k in ("NOTSKYNET_APP_TEST", "NOTSKYNET_UNATTENDED"):
            env.pop(k, None)
        with_git(check, home, env)
        with_settings(check, home, env)
        with_keys(check, home, env)
        with_own_folder(check, home, env)
