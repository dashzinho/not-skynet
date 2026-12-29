"""23 Dec 2026: the orb held 21 MB of memory and had 513 MB reserved. numpy's matrix library (OpenBLAS) sets memory
aside for each of the processor's threads as it is imported, about 32 MB each, in every helper that imports numpy,
and a PC that has promised away all it can hand out refuses the next program that asks. The helpers do small sums
with it, so each that runs all day asks for one thread, before its first import of numpy. Here: what each of them has
reserved once its imports are done, and that the setting stays with them: his session and whatever it runs keep every
thread (P.env() reaches both)."""
import ast, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = os.path.join(ROOT, "app")
HELPERS = ("features/ears/listener.py", "features/voice/tts_daemon.py", "features/screen/orb.pyw")
WORKER = "features/voice/engines/chatterbox_worker.py"      # (in a Python of its own, which not every PC has: read, not run)
VAR = "OPENBLAS_NUM_THREADS"
PATHS = [os.path.join(APP, d) for d in ("core", "features/ears", "features/voice", "features/screen")]


def head(rel):
    """The imports at the top of a helper, and what it sets in its environment, in their order: the rest is not run."""
    tree = ast.parse(open(os.path.join(APP, *rel.split("/")), encoding="utf-8-sig").read())
    return [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)) or ast.unparse(n).startswith("os.environ.setdefault(")]


def reserved(rel, env):
    """MB a process has reserved for itself after those imports."""
    code = "\n".join([f"import sys; sys.path[:0] = {PATHS!r}"] + [ast.unparse(n) for n in head(rel)] + ["import psutil; print('MB', psutil.Process().memory_info().private // 1048576)"])
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
    out = [l for l in r.stdout.splitlines() if l.startswith("MB ")]
    return int(out[-1][3:]) if out else (r.stderr or "")[-300:]


def run(check):
    src = open(os.path.join(APP, *WORKER.split("/")), encoding="utf-8").read()
    check(f"{WORKER}: one thread is asked for before numpy", 0 < src.find(f'os.environ.setdefault("{VAR}", "1")') < src.find("import numpy"), "")
    plain = {k: v for k, v in os.environ.items() if k != VAR}
    # (four at most: numpy's OpenBLAS is built for no more than 24, so with every thread of a large PC the gap stops growing)
    threads = min(os.cpu_count() or 1, 4)
    if os.name == "nt" and threads > 1:
        for rel in HELPERS:
            now, every = reserved(rel, plain), reserved(rel, {**plain, VAR: str(threads)})
            # (numpy will set this memory aside only when it is first used: OpenBLAS pull request 6125, October 2026.
            # The day this fails with both figures low, the lines in the helpers and this case can go.)
            check(f"{rel}: nothing is reserved for threads it never uses", isinstance(now, int) and isinstance(every, int) and every - now >= 20 * (threads - 1), f"{now} MB, {every} MB with {threads} threads")
    js = "const P = require('./app/core/engine/settings/paths'); console.log(JSON.stringify(Object.keys(P.env())))"
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env=plain)
    main = open(os.path.join(APP, "core", "engine", "run", "main.js"), encoding="utf-8").read()
    check("his session, his terminal and what they run keep every thread", "NOTSKYNET_HOME" in r.stdout and VAR not in r.stdout + main, (r.stdout + r.stderr)[-300:])
