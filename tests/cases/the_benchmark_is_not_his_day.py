"""23 Dec 2026: the live benchmarks (tests/live) ask as a tap does, and their requests and answers were kept as his
conversation: 1,268 of 3,383 of "his" turns, which the nightly tidy and recall then took for his days. They carry a mark
now, and what is marked is in the record as the benchmark's: not in the day, in recall, in the recap of a new session
or in the reason of a commit. A real tap on a page is his, as before. The real display.js and memory/record/index.js."""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const fs = require('fs'), path = require('path');
global.setInterval = () => 0;
const P = require('./app/core/engine/settings/paths');
const hs = {}, msgs = {};
const base = { P, settings: {}, s: { earState: 'standby', lastSubmit: 0 }, L: { isQuiet: () => false, sentences: (t) => [t] }, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).forEach((f) => f(a)),
  routes: {}, onMessage: (t, f) => { msgs[t] = f; }, clients: [], healer: { incident: () => {} }, submit: (t) => J.brain.logTurn('user', t), stage: { shown: () => false } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require('./app/core/memory/record')(J);
require('./app/features/screen/display.js')(J);
const realNow = Date.now; let shift = 0; Date.now = () => realNow() + shift;
const says = (t) => J.emit('said', { text: t });
J.brain.logTurn('user', 'tell me about the walnut table'); says('The walnut table is in the hall.'); J.emit('turn:end');
msgs.stageask({ text: 'What is the capital of Peru?', bench: true }); says('Lima quokka.'); says('Anything else?'); J.emit('turn:end');
says('The dentist called about Monday.');                       // (by itself, after the benchmark's turn)
shift += 10e3; msgs.stageask({ text: 'Show me the walnut offers' }); says('Three walnut offers.'); J.emit('turn:end');
shift += 10e3; msgs.stageask({ text: 'What is seventeen times three?', bench: true }); says('Quokka fifty-one.');       // (answered by the app: no turn, so no end of one)
shift += 5 * 60e3; says('Your parcel is at the door.');
fs.writeSync(1, '\n' + JSON.stringify({ recap: J.brain.recentTurns(20).map((c) => c.text), raw: require('./app/core/memory/record/raw').recent(2, ['turn']).map((e) => [e.text, e.via || '']) }) + '\n');
process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-bench-")
    env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"}
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the benchmark's requests were made", False, (r.stderr or r.stdout)[-600:]); return
    via = dict(map(tuple, o["raw"]))
    bench = {"What is the capital of Peru?", "Lima quokka.", "Anything else?", "What is seventeen times three?", "Quokka fifty-one."}
    check("the benchmark's requests and their answers are in the record as the benchmark's", {t for t, v in via.items() if v == "bench"} == bench, str(o["raw"]))
    check("a real tap is his, and what is said after the benchmark's turn is no answer to it",
          via.get("Show me the walnut offers") == "tap" and via.get("Three walnut offers.") == via.get("The dentist called about Monday.") == via.get("Your parcel is at the door.") == "", str(o["raw"]))
    check("a new session's recap has none of it", len(o["recap"]) == 6 and not bench & set(o["recap"]), str(o["recap"]))
    tool = lambda name, *a: subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "memory", "record", name), *a], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60).stdout
    day = tool("day.py", "today") + tool("day.py", "yesterday")
    check("...nor has the day the tidy is given", "walnut offers" in day and "Lima" not in day and "seventeen" not in day, day)
    found = tool("recall.py", "walnut quokka capital")
    check("...nor does recall find it", "walnut offers" in found and "Lima" not in found and "Peru" not in found, found[:400])
    for f in ("bench.js", "screenbench.js"):
        src = open(os.path.join(ROOT, "tests", "live", f), encoding="utf-8").read()
        sent = re.findall(r"\{ t: 'stageask'[^}]*\}", src)
        check(f"tests/live/{f} marks what it asks", sent and all("bench: true" in s for s in sent), str(sent))
