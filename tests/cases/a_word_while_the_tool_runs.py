"""What is said while an answer is awaited (mind/requests.js), on one clock. The line that says what he is doing comes as
soon as a tool is known to be at work and has something true to say of itself; with nothing of that kind one plain line
at two and a half once a tool has been at work for a second, else at four; then a "still ..." line for as long as nothing is said: after sixteen seconds of
quiet, then every forty. Never while he or they speak, muted, in quiet mode, for a scheduled request, or
while the answer is being written. The lines are ended by the answer and by a stop, not by their own
sound, and anything else he says only begins the silence anew (the voice reports 'speech:started' four times a second while anything is being said, voice/speech.js). There
were two clocks and a line written by a small model; between them minutes of silence were possible. Here on a clock
of the test's own, with the real requests.js."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path');
const root = process.argv[1];
// ---- a clock of the test's own: nothing here waits ----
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
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
function world(o = {}) {
  const hs = {};
  const c = { said: [], logs: [], sent: [], until: 0, lastSay: 0, t0: 0 };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push([Math.round((now - c.t0) / 100) / 10, t]); c.lastSay = now; c.until = now + 1200; return true; }, isSpeaking: () => now < c.until, isMuted: () => !!o.muted, speechEndedAt: () => Math.min(now, c.until),
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {}, send: () => {}, harness: { interrupt: () => {} }, hush: () => { c.until = 0; },
    sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => c.sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, turn: { currentTool: () => null, silence: () => {}, takeCutOff: () => '' } };
  J.L.isQuiet = () => false;
  require(path.join(root, 'app/core/mind/requests.js'))(J);
  setInterval(() => { if (J.isSpeaking()) J.emit('speech:started'); }, 250);       // (as voice/speech.js reports it)
  c.J = J;
  c.ask = (opts) => { c.t0 = now; J.s.lastUserText = 'check the build for me please'; J.s.turnOpen = true; J.s.turnOpenAt = now; J.sendRequest('check the build for me please', opts || { heard: 'check the build for me please' }); };
  c.tool = () => J.emit('harness', { k: 'tool', name: 'Bash', input: { command: 'npm run build' } });      // (says nothing of itself)
  c.web = (k) => J.emit('harness', { k: k || 'tool', name: 'WebSearch', input: k === 'calling' ? undefined : { query: 'x' } });
  c.at = () => c.said.map((x) => x[0]);
  return c;
}
const out = {};
// a tool that says what it does: its line within a quarter second of being known, the next after sixteen seconds of quiet, then every forty
let c = world(); c.ask(); advance(1000); c.web('calling'); advance(300); out.tool = c.said.slice();
advance(1000); c.web(); advance(15400); out.small = c.said.length; advance(2000); out.next = c.at(); advance(42000); out.long = c.at(); out.lines = c.said.map((x) => x[1]);
// ten minutes of it: a line at least every forty-five seconds, never the same one twice running
advance(600000); { const t = c.at().concat((now - c.t0) / 1000); out.gap = Math.max(...t.slice(1).map((x, i) => x - t[i])); out.twice = c.said.some((x, i) => i && x[1] === c.said[i - 1][1]); }
// a tool with nothing to say of itself: that he is still at it, at eight seconds
c = world(); c.ask(); advance(1000); c.tool(); advance(6800); out.plainBefore = c.at(); advance(500); out.plain = c.at(); advance(17600); out.plainNext = c.at();
// ...and one that has, known later: at once
c = world(); c.ask(); advance(1000); c.tool(); advance(1000); c.web(); advance(300); out.later = c.said.slice();
// no tool at work: the plain line, then sixteen seconds of quiet
c = world(); c.ask(); advance(7800); out.noneBefore = c.at(); advance(500); out.none = c.at(); advance(16500); out.noneMid = c.at().length; advance(1000); out.noneThen = c.at();
// "Got it, that as well." was just said for words added to a request: that was the first line
c = world(); c.ask(); advance(500); c.J.s.thinking = true; c.J.submit('And the lamp in the hall as well.', {}); const noted = c.said.length; advance(2500); const at2 = c.sent.length; c.web(); advance(4000);
out.noted = [noted, at2, c.said.length];
// the answer began: no line, and none after it
c = world(); c.ask(); advance(1000); c.web(); advance(2000);
c.J.emit('harness', { k: 'text', text: 'The build', partial: true }); c.J.emit('reply', { text: 'The build passed.' }); c.J.say('The build passed.'); advance(60000);
out.answered = c.said.map((x) => x[1]);
// they are speaking: not then; when they have finished, if it is still silent
c = world(); c.ask(); c.J.s.earState = 'listening'; advance(1000); c.web(); advance(4000); out.speaking = c.at().length; c.J.s.earState = 'standby'; advance(300); out.spoken = c.at();
// quiet mode, muted, a scheduled request: nothing; the turn stopped or over: nothing more
c = world(); c.J.L.isQuiet = () => true; c.ask(); advance(1000); c.web(); advance(32000); out.quietMode = c.at().length; c.J.L.isQuiet = () => false;
c = world({ muted: true }); c.ask(); advance(1000); c.web(); advance(32000); out.muted = c.at().length;
c = world(); c.ask({ quiet: true }); advance(1000); c.web(); advance(34000); out.scheduled = c.at().length;
c = world(); c.ask(); advance(1000); c.web(); advance(2000); c.J.cancelJob({ only: 'answer' }); advance(33000); out.stopped = c.at().length;
c = world(); c.ask(); advance(1000); c.web(); advance(2000); c.J.emit('turn:end', { more: true }); advance(18000); out.more = c.at().length; c.J.emit('turn:end', {}); advance(60000); out.over = c.at().length;
// the voice could not say it (its volume at nothing): not tried four times a second
c = world(); { let n = 0; c.J.say = () => { n++; return false; }; c.ask(); advance(1000); c.web(); advance(9000); out.unsaid = n; }
// something else said meanwhile: the silence is counted from there, and the work is still waited for
c = world(); c.ask(); advance(1000); c.web(); advance(2000); c.J.say('Your timer is done.'); advance(60000); out.other = c.said.map((x) => x[1]);
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-tool-gap-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120,
                       env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stdout + r.stderr)[-400:])
        return
    WEB = "Searching the web."
    check("a tool that says what it does: its line as soon as the call is known", len(o["tool"]) == 1 and o["tool"][0][1] == WEB and 1.0 <= o["tool"][0][0] <= 1.3, str(o["tool"]))
    check("...no second line for a small look-up", o["small"] == 1, str(o["small"]))
    check("...the next after sixteen seconds of quiet, and the one after that forty on", len(o["next"]) == 2 and 17 <= o["next"][1] <= 19 and len(o["long"]) == 3 and 57 <= o["long"][2] <= 60, str([o["next"], o["long"]]))
    check("...short ones, and not the first again", o["lines"][1] != WEB and all(len(x.split()) <= 12 for x in o["lines"]), str(o["lines"]))
    check("ten minutes of work: never more than forty-five seconds without a word, never the same line twice running", o["gap"] <= 45 and not o["twice"], str([o["gap"], o["twice"]]))
    check("a tool with nothing to say of itself, at work for a second: that he is still at it at eight, and nothing empty before", o["plainBefore"] == [] and len(o["plain"]) == 1 and 8 <= o["plain"][0] <= 8.3 and len(o["plainNext"]) == 2 and 23.5 <= o["plainNext"][1] <= 25.9, str([o["plainBefore"], o["plain"], o["plainNext"]]))
    check("...unless one that has something to say comes first", len(o["later"]) == 1 and o["later"][0][1] == WEB and 2.0 <= o["later"][0][0] <= 2.3, str(o["later"]))
    check("no tool at work: the same at eight seconds, then sixteen seconds of quiet", o["noneBefore"] == [] and len(o["none"]) == 1 and o["noneMid"] == 1 and len(o["noneThen"]) == 2 and 24 <= o["noneThen"][1] <= 25.9, str([o["noneBefore"], o["none"], o["noneMid"], o["noneThen"]]))
    check("words added to a request and told so: no first line on top of that", o["noted"][0] == 1 and o["noted"][1] == 2 and o["noted"][2] == 1, str(o["noted"]))
    check("the answer began: no line after it", o["answered"] == [WEB, "The build passed."], str(o["answered"]))
    check("never while they speak; once they have finished, if it is still silent", o["speaking"] == 0 and len(o["spoken"]) == 1 and 5 <= o["spoken"][0] <= 5.4, str([o["speaking"], o["spoken"]]))
    check("quiet mode, muted and a scheduled request get no line", [o["quietMode"], o["muted"], o["scheduled"]] == [0, 0, 0], str([o["quietMode"], o["muted"], o["scheduled"]]))
    check("a stopped turn and one that is over get no more; one whose queued words are next is still waited for", o["stopped"] == 1 and o["more"] == 2 and o["over"] == 2, str([o["stopped"], o["more"], o["over"]]))
    check("a line the voice could not say is not tried again and again", o["unsaid"] == 1, str(o["unsaid"]))
    check("something else said meanwhile: it is still waited for, after sixteen seconds of quiet", o["other"][:2] == [WEB, "Your timer is done."] and len(o["other"]) == 4, str(o["other"]))
