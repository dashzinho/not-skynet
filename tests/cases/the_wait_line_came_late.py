"""26 Dec 2026, a week of his own logs: "sometimes he doesnt answer". Two things around the line said while an answer
is awaited (mind/requests.js).
  - When the first word (mind/front.js) had no line, the line that says what he is doing waited for two and a half
    seconds whatever was known: in 41 of 73 such turns a tool had been at work for 0.3 s or more by then, in 17 before
    one and a half seconds. Now, once no first word is coming (it passed, was refused, or was never asked for) and a
    tool is known to be at work, the line is said from one and a half seconds on. A turn with no tool at work is left
    alone: it is about to answer, and a line in front of a short answer is worse than the wait.
  - 16 of the week's 39 "still at it" lines came two seconds or less before the answer. The session's words reached
    the app only when a sentence of them may have ended (claude-code/stream.js), so for the time the first sentence
    took to write nothing knew an answer was coming. The session now says when it begins to write ('writing', once
    for a block of text), and no line of the wait is said from then on: the answer is about to speak. Only while
    that block is being written: a sentence of narration that is not said (it repeats the first word) is followed
    by a tool call that can take most of a minute to write out (a page), and is known as a tool only when it is
    whole. Once the block is over, the wait's lines are back, or that minute would pass without a word. (Narration
    that is said ends them as any speech does, as before.)
Here on a clock of the test's own, with the real requests.js and the real stream.js."""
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
// front: 'said' (its line at 0.8 s), 'pass' | 'another' (no line, told at 0.8 s why), 'none' (nothing asked of it), false (no first word at all)
function world(front) {
  const hs = {};
  const c = { said: [], until: 0, lastSay: 0, t0: 0 };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: () => {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push([Math.round((now - c.t0) / 100) / 10, t]); c.lastSay = now; c.until = now + 1200; return true; }, isSpeaking: () => now < c.until, isMuted: () => false,
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {}, send: () => {}, harness: { interrupt: () => {} }, hush: () => { c.until = 0; },
    sessionUp: () => true, sessionReady: () => true, sendToHarness: () => {}, recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, turn: { currentTool: () => null, silence: () => {}, takeCutOff: () => '' } };
  J.L.isQuiet = () => false;
  if (front) J.front = { bridge: (heard, asked, unsaid, saying) => {
    if (front === 'none') return false;
    setTimeout(() => {
      if (front !== 'said') { J.emit('front:said', { said: false, ms: 800, why: front }); return; }
      if (!unsaid()) return; if (saying) saying(); J.emit('front:said', { said: true, ms: 800, why: '' }); J.say('Checking the fixtures.');
    }, 800);
    return true;
  } };
  require(path.join(root, 'app/core/mind/requests.js'))(J);
  setInterval(() => { if (J.isSpeaking()) J.emit('speech:started'); }, 250);       // (as voice/speech.js reports it)
  c.J = J;
  c.ask = (opts) => { c.t0 = now; J.s.lastUserText = 'look up the fixtures for the weekend'; J.s.turnOpen = true; J.s.turnOpenAt = now; J.sendRequest('look up the fixtures for the weekend', opts || { heard: 'look up the fixtures for the weekend' }); };
  c.tool = () => J.emit('harness', { k: 'tool', name: 'WebSearch', input: { query: 'fixtures' } });
  c.writing = () => J.emit('harness', { k: 'writing', id: 'm:0' });
  // (the block is over: its last hand-over, marked whole by claude-code/stream.js)
  c.whole = (t) => J.emit('harness', { k: 'text', text: t, final: false, partial: true, whole: true, id: 'm:0' });
  return c;
}
const out = {};
let c;
// ---- no first word, and a tool known to be at work: the line from one and a half seconds on ----
c = world('pass'); c.ask(); advance(1000); c.tool(); advance(2000); out.passTool = c.said.slice();
c = world('pass'); c.ask(); advance(1900); c.tool(); advance(1100); out.passToolLater = c.said.slice();
c = world('none'); c.ask(); advance(500); c.tool(); advance(2500); out.noneTool = c.said.slice();
c = world(false); c.ask(); advance(1000); c.tool(); advance(2000); out.offTool = c.said.slice();
// no tool at work: as before, the plain line at four seconds and nothing before it
c = world('pass'); c.ask(); advance(3900); out.passPlainBefore = c.said.length; advance(600); out.passPlain = c.said.map((x) => x[0]);
// the first word is coming, or was said: no line on top of it
c = world('said'); c.ask(); advance(700); c.tool(); advance(2300); out.saidTool = c.said.slice();
// it was another request's first word that was not said: this one's may still come
c = world('another'); c.ask(); advance(1000); c.tool(); advance(1400); out.anotherBefore = c.said.length; advance(200); out.another = c.said.map((x) => x[0]);
// a scheduled request: nothing
c = world('pass'); c.ask({ quiet: true }); advance(1000); c.tool(); advance(5000); out.scheduled = c.said.length;
// ---- the session has begun to write: no line of the wait from then on ----
// (the "still at it" line, about six seconds in: the answer's first sentence is being written)
c = world('said'); c.ask(); advance(1000); c.tool(); advance(4800); c.writing(); advance(2200); out.writingGap = c.said.map((x) => x[1]);
// (without it: the line)
c = world('said'); c.ask(); advance(1000); c.tool(); advance(7000); out.plainGap = c.said.length;
// (the plain line at four seconds, when no tool was seen)
c = world('pass'); c.ask(); advance(3000); c.writing(); advance(3000); out.writingPlain = c.said.length;
// (the long wait's line, sixteen seconds after the first word)
c = world('said'); c.ask(); advance(16500); c.writing(); advance(1500); out.writingLong = c.said.length;
// (what it wrote was followed by a tool: it is at work again, and the wait's lines are back)
c = world('said'); c.ask(); advance(1000); c.tool(); advance(2000); c.writing(); advance(500); c.tool(); advance(6000); out.writingThenTool = c.said.map((x) => x[0]);
// (one sentence of narration that is not said, then a long tool call being written out, of which nothing is known until it is whole)
c = world('said'); c.ask(); advance(1000); c.writing(); advance(500); c.whole('Let me check the fixtures.'); advance(11000); out.wroteThenCallEarly = c.said.length; advance(9000); out.wroteThenCall = c.said.map((x) => x[0]);
// ---- the session's own report that it writes ----
const { StreamMapper } = require(path.join(root, 'app/features/models/claude-code/stream.js'));
const m = new StreamMapper();
const ev = (e) => m.feed({ type: 'stream_event', event: e }).map((x) => x.k);
const ks = [];
ks.push(ev({ type: 'message_start', message: { id: 'msg1' } }));
ks.push(ev({ type: 'content_block_start', index: 0, content_block: { type: 'text' } }));
ks.push(ev({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: '\n' } }));
ks.push(ev({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: 'Two' } }));
ks.push(ev({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: ' matches on Saturday.' } }));
ks.push(ev({ type: 'content_block_start', index: 1, content_block: { type: 'tool_use' } }));
ks.push(ev({ type: 'content_block_delta', index: 1, delta: { type: 'input_json_delta', partial_json: '{"q":' } }));
ks.push(ev({ type: 'content_block_start', index: 2, content_block: { type: 'text' } }));
ks.push(ev({ type: 'content_block_delta', index: 2, delta: { type: 'text_delta', text: 'And' } }));
out.mapper = ks;
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-wait-line-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120,
                       env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stdout + r.stderr)[-600:])
        return
    check("the first word passed and a tool is at work: the line that says so at one and a half seconds", o["passTool"] == [[1.5, "Searching the web."]], str(o["passTool"]))
    check("a tool that shows itself at 1.9 s: the line a moment later, not at two and a half", len(o["passToolLater"]) == 1 and 1.9 <= o["passToolLater"][0][0] <= 2.1, str(o["passToolLater"]))
    check("nothing was asked of the first word (a short answer, a question waiting): the same", o["noneTool"] == [[1.5, "Searching the web."]], str(o["noneTool"]))
    check("no first word at all: the same", o["offTool"] == [[1.5, "Searching the web."]], str(o["offTool"]))
    check("no tool at work: nothing before the plain line at four seconds, as before", o["passPlainBefore"] == 0 and len(o["passPlain"]) == 1 and 4.0 <= o["passPlain"][0] <= 4.4, str([o["passPlainBefore"], o["passPlain"]]))
    check("the first word was said: no line on top of it", o["saidTool"] == [[0.8, "Checking the fixtures."]], str(o["saidTool"]))
    check("another request's first word was dropped: this one's may still come, so not before two and a half seconds", o["anotherBefore"] == 0 and o["another"] == [2.5], str([o["anotherBefore"], o["another"]]))
    check("a scheduled request gets no line", o["scheduled"] == 0, str(o["scheduled"]))
    check("the session has begun to write its answer: no \"still at it\" on top of it", o["writingGap"] == ["Checking the fixtures."] and o["plainGap"] == 2, str([o["writingGap"], o["plainGap"]]))
    check("...nor the plain line, nor the long wait's", o["writingPlain"] == 0 and o["writingLong"] == 1, str([o["writingPlain"], o["writingLong"]]))
    wc = o["wroteThenCall"]
    check("the block it wrote is over and a long tool call is being written out: the long wait's line is said, sixteen seconds after the first word",
          o["wroteThenCallEarly"] == 1 and len(wc) == 2 and 16.5 <= wc[1] <= 17.5, str([o["wroteThenCallEarly"], wc]))
    wt = o["writingThenTool"]
    check("what it wrote was followed by a tool: at work again, and the line comes when that tool has run for five seconds", len(wt) == 2 and 8.4 <= wt[1] <= 9.1, str(wt))
    mp = o["mapper"]
    check("the session says once that a block of text is being written, at its first letter, and never for a tool call",
          mp[2] == [] and mp[3] == ["writing"] and "writing" not in mp[4] and mp[5] == [] and mp[6] == [] and mp[8] == ["writing"], str(mp))
