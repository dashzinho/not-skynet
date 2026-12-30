// How long each of his requests took, one line per request in state/logs/turns.jsonl, so that one round of work can
// be compared with the next (and with any other voice assistant) by reading a file.
//
// Why (14 Dec 2026): every review so far worked the waits out by hand from assistant.log, whose lines carry the time to
// the second and say nothing per request: "first word after 4.0 s at the median" took an afternoon to find, and could
// not be found again the same way a week later. Here each request he made (spoken, tapped, posted to the app) leaves
// its own line when its turn is over: how it came, when each thing happened in milliseconds after he asked, how many
// steps and tools it took.
//
// What is never written: what he asked, what was said, what a tool was given. Counts, times and the name of the first
// tool only: the record of his words is the brain's, and a file made to be read by a reviewer must hold none of them.
//
// It only listens (to 'heard', 'recalled', 'request:compose', 'request', 'harness', 'reply', 'front:said', 'lane:answered',
// 'lane:deferred', 'speech:sound', 'cancelled', 'addressed', 'session:lost') and changes nothing: every
// handler is wrapped, so a mistake in here is a line in the log and never a request that fails. A request of the app's
// own (a routine, housekeeping) gets no line.
//
// A line (times in ms after he asked; null: it did not happen):
//   v               2 since 23 Dec 2026, when sound_ms changed its meaning and waited_ms came. Absent: an older line
//   t, tms          when he asked (seconds, and the same moment in ms): his words known, for what was spoken
//   how             voice | barge (he talked over the answer) | tap | api | other (asked again by the app for him)
//   waited_ms       from his last word to t: the quiet that ended his request and, after it, the check that it is his
//                   voice and writing it down (ears/listener.py: waited, written). null: not spoken, or said over an answer
//   words           how many words he said (a count)
//   added           true: said while the turn before was still open, and handed over as an addition to it
//   queued          true: the session was not ready, it waited for it
//   muted           the voice was off: nothing below was heard, the times are when it would have been said
//   harness         which harness answered
//   compose_ms      how long the request waited for its notes (the memory search) before it was handed over
//   session_ms      handed to the session
//   first_word      the first word (mind/front.js) was said; first_word_early: its line was ready before he finished;
//                   first_word_ms: when; first_word_why: why not (pass, long, refused, busy, off, late: no line from it; late, answering, another, begun: not said)
//   sound_ms        the first sound of his voice after the request, whatever it said (null when muted). With waited_ms:
//                   the silence after his last word. Without v, the moment a line was handed to the voice, 0.3 s
//                   earlier at the median, and missing where the turn ended before that (one in seven, the quickest)
//   tool_ms, tool   the first tool call, and its name
//   speech_ms       the first sentence of the session's own that was said; speech_kind: narration (a tool call came
//                   after it) or answer
//   answer_ms       the first sentence said after the last tool call: the answer itself
//   tools, steps    tool calls, and steps of the model ('usage' events)
//   screen, screen_steps   15 Dec 2026: how many of the tool calls worked their screen (a press, a batch of steps, a
//                   click, typed text: app/features/abilities/pc), and how many steps those made in all (a batch is one call and
//                   up to six steps), counted from the tools' own clocks (state/logs/screen-steps.jsonl, numbers
//                   only). Absent: none. screen_steps null: the tools wrote nothing (refused, or an older tool)
//   tokens          the context of the last step, in tokens
//   lane_ms         a question he asked while a tool of this turn was at work was answered by the second lane
//                   (mind/lane.js, 15 Dec 2026): how long after that question, the last one if several; lane: how many
//                   were; lane_deferred: how many it left to the session (DEFER, late, off). Absent: none was asked
//   recalled, looked   30 Dec 2026: how many pages of the brain came along with the request, and how many tool calls looked
//                   something up in it (counts, never a page's name). Absent: none
//   end_ms          the turn was over
//   pilot           true: the screen pilot took it (mind/pilot.js, 15 Dec 2026); pilot_turns, pilot_steps: its answers and the
//                   steps it did; first_action_ms: the first one handed to the tool; handed_back: it passed the rest on to
//                   the session, whose times are on the same line. Absent: it did not
//   cut, cancelled  he talked over it; he said stop
//   lost            true: the session ended, or its end never came
// Offers J.timing = { file, open() }.
'use strict';
const fs = require('fs');

const ORIGIN_MS = 3000;          // a request follows what set it off (his words heard, a tap, a post) within this
const FRONT_MS = 6000;           // the first word belongs to the request made at most this long before it
const OPEN_MAX = 15 * 60e3;      // a turn whose end never came is written as lost after this
const SOUND_MS = 5000;           // a turn that is over waits this long for the sound of its answer
const BARGE_RX = /\bcut you off\b/;   // (mind/requests.js: the note in front of what he said over the answer)
const count = (t) => String(t || '').trim().split(/\s+/).filter(Boolean).length;
// a tool call that works their screen: the command names one of the pc ability's tools and one of its acting verbs
// (only the name of the tool and the verb are looked at; nothing of the command is kept)
const SCREEN_RX = /\b(?:elements\.py["']?\s+(?:press|do)|screen\.py["']?\s+(?:click|type|key|scroll|move)|typetext\.py["']?\s+(?:type|replace|key|back))\b/;
const isScreen = (ev) => !!(ev && ev.input && typeof ev.input.command === 'string' && SCREEN_RX.test(ev.input.command));
// a tool call that looks something up in the brain: its own tools, its command line, recall, or a page read
const LOOK_RX = /\brecall\.py\b|-m brain (?:search|map|read)\b/, PAGE_RX = /[\\/]wiki[\\/][^"'\n]*\.md\b/;
const isLook = (ev) => {
  const i = (ev && ev.input) || {}, cmd = typeof i.command === 'string' ? i.command : '';
  return /^mcp__brain__/.test(String((ev && ev.name) || '')) || LOOK_RX.test(cmd) || PAGE_RX.test(cmd) || PAGE_RX.test(String(i.file_path || ''));
};
// the steps the screen tools made between two moments, from their own log; null when it holds none of them
function screenSteps(file, from, to) {
  try {
    const size = fs.statSync(file).size, fd = fs.openSync(file, 'r'), len = Math.min(size, 65536), buf = Buffer.alloc(len);
    try { fs.readSync(fd, buf, 0, len, size - len); } finally { fs.closeSync(fd); }
    let n = 0, any = false;
    for (const l of buf.toString('utf8').split('\n')) {
      let o; try { o = JSON.parse(l); } catch { continue; }
      const at = o ? Math.round(o.t * 1000) : NaN;
      if (!(at >= from && at <= to)) continue;
      any = true; if (o.kind !== 'batch') n++;
    }
    return any ? n : null;
  } catch { return null; }
}

module.exports = function timing(J) {
  const FILE = J.P.data('logs', 'turns.jsonl'), STEPS = J.P.data('logs', 'screen-steps.jsonl');
  const safe = (fn) => (...a) => { try { fn(...a); } catch (e) { try { J.log(`timing: ${e && e.message ? e.message : e}`); } catch {} } };
  const on = (e, fn) => J.on(e, safe(fn));

  let heardAt = 0, usedAt = 0;   // when his words were last heard; the moment already taken by a request
  let waited = null;             // from his last word to heardAt
  let last = null;               // the request made last (being composed, waiting or open)
  let waiting = [];              // handed over to the app, not yet to the session
  let order = [];                // the session's open turns, oldest first: one of his, or null for one that is not
  let stray = false;             // the session is at work on something nobody asked for just now
  let unheard = null;            // the turn that is over and whose answer has not sounded yet

  function write(T, more = {}) {
    if (T.written) return;
    T.written = true;
    const now = T.endAt || Date.now(), rel = (x) => (x ? Math.max(0, x - T.t0) : null);
    const line = {
      v: 2, t: Math.round(T.t0 / 1000), tms: T.t0, how: T.how, waited_ms: T.waited, words: T.words, added: T.added || undefined, queued: T.queued || undefined, muted: T.muted, harness: T.harness,
      compose_ms: T.requestAt ? T.requestAt - T.composeAt : null, session_ms: rel(T.sessionAt),
      first_word: !!T.front, first_word_early: !!T.frontEarly, first_word_ms: T.front ? rel(T.front) : null, first_word_why: T.frontWhy || undefined,
      sound_ms: rel(T.soundAt), tool_ms: rel(T.toolAt), tool: T.tool || null,
      speech_ms: rel(T.speechAt), speech_kind: T.speechAt ? (T.tools > T.toolsAtSpeech ? 'narration' : 'answer') : null, answer_ms: rel(T.answerAt),
      tools: T.tools, steps: T.steps, tokens: T.tokens, end_ms: more.lost ? null : now - T.t0,
      screen: T.screen || undefined, screen_steps: T.screen ? screenSteps(STEPS, T.t0, now) : undefined,
      lane: T.lane || undefined, lane_ms: T.lane ? T.laneMs : undefined, lane_deferred: T.laneDeferred || undefined,
      recalled: T.recalled || undefined, looked: T.looked || undefined,
      cut: !!T.cut, cancelled: !!T.cancelled, ...(T.pilot || {}), ...more,
    };
    // (kept small the way the voice's record is, voice/speech.js: a few months of requests, the one before kept)
    try { if (fs.existsSync(FILE) && fs.statSync(FILE).size > 2e6) fs.renameSync(FILE, FILE.replace(/\.jsonl$/, '.old.jsonl')); } catch {}
    try { fs.appendFileSync(FILE, JSON.stringify(line) + '\n'); } catch (e) { J.log(`timing: not written (${e.message})`); }
    J.emit('turn:timed', line);
  }
  const drop = (T) => { waiting = waiting.filter((x) => x !== T); order = order.filter((x) => x !== T); if (last === T) last = null; };
  const close = (T, more) => { drop(T); write(T, more); };
  // (a short answer ends its turn before his voice has begun)
  function writeUnheard() { const T = unheard; unheard = null; if (T) { clearTimeout(T.timer); write(T); } }

  // His request, as it leaves mind/requests.js: null for one that is the app's own (a note in brackets that does not
  // end on his words: "[... said stop. Silently stop any background agent ...]").
  function begin(raw, now) {
    writeUnheard();
    raw = String(raw || '');
    const said = String(J.s.lastUserText || '').trim();
    const from = [['voice', heardAt], ['tap', J.s.viaTap || 0], ['api', J.s.viaApi || 0]].filter((x) => x[1] > usedAt && now - x[1] < ORIGIN_MS).sort((a, b) => b[1] - a[1])[0];
    if (!raw.trim()) return null;
    const wrapped = raw.startsWith('[');
    if (wrapped && !(from && said && raw.endsWith(`${said}]`))) return null;
    if (from) usedAt = from[1];
    const barge = wrapped && BARGE_RX.test(raw);
    return { t0: from ? from[1] : now, composeAt: now, requestAt: 0, how: barge ? 'barge' : from ? from[0] : 'other', waited: from && from[0] === 'voice' ? waited : null, words: count(wrapped ? said : raw), added: wrapped && !barge, raw,
      muted: !!(J.isMuted && J.isMuted()), harness: (J.harness && J.harness.id) || null,
      tools: 0, steps: 0, tokens: null, toolsAtSpeech: 0 };
  }
  // the turn the session is on now, when it is one of his
  const current = () => order[0] || null;

  on('heard', (_text, secs) => { heardAt = Date.now(); waited = Number.isFinite(secs) ? Math.round(secs * 1000) : null; });
  // The screen pilot's requests never reach the session, unless it hands one back: then the request that follows at
  // once is the same one, and its clock began when he asked.
  let piloted = null, handed = null;
  on('pilot:start', (m) => { if (piloted) write(piloted, { cancelled: true }); piloted = begin(m && m.text, Date.now()); if (piloted) piloted.pid = m.id; handed = null; });
  on('pilot:end', (m) => {
    const T = piloted;
    if (!T || T.pid !== m.id) return;                                 // (the end of one that another has taken the place of)
    piloted = null;
    T.pilot = { pilot: true, pilot_turns: m.turns, pilot_steps: m.steps, first_action_ms: m.first_action_ms === null ? null : Math.max(0, T.composeAt + m.first_action_ms - T.t0), handed_back: !!m.handed_back };
    if (m.handed_back) handed = T; else { if (m.how === 'stopped') T.cancelled = true; write(T); }
  });
  on('request:compose', (req) => {
    if (!req || req.quiet) return;
    const now = Date.now();
    // (the one before never left: it was dropped while its notes were gathered, when another came first)
    if (last && !last.requestAt) write(last, { lost: true });
    const T = begin(req.text, now);
    if (T && handed) { T.t0 = handed.t0; T.how = handed.how; T.waited = handed.waited; T.words = handed.words; T.pilot = handed.pilot; }
    handed = null; last = T;
    // he talked over the answer: whatever is still open was cut, whether or not its end is ever reported
    if (T && T.how === 'barge') for (const x of [...waiting, ...order]) if (x) x.cut = true;
  });
  on('request', (r) => {
    if (!r || r.quiet) return;
    const now = Date.now();
    let T = last && !last.requestAt && last.raw === String(r.raw === undefined ? r.text : r.raw) ? last : null;
    if (!T) { T = begin(r.raw === undefined ? r.text : r.raw, now); if (T) T.queued = !(J.sessionReady && J.sessionReady()); }   // (no notes were gathered: the session was not ready)
    if (!T) return;
    T.requestAt = now; last = T;
    // (the search also tells of pages the session was given a moment ago: then no note of them stands in front)
    if (T.recalled && !String(r.text || '').includes('[Memory: ')) T.recalled = 0;
    for (const x of [...waiting, ...order]) if (x && now - x.t0 > OPEN_MAX) close(x, { lost: true });
    waiting.push(T);
  });
  on('recalled', (pages) => { if (last && !last.requestAt) last.recalled = (last.recalled || 0) + new Set(pages).size; });
  on('front:said', (m) => {
    const T = last;
    if (!T || T.written || Date.now() - T.composeAt > FRONT_MS || T.front) return;
    if (m && m.said) { T.front = Date.now(); T.frontEarly = !!m.early; T.frontWhy = ''; } else T.frontWhy = String((m && m.why) || 'none').slice(0, 20);
  });
  // the second lane (mind/lane.js): counted on the turn that was open while he asked, never a line of its own
  on('lane:answered', (m) => { const T = current(); if (T) { T.lane = (T.lane || 0) + 1; T.laneMs = Number.isFinite(m && m.ms) ? Math.round(m.ms) : null; } });
  on('lane:deferred', () => { const T = current(); if (T) T.laneDeferred = (T.laneDeferred || 0) + 1; });
  on('speech:sound', () => {
    const T = unheard || current() || (last && !last.written ? last : null);
    if (T && !T.soundAt && !T.muted) T.soundAt = Date.now();
    writeUnheard();
  });
  on('reply', () => {
    const T = current();
    if (!T) return;
    const now = Date.now();
    if (!T.speechAt) { T.speechAt = now; T.toolsAtSpeech = T.tools; }
    if (!T.answerAt) T.answerAt = now;
  });
  on('harness', (ev) => {
    if (!ev || ev._late) return;                                     // (a line the app kept for a pause: no work of the session's)
    const now = Date.now();
    if (ev.k === 'user') {
      // which of his it is: by its words where the harness gives them back, else the oldest one waiting
      const text = ev.text === undefined ? null : String(ev.text);
      const T = waiting.find((x) => text === null || text.endsWith(x.raw)) || null;
      if (T) {
        waiting = waiting.filter((x) => x !== T);
        // (a turn that was stopped or cut and whose end is not reported once the next request is in: claude-code/stream.js)
        for (const x of order.slice()) if (x && (x.cut || x.cancelled)) close(x);
        T.sessionAt = now;
      }
      order.push(T); stray = false;
      return;
    }
    if (ev.k === 'end') {
      const T = order.shift();
      if (T && T.speechAt && !T.soundAt && !T.muted && !T.cut) {
        writeUnheard(); drop(T);
        T.endAt = Date.now(); T.timer = setTimeout(safe(writeUnheard), SOUND_MS);
        unheard = T;
      } else if (T) close(T);
      stray = false;
      return;
    }
    if (ev.k !== 'tool' && ev.k !== 'text' && ev.k !== 'usage') return;
    // (the first request of a session is not always confirmed: its work is its own, unless a turn nobody asked for is open)
    if (!order.length) { if (waiting.length && !stray) order.push(waiting.shift()); else { stray = true; return; } }
    const T = current();
    if (!T) return;
    if (ev.k === 'usage') { T.steps++; if (Number.isFinite(ev.tokens)) T.tokens = ev.tokens; return; }
    if (ev.k === 'tool') { T.tools++; if (isScreen(ev)) T.screen = (T.screen || 0) + 1; if (isLook(ev)) T.looked = (T.looked || 0) + 1; if (!T.toolAt) { T.toolAt = now; T.tool = String(ev.name || '').slice(0, 60); } T.answerAt = 0; }
  });
  on('addressed', (m) => { const T = current(); if (T && m && m.barge) T.cut = true; });
  on('barge:false', () => { const T = current(); if (T) T.cut = false; });   // (it was not him: a noise, another voice)
  on('cancelled', () => {
    writeUnheard();
    for (const x of [...waiting, ...order]) if (x) { x.cancelled = true; close(x); }
    if (last && !last.written && !last.requestAt) { last.cancelled = true; close(last); }
    order = []; stray = false;                                       // (whatever else the session was on was stopped with it)
  });
  on('session:lost', () => { for (const x of [...waiting, ...order]) if (x) close(x, { lost: true }); order = []; stray = false; });

  J.timing = { file: FILE, open: () => waiting.length + order.filter(Boolean).length };
};
Object.assign(module.exports, { isScreen, isLook, screenSteps });
