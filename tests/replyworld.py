"""A small world around app/core/mind/replies.js for the cases that check what is said of a reply: what the harness
writes goes in (ask, narrate, answer, end), what is said and logged comes out. No voice, no session.
Used with: node -e (WORLD + the case's own lines) ROOT, in a throwaway NOTSKYNET_HOME."""

WORLD = r"""
const path = require('path');
const root = process.argv[1];
function world(o = {}) {
  const hs = {};
  const c = { said: [], logs: [], speaking: false, n: 0 };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P: require(path.join(root, 'app/core/engine/settings/paths.js')), settings: Object.assign({ maxChars: 1400 }, o.settings || {}),
    s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '' },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t, opts) => { c.said.push(t); J.emit('spoken', { text: t, interrupt: !!(opts && opts.interrupt) }); return true; },
    isSpeaking: () => c.speaking, isMuted: () => false, lastSayAt: () => 0, speechEndedAt: () => 0,
    lastSpoken: () => c.said[c.said.length - 1] || '', lastSpokenEnd: () => c.said[c.said.length - 1] || '',
    walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), harness: null, hush: () => {}, tellEar: () => {},
    isDisplayPath: () => false, brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} } };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/place.js'))(J);
  if (o.front) { J.settings.front = false; require(path.join(root, 'app/core/mind/front.js'))(J); }
  c.J = J;
  c.ask = (q) => { c.said.length = 0; J.emit('heard', q); J.s.lastUserText = q; J.emit('request', { text: q, raw: q }); J.emit('harness', { k: 'user' }); };
  c.narrate = (text) => J.emit('harness', { k: 'text', text, final: false, id: `b${++c.n}` });
  c.answer = (text) => J.emit('harness', { k: 'text', text, final: true, id: `b${++c.n}` });
  c.end = () => J.emit('harness', { k: 'end' });
  c.note = (text) => { const r = { text: text || 'and tomorrow', prefix: [] }; J.emit('request:compose', r); return r.prefix.join(' '); };
  c.words = () => c.said.join(' ').split(/\s+/).filter(Boolean).length;
  c.end();
  return c;
}
"""
