"""15 Dec 2026, security review of the second lane (app/core/mind/lane.js). "Is that going to Bob? Don't send it" and "why
don't you leave that file?" are questions by their shape, and every question said while a tool is at work is held for
the lane. Had it answered ("Yes, to Bob."), the conversation was told only "do not answer it again; carry on", and
carried on with what he had just refused. A no, a stop or a correction is not for the lane: it does not fit, and asked
all the same the lane declines at once, without asking any model. Here with a session that would answer anything."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1];
const LANE = require(path.join(root, 'app/core/mind/lane.js'));
const made = [], events = [], hs = {};
// a session that answers whatever it is asked
const spawn = () => {
  const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.kill = () => {};
  const m = { sent: [] }; made.push(m);
  p.stdin = { writable: true, destroyed: false, end() {}, write(l) {
    m.sent.push(JSON.parse(l).message.content);
    setTimeout(() => p.stdout.emit('data', JSON.stringify({ type: 'assistant', message: { id: 'm' + m.sent.length, content: [{ type: 'text', text: 'Yes, to Bob.' }] } }) + '\n' + JSON.stringify({ type: 'result', subtype: 'success' }) + '\n'), 20);
    return true; } };
  return p;
};
const J = { settings: {}, s: { turnOpen: true }, log: () => {}, P: { person: () => ({ he: 'he' }) },
  on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { events.push([e, a && a.why]); },
  brain: { recentTurns: () => [{ role: 'user', text: 'send the report to Bob', t: 1 }] }, laneSeam: { exe: 'claude-not-real', spawn } };
LANE(J);
const asked = () => made.reduce((n, m) => n + m.sent.length, 0);
const NOS = ["is that going to Bob? don't send it", "why don't you leave that file?", 'wait, is that the right one?', 'can you stop that please?', 'is it sending now? cancel it',
  'what are you doing, not that one', 'did you hear me? never mind', 'do not send that, is it clear?', 'isso vai para o Bob? não envies', "c'est pour Bob ? non, attends", 'geht das an Bob? nein, warte'];
const out = { nos: [], fits: NOS.map((t) => LANE.fits(t)) };
(async () => {
  // (the session is up first, so that only its refusal keeps the model from being asked)
  const first = await J.lane.ask('what is the capital of Australia?');
  out.first = [first.answer, asked()];
  for (const t of NOS) { const r = await J.lane.ask(t); out.nos.push([r.answer, r.why, asked()]); }
  const again = await J.lane.ask('and who wrote Hamlet?');
  out.again = [again.answer, asked()];
  out.events = events.filter((e) => e[0] === 'lane:deferred').map((e) => e[1]);
  out.plain = ['what is the capital of Australia?', 'how many days until Christmas', 'play some music for me', 'who is the president of France?'].map((t) => LANE.fits(t));
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-lane-no-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        assert "crashed" not in o, o["crashed"]
    except Exception as e:
        check("the second lane runs", False, (str(e) + r.stdout + r.stderr)[-600:])
        return
    check("the session here answers anything it is asked", o["first"] == ["Yes, to Bob.", 1], str(o["first"]))
    check("a no shaped like a question is declined by the lane at once: no model is asked, nothing is answered",
          len(o["nos"]) == 11 and all(n == ["", "refusal", 1] for n in o["nos"]), str(o["nos"]))
    check("...each one a deferral, so his words go to the conversation as they did before there was a lane", o["events"] == ["refusal"] * 11, str(o["events"]))
    check("...and such words are not held for it in the first place", o["fits"] == [""] * 11, str(o["fits"]))
    check("a plain question is still its to answer", o["again"] == ["Yes, to Bob.", 2] and o["plain"] == ["question", "question", "short", "question"], str([o["again"], o["plain"]]))
