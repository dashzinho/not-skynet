"""21 Nov 2026: learnt apps (app/features/abilities/apps, the onboard-app skill) are CLIs on app/features/abilities/apps/appkit.py. What every one of
them can count on: exactly one line of JSON per run whatever happens (done, refused, bad arguments, a bug, a hang), a
timeout so a stuck app never freezes Assistant, one command per app at a time, a run log the nightly repair reads, and
the onboarding tools (scaffold, check) refusing what is not finished. Uses an app that is not running, so nothing
opens on screen."""
import json, os, subprocess, sys, tempfile, textwrap, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CLI = textwrap.dedent('''
    import time
    import appkit as K
    app = K.App("ghost", process="no-such-app-assistant.exe", launch=[])
    cli = K.Cli(app, __file__, timeout=4)

    @cli.command("hello", "a read", safe=True, launch=False, example=["x"], args=[("who", {})])
    def hello(a):
        return {"hi": a.who}

    @cli.command("turn", "one of two", launch=False, args=[("what", {"nargs": "+"}), ("state", {"choices": ["on", "off"]}), ("--for", {"type": int, "help": "minutes"})])
    def turn(a):
        return {"state": a.state}

    @cli.command("with-way-back", "notes it itself", launch=False)
    def with_way_back(a):
        import os, sys, notskynet_paths as P
        sys.path.insert(0, os.path.join(P.ABILITIES, "pc")); import undo
        undo.note("command", "the ghost", run=["x.py"])
        return {"ok": 1}

    @cli.command("ask", "asks first", launch=False)
    def ask(a):
        return {"prepared": "id"}

    @cli.command("plan", "says what it would do", launch=False)
    def plan(a):
        return {"plan": 1, "nothing_changed_yet": "say what would change"}

    @cli.command("undo", "takes back its own last thing", launch=False)
    def undo_(a):
        return {"back": 1}

    @cli.command("refuse", "the app says no", launch=False)
    def refuse(a):
        raise K.AppError("no such playlist", hint="list them first", seen=["Liked songs"])

    @cli.command("bug", "a bug in the CLI", launch=False)
    def bug(a):
        return 1 / 0

    @cli.command("hang", "a stuck app", launch=False)
    def hang(a):
        time.sleep(30)

    @cli.command("slow", "holds the app for a moment")
    def slow(a):
        time.sleep(1.5)
        return {"done": time.time()}

    @cli.command("noisy", "prints by mistake", launch=False)
    def noisy(a):
        print("stray output")
        return {"ok": 1}

    if __name__ == "__main__":
        cli.run()
''')


def run(check):
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        env.pop("NOTSKYNET_STATE", None); env.pop("NOTSKYNET_CONFIG", None)
        d = os.path.join(home, "brain", "abilities", "ghost"); os.makedirs(d)
        f = os.path.join(d, "ghost.py")
        open(f, "w", encoding="utf-8").write(CLI)
        open(os.path.join(d, "selectors.json"), "w").write("{}")

        def call(*args, timeout=30):
            r = subprocess.run([sys.executable, f, *args], capture_output=True, text=True, env=env, encoding="utf-8", timeout=timeout)
            lines = [l for l in r.stdout.splitlines() if l.strip()]
            try:
                return r.returncode, json.loads(lines[-1]), len(lines)
            except Exception:
                return r.returncode, None, len(lines)

        code, o, n = call("hello", "you")
        check("a command answers one line of JSON", code == 0 and n == 1 and o and o["ok"] and o["result"] == {"hi": "you"}, str(o))
        code, o, _ = call("refuse")
        check("an app refusal is ok:false with its hint and what was there", code == 1 and o and not o["ok"] and o.get("hint") and o.get("seen"), str(o))
        code, o, _ = call("bug")
        check("a bug is ok:false (code 4), never a traceback", code == 4 and o and not o["ok"] and "ZeroDivision" in o["error"], str(o))
        t = time.time(); code, o, _ = call("hang")
        check("a stuck command times out with an answer", code == 3 and o and "timed out" in o["error"] and time.time() - t < 15, str(o))
        code, o, _ = call("nope")
        check("an unknown command is refused properly", code == 2 and o and not o["ok"] and "commands" in o.get("hint", ""), str(o))
        code, o, _ = call("hello")
        check("missing arguments are refused properly", code == 2 and o and not o["ok"], str(o))
        code, o, _ = call("turn", "secretword")
        check("a missing value is named, with the choices there are", code == 2 and o and "on|off" in o["hint"] and "[--for FOR]" in o["hint"] and "required" in o["error"], str(o))
        code, o, _ = call("turn", "x", "on", "--secretword")
        check("...and what was typed stays out of the run log", code == 2 and o and "secretword" in o["error"] and not any(
            "secretword" in open(os.path.join(b, x), encoding="utf-8", errors="replace").read() for b, _, fs in os.walk(home) for x in fs), str(o))
        code, o, n = call("turn", "--help")
        check("--help of a command is one line of JSON too", code == 0 and n == 1 and o and o["ok"] and o["result"]["about"] == {"--for": "minutes"}, str(o))
        f2 = os.path.join(d, "ghost_app.py")                      # (25 Dec 2026: an app called nvidia-app sent people to nvidia-app.py; its file is nvidia_app.py)
        open(f2, "w", encoding="utf-8").write(CLI.replace('K.App("ghost"', 'K.App("ghost-app"'))
        r = subprocess.run([sys.executable, f2, "hello"], capture_output=True, text=True, env=env, encoding="utf-8", timeout=30)
        check("the hint names the file that is really there", "ghost_app.py hello WHO" in r.stdout, r.stdout[-300:])
        code, o, _ = call("slow")
        check("a command that needs the app says it is not running (and cannot start)", code == 1 and o and "not running" in o["error"], str(o))
        code, o, _ = call("status")
        check("status works with the app closed", code == 0 and o and o["result"]["running"] is False, str(o))
        code, o, _ = call("commands")
        names = [c["name"] for c in (o or {}).get("result", [])]
        check("commands lists its own and the built-in ones", {"hello", "refuse", "status", "tree", "probe-selectors"} <= set(names), str(names))
        log = os.path.join(home, "state", "apps", "ghost.jsonl")
        rows = [json.loads(l) for l in open(log, encoding="utf-8")] if os.path.exists(log) else []
        check("every run is logged for the nightly repair", sum(1 for r in rows if "cmd" in r and "ok" in r) >= 8, str(len(rows)))

        # one command per app at a time: two runs holding the app's lock never overlap
        hold = ("import appkit as K, time, sys\n"
                "with K._Lock('ghost'):\n"
                "    a = time.time(); time.sleep(1.0); b = time.time()\n"
                "print(a, b)\n")
        ps = [subprocess.Popen([sys.executable, "-c", hold], stdout=subprocess.PIPE, text=True, env=env) for _ in range(2)]
        spans = sorted(tuple(map(float, p.communicate(timeout=30)[0].split())) for p in ps)
        check("two commands for the same app never interleave", len(spans) == 2 and spans[1][0] >= spans[0][1] - 0.05, str(spans))

        # the onboarding tools: scaffold writes a whole ability; check refuses one with no commands of its own
        ob = os.path.join(ROOT, "app", "features", "abilities", "apps", "onboard.py")
        r = subprocess.run([sys.executable, ob, "scaffold", "ghost-two", "--name", "Ghost Two", "--process", "no-such-app-assistant.exe"],
                           capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
        o = json.loads(r.stdout.strip().splitlines()[-1])
        g2 = os.path.join(home, "brain", "abilities", "ghost-two")
        check("scaffold writes a whole ability", o["ok"] and all(os.path.exists(os.path.join(g2, x)) for x in
              ("ghost_two.py", "selectors.json", "ability.json", "SKILL.md", "NOTES.md")), str(o))
        # (23 Dec 2026: a scaffold with no command of its own was on from its first second, and the instructions said to
        # use it instead of screenshots; one stayed like that for a month)
        off = json.load(open(os.path.join(g2, "ability.json"), encoding="utf-8"))["default"]
        r = subprocess.run([sys.executable, ob, "scaffold", "ghost-two", "--name", "Ghost Two", "--process", "x.exe"],
                           capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
        check("scaffold never overwrites an app already learnt", '"ok": false' in r.stdout, r.stdout[-200:])
        r = subprocess.run([sys.executable, ob, "scaffold", "pc", "--name", "PC", "--process", "x.exe"],
                           capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
        check("scaffold refuses a product ability's name", '"ok": false' in r.stdout, r.stdout[-200:])
        r = subprocess.run([sys.executable, ob, "check", "ghost-two"], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)
        o = json.loads(r.stdout.strip().splitlines()[-1])
        check("an app with no commands of its own is not learnt yet", not o["ok"] and any("no commands" in p for p in o["problems"]), str(o))
        cli2 = os.path.join(g2, "ghost_two.py")
        s = open(cli2, encoding="utf-8").read().replace('\nif __name__ == "__main__":',
            '\n@cli.command("ping", "a read", safe=True, launch=False, example=[])\ndef ping(a):\n    return "pong"\n\n\nif __name__ == "__main__":')
        open(cli2, "w", encoding="utf-8").write(s)
        for step in (["feature", "ghost-two", "add", "answer a ping", "--from", "docs"], ["feature", "ghost-two", "add", "answer a ping", "--from", "people"], ["feature", "ghost-two", "cover", "answer a ping", "--command", "ping"]):
            subprocess.run([sys.executable, ob, *step], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)   # its feature map (tests/cases/whole_app.py)
        r = subprocess.run([sys.executable, ob, "check", "ghost-two"], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)
        o = json.loads(r.stdout.strip().splitlines()[-1])
        check("with a command of its own it passes the check", o["ok"], str(o))
        m = json.load(open(os.path.join(g2, "ability.json"), encoding="utf-8"))
        check("...and is marked verified", bool(m.get("app", {}).get("verified")), str(m.get("app")))
        json.dump({**m, "default": False}, open(os.path.join(g2, "ability.json"), "w", encoding="utf-8"))
        subprocess.run([sys.executable, ob, "check", "ghost-two"], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)
        check("a new app is off until its first check passes; switched off later, a check leaves it off",
              off is False and m["default"] is True and json.load(open(os.path.join(g2, "ability.json"), encoding="utf-8"))["default"] is False, f"{off} {m['default']}")
        open(cli2, "a", encoding="utf-8").write("\nPATH = r'" + os.path.expanduser("~") + "\\Documents'\n")
        r = subprocess.run([sys.executable, ob, "check", "ghost-two"], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)
        o = json.loads(r.stdout.strip().splitlines()[-1])
        check("a CLI that names his own folder fails the check", not o["ok"] and any("personal folder" in p for p in o["problems"]), str(o))

    # 25 Dec 2026: "undo that" after a learnt app's change took back something older, because the app had noted nothing
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        for k in ("NOTSKYNET_STATE", "NOTSKYNET_CONFIG", "NOTSKYNET_APP_TEST"):
            env.pop(k, None)
        d = os.path.join(home, "brain", "abilities", "ghost"); os.makedirs(d)
        f = os.path.join(d, "ghost.py")
        open(f, "w", encoding="utf-8").write(CLI)

        def noted(*args, **more):
            subprocess.run([sys.executable, f, *args], capture_output=True, env={**env, **more}, timeout=30)
            try:
                return [json.loads(x) for x in open(os.path.join(home, "state", "logs", "undo.jsonl"), encoding="utf-8")]
            except OSError:
                return []
        quiet = [len(noted(*a)) for a in (["hello", "you"], ["refuse"], ["ask"], ["plan"], ["undo"], ["turn"])] + [len(noted("noisy", NOTSKYNET_APP_TEST="1"))]
        check("a look, a refusal, a question, a preview, an undo and a test leave no note for \"undo that\"", quiet == [0] * 7, str(quiet))
        n = noted("turn", "lamp", "on")
        check("a change without a way back is noted as such, so an older thing is not taken back for it", len(n) == 1 and n[0]["kind"] == "final" and "Ghost (turn)" in n[0]["what"], str(n))
        n = noted("with-way-back")
        check("a command that notes its own way back gets no second note", len(n) == 2 and n[1]["kind"] == "command", str(n))

    # the fast window check and the window capture (no app opened: the test's own console host / any visible window)
    code = ("import appkit as K, json, ctypes, psutil\n"
            "print(json.dumps({'none': K.top_windows([]), 'ghost': K.top_windows([99999999]),\n"
            "  'img': K.window_image(0) is None}))\n")
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            o = None
        check("the fast window check finds nothing for no process, and a bad window gives no picture",
              o is not None and o["none"] == [] and o["ghost"] == [] and o["img"], (r.stdout + r.stderr)[-300:])

    # a screenshot that shows nothing says why (locked PC, a black screen) instead of passing as 'nothing there'
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "abilities", "pc"))
    try:
        import importlib, screen as S
        from PIL import Image
        importlib.reload(S)
        S.locked = lambda: False
        two = Image.new("RGB", (3840, 1080)); two.paste((90, 90, 90), (1920, 0, 3840, 1080))
        check("a black half of a two-screen picture is named", "left screen came out all black" in S.black_note(two), S.black_note(two))
        check("a normal picture gets no note", S.black_note(Image.new("RGB", (1920, 1080), (90, 90, 90))) == "", "")
        S.locked = lambda: True
        check("a locked PC is said plainly", "locked" in S.black_note(two), "")
    finally:
        sys.path.pop(0)
    ob_src = open(os.path.join(ROOT, "app", "features", "abilities", "apps", "onboard.py"), encoding="utf-8").read()
    check("the probe knows WebView2 apps (their page is invisible to UI Automation)", "WebView2" in ob_src and '"webview2"' in ob_src, "")
