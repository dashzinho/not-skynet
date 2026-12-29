// A small session: one warm `claude -p` (stream-json) of a small model that can write a line and nothing else. The
// first word (mind/front.js), the second lane (mind/lane.js) and the screen pilot (mind/pilot.js) are each one of these.
//
// Why one module (15 Dec 2026): lane.js was written the day front.js was being changed, and copied its session class
// and its stripped environment; the two differed in three words. What makes such a session safe to give a page's
// text to is in the arguments and the environment, and two copies can be loosened one at a time. Now both get them
// from here (tests/cases/small_sessions_share_their_limits.py holds that).
//
// What every such session is, whoever uses it:
//   - no tool at all (--tools ''), no connector (--strict-mcp-config), no settings (--setting-sources ''), no record
//     of its own (--no-session-persistence)
//   - none of the app's keys in its environment (cleanEnv), whatever environment it is handed
//   - a folder that is nobody's (os.tmpdir()) unless it is given one
//   - a turn it could not make at all (its login run out, say) is never its answer: stream.js marks it (ev.err), and
//     here it resolves as nothing
//   - ended within half a minute of starting, or unable to answer, three times running: off, and off for restRetryMs
//   - its own conversation is kept short: started afresh after renewAfter requests
// What its user keeps: the prompt, the check of what it wrote, how long an answer may take, and what is done with it.
//
// What it uses is counted (15 Dec 2026: these sessions answer on every request and were on no meter at all). Its
// stream says what each step read and wrote, as the conversation's does (stream.js); here it is added up and handed
// to its user (h.meter(row)) as one row for a stretch of turns, at most one every ten minutes and whenever the
// session ends or is started afresh: { t, turns, calls, tokens, input, cache_read, cache_write, output, usd? }.
// Only numbers: never a word of what was asked or written.
'use strict';
const os = require('os');
const { StreamSession } = require('./stream');
const helper = require('../../../core/mind/helpermodel');     // (19 Dec 2026) a helper whose model is not Claude Code's: the same session, carried over HTTP

const UP_MS = 2000;              // "ready" once its process has stayed up this long (one that cannot run here ends within it)
const QUICK_MS = 30e3;           // gone sooner than this after starting counts as a failure to start
const FAILS = 3;
const LATES = 6;                 // nothing within its limit this many times running: what it runs on cannot keep up, and it rests
const METER_EVERY = 10 * 60e3;
const KEYS = /^(?:NOTSKYNET_KEY|NOTSKYNET_SIGN_PUB|NOTSKYNET_HUD|NOTSKYNET_SELF|NOTSKYNET_WORKER|ANTHROPIC_BASE_URL|ANTHROPIC_AUTH_TOKEN)$/;
const OF_A_SESSION = /^(?:CLAUDECODE|CLAUDE_CODE_(?:CHILD_SESSION|ENTRYPOINT|SSE_PORT|SESSION_ID|PARENT.*))$/;

// A copy of an environment without the app's keys and without what marks a process as a child of another session.
// (It has no tool to use them with; all the same, none of the app's keys are its to hold.)
function cleanEnv(env) {
  const e = { ...(env || process.env) };
  for (const k of Object.keys(e)) if (KEYS.test(k) || OF_A_SESSION.test(k)) delete e[k];
  return e;
}
// what it is started with: the same for every small session but for the model and the prompt
function sessionArgs(model, system) {
  return ['-p', '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose', '--include-partial-messages',
    '--model', model, '--tools', '', '--system-prompt', system, '--strict-mcp-config', '--no-session-persistence', '--setting-sources', ''];
}

class MiniSession {
  // h: { name, model, system, renewAfter, restRetryMs, log(msg), exe, cwd?, env?, spawn? }
  constructor(h) { this.h = h; this.name = h.name; this.model = h.model; this.s = null; this.ready = false; this.turns = 0; this.fails = 0; this.wait = null; this.off = false; this.retry = null; this.slow = 0; this.use = null; this.turn = null; this.usdSeen = 0; }
  // what this turn's steps used so far -> the row that is being added up; then the row to its user when it is due
  _used(ev) {
    if (ev.k === 'usage') {
      const t = this.turn = this.turn || { calls: 0, tokens: 0, input: 0, cache_read: 0, cache_write: 0, output: 0, wrote: 0, usd: null };
      t.calls++; t.tokens += ev.tokens || 0;
      for (const k of ['input', 'cache_read', 'cache_write', 'output']) t[k] += ev[k] || 0;
    } else if (ev.k === 'cost') {
      const t = this.turn = this.turn || { calls: 0, tokens: 0, input: 0, cache_read: 0, cache_write: 0, output: 0, wrote: 0, usd: null };
      if (Number.isFinite(ev.output)) t.wrote = ev.output;
      // (the session's running total at list price: this turn's share of it, as engine/run/meter.js takes it)
      if (Number.isFinite(ev.usd)) { t.usd = (t.usd || 0) + (ev.total ? (ev.usd >= this.usdSeen ? ev.usd - this.usdSeen : ev.usd) : ev.usd); if (ev.total) this.usdSeen = ev.usd; }
    } else if (ev.k === 'end' && this.turn) {
      const t = this.turn; this.turn = null;
      if (!t.calls && t.usd === null) return;
      const u = this.use = this.use || { t: Math.round(Date.now() / 1000), since: Date.now(), turns: 0, calls: 0, tokens: 0, input: 0, cache_read: 0, cache_write: 0, output: 0, usd: null };
      u.turns++; u.calls += t.calls; u.tokens += t.tokens; u.input += t.input; u.cache_read += t.cache_read; u.cache_write += t.cache_write; u.output += Math.max(t.output, t.wrote);
      if (t.usd !== null) u.usd = (u.usd || 0) + t.usd;
    }
  }
  _meter(now) {
    const u = this.use;
    if (!u || (!now && Date.now() - u.since < METER_EVERY)) return;
    this.use = null;
    if (typeof this.h.meter !== 'function') return;
    const row = { t: u.t, turns: u.turns, calls: u.calls, tokens: u.tokens, input: u.input, cache_read: u.cache_read, cache_write: u.cache_write, output: u.output };
    if (u.usd !== null) row.usd = Math.round(u.usd * 1e4) / 1e4;
    try { this.h.meter(row); } catch {}
  }
  args() { return sessionArgs(this.model, this.h.system); }
  start() {
    // (19 Dec 2026: "openai:...", "openrouter:...", "local:...", "server:..." as its model is asked over HTTP and needs no
    // Claude Code at all: mind/helpermodel.js. What cannot be used is said once, and the session stays off.)
    // (and a harness that is not Claude Code hands over a session of its own making, h.make: mind/helpermodel.js fill)
    const to = !this.h.make && helper.remote(this.model) ? helper.resolve(this.model) : null;
    if (to && to.error) { if (!this.told) { this.told = true; this.h.log(`${this.name}: ${to.error}; off`); } return; }
    if (this.off || this.s || (!to && !this.h.exe && !this.h.make)) return;
    const startedAt = Date.now();
    const mk = this.h.make ? (o) => this.h.make({ system: this.h.system, request: this.h.request, ...o }) : (o) => new (to ? helper.HttpStream : StreamSession)(o);
    const s = mk({ ...(this.h.make ? {} : to ? { to, key: helper.key(to.kind, require('../../../core/engine/settings/paths').CONFIG, this.h.env), system: this.h.system, request: this.h.request }
      : { exe: this.h.exe, args: this.args(), env: cleanEnv(this.h.env), cwd: this.h.cwd || os.tmpdir(), spawn: this.h.spawn }), deltas: !!this.h.deltas, log: (m) => this.h.log(`${this.name}: ${m}`),
      onEvent: (ev) => this._event(ev),
      onExit: (code) => {
        if (this.s !== s) return;
        this.s = null; this.ready = false; this._settle('', 'gone'); this.turn = null; this._meter(true);
        // gone within half a minute of starting, three times running: it cannot work here (no login, an old program)
        this.fails = Date.now() - startedAt < QUICK_MS ? this.fails + 1 : 0;
        if (this.fails >= FAILS) { this._rest('it keeps ending as it starts'); return; }
        this.h.log(`${this.name}: its session ended (${code}); started again shortly`);
        this.retry = setTimeout(() => this.start(), 5000 * (this.fails + 1)); if (this.retry.unref) this.retry.unref();
      } });
    this.s = s; this.turns = 0; this.usdSeen = 0; this.turn = null; s.start();
    // up: its process is still there after a moment (no request is sent to find out: that would be a model call per start)
    clearTimeout(this.upTimer);
    this.upTimer = setTimeout(() => { if (this.s === s && s.alive()) { this.ready = true; this._up(); } }, UP_MS);
    if (this.upTimer.unref) this.upTimer.unref();
  }
  stop() { clearTimeout(this.retry); clearTimeout(this.upTimer); const s = this.s; this.s = null; this.ready = false; this._settle('', 'gone'); if (s) s.stop(); this.turn = null; this._meter(true); }
  // its process has stayed up; and the rest after too many failures is over (its user may start it again at once)
  _up() { this.h.log(`${this.name}: ready (${this.model})`); }
  _rested() {}
  // off for now, and tried again in about an hour
  _rest(why) {
    this.stop(); this.off = true;
    this.h.log(`${this.name}: ${why}; off, and tried again in about an hour`);
    this.retry = setTimeout(() => { this.off = false; this._rested(); }, this.h.restRetryMs); if (this.retry.unref) this.retry.unref();
  }
  _event(ev) {
    if (ev.k === 'usage' || ev.k === 'cost' || ev.k === 'end') this._used(ev);
    if (ev.k === 'text' && ev.final && this.wait) {
      // (a turn it could not make at all, its login run out say, is no answer: stream.js marks it. Never said.)
      if (ev.err) { this.h.log(`${this.name}: could not answer (${ev.err})`); this.fails++; if (this.fails >= FAILS) this._rest('it could not answer three times running'); this._settle('', 'error'); return; }
      this.fails = 0; this.lates = 0; this._settle(ev.text, '');
    }
    if (ev.k === 'end') {
      this._settle('', 'empty');
      if (this.turns >= this.h.renewAfter && this.s) { const s = this.s; this.s = null; s.stop(); this._meter(true); this.start(); }
      else this._meter(false);
    }
  }
  _settle(text, why) { const w = this.wait; if (!w) return; this.wait = null; clearTimeout(w.timer); w.done({ text: String(text || ''), why }); }
  // What it wrote for this, as { text, why }: text '' with why off (not running), busy (still at the one before),
  // late (nothing within ms), gone (it ended), error (a turn it could not make) or empty. What comes after the limit
  // is nobody's: dropped (this.wait is gone), and while it is still writing it the next is not asked.
  asked(payload, ms) {
    return new Promise((resolve) => {
      if (this.off || !this.s || !this.s.alive()) { resolve({ text: '', why: 'off' }); return; }
      if (this.wait || this.s.busy) { resolve({ text: '', why: 'busy' }); return; }
      const w = { done: resolve };
      w.timer = setTimeout(() => {
        if (this.wait !== w) return;
        this.wait = null; this.slow++; resolve({ text: '', why: 'late' });
        // (19 Dec 2026: a helper on a model too slow for it asked on every request and was never once in time)
        this.lates = (this.lates || 0) + 1;
        if (this.lates >= LATES) { this.lates = 0; this._rest('its answers keep coming too late'); }
      }, ms);
      if (w.timer.unref) w.timer.unref();
      this.wait = w; this.turns++;
      if (!this.s.send(payload)) this._settle('', 'gone');
    });
  }
  // The same, as the words alone: what it wrote, or null (late, busy, not running, failed, nothing).
  ask(payload, ms) { return this.asked(payload, ms).then((r) => r.text || null); }
}

module.exports = { MiniSession, cleanEnv, sessionArgs, LATES };
