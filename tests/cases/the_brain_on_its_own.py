"""The brain works with no assistant running, so it has its own tests (app/core/memory/brain/tests, plain unittest, made-up people and no AI).
They run here with everything else: side by side, as each takes a few seconds."""
import glob, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.join(ROOT, "app", "core", "memory", "brain", "tests")


def run(check):
    parts = []
    for f in sorted(glob.glob(os.path.join(HERE, "test_*.py"))):
        # (each class by itself; one that only sets things up for others has no tests of its own)
        for name, body in re.findall(r"(?ms)^class (\w+)\([\w.]+\):\n(.*?)(?=^\S|\Z)", open(f, encoding="utf-8").read()):
            tests = re.findall(r"(?m)^    def (test_\w+)", body)
            # (a large one in pieces side by side: whole, it is what everything else waits for)
            for i in range(0, len(tests), 12):
                parts.append([f"{os.path.basename(f)[:-3]}.{name}.{t}" for t in tests[i:i + 12]])

    check("they were found", len(parts) > 30, str(len(parts)))

    def one(part):
        return subprocess.run([sys.executable, "-m", "unittest", *part], cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env={**os.environ, "PYTHONPATH": os.path.join(ROOT, "app", "core", "memory"), "PYTHONUTF8": "1"}, timeout=300)
    with ThreadPoolExecutor(4) as pool:
        for part, r in zip(parts, pool.map(one, parts)):
            check(f"the brain's own tests pass: {part[0]} and {len(part) - 1} more", r.returncode == 0 and re.search(rf"Ran {len(part)} ", r.stderr), f"ended with {r.returncode}: {r.stderr[-600:]}")
