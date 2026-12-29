"""15 Dec 2026: a session is kept small by being refreshed: the mind writes an entry in its journal, and a new
session starts (memory/record/index.js). The journal was part of the instructions a session starts with, in their middle,
so the instructions of every fresh session differed from the last one's by the entry just written: nothing of them
could be read from the prompt cache, and every refresh paid for all of them again, on a plan with a usage limit.

Now the instructions of the session he talks in are the same bytes before and after a journal entry (the profile,
his notes and his standing instructions stay in them), and the journal comes, under the same heading and as his own
notes, in front of the first thing the new session is handed, whatever that is: once per session, never on later
requests. A routine beside the conversation and a worker are one request each and keep it where it was."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const root = process.argv[1];
const P0 = require(path.join(root, 'app/core/engine/settings/paths.js'));
require(path.join(root, 'app/core/engine/run/instance.js')).ensure(P0, () => {});
// a harness that is the test's: what it is handed is all it keeps
const hdir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-fake-harness-'));
fs.mkdirSync(path.join(hdir, 'fake'));
fs.writeFileSync(path.join(hdir, 'fake', 'index.js'), "module.exports = { id: 'fake', label: 'Fake', create: (J) => ({ start() {}, stop() {}, alive: () => true, send(t) { J.got.push(t); } }) };");
const P = Object.assign(Object.create(P0), { MODELS: hdir });
const h = {};
const J = { P, got: [], settings: { harness: 'fake' }, s: { lastSubmit: 0 }, log: () => {}, bootAt: Date.now(), abilities: require(path.join(root, 'app/core/engine/plugs/abilities.js')),
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).slice().forEach((f) => f(a)); }, onMessage: () => {}, onConnect: () => {}, send: () => {}, say: () => true,
  healer: { incident: () => {}, resting: () => 0 }, idle: () => true, sessionReady: () => true };
require(path.join(root, 'app/core/memory/record'))(J);
require(path.join(root, 'app/core/mind/prompt.js'))(J);
J.guardProof = (cb) => cb({ ok: true, why: '' });      // (its harness is a stand-in: tests/cases/no_harness_before_the_guard_answers.py is the check of the real question)
require(path.join(root, 'app/core/engine/plugs/harness.js'))(J);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const day = new Date().toLocaleDateString('sv-SE'), jf = path.join(P.JOURNAL, `${day}.md`);
fs.mkdirSync(P.JOURNAL, { recursive: true });
fs.writeFileSync(P.PROFILE, '# Them\n\n## Work\n- Keeps bees. (2026-12-01)\n');
fs.writeFileSync(jf, '## 09:10\n- Talked about the hive order. Open: which supplier.\n');
(async () => {
  const out = {};
  const sys1 = J.composePrompt('fake', '\n\nADDENDUM'), routine1 = J.composeRoutinePrompt('fake', '', { wall: true }), worker1 = J.composeRoutinePrompt('fake', '', { wall: true, full: true });
  // the first session of the day
  J.startHarness(); J.harnessReady();
  J.sendToHarness('what is on today');
  J.sendToHarness('and tomorrow?');
  out.first = J.got.slice();
  // the refresh: an entry is appended to the journal, then a new session starts
  fs.appendFileSync(jf, '\n## 11:40\n- Decided: the supplier in Kent. Promised: to order on Friday.\n');
  const sys2 = J.composePrompt('fake', '\n\nADDENDUM');
  out.same = Buffer.from(sys1).equals(Buffer.from(sys2));
  out.sys = { bytes: Buffer.byteLength(sys1), profile: /Keeps bees/.test(sys1), journal: /hive order|supplier in Kent|Your journal of the last days/.test(sys1 + sys2), notes: /WHAT YOU KNOW/.test(sys1) };
  out.routine = { had: /Your journal of the last days[^\n]*\n### \d{4}-\d\d-\d\d\n## 09:10\n- Talked about the hive order/.test(routine1), worker: /hive order/.test(worker1), now: /supplier in Kent/.test(J.composeRoutinePrompt('fake', '', { wall: true })) };
  J.got.length = 0;
  J.stopHarness(); J.emit('session:lost'); J.startHarness(); J.harnessReady();
  J.sendToHarness('where were we');
  J.sendToHarness('and the bees?');
  J.sendToHarness('thanks');
  out.second = J.got.slice();
  // a request that waited for the session to be ready (it is never composed): it carries the journal all the same
  J.got.length = 0;
  J.stopHarness(); J.startHarness();
  J.sendToHarness('asked while it was starting');
  out.queuedEarly = J.got.length;
  J.harnessReady(); await wait(500);
  J.sendToHarness('next');
  out.queued = J.got.slice();
  // ...and one that is asked again of the next session with the journal already on it does not get it twice
  const carried = J.got[0];
  J.got.length = 0;
  J.stopHarness(); J.startHarness(); J.harnessReady();
  J.sendToHarness(carried);
  out.again = J.got.slice();
  // no journal yet (a new instance): nothing is put in front
  for (const f of fs.readdirSync(P.JOURNAL)) fs.unlinkSync(path.join(P.JOURNAL, f));
  J.got.length = 0;
  J.stopHarness(); J.startHarness(); J.harnessReady();
  J.sendToHarness('hello');
  out.none = J.got.slice();
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 600) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-cache-home-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=120, env=dict(os.environ, NOTSKYNET_HOME=home))
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("two sessions were started around a journal entry", False, (r.stderr or r.stdout)[-500:]); return
    if o.get("error"):
        check("two sessions were started around a journal entry", False, o["error"]); return
    count = lambda t: t.count("Your journal of the last days (what you talked about, decided, left open):")
    check("the instructions of the session he talks in are the same bytes before and after a journal entry (they can be read from the cache)", o["same"] is True, str(o["sys"]))
    check("...and still hold the profile and what he knows; the journal is no longer in them", o["sys"]["profile"] and o["sys"]["notes"] and not o["sys"]["journal"] and o["sys"]["bytes"] > 20000, str(o["sys"]))
    f = o["first"]
    check("the first thing a session is handed carries the journal, once, under its heading and as his own notes, before the request itself",
          len(f) == 2 and count(f[0]) == 1 and "hive order" in f[0] and "you wrote it yourself" in f[0] and f[0].startswith("[WHAT YOU KNOW, continued") and f[0].endswith("(the end of your journal)] what is on today"), f[0][:300] if f else "nothing sent")
    check("...and later requests do not", len(f) == 2 and f[1] == "and tomorrow?", str(f[1:])[:200])
    s = o["second"]
    check("the session after a refresh sees the journal with the entry just written, once, and only on its first request",
          len(s) == 3 and count(s[0]) == 1 and "supplier in Kent" in s[0] and "hive order" in s[0] and s[0].endswith("where were we") and s[1:] == ["and the bees?", "thanks"], str(s)[:300])
    q = o["queued"]
    check("a request that waited for the session to be ready carries it too (it never passes where requests are composed)",
          o["queuedEarly"] == 0 and len(q) == 2 and count(q[0]) == 1 and q[0].endswith("asked while it was starting") and q[1] == "next", str(q)[:300])
    check("a request asked again of the next session with the journal already on it does not get it twice", len(o["again"]) == 1 and count(o["again"][0]) == 1, str(o["again"])[:200])
    check("with no journal yet nothing is put in front of a request", o["none"] == ["hello"], str(o["none"])[:200])
    check("a routine beside the conversation and a worker have the journal in their instructions, as before",
          o["routine"] == {"had": True, "worker": True, "now": True}, str(o["routine"]))
