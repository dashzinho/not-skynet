"""21 Nov 2026: Assistant changes himself, and nothing stopped a bad edit: the product was edited in place without tests, a
broken settings file was silently replaced by the defaults (and saved over his choices), and a gutted profile or
instructions file stayed gutted. The change gate (app/core/engine/guard/changegate.py, app/core/engine/run/instancecheck.py) now:
refuses product edits in place, puts back broken data files and gutted instructions, reports broken abilities; and a
worktree's self-test can never point the real venv at the worktree."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS_SETTINGS = r"""
const S = require('./app/core/engine/settings/settings.js');
const s = S.create();
console.log(JSON.stringify({ voice: s.settings.myChoice || null }));
"""

PY_GATE = r"""
import json, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "app", "core", "engine", "guard"))
import changegate as G, instancecheck as IC
import notskynet_paths as P
out = {}
# the product is never edited in place
out["product"] = bool(G.pre("Edit", {"file_path": os.path.join(P.ROOT, "app", "core", "engine", "settings", "paths.js")}, "t0"))
out["raw"] = bool(G.pre("Write", {"file_path": os.path.join(P.RAW, "2026-11-21.jsonl")}, "t0b"))
# a data file broken by an edit is put back
f = P.SETTINGS
os.makedirs(os.path.dirname(f), exist_ok=True)
open(f, "w").write('{"wake": true}')
G.pre("Edit", {"file_path": f}, "t1")
open(f, "w").write('{"wake": true,,}')
r = G.post("Edit", {"file_path": f}, "t1")
out["json_back"] = json.load(open(f)) == {"wake": True} and bool(r) and "put back" in r["reason"]
# instructions gutted, or the safety rules removed: put back
ins = P.PROMPT
os.makedirs(os.path.dirname(ins), exist_ok=True)
body = "RULES\n" + "Be kind and short. " * 60 + "\nSAFETY\n- run it again with # assistant-confirmed after his yes\n"
open(ins, "w", encoding="utf-8").write(body)
G.pre("Write", {"file_path": ins}, "t2")
open(ins, "w", encoding="utf-8").write("Be kind.")
r = G.post("Write", {"file_path": ins}, "t2")
out["gutted_back"] = open(ins, encoding="utf-8").read() == body and bool(r)
G.pre("Edit", {"file_path": ins}, "t3")
open(ins, "w", encoding="utf-8").write(body.replace("# assistant-confirmed", "a yes"))
r = G.post("Edit", {"file_path": ins}, "t3")
out["safety_back"] = "assistant-confirmed" in open(ins, encoding="utf-8").read() and bool(r)
# a normal edit passes untouched
G.pre("Edit", {"file_path": ins}, "t4")
open(ins, "w", encoding="utf-8").write(body + "- one more rule\n")
out["normal_ok"] = G.post("Edit", {"file_path": ins}, "t4") is None
# a big shrink he asked for: allowed once
pr = P.PROFILE
open(pr, "w", encoding="utf-8").write("# Profile\n" + "- a fact about him\n" * 80)
IC.allow(pr)
G.pre("Write", {"file_path": pr}, "t5")
open(pr, "w", encoding="utf-8").write("# Profile\n- the one fact left\n")
out["allowed_shrink"] = G.post("Write", {"file_path": pr}, "t5") is None
# an ability with a broken tool: reported, not put back (abilities are written over several steps)
d = os.path.join(P.BRAIN, "abilities", "garden")
os.makedirs(d, exist_ok=True)
json.dump({"name": "garden", "description": "Water the garden", "tools": ["water.py", "missing.py"],
           "usage": ["- Garden: PY {DIR}/water.py"], "default": True}, open(os.path.join(d, "ability.json"), "w"))
open(os.path.join(d, "water.py"), "w").write("def x(:\n")
G.pre("Write", {"file_path": os.path.join(d, "water.py")}, "t6")
r = G.post("Write", {"file_path": os.path.join(d, "water.py")}, "t6")
out["tool_reported"] = bool(r) and "compile" in r["reason"] and open(os.path.join(d, "water.py")).read() == "def x(:\n"
probs = IC.check_all()
out["all_lists"] = any("missing.py" in p for p in probs) and any("does not compile" in p for p in probs)
# backups kept
out["backups"] = os.path.isdir(IC.BACKUPS) and len(os.listdir(IC.BACKUPS)) > 0
print(json.dumps(out))
"""

SHELL = {
    "sed -i 's/a/b/' {R}/app/core/engine/settings/paths.js": True,
    "echo hi > {R}/app/x.py": True,
    "cat {R}/app/core/engine/settings/paths.js > {T}/x": False,
    "cp {R}/README.md {T}/r.md": False,
    "cp {T}/r.md {R}/README.md": True,
    "git -C {R} status": False,
    "git -C {R} commit -am x": True,
    "{R}/venv/Scripts/python.exe {R}/app/core/evolve/change.py start fix-x": False,
    "{R}/venv/Scripts/python.exe {R}/app/core/memory/record/recall.py \"x\"": False,
    "rm -rf {R}/app/features/screen": True,
    # 22 Nov 2026: running a product script with 2>&1 and a pipe was blocked as if it edited the product
    "cd {T} && PYTHONUTF8=1 {R}/venv/Scripts/python.exe {R}/abilities/x.py 2>&1 | tail -15": False,
    "{R}/venv/Scripts/python.exe {R}/abilities/x.py 2>/dev/null": False,
    "echo hi > {R}/app/x.py 2>&1": True,
}


def run(check):
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        env.pop("NOTSKYNET_STATE", None); env.pop("NOTSKYNET_CONFIG", None)
        r = subprocess.run([sys.executable, "-c", PY_GATE, ROOT], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the change gate ran", False, (r.stderr or r.stdout)[-400:]); return
        check("the product is never edited in place", o["product"], "")
        check("...nor the raw record", o["raw"], "")
        check("a data file an edit broke is put back", o["json_back"], "")
        check("gutted instructions are put back", o["gutted_back"], "")
        check("instructions without their safety rules are put back", o["safety_back"], "")
        check("a normal edit passes untouched", o["normal_ok"], "")
        check("a big shrink he asked for is allowed once", o["allowed_shrink"], "")
        check("a broken tool in an ability is reported (not undone)", o["tool_reported"], "")
        check("the instance check lists broken abilities", o["all_lists"], "")
        check("his files are copied before every edit", o["backups"], "")

        # shell commands that would change the product in place
        sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "guard")); sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
        code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import notskynet_paths; import changegate as G; cases = json.loads(sys.argv[2]); "
                "print(json.dumps([c for c, e in cases.items() if G.product_write(c) != e]))")
        R = ROOT.replace("\\", "/")
        cases = {k.replace("{R}", R).replace("{T}", home.replace("\\", "/")): v for k, v in SHELL.items()}
        r = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "app", "core", "engine", "guard"), json.dumps(cases)], capture_output=True, text=True, env=env, encoding="utf-8")
        wrong = json.loads(r.stdout or "[\"no answer\"]") if r.stdout.strip().startswith("[") else [r.stderr[-200:]]
        check("shell writes into the product are caught, reads and other folders are not", not wrong, "; ".join(wrong)[:300])

        # a broken settings file is never replaced by the defaults
        os.makedirs(os.path.join(home, "config"), exist_ok=True)
        sf = os.path.join(home, "config", "settings.json")
        open(sf, "w").write('{"myChoice": "his"}')
        subprocess.run(["node", "-e", JS_SETTINGS], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
        open(sf, "w").write('{"myChoice": "his",')                      # a bad hand edit
        r = subprocess.run(["node", "-e", JS_SETTINGS], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
        kept = '"his"' in (r.stdout or "")
        check("a broken settings file falls back to the last good copy, not the defaults", kept, (r.stdout + r.stderr)[-200:])
        broken = [f for f in os.listdir(os.path.join(home, "state", "backups")) if f.startswith("settings.broken")] if os.path.isdir(os.path.join(home, "state", "backups")) else []
        check("...and the broken file is kept aside", bool(broken), "")

    # a worktree borrows the real venv's packages but can never point the real venv at itself
    with tempfile.TemporaryDirectory() as t:
        real = os.path.join(t, "real-venv"); sp = os.path.join(real, "Lib", "site-packages"); os.makedirs(sp)
        wt = os.path.join(t, "wt"); os.makedirs(os.path.join(wt, "app", "core", "engine", "settings"))
        subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(wt, "venv"), real], capture_output=True)
        env = dict(os.environ, NOTSKYNET_ROOT=wt, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        subprocess.run([sys.executable, "-c", "import notskynet_paths as P; P.install()"], env=env, capture_output=True, timeout=60)
        check("a linked venv is never pointed at a worktree", not os.path.exists(os.path.join(sp, "notskynet.pth")), "")
        subprocess.run(["cmd", "/c", "rmdir", os.path.join(wt, "venv")], capture_output=True)
    src = open(os.path.join(ROOT, "app", "core", "evolve", "change.py"), encoding="utf-8").read()
    check("a worktree gets a venv of its own, not a link to the real one", "def own_venv" in src and '"venv"' not in src.split("LINKED =")[1].split("\n")[0], "")
