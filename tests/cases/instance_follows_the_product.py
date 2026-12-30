"""15 Dec 2026: the instructions were rewritten in the product, and the instance that was running had to be brought
up to them by hand: starter/ was only ever copied on a fresh install. An instance follows the product where its person
has not changed it: instructions or a seed skill that are still, word for word, a version the product once shipped
(starter/manifest.json lists the SHA-256 of every one) are replaced by the current one on a start, the old file kept in
state/backups; one that they or Assistant rewrote is left alone and said once; a skill they removed stays removed."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const fs = require('fs'), path = require('path');
const [root, home, seed] = process.argv.slice(1);
const P = { ...require(path.join(root, 'app/core/engine/settings/paths.js')), STARTER: seed };
const I = require(path.join(root, 'app/core/engine/run/instance.js'));
const put = (base, rel, text) => { const f = path.join(base, ...rel.split('/')); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, text); };
const get = (rel) => { try { return fs.readFileSync(path.join(home, ...rel.split('/')), 'utf8'); } catch { return null; } };
const OLD = '# How you work\n' + 'An older rule that the product shipped once.\n'.repeat(60);
const NEW = '# How you work\n' + 'The rule as the product has it today.\n'.repeat(12);
const files = { 'brain/instructions.md': [OLD, NEW], 'brain/skills/alpha/SKILL.md': ['---\nname: alpha\ndescription: old\n---\nOld.\n', '---\nname: alpha\ndescription: new\n---\nNew.\n'],
  'brain/skills/beta/SKILL.md': ['---\nname: beta\ndescription: old\n---\nOld.\n', '---\nname: beta\ndescription: new\n---\nNew.\n'],
  'brain/skills/gamma/SKILL.md': ['---\nname: gamma\ndescription: old\n---\nOld.\n', '---\nname: gamma\ndescription: new\n---\nNew.\n'] };
const manifest = { files: {} };
for (const [rel, [o, n]] of Object.entries(files)) { put(seed, rel, n); manifest.files[rel] = [I.seedHash ? I.seedHash(o) : '', I.seedHash ? I.seedHash(n) : '']; }
put(seed, 'manifest.json', JSON.stringify(manifest));
// the instance: instructions and alpha as shipped before (checked out with CRLF, as git does on Windows), beta
// rewritten by its person, gamma removed by them
put(home, 'config/instance.json', JSON.stringify({ version: I.VERSION, seedSkills: ['alpha', 'beta', 'gamma'] }));
put(home, 'brain/instructions.md', OLD.replace(/\n/g, '\r\n'));
put(home, 'brain/skills/alpha/SKILL.md', files['brain/skills/alpha/SKILL.md'][0]);
const MINE = '---\nname: beta\ndescription: mine\n---\nSECRET-WORDS of their own.\n';
put(home, 'brain/skills/beta/SKILL.md', MINE);
const out = {}, walk = (d) => { let r = []; try { for (const e of fs.readdirSync(d, { withFileTypes: true })) r = r.concat(e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]); } catch {} return r; };
const first = []; I.ensure(P, (m) => first.push(m));
out.first = first;
out.instructions = get('brain/instructions.md') === NEW;
out.alpha = get('brain/skills/alpha/SKILL.md') === files['brain/skills/alpha/SKILL.md'][1];
out.beta = get('brain/skills/beta/SKILL.md') === MINE;
out.gamma = get('brain/skills/gamma/SKILL.md');
const kept = walk(path.join(home, 'state', 'backups'));
out.backups = kept.map((f) => path.relative(home, f).split(path.sep).join('/'));
out.backupIsOld = kept.some((f) => /instructions\.md$/.test(f) && fs.readFileSync(f, 'utf8').replace(/\r\n/g, '\n') === OLD);
const second = []; I.ensure(P, (m) => second.push(m));
out.second = second;
out.still = get('brain/skills/beta/SKILL.md') === MINE && get('brain/instructions.md') === NEW && get('brain/skills/gamma/SKILL.md') === null;
// the product ships beta again: said once more, for that version
const NEWER = '---\nname: beta\ndescription: newer\n---\nNewer.\n';
put(seed, 'brain/skills/beta/SKILL.md', NEWER); manifest.files['brain/skills/beta/SKILL.md'].push(I.seedHash ? I.seedHash(NEWER) : '');
put(seed, 'manifest.json', JSON.stringify(manifest));
// the instructions edited here: renewed all the same, the edited text kept, and his own rules say where it is (30 Dec 2026)
put(home, 'brain/instructions.md', NEW + 'Never call before ten.\n');
const wasSaid = []; I.ensure(P, (m) => wasSaid.push(m)); const edited = [...wasSaid]; I.ensure(P, (m) => edited.push(m));
const rules = get('brain/rules.md') || '', aside = (/before is (\S+\.md)\./.exec(rules) || [])[1];
out.edited = { log: edited.filter((l) => /instructions/.test(l)).length, now: get('brain/instructions.md') === NEW, kept: !!aside && fs.readFileSync(aside, 'utf8').includes('Never call before ten.'), once: rules.split('An update renewed').length === 2 };
const third = wasSaid.filter((l) => !/was edited here/.test(l)); I.ensure(P, (m) => third.push(m)); I.ensure(P, (m) => third.push(m));
out.third = third;
// the product as it is: every seed file the mind reads is in the manifest, at its current text
const real = require(path.join(root, 'app/core/engine/settings/paths.js'));
let man = {}; try { man = JSON.parse(fs.readFileSync(path.join(real.STARTER, 'manifest.json'), 'utf8')).files || {}; } catch {}
out.realFiles = I.seedFiles ? I.seedFiles(real) : [];
out.unlisted = out.realFiles.filter((rel) => !(man[rel] || []).includes(I.seedHash(fs.readFileSync(path.join(real.STARTER, ...rel.split('/')), 'utf8'))));
out.crlf = !!I.seedHash && I.seedHash('a\r\nb\r\n') === I.seedHash('a\nb\n') && I.seedHash('a\nb\n') !== I.seedHash('a\nb');
console.log(JSON.stringify(out));
"""


def run(check):
    with tempfile.TemporaryDirectory() as t:
        home, seed = os.path.join(t, "home"), os.path.join(t, "seed")
        env = dict(os.environ, NOTSKYNET_HOME=home)
        r = subprocess.run(["node", "-e", JS, ROOT, home, seed], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the instance was compared with the seed", False, (r.stderr or r.stdout)[-400:])
            return
        first = " | ".join(o["first"])
        check("instructions that are still a version the product shipped are brought up to the current one on a start", o["instructions"], first)
        check("edited instructions are renewed too, and what was edited is kept and named in his own rules, once", o["edited"] == {"log": 1, "now": True, "kept": True, "once": True}, str(o["edited"]))
        check("...and so is a seed skill nobody touched", o["alpha"], first)
        check("...the old file is kept in state/backups, in a folder of that day", o["backupIsOld"] and any(b.startswith("state/backups/seed-updates/20") and b.endswith("brain/instructions.md") for b in o["backups"]), str(o["backups"]))
        check("...and the log says which file and by how much, in one line",
              sum("brain/instructions.md updated from the product (was a shipped version, -" in l and l.endswith(" KB)") for l in o["first"]) == 1, first)
        check("a skill its person rewrote is left as it is", o["beta"], "")
        check("...and that is said once, with sizes and never a word of it",
              sum("brain/skills/beta/SKILL.md differs from the product and was left as it is (0.1 KB vs 0.0 KB)" in l for l in o["first"]) == 1 and "SECRET" not in first and "mine" not in first, first)
        check("a skill they removed stays removed", o["gamma"] is None and not any("gamma" in l for l in o["first"]), first)
        check("a second start does nothing and logs nothing", o["second"] == [] and o["still"], str(o["second"]))
        check("a new version of the seed is said once more, and theirs is still left", len(o["third"]) == 1 and "beta/SKILL.md differs" in o["third"][0], str(o["third"]))
        check("line ends do not count (git checks out CRLF on Windows), the text does", o["crlf"], "")
        check("starter/manifest.json lists every seed file the mind reads at its current text (run: node app/core/engine/run/seedmanifest.js)",
              len(o["realFiles"]) > 5 and o["unlisted"] == [], str(o["unlisted"]))
        # the instructions are much shorter now: the instance check (which puts back instructions one edit gutted) has nothing to say
        py = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "run", "instancecheck.py"), "--json"], capture_output=True, text=True,
                            env=dict(env, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings")), encoding="utf-8", timeout=60)
        try:
            probs = json.loads(py.stdout)["problems"]
        except Exception:
            probs = [py.stderr[-200:] or "no answer"]
        check("the instance check does not take an update from the product for a gutted file", o["instructions"] and not [p for p in probs if "instructions" in p], str(probs))
        gate = subprocess.run([sys.executable, "-c", "import notskynet_paths; import instancecheck as IC, notskynet_paths as P; print(IC.check_file(P.PROMPT))"], capture_output=True, text=True,
                              env=dict(env, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings")), encoding="utf-8", timeout=60)
        check("...nor is anything left behind that would let his next edit of them shrink unseen", gate.stdout.strip() == "[]" and not os.path.exists(os.path.join(home, "state", "allow-shrink.json")), gate.stdout + gate.stderr[-200:])
