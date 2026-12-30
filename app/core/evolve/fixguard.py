"""Merges a tested change to the product into main, the safe way (change.py finish calls it, for the person who works on the
product). Never the assistant himself: he changes only what is in the person's own folder, so that every installation can take
the next version (30 Dec 2026: one commit of his in the product, and "git pull" no longer went through).

merge <branch>   Only with a clean working tree; the self-test runs afterwards, and main goes back to where it was if it fails.
                 One at a time: while one merge is being tested a second is refused ("busy ... retry"; the lock is
                 <state>/merge.lock)."""
import datetime as dt, json, os, subprocess, sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

ROOT = P.ROOT
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PY = sys.executable
NOT_HIS = ("the framework is the same for everyone who installs it, and is changed by a person only. Do what they want in their own folder "
           "(an ability, a skill, rules.md), and put what the framework itself needs on the list: openitems.py seen KEY \"what is wrong or missing\" --framework")


def his():
    """Is this one of the assistant's own sessions (the app marks each of them)?"""
    return os.environ.get("ASSISTANT") == "1"


def git(*a, check=True):
    r = subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def trunk():
    """The branch that runs: main, or where there is none the one checked out (the installer brings only "stable")."""
    if git("rev-parse", "-q", "--verify", "refs/heads/main", check=False):
        return "main"
    b = git("rev-parse", "--abbrev-ref", "HEAD", check=False)
    return b if b and b != "HEAD" and not b.startswith("change/") else "main"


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


def merge(branch, tested=""):
    """tested: the tree (git's name for the whole content) the full self-test has just passed on, from change.py finish in
    this same process. It is no option of the command line: from there a merge is always tested."""
    if his():
        print(f"Not merged: {NOT_HIS}.")
        return 1
    busy = lock_take()
    if busy:
        print(f"Not merged: busy, {busy}. Nothing was changed; retry when it is done (a few minutes).")
        return 1
    try:
        return merge_locked(branch, tested)
    finally:
        lock_release()


def merge_locked(branch, tested=""):
    if his():
        print(f"Not merged: {NOT_HIS}.")
        return 1
    if git("status", "--porcelain"):
        print("Not merged: there are uncommitted changes in Assistant. Commit or stash them first.")
        return 1
    if git("rev-parse", "--abbrev-ref", "HEAD") != trunk():
        print("Not merged: Assistant is not on the main branch.")
        return 1
    before = git("rev-parse", "HEAD")
    # (always a merge commit, never a fast-forward: it can then be undone by a revert if a reset is not possible)
    r = subprocess.run(["git", "-C", ROOT, "merge", "--no-ff", "-m", f"Merge branch '{branch}'", branch], capture_output=True, text=True)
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
    print(f"Merged {branch} ({git('rev-list', '--count', f'{before}..{after}')} commits); {'it is, file for file, what the self-test just passed on' if same else 'the self-test passed'}.")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["merge"] and len(sys.argv) == 3:
        sys.exit(merge(sys.argv[2]))
    sys.exit(__doc__)
