"""21 Nov 2026: Assistant becomes a product. The repository is generic; each person's Assistant (the instance: config, brain,
state) lives in their home folder, starts from starter/ on a fresh install, and an older install that kept everything in
<repo>/data is moved into the instance once (data/ is kept as data.migrated, and can be rolled back)."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const fs = require('fs'), path = require('path');
const [home, root, mode] = process.argv.slice(1);
process.env.NOTSKYNET_HOME = home;
const P0 = require('./app/core/engine/settings/paths');
const P = { ...P0, ROOT: root };
const I = require('./app/core/engine/run/instance');
const out = {};
I.ensure(P, () => {});
const exists = (...p) => fs.existsSync(path.join(home, ...p));
out.marker = exists('config', 'instance.json');
out.areas = ['config', 'brain', 'state'].every((a) => exists(a));
out.instructions = exists('brain', 'instructions.md');
out.brainRules = exists('brain', 'BRAIN.md');
out.skills = exists('brain', 'skills', 'self-improve', 'SKILL.md');
if (mode === 'legacy') {
  out.settings = exists('config', 'settings.json') && JSON.parse(fs.readFileSync(path.join(home, 'config', 'settings.json'), 'utf8')).wake === false;
  out.profile = exists('brain', 'profile.md') && fs.readFileSync(path.join(home, 'brain', 'profile.md'), 'utf8').includes('Old profile');
  out.ownInstructions = fs.readFileSync(path.join(home, 'brain', 'instructions.md'), 'utf8').startsWith('Old instructions');
  out.logs = exists('state', 'logs', 'assistant.log');
  out.migrated = fs.existsSync(path.join(root, 'data.migrated')) && !fs.existsSync(path.join(root, 'data'));
  I.ensure(P, () => {});   // a second start changes nothing
  out.again = fs.readFileSync(path.join(home, 'brain', 'instructions.md'), 'utf8') === fs.readFileSync(path.join(P.STARTER, 'brain', 'instructions.md'), 'utf8');
  I.rollback(P, () => {});
  out.rolledBack = fs.existsSync(path.join(root, 'data', 'settings.json')) && !fs.existsSync(home);
  out.aside = fs.readdirSync(path.dirname(home)).filter((n) => n.startsWith('.notskynet.rolled-back-')).length;
} else {
  out.generic = /\{NAME\}/.test(fs.readFileSync(path.join(home, 'brain', 'instructions.md'), 'utf8'));   // still the placeholder: no person's name (the whole product is scanned in product_clean.py)
}
// what lives where, by name
out.where = [P0.data('settings.json'), P0.data('voice-prompt.txt'), P0.data('logs', 'x.log'), P0.data('brain', 'profile.md')]
  .map((p) => path.relative(home, p).split(path.sep).join('/'));
console.log(JSON.stringify(out));
"""


def run(check):
    if os.name == "nt":
        # (29 Dec 2026: an error in it went on after it, into the setup of the whole assistant)
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(ROOT, "install.ps1"), "-BrainOnly", "-Check"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        with open(os.path.join(ROOT, "install.ps1"), encoding="utf-8") as f:
            src = f.read()
        check("the brain alone is looked at and set up by itself, never the assistant with it", r.returncode in (0, 2) and "its Python" in r.stdout and "What this PC has" not in r.stdout and "if ($BrainOnly) { OnlyBrain; exit 1 }" in src, r.stdout[-400:] + r.stderr[-300:])
    with tempfile.TemporaryDirectory() as t:
        home, root = os.path.join(t, "home"), os.path.join(t, "product")
        os.makedirs(root)
        r = subprocess.run(["node", "-e", JS, home, root, "fresh"], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
        try:
            o = json.loads(r.stdout)
        except Exception:
            check("fresh install ran", False, (r.stderr or r.stdout)[-300:])
            return
        check("fresh install: an instance with config, brain and state", o["marker"] and o["areas"], str(o))
        check("fresh install: starts from the seed (instructions, brain rules, skills)", o["instructions"] and o["brainRules"] and o["skills"], str(o))
        check("fresh install: nothing personal in the seed", o["generic"], "")
        check("each file has its place", o["where"] == ["config/settings.json", "brain/instructions.md", "state/logs/x.log", "brain/profile.md"], str(o["where"]))

    with tempfile.TemporaryDirectory() as t:
        home, root = os.path.join(t, "home"), os.path.join(t, "product")
        d = os.path.join(root, "data")
        os.makedirs(os.path.join(d, "brain")); os.makedirs(os.path.join(d, "logs"))
        json.dump({"wake": False}, open(os.path.join(d, "settings.json"), "w"))
        open(os.path.join(d, "voice-prompt.txt"), "w").write("Old instructions")
        open(os.path.join(d, "brain", "profile.md"), "w").write("# Old profile")
        open(os.path.join(d, "logs", "assistant.log"), "w").write("x")
        r = subprocess.run(["node", "-e", JS, home, root, "legacy"], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
        try:
            o = json.loads(r.stdout)
        except Exception:
            check("migration ran", False, (r.stderr or r.stdout)[-300:])
            return
        check("old install: settings, profile, instructions and logs moved to their places",
              o["settings"] and o["profile"] and o["ownInstructions"] and o["logs"], str(o))
        check("old install: his own instructions are kept, the seed adds only what is missing", o["ownInstructions"] and o["brainRules"], str(o))
        check("old install: data/ kept as data.migrated", o["migrated"], str(o))
        check("a second start changes nothing", o["again"], str(o))
        check("rollback puts data/ back", o["rolledBack"], str(o))
        check("...and the instance aside where it was, not in the home folder of whoever runs this", o["aside"] == 1, str(o))
