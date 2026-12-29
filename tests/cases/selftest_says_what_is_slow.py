"""15 Dec 2026: the self-test takes about six minutes and said nothing about where they go; and it started one Python
per source file just to see that it parses (a second each on Windows, where the venv's python.exe is a launcher),
when the same interpreter can compile the same bytes where it stands. Each case now prints its seconds, the three
slowest are named at the end, and the files are compiled in the process. What the change gate and the merge guard
read stays as it was: "N passed, M failed" (app/core/evolve/change.py takes the last line that says "N passed";
app/core/evolve/fixguard.py takes the last line of all when everything passed), then one "FAIL ..." line per failure."""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    st = open(os.path.join(ROOT, "tests", "selftest.py"), encoding="utf-8").read()
    check("no Python is started per file to see that it parses", '"py_compile"' not in st and "compile(_fh.read(), f, \"exec\")" in st, "")
    check("...and the same files are still looked at: all of app (the .pyw too) and the abilities", 'glob.glob(os.path.join(ROOT, "app", "**", "*.py*"), recursive=True)' in st, "")
    summary = 'print(f"{passed} passed, {len(fails)} failed")'
    slow, case = st.find('print("slowest: "'), st.find("s  {_name}")
    check("each case prints its seconds, and the three slowest are named at the end", case > 0 and slow > case and "_took[:3]" in st, f"{case} {slow}")
    check("the summary line is what it was, after the timings and before the failures", st.count(summary) == 1 and slow < st.find(summary) < st.find('print("FAIL", f)'), "")
    # what its readers make of such an output
    out = "    0.4s  a_case\n   12.0s  b_case\nslowest: b_case 12.0s, a_case 0.4s\n1234 passed, 1 failed\nFAIL b_case: x: y\n"
    lines = out.strip().splitlines()
    got = next((l for l in reversed(lines) if re.search(r"\d+ passed", l)), "")
    failed = [l.strip() for l in lines if l.strip().startswith(("FAIL", "✗", "x "))]
    check("the change gate reads the same summary and the same failures from it", got == "1234 passed, 1 failed" and failed == ["FAIL b_case: x: y"], got)
    check("...and the merge guard, which reads the last line, still gets the summary when all passed", out.replace("1 failed\nFAIL b_case: x: y", "0 failed").strip().splitlines()[-1] == "1234 passed, 0 failed", "")
    # 19 Dec 2026: the cases run side by side, each in a process of its own; one that fails there is run again alone
    import subprocess, sys, tempfile, json
    d = tempfile.mkdtemp(prefix="st-")
    try:
        os.makedirs(os.path.join(d, "tests", "cases")); os.makedirs(os.path.join(d, "app", "core", "engine", "settings"))
        mark = os.path.join(d, "seen").replace("\\", "/")
        open(os.path.join(d, "tests", "cases", "a_steady.py"), "w").write("def run(check):\n    check('one', True)\n    check('two', True)\n")
        # fails the first time it is run, passes the second: what a check that lost a race to its neighbours does
        open(os.path.join(d, "tests", "cases", "b_once.py"), "w").write(f"import os\ndef run(check):\n    first = not os.path.exists('{mark}')\n    open('{mark}', 'w').close()\n    check('steady the second time', not first, 'first run')\n")
        open(os.path.join(d, "tests", "cases", "c_broken.py"), "w").write("def run(check):\n    check('never', False, 'always fails')\n")
        # only the runner itself: the part of the file that runs the cases, on this folder
        st2 = st.replace("\r\n", "\n")
        runner = st2[st2.index("# ---- the cases (tests/cases/*.py"):st2.index("# ---- every file still parses ----")] + st2[st2.index("_took = []\n_took_lock"):]
        head = f"import glob, json, os, re, subprocess, sys, time\nROOT = {d!r}\nPY = sys.executable\nfails, passed = [], 0\ndef check(name, ok, detail=''):\n    global passed\n    if ok:\n        passed += 1\n    else:\n        fails.append(f'{{name}}: {{detail}}')\n"
        open(os.path.join(d, "tests", "selftest.py"), "w", encoding="utf-8").write(head + runner)
        env = {k: v for k, v in os.environ.items() if k not in ("NOTSKYNET_SELFTEST_HOME", "NOTSKYNET_SELFTEST_JOBS")}
        r = subprocess.run([sys.executable, os.path.join(d, "tests", "selftest.py"), "--jobs", "3"], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=120)
        lines = (r.stdout or "").strip().splitlines()
        check("side by side: every check is counted once, and a case that fails only beside the others passes when run again alone",
              "3 passed, 1 failed" in lines and "run again alone: b_once, c_broken" in lines, (r.stdout + r.stderr)[-400:])
        check("...a case that fails alone too is still a failure, named as before, and the run says so", r.returncode == 1 and any(l.startswith("FAIL c_broken: never") for l in lines), (r.stdout + r.stderr)[-300:])
        os.remove(os.path.join(d, "seen"))
        r1 = subprocess.run([sys.executable, os.path.join(d, "tests", "selftest.py"), "--jobs", "1"], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=120)
        check("--jobs 1 runs them one after the other in one process, as before (no second run)", "2 passed, 2 failed" in (r1.stdout or "") and "run again alone" not in (r1.stdout or ""), (r1.stdout + r1.stderr)[-300:])
    finally:
        import shutil
        shutil.rmtree(d, ignore_errors=True)
