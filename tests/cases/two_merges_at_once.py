"""15 Dec 2026: two finishes could overlap and one erase the other. fixguard.py merge had no lock, and its self-test
takes five minutes: a second merge could land during the first one's test, and when the first then failed, its
`reset --hard` to where main had been took the second merge with it. Here, in a small repository of its own with a
self-test that waits: a second merge during the first is refused ("busy ... retry") and changes nothing; the first can
fail and go back without touching anything else; the lock is gone afterwards, whatever happened; and a lock left by a
process that is gone is taken over. (The same day, review: one older than half an hour was taken over too, from a
process that still ran, which is the overlap again: see merge_lock_taken_from_a_live_merge.py. A lock whose process
runs is never taken.) `change.py list` marks a change older than 7 days."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SELFTEST = r'''import os, sys, time
d = os.environ["FAKE_TEST_DIR"]
open(os.path.join(d, "started"), "a").write("x")
end = time.time() + 40
while os.path.exists(os.path.join(d, "hold")) and time.time() < end:
    time.sleep(0.05)
ok = open(os.path.join(d, "result")).read().strip() == "pass"
print("3 passed, 0 failed" if ok else "2 passed, 1 failed")
sys.exit(0 if ok else 1)
'''


def run(check):
    top = tempfile.mkdtemp(prefix="assistant-merge-")
    repo, home, ctl = os.path.join(top, "repo"), os.path.join(top, "home"), os.path.join(top, "ctl")
    for d in (os.path.join(repo, "tests"), os.path.join(repo, "app", "core", "evolve"), os.path.join(home, "config"), os.path.join(home, "state"), ctl):
        os.makedirs(d)
    with open(os.path.join(repo, "app", "core", "evolve", "selfreport.py"), "w", encoding="utf-8") as f:      # (how he was doing before: nothing to measure here)
        f.write('def analyse(since, until=None):\n    return {"rates": {}}\n')
    with open(os.path.join(repo, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("__pycache__/\n")
    with open(os.path.join(home, "config", "settings.json"), "w", encoding="utf-8") as f:
        json.dump({"developer": True}, f)

    def git(*a):
        r = subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=nobody", "-c", "commit.gpgsign=false", *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.stdout.strip()
    git("init", "-q", "-b", "main")
    for k, v in (("user.name", "t"), ("user.email", "nobody"), ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
        git("config", k, v)
    with open(os.path.join(repo, "tests", "selftest.py"), "w", encoding="utf-8") as f:
        f.write(SELFTEST)
    open(os.path.join(repo, "base.txt"), "w").write("base\n")
    git("add", "-A"); git("commit", "-q", "-m", "base")
    for b in ("one", "two"):
        git("checkout", "-q", "-b", "change/" + b, "main")
        open(os.path.join(repo, b + ".txt"), "w").write(b + "\n")
        git("add", "-A"); git("commit", "-q", "-m", b)
    git("checkout", "-q", "main")
    base = git("rev-parse", "HEAD")
    if not base:
        check("a repository to merge in could be made", False, "git did not answer"); return

    env = dict(os.environ, NOTSKYNET_ROOT=repo, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1", FAKE_TEST_DIR=ctl,
               NOTSKYNET_LAYOUT=os.path.join(ROOT, "app", "core", "engine", "settings", "layout.json"))
    fg = [sys.executable, os.path.join(ROOT, "app", "core", "evolve", "fixguard.py")]
    lock = os.path.join(home, "state", "merge.lock")
    put = lambda name, text="": open(os.path.join(ctl, name), "w").write(text)
    has = lambda f: os.path.exists(os.path.join(repo, f))

    def merge(b):
        r = subprocess.run(fg + ["merge", "change/" + b], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", timeout=120)
        return r.returncode, (r.stdout or r.stderr).strip()

    # the first merge is in its self-test (which will fail); the second arrives
    put("hold"); put("result", "fail")
    first = subprocess.Popen(fg + ["merge", "change/one"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, encoding="utf-8", errors="replace")
    try:
        end = time.time() + 60
        while not os.path.exists(os.path.join(ctl, "started")) and time.time() < end and first.poll() is None:
            time.sleep(0.05)
        during = os.path.exists(lock)
        held = {}
        try:
            held = json.load(open(lock, encoding="utf-8"))
        except Exception:
            pass
        code2, said2 = merge("two")
        check("while one merge is being tested, a second is refused with \"busy ... retry\" and changes nothing",
              code2 == 1 and "busy" in said2 and "retry" in said2 and not has("two.txt"), said2[:200])
        check("...the lock is a file with the process and the time of the one that holds it", during and isinstance(held.get("pid"), int) and held["pid"] > 0 and abs(held.get("t", 0) - time.time()) < 120, str(held))
        os.remove(os.path.join(ctl, "hold"))
        said1 = first.communicate(timeout=120)[0].strip()
    finally:
        if first.poll() is None:
            first.kill()
    check("the first, whose self-test failed, went back to where main was, and took nothing else with it",
          first.returncode == 1 and "Not merged: the self-test failed" in said1 and git("rev-parse", "HEAD") == base and not has("one.txt"), said1[:200])
    check("the lock is released when a merge fails", not os.path.exists(lock), "")
    # afterwards the second goes in
    put("result", "pass")
    code, said = merge("two")
    check("...and the one that was refused merges on the retry", code == 0 and said.startswith("Merged change/two") and has("two.txt") and not os.path.exists(lock), said[-400:])
    # a lock left behind: by a process that is gone, or older than half an hour
    gone = subprocess.Popen([sys.executable, "-c", "pass"]); gone.wait()
    with open(lock, "w", encoding="utf-8") as f:
        json.dump({"pid": gone.pid, "t": round(time.time())}, f)
    code, said = merge("one")
    check("a lock whose process is gone is taken over", code == 0 and has("one.txt") and not os.path.exists(lock), said[-400:])
    git("reset", "-q", "--hard", base)
    with open(lock, "w", encoding="utf-8") as f:
        json.dump({"pid": os.getpid(), "t": round(time.time()) - 31 * 60}, f)
    code, said = merge("two")
    check("...but one older than half an hour whose process still runs is not: busy, and nothing changes",
          code == 1 and "busy" in said and not has("two.txt") and os.path.exists(lock), said[-400:])
    with open(lock, "w", encoding="utf-8") as f:
        json.dump({"pid": os.getpid(), "t": round(time.time()) - 60}, f)
    code, said = merge("two")
    check("a fresh lock of a process that runs is never taken over, and never removed by the one it refused",
          code == 1 and "busy" in said and not has("two.txt") and os.path.exists(lock), said[-400:])
    os.remove(lock)
    src = open(os.path.join(ROOT, "app", "core", "evolve", "fixguard.py"), encoding="utf-8").read()
    check("the undo of a merge that made things worse (check) waits for the same lock", src.count("lock_take()") >= 2 and src.count("lock_release()") >= 2 and "os.O_EXCL" in src, "")

    # 29 Dec 2026: every update waited for the whole self-test twice, the second time on the very same files
    def after_tests(b, tree):                             # (change.py finish: the merge, told in its own process what was tested)
        n = len(open(os.path.join(ctl, "started")).read())
        r = subprocess.run([sys.executable, "-c", "import notskynet_paths; import change, sys; c, s = change.merge(sys.argv[1], sys.argv[2]); print(s); sys.exit(c)", "change/" + b, tree],
                           capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", timeout=120)
        return r.returncode, (r.stdout or r.stderr).strip(), len(open(os.path.join(ctl, "started")).read()) - n
    git("reset", "-q", "--hard", base)
    code, said, ran = after_tests("one", git("rev-parse", "change/one^{tree}"))
    check("what is merged is, file for file, what was just tested: it is not tested a second time, and that is said",
          code == 0 and ran == 0 and has("one.txt") and "file for file" in said, f"{ran} {said[-300:]}")
    code, said, ran = after_tests("two", git("rev-parse", "change/two^{tree}"))
    check("...main moved meanwhile, so it is something nobody tested: the whole self-test runs on it", code == 0 and ran == 1 and has("two.txt") and "the self-test passed" in said, f"{ran} {said[-300:]}")
    git("reset", "-q", "--hard", base); put("result", "fail")
    code, said, ran = after_tests("one", "")
    check("...a copy that was changed while its test ran is tested again too, and a failure takes it out", code == 1 and ran == 1 and not has("one.txt"), f"{ran} {said[-300:]}")
    code, said = merge("one")
    check("...and from the command line a merge is always tested, whatever is said there", code == 1 and not has("one.txt") and "sys.argv" in src and "tested=" not in src[src.index('if __name__ == "__main__"'):], said[-300:])

    # change.py list: a change left for more than a week is marked
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import importlib
    C = importlib.import_module("change")
    work = tempfile.mkdtemp(prefix="assistant-work-")
    for n in ("fresh", "left"):
        os.makedirs(os.path.join(work, n))
    was = (C.WORK, C.branch_of, C.git)
    try:
        C.WORK, C.branch_of, C.git = work, (lambda n: "change/x-" + n), (lambda *a, **k: "")
        C.age_days_was = C.age_days
        days = {"fresh": 2, "left": 9}
        C.age_days = lambda n, now=None: days[n]
        out = C.listing()
        C.age_days = C.age_days_was
        # (17 Dec 2026: "+ 60": on GitHub's machine the folder's birth time was a few milliseconds after time.time(),
        # whose clock ticks coarsely on Python 3.12, and ten days less a moment counted as nine)
        real = C.age_days("left", now=time.time() + 10 * 86400 + 60)
    finally:
        C.WORK, C.branch_of, C.git = was
    ch = {c["name"]: c for c in out["changes"]}
    check("change.py list marks a change older than 7 days, says so in a note, and leaves a fresh one alone",
          ch["left"].get("old") is True and ch["left"]["days"] == 9 and "old" not in ch["fresh"] and "left" in out.get("note", "") and "fresh" not in out.get("note", "") and real == 10, str(out) + str(real))
