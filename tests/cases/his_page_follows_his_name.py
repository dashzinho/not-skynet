"""1 Jan 2027: the brain's page on how they want him was looked for by his name of now, so a new name lost every wish on it. The app says
his name to the brain, which brings the page along (app/core/memory/write/named.py), and goes by where the brain says it is."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const P = require('./app/core/engine/settings/paths'), I = require('./app/core/engine/run/instance'), fs = require('fs'), path = require('path');
const profile = P.data('profile.json'), owner = path.join(P.brainSettings(), 'owner'), said = () => { const o = JSON.parse(fs.readFileSync(owner, 'utf8')); return [o.name, o.was]; };
const call = (n) => fs.writeFileSync(profile, n), out = { shared: P.SHARED }, pages = () => P.selfPages().map((f) => path.basename(f, '.md'));
call('{"assistant":"Nova"}'); const beat = I.keepBrain(P); out.first = said(); beat(); out.again = said();
call('{"assistant":"Clio"}'); beat(); out.next = said(); out.before = pages();
call('{"assis'); beat(); out.torn = said();
call('{"assistant":"Nova"}'); beat(); out.back = said(); call('{"assistant":"Clio"}');
const at = (n) => path.join(P.KNOWLEDGE, 'systems', `${n}.md`), note = (page) => fs.writeFileSync(path.join(P.brainSettings(), 'named.json'), JSON.stringify({ name: 'Clio', page }));
fs.mkdirSync(path.dirname(at('x')), { recursive: true }); fs.writeFileSync(at('nova'), 'x'); note('nova'); out.waits = pages();
fs.renameSync(at('nova'), at('clio-assistant')); out.gone = pages(); note('clio-assistant'); out.there = pages();
console.log(JSON.stringify(out)); process.exit(0);"""


def run(check):
    with tempfile.TemporaryDirectory() as tmp:
        wiki = os.path.join(tmp, "brain", "wiki")
        for d in (os.path.join(wiki, "me"), os.path.join(tmp, "brain", "learning"), os.path.join(tmp, "home", "config")):
            os.makedirs(d)
        with open(os.path.join(tmp, "home", "config", "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"brain": {"home": wiki}}, f)
        env = {**os.environ, "NOTSKYNET_HOME": os.path.join(tmp, "home"), "BRAIN_HOME": wiki, "PYTHONUTF8": "1"}
        for k in ("BRAIN_SETTINGS", "NOTSKYNET_CONFIG", "NOTSKYNET_STATE"):
            env.pop(k, None)
        r = subprocess.run(["node", "-e", JS], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return check("the script ran", False, (r.stderr or r.stdout)[-800:])
        check("the brain is told his name, and those he had before", o["shared"] and o["first"] == ["Nova", []] == o["again"] and o["next"] == ["Clio", ["Nova"]] and o["back"] == ["Nova", ["Clio"]], r.stdout[-600:])
        check("a profile that cannot be read this moment is no new name", o["torn"] == ["Clio", ["Nova"]], str(o["torn"]))
        check("his page is the one the brain names, also before it was brought along, else the one of his name", o["before"] == o["gone"] == ["not-skynet", "clio"] and o["waits"] == ["not-skynet", "nova"] and o["there"] == ["not-skynet", "clio-assistant"], r.stdout[-600:])
        code = "import sys, os; sys.path.insert(0, sys.argv[1]); import notskynet_paths as P; print([os.path.basename(f) for f in P.self_pages()])"
        r = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "app", "core", "engine", "settings")], env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        check("and the Python parts go by the same", r.stdout.strip() == "['not-skynet.md', 'clio-assistant.md']", r.stdout + r.stderr[-500:])
