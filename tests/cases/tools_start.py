"""21 Nov 2026: a tool that cannot even start (chrome.py lost its paths import in the rework and crashed with a
NameError, while its unit test patched the missing name in) must fail here. Each tool of the product is started for
real, with harmless arguments, and must not end in a Python traceback."""
import os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
RUNS = [
    ("app/features/abilities/pc/chrome.py", ["--which"]),
    ("app/features/abilities/pc/context.py", []),
    ("app/features/abilities/pc/pcctl.py", ["appvolume", "nothing-running", "get"]),
    ("app/features/reminders/remind.py", ["list"]),
    ("app/features/reminders/nudge.py", ["list"]),
    ("app/core/memory/record/checks.py", []),
    ("app/core/memory/record/links.py", ["--broken"]),
    ("app/core/memory/record/semantic.py", []),
    ("app/core/memory/record/day.py", ["yesterday"]),
    ("app/core/evolve/openitems.py", ["framework"]),
]


def run(check):
    env = dict(os.environ, NOTSKYNET_ROOT=ROOT, PYTHONUTF8="1")
    for rel, args in RUNS:
        r = subprocess.run([PY, os.path.join(ROOT, *rel.split("/")), *args], capture_output=True, text=True, env=env, timeout=60, encoding="utf-8", errors="replace")
        check(f"{rel} starts", "Traceback" not in r.stderr, r.stderr.strip()[-200:])
