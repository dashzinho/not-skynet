"""29 Dec 2026: the product is a few folders (app/core, app/features, app/gateway; docs/ARCHITECTURE.md). An instance made
before that has the old places in what he wrote for himself: they are rewritten once, and nothing of his own is."""
import json, os, subprocess, tempfile, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    app = os.path.join(ROOT, "app")
    # (by git: a PC that ran the version before has what Python kept in the old folders until the next start)
    listed = subprocess.run(["git", "ls-files", "app", "brain", "abilities"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60).stdout.split("\n")
    have = {"/".join(f.split("/")[:2]) for f in listed if f.count("/") > (1 if f.startswith("app/") else 0)}
    depth = [f for f in listed if re.match(r"app/core/[^/]+$|app/core/(?:engine|memory)/[^/]+$|app/gateway/[^/]+$", f)]
    check("the app is three folders and no more", have in ({"app/core", "app/features", "app/gateway"}, set()), str(have))
    check("no file lies loose in the core, its engine, its memory or the gateway", not depth, str(depth))
    core = {f.split("/")[2] for f in listed if f.startswith("app/core/")}
    check("the core is its engine, its mind, its memory and how it changes itself", core in ({"engine", "mind", "memory", "evolve"}, set()), str(core))
    kept = {f.split("/")[3] for f in listed if f.startswith("app/core/memory/")}
    check("its memory is what looks, what learns, what writes, the record, and the way in", kept in ({"brain", "learn", "read", "record", "write"}, set()), str(kept))
    # one package from several folders: the first of two files with one name would win without a word
    import collections
    say = "import json, sys, brain, notskynet_paths as P; print(json.dumps([[str(d) for d in brain.PARTS], P.WIKI_PARTS, sorted(brain.files()), [d for d in sys.path if d in brain.__path__[1:]]]))"
    r = subprocess.run([__import__("sys").executable, "-c", say], cwd=tempfile.gettempdir(), env={**os.environ, "NOTSKYNET_ROOT": ROOT, "PYTHONPATH": os.pathsep.join((os.path.join(app, "core", "memory"), os.path.join(app, "core", "engine", "settings")))}, capture_output=True, text=True, encoding="utf-8", timeout=60)
    parts, theirs, files, flat = json.loads(r.stdout or "[[], [], [], []]")
    js = json.loads(subprocess.run(["node", "-p", "JSON.stringify(require('./app/core/engine/settings/paths').WIKI_PARTS)"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60).stdout or "[]")
    same = lambda ds: [os.path.normcase(os.path.abspath(d)) for d in ds]
    check("the brain's program, the app and the guards name the same parts of it", len(parts) == 6 and same(parts) == same(theirs) == same(js), f"{parts} {theirs} {js} {r.stderr[-300:]}")
    names = collections.Counter(f for d in [os.path.join(app, "core", "memory", "brain"), *parts] for f in os.listdir(d) if f.endswith(".py"))
    check("no two files of it have one name", len(names) > 30 and max(names.values()) == 1 and {"store.py", "links.py", "tools/not_skynet.py", "__main__.py"} <= set(files), str([n for n, k in names.items() if k > 1]))
    check("none of its parts is on Python's own path, where the record's files have the same names", len(parts) == 6 and not flat, str(flat))
    pth = "const P = require('./app/core/engine/settings/paths'), fs = require('fs'); fs.realpathSync = (p) => p; fs.existsSync = () => true; fs.readFileSync = () => ''; fs.writeFileSync = (f, t) => process.stdout.write(t); P.installPython();"
    r = subprocess.run(["node", "-e", pth], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    check("the app tells its Python where the core and the program of the pages are", r.stdout.split("\n")[:3] == [os.path.join(ROOT, "app", "core", "engine", "settings"), os.path.join(ROOT, "app", "features", "abilities", "apps"), os.path.join(ROOT, "app", "core", "memory")] and 'f"{SETUP}\\n{APPS}\\n{WIKI}\\n"' in open(os.path.join(app, "core", "engine", "settings", "notskynet_paths.py"), encoding="utf-8").read(), r.stdout + r.stderr[-300:])
    js = "const P = require('./app/core/engine/settings/paths'), fs = require('fs'); console.log(JSON.stringify(Object.fromEntries(['CORE','WIKI','MIND','RUNS','GUARD','PLUGS','SETUP','EVOLVE','RECORD','MODELS','PRESENCE','REMINDERS','APPS','ACT','STARTER','EARS','VOICE','SCREEN','WEB','ABILITIES'].map((k) => [k, fs.existsSync(P[k])]))))"
    py = "import os, json, notskynet_paths as P; print(json.dumps({k: os.path.isdir(getattr(P, k)) for k in ('CORE','WIKI','MIND','RUNS','GUARD','PLUGS','SETUP','EVOLVE','RECORD','MODELS','PRESENCE','REMINDERS','APPS','ACT','STARTER','EARS','VOICE','SCREEN','ABILITIES')}))"
    home = tempfile.mkdtemp(prefix="assistant-folders-")
    env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings"), "PYTHONUTF8": "1"}
    import sys
    for what, cmd in (("Node", ["node", "-e", js]), ("Python", [sys.executable, "-c", py])):
        r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        o = json.loads(r.stdout or "{}")
        check(f"{what} finds every part where it is", len(o) >= 9 and all(o.values()), r.stdout + r.stderr[-300:])

    # what the installers, the starter and the exe's builder name is there (nothing else runs an install of the wiki alone)
    named, gone = 0, []
    for f in ("install.ps1", "uninstall.ps1", "get.ps1", "start.vbs", "setup/build.cmd", "app/core/engine/run/restart.ps1", "app/core/engine/run/home.ps1", "app/features/models/claude-code/speak.ps1", "app/features/models/claude-code/stop.ps1", ".github/workflows/install.yml", ".github/workflows/test.yml"):
        for p in re.findall(r"(?<![\w/])app(?:[\\/][\w.-]+)+\.\w+", open(os.path.join(ROOT, f), encoding="utf-8").read()):
            if (f, p) == ("get.ps1", "app\\core\\product.json"):       # (how an install of before 29 Dec 2026 is known)
                continue
            named += 1
            if not os.path.exists(os.path.join(ROOT, *re.split(r"[\\/]", p))):
                gone.append(f"{f}: {p}")
        gone += [f"{f}: {p}" for p in re.findall(r"(?<![\w\\/-])(?:brain|abilities)[\\/][\w\\/.-]+\.\w+", open(os.path.join(ROOT, f), encoding="utf-8").read())]
    check("every file an installer names is where it says", named > 15 and not gone, f"{named} {gone}")

    def put(rel, text):
        f = os.path.join(home, *rel.split("/")); os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-8", newline="") as h:
            h.write(text)
    get = lambda rel: open(os.path.join(home, *rel.split("/")), encoding="utf-8", newline="").read()
    put("config/instance.json", json.dumps({"version": 4}))
    put("brain/skills/mine/SKILL.md", "PY {PRODUCT}/app/routine/agenda.py refresh; {PRODUCT}/app/core/change.py; {PRODUCT}\\app\\mind\\desk.py; {PRODUCT}/abilities/pc/pcctl.py; {BRAIN}/abilities/tea/tea.py; my app/mind map\r\n")
    put("brain/abilities/tea/tea.py", 'X = os.path.join(P.ROOT, "abilities", "trains", "trains.py"); Y = os.path.join(P.ROOT, "app", "mind", "x.py"); W = os.path.join(P.APP, "routine", "remind.py"); V = os.path.join(P.CORE, "x.py"); Z = os.path.join(P.BRAIN, "abilities", "tea")\n')
    put("brain/abilities/tea/more.py", 'A = f"{P.ROOT}/app/core/routine/remind.py", os.path.join(P.ROOT, "app/core/routine/remind.py"), os.path.join(P.APP, "core/consent.py"), f"{P.APP}/core/consent.py", os.path.join(P.ROOT, "seed", "brain"), "{PRODUCT}/app/core/mind/codex/"\n')
    put("config/schedule.json", json.dumps([{"command": "PY {PRODUCT}/app/memory/day.py"}]))
    put("brain/raw/2026-12-01.jsonl", '{"text": "{PRODUCT}/app/mind/x"}\n')
    put("brain/BRAIN.md", "Forget with `app/memory/forget.py`, check with `app/core/doctor.py`; brain/raw is the record\n")
    put("brain/tracking/fixes.json", json.dumps({"fixes": [{"files": ["app/mind/replies.js", "app/mind/gate.js", "brain/store.py", "abilities/pc/dock.py", "app/core/main.js"]}]}))
    put("state/logs/undo.jsonl", json.dumps({"run": ["abilities\\spotify\\spotify.py", "play"]}) + "\n" + json.dumps({"run": ["..\\.notskynet\\brain\\abilities\\tea\\tea.py"]}) + "\n")
    prod = os.path.join(tempfile.mkdtemp(prefix="assistant-folders-p-"), "Old Helper")
    for f in ("app/mind/__pycache__/a.pyc", "app/engines/voice/mine.py", "app/engines/voice/__pycache__/b.pyc", "brain/venv/keep.txt", "abilities/pc/__pycache__/c.pyc", "app/screen/theirs.txt"):
        os.makedirs(os.path.dirname(os.path.join(prod, f)), exist_ok=True); open(os.path.join(prod, f), "w").close()
    put("brain/notes/own.md", f"{prod}/abilities/pc/pcctl.py and D:/made-up/app/mind/x\n")
    run_it = f"const P = require('./app/core/engine/settings/paths'), I = require('./app/core/engine/run/instance'), path = require('path'), ROOT = {json.dumps(prod)}; I.ensure({{ ...P, ROOT, FEATURES: path.join(ROOT, 'app', 'features'), PY: 'none' }}, () => {{}});"
    for _ in range(2):          # (a second start changes nothing more)
        r = subprocess.run(["node", "-e", run_it], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
    check("what his own skill says about the product's tools is rewritten, his own places and other words are not", get("brain/skills/mine/SKILL.md") ==
          "PY {PRODUCT}/app/features/presence/agenda.py refresh; {PRODUCT}/app/core/evolve/change.py; {PRODUCT}\\app\\core\\mind\\desk.py; {PRODUCT}/app/features/abilities/pc/pcctl.py; {BRAIN}/abilities/tea/tea.py; my app/mind map\r\n", get("brain/skills/mine/SKILL.md") + r.stderr[-300:])
    check("...so is a tool he wrote, and what is planned", get("brain/abilities/tea/tea.py") == 'X = os.path.join(P.ABILITIES, "trains", "trains.py"); Y = os.path.join(P.APP, "core", "mind", "x.py"); W = os.path.join(P.APP, "features", "reminders", "remind.py"); V = os.path.join(P.CORE, "x.py"); Z = os.path.join(P.BRAIN, "abilities", "tea")\n'
          and "{PRODUCT}/app/core/memory/record/day.py" in get("config/schedule.json"), get("brain/abilities/tea/tea.py") + get("config/schedule.json"))
    check("...also a path in one string, a harness's folder and what a new instance starts with", get("brain/abilities/tea/more.py") ==
          'A = f"{P.ROOT}/app/features/reminders/remind.py", os.path.join(P.ROOT, "app/features/reminders/remind.py"), os.path.join(P.APP, "core", "engine", "guard", "consent.py"), f"{P.APP}/core/engine/guard/consent.py", os.path.join(P.STARTER, "brain"), "{PRODUCT}/app/features/models/codex/"\n', get("brain/abilities/tea/more.py"))
    check("the record of what was said stays as it was said, and it is done once", "{PRODUCT}/app/mind/x" in get("brain/raw/2026-12-01.jsonl") and json.loads(get("config/instance.json"))["version"] == 7, get("config/instance.json"))
    check("the lists that name the product's files from its folder follow, and his own places in them do not", get("brain/BRAIN.md") == "Forget with `app/core/memory/record/forget.py`, check with `app/core/engine/run/doctor.py`; brain/raw is the record\n"
          and json.loads(get("brain/tracking/fixes.json"))["fixes"][0]["files"] == ["app/core/mind/replies.js", "app/gateway/act/gate.js", "app/core/memory/read/store.py", "app/features/abilities/pc/dock.py", "app/core/engine/run/main.js"]
          and [json.loads(x)["run"][0] for x in get("state/logs/undo.jsonl").split("\n")[:2]] == ["app\\features\\abilities\\spotify\\spotify.py", "..\\.notskynet\\brain\\abilities\\tea\\tea.py"], get("brain/BRAIN.md") + get("brain/tracking/fixes.json") + get("state/logs/undo.jsonl"))
    check("a product folder of another name is known by it, somebody else's app is not", get("brain/notes/own.md") == f"{prod}/app/features/abilities/pc/pcctl.py and D:/made-up/app/mind/x\n", get("brain/notes/own.md"))
    left = sorted(os.path.relpath(os.path.join(d, f), prod).replace(os.sep, "/") for d, _, fs in os.walk(prod) for f in fs)
    check("an engine they added moves along, what Python kept is gone, and nothing of theirs is", left == ["app/features/engines/voice/mine.py", "app/screen/theirs.txt", "brain/venv/keep.txt"] and not os.path.isdir(os.path.join(prod, "app", "mind")) and not os.path.isdir(os.path.join(prod, "abilities")), str(left))

    # an instance of the version just before: app/wiki, which went into the core's memory
    put("config/instance.json", json.dumps({"version": 6}))
    put("brain/abilities/tea/six.py", 'A = os.path.join(P.WIKI, "brain", "store.py"), "{PRODUCT}/app/wiki/brain/links.py", "{PRODUCT}/app/wiki/brain/tests/test_shape.py", "{PRODUCT}/app/wiki", "{PRODUCT}/app/core/evolve/change.py", "D:/made-up/app/wiki/brain/store.py"\n')
    for f in ("app/wiki/brain/__pycache__/d.pyc", "app/wiki/brain/tests/__pycache__/e.pyc"):
        os.makedirs(os.path.dirname(os.path.join(prod, f)), exist_ok=True); open(os.path.join(prod, f), "w").close()
    r = subprocess.run(["node", "-e", run_it], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
    check("from the version before too: what he wrote about app/wiki says the new places, and that folder is gone", json.loads(get("config/instance.json"))["version"] == 7 and not os.path.exists(os.path.join(prod, "app", "wiki")) and get("brain/abilities/tea/six.py") ==
          'A = os.path.join(P.APP, "core", "memory", "read", "store.py"), "{PRODUCT}/app/core/memory/learn/links.py", "{PRODUCT}/app/core/memory/brain/tests/test_shape.py", "{PRODUCT}/app/core/memory", "{PRODUCT}/app/core/evolve/change.py", "D:/made-up/app/wiki/brain/store.py"\n', get("brain/abilities/tea/six.py") + r.stderr[-300:])

    # what ends the app by its command line knows the one it is started with, and the one of before the folders moved
    begin = re.search(r'\\(app\\[\w\\]+main\.js)', open(os.path.join(ROOT, "start.vbs"), encoding="utf-8").read())[1]
    ends = [re.search(r'rx\.app\.\S*?main\\\.js', open(os.path.join(ROOT, *f), encoding="utf-8-sig").read().replace('rx + r"', "rx"))[0][2:] for f in (("app", "core", "engine", "run", "restart.ps1"), ("app", "features", "screen", "tray.pyw"))]
    check("a restart and Quit find the app also when its own note of where it runs is gone", all(re.search(e, f"node \"C:\\x\\{p}\"") for e in ends for p in (begin, "app\\core\\main.js", "app\\main.js")), f"{begin} {ends}")

    # the guards, at the new places
    env2 = {k: v for k, v in env.items() if k != "PYTHONPATH"}
    def judged(cmd):
        r = subprocess.run([sys.executable, os.path.join(app, "core", "engine", "guard", "guard.py")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}), capture_output=True, text=True, encoding="utf-8",
                           env={**env, "ASSISTANT": "1", "NOTSKYNET_ROOT": ROOT}, timeout=60)
        return "\"deny\"" in r.stdout
    r_ = ROOT.replace("\\", "/")
    check("a delete in the wiki's code or a shipped ability is not his own to do", all(judged(f"cd {r_}/{d} && rm x.py") for d in ("app/core/memory/brain", "app/core/memory/read", "app/features/abilities/pc", "app/gateway/act", "app/core/memory/write", "app/core/memory/learn", "app/features/sources")), "")
    code = f"import sys; sys.path.insert(0, {os.path.join(app, 'core', 'engine', 'guard')!r}); import os; os.environ['USERPROFILE'] = os.environ['HOME'] = os.path.dirname({ROOT!r}); import notskynet_paths; import changegate as G; print(bool(G.product_write('rm ~/' + os.path.basename({ROOT!r}) + '/app/core/memory/write/keys.py')), bool(G.product_write('rm ~/other/x.py')))"
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    check("the product is known when it is said from the home folder", r.stdout.split() == ["True", "False"], r.stdout + r.stderr[-300:])
    r = subprocess.run([sys.executable, "-c", "import appkit, sys; print(appkit.__file__)"], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=home,
                       env={**env, "PYTHONPATH": subprocess.run(["node", "-p", "require('./app/core/engine/settings/paths').env().PYTHONPATH"], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60).stdout.strip()})
    check("an ability of his that begins with import appkit finds it", "apps" in r.stdout, r.stdout + r.stderr[-300:])
    import importlib, fixguard
    check("a rate is blamed on the core's own files and the mind, not on a routine or the memory", [fixguard._in(f, fixguard.CAN_MOVE["Claude errors /100"]) for f in ("app/core/engine/run/main.js", "app/core/mind/a.js", "app/features/presence/watch.py", "app/core/memory/record/day.py")] == [True, True, False, False], "")
    bare = "import sys, os; print(os.path.isfile(os.path.join(os.path.dirname(sys.argv[1]), 'settings', 'notskynet_paths.py')))"
    cg = open(os.path.join(app, "features", "models", "codex", "guard.py"), encoding="utf-8").read()
    check("Codex's guard finds the paths by itself", "\"settings\"), env.get(" in cg and subprocess.run([sys.executable, "-c", bare, os.path.join(app, "core", "engine", "guard")], capture_output=True, text=True).stdout.strip() == "True", "")
