"""The mind's own "Let me check the calendar." a second after a line of the wait is the same thing twice, and left out
(mind/requests.js J.waitLine, asked by mind/replies.js). In narration, a sentence written before a tool, any short one
that only announces ("Putting the list up now.") is that too; in an answer it is said, for there it is the result. Never a
fact, a figure or a question; and only for the request the line was said for, for a few seconds. With the real
requests.js and replies.js, on a clock of the test's own."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path');
const root = process.argv[1], app = (f) => require(path.join(root, 'app', f));
let now = Date.parse('2027-01-15T10:00:00Z'); Date.now = () => now;
const ticks = []; global.setInterval = (f) => { ticks.push(f); return ticks.length; }; global.clearInterval = (id) => { ticks[id - 1] = null; };
const out = {};
// what a line covers, from the moment it is said
function lines() {
  const h = {};
  const J = { L: { ...app('core/engine/run/local.js') }, P: app('core/engine/settings/paths.js'), settings: {}, s: { earState: 'standby', turnOpen: true, turnOpenAt: now, thinking: false, lastUserText: 'what is on for the choir tomorrow' }, said: [],
    log: () => {}, on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => (h[e] || []).slice().forEach((f) => f(a)), say: (t) => { J.said.push(t); J.at = now; return true; }, at: 0,
    isSpeaking: () => false, isMuted: () => false, lastSayAt: () => J.at, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {}, send: () => {}, harness: { interrupt: () => {} }, hush: () => {},
    sessionUp: () => true, sessionReady: () => true, sendToHarness: () => {}, recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, turn: { currentTool: () => null, silence: () => {}, takeCutOff: () => '' } };
  J.L.isQuiet = () => false;
  app('core/mind/requests.js')(J);
  J.ask = () => J.sendRequest('what is on for the choir tomorrow', { heard: 'what is on for the choir tomorrow' });
  J.wait = () => { J.emit('harness', { k: 'tool', name: 'WebSearch', input: { query: 'x' } }); now += 250; ticks.forEach((f) => f && f()); };
  return J;
}
let J = lines(); J.ask();
const c = (...a) => J.waitLine.covers(...a);
out.before = c('Let me check the choir.');
J.wait(); out.line = J.said.slice();
out.after = ['Let me check the choir.', '[happy] Let me check the choir.'].map((x) => c(x));
out.never = ['There are two rehearsals tomorrow.', 'Let me check: it is at 3.', 'Shall I check the choir?', 'Putting the list on screen now.'].map((x) => c(x));
out.narration = ['[happy] Putting the list on screen now.', "Sorting them now, I'll say when it is done."].map((x) => c(x, true));
out.neverThere = ['Nothing is on now.', 'Switching 3 lamps off now.', 'Putting the list up now, shall I?', 'The lamps are off now.', 'Putting the long list of every lamp in the house and the garden on the screen for you now.'].map((x) => c(x, true));
out.confirms = c("I'm looking for a room by the harbour, and the dinner is dropped.", true);
{ const K = lines(); K.ask(); now += 9000; ticks.forEach((f) => f && f()); out.first = [K.said.slice(), K.waitLine.covers('Let me check the choir.')]; }
now += 9500; out.late = c('Let me check the choir.');
J = lines(); J.ask(); J.wait(); out.again = J.waitLine.covers('Let me check the choir.'); J.ask(); out.next = J.waitLine.covers('Let me check the choir.');
J = lines(); J.ask(); J.wait(); J.emit('turn:end', {}); out.over = J.waitLine.covers('Let me check the choir.');
// which of its sentences replies.js asks about, and as what
function replies() {
  const h = {}, said = [], logs = [], seen = [];
  const J = { L: { ...app('core/engine/run/local.js') }, settings: {}, s: { thinking: false, turnOpen: false, lastUserText: '', earState: 'standby', lastSubmit: Date.now() },
    P: app('core/engine/settings/paths.js'), log: (m) => logs.push(m), send: () => {}, setStatus: () => {}, setThinking: () => {},
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).forEach((f) => f(a)); },
    say: (t) => { said.push(t); return true; }, isMuted: () => false, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0, present: () => true,
    harness: { handleError: () => false }, lastRequest: () => ({}), isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null, healer: { incident: () => {} } };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  J.waitLine = { covers: (s, narration) => { seen.push([s, narration === true]); return narration === true; } };
  app('core/mind/replies.js')(J);
  const H = (ev) => h.harness.forEach((f) => f(ev));
  J.s.lastUserText = 'show me the list of lamps'; J.emit('request', { text: J.s.lastUserText }); H({ k: 'user', text: J.s.lastUserText });
  return { H, said, logs, seen };
}
const LINE = 'Putting the list on screen now.';
const A = replies();
A.H({ k: 'text', text: LINE, final: false, partial: true, whole: true, id: 'a:0' }); A.H({ k: 'text', text: LINE, final: false, id: 'a:0' }); A.H({ k: 'tool', name: 'Write', input: {} });
out.told = { said: A.said, log: A.logs.filter((l) => /^not said twice/.test(l)) };
const B = replies();
B.H({ k: 'text', text: LINE, final: false, partial: true, whole: true, id: 'b:0' }); B.H({ k: 'text', text: LINE, final: true, id: 'b:0' }); B.H({ k: 'end' });
out.answer = B.said;
const C = replies();
C.H({ k: 'text', text: `${LINE} It has nine of them, and the two by the gate are new. Th`, final: false, partial: true, id: 'c:0' });
out.running = { said: C.said, asked: C.seen.filter((x) => x[0] === LINE) };
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": tempfile.mkdtemp(prefix="assistant-twice-")})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stderr or r.stdout)[-600:])
        return
    check("with nothing said yet, his own announcement is said", o["before"] is False and o["line"] == ["Searching the web."], str([o["before"], o["line"]]))
    check("after a line of the wait his \"let me check\" is the same thing twice, one of his sounds in front too", o["after"] == [True, True], str(o["after"]))
    check("...an answer, a figure, a question, or an announcement that may be the answer is not", o["never"] == [False] * 4, str(o["never"]))
    check("in narration any short announcement is", o["narration"] == [True, True], str(o["narration"]))
    check("...never a fact, a figure, a question, a result or a long sentence", o["neverThere"] == [False] * 5, str(o["neverThere"]))
    check("...nor what he says he understood, nor anything after a line that names no work; and the first line is never that he is still at it", o["confirms"] is False and len(o["first"][0]) == 1 and "till" not in o["first"][0][0] and o["first"][1] is False, str([o["confirms"], o["first"]]))
    check("it holds for that request and a few seconds only", o["again"] is True and not (o["late"] or o["next"] or o["over"]), str([o["again"], o["late"], o["next"], o["over"]]))
    n = o["told"]
    check("replies: an announcement before a tool is asked about as narration, and left out", n["said"] == [] and len(n["log"]) == 1 and "the stock line covered it" in n["log"][0], str(n))
    check("replies: the same words as the whole answer are said", o["answer"] == ["Putting the list on screen now."], str(o["answer"]))
    g = o["running"]
    check("replies: the first sentence of a block that goes on may be the answer: not asked about as narration, and said",
          g["said"][:1] == ["Putting the list on screen now."] and g["asked"] and not any(x[1] for x in g["asked"]), str(g))
