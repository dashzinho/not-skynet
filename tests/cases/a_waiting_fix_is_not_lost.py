"""26 Dec 2026, two reviews of the record of fixes (evolve/fixes.py) on throwaway repositories. A run nobody attends could
merge a fix that waited, and the record said "they said yes to it"; a script could record a no; undoing an old merge
closed the new fix of the same problem; a second look at a fix took main's tests for its own and deleted its branch;
one test closed a fix that mended two things; a look that was cut off left a folder on no branch, and what was kept
there was on none; a no given a second time did not count; a damaged list lost a no. Here: each of those, the way it
was found."""
import importlib.util, json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EVOLVE = os.path.join(ROOT, "app", "core", "evolve")
spec = importlib.util.spec_from_file_location("only_fixes_that_wait", os.path.join(os.path.dirname(os.path.abspath(__file__)), "only_fixes_that_wait.py"))
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
offered = T.offered
REVIEW = {"NOTSKYNET_UNATTENDED": "1", "NOTSKYNET_SELF": "1"}
WORKER = {**REVIEW, "NOTSKYNET_WORKER": "7"}
# the real fixguard.py, run for the throwaway repository: only how the assistant did since a merge is made up
GUARD = """import importlib.util, sys
s = importlib.util.spec_from_file_location("the_real_one", %r)
G = importlib.util.module_from_spec(s); s.loader.exec_module(G)
G.rates = lambda *a: {"requests": 100, "corrections /100": 0, "door": open(G.ROOT + "/app/door.py", encoding="utf-8").read()}
sys.exit(G.merge(sys.argv[2]) if sys.argv[1] == "merge" else 2)
""" % os.path.join(EVOLVE, "fixguard.py")


class World(T.World):
    def __init__(self):
        super().__init__()
        # (the self-test that runs after a merge: it fails while the file `fails` is there)
        self.fails = os.path.join(self.t, "fails")
        self.on_main("app/core/evolve/fixguard.py", GUARD)
        with open(self.script, "w", encoding="utf-8") as f:
            f.write(T.CHANGE.replace("import notskynet_paths, change as C\n", "import notskynet_paths, change as C, fixguard as G\nC.P.PY = sys.executable\nG.rates = lambda *a: {\"requests\": 100, \"corrections /100\": 0}\n"))
        self.on_main("tests/selftest.py", f"import os, sys\nprint('3 passed, 0 failed')\nsys.exit(1 if os.path.exists({self.fails!r}) else 0)\n")
        self.record = os.path.join(self.home, "brain", "tracking", "fixes.json")
        self.open = os.path.join(self.home, "brain", "tracking", "open-items.json")
        self.where = lambda key: os.path.join(self.home, "state", "work", key)

    def merge(self, branch, **env):
        return self.py(os.path.join(self.repo, "app", "core", "evolve", "fixguard.py"), "merge", branch, **env).get("raw", "")

    def code(self, text, **env):
        p = os.path.join(self.t, "a_script.py")
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return self.py(p, **env)

    def of(self, key):
        return next((x for x in json.load(open(self.record, encoding="utf-8"))["fixes"] if x["key"] == key), {})

    def main_has(self, rel):
        return self.g("show", f"main:{rel}")


def run(check):
    # ---- nobody attends: no merge of what waits, no yes and no no ----
    w = World()
    b = w.fix("door-sticks", "door", "The door sticks when it is opened twice")["branch"]
    m1, m2 = w.merge(b, **REVIEW), w.merge(b, **WORKER)
    check("a run nobody attends does not merge a fix that waits, and it still waits",
          "Not merged" in m1 and "Not merged" in m2 and "old" in w.main_has("app/door.py") and offered(w.fixes("waiting")) == ["door-sticks"], f"{m1} | {m2}")
    w.change("start", "door-sticks", **REVIEW)
    f1, f2 = w.change("finish", "door-sticks", **REVIEW), w.change("finish", "door-sticks")
    check("...nor through finish: a fix that waits is kept, and merged on their yes",
          f1.get("ok") is False and f2.get("ok") is False and "fixguard.py merge" in f2.get("hint", "") and "old" in w.main_has("app/door.py"), f"{f1} {f2}")
    w.change("drop", "door-sticks")
    d = w.change("start", "radio-louder", **WORKER)
    w.write(d["folder"], "app/radio.py", "radio = 'louder'\n")
    r0 = w.change("finish", "radio-louder", **REVIEW)
    r1 = w.change("finish", "radio-louder", **WORKER)
    check("a change they gave a worker is still finished by it; the review merges nothing at all",
          r0.get("ok") is False and "louder" in w.main_has("app/radio.py") and r1.get("ok") is True, f"{r0} {r1}")
    no = w.code("import fixes, json\nprint(json.dumps(fixes.refuse('door-sticks', 'no')))", **REVIEW)
    re_ = w.code("import fixes, json\nprint(json.dumps(fixes.reopen('door-sticks', 'yes')))", **REVIEW)
    w.items("seen", "door-sticks", "The door sticks")
    cl = w.code("import openitems, json\nopenitems.refuse('door-sticks')\nprint(json.dumps(openitems.close('door-sticks', 'refused', 'no')))", **REVIEW)
    check("a script in such a run records no answer either", not any(x.get("ok") for x in (no, re_, cl)) and offered(w.fixes("waiting")) == ["door-sticks"] and len(w.items("list")["open"]) == 1, f"{no} {re_} {cl}")
    yes = w.merge(b)
    check("their yes merges it, and only then the record says so", "Merged" in yes and w.of("door-sticks").get("state") == "merged" and w.of("door-sticks").get("why") == "they said yes to it", yes)
    rows = w.code("import notskynet_paths, fixguard as G, json\nprint(json.dumps({'rows': G.load()}))").get("rows") or [{}]
    check("how it did before is measured before the merge, not by the merged program", "old" in rows[-1].get("baseline", {}).get("door", ""), str(rows)[:400])

    # ---- the guard: the files and the inline way ----
    probe = w.code("""import json, os, sys
sys.path.insert(0, %r)
import notskynet_paths as P, guard_unattended as G
f, o = P.data("fixes.json"), P.data("open-items.json")
bad = ["python -c \\"import fixes; fixes.refuse('door','no')\\"", "python -c \\"import json, openitems as o; o.close('a','refused')\\"", "python -c \\"from fixes import refuse; refuse('a')\\"",
       "echo x > " + P.fwd(f), "cp D:/made-up/x.json " + P.fwd(o), "python - <<'E'\\nimport sys, fixes\\nE"]
good = ["python app/core/evolve/fixes.py waiting", "python app/core/evolve/fixes.py night", 'python app/core/evolve/openitems.py seen door-sticks "It sticks" --evidence "3 fixes in a row"',
        'python app/core/evolve/change.py keep door-sticks --say "The door sticks" -m "from fixes of last week: hotfixes.json is not read"']
print(json.dumps({"write": [bool(G.write_reason(x)) for x in (f, o, f + ".tmp", P.data("notes.md"))], "bad": [bool(G.cmd_reason(c, s)) for c in bad for s in (True, False)], "good": [G.cmd_reason(c, True) for c in good]}))
""" % os.path.join(ROOT, "app", "core", "engine", "guard"), **REVIEW)
    check("the guard: such a run does not write the record of their answers, by hand or by inline code; the tools themselves stay open",
          probe.get("write") == [True, True, True, False] and all(probe.get("bad", [False])) and not any(probe.get("good", ["x"])), str(probe))

    # ---- what is merged is what was offered ----
    w = World()
    b = w.fix("door-sticks", "door", "The door sticks when it is opened twice")["branch"]
    d = w.change("start", "door-sticks")["folder"]
    w.write(d, "app/radio.py", "radio = 'untested'\n"); w.g("commit", "-qam", "one more", cwd=d)
    w.change("drop", "door-sticks")
    m = w.merge(b)
    check("a branch that is not what was tested is not merged on a yes to what was", "not what was tested" in m and "retest door-sticks" in m and "old" in w.main_has("app/radio.py"), m)

    # ---- undoing an old merge leaves the new fix alone ----
    w = World()
    w.fix("door-sticks", "door", "The door sticks when it is opened twice")
    x = w.of("door-sticks")
    old = "change/2026-12-23-door-sticks"
    w.g("branch", "-m", x["branch"], old); x["branch"] = old
    json.dump({"fixes": [x], "apart": []}, open(w.record, "w", encoding="utf-8"))
    w.merge(old); w.change("drop", "door-sticks")
    d = w.change("start", "door-sticks")["folder"]
    w.write(d, "app/lamp.py", "lamp = 'mended for the door'\n"); w.change("keep", "door-sticks", "--say", "The door sticks again")
    rows = [json.loads(l) for l in open(os.path.join(w.home, *w.code("import json, notskynet_paths as P\nprint(json.dumps({'p': P.data('merges.jsonl')}))")["p"].replace(os.sep, "/").split("/home/")[-1].split("/")), encoding="utf-8")]
    undo = w.code("""import json, time
import notskynet_paths, fixguard as G
rows = G.load()
for r in rows: r["t"] = int(time.time()) - 30 * 3600; r["baseline"] = {"requests": 100, "corrections /100": 0}
G.save(rows)
G.rates = lambda *a: {"requests": 100, "corrections /100": 40}
G.check()
""").get("raw", "")
    check("undoing an older merge does not close the new fix of the same problem", len(rows) == 1 and "Rolled back" in undo and offered(w.fixes("waiting")) + [y["key"] for y in w.fixes("waiting").get("not_offered_test_again_first", [])] == ["door-sticks"], f"{undo} {w.fixes('waiting')}")

    # ---- a second look at a fix that brought no test: main's tests are not its own ----
    w = World()
    w.fix("lamp-dim", "lamp", "The lamp is dim")
    w.on_main("tests/cases/unrelated.py", "passes = lambda d: True\n"); w.on_main("app/lamp.py", "bulb = 'new'\nlamp = 'old'\n")
    w.on_main("app/lamp.py", "lamp = 'old'\n")
    w.on_main("app/lamp.py", "lamp = 'old'\n\n\n\n\nbulb = 'new'\n")
    for _ in range(2):
        r = w.change("retest", "lamp-dim", **REVIEW)
        if "by hand" in r.get("error", ""):
            f = w.where("lamp-dim"); w.g("merge", "-q", "main", cwd=f); w.write(f, "app/lamp.py", "lamp = 'mended'\n\n\n\n\nbulb = 'new'\n"); w.g("commit", "-qam", "together", cwd=f)
    check("looked at twice, a fix with no test of its own is never closed for a test of main's", r.get("solved") is False and w.of("lamp-dim").get("state") == "waiting" and w.of("lamp-dim")["branch"] in w.branches(), str(r))

    # ---- one test, two things mended ----
    w = World()
    d = w.change("start", "door-and-lamp")["folder"]
    w.write(d, "app/lamp.py", "lamp = 'mended'\n")
    w.fix("door-and-lamp", "door", "The door sticks and the lamp is dim", test="door_opens_twice")
    b = w.of("door-and-lamp")["branch"]
    w.on_main("app/door.py", "door = 'mended'\n")
    r = w.change("retest", "door-and-lamp", **REVIEW)
    check("its test passes on main, and main never touched the other file it mends: not closed, and that file is named",
          r.get("solved") is False and r.get("not_changed_on_main") == ["app/lamp.py"] and b in w.branches() and w.of("door-and-lamp")["state"] == "waiting", str(r))
    check("...the look left its folder on its branch, and no folder of its own behind",
          w.g("rev-parse", "--abbrev-ref", "HEAD", cwd=w.where("door-and-lamp")) == b and sorted(os.listdir(os.path.dirname(w.where("x")))) == ["door-and-lamp"], str(os.listdir(os.path.dirname(w.where("x")))))
    s, dr = w.fixes("solved", "door-and-lamp", "the lamp is thrown out"), w.change("drop", "door-and-lamp", **REVIEW)
    kept = dr.get("copy") or ""
    check("a fix that is closed and dropped leaves a copy of what it changed, and the record says where",
          dr.get("ok") is True and b not in w.branches() and os.path.isfile(kept) and "+lamp = 'mended'" in open(kept, encoding="utf-8").read() and w.of("door-and-lamp").get("copy") == kept, f"{s} {dr}")

    # ---- a folder left on no branch ----
    w = World()
    b = w.fix("lamp-dim", "lamp", "The lamp is dim")["branch"]
    d = w.change("start", "lamp-dim")["folder"]
    w.g("checkout", "-q", "--detach", "main", cwd=d); w.write(d, "app/kettle.py", "kettle = 'new'\n")
    k = w.change("keep", "lamp-dim")
    check("a folder on no branch is not kept: nothing would hold the commit", k.get("ok") is False and "not on a branch" in k.get("error", "") and w.of("lamp-dim")["branch"] == b and os.path.isdir(d), str(k))
    s = w.change("start", "lamp-dim")
    check("...start puts it back on the branch that waits, with its edits", s.get("branch") == b and "kettle.py" in w.g("status", "--porcelain", cwd=d), str(s))
    k = w.change("keep", "lamp-dim")
    check("...and then it is kept", k.get("ok") is True and w.of("lamp-dim")["branch"] == b and offered(w.fixes("waiting")) == ["lamp-dim"], str(k))

    # ---- a no given again, after one was taken back ----
    w = World()
    w.items("seen", "lamp-hums", "The lamp hums at night")
    w.fix("lamp-hums", "lamp", "The lamp hums at night")
    w.fixes("refuse", "lamp-hums", "no"); w.change("drop", "lamp-hums"); w.fixes("reopen", "lamp-hums", "after all")
    again = w.change("start", "lamp-hums"); w.write(again.get("folder", w.t), "app/lamp.py", "lamp = 'quiet'\n"); w.change("keep", "lamp-hums", "--say", "The lamp hums at night")
    was = offered(w.fixes("waiting"))
    c = w.items("close", "lamp-hums", "--how", "refused", "no, leave it")
    check("a second no, given through the open item, counts like the first", was == ["lamp-hums"] and c.get("ok") is True and offered(w.fixes("waiting")) == [] and w.change("start", "lamp-hums").get("ok") is False, f"{was} {c}")
    w.fixes("night", **REVIEW)
    check("...and the night writes it on the record of fixes", w.of("lamp-hums").get("state") == "refused" and "leave it" in w.of("lamp-hums").get("why", ""), str(w.of("lamp-hums")))

    # ---- the list of open items is damaged ----
    whole = open(w.open, encoding="utf-8").read()
    w.fix("kettle-late", "kettle", "The kettle comes on ten minutes late"); w.fix("door-sticks", "door", "The door sticks when it is opened twice")
    open(w.open, "w", encoding="utf-8").write(whole[:40])
    n1, n2 = w.fixes("refuse", "radio-loud", "no"), w.fixes("refuse", "kettle-late", "not now, never")
    check("a no given while the list is damaged is recorded, and that is said",
          n1.get("ok") is True and n2.get("ok") is True and "could not be updated" in n1.get("note", "") and w.of("radio-loud").get("state") == w.of("kettle-late").get("state") == "refused" and open(w.open, encoding="utf-8").read() == whole[:40], f"{n1} {n2}")
    t = w.fixes("reopen", "kettle-late", "after all")
    check("...one is not taken back while it cannot be read", t.get("ok") is False and "not taken back" in t.get("error", "") and w.of("kettle-late")["state"] == "refused", str(t))
    w.items("list")                                        # (moves it aside and begins a new list)
    g, s = w.fixes("waiting"), w.change("start", "something-new")
    check("until someone has looked at the damaged copy nothing is offered or begun, and why is said", g.get("ok") is False and "unreadable" in g.get("error", "") and s.get("ok") is False, f"{g} {s}")
    for x in os.listdir(os.path.dirname(w.open)):
        if ".unreadable-" in x:
            os.remove(os.path.join(os.path.dirname(w.open), x))
    check("...and the no that stood in it is not lost", w.change("start", "lamp-hums").get("ok") is False and offered(w.fixes("waiting")) == ["door-sticks"], str(w.fixes("waiting")))

    # ---- a merge that is still being tested, and one that fails ----
    w = World()
    b = w.fix("door-sticks", "door", "The door sticks when it is opened twice")["branch"]
    before = w.g("rev-parse", "main")
    w.g("merge", "-q", "--no-ff", "--no-edit", b)
    lock = os.path.join(w.home, "state", "merge.lock")
    json.dump({"pid": os.getpid(), "t": int(time.time())}, open(lock, "w"))
    n = w.fixes("night", **REVIEW)
    check("while a merge is being tested the night leaves its fix alone", n.get("closed") == [] and n.get("being_merged") and w.of("door-sticks")["state"] == "waiting", str(n))
    os.remove(lock)
    w.fixes("night", **REVIEW); closed = w.of("door-sticks")["state"]
    w.g("reset", "-q", "--hard", before)
    n = w.fixes("night", **REVIEW)
    check("closed as in main, and main put back since: it waits again", closed == "closed" and offered(w.fixes("waiting")) == ["door-sticks"], str(n))
    open(w.fails, "w").close()
    m = w.merge(b)
    check("a merge whose self-test fails leaves the fix waiting", "Main is back where it was" in m and w.g("rev-parse", "main") == before and offered(w.fixes("waiting")) == ["door-sticks"], m)

    # ---- several wait, and one gets its yes ----
    w = World()
    w.on_main("docs/DETAILS.md", "".join(f"line {i}\n" for i in range(40)))
    for i, (key, thing) in enumerate((("door-sticks", "door"), ("lamp-dim", "lamp"), ("kettle-late", "kettle"))):
        d = w.change("start", key)["folder"]
        w.write(d, "docs/DETAILS.md", "".join(f"line {j}{' about it' if j == 5 + 15 * i else ''}\n" for j in range(40)))
        w.fix(key, thing, f"The {thing} does not do what it should")
    w.merge(w.of("door-sticks")["branch"])
    o = w.fixes("waiting")
    check("after a yes to one, the others that only share a document with it are still offered", offered(o) == ["lamp-dim", "kettle-late"], str(o))
    check("...and the next yes merges too", "Merged" in w.merge(w.of("lamp-dim")["branch"]) and "mended" in w.main_has("app/lamp.py"), "")
    w.on_main("app/kettle.py", "kettle = 'other'\n")
    o = w.fixes("waiting")
    check("with one that has to be tested again it is not said that there is none", offered(o) == [] and "tested again" in o.get("say", ""), str(o))
