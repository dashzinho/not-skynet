"""18 Dec 2026: the product in a folder whose path has a space ("C:/Users/x/My Projects/it"). The change gate read
a path as far as its first space, so there no shell write into the product was seen at all: a redirect, a copy, a
git commit, with the path in quotes or not. Found by running the self-test from such a folder. Here the gate is
asked about a product at a path with a space, in the ways a shell line can spell it."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CODE = r"""import sys, json, os
sys.path.insert(0, sys.argv[1])
import changegate as G
print(json.dumps({k: bool(G.product_write(c)) for k, c in json.loads(sys.argv[2]).items()}))
"""


def run(check):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "My Projects", "it")
        os.makedirs(os.path.join(root, "app"))
        home = os.path.join(tmp, "home"); os.makedirs(home)
        R, W = root.replace("\\", "/"), root
        other = tmp.replace("\\", "/") + "/My Projects/else"
        cases = {
            "a redirect, in double quotes": f'echo hi > "{R}/app/x.py"',
            "a redirect, in single quotes": f"echo hi >> '{R}/app/x.py'",
            "a redirect, the space escaped": "echo hi > " + R.replace(" ", "\\ ") + "/app/x.py",
            "a copy into it": f'cp /tmp/r.md "{R}/README.md"',
            "a commit there": f'git -C "{R}" commit -am x',
            "a delete, backslashes": f'del "{W}\\app\\x.py"',
            "PowerShell": f"Set-Content -Path '{W}\\app\\x.py' -Value 1",
            "sed in place": f'sed -i s/a/b/ "{R}/app/x.py"',
            "READ: cat": f'cat "{R}/README.md"',
            "READ: git log": f'git -C "{R}" log --oneline -3',
            "READ: a copy out of it": f'cp "{R}/README.md" C:/Temp/r.md',
            "ELSEWHERE: a sibling folder": f'echo hi > "{other}/x.py"',
            "ELSEWHERE: the output of a read": f'cat "{R}/README.md" > /tmp/out.txt',
        }
        env = dict(os.environ, NOTSKYNET_ROOT=root, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        r = subprocess.run([sys.executable, "-c", CODE, os.path.join(ROOT, "app", "core", "engine", "guard"), json.dumps(cases)], capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the gate answers for a product in a folder with a space", False, (r.stderr or r.stdout)[-300:])
            return
        missed = [k for k, v in o.items() if not k.startswith(("READ", "ELSEWHERE")) and not v]
        wrong = [k for k, v in o.items() if k.startswith(("READ", "ELSEWHERE")) and v]
        check("every way of writing into a product whose folder has a space is caught", not missed, str(missed))
        check("reading it, and writing beside it, are still not taken for writes into it", not wrong, str(wrong))
