"""13 Dec 2026: what Assistant made or downloaded himself (registered with app/core/engine/guard/created.py) he may delete without a
yes; anything else, a way up out of it, or a wildcard still needs one."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = os.path.join(os.path.expanduser("~"), "Assistant", "venv", "Scripts", "python.exe")
GUARD = os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")
CREATED = os.path.join(ROOT, "app", "core", "engine", "guard", "created.py")


def denied(cmd, env, tool="PowerShell"):
    r = subprocess.run([PY, GUARD], input=json.dumps({"tool_name": tool, "tool_input": {"command": cmd}}), capture_output=True, text=True, env=env)
    return "deny" in r.stdout


def run(check):
    with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory(dir=os.path.expanduser("~")) as place:
        env = dict(os.environ, ASSISTANT="1", NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT)
        mine = os.path.join(place, "unpacked")
        os.makedirs(os.path.join(mine, "inner"))
        open(os.path.join(mine, "inner", "a.txt"), "w").close()
        other = os.path.join(place, "his.txt")
        open(other, "w").close()
        m, o = mine.replace("\\", "/"), other.replace("\\", "/")
        check("before registering, deleting it is blocked", denied(f'Remove-Item -Recurse -Force "{m}"', env))
        r = subprocess.run([PY, CREATED, "register", mine], capture_output=True, text=True, env=env)
        check("register succeeds for a fresh folder", r.returncode == 0)
        check("a registered folder may be deleted", not denied(f'Remove-Item -Recurse -Force "{m}"', env))
        check("...and a file inside it (bash rm)", not denied(f'rm -f "{m}/inner/a.txt"', env, "Bash"))
        check("an unregistered file beside it is blocked", denied(f'Remove-Item "{o}"', env))
        check("one unregistered target among registered ones is blocked", denied(f'rm -rf "{m}" "{o}"', env, "Bash"))
        check("a way up out of the registered folder is blocked", denied(f'rm -f "{m}/../his.txt"', env, "Bash"))
        check("a wildcard is blocked", denied(f'Remove-Item "{m}/*"', env))
        check("a wildcard on the parent is blocked", denied(f'rm -rf "{place.replace(chr(92), "/")}/*"', env, "Bash"))
        check("a second command riding along is blocked", denied(f'rm -rf "{m}"; rm -f "{o}"', env, "Bash"))
        r = subprocess.run([PY, CREATED, "register", os.path.expanduser("~")], capture_output=True, text=True, env=env)
        check("the home folder cannot be registered", r.returncode != 0)
        r = subprocess.run([PY, CREATED, "register", mine + "/*"], capture_output=True, text=True, env=env)
        check("a wildcard cannot be registered", r.returncode != 0)
