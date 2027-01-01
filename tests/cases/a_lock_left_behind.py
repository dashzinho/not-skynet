"""They cut him off while a tool of his was writing, and it was stopped in the middle: the lock it left held up every call after it for half
a minute. A lock nobody holds open is taken over at once; one that is held is waited for."""
import os, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOLD = "import sys, time\nimport notskynet_paths as P\nwith P.lock(sys.argv[1]):\n    print('held', flush=True)\n    time.sleep(60)\n"


def run(check):
    if os.name != "nt":
        return
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import notskynet_paths as P
    env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")}
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "bills.json")
        p = subprocess.Popen([sys.executable, "-c", HOLD, f], stdout=subprocess.PIPE, text=True, env=env, cwd=ROOT)
        try:
            p.stdout.readline(); busy = False
            try:
                with P.lock(f, wait=0.5):
                    pass
            except TimeoutError:
                busy = True
            check("a lock that is held is waited for, and never taken", busy and os.path.exists(f + ".lock"))
        finally:
            p.kill(); p.wait(); p.stdout.close()
        t0 = time.time(); left = os.path.exists(f + ".lock")
        with P.lock(f):
            pass
        check("one left by a call that was stopped is taken over at once", left and time.time() - t0 < 2, f"{left} {time.time() - t0:.1f}")
        add = "import sys, notskynet_paths as P\nfor _ in range(25):\n    with P.lock(sys.argv[1]):\n        n = int(open(sys.argv[1]).read()); open(sys.argv[1], 'w').write(str(n + 1))\n"
        open(f, "w").write("0")
        ps = [subprocess.Popen([sys.executable, "-c", add, f], env=env, cwd=ROOT) for _ in range(6)]
        codes = [q.wait(60) for q in ps]
        check("six calls at once lose nothing", open(f).read() == "150" and not any(codes), f"{open(f).read()} {codes}")
