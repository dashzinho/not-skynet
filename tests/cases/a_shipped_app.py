"""23 Dec 2026: the tools that keep a learnt app working (list, check, health, repair) knew only the apps in his brain. An
app shipped with the product would have fallen out of them, and a repair in place would have changed the product.
And an ability of his own with a shipped one's name wins over it: that is said once, not counted as a broken file of his
at every start."""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CORE = os.path.join(ROOT, "app", "core", "engine", "settings")
CLI = '''"""Ghost for Assistant."""
import appkit as K
app = K.App("ghost", process="no-such-app-assistant.exe", launch=[])
cli = K.Cli(app, __file__)


@cli.command("where", "a read", safe=True, launch=False, example=[])
def where(a):
    raise ZeroDivisionError("broken")


if __name__ == "__main__":
    cli.run()
'''

START = "const I = require('./app/core/engine/run/instance.js'), P = require('./app/core/engine/settings/paths'); const said = []; I.ensure(P, (m) => said.push(m)); console.log(JSON.stringify(said));"


TIMED = r"""
const fs = require('fs'), path = require('path');
const P = require('./app/core/engine/settings/paths'), logs = [];
const J = { P, settings: {}, s: { earState: 'standby' }, L: { isQuiet: () => false, busyNow: () => '' }, log: (m) => logs.push(m), on: () => {}, say: () => true, isSpeaking: () => false,
  isMuted: () => false, sessionUp: () => false, sessionReady: () => false, sendRequest: () => {}, abilities: require('./app/core/engine/plugs/abilities') };
const now = new Date(), at = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
fs.writeFileSync(P.data('schedule.json'), JSON.stringify(['garden', 'shed'].map((n) => ({ name: n, at, run: [`{ABILITY:${n}}/${n}.py`, n] }))));
require('./app/core/engine/run/schedule.js')(J);
J.schedule.tick();
setTimeout(() => { J.schedule.tick(); setTimeout(() => { console.log(JSON.stringify(logs)); process.exit(0); }, 2500); }, 2500);
"""


def timed(check):
    """An action at a time names the ability, not a folder: the same ability is in the product for one person and in the
    brain of another."""
    with tempfile.TemporaryDirectory() as home:
        for name, more in (("garden", {}), ("shed", {"default": False})):
            d = os.path.join(home, "brain", "abilities", name)
            os.makedirs(d)
            with open(os.path.join(d, f"{name}.py"), "w", encoding="utf-8") as f:
                f.write("import os, sys; open(os.path.join(os.environ['NOTSKYNET_HOME'], sys.argv[1] + '.ran'), 'w').close()")
            with open(os.path.join(d, "ability.json"), "w", encoding="utf-8") as f:
                json.dump({"name": name, "tools": [f"{name}.py"], **more}, f)
        for d in ("config", "state"):
            os.makedirs(os.path.join(home, d))
        r = subprocess.run(["node", "-e", TIMED], capture_output=True, text=True, cwd=ROOT, env=dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=CORE), encoding="utf-8", timeout=60)
        ran = [f for f in os.listdir(home) if f.endswith(".ran")]
        check("an action at a time runs an ability's tool by the ability's name, and not one that is off", ran == ["garden.ran"], f"{ran} {(r.stdout + r.stderr)[-500:]}")


def hidden(check):
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=CORE, PYTHONUTF8="1")

        def start():
            r = subprocess.run(["node", "-e", START], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
            return [m for m in json.loads(r.stdout or "[]") if "hides the product's own" in m] if not r.returncode else [r.stderr[-300:]]

        start()                                                     # (a fresh instance is made)
        for name, more in (("web", {}), ("pc", {"replaces": True}), ("garden", {})):
            d = os.path.join(home, "brain", "abilities", name)
            os.makedirs(d)
            for f, text in ((f"{name}.py", '"""A tool."""\n'), ("ability.json", json.dumps({"name": name, "description": "mine", "tools": [f"{name}.py"], "usage": [f"- {name}: PY {{DIR}}/{name}.py"], **more}))):
                with open(os.path.join(d, f), "w", encoding="utf-8") as fh:
                    fh.write(text)
        first, second = start(), start()
        check("an ability of his that hides the product's is said once, by name; one meant to replace it is not", len(first) == 1 and "self/abilities/web " in first[0] and second == [], f"{first} {second}")
        code = "import json, notskynet_paths, instancecheck; print(json.dumps([m for m in instancecheck.check_all() if 'abilities' in m]))"
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
        check("...and is no problem with his files at every start", r.stdout.strip() == "[]", (r.stdout + r.stderr)[-400:])


def run(check):
    hidden(check)
    timed(check)
    with tempfile.TemporaryDirectory() as tmp:
        home, product = os.path.join(tmp, "home"), os.path.join(tmp, "product")
        os.makedirs(os.path.join(home, "config"))
        d = os.path.join(product, "app", "features", "abilities", "ghost")
        os.makedirs(d)
        for part in (("core", "engine"), ("core", "evolve"), ("features", "abilities", "apps")):
            shutil.copytree(os.path.join(ROOT, "app", *part), os.path.join(product, "app", *part), ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(os.path.join(ROOT, "app", "features", "abilities", "apps", "onboard.py"), os.path.join(product, "onboard.py"))
        manifest = {"name": "ghost", "description": "Ghost", "tools": ["ghost.py"], "usage": ["- Ghost: PY {DIR}/ghost.py"], "skill": "SKILL.md",
                    "default": False, "app": {"name": "Ghost", "process": "no-such-app-assistant.exe"}}
        for name, text in (("ghost.py", CLI), ("selectors.json", "{}"), ("SKILL.md", "---\nname: ghost\ndescription: ghost\n---\n"), ("ability.json", json.dumps(manifest))):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=product, PYTHONPATH=os.pathsep.join(os.path.join(product, "app", *p) for p in (("core", "engine", "settings"), ("features", "abilities", "apps"))), PYTHONUTF8="1")

        def ob(*args):
            r = subprocess.run([sys.executable, os.path.join(product, "onboard.py"), *args], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)
            try:
                return json.loads(r.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                return {"raw": (r.stdout + r.stderr)[-400:]}

        before = {f: open(os.path.join(d, f), "rb").read() for f in os.listdir(d)}
        ls = ob("list")
        check("a shipped app is in the list, and so is that it is off and how to switch it on", [a["app"] for a in ls.get("apps", []) if a.get("shipped")] == ["ghost"]
              and ls["off"] == [{"name": "ghost", "what": "Ghost", "why": "switched off"}] and '"abilities"' in ls["switch"], str(ls))
        again = ob("scaffold", "ghost", "--name", "Ghost", "--process", "x.exe")
        check("learning it again is refused with how to switch it on", again.get("ok") is False and '"ghost": true' in again.get("hint", ""), str(again))
        c = ob("check", "ghost")
        check("its check runs, asks for no feature map and writes nothing into the product", c.get("ok") is True and "todo" not in c, str(c))
        subprocess.run([sys.executable, os.path.join(d, "ghost.py"), "where"], capture_output=True, env=env, timeout=60)
        h = next((a for a in ob("health").get("apps", []) if a["app"] == "ghost"), {})
        check("health sees its failures like any app's", h.get("broken") == 1 and "where" in h.get("repair", {}) and h.get("features") == "shipped with the product", str(h))
        r = ob("repair-begin", "ghost")
        check("a repair of it gives the evidence and says it is a change to the product", r.get("ok") is False and r.get("evidence") and "change.py start" in r.get("hint", ""), str(r))
        f = ob("feature", "ghost", "add", "a thing")
        check("nor is its feature map kept there", f.get("ok") is False and "shipped" in f.get("error", ""), str(f))
        now = {f: open(os.path.join(d, f), "rb").read() for f in os.listdir(d) if f != "__pycache__"}
        check("nothing in the product changed", now == before, str(sorted(now)))
