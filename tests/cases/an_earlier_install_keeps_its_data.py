"""20 Dec 2026: the product was renamed, and with it the instance folder, the path module and the settings' prefix.
An install made before must start with its own data, not as a new, empty assistant beside the old folder: the folder
is moved once (engine/run/moved.js) and what the assistant wrote for himself is brought to the new names."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OLD, NEW = ".aiss" + "istant", ".notskynet"
JS = r"""
const m = require(process.argv[1]);
const env = JSON.parse(process.argv[3]);
const r = m.move(process.argv[2], env);
console.log(JSON.stringify({ r, home: env.NOTSKYNET_HOME || null }));
"""


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def move(home, env=None):
    r = subprocess.run(["node", "-e", JS, os.path.join(ROOT, "app", "core", "engine", "run", "moved.js"), home, json.dumps(env or {})], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {"err": r.stderr[-300:]}


def run(check):
    old_mod, old_env = "aiss" + "istant_paths", "AISS" + "ISTANT_"
    with tempfile.TemporaryDirectory() as home:
        was, now = os.path.join(home, OLD), os.path.join(home, NEW)
        put(os.path.join(was, "config", "settings.json"), '{"harness": "claude-code", "note": "~/%s/brain"}\n' % OLD)
        put(os.path.join(was, "brain", "tools", "mine.py"), "import %s as P\nimport os\nh = os.environ['%sHOME']\n" % (old_mod, old_env))
        put(os.path.join(was, "brain", "journal", "day.md"), "he said ~/%s once\n" % OLD)
        put(os.path.join(was, "brain", "pic.json"), "\xff\xfe not text")
        with open(os.path.join(was, "brain", "pic.json"), "wb") as f:
            f.write(b"\xff\xfe\x00\x01" + old_env.encode())
        out = move(home)
        check("the earlier folder becomes the new one", out.get("r", {}).get("moved") is True and os.path.isdir(now) and not os.path.exists(was), str(out))
        tool = open(os.path.join(now, "brain", "tools", "mine.py"), encoding="utf-8").read() if os.path.isdir(now) else ""
        check("a tool he wrote finds the module and the settings by their new names", "import notskynet_paths as P" in tool and "NOTSKYNET_HOME" in tool and old_env not in tool, tool)
        sett = open(os.path.join(now, "config", "settings.json"), encoding="utf-8").read() if os.path.isdir(now) else ""
        check("a path in his settings points into the new folder", "~/%s/brain" % NEW in sett and json.loads(sett or "{}").get("harness") == "claude-code", sett)
        day = open(os.path.join(now, "brain", "journal", "day.md"), encoding="utf-8").read() if os.path.isdir(now) else ""
        check("his history is left as it was written", OLD in day, day)
        raw = open(os.path.join(now, "brain", "pic.json"), "rb").read() if os.path.isdir(now) else b""
        check("and a file that is not text is not touched", raw == b"\xff\xfe\x00\x01" + old_env.encode(), "")
        check("a note says it was done", os.path.isfile(os.path.join(now, "state", "moved.json")), "")
        again = move(home)
        check("a second start moves nothing", again.get("r", {}).get("kept") == "there", str(again))
    with tempfile.TemporaryDirectory() as home:
        put(os.path.join(home, OLD, "config", "settings.json"), "{}\n")
        out = move(home, {"NOTSKYNET_HOME": os.path.join(home, "elsewhere")})
        check("a folder given by the setting is nobody's to move", out.get("r", {}).get("kept") == "given" and os.path.isdir(os.path.join(home, OLD)), str(out))
    with tempfile.TemporaryDirectory() as home:
        out = move(home)
        check("a new PC has nothing to move", out.get("r", {}).get("kept") == "none" and not os.path.exists(os.path.join(home, NEW)), str(out))
    with tempfile.TemporaryDirectory() as home:
        put(os.path.join(home, OLD, "config", "settings.json"), "{}\n")
        env = dict(os.environ, USERPROFILE=home, HOME=home); env.pop("NOTSKYNET_HOME", None)
        r = subprocess.run(["node", "-e", "console.log(require(process.argv[1]).CONFIG)", os.path.join(ROOT, "app", "core", "engine", "settings", "paths.js")], capture_output=True, text=True, env=env, timeout=60)
        check("a folder that could not be moved yet is still the instance (the app)", r.stdout.strip().endswith(os.path.join(OLD, "config")), r.stdout + r.stderr[-200:])
        import sys
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import notskynet_paths as P; print(P.HOME_DIR)", os.path.join(ROOT, "app", "core", "engine", "settings")], capture_output=True, text=True, env=env, timeout=60)
        check("and for his tools", r.stdout.strip().endswith(OLD), r.stdout + r.stderr[-200:])
    main = open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8").read()
    check("the move happens before anything looks for the instance", 0 < main.find("require('./moved').move()") < main.find("require('../settings/paths')"), "")
