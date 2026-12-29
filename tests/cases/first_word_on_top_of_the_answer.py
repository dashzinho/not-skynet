"""15 Dec 2026, the live benchmark: for a request the session answers with no tool, the first word (mind/front.js) was
said about 700 ms after he asked and the session's own answer came at about 900 ms: he heard "Checking the disk
space." and the answer straight on top of it. The first word is now also left out when the session has taken his
request and words of its answer have come since. Nothing waits for that: a line that is ready first is said as
before. With a session of the test's own: no model, no program started."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1];
// the small session and the look for its program, replaced before front.js asks for them: nothing is started
let delay = 30; const asked = [];
class StreamSession {
  constructor(h) { this.h = h; this.busy = false; }
  start() {} stop() {} alive() { return true; }
  send(text) { asked.push(text); setTimeout(() => this.h.onEvent({ k: 'text', final: true, text: 'Checking the disk space.' }), delay); return true; }
}
const put = (file, exports) => { const id = require.resolve(file); require.cache[id] = { id, filename: id, loaded: true, exports }; };
put(path.join(root, 'app', 'features', 'models', 'claude-code', 'stream.js'), { StreamSession });
put(path.join(root, 'app', 'features', 'models', 'claude-code', 'index.js'), { findClaude: () => 'x', mini: () => ({ id: 'claude:haiku', model: 'haiku', exe: 'x' }) });
const bus = new EventEmitter(), said = [], logs = [], told = [];
const J = { settings: {}, on: (e, f) => bus.on(e, f), emit: (e, a) => bus.emit(e, a), log: (m) => logs.push(String(m)), say: (t) => { said.push(t); },
  brain: { recentTurns: () => [] } };
require(path.join(root, 'app', 'core', 'mind', 'front.js'))(J);
bus.on('front:said', (m) => told.push(m));
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const Q = 'How much free disk space is left?';
async function go(name, during, after) {
  const n = said.length, l = logs.length, t = told.length;
  J.front.bridge(Q, Date.now(), () => true, () => {});
  if (during) during();
  await wait(delay + 40);
  if (after) after();
  await wait(20);
  return { said: said.slice(n), logs: logs.slice(l), told: told.slice(t) };
}
const H = (ev) => bus.emit('harness', ev);
(async () => {
  const out = {};
  out.plain = await go('plain');
  out.begun = await go('begun', () => { H({ k: 'user', text: Q }); H({ k: 'text', text: 'You have forty', final: false, partial: true, id: 'a:0' }); });
  out.whole = await go('whole', () => { H({ k: 'user', text: Q }); H({ k: 'text', text: 'Forty gigabytes.', final: true, id: 'a:0' }); });
  // the session is still writing something else (a helper's report): no answer to this request
  out.other = await go('other', () => { H({ k: 'text', text: 'The report is', final: false, partial: true, id: 'b:0' }); });
  out.taken = await go('taken', () => { H({ k: 'user', text: Q }); H({ k: 'tool', name: 'Bash', input: {} }); });
  out.kept = await go('kept', () => { H({ k: 'user', text: Q }); H({ k: 'text', text: 'A line kept for a pause.', final: true, _late: true, id: 'c:0' }); });
  // the line is ready first: said as before, whatever comes after it
  delay = 5;
  out.first = await go('first', null, () => { H({ k: 'user', text: Q }); H({ k: 'text', text: 'Forty gigabytes.', final: true, id: 'd:0' }); });
  out.asked = asked.length;
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the first word runs with a session of the test's own", False, (r.stderr or r.stdout)[-400:])
        return
    line = ["Checking the disk space."]
    check("nothing of the answer yet: the first word is said, as before", o["plain"]["said"] == line and o["plain"]["told"][0]["said"] is True, str(o["plain"]))
    b = o["begun"]
    check("his answer has begun to be written before the line is ready: the line is not said", b["said"] == [], str(b))
    check("...and the log says why", any("front: not said (his answer has begun)" in l for l in b["logs"]), str(b["logs"]))
    check("...and so does the record of the request's times (never the line)", len(b["told"]) == 1 and b["told"][0]["said"] is False and b["told"][0]["why"] == "begun" and "Checking" not in json.dumps(b["told"]), str(b["told"]))
    check("the same when the answer came whole", o["whole"]["said"] == [], str(o["whole"]))
    check("words the session was still writing for something else are not his answer: said", o["other"]["said"] == line, str(o["other"]))
    check("the session took the request and went to a tool, not a word yet: said", o["taken"]["said"] == line, str(o["taken"]))
    check("a line the app kept for a pause is no answer of the session's: said", o["kept"]["said"] == line, str(o["kept"]))
    check("the line is ready first: said as before, nothing waits for the answer", o["first"]["said"] == line, str(o["first"]))
    check("one question to the small session per request", o["asked"] == 7, str(o["asked"]))
    src = open(os.path.join(ROOT, "app", "core", "mind", "front.js"), encoding="utf-8").read()
    check("no wait was added: the first word is still said from one place, when its line comes", src.count("J.say(") == 1 and "if (begun)" in src, "")
