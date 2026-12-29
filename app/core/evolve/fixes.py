"""The one record of the fixes Assistant made to itself and has not merged: which wait for an answer, which were
refused, which are over and why. Everything that speaks of a waiting fix reads it here (the nightly review, the
briefing, the open items, the mind when it is asked); nothing is a waiting fix because a note says so.

26 Dec 2026: what waited stood only as sentences in the review's note, copied from night to night. That morning three
were offered: one had been live for two days under another branch and another test's name, one had been refused five
days before under another key, and both were called tested in a note that said "not re-tested".

  fixes.py waiting              the fixes that wait for a yes or a no now, each looked at in git at this moment. Reads only.
  fixes.py list                 every fix on record with its state, the refused ones too
  fixes.py night                for the review: closes, with the reason, what cannot wait any more (its branch is gone, it
                                is in main, it was refused) and says which must be tested again first (change.py retest KEY)
  fixes.py refuse KEY ["their words"] [--item OPEN-ITEM]
                                they said no: final for this problem. Also for a problem with no fix yet
  fixes.py reopen KEY "their words"
                                they changed their mind themselves
  fixes.py solved KEY "why"     it is no longer needed (never a refusal)
  fixes.py apart KEY OTHER "what is different"
                                KEY looks like OTHER, which they refused, and is another problem

A fix is put on record by one thing only: change.py keep, after the whole self-test passed. It is offered only while all of
this holds: its branch is there and is what was tested, it is not in main, main has not changed any file it touches
since the main it was tested on (documents left out, while the two still go together), and neither it nor a problem
that looks like it was refused.

A NO is kept here, also one given through an open item (openitems.py close --how refused): each time this record is
written, every no among the open items is copied into it, so that one damaged file loses none. While the open items
are damaged, or a damaged copy of them (open-items.json.unreadable-...) has not been looked at, nothing is offered.

HOW THE SAME PROBLEM IS RECOGNISED, and where that ends. By its key, its open item and its branch, for certain. Coming
back under another name, by what it is made of: a product file in common with a refused fix, or most of its words. That
is a suspicion, not proof: it holds the fix back until someone says what is different (apart), and the offer repeats
it, so that they can judge. A problem that comes back in other files AND in other words is not recognised. The name
of its test and the text of its patch are not used: the fix of 24 Dec went live with neither.

Kept in the brain (fixes.json, beside the open items): theirs, never in the product. Prints one line of JSON."""
import datetime as dt, json, os, re, subprocess, sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("fixes.json")
ROOT = P.ROOT
KEEP_CLOSED = 60          # days a fix that is over is kept; a refused one for good
# a name that says when, not what: a no to it would be a no to nothing, or to everything after it
NO_KEY = re.compile(r"^(?:auto|night|nightly|tonight|review|self-?review|fix|fixes|change|changes|update|misc|test)?(?:-?\d+)*$")
# the sentence of a fix says what goes wrong. How the fix stands is worked out when it is read, so no word for that
STATE_WORDS = re.compile(r"\b(?:pending|(?:un|re-?)?tested|merged|(?:is|goes|went) live|live since|wait(?:s|ing)? for (?:an?|your|their) (?:yes|no|answer|go))\b", re.I)
# files most changes touch: having one in common says nothing about the problem
COMMON = re.compile(r"^(?:tests/|docs/|starter/manifest\.json$|README|VERSION|CONTRIBUTING|app/core/engine/run/main\.js$)")
DOCS = re.compile(r"^(?:docs/|README|CONTRIBUTING)")          # no test of a fix can depend on these
IN_MAIN = "it is in main"
NOT_THEIRS = "nobody attends this run: a yes or a no is theirs to give"
SMALL = set("the and for that this with from into when then than was were are has have had not its his her their them they "
            "you your does did done will would can could but out off over under after before again every each some any all "
            "one two assistant app fix fixes problem while still only also".split())


class Unreadable(Exception):
    pass


def load():
    """The record. Not there: nothing waits. There and unreadable: that is said, never taken for empty, and the file
    is left as it is (a refusal in it must not be lost to the next save)."""
    if not os.path.exists(FILE):
        return {"fixes": [], "apart": []}
    try:
        with open(FILE, encoding="utf-8-sig") as f:
            d = json.load(f)
        fixes, apart = d["fixes"], d.get("apart") or []
        if not isinstance(fixes, list) or not all(isinstance(x, dict) and x.get("key") and x.get("state") for x in fixes):
            raise ValueError("not a list of fixes")
        return {"fixes": fixes, "apart": [a for a in apart if isinstance(a, dict)]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise Unreadable(f"the record of fixes could not be read ({str(e)[:120]}), so none can be offered: {P.fwd(FILE)}")


def change(work):
    """Read, change, write, one call at a time: work(d) -> what the call answers."""
    try:
        with P.lock(FILE):
            d = load()
            take_in_nos(d)
            out = work(d)
            cut = (dt.date.today() - dt.timedelta(days=KEEP_CLOSED)).isoformat()
            d["fixes"] = [x for x in d["fixes"] if x["state"] in ("waiting", "refused") or (x.get("closed") or today()) >= cut]
            P.write_kept(FILE, d)
            return out
    except TimeoutError as e:
        raise Unreadable(str(e))


def take_in_nos(d):
    """Every no that stands only among the open items, copied here. (26 Dec 2026: the owner's no to one problem stood
    in that list alone; a list that was damaged and begun anew would have lost it, and the fix been offered again.)"""
    import openitems
    try:
        items = [i for i in openitems.peek() if openitems.final(i)]
    except openitems.Unreadable:                          # (whoever offers or makes a fix asks refused(), which says so)
        return
    for i in items:
        on = {"state": "refused", "closed": i.get("closed") or today(), "why": one_line(i.get("note")) or "they said no"}
        mine = [x for x in d["fixes"] if i["key"] in (x["key"], x.get("item"))]
        for x in mine:
            if x["state"] != "refused":
                x.pop("reopened", None)
                x.update(on)
        if not mine:
            d["fixes"].append({"key": i["key"], "item": i["key"], "problem": one_line(i.get("problem")) or i["key"].replace("-", " "), "files": [], **on})


def today():
    return dt.date.today().isoformat()


def slug(k):
    import openitems
    return openitems.slug(k)


def one_line(text, limit=300):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def attended():
    return os.environ.get("NOTSKYNET_UNATTENDED") != "1"


def git(*a):
    try:
        r = subprocess.run(["git", "-C", ROOT, "-c", "core.quotepath=off", *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 128, str(e)


def key_of(name):
    """The key a branch was made under (or the key itself)."""
    return slug(re.sub(r"^\w+/(?:\d{4}-\d\d-\d\d-)?", "", str(name or "").strip()))


def find(d, name):
    """The fix with this key or open item, or on exactly this branch. (Never by the key in a branch's name: the same
    problem gets a new branch when it is made again, and undoing the old merge closed the new fix, which waited.)"""
    n = str(name or "").strip()
    if not n:
        return None
    if "/" in n:
        return next((x for x in d["fixes"] if n == x.get("branch")), None)
    k = slug(n)
    return next((x for x in d["fixes"] if x["key"] == k), None) or next((x for x in d["fixes"] if k == x.get("item")), None)


def product_files(files):
    return [f for f in files or [] if not (f.startswith("tests/") or DOCS.match(f) or f in ("starter/manifest.json", "VERSION"))]


# ---- the same problem? ----
def words(*texts):
    return {w.rstrip("s") for t in texts for w in re.findall(r"[a-z]{3,}", str(t or "").lower()) if w not in SMALL}


def refused(d):
    """Every no there is: the refused fixes, and the open items closed with their no (openitems.py)."""
    import openitems
    out = [x for x in d["fixes"] if x["state"] == "refused"]
    have = {k for x in out for k in (x["key"], x.get("item")) if k}
    # (taking a no back opens the item again, reopen below: one that is closed with a no was closed after that)
    try:
        items = openitems.peek()
    except openitems.Unreadable as e:
        raise Unreadable(f"{e}: what they refused is in it, so no fix can be offered")
    lost = openitems.set_aside()
    if lost:
        raise Unreadable(f"the open items were damaged and begun anew, and what they refused may be in the damaged copy, so no fix can be offered: look in "
                         f"{', '.join(lost)}, give each no in it again (fixes.py refuse KEY \"their words\"), then rename or delete it")
    return out + [{"key": x["key"], "problem": x.get("problem"), "files": [], "answered": x.get("closed")} for x in items if openitems.final(x) and x["key"] not in have]


def is_same(a, b):
    ka, kb = {a["key"], a.get("item")} - {None, ""}, {b["key"], b.get("item")} - {None, ""}
    return bool(ka & kb) or bool(a.get("branch") and a.get("branch") == b.get("branch"))


def alike(a, b):
    """Why these two may be one problem, or ''."""
    files = {f for f in a.get("files") or [] if not COMMON.match(f)} & {f for f in b.get("files") or [] if not COMMON.match(f)}
    if files:
        return "both change " + ", ".join(sorted(files)[:3])
    wa, wb = words(a.get("problem"), a["key"].replace("-", " ")), words(b.get("problem"), b["key"].replace("-", " "))
    both = wa & wb
    if len(both) >= 3 and len(both) * 2 >= min(len(wa), len(wb)):
        return "they are described alike (" + ", ".join(sorted(both)[:5]) + ")"
    return ""


def no_to(d, x):
    """(the refused fix this one is or may be, why, certain) or None."""
    nos = [r for r in refused(d) if r is not x]
    for r in nos:
        if is_same(x, r):
            return r, "the same problem", True
    told = {(a.get("a"), a.get("b")) for a in d["apart"]}
    for r in nos:
        why = alike(x, r)
        if why and (x["key"], r["key"]) not in told:
            return r, why, False
    return None


def blocked(key, item="", files=(), problem="", branch=""):
    """What stops a change to this problem from being made or kept, as the error to print, or ''. (change.py)"""
    d, k = load(), slug(key)
    x = find(d, k) or {"key": k}
    if x.get("state") == "refused":
        return f"they said no to this on {x.get('closed')}: it is not made again (fixes.py reopen {x['key']} only when they ask for it themselves)"
    probe = {"key": k, "item": slug(item) if item else x.get("item"), "files": list(files) or x.get("files") or [], "problem": problem or x.get("problem"), "branch": branch}
    no = no_to(d, probe)
    if not no:
        return ""
    r, why, certain = no
    if certain:
        return f"they said no to this on {r.get('closed') or r.get('answered')} ({r['key']}): it is not made again"
    return (f"this may be {r['key']!r}, which they refused: {why}. If it is the same problem, stop here. If it is another one: "
            f"fixes.py apart {k} {r['key']} \"what is different\", then again")


# ---- how each fix stands, looked at now ----
def stands(d, x):
    """(state, why) of a fix on record as waiting: waiting | retest | live | gone | refused."""
    no = no_to(d, x)
    if no and no[2]:
        return "refused", f"they said no to it ({no[0]['key']})"
    code, tip = git("rev-parse", "-q", "--verify", f"refs/heads/{x.get('branch')}")
    if code:
        return "gone", f"its branch {x.get('branch')} is no longer there"
    if git("merge-base", "--is-ancestor", tip, "refs/heads/main")[0] == 0:
        return "live", IN_MAIN
    if no:
        return "retest", f"it may be {no[0]['key']!r}, which they refused: {no[1]}"
    if tip != x.get("commit"):
        return "retest", "its branch is not what was tested"
    code, out = git("diff", "--name-only", "--no-renames", str(x.get("base")), "refs/heads/main")
    if code:
        return "retest", "main cannot be compared with the one it was tested on"
    both = sorted(set(out.splitlines()) & set(x.get("files") or []))
    moved = [f for f in both if not DOCS.match(f)]
    if moved or not x.get("files"):
        return "retest", ("main has changed since its test: " + ", ".join(moved[:4])) if moved else "which files it touches is not known"
    # (most changes add a line to the same documents: after a yes to one of three, the other two were gone from the
    # answer. The merge runs the whole self-test anyway; the documents only have to go together)
    if both and git("merge-tree", "--write-tree", "refs/heads/main", tip)[0]:
        return "retest", "main and it change the same lines of " + ", ".join(both[:4])
    return "waiting", ""


def look(d):
    if git("rev-parse", "-q", "--verify", "refs/heads/main")[0]:
        raise Unreadable("git could not be read, so no fix can be offered")
    return [(x, *stands(d, x)) for x in d["fixes"] if x["state"] == "waiting"]


def waiting():
    d = load()
    rows = look(d)
    now = [x for x, state, _ in rows if state == "waiting"]
    again = [{"key": x["key"], "why": why} for x, state, why in rows if state == "retest"]
    n = len(now)
    m = len(again)
    say = ("No fix is waiting for an answer." if not n and not m else
           f"No fix can be offered now: {'one has' if m == 1 else f'{m} have'} to be tested again first." if not n else
           f"{'One fix waits' if n == 1 else f'{n} fixes wait'} for a yes or a no: " + " ".join(re.sub(r"[.!?]*$", ".", x["problem"]) for x in now))
    row = lambda x: {"key": x["key"], "problem": x["problem"], "branch": x["branch"], "tested": x["tested"]}
    other = lambda x: {t["b"]: t.get("why") for t in d["apart"] if t.get("a") == x["key"]}
    return {"ok": True, "waiting": [{**row(x), **({"not_the_refused": other(x)} if other(x) else {})} for x in now],
            **({"not_offered_test_again_first": again} if again else {}), "say": say}


def night():
    def work(d):
        out = {"ok": True, "waiting": [], "retest": [], "closed": []}
        # (while a merge is being tested, a fix is in main only for as long as that test goes well)
        import fixguard
        merging = fixguard.lock_held()
        for x in d["fixes"]:
            back(x)
        for x, state, why in look(d):
            if state == "live" and merging:
                out["being_merged"] = out.get("being_merged", []) + [{"key": x["key"], "branch": x["branch"]}]
                continue
            if state in ("waiting", "retest"):
                out[state].append({"key": x["key"], "problem": x["problem"], "branch": x["branch"], **({"why": why} if why else {})})
                continue
            x.update(state="refused" if state == "refused" else "closed", closed=today(), why=why)
            out["closed"].append({"key": x["key"], "why": why})
        out["refused"] = [{"key": r["key"], "problem": r.get("problem")} for r in refused(d)]
        return out
    return change(work)


# ---- what changes it ----
def put(key, item="", **what):
    """A fix passed the whole self-test and waits from now on (change.py keep, and nothing else)."""
    def work(d):
        k = slug(key)
        old = find(d, k)
        x = {"key": k, "item": slug(item) if item else (old or {}).get("item") or k, "state": "waiting", "tested": today(), **what}
        d["fixes"] = [f for f in d["fixes"] if f is not old] + [x]
        return x
    return change(work)


def back(x):
    """A fix closed because it was in main, and it is not any more (its merge failed its test, or main was put back
    after a crash): it waits again. (An undo is a revert: the fix stays in main's history, and does not come back here.)"""
    if x["state"] == "closed" and x.get("why") == IN_MAIN and x.get("branch"):
        code, tip = git("rev-parse", "-q", "--verify", f"refs/heads/{x['branch']}")
        if not code and git("merge-base", "--is-ancestor", tip, "refs/heads/main")[0] == 1:
            x.update(state="waiting")
            x.pop("closed", None); x.pop("why", None)


def over(name, state, why, **more):
    """A fix is over: merged | proposed | closed | undone. Nothing happens to one that is not on record or was refused,
    and undoing a merge ends no fix that waits: that one was made again since, maybe on a branch of the same name."""
    def work(d):
        x = find(d, name)
        if not x or x["state"] == "refused" or (state == "undone" and x["state"] == "waiting"):
            return None
        x.update(state=state, closed=today(), why=one_line(why), **more)
        return x
    return change(work) if os.path.exists(FILE) else None


def record_of(name):
    return find(load(), name)


def waits(*names):
    """The fix that waits for an answer under one of these names (its key, its branch), or None."""
    d = load()
    return next((x for x in (find(d, n) for n in names if n) if x and x["state"] == "waiting"), None)


def refuse(key, said="", item=""):
    import openitems
    if not attended():                                   # (asked here and not only on the command line: a script gets the same answer)
        return {"ok": False, "error": NOT_THEIRS}
    k = key_of(key)
    if not k:
        return {"ok": False, "error": "a key is needed (letters and digits)"}
    unread = ""
    try:
        items = openitems.peek()
    except openitems.Unreadable as e:
        items, unread = [], str(e)
    def work(d):
        x = find(d, key) or find(d, k)
        if not x:
            it = next((i for i in items if i["key"] == slug(item or k)), None)
            x = {"key": k, "item": slug(item) if item else k, "problem": (it or {}).get("problem") or one_line(said) or k.replace("-", " "), "files": []}
            d["fixes"].append(x)
        if item:
            x["item"] = slug(item)
        x.pop("reopened", None)
        x.update(state="refused", closed=today(), why=one_line(said) or "they said no")
        return dict(x)
    x = change(work)
    # (the open item goes with it, so the next night does not find the problem open again. Their no is written by now:
    # a list that is damaged or busy is said, and left as it is)
    if not unread:
        try:
            with openitems._Lock():
                openitems.refuse(x.get("item") or x["key"], x["problem"], said)
        except (openitems.Unreadable, OSError) as e:
            unread = str(e)
    return {"ok": True, "refused": x["key"], "item": x.get("item"), **({"note": f"their no is on record; the open item could not be updated ({unread})"} if unread else {}), **({"next": f"change.py drop {x['key']} removes its branch"} if x.get("branch") else {})}


def reopen(key, said):
    import openitems
    if not attended():
        return {"ok": False, "error": NOT_THEIRS}
    def work(d):                                          # (a no that stood only among the open items is here by now: take_in_nos)
        x = find(d, key) or find(d, key_of(key))
        if not x or x["state"] != "refused":
            return {"ok": False, "error": f"nothing called {key_of(key)!r} was refused"}
        # (the open items first: a no left standing there would be taken in again. When they cannot be written the no stays)
        with openitems._Lock():
            openitems.peek()                              # (one that cannot be read is said, and not moved aside for this)
            for k in {x["key"], x.get("item") or x["key"]}:
                openitems.reopen(k)
        # (closed, not waiting: what was tested then is old. It is made or tested anew, and offered then)
        x.update(state="closed", closed=today(), reopened=today(), why=one_line(said))
        return {"ok": True, "reopened": x["key"], "next": "it may be made again (change.py start), and is offered once it is tested"}
    try:
        return change(work)
    except openitems.Unreadable as e:
        return {"ok": False, "error": f"the no was not taken back: {e}"}


def solved(key, why):
    x = record_of(key)
    if not x or x["state"] != "waiting":
        return {"ok": False, "error": f"no fix {slug(key)!r} is waiting"}
    over(key, "closed", why)
    return {"ok": True, "closed": x["key"], "why": one_line(why), "next": f"change.py drop {x['key']} removes its branch"}


def apart(key, other, why):
    def work(d):
        a, b = slug(key), slug(other)
        r = next((x for x in refused(d) if b in (x["key"], x.get("item"))), None)
        if not r:
            return {"ok": False, "error": f"nothing called {b!r} was refused"}
        if is_same({"key": a, "item": (find(d, a) or {}).get("item")}, r):
            return {"ok": False, "error": f"{a!r} is {b!r}: they said no to it"}
        d["apart"] = [t for t in d["apart"] if (t.get("a"), t.get("b")) != (a, r["key"])] + [{"a": a, "b": r["key"], "why": one_line(why), "on": today()}]
        return {"ok": True, "key": a, "is_not": r["key"], "why": one_line(why)}
    return change(work)


def state_of(key):
    """For the open items: how the fix of this problem stands now, or None when there is none on record."""
    d = load()
    x = find(d, key)
    if not x:
        return None
    return x["state"] if x["state"] != "waiting" else next(s for y, s, _ in look(d) if y is x)


def main(a):
    if not a or a[0] not in ("waiting", "list", "night", "refuse", "reopen", "solved", "apart"):
        print(__doc__)
        return 2
    cmd, a, item = a[0], list(a[1:]), ""
    if "--item" in a:
        i = a.index("--item"); item = (a[i + 1:i + 2] or [""])[0]; del a[i:i + 2]
    bad = next((x for x in a if x.startswith("--")), None)
    text = lambda n: one_line(" ".join(a[n:]))
    if bad:
        r = {"ok": False, "error": f"unknown option {bad}"}
    elif cmd == "waiting":
        r = waiting()
    elif cmd == "list":
        r = {"ok": True, "fixes": [{k: x.get(k) for k in ("key", "state", "problem", "why", "closed", "branch") if x.get(k)} for x in load()["fixes"]]}
    elif not attended() and (cmd in ("refuse", "reopen") or os.environ.get("NOTSKYNET_SELF") != "1"):
        # (an answer is the person's, and nobody is there to give one)
        r = {"ok": False, "error": NOT_THEIRS if cmd in ("refuse", "reopen") else "not from this run: it was not started for a change to yourself"}
    elif cmd == "night":
        r = night()
    elif not a or (cmd in ("reopen", "solved") and not text(1)) or (cmd == "apart" and not text(2)):
        r = {"ok": False, "error": "usage: " + next(l.strip() for l in __doc__.splitlines() if l.strip().startswith(f"fixes.py {cmd}"))}
    else:
        r = {"refuse": lambda: refuse(a[0], text(1), item), "reopen": lambda: reopen(a[0], text(1)),
             "solved": lambda: solved(a[0], text(1)), "apart": lambda: apart(a[0], a[1], text(2))}[cmd]()
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:
        if type(e).__name__ != "Unreadable":              # (by its name: openitems has its own, and this file run by itself is not the module it imports)
            raise
        print(json.dumps({"ok": False, "waiting": [], "error": str(e), "say": "I cannot read which fixes are waiting, so I offer none."}, ensure_ascii=False))
        sys.exit(1)
