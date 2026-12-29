"""15 Dec 2026, review: "para tudo" and "para todo" are "stop everything" in Portuguese and Spanish, and also "for
everything": a whole answer to a question of his ("what is it for?"). Said with nothing running, it cancelled
everything. The forms of his other languages are a stop-all only while something is being said, thought about or
worked on, and no question of his is waiting for an answer; otherwise they are ordinary words and go to the mind.
The English forms ("stop everything") are as they were."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
const killed = [];
require('child_process').execFile = (cmd, args, cb) => { killed.push(args[args.length - 1]); if (cb) cb(null); };   // (taskkill: nothing is killed here)
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function world() {
  const hs = {};
  const c = { said: [], logs: [], sent: [], speaking: false, lastEnd: '', endedAt: 0, helpers: [], all: 0, cancelled: 0, ask: null };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: { front: false }, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push(t); return true; }, isSpeaking: () => c.speaking, isMuted: () => false,
    lastSayAt: () => 0, speechEndedAt: () => c.endedAt, lastSpokenEnd: () => c.lastEnd, lastSpoken: () => c.lastEnd, route: () => {},
    walkthroughActive: () => false, send: () => {}, harness: { interrupt: () => {} }, hush: () => { c.speaking = false; },
    sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => c.sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, pendingAsk: () => c.ask,
    helpers: { scan: () => {}, list: () => c.helpers, active: () => c.helpers.filter((h) => h.state === 'working') } };
  J.on('cancelled:all', () => { c.all++; }); J.on('cancelled', () => { c.cancelled++; });
  require(path.join(root, 'app/core/mind/requests.js'))(J);
  c.J = J;
  c.res = () => [c.all, c.cancelled, c.logs.some((l) => /not taken as "stop everything"/.test(l))];
  return c;
}
const jd = P.data('jobs'); fs.mkdirSync(jd, { recursive: true });
const job = (name, pid) => fs.writeFileSync(path.join(jd, `${name}.running`), String(pid));
const clear = () => { for (const f of fs.readdirSync(jd)) fs.rmSync(path.join(jd, f), { force: true }); killed.length = 0; };
const ASK = { text: 'Shall I send it?', what: 'mail', source: 'guard', at: Date.now() / 1000, mins: 0 };
(async () => {
  const out = {};
  let c;
  // idle, a question of his waits for a yes: ordinary words
  c = world(); clear(); c.ask = ASK; c.J.submit('para tudo'); out.idleAsk = c.res();
  // idle, nothing waits: ordinary words too (nothing to stop)
  c = world(); clear(); c.J.submit('para tudo'); out.idle = c.res();
  c = world(); clear(); c.J.submit('Para todo.'); out.idleEs = c.res();
  // a background job runs, no question: it stops everything
  c = world(); clear(); job('backup', 4001); c.J.submit('para tudo'); out.job = [...c.res(), killed.slice()];
  // a job runs but a question of his is waiting: an answer, not an order
  c = world(); clear(); job('backup', 4001); c.ask = ASK; c.J.submit('para tudo'); out.jobAsk = [...c.res(), killed.slice()];
  // ...a question he has just said aloud counts as waiting too
  c = world(); clear(); job('backup', 4001); c.lastEnd = 'What is this budget for?'; c.endedAt = Date.now() - 3000; c.J.submit('para tudo'); out.jobSpokenAsk = [...c.res(), killed.slice()];
  // a turn is open / he is speaking / a helper works: stops everything
  c = world(); clear(); c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now() - 5000; c.J.submit('para tudo'); out.turn = c.res();
  c = world(); clear(); c.speaking = true; c.J.submit('arr\u00eate tout'); out.speaking = c.res();
  c = world(); clear(); c.helpers = [{ what: 'flight search', state: 'working', started: Date.now() - 5000 }]; c.J.submit('ferma tutto'); out.helper = c.res();
  // English: as it was, whatever is or is not going on
  c = world(); clear(); c.J.submit('stop everything'); out.enIdle = c.res();
  c = world(); clear(); c.ask = ASK; c.J.submit('Assistant, cancel everything'); out.enAsk = c.res();
  clear();
  await sleep(50);
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-paratudo-")
    r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stderr or r.stdout)[-600:])
        return
    words = [0, 0, True]                 # no stop-all, nothing cancelled, logged as ordinary words
    check("idle, a question of his waiting: \"para tudo\" is ordinary words, nothing is cancelled", o["idleAsk"] == words, str(o["idleAsk"]))
    check("idle, nothing waiting: ordinary words too", o["idle"] == words and o["idleEs"] == words, str([o["idle"], o["idleEs"]]))
    check("a job running and no question: \"para tudo\" stops everything", o["job"][:2] == [1, 1] and o["job"][3] == ["4001"], str(o["job"]))
    check("a job running but a question of his waiting: an answer, the job goes on", o["jobAsk"][:3] == words and o["jobAsk"][3] == [], str(o["jobAsk"]))
    check("...and so after a question he has just said aloud", o["jobSpokenAsk"][:3] == words and o["jobSpokenAsk"][3] == [], str(o["jobSpokenAsk"]))
    check("a turn open, his voice, a helper at work: the forms of the other languages stop everything", o["turn"][:2] == [1, 1] and o["speaking"][:2] == [1, 1] and o["helper"][:2] == [1, 1], str([o["turn"], o["speaking"], o["helper"]]))
    check("the English forms are as they were, idle or with a question waiting", o["enIdle"][:2] == [1, 1] and o["enAsk"][:2] == [1, 1], str([o["enIdle"], o["enAsk"]]))
