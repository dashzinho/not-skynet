// Claude Code as a streaming session: the same program and the same session as the terminal one (index.js), but
// talked to in JSON lines (claude -p --input-format stream-json --output-format stream-json), so Assistant gets every
// word as it is written instead of reading a finished message off the session log. What that buys:
//   - he starts speaking the first sentence while the rest of the answer is still being written
//   - a request is handed over as it is (no typing into a terminal, no waiting for a prompt to be drawn)
//   - "stop" is a message the session answers at once, not an Escape key
// Chosen with "stream": true in this harness's options (settings.json -> "claude-code"); the terminal session stays
// the default until this one has proved itself in daily use. Trialled 23 Nov 2026: hooks, skills (the plugin),
// connectors and the Chrome tools (--chrome) all work in this mode.
//
// StreamMapper turns the session's messages into the harness events the app knows (features/models/README.md), plus these:
//   { k: 'text', text, final: false, partial: true, id }   the text of a block so far, each time a sentence may be done
//   { k: 'writing', id }                                    a block of text has its first letter: words are on their way
//   { k: 'calling', name }                                  a tool call has begun to be written; 'tool' follows with its input
'use strict';
const { spawn, execFile } = require('child_process');
const { randomUUID } = require('crypto');

const usageTokens = (u) => (u ? (u.input_tokens || 0) + (u.cache_read_input_tokens || 0) + (u.cache_creation_input_tokens || 0) : 0);
// The same step in its parts (15 Dec 2026: the meter knew one number, and what was read from the cache at a tenth of
// the price could not be told from what was written into it at more than the full price, nor either from what he
// wrote). usageTokens stays what it was, the size of what the step read: the brain keeps the session small by it.
const usageParts = (u) => (u ? { input: u.input_tokens || 0, cache_read: u.cache_read_input_tokens || 0, cache_write: u.cache_creation_input_tokens || 0, output: u.output_tokens || 0 } : null);

// What Claude Code says about the account's usage limit between the messages of a turn (type "rate_limit_event").
// 15 Dec 2026: it was dropped here, and the app learnt of a limit only from the turn that failed at it. Its exact
// shape is NOT known to this code and nothing here is sure of it: an object is looked at, a field is read only if it
// is there and of the kind expected (a status that is a word; a reset time as seconds, milliseconds or a date, in
// the future and within eight days), and anything else changes nothing. -> { k: 'ratelimit', status, said, until, keys }
//   status  'out' | 'near' | 'ok' | '' (not understood)      said   the status word as written, letters only
//   until   ms, or null                                      keys   the NAMES of its fields, for the log: never a value
const RATE_FAR = 8 * 86400e3;
function rateEvent(m, now = Date.now()) {
  if (!m || typeof m !== 'object' || Array.isArray(m) || m.type !== 'rate_limit_event') return null;
  const names = (o) => Object.keys(o).filter((k) => /^[\w.-]{1,40}$/.test(k)).sort().slice(0, 24).join(',');
  const inner = ['rate_limit_info', 'rate_limit', 'info', 'data'].find((k) => m[k] && typeof m[k] === 'object' && !Array.isArray(m[k]));
  const o = inner ? m[inner] : m;
  const said = (typeof o.status === 'string' ? o.status : '').toLowerCase().replace(/[^a-z_ -]/g, '').slice(0, 24);
  const status = /reject|exceed|block|denied|limited/.test(said) ? 'out' : /warn|near|approach/.test(said) ? 'near' : /^(?:allowed|ok|active|normal)$/.test(said) ? 'ok' : '';
  let until = null;
  for (const k of ['resetsAt', 'resets_at', 'resetAt', 'reset_at', 'reset']) {
    const v = o[k]; let t = NaN;
    const num = (n) => (n < 1e11 ? n * 1000 : n);                      // (seconds or milliseconds: told apart by size)
    if (typeof v === 'number' && Number.isFinite(v) && v > 0) t = num(v);
    else if (typeof v === 'string' && v.length < 40) t = /^\d+(?:\.\d+)?$/.test(v.trim()) ? num(Number(v)) : Date.parse(v);
    if (Number.isFinite(t) && t > now && t - now < RATE_FAR) { until = Math.round(t); break; }
  }
  return { k: 'ratelimit', status, said, until, keys: names(m) + (inner ? `; ${inner}: ${names(o)}` : '') };
}

// A turn the session could not make at all (11 Dec 2026: its login had run out, and "Failed to authenticate... run
// claude auth login" was said as his answer and kept in memory as his own words). Claude Code marks such a message
// itself (the `error` field of an assistant message); it is told apart by that mark, never by its words: an answer
// that explains how to log in is an answer.
//   auth     the login ran out or is not allowed        billing  the account cannot be charged
//   limit    the usage limit                            busy     overloaded
//   server   the service failed                         request  it refused the request as sent
const FAILS = { authentication_failed: 'auth', oauth_org_not_allowed: 'auth', account_on_hold: 'auth', verification_required: 'auth', cloud_credential_error: 'auth',
  billing_error: 'billing', rate_limit: 'limit', overloaded: 'busy', server_error: 'server', invalid_request: 'request', model_not_found: 'request' };
function failKind(m) {
  if (!m || m.type !== 'assistant') return '';
  if (m.error === 'max_output_tokens') return '';                    // (an answer that ran out of room is still an answer)
  if (m.error) return FAILS[m.error] || 'unknown';
  return m.isApiErrorMessage ? 'unknown' : '';
}
const textOf = (m) => ((m.message && Array.isArray(m.message.content) ? m.message.content : []).filter((c) => c && c.type === 'text').map((c) => c.text || '').join(' ').trim());

// a sentence ended (as voice/phrasing.js splits them: . ! ? and a closing quote or bracket, then a space) and the next
// one has its first letter or digit
const NEXT = /[.!?]["')\]]?\s+[^\s\p{L}\p{N}]*[\p{L}\p{N}]/gu;

class StreamMapper {
  // deltas: every piece of text as it comes ({ k: 'delta', text }), for a user that acts on lines and not on sentences
  // (mind/pilot.js, 15 Dec 2026: "press #3" has no full stop, and a short line was held until the next one ended)
  constructor(o = {}) { this.deltas = !!o.deltas; this.tasks = new Map(); this.reset(); }
  reset() { this.msg = null; this.blocks = new Map(); this.pending = null; this.sawText = false; this.sawFinal = false; this.toolIds = new Set(); this.failed = null; this.metered = new Set(); this.outs = new Map(); }
  // one parsed line from the session -> [events]
  feed(m) {
    if (!m || typeof m !== 'object') return [];
    if (m.type === 'rate_limit_event') { const r = rateEvent(m); return r ? [r] : []; }      // (the account's, whoever's step it came with)
    // a command that went on in the background, and its end (mind/helpers.js)
    if (m.type === 'system' && /^task_/.test(m.subtype || '') && m.task_id) {
      const p = m.patch || m, t = this.tasks.get(m.task_id) || {};
      if (m.subtype === 'task_started') { if (m.task_type !== 'local_bash') return []; t.what = String(m.description || ''); this.tasks.set(m.task_id, t); }
      if (!this.tasks.has(m.task_id)) return [];
      if (p.is_backgrounded && !t.behind) { t.behind = true; return [{ k: 'task', id: m.task_id, what: t.what, state: 'working' }]; }
      if (!p.status || p.status === 'running' || p.status === 'pending') return [];
      this.tasks.delete(m.task_id);
      return t.behind ? [{ k: 'task', id: m.task_id, what: t.what, state: p.status === 'completed' ? 'done' : 'stopped' }] : [];
    }
    if (m.parent_tool_use_id) return [];                              // a helper's own words (a subagent): not his
    const out = [];
    if (m.type === 'stream_event' && m.event) {
      const e = m.event;
      if (e.type === 'message_start') { this.msg = (e.message && e.message.id) || `m${Date.now()}`; this.blocks = new Map(); }
      else if (e.type === 'content_block_start') {
        const cb = e.content_block || {};
        this.blocks.set(e.index, { type: cb.type, text: '', at: 0 });
        if (cb.type === 'tool_use' && cb.name) out.push({ k: 'calling', name: cb.name });
      }
      else if (e.type === 'content_block_delta' && e.delta && e.delta.type === 'text_delta') {
        const b = this.blocks.get(e.index);
        if (b && b.type === 'text') {
          b.text += e.delta.text || '';
          // (26 Dec 2026: the text is handed over when a sentence of it may have ended, below; for as long as the
          // first one took to write nobody knew that words were coming, and "Still at it." was said on top of the
          // answer: mind/requests.js. Once for a block, at its first letter.)
          if (!b.begun && /\S/.test(b.text)) { b.begun = true; out.push({ k: 'writing', id: `${this.msg}:${e.index}` }); }
          if (this.deltas && e.delta.text) out.push({ k: 'delta', text: e.delta.text });
          // only when a sentence may just have ended (the app decides what is complete)
          const ended = /[.!?…:\n]/.test(e.delta.text || '') && b.text.length - b.at >= 8;
          let hand = ended;
          // ...or when one has just BEGUN after one that ended (14 Dec 2026). The app holds back the last sentence of
          // what it is given, which may still be growing (replies.js, streamPart), so the first sentence was said
          // only when the second ENDED: with "One." then " Two is next." it waited for that last full stop. Handed
          // over at " Tw", the first is said while the second is written. The same sentences as before, sooner: the
          // split is the app's (voice/phrasing.js, the pattern below is its own with a first letter or digit after
          // it), so "3.5" and "e.g." are seen exactly as they were. Once per sentence begun.
          NEXT.lastIndex = b.next || 0;
          while (NEXT.test(b.text)) { b.next = NEXT.lastIndex; hand = true; }
          if (ended) b.at = b.text.length;                         // (that rule keeps its own count: it hands over no less than it did)
          if (hand) { b.given = b.text.length; out.push({ k: 'text', text: b.text, final: false, partial: true, id: `${this.msg}:${e.index}` }); }
        }
      } else if (e.type === 'content_block_stop') {
        const b = this.blocks.get(e.index);
        // (a second text block in one message: the first is narration, said and shown before it)
        if (b && b.type === 'text' && b.text.trim()) {
          const id = `${this.msg}:${e.index}`;
          // The block is over and some of it was never handed over: once more, whole, and marked as such (14 Dec
          // 2026). Its end as an answer follows at once and covers it (the message's stop reason, below). Its end as
          // narration before a tool call comes only when the call has been written out, some hundreds of ms later:
          // `whole` says that nothing of this text is still growing, for whoever reads the partial text.
          // (after the block before it has gone as narration: never ahead of it)
          // (15 Dec 2026: also when its last piece was handed over already, which is every block that ends on its
          // full stop: "Let me look at the disk." got no mark, and the app held it as "still growing" until the
          // call was written out. The text is the same as that last piece; the mark is what is new. The app counts
          // the sentences it has said of a block, mind/replies.js streamPart, so nothing is said a second time.)
          const rest = [{ k: 'text', text: b.text, final: false, partial: true, whole: true, id }];
          b.given = b.text.length;
          if (this.pending && this.pending.text.trim() === b.text.trim()) this.pending.id = id;      // the same block, already handed over whole
          else { out.push(...this.flush(false)); this.pending = { text: b.text, id }; }
          out.push(...rest);
        }
      } else if (e.type === 'message_delta') {
        const stop = e.delta && e.delta.stop_reason;
        // (what the step wrote, as its end says it: the message itself is printed with the count of its first moment)
        const wrote = e.usage && e.usage.output_tokens;
        if (this.msg && Number.isFinite(wrote) && wrote > (this.outs.get(this.msg) || 0)) this.outs.set(this.msg, wrote);
        if (stop) out.push(...this.flush(stop === 'end_turn'));
      }
      return out;
    }
    if (m.type === 'assistant' && m.message && Array.isArray(m.message.content)) {
      const fk = failKind(m);
      if (fk) {                                                        // kept aside: said as a failure when the turn ends, if nothing follows
        const t = textOf(m);
        if (this.pending && this.pending.text.trim() === t) this.pending = null;
        this.failed = { kind: fk, text: t };
        return out;
      }
      this.failed = null;                                              // (it went on after all: a retry of its own worked)
      // One step of the model comes as one message per piece of its answer (its words, each tool call), every time
      // with the whole step's usage: counted once per step, as a side run's is (index.js, sideResult). Measured
      // 14 Dec 2026 over the week before: the calls and tokens of a turn were overstated about 1.35 times.
      const u = usageTokens(m.message.usage), mid = m.message.id;
      if (u && !(mid && this.metered.has(mid))) { if (mid) this.metered.add(mid); out.push({ k: 'usage', tokens: u, ...usageParts(m.message.usage) }); }
      const wrote = (m.message.usage || {}).output_tokens, okey = mid || `n${this.outs.size}`;
      if (Number.isFinite(wrote) && wrote > (this.outs.get(okey) || 0)) this.outs.set(okey, wrote);
      m.message.content.forEach((c, i) => {
        if (!c) return;
        if (c.type === 'text' && c.text && c.text.trim()) {
          if (this.pending && this.pending.text.trim() === c.text.trim()) return;      // the block the stream already gave
          out.push(...this.flush(false));
          this.pending = { text: c.text, id: `${m.message.id}:t${i}` };              // (no partial stream: the whole block)
        }
        else if (c.type === 'tool_use' && !this.toolIds.has(c.id)) {
          this.toolIds.add(c.id);
          out.push(...this.flush(false));                               // what he wrote before the tool call is narration
          out.push({ k: 'tool', name: c.name || '', input: c.input || {}, id: c.id || `${m.message.id}:${i}` });
        }
      });
      return out;
    }
    if (m.type === 'result') {
      // stopped by him ("stop", or he cut in): what was half written is not an answer, and is not said
      if (m.subtype === 'error_during_execution') this.pending = null;
      if (this.failed) {
        const f = this.failed; this.failed = null; this.pending = null;
        out.push(...this.flush(false));
        out.push({ k: 'text', text: `API Error: ${String(f.text || m.result || 'the request failed').slice(0, 300)}`, final: true, err: f.kind, id: `err${Date.now()}` });
        this.sawFinal = true;
      }
      out.push(...this.flush(true));
      if (m.is_error && m.subtype !== 'error_during_execution' && !this.sawFinal) out.push({ k: 'text', text: `API Error: ${String(m.result || m.subtype || 'the request failed').slice(0, 300)}`, final: true, err: 'unknown', id: `err${Date.now()}` });
      // (the session's running total at list price: engine/run/meter.js takes the turn's share of it)
      // (...and what the turn wrote, each step by the larger of its two counts: `output`, when any is known)
      let wrote = 0; for (const v of this.outs.values()) wrote += v;
      if (Number.isFinite(m.total_cost_usd)) out.push({ k: 'cost', usd: m.total_cost_usd, total: true, ...(this.outs.size ? { output: wrote } : {}) });
      else if (this.outs.size) out.push({ k: 'cost', output: wrote });
      out.push({ k: 'end' });
      this.sawText = false; this.sawFinal = false; this.toolIds = new Set(); this.failed = null; this.metered = new Set(); this.outs = new Map();
      return out;
    }
    return out;
  }
  flush(final) {
    if (!this.pending) return [];
    const p = this.pending; this.pending = null; this.sawText = true; if (final) this.sawFinal = true;
    return [{ k: 'text', text: p.text, final: !!final, id: p.id }];
  }
}

class StreamSession {
  // h: { exe, args, env, cwd, log(msg), onEvent(ev), onExit(code), onOut(text), spawn? }
  constructor(h) { this.h = h; this.p = null; this.map = new StreamMapper({ deltas: h.deltas }); this.n = 0; this.sid = null; this.busy = false; this.interrupted = 0; this.errLines = 0; this.errAt = 0;
    // Words handed over while a turn runs are queued, and read between two steps of it or in a turn of their own. The session
    // echoes what it reads, with the id it was sent with (only one started with the flag: the small helpers are not).
    // Told only once an echo with an id was seen: a turn is never kept open for one that does not come.
    // stopped: a stop came while words of theirs were still unread: they are read all the same, and that turn is ended as it
    // begins (dropping), with no word of it told.
    this.replays = (h.args || []).includes('--replay-user-messages'); this.echoes = false; this.lastId = ''; this.unread = false; this.stopped = false; this.dropping = false; }
  start() {
    const p = (this.h.spawn || spawn)(this.h.exe, this.h.args, { windowsHide: true, env: this.h.env, cwd: this.h.cwd });
    this.p = p; let buf = '';
    if (p.stdout.setEncoding) p.stdout.setEncoding('utf8');       // a character split across two chunks stays whole
    p.stdout.on('data', (d) => {
      if (this.p !== p) return;                                   // stopped: what the old process still says is nobody's
      this.lastAt = Date.now();                                   // (it is alive and writing: engine/plugs/harness.js, a session that hung)
      buf += d; let i;
      if (buf.length > 20e6 && buf.indexOf('\n') < 0) { buf = ''; this.h.log('session: an endless line was dropped'); return; }
      while ((i = buf.indexOf('\n')) >= 0) {
        const l = buf.slice(0, i); buf = buf.slice(i + 1);
        if (!l.trim()) continue;
        let m; try { m = JSON.parse(l); } catch { continue; }
        if (m && typeof m === 'object') { try { this._msg(m); } catch (e) { this.h.log(`session message: ${e.message}`); } }
      }
    });
    p.stderr.on('data', (d) => {                                  // at most twenty lines a minute: a flood is not a log
      const s = String(d).trim(), now = Date.now();
      if (now - this.errAt > 60e3) { this.errAt = now; this.errLines = 0; }
      if (s && ++this.errLines <= 20) this.h.log(`session stderr ${s.slice(0, 300)}`);
    });
    p.on('exit', (code) => { if (this.p !== p) return; this.p = null; this.h.onExit(code); });
    p.on('error', (e) => { this.h.log(`session could not start: ${e.message}`); if (this.p === p) { this.p = null; this.h.onExit(-1); } });
  }
  _msg(m) {
    if (m.type === 'system' && m.subtype === 'init' && m.session_id && m.session_id !== this.sid) { this.sid = m.session_id; this.h.log(`stream session ${this.sid}`); }
    // our own words, echoed as the session reads them: told only of those that were queued behind a running turn
    if (m.type === 'user' && m.isReplay) {
      if (m.uuid) this.echoes = true;
      if (!this.unread || m.uuid !== this.lastId) return;
      this.unread = false; this.busy = true;
      if (!this.stopped) this.h.onEvent({ k: 'read' });
      else if (!this.interrupted) { this.dropping = true; this.interrupt(); }      // (else read in the very turn that is being stopped)
      this.stopped = false;
      return;
    }
    if (this.dropping) {
      if (m.type === 'result') { this.dropping = this.sentSince = false; this.interrupted = 0; this.busy = this.unread; this.map.reset(); }
      return;
    }
    // a turn the session begins by itself (a helper's report): nothing was sent, and nobody announces it
    if (!this.busy && this.echoes && m.type === 'stream_event' && !m.parent_tool_use_id && m.event && m.event.type === 'message_start') { this.busy = true; this.h.onEvent({ k: 'turn' }); }
    // the end of a turn he stopped, arriving after the next request was already sent: it ends nothing, and takes
    // nothing of the new answer with it (what it had half written was said at the start of that one)
    if (m.type === 'result' && m.subtype === 'error_during_execution' && this.interrupted > 0) {
      this.interrupted--;
      if (this.sentSince) { this.sentSince = false; this.map.pending = null; this.map.failed = null; this.map.sawFinal = false; return; }
    }
    for (const ev of this.map.feed(m)) {
      if (ev.k === 'end') { this.busy = this.unread; if (this.unread && !this.stopped) ev.more = true; if (this.stopped) this.interrupted = 0; }      // (queued words not read by now get a turn of their own, right after)
      if (this.h.onOut && ev.k === 'text' && !ev.partial) this.h.onOut(`${ev.text.trim()}\r\n\r\n`);
      if (this.h.onOut && ev.k === 'tool') this.h.onOut(`\x1b[2m  ${ev.name}\x1b[0m\r\n`);
      this.h.onEvent(ev);
    }
  }
  alive() { return !!this.p; }
  // words: what the person said themselves (mind/requests.js). The panel shows that and nothing else of the request: a note of the app's
  // may hold a mail, their calendar or what somebody else said, before, in or behind its brackets.
  // what: the request, or { text, images: [{ type: 'image/jpeg', data: base64 }] } (the screen pilot's look at a window)
  send(what, words) {
    const text = what && typeof what === 'object' ? what.text : what, images = (what && what.images) || [];
    const content = images.length ? [...images.map((i) => ({ type: 'image', source: { type: 'base64', media_type: i.type, data: i.data } })), { type: 'text', text: String(text) }] : String(text);
    if (!this.p) return false;
    if (this.p.stdin.destroyed || this.p.stdin.writable === false) { this.h.log('session write failed: its input is closed'); return false; }
    const queued = this.echoes && this.busy, id = randomUUID();
    try { this.p.stdin.write(JSON.stringify({ type: 'user', ...(this.replays ? { uuid: id } : {}), message: { role: 'user', content } }) + '\n'); } catch (e) { this.h.log(`session write failed: ${e.message}`); return false; }
    this.busy = true; this.lastId = id; this.unread = queued; this.stopped = false; if (this.interrupted > 0) this.sentSince = true;
    if (this.h.onOut) this.h.onOut(`\x1b[36m> ${words ? String(words).slice(0, 2000) : '(a note of the app)'}\x1b[0m\r\n`);
    this.h.onEvent({ k: 'user', text: String(text), ...(queued ? { queued: true } : {}) });     // (only once it is really handed over)
    return true;
  }
  // stop: they said stop, so what they had said before it and is still unread is not answered either (a cut-in ends the answer only)
  interrupt(stop) {
    if (!this.p) return;
    if (stop && this.unread) this.stopped = true;
    if (this.busy) { this.interrupted++; this.sentSince = false; }
    try { this.p.stdin.write(JSON.stringify({ type: 'control_request', request_id: `int-${++this.n}`, request: { subtype: 'interrupt' } }) + '\n'); } catch {}
  }
  stop() {
    const p = this.p; this.p = null;
    if (!p) return;
    try { p.stdin.end(); } catch {}
    if (p.pid) execFile('taskkill', ['/F', '/T', '/PID', String(p.pid)], () => {});
  }
}

// the arguments that make Claude Code a streaming session (the rest are the terminal session's own)
const STREAM_ARGS = ['-p', '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose', '--include-partial-messages', '--replay-user-messages', '--chrome'];

module.exports = { StreamMapper, StreamSession, STREAM_ARGS, usageTokens, usageParts, failKind, textOf };
