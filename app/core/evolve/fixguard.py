"""Guards the fixes Assistant makes to himself. A fix to the product's code is a proposal (docs/ARCHITECTURE.md,
self-improvement): every instance must stay updatable, so his fixes are reviewed, not merged by himself. Only in
developer mode ("developer": true in config/settings.json, for the people who build Assistant) does merge run.

propose <branch> Turn a tested fix branch into a proposal in brain/proposals/<date>-<name>/: fix.patch (the change,
                 tests included), WHY.md (the problem, the evidence, the test that proves it; written by Assistant) and
                 the branch's commit messages. The branch is deleted afterwards. Works in every mode.
proposals        The proposals on the record of fixes that nobody has dealt with (evolve/fixes.py; an older folder is
                 only a folder).
share <name>     Pack one proposal into <state>/share/ for the Assistant project, only if nothing personal is in it
                 (engine/guard/scrub.py). Nothing is sent.
merge <branch>   Developer mode only. Never a fix they refused, nor one on record that is not offered as it is now
                 (evolve/fixes.py). A run nobody attends merges nothing, but for a worker they gave a change to (mind/workers.js
                 --self, through change.py finish), and that only what is not on record: a fix there waits for their yes.
                 Merge a nightly fix branch into main the safe way: only with a clean working tree, run the self-test
                 afterwards and go back to where main was if it fails. The merge is recorded in brain/upkeep/merges.jsonl
                 together with how Assistant was doing in the three days before it.
                 One at a time: while one merge is being tested a second is refused ("busy ... retry"), and so is
                 the undo of `check` (the lock is <state>/merge.lock).
check            For each recorded merge at least 20 hours old: compare how he did since (wake-ups missed, rejected,
                 false cut-ins, Claude errors, corrections, crashes; the wiki's and the screen's figures, faults.py)
                 with the three days before. If it clearly got
                 worse, undo the merge with "git revert" (a new commit, nothing is lost), run the self-test and say so.
                 A merge is only undone when it can be the cause: it touched code that can move that rate, and no
                 other code that can was changed since. Otherwise it is named as something to look at, and stays.
                 An undo after which the self-test fails is taken back. Prints one line per merge. Never pushes.
status           What is being watched.
Usage: PY app/core/evolve/fixguard.py propose auto/2026-11-20 | proposals | share <name> | merge auto/2026-11-20 | check | status"""
import datetime as dt, json, os, re, subprocess, sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

ROOT = P.ROOT
sys.path.insert(0, P.EVOLVE)
import fixes as F  # noqa: E402
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FILE = P.data("merges.jsonl")
PY = sys.executable
# A rate counts as worse when it rose by at least this much (absolute) AND by half again (relative)
WORSE = {"wake miss %": 8.0, "rejected %": 8.0, "false cut-ins /100": 4.0, "Claude errors /100": 4.0, "corrections /100": 5.0,
         "listener restarts /100": 3.0, "self-repairs /100": 5.0,
         "screen errors /100 pages": 5.0, "screen misfits /100 pages": 10.0, "screen ms": 300.0, "wiki set aside %": 10.0, "wiki unanswered %": 8.0}
# What each figure of faults.py is counted on: that, not how much was said to him, tells whether there was enough of it
OF = {"screen errors /100 pages": "pages shown", "screen misfits /100 pages": "pages shown", "screen ms": "pages painted",
      "wiki set aside %": "conversations", "wiki unanswered %": "questions"}
MIN_SEEN = 10
MIN_REQUESTS = 30          # too little use since the change: wait
MIN_WAKES = 20             # wake-ups needed, before and after, to compare the wake rates
MIN_EVENTS = 4             # a rate per 100 requests counts as worse only when it stands for this many more events (13 Dec 2026:
                           # two false cut-ins in 42 requests, with the television on, read as "0 -> 4.8" and undid a whole release)
# His safety checks. A merge that changed them is never undone by a night run: the undo takes the checks back with it
# (13 Dec 2026: the fourth review's guards went with a rollback made for the voice), so it is named and left for him.
SAFETY = ("app/core/engine/guard/guard", "app/gateway/", "app/core/engine/guard/consent.py", "app/core/engine/guard/trust.py", "app/core/engine/guard/changegate.py")
# Nor one that moved what is theirs to another place: the files stay where they went, and the program from before looks for
# them where they were (29 Dec 2026: he would have been without a voice).
MOVES = ("app/core/engine/run/moved.js", "app/core/engine/run/moves-")
# What can move a rate. A merge is blamed for a rate only if it touched one of these (3 Dec 2026: a change to the
# health report and its tests was undone for "rejected %" and "corrections", on 11 wake-ups, in days when twenty
# other commits had landed; the undo then left the self-test failing).
EARS = ("app/features/ears/", "app/features/voice/", "app/core/engine/run/main.js", "app/core/engine/run/server.js", "app/core/engine/settings/settings.js")
ANY = ("app/", "starter/", "seed/")
WIKI = ("app/core/memory/read/", "app/core/memory/learn/", "app/core/memory/write/", "app/core/memory/brain/", "app/features/sources/")
def _in(f, where):
    """Is the file in one of those places? "x/*": in that folder itself, not in one below it."""
    return any(f.startswith(w[:-1]) and "/" not in f[len(w) - 1:] if w.endswith("*") else f.startswith(w) for w in where)


CAN_MOVE = {"wake miss %": EARS, "rejected %": EARS, "false cut-ins /100": EARS, "listener restarts /100": EARS,
            "Claude errors /100": ("app/core/mind/", "app/core/engine/", "app/features/models/"), "corrections /100": ANY, "self-repairs /100": ANY,
            "screen": ("app/features/screen/", "app/features/writing/"), "wiki": WIKI}
ONLY_REPORTS = ("app/core/evolve/selfreport.py", "app/core/evolve/faults.py", "app/core/engine/run/status.py")      # they count what happened; they cannot cause it


def touched(a, b):
    """The code files that differ between two commits (tests, documents and the reports themselves left out)."""
    return [f for f in git("diff", "--name-only", f"{a}..{b}", check=False).splitlines()
            if f.startswith(ANY) and f not in ONLY_REPORTS and not f.endswith(".md")]


def cause(r, bad, head=None):
    """(the rates this merge can have moved, the rates something else can have moved as well)."""
    mine = touched(r["before"], r["after"])
    try:
        later = [git("diff-tree", "--no-commit-id", "--name-only", "-r", "-m", c, check=False).splitlines()
                 for c in git("rev-list", "--no-merges", f"{r['after']}..{head or 'HEAD'}").split()]
    except RuntimeError:
        later = []
    others = [f for fs in later for f in fs if f.startswith(ANY) and f not in ONLY_REPORTS and not f.endswith(".md")]
    can, also = [], []
    for b in bad:
        where = CAN_MOVE.get(next((k for k in CAN_MOVE if b.startswith(k)), ""), ANY)
        if any(_in(f, where) for f in mine):
            (also if any(_in(f, where) for f in others) else can).append(b)
    return can, also


def git(*a, check=True):
    r = subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


SELFTEST_MAX = 20 * 60      # seconds. The self-test takes about five minutes; one that has not ended by then has failed


def end_tree(proc):
    """End a process we started and everything it started."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=30)
        else:
            import signal
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


def selftest():
    """(15 Dec 2026, review: it had no time limit, while the merge lock was given up after half an hour: a self-test
    that crawled kept its merge "being tested" past the lock, a second merge went in, and the first one's failure then
    erased it. The lock is now never taken from a process that runs (lock_take), so the wait must end by itself: after
    SELFTEST_MAX the self-test counts as failed, and it and whatever it started are ended.)"""
    import tempfile
    # (its output goes to a file, not a pipe: something it started and left behind would hold a pipe open for ever)
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as out:
        try:
            p = subprocess.Popen([PY, os.path.join(ROOT, "tests", "selftest.py")], stdout=out, stderr=subprocess.STDOUT, cwd=ROOT,
                                 **({} if os.name == "nt" else {"start_new_session": True}))
        except OSError as e:
            return False, [f"the self-test could not be started ({e})"]
        try:
            code = p.wait(timeout=SELFTEST_MAX)
        except subprocess.TimeoutExpired:
            end_tree(p)
            try:
                p.wait(timeout=30)
            except Exception:
                pass
            return False, [f"the self-test had not ended after {SELFTEST_MAX // 60} minutes and was stopped"]
        out.seek(0)
        return code == 0, out.read().strip().splitlines()[-1:] or [""]


def load():
    try:
        return [json.loads(l) for l in open(FILE, encoding="utf-8") if l.strip()]
    except OSError:
        return []


def save(rows):
    with open(FILE, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)


def rates(since, until=None):
    import faults, selfreport as health
    return {**health.analyse(since, until)["rates"], **faults.figures(since, until)}


def worse(before, after):
    """The rates that got clearly worse, as text, or [] (also [] when there is too little use to tell)."""
    out = []
    for k, step in WORSE.items():
        on = OF.get(k, "requests")
        if min(before.get(on, 0), after.get(on, 0)) < (MIN_SEEN if k in OF else MIN_REQUESTS) or k in OF and not (k in before and k in after):
            continue                                # a thin baseline (a fresh instance, a trimmed log) proves nothing either
        if k in ("wake miss %", "rejected %") and min(before.get("wakes", MIN_WAKES), after.get("wakes", MIN_WAKES)) < MIN_WAKES:
            continue                                # a percentage of two wake-ups is not a rate
        b, a = float(before.get(k, 0)), float(after.get(k, 0))
        if (k.endswith("/100") or k in OF and k != "screen ms") and (a - b) * after[on] / 100 < MIN_EVENTS - 0.5:
            continue                                # a rate made of two or three events is not a rate either
        if a - b >= step and a >= b * 1.5:
            out.append(f"{k} {b:g} -> {a:g}")
    return out


def developer():
    return bool(P.settings().get("developer"))


def proposals_dir():
    return P.data("proposals")


def propose(branch):
    try:
        base = git("merge-base", "main", branch)
    except RuntimeError as e:
        print(f"No proposal: {e}")
        return 1
    patch = git("diff", f"{base}..{branch}", check=False)
    if not patch.strip():
        print(f"No proposal: {branch} changes nothing.")
        return 1
    name = branch.split("/")[-1]
    d = os.path.join(proposals_dir(), f"{dt.date.today().isoformat()}-{name}")
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "fix.patch"), "w", encoding="utf-8").write(patch + "\n")
    log = git("log", "--format=- %s%n%n%b", f"{base}..{branch}", check=False)
    open(os.path.join(d, "commits.md"), "w", encoding="utf-8").write(f"# Commits on {branch}\n\n{log}\n")
    why = os.path.join(d, "WHY.md")
    if not os.path.exists(why):
        open(why, "w", encoding="utf-8").write("# Why\n\n(the problem, the evidence from the logs, and the test that proves the fix)\n")
    files = [l for l in git("diff", "--name-only", f"{base}..{branch}", check=False).splitlines() if l]
    # (written up is the end of it as a waiting fix: its branch goes, and the record says where the patch is)
    if not F.record_of(branch):
        k = F.key_of(branch)                              # (another fix may be on record under that key: it keeps it)
        F.put(k if k and not F.record_of(k) else F.slug(name), problem=git("log", "-1", "--format=%s", branch, check=False)[:300], branch=branch, commit=git("rev-parse", branch), base=base, files=files)
    F.over(branch, "proposed", os.path.basename(d))
    if git("rev-parse", "--abbrev-ref", "HEAD", check=False) != branch:
        git("branch", "-D", branch, check=False)
    print(f"Proposed: {os.path.relpath(d, P.BRAIN)} ({len(files)} files: {', '.join(files[:6])}). Review it with: git apply --check fix.patch")
    return 0


def share(name):
    """Packs one proposal (its patch, its commits, its WHY) into a zip in <state>/share/, for him to send to the Assistant
    project. Only if nothing personal is in it (engine/guard/scrub.py): a proposal is written from his logs, and an example
    lifted from them must be made neutral first. Nothing is sent from here."""
    import zipfile, scrub
    rows = [x for x in (os.listdir(proposals_dir()) if os.path.isdir(proposals_dir()) else []) if os.path.isdir(os.path.join(proposals_dir(), x))]
    hit = [r for r in rows if r == name or r.endswith("-" + name) or name in r]
    if len(hit) != 1:
        print(f"No single proposal called {name!r}. There are: {', '.join(rows) or 'none'}.")
        return 1
    d = os.path.join(proposals_dir(), hit[0])
    files = [f for f in ("fix.patch", "commits.md", "WHY.md") if os.path.isfile(os.path.join(d, f))]
    if "fix.patch" not in files:
        print("Not shared: the proposal has no patch.")
        return 1
    why = open(os.path.join(d, "WHY.md"), encoding="utf-8").read() if "WHY.md" in files else ""
    if "(the problem, the evidence from the logs, and the test that proves the fix)" in why or len(why.strip()) < 80:
        print("Not shared: its WHY.md is not written yet (the problem, the evidence with numbers, the test that proves the fix).")
        return 1
    found = scrub.findings_in([os.path.join(d, f) for f in files])
    if found:
        print("Not shared: something personal is in it. " + "; ".join(f"{os.path.basename(k)}: {', '.join(v[:4])}" for k, v in found.items())
              + ". Replace it with a neutral example, then share again.")
        return 1
    out = os.path.join(P.STATE, "share")
    os.makedirs(out, exist_ok=True)
    z = os.path.join(out, f"assistant-proposal-{hit[0]}.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(os.path.join(d, f), f"{hit[0]}/{f}")
    print(f"Packed: {P.fwd(z)} ({', '.join(files)}). Nothing has left this PC: it is theirs to send to the Assistant project.")
    return 0


LOCK = os.path.join(P.STATE, "merge.lock")


def pid_alive(pid):
    """Whether a process with this number runs (never os.kill on Windows: signal 0 is Ctrl+C there)."""
    try:
        pid = int(pid)
        if pid <= 0:
            return False
        if os.name != "nt":
            os.kill(pid, 0)
            return True
        import ctypes
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p
        h = k.OpenProcess(0x1000, False, pid)                  # query limited information
        if not h:
            return False
        code = ctypes.c_ulong(0)
        ok = k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        k.CloseHandle(ctypes.c_void_p(h))
        return bool(ok) and code.value == 259                   # still active
    except PermissionError:
        return True
    except Exception:
        return False


def pid_started(pid):
    """When this process began (seconds, as the system counts them), or None when that cannot be read."""
    try:
        pid = int(pid)
        if os.name == "nt":
            import ctypes
            k = ctypes.windll.kernel32
            k.OpenProcess.restype = ctypes.c_void_p
            h = k.OpenProcess(0x1000, False, pid)
            if not h:
                return None
            made, a, b, c = (ctypes.c_ulonglong(0) for _ in range(4))
            ok = k.GetProcessTimes(ctypes.c_void_p(h), ctypes.byref(made), ctypes.byref(a), ctypes.byref(b), ctypes.byref(c))
            k.CloseHandle(ctypes.c_void_p(h))
            return round(made.value / 1e7, 3) if ok and made.value else None
        with open(f"/proc/{pid}/stat", encoding="utf-8", errors="replace") as f:
            return float(f.read().rsplit(")", 1)[1].split()[19])       # (starttime, in clock ticks since boot)
    except Exception:
        return None


def same_process(pid, began):
    """Is the process with this number the one that wrote `began` into the lock? Yes unless both times can be read
    and differ: a lock with no time in it, or a system that does not tell, is judged by the number alone."""
    try:
        began = float(began)
    except (TypeError, ValueError):
        return True
    now = pid_started(pid)
    return now is None or abs(now - began) < 2


def lock_take(now=None):
    """Take the one lock on main for a test-and-merge (or the undo of one). "" when it is ours, else who holds it.
    (15 Dec 2026: two finishes overlapped. The self-test takes five minutes; a second merge landed during the first
    one's, the first then failed, and its `reset --hard` to where main had been took the second merge with it.)
    The file is made in one step that fails if it is there (O_EXCL) and holds the process, when that process began,
    and the time; one whose process is gone was left behind and is taken over.
    (15 Dec 2026, review: it was also taken over when older than half an hour, from a process that still ran. A
    self-test that crawled past that lost its lock to a second merge, then failed, and its `reset --hard` erased the
    second: the very thing the lock is for. A lock whose process runs is never left behind, whatever its age; the
    self-test has a limit of its own instead, selftest(). That the process is the SAME one, not another that was
    given its number since, is known by when it began: kept in the lock and compared; where that cannot be read,
    by the number alone.)"""
    import time
    now = now or time.time()
    began = pid_started(os.getpid())
    mine = json.dumps({"pid": os.getpid(), "t": int(now), **({"started": began} if began else {})})
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(mine)
            return ""
        except FileExistsError:
            pass
        except OSError as e:
            return f"the lock could not be made ({e})"
        try:
            with open(LOCK, encoding="utf-8") as f:
                raw = f.read()
        except FileNotFoundError:
            continue                                            # released this moment: once more
        except OSError as e:
            return f"the lock could not be read ({e})"
        try:
            o = json.loads(raw)
            pid, t = int(o["pid"]), float(o["t"])
            began = o.get("started")
        except Exception:
            pid, t, began = 0, 0.0, None
            try:                                                # half written this moment is not "left behind": by its age
                if now - os.path.getmtime(LOCK) < 60:
                    return "another merge is starting"
            except OSError:
                continue
        if pid_alive(pid) and same_process(pid, began):
            return f"another merge is being tested since {dt.datetime.fromtimestamp(t):%H:%M} (process {pid})"
        # left behind. It is moved aside, not deleted: of two that see it only one can move it, and if what was moved
        # is not what was read (another took the lock over in between), it is put back
        aside = f"{LOCK}.{os.getpid()}.stale"
        try:
            os.replace(LOCK, aside)
        except OSError:
            continue
        try:
            with open(aside, encoding="utf-8") as f:
                same = f.read() == raw
            if same:
                os.remove(aside)
            else:
                os.rename(aside, LOCK)
        except OSError:
            pass
    return "another merge is starting"


def lock_held():
    """Is a merge (or an undo) being tested at this moment? Only looks. One that cannot be read counts as held while it is new."""
    import time
    try:
        with open(LOCK, encoding="utf-8") as f:
            o = json.load(f)
        return pid_alive(o["pid"]) and same_process(o["pid"], o.get("started"))
    except FileNotFoundError:
        return False
    except Exception:
        try:
            return time.time() - os.path.getmtime(LOCK) < 60
        except OSError:
            return False


def lock_release():
    """Only our own lock is ever removed."""
    try:
        with open(LOCK, encoding="utf-8") as f:
            if json.load(f).get("pid") != os.getpid():
                return
        os.remove(LOCK)
    except Exception:
        pass


def on_record(branch, state, why):
    """What became of a fix. (What is done in git is done: a record that cannot be written now is said, and the next
    look at git finds the fix in main all the same.)"""
    try:
        F.over(branch, state, why)
    except (F.Unreadable, OSError) as e:
        print(f"(the record of fixes was not brought up to date: {e})")


def proposals():
    # (26 Dec 2026: every folder without a DONE file counted as waiting, so three of early December still did)
    rows = sorted(x["why"] for x in F.load()["fixes"] if x["state"] == "proposed" and x.get("why"))
    waiting = [r for r in rows if os.path.isdir(os.path.join(proposals_dir(), r)) and not os.path.exists(os.path.join(proposals_dir(), r, "DONE"))]
    print(f"{len(waiting)} proposals waiting for review" + (":" if waiting else "."))
    for r in waiting:
        print(f"- {r}")
    return 0


def merge(branch, tested=""):
    """tested: the tree (git's name for the whole content) the full self-test has just passed on, from change.py finish in
    this same process. It is no option of the command line: from there a merge is always tested."""
    if not developer():
        print("Not merged: fixes to the product are proposals unless developer mode is on. "
              f"Use: fixguard.py propose {branch}")
        return 1
    try:
        # (26 Dec 2026: the nightly review could merge a fix that waited, and the record then said "they said yes to it")
        no = not_from_this_run(branch) or F.blocked((F.record_of(branch) or {}).get("key") or F.key_of(branch), branch=branch)
    except F.Unreadable as e:                             # (a no may be in it)
        no = str(e)
    if no:
        print(f"Not merged: {no}.")
        return 1
    busy = lock_take()
    if busy:
        print(f"Not merged: busy, {busy}. Nothing was changed; retry when it is done (a few minutes).")
        return 1
    try:
        return merge_locked(branch, tested)
    finally:
        lock_release()


def not_from_this_run(branch):
    """Why this run may not merge this branch, or ''."""
    if F.attended():
        return ""
    if os.environ.get("NOTSKYNET_SELF") != "1" or not os.environ.get("NOTSKYNET_WORKER"):
        return "nobody attends this run, and a merge needs their yes"
    if F.record_of(branch) or F.record_of(F.key_of(branch)):
        return "this fix is on record, so it needs their yes, and nobody attends this run (fixes.py waiting)"
    return ""


def as_offered(branch):
    """(the commit to merge, why not): of a fix that waits, exactly what was tested and offered; any other branch as it is."""
    w = F.waits(branch)
    if not w:
        return branch, ""
    state, why = F.stands(F.load(), w)
    if state != "waiting":
        return "", f"{why}. " + (f"Test it again first: change.py retest {w['key']}" if state == "retest" else "Nothing was changed")
    return w["commit"], ""


def merge_locked(branch, tested=""):
    if git("status", "--porcelain"):
        print("Not merged: there are uncommitted changes in Assistant. Commit or stash them first.")
        return 1
    if git("rev-parse", "--abbrev-ref", "HEAD") != "main":
        print("Not merged: Assistant is not on the main branch.")
        return 1
    try:
        what, no = as_offered(branch)
    except F.Unreadable as e:
        what, no = "", str(e)
    if no:
        print(f"Not merged: {no}.")
        return 1
    before = git("rev-parse", "HEAD")
    now = dt.datetime.now()
    was = rates(now - dt.timedelta(days=3), now)            # (before the merge: some of it is measured by the program as it is)
    # (always a merge commit, never a fast-forward: it can then be undone by a revert if a reset is not possible)
    r = subprocess.run(["git", "-C", ROOT, "merge", "--no-ff", "-m", f"Merge branch '{branch}'", what], capture_output=True, text=True)
    if r.returncode:
        git("merge", "--abort", check=False)
        print(f"Not merged: {branch} does not merge cleanly ({(r.stderr or r.stdout).strip()[:160]}).")
        return 1
    # (29 Dec 2026: every update waited for the whole self-test twice, the second time on the very same files: when main had
    # not moved, what is merged is what was tested. Anything else in main, one file, and it is tested as it now is)
    same = bool(tested) and git("rev-parse", "HEAD^{tree}") == tested and not git("status", "--porcelain")
    ok, last = (True, []) if same else selftest()
    if not ok:
        # The tree was clean before the merge, but the self-test takes minutes: what someone edited meanwhile is put
        # aside and brought back (24 Nov 2026: this reset wiped an hour of uncommitted work in three files).
        run = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True)
        kept = ""
        if git("status", "--porcelain"):
            s = run("stash", "push", "--include-untracked", "-m", "edits made while a merge was being tested")
            if s.returncode or "No local changes" in (s.stdout or ""):
                # they could not be put aside: nothing is reset over them. The merge is undone by a commit instead,
                # and if even that cannot be done, it is said plainly: the untested merge is still in main.
                v = run("revert", "-m", "1", "--no-edit", "HEAD")
                if v.returncode:
                    run("revert", "--abort")
                    print(f"NOT UNDONE: the self-test failed after merging ({last[0]}), and main has edits that could not be put aside, "
                          f"so the merge is still there. Undo it by hand: git -C {ROOT} reset --keep {before[:10]} "
                          "(and look at `git stash list`: part of the edits may have been put aside)")
                    return 1
                # (its commits stay in main's history, so it would be taken for merged: the record says what it is)
                on_record(branch, "closed", "the self-test failed once it was merged, and it was taken out again: it has to be made anew")
                print(f"Not merged: the self-test failed after merging ({last[0]}). The merge was undone by a revert commit; the edits in main were left as they are.")
                return 1
            kept = " Edits made meanwhile were put aside"
        git("reset", "--hard", before)
        if kept:
            p = run("stash", "pop")
            if p.returncode == 0:
                kept += " and brought back."
            else:
                # they touch what the merge touched: main must not be left with conflict markers in files that run
                run("reset", "--hard", before)
                run("clean", "-fd")
                kept += ": they did not go back cleanly, so they are kept in `git stash list` (git stash pop, by hand) and main is as it was before the merge."
        print(f"Not merged: the self-test failed after merging ({last[0]}). Main is back where it was.{kept}")
        return 1
    after = git("rev-parse", "HEAD")
    now = dt.datetime.now()
    rows = load()
    rows.append({"t": round(now.timestamp()), "branch": branch, "before": before, "after": after, "status": "watching",
                 "baseline": was})
    save(rows)
    on_record(branch, "merged", "they said yes to it" if F.attended() else "merged by a run nobody attended")
    print(f"Merged {branch} ({git('rev-list', '--count', f'{before}..{after}')} commits); {'it is, file for file, what the self-test just passed on' if same else 'the self-test passed'}. Watching how it does.")
    return 0


def check():
    rows, changed, lines = load(), False, []
    now = dt.datetime.now()
    for r in rows:
        if r.get("status") != "watching":
            continue
        at = dt.datetime.fromtimestamp(r["t"])
        if now - at < dt.timedelta(hours=20):
            continue
        after = rates(at, min(now, at + dt.timedelta(days=3)))
        bad = worse(r.get("baseline", {}), after)
        if not bad:
            if now - at > dt.timedelta(days=3):
                r["status"], changed = "kept", True
                lines.append(f"Kept {r['branch']}: nothing got worse in the three days since.")
            continue
        can, also = cause(r, bad)
        if not can:
            # worse, but not provably by this: it stays, and it is said once (then watched to the end of its three days)
            if not r.get("looked"):
                r["looked"], changed = "; ".join(bad), True
                lines.append(f"Since {r['branch']} was merged, {'; '.join(bad)}. "
                             + ("Other changes since can have done that as well, so I did not undo it: it needs a look."
                                if also else "It touched nothing that can move that, so I left it."))
            if now - at > dt.timedelta(days=3):
                r["status"], changed = "kept", True
            continue
        bad = can
        safety = [f for f in touched(r["before"], r["after"]) if f.startswith(SAFETY)]
        went = [f for f in touched(r["before"], r["after"]) if f.startswith(MOVES)]
        if safety or went:
            if not r.get("looked"):
                r["looked"], changed = "; ".join(bad), True
                lines.append(f"Since {r['branch']} was merged, {'; '.join(bad)}. "
                             + (f"It also changed the safety checks ({len(safety)} files), and an undo would take those back" if safety else
                                "It also moved files to another place, where the program from before would not find them")
                             + ", so I did not undo it: that is theirs to decide.")
            if now - at > dt.timedelta(days=3):
                r["status"], changed = "kept", True
            continue
        if git("status", "--porcelain"):
            lines.append(f"{r['branch']} made things worse ({'; '.join(bad)}), but there are uncommitted changes, so I did not undo it.")
            continue
        # (the same lock as a merge: an undo is a commit, five minutes of self-test and maybe a reset, and a merge that
        # landed in between would be lost with it)
        busy = lock_take()
        if busy:
            lines.append(f"{r['branch']} made things worse ({'; '.join(bad)}), but {busy}, so I did not undo it this time.")
            continue
        try:
            head = git("rev-parse", "HEAD")
            try:
                merge_commit = len(git("rev-list", "--parents", "-n", "1", r["after"]).split()) > 2
                if merge_commit:
                    git("revert", "--no-edit", "-m", "1", r["after"])
                else:
                    git("revert", "--no-edit", f"{r['before']}..{r['after']}")
            except RuntimeError as exc:
                git("revert", "--abort", check=False)
                r["status"], changed = "needs attention", True
                lines.append(f"{r['branch']} made things worse ({'; '.join(bad)}) and could not be undone automatically: {exc}")
                continue
            ok, last = selftest()
            changed = True
            if not ok and not git("status", "--porcelain"):
                # an undo that breaks the self-test is worse than what it undoes: main goes back to where it was
                git("reset", "--keep", head)
                r.update(status="needs attention", worse=bad)
                lines.append(f"{r['branch']} made things worse ({'; '.join(bad)}), but undoing it breaks the self-test ({last[0]}), "
                             "so I took the undo back: it needs a look.")
                continue
            on_record(r["branch"], "undone", "; ".join(bad))
            r.update(status="reverted" if ok else "reverted, self-test failing", reverted_at=round(now.timestamp()), worse=bad)
            lines.append(f"Rolled back {r['branch']}: {'; '.join(bad)} since it was merged." + ("" if ok else f" The self-test fails after the rollback ({last[0]})."))
        finally:
            lock_release()
    if changed:
        save(rows)
    print("\n".join(lines) if lines else "No merged fixes to judge yet.")
    return 0


def status():
    rows = load()
    if not rows:
        print("No merged fixes recorded.")
    for r in rows[-10:]:
        print(f"{dt.datetime.fromtimestamp(r['t']):%d %b %H:%M}  {r['branch']}: {r['status']}" + (f" ({'; '.join(r['worse'])})" if r.get("worse") else ""))
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["propose"] and len(a) == 2:
        sys.exit(propose(a[1]))
    if a[:1] == ["proposals"]:
        sys.exit(proposals())
    if a[:1] == ["share"] and len(a) == 2:
        sys.exit(share(a[1]))
    if a[:1] == ["merge"] and len(a) == 2:
        sys.exit(merge(a[1]))
    if a[:1] == ["check"]:
        sys.exit(check())
    if a[:1] == ["status"]:
        sys.exit(status())
    sys.exit(__doc__)
