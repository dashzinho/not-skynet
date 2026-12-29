"""15 Dec 2026, review: the merge lock was taken from a merge that was still running. A lock older than half an hour
counted as left behind even when its process lived, and the self-test had no time limit: when merge A's self-test
crawled, merge B took the lock and merged, A then failed, and its `reset --hard` erased B. A lock whose process runs
is never taken, whatever its age (that it is the same process is known by when it began, kept in the lock); a lock
whose process is gone is taken over; and the self-test counts as failed after its limit, and is ended with all it
started."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TAKE = r"""import json, sys, time
import notskynet_paths, fixguard as F
print(json.dumps({"got": F.lock_take(time.time() + float(sys.argv[1])), "started": F.pid_started(int(sys.argv[2]))}))
"""
SLOW = r"""import os, subprocess, sys, time
kid = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
open(os.path.join(os.environ["FAKE_TEST_DIR"], "pids"), "w").write(f"{os.getpid()} {kid.pid}")
time.sleep(120)
"""
RUN = r"""import json
import notskynet_paths, fixguard as F
F.SELFTEST_MAX = 3
ok, last = F.selftest()
print(json.dumps({"ok": ok, "last": last, "alive": [F.pid_alive(int(p)) for p in open(__import__("os").path.join(__import__("os").environ["FAKE_TEST_DIR"], "pids")).read().split()]}))
"""


def run(check):
    top = tempfile.mkdtemp(prefix="assistant-lock-")
    repo, home, ctl = os.path.join(top, "repo"), os.path.join(top, "home"), os.path.join(top, "ctl")
    for d in (os.path.join(repo, "tests"), os.path.join(home, "config"), os.path.join(home, "state"), ctl):
        os.makedirs(d)
    env = dict(os.environ, NOTSKYNET_ROOT=repo, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1", FAKE_TEST_DIR=ctl,
               NOTSKYNET_LAYOUT=os.path.join(ROOT, "app", "core", "engine", "settings", "layout.json"))
    lock = os.path.join(home, "state", "merge.lock")

    def take(ahead, pid=0):
        r = subprocess.run([sys.executable, "-c", TAKE, str(ahead), str(pid or os.getpid())], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", timeout=60)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            return {"got": "ERROR " + (r.stderr or r.stdout)[-300:], "started": None}

    def put(o):
        with open(lock, "w", encoding="utf-8") as f:
            json.dump(o, f)
    held = lambda: os.path.exists(lock) and json.load(open(lock, encoding="utf-8")).get("pid")

    # a merge that runs (this test's own process), its lock 31 minutes old
    mine = take(0)["started"]
    put({"pid": os.getpid(), "t": round(time.time()), **({"started": mine} if mine else {})})
    got = take(31 * 60)["got"]
    check("31 minutes on, the lock of a merge whose process still runs is not taken: busy", "another merge is being tested" in got and held() == os.getpid(), got)
    put({"pid": os.getpid(), "t": round(time.time())})
    got = take(31 * 60)["got"]
    check("...also a lock that does not say when its process began (written by an older version)", "another merge is being tested" in got and held() == os.getpid(), got)
    # a process that is gone
    gone = subprocess.Popen([sys.executable, "-c", "pass"]); gone.wait()
    put({"pid": gone.pid, "t": round(time.time())})
    got = take(31 * 60)["got"]
    check("the lock of a process that is gone is taken over", got == "" and held() not in (None, False, gone.pid), got)
    os.remove(lock)
    # the same number, another process: a lock that names this pid but another start time was not written by it
    if mine:
        put({"pid": os.getpid(), "t": round(time.time()), "started": mine - 3600})
        got = take(60)["got"]
        check("a process that only has the number of the one that took the lock (it began at another time) does not hold it", got == "" and held() != os.getpid(), got)
        os.remove(lock)
    check("when a process began can be read on this system", mine is not None and mine > 0, str(mine))
    # the lock a merge writes says when its process began (read back from the one just taken)
    r = subprocess.run([sys.executable, "-c", "import notskynet_paths; import fixguard as F, json; F.lock_take(); print(open(F.LOCK).read()); F.lock_release()"], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", timeout=60)
    try:
        wrote = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        wrote = {"error": (r.stderr or r.stdout)[-300:]}
    check("the lock holds the process, the time, and when the process began; it is gone when released", wrote.get("pid", 0) > 0 and wrote.get("started", 0) > 0 and not os.path.exists(lock), str(wrote))

    # a self-test that never ends
    with open(os.path.join(repo, "tests", "selftest.py"), "w", encoding="utf-8") as f:
        f.write(SLOW)
    t0 = time.time()
    r = subprocess.run([sys.executable, "-c", RUN], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", timeout=120)
    took = time.time() - t0
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = {"error": (r.stderr or r.stdout)[-300:]}
    try:
        check("a self-test that does not end counts as failed when its time is up", o.get("ok") is False and "had not ended" in " ".join(o.get("last") or []) and took < 60, f"{o} after {took:.0f} s")
        check("...and it is ended, with what it started", o.get("alive") == [False, False], str(o))
    finally:
        try:                                                       # (whatever happened, nothing of this test is left running)
            for p in open(os.path.join(ctl, "pids")).read().split():
                if os.name == "nt":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", p], capture_output=True)
                else:
                    os.kill(int(p), 9)
        except Exception:
            pass
    src = open(os.path.join(ROOT, "app", "core", "evolve", "fixguard.py"), encoding="utf-8").read()
    check("the limit of the real self-test is twenty minutes", "SELFTEST_MAX = 20 * 60" in src, "")
