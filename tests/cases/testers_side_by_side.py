"""24 Dec 2026: several testers use a learnt app at once (onboard.py try). What a review of that found, before it was used:
a tool that takes hold of the screen while it is loaded, or waits for the app, never queued for the screen; files that
several testers write lost a finding; a dropped round could come back and block every later one; a slow command passed
because its last try had failed; a command that shows what is in a cart counted as only opening it."""
import json, os, subprocess, sys, tempfile, textwrap
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ONBOARD = os.path.join(ROOT, "app", "features", "abilities", "apps", "onboard.py")

COMMANDS = textwrap.dedent('''
    import ctypes, os, time
    HELD = ctypes.windll.user32 if os.environ.get("GHOST_EARLY") else None
    free = os.environ.get("NOTSKYNET_APP_NO_SCREEN") != "1"


    @cli.command("look", "what is in the shop (read-only)", safe=True, launch=False, example=[], args=[("--n", {"type": int, "default": 0})])
    def look(a):
        time.sleep(float(os.environ.get("GHOST_SLOW", "0")))
        return {"items": 2, "text": "one\u2028two", "screen_free": free}


    @cli.command("app", "asks the app (read-only)", safe=True, launch=False, example=[])
    def ask_app(a):
        with K._Lock(app.name, wait=20):
            return {"screen_free": free}


    @cli.command("office", "asks a program by COM (read-only)", safe=True, launch=False, example=[])
    def office(a):
        try:
            import win32com.client
        except ImportError:
            pass
        return {"screen_free": free}


    @cli.command("show-cart", "what is in the cart (read-only)", safe=True, launch=False, example=[])
    def show_cart(a):
        return {"items": []}


    if __name__ == "__main__":''')


def run(check):
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
        for k in ("NOTSKYNET_STATE", "NOTSKYNET_CONFIG", "NOTSKYNET_APP_TEST", "NOTSKYNET_APP_NO_SCREEN"):
            env.pop(k, None)

        def ob(*args, **more):
            r = subprocess.run([sys.executable, ONBOARD, *args], capture_output=True, text=True, env={**env, **more}, encoding="utf-8", timeout=170)
            try:
                return json.loads([l for l in r.stdout.split("\n") if l.strip()][-1])
            except Exception:
                return {"ok": None, "raw": (r.stdout + r.stderr)[-300:]}

        ob("scaffold", "ghost", "--name", "Ghost", "--process", "no-such-app-assistant.exe", "--launch", "exe:no-such-app-assistant.exe")
        cli = os.path.join(home, "brain", "abilities", "ghost", "ghost.py")
        code = open(cli, encoding="utf-8").read()
        open(cli, "w", encoding="utf-8").write(code.replace('\n\nif __name__ == "__main__":', COMMANDS))
        for source in ("docs", "people"):
            ob("feature", "ghost", "add", "see the shop", "see what is on sale", "ask the app", "ask the office", "see the cart", "--from", source)
        done = [ob("feature", "ghost", "cover", what, "--command", c) for what, c in (("see the shop", "look"), ("see what is on sale", "look"), ("ask the app", "app"), ("ask the office", "office"), ("see the cart", "show-cart"))]
        c = ob("check", "ghost")
        check("a command that tells what is there does it, though it is called show-", all(x.get("ok") for x in done) and c.get("ok") is True and not any("only opens" in t for t in c.get("todo", [])), f"{done} {c}"[:500])

        state = os.path.join(home, "state", "apps", "rounds"); f, opened = os.path.join(state, "ghost.json"), os.path.join(state, "open.json")
        load = lambda: json.load(open(f, encoding="utf-8"))
        b = ob("round-begin", "ghost")
        t = ob("try", "--as", "speed", "--for", "look: see the shop", "ghost.py", "look")
        check("a feature is taken as the brief lists it, and an answer with odd line ends is whole",
              t.get("worked") and "not_its_feature" not in t and t["answer"]["result"]["text"] == "one\u2028two" and not t["answer"]["result"]["screen_free"], str(t))
        w = ob("try", "--as", "speed", "--for", "see the moon", "ghost.py", "look")
        check("a feature it does not have is answered with those it has", w["not_its_feature"]["it has"] == ["see the shop", "see what is on sale"], str(w))
        h = ob("try", "--as", "speed", "ghost.py", "look", "--help")
        check("a command's help can be read", "[--n N]" in str((h.get("answer") or {}).get("result", {}).get("takes")), str(h))
        e = ob("try", "--as", "speed", "ghost.py", "look", GHOST_EARLY="1")
        check("a tool that takes hold of a window while it is loaded waits for the screen", e["answer"].get("result", {}).get("screen_free") is True, str(e))
        o = ob("try", "--as", "speed", "ghost.py", "office")
        check("and so does one that speaks to a program by COM", o["answer"].get("result", {}).get("screen_free") is True, str(o))
        hold = subprocess.Popen([sys.executable, "-c", "import appkit as K, time\nwith K._Lock('ghost'):\n print('held', flush=True); time.sleep(4)"], env=env, stdout=subprocess.PIPE, text=True)
        hold.stdout.readline()
        a = ob("try", "--as", "speed", "ghost.py", "app")
        hold.wait()
        check("what waits for the app waits in the queue for the screen, and gets its answer", a.get("worked") and a["answer"]["result"]["screen_free"], str(a))

        # many at once: nothing is lost
        def report(i):
            return ob("finding", "ghost", "add", f"thing number {i} is missing", "--kind", "gap", "--as", "gaps").get("ok") if i % 3 else ob("round-brief", "ghost", "--as", "errands").get("ok")
        with ThreadPoolExecutor(10) as pool:
            got = list(pool.map(report, range(60)))
        check("what many write and read at once is all there", all(got) and len(load()["rounds"][-1]["findings"]) == 40, f"{got.count(True)} {len(load()['rounds'][-1]['findings'])}")
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda i: ob("feature", "ghost", "add", f"wish {chr(97 + i)}", "--from", "people"), range(16)))
        m = json.load(open(os.path.join(os.path.dirname(cli), "features.json"), encoding="utf-8"))
        check("and so is what the scouts add", len(m["features"]) == 21, str(len(m["features"])))
        ob("feature", "ghost", "skip", "--like", "^wish ", "--why", "made up for this test, nobody does it")

        # a slow command whose last try failed is still slow
        st = load(); r = st["rounds"][-1]; r["findings"] = []
        r["tries"] = [{"cmd": "look", "by": "speed", "ms": 6000, "ok": True, "crowded": True, "again": [], "features": ["see the shop", "see what is on sale"]},
                      {"cmd": "look", "by": "speed", "ms": 90, "ok": False, "crowded": True, "again": ["--n", "x"], "features": []}] + [
                      {"cmd": c, "by": "speed", "ms": 90, "ok": True, "features": [w]} for c, w in (("app", "ask the app"), ("office", "ask the office"), ("show-cart", "see the cart"))]
        for x in r["testers"].values():
            x["done"] = 1
        json.dump(st, open(f, "w", encoding="utf-8"))
        e = ob("round-end", "ghost", GHOST_SLOW="5")
        check("a slow command does not pass because its last try failed", [x["command"] for x in e.get("findings", [])] == ["look"], str(e))
        ob("finding", "ghost", "reject", "1", "--note", "the shop takes that long itself")

        # what an interrupted or an older round leaves
        ob("round-begin", "ghost"); os.remove(opened)
        b = ob("round-begin", "ghost")
        check("a round that was dropped and came back does not block the next", b.get("ok") and b["round"] == 2, str(b))
        st = load(); st["rounds"][-1].pop("testers"); st["rounds"][-1]["angle"] = "features"
        json.dump(st, open(f, "w", encoding="utf-8"))
        said = [ob(*x) for x in (("round-brief", "ghost", "--as", "speed"), ("try", "--as", "speed", "ghost.py", "look"), ("round-end", "ghost"), ("finding", "ghost", "add", "something is missing here", "--kind", "gap", "--as", "gaps"))]
        check("a round an older version opened says how to go on", all("older version" in x.get("error", "") and "round-drop" in x.get("hint", "") for x in said) and "round-drop" in ob("rounds", "ghost")["next"], str(said))
        check("and is dropped", ob("round-drop", "ghost").get("ok") and ob("round-begin", "ghost").get("ok"))

        # 25 Dec 2026: `check --live` opened an app in the middle of another app's round
        c = ob("check", "ghost", "--live")
        check("a check on the real window waits for the round to end", not c.get("ok") and "is using the screen" in c.get("error", ""), str(c))
        c = ob("check", "ghost")
        check("one that needs no screen does not", "is using the screen" not in str(c) and "passed" in c, str(c))
