"""20 Dec 2026: the health check said what was wrong and what to do, and left the doing to the person: "not enough
memory for this voice" came with an instruction to change a setting. What the app can put right it puts right itself
(a row with a cure), says what it changed, and does not argue when the person puts it back."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const fs = require('fs'), path = require('path');
const state = process.argv[2], rows = JSON.parse(process.argv[3]);
const said = [], logs = []; let saved = 0;
const J = { P: { STATE: state }, settings: { voiceEngine: 'chatterbox' }, log: (m) => logs.push(m), save: () => saved++, announce: (t) => said.push(t) };
require(process.argv[1])(J);
const a = J.cure.heal(rows, 1e12);
const engineA = J.settings.voiceEngine;
J.settings.voiceEngine = 'chatterbox';                 // the person puts it back
const b = J.cure.heal(rows, 1e12 + 86400000);
const engineB = J.settings.voiceEngine;
const c = J.cure.heal(rows, 1e12 + 40 * 86400000);
console.log(JSON.stringify({ a, b, c, engineA, engineB, said, saved }));
process.exit(0);
"""
# (a cure that takes its time: the program that adds the packages is a stand-in, which works or does not)
LATER = r"""
const fs = require('fs'), path = require('path'), cp = require('child_process');
let works = false, asked = 0;
cp.execFile = (exe, args, o, cb) => { asked++; setTimeout(() => cb(works ? null : new Error('exit 1'), JSON.stringify({ ok: works, why: works ? '' : 'no network' }) + '\n'), 20); };
const said = [], logs = [], J = { P: { STATE: process.argv[2], ROOT: 'r', PY: 'py' }, settings: {}, log: (m) => logs.push(m), announce: (t) => said.push(t) };
require(process.argv[1])(J);
const row = [{ what: 'his Python packages', ok: false, why: 'missing: openpyxl', cure: 'python-packages' }], wait = () => new Promise((r) => setTimeout(r, 80));
const file = () => fs.existsSync(path.join(process.argv[2], 'cures.json')) ? Object.keys(JSON.parse(fs.readFileSync(path.join(process.argv[2], 'cures.json')))) : [];
(async () => {
  const out = {}, now = Date.now();
  J.cure.heal(row, now); J.cure.heal(row, now); out.atOnce = asked; await wait();
  out.failed = { said: said.length, file: file(), log: logs.join('|') };
  J.cure.heal(row, now + 3600e3); await wait(); out.sameDay = asked;
  works = true; J.cure.heal(row, now + 25 * 3600e3); await wait();
  out.worked = { asked, said, file: file() };
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def doctor(home, pc, settings):
    os.makedirs(os.path.join(home, "config"), exist_ok=True)
    with open(os.path.join(home, "config", "settings.json"), "w", encoding="utf-8") as f:
        json.dump(settings, f)
    env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_DOCTOR_PC=json.dumps(pc), PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
    r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "run", "doctor.py"), "--json", "--only", "fit"], capture_output=True, text=True, env=env, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"err": r.stderr[-300:]}


def run(check):
    with tempfile.TemporaryDirectory() as home:
        os.makedirs(os.path.join(home, "state", "voice-engines", "chatterbox", "Scripts"))
        open(os.path.join(home, "state", "voice-engines", "chatterbox", "Scripts", "python.exe"), "w").close()
        d = doctor(home, {"ram": 8, "gpu": 8}, {"voiceEngine": "chatterbox"})
        row = (d.get("rows") or [{}])[0]
        check("too little memory for the natural voice is found, with a cure", row.get("ok") is False and row.get("cure") == "voice-kokoro" and "8 GB" in row.get("why", ""), str(d)[:300])
        check("and it is not put to the person as theirs to do", d.get("ok") is True and "nothing for you to do" in row.get("fix", ""), str(d)[:300])
        d = doctor(home, {"ram": 32, "gpu": None}, {"voiceEngine": "chatterbox"})
        check("so is a PC without the graphics card it needs", ((d.get("rows") or [{}])[0]).get("cure") == "voice-kokoro", str(d)[:300])
        d = doctor(home, {"ram": 32, "gpu": 12}, {"voiceEngine": "chatterbox"})
        check("a PC it fits is left alone", ((d.get("rows") or [{}])[0]).get("ok") is True, str(d)[:300])
        d = doctor(home, {"ram": 4, "gpu": None}, {"voiceEngine": "kokoro"})
        check("and so is one that speaks with the lighter voice", ((d.get("rows") or [{}])[0]).get("ok") is True, str(d)[:300])
    with tempfile.TemporaryDirectory() as state:
        rows = [{"part": "fit", "what": "The natural voice on this PC", "ok": False, "why": "this PC has 8 GB of memory", "fix": "", "cure": "voice-kokoro"},
                {"part": "harness", "what": "Codex", "ok": False, "why": "not signed in", "fix": "sign in", "cure": ""},
                {"part": "x", "what": "y", "ok": False, "why": "z", "fix": "", "cure": "no-such-cure"}]
        r = subprocess.run(["node", "-e", JS, os.path.join(ROOT, "app", "core", "engine", "run", "cure.js"), state, json.dumps(rows)], capture_output=True, text=True, timeout=60)
        o = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {"err": r.stderr[-300:]}
        check("the app applies the cure: he speaks with the lighter voice", o.get("a") == ["voice-kokoro"] and o.get("engineA") == "kokoro" and o.get("saved") == 2, str(o))
        check("he says what he changed and why, once each time", len(o.get("said", [])) == 2 and "8 GB" in o["said"][0] and "lighter voice" in o["said"][0], str(o.get("said")))
        check("what has no cure, or one he does not know, is left for the person", o.get("a") == ["voice-kokoro"], str(o.get("a")))
        check("when the person puts it back, he does not argue", o.get("b") == [] and o.get("engineB") == "chatterbox", str(o))
        check("but a month later he looks again", o.get("c") == ["voice-kokoro"], str(o))
    with tempfile.TemporaryDirectory() as state:
        r = subprocess.run(["node", "-e", LATER, os.path.join(ROOT, "app", "core", "engine", "run", "cure.js"), state], capture_output=True, text=True, timeout=60)
        o = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {"err": r.stderr[-300:]}
        f, w = o.get("failed", {}), o.get("worked", {})
        check("missing Python packages are fetched once at a time, and nothing is claimed before they are there", o.get("atOnce") == 1 and f.get("said") == 0 and f.get("file") == ["python-packages"] and "no network" in f.get("log", ""), str(o))
        check("what failed is tried again the next day, and then said once", o.get("sameDay") == 1 and w.get("asked") == 2 and len(w.get("said", [])) == 1 and w.get("file") == [], str(o))
    main = open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8").read()
    check("the check runs by itself, and what it finds is cured", "'./cure'" in main and "J.doctor.run((m) => heal(m.rows))" in open(os.path.join(ROOT, "app", "core", "engine", "run", "cure.js"), encoding="utf-8").read(), "")
