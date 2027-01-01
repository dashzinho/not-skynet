"""15 Dec 2026, security review of that day's late stop (a "stop" said over the end of his sentence is reported after
it, listener.py BargeWatcher.poll, with late: true and no check of whose voice it was). A second stop within ten
seconds means "stop everything" (mind/requests.js, cancelJob): one spoken stop reported by both of the listener's
watchers, or a "Stop." from the television after his own, ended the work the first stop had spared. A late stop is a
first stop or none. Here with the real ear.js, a listener that is not the real one, and a clock of the test's own."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1];
let now = Date.parse('2027-01-15T10:00:00Z'); Date.now = () => now;
// (the listener is a process of its own: here one whose lines the test writes)
const cp = require('child_process'); let proc = null;
cp.spawn = () => { proc = new EventEmitter(); proc.stdout = new EventEmitter(); proc.stderr = new EventEmitter(); proc.stdin = { writable: true, write() {} }; return proc; };
const EAR = require(path.join(root, 'app/features/ears/ear.js'));
function world() {
  const hs = {}, c = { cancels: 0, hushes: 0, holds: 0, logs: [] };
  const J = { settings: { wake: true }, s: {}, P: { PY: 'python', EARS: '.' }, EAR_KEYS: {}, TUNING: {}, log: (m) => c.logs.push(m), send: () => {}, fx: () => {}, ttsWrite: () => {},
    on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { (hs[e] || []).forEach((f) => f(a)); }, onMessage: () => {}, onConnect: () => {}, route: () => {},
    healer: { incident: () => {}, note: () => {}, resting: () => 0 }, hush: () => { c.hushes++; }, cancelJob: () => { c.cancels++; J.emit('cancelled'); }, submit: () => {}, holdOn: () => { c.holds++; J.hush(); } };
  EAR(J); J.startEar();
  const mine = proc;
  c.J = J;
  c.stop = (text, late) => mine.stdout.emit('data', JSON.stringify(late ? { e: 'stop', text, late: true } : { e: 'stop', text }) + '\n');
  c.wait = (ms) => { now += ms; };
  c.at = () => [c.cancels, c.hushes];
  return c;
}
const out = {};
let c = world(); c.stop('Stop.'); c.wait(1000); c.stop('Stop.', true); out.twice = c.at(); out.twiceLog = c.logs.filter((l) => /^voice stop/.test(l));
c = world(); c.stop('Stop.', true); c.wait(1000); c.stop('Stop.'); out.twiceOtherWay = c.at();
c = world(); c.stop('Stop.'); c.wait(5000); c.stop('Stop.', true); out.fiveLater = c.at();
c = world(); c.stop('Stop.', true); out.alone = c.at();
c = world(); c.stop('Stop.'); c.wait(11000); c.stop('Stop.', true); out.elevenLater = c.at();
c = world(); c.stop('Stop.'); c.wait(5000); c.stop('Stop.'); out.hisSecond = c.at();
c = world(); c.stop('Stop.'); c.wait(1000); c.stop('Stop.'); out.hisSecondAtOnce = c.at();
// a stop taken as his words by mind/requests.js ('cancelled'), then the same one late from the listener
c = world(); c.J.emit('cancelled'); c.wait(1000); c.stop('Stop.', true); out.afterWords = c.at();
c = world(); c.J.emit('cancelled'); c.wait(6000); c.stop('Stop.', true); out.afterWordsLater = c.at();
c = world(); c.stop('Wait.', true); out.hush = c.at();
// a "wait" holds his work only when the listener knows the voice for theirs (theirs), and not when it is a late one
const mine = (m) => { const w = world(); proc.stdout.emit('data', JSON.stringify({ e: 'stop', text: 'Hang on.', ...m }) + '\n'); return [w.holds, w.hushes, w.cancels]; };
out.holds = [{ theirs: true }, {}, { theirs: true, late: true }].map(mine);
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the ear takes a stop", False, (r.stdout + r.stderr)[-600:])
        return
    check("one stop reported twice, the second late, a second apart, is one stop", o["twice"] == [1, 0], str([o["twice"], o["twiceLog"]]))
    check("...whichever of the two came first", o["twiceOtherWay"] == [1, 0], str(o["twiceOtherWay"]))
    check("...and the log says the second was left out, without its words", len(o["twiceLog"]) == 2 and "left out" in o["twiceLog"][1] and "Stop" not in o["twiceLog"][1], str(o["twiceLog"]))
    check("a late stop five seconds after a stop is never the second stop that ends everything: his voice is hushed, no more", o["fiveLater"] == [1, 1], str(o["fiveLater"]))
    check("...nor after a stop that was taken as his words", o["afterWords"] == [0, 0] and o["afterWordsLater"] == [0, 1], str([o["afterWords"], o["afterWordsLater"]]))
    check("a late stop by itself still stops", o["alone"] == [1, 0] and o["elevenLater"] == [2, 0], str([o["alone"], o["elevenLater"]]))
    check("his own second stop is still a second stop", o["hisSecond"] == [2, 0] and o["hisSecondAtOnce"] == [2, 0], str([o["hisSecond"], o["hisSecondAtOnce"]]))
    check("'wait' said late hushes, as it does on time", o["hush"] == [0, 1], str(o["hush"]))
    check("'hang on' in their voice holds the work; in a voice nobody knows, or late, it is for his voice only", o["holds"] == [[1, 1, 0], [0, 1, 0], [0, 1, 0]], str(o["holds"]))
    lis = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("the listener marks the stop it reports late", 'emit("stop", text=late, late=True)' in lis, "")
