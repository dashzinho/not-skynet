"""15 Dec 2026, speech review: "wait", "hold on" and "enough" emptied what was waiting to be said and nothing more. A
reply still being written went on with its next sentence a moment later; when the word came as a cut-in, the silence
ran out after eight seconds with the reply still arriving; and the word itself was written nowhere, so the record did
not show why he had stopped talking. The word is now written as his, and the reply it was said over stays unsaid to
its end: until its turn ends or he asks for something. Nothing that comes after that turn is lost to it, and a
cut-in that was no "wait" ends after eight seconds as it did."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), root = process.argv[1];
const real = Date.now; let skew = 0; Date.now = () => real() + skew;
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
const A = 'Lisbon is the largest of the three.', B = ' Porto comes second by a long way.', C = ' Faro is the smallest and the warmest.';
const part = (X, text, whole) => X.feed({ k: 'text', text, final: false, partial: true, id: 'm:0', ...(whole ? { whole: true } : {}) });
const out = {};
// a reply being written: its first sentence is said, he says "wait", the rest arrives over the next ten seconds
function scene(how, o = {}) {
  skew = 0;
  const X = replies(); X.open();
  part(X, A + ' Po');
  const first = X.said.slice();
  skew += 2000;                                  // (he lets two seconds of it go by)
  if (how === 'cutin' || how === 'both') X.J.emit('addressed', { barge: true });
  let held;
  if (how === 'wait' || how === 'both') held = X.J.turn.hushed();
  part(X, A + B + ' Fa');
  const soon = X.said.slice();
  skew += 9000;
  part(X, A + B + C, true);
  X.feed({ k: 'text', text: A + B + C, final: true, id: 'm:0' });
  const rest = X.said.slice();
  X.feed({ k: 'end' });
  // what comes by itself afterwards (a helper's report: no request, no 'user')
  skew += 60e3;
  X.feed({ k: 'text', text: 'The backup has finished without errors.', final: true, id: 'h:0' });
  X.feed({ k: 'end' });
  return { first, soon, rest, after: X.said.slice(rest.length), held, dropped: X.J.turn.dropped(), logs: X.logs.filter((l) => /wait|cut in/.test(l)).length };
}
out.plain = scene('none');
out.wait = scene('wait');
out.both = scene('both');
out.cutin = scene('cutin');
// he asks for something after the "wait": the hold is over with his request
{ skew = 0; const X = replies(); X.open(); part(X, A + ' Po'); X.J.turn.hushed(); X.open();
  X.feed({ k: 'text', text: 'Forty gigabytes are free.', final: true, id: 'n:0' }); out.asked = X.said.slice(1); }
// "wait" before a word of the reply was said (over "On it.", a line of the app's): the answer is still to come, and is said
{ skew = 0; const X = replies(); X.open(); const held = X.J.turn.hushed(); skew += 20e3;
  X.feed({ k: 'text', text: 'Forty gigabytes are free.', final: true, id: 'n:0' }); out.early = [held, X.said.slice()]; }
// "wait" with no turn open (the answer is written, he is saying it): nothing to hold, and the next report is said
{ skew = 0; const X = replies(); X.open(); X.feed({ k: 'text', text: 'Forty gigabytes are free.', final: true, id: 'n:0' }); X.feed({ k: 'end' });
  const held = X.J.turn.hushed(); skew += 60e3;
  X.feed({ k: 'text', text: 'The backup has finished without errors.', final: true, id: 'h:0' }); out.idle = [held, X.said.slice(1)]; }

// the word itself: written as his, and the reply told to stay silent
function requests() {
  const hs = {}, c = { logged: [], hushed: 0, held: 0, sent: [] };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P: require(path.join(root, 'app/core/engine/settings/paths.js')), settings: { front: false },
    s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: () => {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: () => true, isSpeaking: () => true, isMuted: () => false, lastSayAt: () => 0, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {},
    walkthroughActive: () => false, send: () => {}, harness: { interrupt: () => {} }, hush: () => { c.hushed++; },
    sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => c.sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: (role, text) => c.logged.push([role, text, J.s.viaTap ? 'tap' : '']) },
    turn: { hushed: () => { c.held++; return true; }, takeCutOff: () => '', silence: () => {} } };
  require(path.join(root, 'app/core/mind/requests.js'))(J);
  c.J = J; return c;
}
out.words = ['wait', 'Hold on.', 'Assistant, enough', "that's enough"].map((w) => { const c = requests(); c.J.submit(w); return [c.logged, c.hushed, c.held, c.sent.length]; });
{ const c = requests(); c.J.s.viaTap = real(); c.J.submit('wait'); out.tapped = c.logged; }
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-wait-")
    r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stderr or r.stdout)[-600:])
        return
    a, b, c = "Lisbon is the largest of the three.", "Porto comes second by a long way.", "Faro is the smallest and the warmest."
    report = ["The backup has finished without errors."]
    p = o["plain"]
    check("with nothing said over it, a reply is said sentence by sentence as it is written", p["first"] == [a] and p["soon"] == [a, b] and p["rest"] == [a, b, c] and p["after"] == report, str(p))
    w = o["wait"]
    check("\"wait\" over a reply still being written: its next sentence is not said a moment later", w["held"] is True and w["soon"] == [a], str(w))
    check("...nor the rest of it, however long the reply takes to arrive", w["rest"] == [a], str(w))
    check("...and what comes by itself after that turn is said: the hold ended with the reply", w["after"] == report and w["dropped"] is False, str(w))
    x = o["both"]
    check("\"wait\" as a cut-in: the silence no longer runs out after eight seconds with the reply still arriving", x["rest"] == [a] and x["after"] == report, str(x))
    k = o["cutin"]
    check("a cut-in that was no \"wait\" and led to no request ends after eight seconds, as before (a false one must not cost the answer)",
          k["soon"] == [a] and len(k["rest"]) > 1 and k["rest"][0] == a and len(set(k["rest"])) == len(k["rest"]) and k["after"] == report, str(k))
    check("his next request ends the hold: its answer is said", o["asked"] == ["Forty gigabytes are free."], str(o["asked"]))
    check("\"wait\" before a word of the reply was said holds nothing: the answer is still said", o["early"] == [False, ["Forty gigabytes are free."]], str(o["early"]))
    check("\"wait\" with no turn open holds nothing: the next report is said", o["idle"] == [False, report], str(o["idle"]))
    for said, got in zip(["wait", "Hold on.", "Assistant, enough", "that's enough"], o["words"]):
        check(f"\"{said}\" is written as his words, hushes, tells the reply, and is no request", got == [[["user", said, ""]], 1, 1, 0], str(got))
    check("...a tapped one is written as tapped, like any line", o["tapped"] == [["user", "wait", "tap"]], str(o["tapped"]))
