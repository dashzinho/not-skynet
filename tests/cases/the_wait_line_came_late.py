"""No line of the wait goes on top of an answer that is being written (mind/requests.js). The session's words reached the
app only when a sentence of them may have ended (claude-code/stream.js), so for the time the first sentence took to
write nothing knew an answer was coming, and "still at it" came a second before it. The session says when it begins
to write ('writing', once for a block of text), and no line of the wait is said from then on. Only while that block is
being written: a sentence of narration that is not said is followed by a tool call that can take most of a minute to
write out (a page). That call is known from its beginning ('calling'), and the wait's lines are back.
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
function world() {
  const hs = {};
  const c = { said: [], until: 0, lastSay: 0, t0: 0 };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: () => {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push([Math.round((now - c.t0) / 100) / 10, t]); c.lastSay = now; c.until = now + 1200; return true; }, isSpeaking: () => now < c.until, isMuted: () => false,
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {}, send: () => {}, harness: { interrupt: () => {} }, hush: () => { c.until = 0; },
    sessionUp: () => true, sessionReady: () => true, sendToHarness: () => {}, recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, turn: { currentTool: () => null, silence: () => {}, takeCutOff: () => '' } };
  J.L.isQuiet = () => false;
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
// (the plain line at four seconds, when no tool was seen; the "still ..." line with a tool at work; the long wait's)
c = world(); c.ask(); advance(3000); c.writing(); advance(3000); out.writingPlain = c.said.length;
c = world(); c.ask(); advance(1000); c.tool(); advance(9000); c.writing(); advance(5000); out.writingGap = c.said.map((x) => x[1]);
c = world(); c.ask(); advance(1000); c.tool(); advance(18000); out.plainGap = c.said.length; c.writing(); advance(60000); out.writingLong = c.said.length;
// (what it wrote was followed by a tool: it is at work again, and the wait's lines are back)
c = world(); c.ask(); advance(1000); c.writing(); advance(500); c.tool(); advance(300); out.writingThenTool = c.said.slice();
// (one sentence of narration that is not said, then a long call being written out: known from its beginning, and waited for)
c = world(); c.ask(); advance(1000); c.writing(); advance(500); c.whole('Let me check the fixtures.'); c.J.emit('harness', { k: 'calling', name: 'Write' }); advance(60000); out.wroteThenCall = c.said.map((x) => x[0]);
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
ks.push(ev({ type: 'content_block_start', index: 1, content_block: { type: 'tool_use', name: 'WebSearch' } }));
ks.push(ev({ type: 'content_block_delta', index: 1, delta: { type: 'input_json_delta', partial_json: '{"q":' } }));
ks.push(ev({ type: 'content_block_start', index: 2, content_block: { type: 'text' } }));
ks.push(ev({ type: 'content_block_delta', index: 2, delta: { type: 'text_delta', text: 'And' } }));
out.mapper = ks;
out.helper = m.feed({ type: 'stream_event', parent_tool_use_id: 'toolu_1', event: { type: 'content_block_start', index: 0, content_block: { type: 'tool_use', name: 'Read' } } }).length;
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
    check("the answer is being written: no plain line, no \"still at it\", no line of the long wait on top of it",
          o["writingPlain"] == 0 and o["writingGap"] == ["Searching the web."] and o["plainGap"] == 2 and o["writingLong"] == 2, str([o["writingPlain"], o["writingGap"], o["plainGap"], o["writingLong"]]))
    wt = o["writingThenTool"]
    check("what it wrote was followed by a tool: the line that says so, at once", len(wt) == 1 and wt[0][1] == "Searching the web." and 1.5 <= wt[0][0] <= 1.8, str(wt))
    wc = o["wroteThenCall"]
    check("a long call being written out is work: the wait's lines are said meanwhile", len(wc) == 2 and 8 <= wc[0] <= 8.3 and 23 <= wc[1] <= 25, str(wc))
    mp = o["mapper"]
    check("the session says once that a block of text is being written, at its first letter, and that a tool call is, at its beginning",
          mp[2] == [] and mp[3] == ["writing"] and "writing" not in mp[4] and mp[5] == ["calling"] and mp[6] == [] and mp[8] == ["writing"], str(mp))
    check("...a helper's own calls are not reported", o["helper"] == 0, str(o["helper"]))
