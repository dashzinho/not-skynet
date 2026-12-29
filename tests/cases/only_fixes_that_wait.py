"""26 Dec 2026: asked for an episode, he spoke first of three fixes "waiting" since the nights before. One had been live
for two days (merged from another branch, its test under another name), one had been refused five days earlier (the no
was kept under another key), and his own note said "not re-tested" while he called them tested. What waited stood only as
sentences in that note. Now there is one record (evolve/fixes.py), looked at in git each time it is read. Here, on
throwaway repositories: that morning's three cases, and one fix that really waits; a no that stays a no; tidying up that
is never a no and never deletes a fix that waits."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CORE = os.path.join(ROOT, "app", "core", "engine", "settings")
EVOLVE = os.path.join(ROOT, "app", "core", "evolve")
SETUP = os.path.join(ROOT, "app", "core", "engine", "settings")

# change.py on a throwaway repository: its own self-test is a stand-in (what it answers is in the file `verdict`), and
# a worktree gets no venv and no links
CHANGE = r"""
import json, os, sys
import notskynet_paths, change as C
C.own_venv = lambda d: None
C.LINKED = ()
real = C.selftest
def stand_in(name, only=()):
    if only:
        d = C.folder(name)
        g = {}
        ok = True
        for f in only:
            exec(open(os.path.join(d, f), encoding="utf-8").read(), g)
            ok = ok and g["passes"](d)
        return ok, ("1 passed, 0 failed" if ok else "0 passed, 1 failed"), []
    ran = os.path.join(os.path.dirname(C.MAIN), "ran"); open(ran, "a").write("x")
    return True, "12 passed, 0 failed", []
C.selftest = stand_in
try:
    sys.exit(C.main(sys.argv[1:]))
except (RuntimeError, C.F.Unreadable) as e:                 # (as change.py answers when it is run by itself)
    print(json.dumps({"ok": False, "error": str(e)})); sys.exit(1)
"""


class World:
    def __init__(self, developer=True):
        self.t = tempfile.mkdtemp(prefix="assistant-fixes-")
        self.repo, self.home = os.path.join(self.t, "repo"), os.path.join(self.t, "home")
        os.makedirs(self.repo); os.makedirs(os.path.join(self.home, "config")); os.makedirs(os.path.join(self.home, "brain", "tracking"))
        with open(os.path.join(self.home, "config", "settings.json"), "w") as f:
            json.dump({"developer": developer}, f)
        self.g("init", "-q", "-b", "main"); self.g("config", "user.email", "t@example.com"); self.g("config", "user.name", "t"); self.g("config", "core.autocrlf", "false")
        for n in ("door", "lamp", "kettle", "radio"):
            self.write(self.repo, f"app/{n}.py", f"{n} = 'old'\n")
        # (where an instance file lives is read from the product folder, which is this one here)
        self.write(self.repo, "app/core/engine/settings/layout.json", open(os.path.join(SETUP, "layout.json"), encoding="utf-8").read())
        self.g("add", "-A"); self.g("commit", "-q", "-m", "start")
        self.script = os.path.join(self.t, "on_a_throwaway.py")
        with open(self.script, "w", encoding="utf-8") as f:
            f.write(CHANGE)

    def g(self, *a, cwd=None):
        return subprocess.run(["git", "-C", cwd or self.repo, *a], capture_output=True, text=True, encoding="utf-8").stdout.strip()

    def write(self, d, rel, text):
        p = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def py(self, script, *a, **env):
        e = {k: v for k, v in os.environ.items() if k not in ("NOTSKYNET_UNATTENDED", "NOTSKYNET_SELF")}
        e.update(NOTSKYNET_ROOT=self.repo, NOTSKYNET_HOME=self.home, PYTHONPATH=CORE, PYTHONIOENCODING="utf-8", **env)
        r = subprocess.run([sys.executable, script, *a], capture_output=True, text=True, encoding="utf-8", env=e, timeout=120)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            return {"raw": (r.stdout + r.stderr)[-500:]}

    change = lambda self, *a, **k: self.py(self.script, *a, **k)
    fixes = lambda self, *a, **k: self.py(os.path.join(EVOLVE, "fixes.py"), *a, **k)
    items = lambda self, *a, **k: self.py(os.path.join(EVOLVE, "openitems.py"), *a, **k)
    branches = lambda self: self.g("branch", "--format=%(refname:short)").split()

    def fix(self, key, thing, says, test=None, extra=()):
        """A fix made and kept the way the review does it."""
        d = self.change("start", key).get("folder")
        if not d:
            return {"ok": False, "start": True}
        self.write(d, f"app/{thing}.py", f"{thing} = 'mended'\n")
        if test:
            self.write(d, f"tests/cases/{test}.py", f"passes = lambda d: 'mended' in open(d + '/app/{thing}.py').read()\n")
        return self.change("keep", key, "--say", says, *extra)

    def on_main(self, rel, text):
        self.write(self.repo, rel, text)
        self.g("add", "-A"); self.g("commit", "-q", "-m", "somebody else's change")


def offered(r):
    return [x["key"] for x in r.get("waiting", [])]


def run(check):
    # ---- a fix that really waits is offered ----
    w = World()
    empty = w.fixes("waiting")
    check("with no record yet nothing waits, and that is said", empty.get("ok") is True and offered(empty) == [] and empty.get("say") == "No fix is waiting for an answer.", str(empty))
    k = w.fix("door-sticks", "door", "The door sticks when it is opened twice", test="door_opens_twice")
    now = w.fixes("waiting")
    check("a kept fix is on record and offered, with the plain sentence about its problem", k.get("ok") is True and offered(now) == ["door-sticks"] and "The door sticks when it is opened twice." in now["say"], f"{k} {now}")
    branch = k.get("branch", "")
    check("...its folder is gone and its branch is not", not os.path.isdir(os.path.join(w.home, "state", "work", "door-sticks")) and branch in w.branches(), str(w.branches()))
    w.on_main("app/radio.py", "radio = 'louder'\n")
    check("...a change of main to other files does not take the offer away", offered(w.fixes("waiting")) == ["door-sticks"], str(w.fixes("waiting")))

    # ---- tidying up is not a no, and deletes nothing that waits ----
    d = w.change("drop", "door-sticks")
    check("drop on a fix that waits refuses, and its branch stays", d.get("ok") is False and d.get("kept") == branch and branch in w.branches(), str(d))
    w.change("start", "door-sticks")
    d2 = w.change("drop", "door-sticks")
    check("...also when a folder of it was left: the folder goes, the branch and the offer stay",
          not os.path.isdir(os.path.join(w.home, "state", "work", "door-sticks")) and branch in w.branches() and offered(w.fixes("waiting")) == ["door-sticks"], str(d2))
    d3 = w.change("drop", "door-sticks", "--force", NOTSKYNET_UNATTENDED="1", NOTSKYNET_SELF="1")
    check("...a run nobody attends cannot force it either", d3.get("ok") is False and branch in w.branches(), str(d3))
    old = w.change("start", "nightly")
    check("a change named after the night it is made in is refused: one change per problem", old.get("ok") is False and "one change per problem" in old.get("error", ""), str(old))

    # ---- (1) solved meanwhile under another branch and another test's name ----
    w.on_main("app/door.py", "door = 'mended'\n")
    w.on_main("tests/cases/any_door.py", "passes = lambda d: True\n")
    n1 = w.fixes("waiting")
    check("main changed the file since the test: not offered, to be tested again first, and why",
          offered(n1) == [] and n1.get("not_offered_test_again_first", [{}])[0].get("why") == "main has changed since its test: app/door.py", str(n1))
    ran = len(open(os.path.join(w.t, "ran")).read())
    r = w.change("retest", "door-sticks", NOTSKYNET_UNATTENDED="1", NOTSKYNET_SELF="1")
    check("...tested again: its own test passes on main without it, so it is closed as solved, its branch gone, with no whole self-test",
          r.get("solved") is True and branch not in w.branches() and offered(w.fixes("waiting")) == [] and len(open(os.path.join(w.t, "ran")).read()) == ran, str(r))
    st = w.fixes("list")["fixes"][0]
    check("...and the record says why, and does not call it a no", st["state"] == "closed" and "main does it already" in st["why"], str(st))

    # ---- (2) main moved on, the problem is still there: brought up to date, kept again, offered again ----
    w.fix("lamp-flickers", "lamp", "The lamp flickers after an hour", test="lamp_steady")
    d = w.change("start", "kettle-late").get("folder")
    w.write(d, "app/kettle.py", "kettle = 'old'\nwater = 'mended'\n"); w.write(d, "tests/cases/kettle_on_time.py", "passes = lambda d: 'water' in open(d + '/app/kettle.py').read()\n")
    w.change("keep", "kettle-late", "--say", "The kettle comes on ten minutes late")
    w.on_main("app/kettle.py", "steam = 'new'\nkettle = 'old'\n")
    both = w.fixes("waiting")
    r = w.change("retest", "kettle-late")
    check("a fix main has overtaken is held back alone, and put together with main by hand when the same lines changed",
          offered(both) == ["lamp-flickers"] and (r.get("solved") is False or "by hand" in r.get("error", "")), f"{both} {r}")
    f = r.get("folder") or os.path.join(w.home, "state", "work", "kettle-late")
    if not r.get("ok"):
        w.g("merge", "-q", "main", cwd=f)
        w.write(f, "app/kettle.py", "steam = 'new'\nkettle = 'old'\nwater = 'mended'\n")
    k2 = w.change("keep", "kettle-late")
    check("...kept again it is offered again, in the words it had", k2.get("ok") is True and sorted(offered(w.fixes("waiting"))) == ["kettle-late", "lamp-flickers"], f"{k2} {w.fixes('waiting')}")

    # ---- the branch deleted by hand ----
    lamp = next(x["branch"] for x in w.fixes("waiting")["waiting"] if x["key"] == "lamp-flickers")
    w.g("branch", "-D", lamp)
    n2, night = w.fixes("waiting"), w.fixes("night", NOTSKYNET_UNATTENDED="1", NOTSKYNET_SELF="1")
    check("a fix whose branch is gone is not offered, and the night closes it with the reason",
          "lamp-flickers" not in offered(n2) and any(x["key"] == "lamp-flickers" and "no longer there" in x["why"] for x in night.get("closed", [])), f"{n2} {night}")
    # an old branch nobody put on record
    w.g("branch", "change/2026-12-01-nightly")
    check("a branch with no record is never offered", offered(w.fixes("waiting")) == ["kettle-late"], str(w.fixes("waiting")))
    # merged by hand
    kb = w.fixes("waiting")["waiting"][0]["branch"]
    w.g("merge", "-q", "--no-ff", "--no-edit", kb)
    check("what is in main already is not offered", offered(w.fixes("waiting")) == [] and w.fixes("night")["closed"] == [{"key": "kettle-late", "why": "it is in main"}], str(w.fixes("list")))

    # ---- (3) a no, kept under another key ----
    v = World()
    v.items("seen", "speaker-spike", "The radio restarts while it learns a station", "--needs", "him")
    items = os.path.join(v.home, "brain", "tracking", "open-items.json")
    rows = json.load(open(items, encoding="utf-8"))
    rows[0].update(status="closed", closed="2026-12-01", how="dropped")             # (as the days before the record wrote a no)
    json.dump(rows, open(items, "w", encoding="utf-8"))
    k = v.fix("learn-heartbeat", "radio", "The radio restarts while it learns a station")
    check("a problem they refused under another key is not kept as a new fix: it says which no, and asks what is different",
          k.get("ok") is False and "speaker-spike" in k.get("error", "") and offered(v.fixes("waiting")) == [], str(k))
    k = v.change("keep", "learn-heartbeat", "--say", "Something else entirely", "--item", "speaker-spike")
    check("...and linked to that open item it is refused for certain", k.get("ok") is False and "said no" in k.get("error", ""), str(k))
    s = v.items("seen", "speaker-spike", "It came back", NOTSKYNET_UNATTENDED="1")
    check("a refused problem seen again is counted, never opened again", s.get("ok") is True and s.get("refused") and s.get("due") is False and v.items("list")["open"] == [], str(s))
    v.items("seen", "other", "another problem"); v.items("close", "other", "--how", "fixed")
    check("...nor forgotten with the old ones", any(x["key"] == "speaker-spike" for x in json.load(open(items, encoding="utf-8"))), "")
    v.change("drop", "learn-heartbeat")

    # a no to a fix: final under its key, its branch, and (as a suspicion) under another name with the same file
    a = v.fix("lamp-hums", "lamp", "The lamp hums at night")
    un = v.fixes("refuse", "lamp-hums", "no", NOTSKYNET_UNATTENDED="1", NOTSKYNET_SELF="1")
    ua = v.items("close", "speaker-spike", "--how", "refused", NOTSKYNET_UNATTENDED="1")
    check("a run nobody attends can record neither a yes nor a no", un.get("ok") is False and ua.get("ok") is False and offered(v.fixes("waiting")) == ["lamp-hums"], f"{un} {ua}")
    no = v.fixes("refuse", "lamp-hums", "leave the lamp alone")
    check("their no takes the offer away and closes the open item with it", no.get("ok") is True and offered(v.fixes("waiting")) == [] and v.items("seen", "lamp-hums", "").get("refused"), str(no))
    check("...the same key cannot be begun again", v.change("start", "lamp-hums").get("ok") is False and "said no" in v.change("start", "lamp-hums").get("error", ""), str(v.change("start", "lamp-hums")))
    dr = v.change("drop", "lamp-hums")
    check("...its branch is then dropped like any other, and the no stays", dr.get("ok") is True and a.get("branch") not in v.branches() and v.fixes("list")["fixes"][0]["state"] == "refused", str(dr))
    v.g("branch", "change/2026-12-02-lamp-hums")
    m = v.py(os.path.join(EVOLVE, "fixguard.py"), "merge", "change/2026-12-02-lamp-hums")
    check("...nor is a branch of that name merged, by whoever asks", "Not merged: they said no" in m.get("raw", ""), str(m))
    b = v.fix("evening-noise", "lamp", "A sound comes from the ceiling")
    check("under another name with a file in common it is held until someone says what is different", b.get("ok") is False and "'lamp-hums'" in b.get("error", ""), str(b))
    v.fixes("apart", "evening-noise", "lamp-hums", "that was the hum of the bulb, this is the fan")
    b = v.change("keep", "evening-noise", "--say", "A sound comes from the ceiling")
    o = v.fixes("waiting")
    check("...and then the offer says so, for them to judge", b.get("ok") is True and o["waiting"][0].get("not_the_refused") == {"lamp-hums": "that was the hum of the bulb, this is the fan"}, str(o))
    # refused AFTER another fix of the same thing was kept
    v.fix("door-a", "door", "The door squeaks"); v.fix("door-b", "door", "Someone hears the hinge")
    v.fixes("refuse", "door-a")
    check("a no holds back a second fix that waits and may be the same problem", "door-b" not in offered(v.fixes("waiting")), str(v.fixes("waiting")))
    re_ = v.fixes("reopen", "door-a", "I want it after all")
    check("only they take a no back: then it can be made again, and is not offered as it was", re_.get("ok") is True and "door-a" not in offered(v.fixes("waiting")) and v.items("seen", "door-a", "").get("refused") is None, str(re_))

    # ---- what a sentence may say, what cannot be read ----
    v.change("start", "kettle-x"); c = v.change("keep", "kettle-x", "--say", "The kettle fix was tested and is waiting for a yes")
    check("the sentence of a fix claims no state", c.get("ok") is False and "looked up" in c.get("error", ""), str(c))
    c = v.items("seen", "keep-them", "Shall I keep the two terminal fixes?", "--needs", "him")
    rows = json.load(open(items, encoding="utf-8")) + [{"key": "old-offer", "problem": "Keep the two terminal fixes from last night", "status": "open", "needs_him": True, "nights": ["2026-12-20"], "first": "2026-12-20"}]
    json.dump(rows, open(items, "w", encoding="utf-8"))
    due = [x["key"] for x in v.items("due")["due"]]
    check("an open item is a problem, never the offer of a fix: a new one is refused, an old one is not put to them", c.get("ok") is False and "old-offer" not in due, f"{c} {due}")
    rec = os.path.join(v.home, "brain", "tracking", "fixes.json")
    whole = open(rec, encoding="utf-8").read()
    open(rec, "w", encoding="utf-8").write(whole[:80])
    bad, kept = v.fixes("waiting"), v.change("drop", "evening-noise")
    check("a record that cannot be read offers nothing, says so, and nothing is deleted or written over because of it",
          bad.get("ok") is False and bad.get("waiting") == [] and "cannot read" in bad.get("say", "") and kept.get("ok") is False and any("evening-noise" in x for x in v.branches()) and open(rec, encoding="utf-8").read() == whole[:80], f"{bad} {kept}")
    open(rec, "w", encoding="utf-8").write(whole)
    os.rename(os.path.join(v.repo, ".git"), os.path.join(v.repo, "git-away"))
    bad = v.fixes("waiting")
    check("with git unreadable nothing is offered, and that is said", bad.get("ok") is False and bad.get("waiting") == [] and "git" in bad.get("error", ""), str(bad))

    # ---- everything that speaks of a waiting fix reads the record ----
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    skill, brief, ins = src("starter", "brain", "skills", "self-improve", "SKILL.md"), src("starter", "brain", "skills", "arrival-briefing", "SKILL.md"), src("starter", "brain", "instructions.md")
    check("the review, the briefing and the instructions name the one record", all("fixes.py waiting" in t for t in (skill, brief, ins)), "")
    check("...and none of them reads or writes a status in the review's note any more", "Status: pending" not in skill + brief and "selfreview-latest" not in brief and "fixguard.py proposals" not in brief and "nightly -m" not in skill, "")
    check("the review's own input shows them from the record", "fixes.waiting()" in src("app", "core", "evolve", "selfreport.py"), "")
