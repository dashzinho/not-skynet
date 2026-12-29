"""15 Dec 2026: the session's watchdog (engine/plugs/harness.js) only looked for a session that "never became ready", and a
streaming session is called ready by a timer a second and a half after it starts, so that never fired. A session
that takes a request and then says nothing at all (its connection hung) left him waiting for good. Now: a request
was handed to the session, and for ninety seconds nothing came from it, no event and no output of any kind, while no
tool of his is at work (a tool is at work from its call until the session writes again or the turn ends, as in
mind/requests.js: a long tool run is never taken for a hang): one repair is recorded and the session is restarted,
once. Here with the real harness.js, a session of the test's own and a clock of the test's own."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FAKE = r"""'use strict';
// a harness of the test's own: it takes a request and never answers
module.exports = { id: 'mute', label: 'Mute', create: (J) => {
  let up = false;
  const self = { start() { up = true; global.__made = (global.__made || 0) + 1; setTimeout(() => J.harnessReady(self), 100); },
    stop() { up = false; global.__stopped = (global.__stopped || 0) + 1; }, alive: () => up,
    send(t) { (global.__sent = global.__sent || []).push(t); J.emit('harness', { k: 'user', text: t }); },
    lastActivity: () => global.__raw || 0 };
  return self;
} };
"""

JS = r"""const path = require('path'), fs = require('fs'), { EventEmitter } = require('events');
const root = process.argv[1], tmp = process.argv[2];
let now = Date.parse('2027-01-15T10:00:00Z'), seq = 0; const timers = new Map();
Date.now = () => now;
global.setTimeout = (f, ms) => { const id = ++seq; timers.set(id, { at: now + Math.max(0, ms || 0), f }); return id; };
global.setInterval = (f, ms) => { const id = ++seq; timers.set(id, { at: now + ms, f, every: ms }); return id; };
global.clearTimeout = global.clearInterval = (id) => { timers.delete(id); };
function advance(ms) {
  const end = now + ms;
  for (;;) {
    let next = null, nid = 0;
    for (const [id, t] of timers) if (t.at <= end && (!next || t.at < next.at)) { next = t; nid = id; }
    if (!next) break;
    now = Math.max(now, next.at);
    if (next.every) next.at += next.every; else timers.delete(nid);
    next.f();
  }
  now = end;
}
const { Healer } = require(path.join(root, 'app/core/engine/run/heal.js'));
process.env.NOTSKYNET_HARNESS = 'mute'; delete process.env.NOTSKYNET_HUD_NO_TERM;
let n = 0, before = null;
function world() {
  if (before) before.shuttingDown = true;          // (the world before this one is over: its watchdog with it)
  global.__made = 0; global.__stopped = 0; global.__sent = []; global.__raw = 0;
  const heal = path.join(tmp, `heal-${++n}.jsonl`), bus = new EventEmitter(), c = { logs: [], said: [] };
  const J = { P: { MODELS: path.join(tmp, 'harnesses') }, settings: {}, s: { turnOpen: false, lastOut: 0 }, bootAt: now - 600e3, shuttingDown: false,
    log: (m) => c.logs.push(m), on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), send: () => {}, onMessage: () => {}, onConnect: () => {},
    of: () => ({}), save: () => {}, say: (t) => { c.said.push(t); return true; } };
  J.healer = new Healer({ file: heal, log: J.log, say: (t) => { c.said.push(t); return true; }, now: () => now });
  J.guardProof = (cb) => cb({ ok: true, why: '' });      // (its harness is a stand-in: tests/cases/no_harness_before_the_guard_answers.py is the check of the real question)
  require(path.join(root, 'app/core/engine/plugs/harness.js'))(J);
  before = J;
  J.startHarness(); advance(500);
  c.J = J;
  // (the conversation holds a request open from the asking to the end of the turn, or until he stops it: mind/replies.js)
  const sendH = J.sendToHarness; J.sendToHarness = (t) => { J.s.turnOpen = true; return sendH(t); };
  J.on('harness', (ev) => { if (ev.k === 'end') J.s.turnOpen = false; });
  c.repairs = () => { try { return fs.readFileSync(heal, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l)); } catch { return []; } };
  return c;
}
const out = {};
// a request, and then nothing at all
let c = world(); out.ready = c.J.sessionReady();
c.J.sendToHarness('what is the time'); advance(80e3); out.before = [c.repairs().length, global.__made];
advance(40e3); out.hung = [c.repairs().length, global.__made, global.__stopped];
out.why = c.repairs().map((r) => `${r.part}: ${r.why} -> ${r.action}`);
out.words = JSON.stringify(c.repairs()).includes('what is the time') || c.logs.some((l) => /what is the time/.test(l));
advance(30 * 60e3); out.later = [c.repairs().length, global.__made]; out.said = c.said.length;
// a tool at work for five minutes: never a hang; nor the minutes after it while the session writes
c = world(); c.J.sendToHarness('run the long build'); advance(2000); c.J.emit('harness', { k: 'tool', name: 'Bash', input: {} });
advance(300e3); out.tool = [c.repairs().length, global.__made];
c.J.emit('harness', { k: 'text', text: 'Done.', final: true }); c.J.emit('harness', { k: 'end' }); advance(600e3); out.ended = [c.repairs().length, global.__made];
// it is slow but alive: something comes from it every minute (words, or only raw output, like a long thought)
c = world(); c.J.sendToHarness('think hard');
for (let i = 0; i < 5; i++) { advance(60e3); c.J.emit('harness', { k: 'text', text: 'Still here.', partial: true }); }
for (let i = 0; i < 5; i++) { advance(60e3); global.__raw = now; }
out.slow = [c.repairs().length, global.__made];
// nothing was asked: an idle session is silent for hours, and that is not a hang
c = world(); advance(4 * 3600e3); out.idle = [c.repairs().length, global.__made];
// he stopped the request: it is over, whatever the session says or does not say
c = world(); c.J.sendToHarness('never mind this'); advance(20e3); c.J.s.turnOpen = false; c.J.emit('cancelled'); advance(3600e3); out.stoppedByHim = [c.repairs().length, global.__made];
c = world(); c.J.sendToHarness('never mind this'); advance(20e3); c.J.s.turnOpen = false; advance(3600e3); out.closed = [c.repairs().length, global.__made];
// one that hangs again and again is not restarted for ever: the healer's rest holds
c = world();
for (let i = 0; i < 14; i++) { c.J.sendToHarness('again'); advance(5 * 60e3); }
out.storm = [c.repairs().length, global.__made];
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    tmp = tempfile.mkdtemp(prefix="assistant-hung-")
    os.makedirs(os.path.join(tmp, "harnesses", "mute"))
    open(os.path.join(tmp, "harnesses", "mute", "index.js"), "w", encoding="utf-8").write(FAKE)
    r = subprocess.run(["node", "-e", JS, ROOT, tmp], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the session's watchdog runs with a session of the test's own", False, (r.stderr or r.stdout)[-500:])
        return
    check("a session that took a request and says nothing is left alone for the first ninety seconds", o["ready"] and o["before"] == [0, 1], str(o["before"]))
    check("...then one repair is recorded and the session is restarted, once", o["hung"] == [1, 2, 1], str(o["hung"]))
    check("...as a repair of the session, saying what was wrong and what was done, without his words",
          len(o["why"]) == 1 and o["why"][0].startswith("session: ") and "90 s" in o["why"][0] and "restarted" in o["why"][0] and not o["words"], str(o["why"]))
    check("...and not again afterwards (nothing was asked of the new session), with nothing said aloud for one repair",
          o["later"] == [1, 2] and o["said"] == 0, str(o))
    check("a tool at work for five minutes is never taken for a hang", o["tool"] == [0, 1] and o["ended"] == [0, 1], str(o))
    check("a session that is slow but writes, or only shows it is alive, is not restarted", o["slow"] == [0, 1], str(o["slow"]))
    check("an idle session, asked nothing, is silent for hours and left alone", o["idle"] == [0, 1], str(o["idle"]))
    check("a request he stopped is over: the silence after it is not a hang", o["stoppedByHim"] == [0, 1] and o["closed"] == [0, 1], str(o))
    check("one that hangs again and again (14 times in 70 minutes) is not restarted every time: after the healer's eight "
          "repairs in an hour it rests a quarter of an hour between tries", 8 <= o["storm"][0] <= 10 and o["storm"][1] == o["storm"][0] + 1, str(o["storm"]))
