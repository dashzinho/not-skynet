"""29 Dec 2026: a source of the brain was a file and its name by hand in seven others. Now it is the file alone. A made-up one is
dropped into a throwaway copy of the program: it is listed, asked for in the window, read, taken back, closed to the assistant's
commands and watched; and it is gone with its file. One that lies in the person's folder is never one: he writes there himself."""
import json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SOURCE = '''"""The harbour's own list."""
from . import documents

NAME, PLACE, MINE = "boat-log", 5, "your boat log"
TITLE, THING = "From your boat log", "log"
DOWN, NONE = "the boat log cannot be read now", "There is no boat log."
WHAT, HELD, HOW = "What stands in the log.", "Nothing is left out.", {"once": "All of it, once.", "nightly": "What is new."}


def found():
    return ["made-up"]


def where(named):
    return "From: " + ", ".join(named)


def there(named):
    return {"a1": documents.Item("a1", 1.8e9, "1", "The log", "", "", None, NAME)} if "made-up" in named else {}


def whole():
    return True


def again(item):
    return item


def read(item):
    return "mark", {1: "The Kestrel was sold to Robin on 3 May 2026."}
'''
# (run in the copy, beside the brain's own tests: their made-up brain, window and reader)
TRY = r'''
import json, unittest
import test_sources
from test_lookup import fact
from brain import lookup, store


class Dropped(test_sources.Source):
    NAME = "boat-log"

    def test_it(self):
        out, before = {}, self.everything()
        state = lambda: json.loads(self.run_("sources", "documents", "--json", "state")[1])
        out["listed"] = [list(store.SOURCES), list(lookup.SOURCES), state()["others"].get("boat-log"), state()["names"]]
        self.answers = [fact("The Kestrel was sold to Robin on 3 May 2026.", "The Kestrel was sold to Robin on 3 May 2026.")]
        self.night(1)
        out["unasked"] = len(self.sent)
        out["no"] = [self.yes(says=False)[0], lookup.mode("boat-log")]
        code, _, shown = self.yes()
        self.go()
        out["read"] = [code, shown, len(self.sent), lookup.mode("boat-log"), self.body("from-your-boat-log"), state()["others"]["boat-log"]]
        out["back"] = [self.yes("remove")[0], self.everything() == before]
        print("OUT" + json.dumps(out))


unittest.main(argv=["x", "Dropped.test_it"])
'''
GUARD = "require('./app/core/engine/guard/guardcheck').check('.', (r) => console.log(JSON.stringify(r.changed)), (c, a, o, cb) => cb(null, '?? app/features/sources/boats.py\\n?? app/features/voice/x.py\\n'))"


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        copy, home = os.path.join(t, "copy"), os.path.join(t, "not-skynet-brain")
        for d in ("app/core", "app/gateway", "app/features/sources", "app/features/screen/os"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(copy, d), ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("NOTSKYNET_", "BRAIN_"))}
        env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", NOTSKYNET_ROOT=copy, NOTSKYNET_HOME=os.path.join(home, "self"), BRAIN_HOME=os.path.join(home, "wiki"),
                   PYTHONPATH=os.pathsep.join(os.path.join(copy, "app", "core", *p) for p in (("memory",), ("engine", "settings"))))
        os.makedirs(os.path.join(home, "wiki", "me")), os.makedirs(os.path.join(home, "self", "config"))
        with open(os.path.join(home, "self", "config", "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"brain": {"home": env["BRAIN_HOME"]}}, f)

        def py(code, cwd=copy, **more):
            return subprocess.run([sys.executable, "-c", code], cwd=cwd, env={**env, **more}, capture_output=True, text=True, encoding="utf-8", timeout=120)
        screen = f"import sys, json; sys.path.insert(0, {os.path.join(copy, 'app', 'features', 'screen', 'os')!r}); import server, reader; from brain import lookup; print(json.dumps([list(server.SOURCES), list(lookup.SOURCES), reader.FROM.get('boat-log')]))"

        def names():
            r = py(screen)
            return json.loads(r.stdout) if r.returncode == 0 else r.stderr[-600:]

        def judged(cmd):
            r = subprocess.run([sys.executable, os.path.join(copy, "app", "core", "engine", "guard", "guard.py")], input=json.dumps({"cwd": t, "tool_name": "Bash", "tool_input": {"command": cmd}}),
                               capture_output=True, text=True, encoding="utf-8", env={**env, "ASSISTANT": "1"}, timeout=60)
            return "That brain is only read" in r.stdout
        four = ["documents", "history", "calendar", "mail"]
        check("the names that stand in people's settings and on their pages are the same, in the same order", names() == [four, four, None], str(names()))

        # in every place the person's folder has, and with their folder as the one a command runs in
        for d in ("self", "self/sources", "self/abilities", "learning", "learning/sources", "state", "wiki", "sources"):
            os.makedirs(os.path.join(home, d), exist_ok=True)
            with open(os.path.join(home, d, "boats.py"), "w", encoding="utf-8") as f:
                f.write(SOURCE)
        r = py("from brain import lookup, store; print(list(store.SOURCES) == list(lookup.SOURCES), len(store.SOURCES))\ntry:\n    import brain.boats\nexcept ImportError:\n    print('not there')", os.path.join(home, "self"))
        check("a file in the person's folder is never a source, nor a part of the program", names() == [four, four, None] and r.stdout.split() == ["True", "4", "not", "there"], f"{names()} {r.stdout} {r.stderr[-300:]}")

        code = ('python -c "import brain.boats"', 'python -c "from brain import boats"')
        before = [judged(c) for c in code]
        for as_folder in (False, True):
            at = os.path.join(copy, "app", "features", "sources", *(("boats", "__init__.py") if as_folder else ("boats.py",)))
            os.makedirs(os.path.dirname(at), exist_ok=True)
            with open(at, "w", encoding="utf-8") as f:
                f.write(SOURCE.replace("from . ", "from .. ") if as_folder else SOURCE)
            what = "a folder" if as_folder else "one file"
            check(f"{what} dropped in is listed last, for the commands and for the screen, with its own name", names() == [[*four, "boat-log"], [*four, "boat-log"], "Your boat log"], str(names()))
            check(f"...and he cannot run its code by a command ({what})", not any(before) and all(judged(c) for c in code), str(before))
            tests = os.path.join(copy, "app", "core", "memory", "brain", "tests")
            with open(os.path.join(tests, "try_it.py"), "w", encoding="utf-8") as f:
                f.write(TRY)
            r = subprocess.run([sys.executable, "try_it.py"], cwd=tests, env={k: v for k, v in env.items() if not k.startswith(("NOTSKYNET_", "BRAIN_"))}, capture_output=True, text=True, encoding="utf-8", timeout=120)
            o = json.loads(next((line[3:] for line in r.stdout.splitlines() if line.startswith("OUT")), "{}"))
            why = json.dumps(o)[:900] + r.stderr[-900:]
            check(f"{what}: it is off until their yes in the window", o and o["listed"][2] == "" and o["listed"][3]["boat-log"] == "Boat log" and o["unasked"] == 0 and o["no"] == [1, ""], why)
            check(f"{what}: after it, it is read and stands on a page of its own", o and o["read"][0] == 0 and "May the brain read your boat log every night?" in o["read"][1] and "From: made-up" in o["read"][1]
                  and o["read"][2:4] == [1, "nightly"] and "Looked up by boat-log" in o["read"][4] and "Kestrel" in o["read"][4] and o["read"][5] == "nightly", why)
            check(f"{what}: and all of it can be taken back", o and o["back"] == [0, True], why)
            shutil.rmtree(os.path.dirname(at)) if as_folder else os.remove(at)
            check(f"{what}: gone again, it is nowhere", names() == [four, four, None] and not judged(code[0]), str(names()))

        # one that does not load, a helper that is not text, a copy with a point in its name: the rest goes on
        at = lambda *p: os.path.join(copy, "app", "features", "sources", *p)
        for name, text in (("boats.py", SOURCE.replace("from . import documents", "import nowhere_lib")), ("helper.py", b"# caf\xe9\n"), ("mail.bak.py", open(at("mail.py"), encoding="utf-8").read())):
            with open(at(name), "wb") as f:
                f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
        r = py("from brain import lookup, store; print(list(lookup.SOURCES), 'boat-log' in store.SOURCES); print(lookup.text()[1])")
        check("a source that does not load is left out and named, and the brain goes on", r.stdout.startswith(f"{four} True") and "your boat log cannot be read: its file does not load (ModuleNotFoundError)" in r.stdout, r.stdout + r.stderr[-500:])
        for name in ("boats.py", "helper.py", "mail.bak.py"):
            os.remove(at(name))

        # its file is gone, its lines still stand on a page that is not personal
        os.makedirs(os.path.join(home, "wiki", "topics"), exist_ok=True)
        with open(os.path.join(home, "wiki", "topics", "kestrel.md"), "w", encoding="utf-8") as f:
            f.write("---\ntype: topic\nsummary: A boat\nupdated: 2026-05-02\n---\n# Kestrel\n\nA boat.\n\n## Looked up: From your boat log\n\nLooked up by boat-log on 2026-05-03 10:00, not said by the person (ref 0123456789ab).\n\n- The Kestrel was sold to Robin.\n")
        with open(os.path.join(home, "learning", "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"sources": {"boat-log": "off"}}, f)
        r = py("from brain import search, store; print([p['personal'] for p in search.passages(store.pages()) if 'Robin' in p['text']], 'boat-log' in store.SOURCES)")
        check("what a source brought stays private when its file is gone", r.stdout.strip() == "[True] False", r.stdout + r.stderr[-500:])

        # git hides a folder of that name: it is named all the same
        shutil.copy(os.path.join(ROOT, ".gitignore"), copy)
        os.makedirs(at("model"))
        shutil.copy(at("documents.py"), at("model", "__init__.py"))
        git = lambda *a: subprocess.run(["git", "-C", copy, "-c", "user.name=t", "-c", "user.email=t@example.com", *a], capture_output=True, text=True)
        git("init", "-q"), git("add", "-A"), git("commit", "-qm", "x")
        r = subprocess.run(["node", "-e", "require('./app/core/engine/guard/guardcheck').check('.', (r) => console.log(JSON.stringify(r.changed)))"], cwd=copy, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        check("a folder that .gitignore covers is named at the start too, and nothing else", r.stdout.strip() in ('["app/features/sources/model/__init__.py"]', '["app/features/sources/model/"]'), r.stdout + r.stderr[-300:])
        r = subprocess.run(["node", "-e", GUARD], cwd=copy, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        check("one that no tested change brought is named at the start", r.stdout.strip() == '["app/features/sources/boats.py"]', r.stdout + r.stderr[-300:])

    # what documents.py says a source is, held against those there are
    folder, seen = os.path.join(ROOT, "app", "features", "sources"), {}
    for f in os.listdir(folder):
        if f.endswith(".py"):
            text = open(os.path.join(folder, f), encoding="utf-8").read()
            if re.search(r"(?m)^def there\(", text):
                seen[f] = re.findall(r'(?m)^NAME, PLACE, MINE = "([\w-]+)", (\d+), "your ', text)
    check("each file that offers something says its name and its place once, and no two the same", len(seen) >= 4 and all(len(v) == 1 for v in seen.values()) and len({v[0][0] for v in seen.values()}) == len({v[0][1] for v in seen.values()}) == len(seen), str(seen))
