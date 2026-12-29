"""14 Dec 2026: between the first word and the answer there was silence of 0.6 s to 16 s while a slow tool ran. The
lines for a long wait (mind/requests.js) came 16 s after the first word at the earliest, and in fact not at all: the
voice reports 'speech:started' four times a second while anything is being said (voice/speech.js), the wait's own line
included, and each report ended the wait's lines, so the "On it." or the first word that began them also ended them.
Now: when a tool of the conversation's session has been at work for more than five seconds, nothing has been said
since the first word and five seconds have passed since any speech, one short "still on it" line is said, about six
seconds in; once, never while he speaks, never for a scheduled request, never when no tool is at work. And the lines
for a long wait are ended by an answer, by him, or by other speech, not by their own sound. Here on a clock of the
test's own, with the real requests.js."""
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
    say: (t) => { c.said.push([Math.round((now - c.t0) / 100) / 10, t]); c.lastSay = now; c.until = now + 1200; return true; }, isSpeaking: () => now < c.until, isMuted: () => false,
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {}, send: () => {}, harness: { interrupt: () => {} }, hush: () => { c.until = 0; },
    sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => c.sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, turn: { currentTool: () => null, silence: () => {}, takeCutOff: () => '' } };
  J.L.isQuiet = () => false;
  // the first word (mind/front.js), 0.8 s after he asked: said only if nothing was said since
  if (o.front !== false) J.front = { bridge: (heard, asked, unsaid, saying) => setTimeout(() => { if (!unsaid()) return; if (saying) saying(); J.say('Checking the build.'); }, 800) };
  require(path.join(root, 'app/core/mind/requests.js'))(J);
  setInterval(() => { if (J.isSpeaking()) J.emit('speech:started'); }, 250);       // (as voice/speech.js reports it)
  c.J = J;
  c.ask = (opts) => { c.t0 = now; J.s.lastUserText = 'check the build for me please'; J.s.turnOpen = true; J.s.turnOpenAt = now; J.sendRequest('check the build for me please', opts || { heard: 'check the build for me please' }); };
  c.tool = () => J.emit('harness', { k: 'tool', name: 'Bash', input: { command: 'npm run build' } });
  c.at = () => c.said.map((x) => x[0]);
  return c;
}
const out = {};
// a tool at work from the first second: one line, about six seconds in; the long wait goes on after it
let c = world(); c.ask(); advance(1000); c.tool(); advance(14900);
out.tool = c.at(); out.toolLines = c.said.map((x) => x[1]);
advance(45000); out.toolLater = c.at();
// no tool at work: nothing before the long wait's own line, sixteen seconds after the first word, and then on
c = world(); c.ask(); advance(16500); out.none = c.at(); advance(1000); out.noneThen = c.at(); advance(41000); out.noneLater = c.at();
// a tool that begins at four seconds has been at work for five at nine
c = world(); c.ask(); advance(4000); c.tool(); advance(11000); out.late = c.at();
// one tool after another with no word between: still at work
c = world(); c.ask(); advance(1000); c.tool(); advance(2000); c.J.emit('harness', { k: 'usage', tokens: 100 }); c.tool(); advance(12000); out.chain = c.at();
// the answer began: no line, and none after it
c = world(); c.ask(); advance(1000); c.tool(); advance(2000);
c.J.emit('harness', { k: 'text', text: 'The build', partial: true }); c.J.emit('reply', { text: 'The build passed.' }); c.J.say('The build passed.'); advance(20000);
out.answered = c.said.map((x) => x[1]);
// he is speaking at six seconds: not then; when he has finished, if it is still silent
c = world(); c.ask(); advance(1000); c.tool(); advance(4000); c.J.s.earState = 'listening'; advance(3000); out.speaking = c.at().length; c.J.s.earState = 'standby'; advance(1000); out.spoken = c.at();
// quiet mode, a scheduled request, the turn stopped: nothing
c = world(); c.J.L.isQuiet = () => true; c.ask(); advance(1000); c.tool(); advance(12000); out.quietMode = c.at().length; c.J.L.isQuiet = () => false;
c = world(); c.ask({ quiet: true }); advance(1000); c.tool(); advance(14000); out.scheduled = c.at().length;
c = world(); c.ask(); advance(1000); c.tool(); advance(2000); c.J.cancelJob({ only: 'answer' }); advance(13000); out.stopped = c.at();
// without a first word, the tool known since the first second: the line that says so at one and a half seconds
// (26 Dec 2026: it was two and a half), the next one five seconds after it
c = world({ front: false }); c.ask(); advance(1000); c.tool(); advance(14900); out.plain = c.at();
// something else said meanwhile (not the wait's own line) ends the wait's lines, as before
c = world(); c.ask(); advance(1000); c.tool(); advance(2000); c.J.say('Your timer is done.'); advance(30000); out.other = c.said.map((x) => x[1]);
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
    t = o["tool"]
    check("a tool at work since the first second: the first word, then exactly one line about six seconds in",
          len(t) == 2 and t[0] == 0.8 and 5.9 <= t[1] <= 6.6, str([t, o["toolLines"]]))
    check("...a short one, not the first word again", len(o["toolLines"]) == 2 and o["toolLines"][1] != o["toolLines"][0] and len(o["toolLines"][1].split()) <= 12, str(o["toolLines"]))
    tl = o["toolLater"]
    check("...and the long wait goes on after it: the next line twelve seconds on, then every forty", len(tl) == 4 and 17.9 <= tl[2] <= 19 and 57 <= tl[3] <= 60, str(tl))
    check("no tool at work: nothing between the first word and the long wait's line, sixteen seconds after it",
          o["none"] == [0.8] and len(o["noneThen"]) == 2 and 16.7 <= o["noneThen"][1] <= 17.2, str([o["none"], o["noneThen"]]))
    check("...and the long wait's lines keep coming (their own sound does not end them)", len(o["noneLater"]) == 3 and 56 <= o["noneLater"][2] <= 58, str(o["noneLater"]))
    check("a tool that begins at four seconds: the line when it has been at work for five", len(o["late"]) == 2 and 8.9 <= o["late"][1] <= 9.6, str(o["late"]))
    check("one tool after another with no word between is still work going on", len(o["chain"]) == 2 and 5.9 <= o["chain"][1] <= 6.6, str(o["chain"]))
    check("the answer began: no line", o["answered"] == ["Checking the build.", "The build passed."], str(o["answered"]))
    check("never while he speaks; once he has finished, if it is still silent", o["speaking"] == 1 and len(o["spoken"]) == 2 and 8 <= o["spoken"][1] <= 8.6, str([o["speaking"], o["spoken"]]))
    check("quiet mode, a scheduled request and a stopped turn get no line", o["quietMode"] == 0 and o["scheduled"] == 0 and o["stopped"] == [0.8], str([o["quietMode"], o["scheduled"], o["stopped"]]))
    check("without a first word: the line at one and a half seconds, the next one five seconds after it", len(o["plain"]) == 2 and o["plain"][0] == 1.5 and 6.4 <= o["plain"][1] <= 7.1, str(o["plain"]))
    check("something else said meanwhile ends the wait's lines, as before", o["other"] == ["Checking the build.", "Your timer is done."], str(o["other"]))
