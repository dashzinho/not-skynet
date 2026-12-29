"""20 Dec 2026: he could update himself when asked, but nobody knew when there was something to ask for. Once a day
he looks, and mentions a new version one time; he stays quiet when there is nothing, when he cannot take it, when
it is turned off, and for a version he mentioned already."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
read = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
JS = r"""
const path = require('path');
const said = [], S = { };
const J = { P: { STATE: process.argv[2], RUNS: '', PY: '' }, settings: S, log() {}, announce: (l, why, o) => said.push([l, why, o && o.phone]) };
require(path.join(process.argv[1], 'app', 'core', 'engine', 'run', 'newversion.js'))(J);
const t = J.newversion.take, out = [];
const can = (v, n = 3) => ({ ok: true, new: n, can_apply: true, version: v });
out.push(t({ ok: true, new: 0, say: 'already up to date' }));          // 0 nothing new
out.push(t({ ok: false, why: 'no network' }));                         // 1 not reached
out.push(t({ ok: true, new: 4, can_apply: false, version: '9.9.9' })); // 2 has changes of its own
out.push(t(can('1.2.0')));                                             // 3 said
out.push(t(can('1.2.0')));                                             // 4 not again
out.push(t(can('1.3.0')));                                             // 5 the next one: said
S.updateNotice = false;
out.push(t(can('1.4.0')));                                             // 6 turned off
console.log(JSON.stringify({ out, said }));
process.exit(0);
"""


def run(check):
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run(["node", "-e", JS, ROOT, tmp], capture_output=True, text=True, timeout=60)
        try:
            d = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            check("the daily look runs", False, r.stderr[-300:]); return
    o, said = d["out"], d["said"]
    check("nothing new, or the source not reached: not a word", o[0] == "" and o[1] == "", str(o[:2]))
    check("an install with changes of its own is not told to update", o[2] == "", o[2])
    check("a new version is mentioned, with its number and how to take it", "1.2.0" in o[3] and "update yourself" in o[3], o[3])
    check("once for that version", o[4] == "", o[4])
    check("and again for the next one", "1.3.0" in o[5], o[5])
    check("turned off in the settings, he says nothing", o[6] == "", o[6])
    check("it is said at the PC only, twice in all", len(said) == 2 and all(s[1] == "update" and s[2] is False for s in said), str(said)[:200])
    up = read("app", "core", "engine", "run", "update.py")
    check("the updater's check says which version is waiting", '"version"' in up and ":VERSION" in up, "")
    check("the app runs the look", "'./newversion'" in read("app", "core", "engine", "run", "main.js"), "")
    check("updating itself still waits for a yes: the look only checks", "'apply'" not in read("app", "core", "engine", "run", "newversion.js"), "")
