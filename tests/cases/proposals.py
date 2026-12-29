"""21 Nov 2026: Assistant is a product, so a fix he makes to the product's code is a proposal for review (patch, why, the
commits), never a merge of his own: every person's copy must stay updatable. Only developer mode merges."""
import glob, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")


def run(check):
    with tempfile.TemporaryDirectory() as t:
        prod, home = os.path.join(t, "product"), os.path.join(t, "home")
        core = os.path.join(prod, "app", "core", "evolve")
        for d, names in (("engine/settings", ("notskynet_paths.py", "layout.json", "product.json")), ("evolve", ("fixguard.py", "fixes.py", "openitems.py", "selfreport.py"))):
            os.makedirs(os.path.join(prod, "app", "core", *d.split("/")))
            for f in names:
                shutil.copy(os.path.join(ROOT, "app", "core", *d.split("/"), f), os.path.join(prod, "app", "core", *d.split("/")))
        g = lambda *a: subprocess.run(["git", "-C", prod, *a], capture_output=True, text=True)
        g("init", "-q", "-b", "main"); g("config", "user.name", "t"); g("config", "user.email", "t@t")
        open(os.path.join(prod, "thing.py"), "w").write("x = 1\n")
        g("add", "-A"); g("commit", "-q", "-m", "start")
        g("checkout", "-q", "-b", "auto/2026-11-21")
        open(os.path.join(prod, "thing.py"), "w").write("x = 2\n")
        g("commit", "-q", "-am", "Fix: x was wrong (evidence: 3 failures)")
        g("checkout", "-q", "main")
        env = dict(os.environ, PYTHONPATH=os.path.join(prod, "app", "core", "engine", "settings"), NOTSKYNET_ROOT=prod, NOTSKYNET_HOME=home)
        fg = os.path.join(core, "fixguard.py")
        r = subprocess.run([PY, fg, "merge", "auto/2026-11-21"], capture_output=True, text=True, env=env, encoding="utf-8")
        check("without developer mode a fix is never merged by him", "Not merged" in r.stdout and "propose" in r.stdout, r.stdout + r.stderr[-200:])
        r = subprocess.run([PY, fg, "propose", "auto/2026-11-21"], capture_output=True, text=True, env=env, encoding="utf-8")
        d = glob.glob(os.path.join(home, "brain", "proposals", "*-2026-11-21"))
        ok = bool(d) and "x = 2" in open(os.path.join(d[0], "fix.patch"), encoding="utf-8").read() and os.path.exists(os.path.join(d[0], "WHY.md")) \
            and "x was wrong" in open(os.path.join(d[0], "commits.md"), encoding="utf-8").read()
        check("a tested fix becomes a proposal in his brain: the patch, why, its commits", ok and "Proposed" in r.stdout, r.stdout + r.stderr[-200:])
        check("the branch is gone once proposed", "auto/2026-11-21" not in g("branch").stdout, g("branch").stdout)
        r = subprocess.run([PY, fg, "proposals"], capture_output=True, text=True, env=env, encoding="utf-8")
        check("the proposals waiting are listed", r.stdout.startswith("1 proposals waiting"), r.stdout)
        os.makedirs(os.path.join(home, "config"), exist_ok=True)
        json.dump({"developer": True}, open(os.path.join(home, "config", "settings.json"), "w"))
        r = subprocess.run([PY, fg, "merge", "nothing-here"], capture_output=True, text=True, env=env, encoding="utf-8")
        check("developer mode allows the merge path", "developer mode" not in r.stdout, r.stdout + r.stderr[-200:])
