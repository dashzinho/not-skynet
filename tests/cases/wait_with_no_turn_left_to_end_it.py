"""15 Dec 2026, review: "wait" could stay held with no turn left to end it. A reply being written is held by "wait"
or "enough" until its turn ends; but a turn stopped in terminal mode has no end, and a session that dies in the
middle of a reply sends none either. The turn stayed "being written", the word said afterwards held it, and the next
helper's report was "not spoken (he cut in)": neither said nor queued. A stop and a lost session now end the turn as
its end would, and a hold never outlives two minutes with nothing written and no request open."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), root = process.argv[1];
const real = Date.now; let skew = 0; Date.now = () => real() + skew;
// (the timers of the module are run by hand: its "six seconds after a stop" is `later()` here)
const timers = []; global.setTimeout = (f) => { timers.push(f); return { unref() {} }; };
const later = () => { for (const f of timers.splice(0)) f(); };
function replies() {
  const h = {}, said = [], logs = [];
  const J = { L: require(path.join(root, 'app/core/engine/run/local')), settings: {}, s: { thinking: true, turnOpen: false, lastUserText: 'tell me about the three ports' },
    P: { person: () => ({ He: 'They', s: '' }) }, log: (m) => logs.push(m), send: () => {}, setStatus: () => {}, setThinking: () => {}, hush: () => {}, tellEar: () => {},
    on: (ev, f) => { (h[ev] = h[ev] || []).push(f); }, emit: (ev, a) => { (h[ev] || []).forEach((f) => f(a)); },
    say: (t) => { said.push(t); }, isSpeaking: () => true, harness: { handleError: () => false }, lastRequest: () => ({}), isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null };
  require(path.join(root, 'app/core/mind/replies'))(J);
  const feed = (ev) => h.harness.forEach((f) => f(ev));
  const open = () => { h.request.forEach((f) => f({ text: 'x' })); feed({ k: 'user', text: 'x' }); };
  return { J, said, logs, feed, open };
}
const A = 'Lisbon is the largest of the three.', REPORT = 'The backup has finished without errors.';
const part = (X, text) => X.feed({ k: 'text', text, final: false, partial: true, id: 'm:0' });
const report = (X) => { const n = X.said.length; X.feed({ k: 'text', text: REPORT, final: true, id: 'h:0' }); X.feed({ k: 'end' }); return X.said.slice(n); };
const lost = (X) => X.logs.filter((l) => /not spoken \(he cut in\)/.test(l)).length;
const out = {};
// the session dies in the middle of the reply (no 'end'); he says "enough" over the silence; a helper reports later
{ skew = 0; const X = replies(); X.open(); part(X, A + ' Po'); const first = X.said.slice();
  X.J.emit('session:lost'); skew += 5000; const held = X.J.turn.hushed(); skew += 30e3;
  out.sessionLost = { first, held, after: report(X), lost: lost(X) }; }
// ...and when the "wait" came BEFORE the session died: the hold dies with the reply it was for
{ skew = 0; const X = replies(); X.open(); part(X, A + ' Po');
  skew += 2000; const held = X.J.turn.hushed(); X.J.emit('session:lost'); skew += 30e3;
  out.heldThenLost = { held, after: report(X), lost: lost(X) }; }
// he says stop (terminal mode: the stopped turn sends no 'end'), then "wait" a moment later
{ skew = 0; const X = replies(); X.open(); part(X, A + ' Po');
  skew += 2000; X.J.s.turnOpen = false; X.J.emit('cancelled'); skew += 9000; later(); const held = X.J.turn.hushed(); skew += 30e3;
  out.stopped = { held, after: report(X), lost: lost(X) }; }
// the backstop: held over a reply whose end is never heard of, by no event at all; two minutes on, what comes is said
{ skew = 0; const X = replies(); X.open(); part(X, A + ' Po');
  skew += 2000; const held = X.J.turn.hushed(); X.J.s.turnOpen = false; skew += 3 * 60e3;
  out.backstop = { held, after: report(X), lost: lost(X) }; }
// ...but within the reply's own time the hold holds (the rest of it, twenty seconds later, is not said)
{ skew = 0; const X = replies(); X.open(); part(X, A + ' Po'); const n = X.said.length;
  skew += 2000; const held = X.J.turn.hushed(); skew += 20e3;
  X.feed({ k: 'text', text: A + ' Porto comes second by a long way.', final: true, id: 'm:0' });
  out.stillHeld = { held, more: X.said.slice(n) }; }
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-wait2-")
    r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stderr or r.stdout)[-600:])
        return
    report = ["The backup has finished without errors."]
    s = o["sessionLost"]
    check("the session died mid-reply: a \"wait\" said afterwards holds nothing", s["first"] == ["Lisbon is the largest of the three."] and s["held"] is False, str(s))
    check("...and the helper's report that comes next is said, not lost as a cut-in", s["after"] == report and s["lost"] == 0, str(s))
    s = o["heldThenLost"]
    check("a \"wait\" that was holding a reply ends with the session that was writing it", s["held"] is True and s["after"] == report and s["lost"] == 0, str(s))
    s = o["stopped"]
    check("a stopped turn that never sends its end is over: \"wait\" after it holds nothing, the next report is said", s["held"] is False and s["after"] == report and s["lost"] == 0, str(s))
    s = o["backstop"]
    check("a hold never outlives two minutes with nothing written and no request open", s["held"] is True and s["after"] == report and s["lost"] == 0, str(s))
    s = o["stillHeld"]
    check("within the reply's own time the hold holds, as before", s["held"] is True and s["more"] == [], str(s))
