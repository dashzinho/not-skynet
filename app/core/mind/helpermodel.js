// A small helper's model that is not Claude Code's: any program or service that speaks the OpenAI chat protocol.
//
// The first word (mind/front.js), the second lane (mind/lane.js) and the screen pilot (mind/pilot.js) are each a
// small session (features/models/claude-code/minisession.js). Until 19 Dec 2026 that session could only be a `claude -p`: someone
// who thinks with another harness, or has no Claude login, had none of the three. The session's own rules (one
// request at a time, a limit on how long, off after three failures, started afresh after so many turns) stay where
// they are; what changes is only what carries a request there and the words back. That is this file: the same
// handful of members the Claude stream has (claude-code/stream.js StreamSession), over HTTP.
//
// How a person names such a model, in "frontModel", "laneModel", "pilotModel" or "pilotEyes" (the same spelling as
// the hearing and voice engines, engine/plugs/engines.py):
//   "openai:MODEL"                     OpenAI
//   "openrouter:VENDOR/MODEL"          OpenRouter
//   "local:MODEL"                      a model Ollama holds on this PC (the first word and the lane; the pilot has
//                                      its own way with "local", mind/localplanner.js)
//   "server:ADDRESS#MODEL"             anything else that speaks the protocol
// Its key is the person's: NOTSKYNET_HELPERS_KEY, else "helpers" in config/keys.json, else the service's own name
// there ("openai", "openrouter"). Never logged. Plain http only on this PC or the home network.
//
// What such a session is, as the Claude one is: it has no tool (none is offered in the request), it is handed none
// of the app's keys, and it keeps a conversation only until it is started afresh.
'use strict';
const fs = require('fs');
const path = require('path');
const http = require('http');
const https = require('https');
const net = require('net');

const NAME = /^[A-Za-z0-9][A-Za-z0-9._\-/:]{0,79}$/;
// the services a helper can be asked through: those in the one table (engine/plugs/catalogue.json) that chat
const CAT = require('../engine/plugs/catalogue');
const KNOWN = Object.fromEntries(CAT.kinds('chat').filter((k) => CAT.providers[k].base).map((k) => [k, CAT.providers[k].base]));
const MAX_OUT = 600;                 // tokens a helper may write: a line or a short plan, never an essay
const KEEP = 24;                     // messages of its own conversation it is sent again

function local(host) {
  const h = String(host || '').replace(/^\[|\]$/g, '').toLowerCase();
  if (h === 'localhost' || h.endsWith('.local') || h.endsWith('.localhost')) return true;
  if (net.isIPv4(h)) { const p = h.split('.').map(Number); return p[0] === 127 || p[0] === 10 || (p[0] === 192 && p[1] === 168) || (p[0] === 172 && p[1] >= 16 && p[1] <= 31) || (p[0] === 169 && p[1] === 254); }
  if (net.isIPv6(h)) return h === '::1' || /^f[cd]/.test(h) || /^fe80:/.test(h);
  return false;
}

// Is this model setting one of these (and not a Claude model's name)?
function remote(value) { return CAT.remote(String(value || '').trim(), 'chat'); }

// { kind, base, model, host, local } of a remote model setting, or { error } in words.
function resolve(value) {
  const v = String(value || '').trim(), i = v.indexOf(':'), kind = v.slice(0, i).toLowerCase(), rest = v.slice(i + 1).trim();
  let base = KNOWN[kind], model = rest;
  if (kind === 'server') {
    const cut = rest.indexOf('#'); base = (cut < 0 ? rest : rest.slice(0, cut)).trim(); model = cut < 0 ? '' : rest.slice(cut + 1).trim();
    let u; try { u = new URL(base); } catch { return { error: 'a server model needs an address: server:http://127.0.0.1:8000#model' }; }
    if (!/^https?:$/.test(u.protocol) || !u.hostname || u.username || u.password) return { error: 'a server model needs an address: server:http://127.0.0.1:8000#model' };
    const p = u.pathname.replace(/\/+$/, '');
    base = `${u.protocol}//${u.host}${/\/v1$/.test(p) ? p : p + '/v1'}`;
  } else if (!base) return { error: `"${kind}" is not a kind of helper model (${CAT.kinds('chat').join(', ')})` };
  if (!model || !NAME.test(model)) return { error: 'the model name is missing or is not a name' };
  const u = new URL(base);
  if (u.protocol === 'http:' && !local(u.hostname)) return { error: `${u.hostname} is not on this PC or your network: its address must begin with https` };
  return { kind, base, model, host: u.hostname, local: local(u.hostname) };
}

// The person's key for the helpers, or ''. Read when a session starts; never logged.
function key(kind, configDir, env) {
  const e = (env || process.env).NOTSKYNET_HELPERS_KEY;
  if (e) return String(e).trim();
  try {
    const ks = JSON.parse(fs.readFileSync(path.join(configDir, 'keys.json'), 'utf8')) || {};
    return String(ks.helpers || (CAT.vendor(kind) ? ks[kind] : '') || '').trim();
  } catch { return ''; }
}

// ---- what fills a helper part ("front", "lane", "pilot", "eyes": engine/plugs/catalogue.json) ----
// 19 Dec 2026. Until now a helper was a Claude model unless its setting named a service, so someone who thinks with
// OpenCode or Codex had no first word, no second lane and no pilot until they edited a file. Now, with nothing set,
// a helper runs on the harness the person runs on: each harness says what a small session of its own is
// (features/models/README.md, "mini"). What a setting can say:
//   nothing                    the harness in use
//   "haiku", "claude:haiku"    a Claude model, through Claude Code (a bare name is a Claude model's, as it always was)
//   "opencode:PROVIDER/MODEL"  a model of OpenCode's (while OpenCode is the harness)
//   "codex:MODEL"              a model of Codex's
//   "openai:...", "openrouter:...", "local:...", "server:..."   a service, over HTTP (above)
// -> { id, label, model, exe?, make?(h) } or null when nothing can fill it. id changes when what fills it does.
function fill(J, part, value) {
  const P = CAT.parts[part] || {};
  const set = String(value !== undefined ? value || '' : (J.settings || {})[P.setting] || '').trim();
  if (set && remote(set)) return { id: set, label: set, model: set };
  const has = (id) => !!(J.harnesses && J.harnesses.has(id));
  const m = /^([a-z][a-z0-9-]*):(.*)$/i.exec(set), k = m ? m[1].toLowerCase() : '';
  let hid, model;
  if (m && (k === 'claude' || has(k))) { hid = k === 'claude' ? 'claude-code' : k; model = m[2].trim(); }
  else if (set) { hid = 'claude-code'; model = set; }
  else { hid = J.harnessChosen ? J.harnessChosen() : 'claude-code'; model = ''; }
  const H = (J.harnesses && J.harnesses.get(hid)) || (hid === 'claude-code' ? require('../../features/models/claude-code') : null);
  if (!H || typeof H.mini !== 'function') return null;
  let r = null; try { r = H.mini(J, { part, weight: P.weight || 'light', sees: !!P.sees, model }); } catch (e) { if (J.log) J.log(`${part}: ${e.message}`); }
  return r ? { ...r, via: hid } : null;
}
// A helper says what it is told to be (its instructions), once, as its module loads: a harness that must know every
// agent before it starts (OpenCode) reads them here.
function declare(J, part, system) { J.helperParts = J.helperParts || {}; J.helperParts[part] = { system: String(system) }; }
// For a helper's module: let go of its session when what fills the part is no longer what it was started on (the
// harness was switched, or was not installed and another took over). get() -> the session or null; drop() ends it.
function follow(J, part, get, drop, value) {
  if (!J.on) return;
  const look = () => {
    const s = get();
    if (!s || !s.fillId) return;
    const now = fill(J, part, value ? value() : undefined);
    if (!now || now.id !== s.fillId) { if (J.log) J.log(`${part}: what it ran on changed (${s.fillId} -> ${now ? now.id : 'nothing'}); started again when needed`); drop(); }
  };
  J.on('session:start', look);
  J.on('models:changed', look);          // (parts put back at once: engine/plugs/models.js)
}

// What the Claude stream is to a small session, over HTTP.
// h: { to: resolve()'s answer, key, system, deltas, log(msg), onEvent(ev), onExit(code), request? (for tests) }
class HttpStream {
  constructor(h) { this.h = h; this.up = false; this.busy = false; this.rq = null; this.msgs = []; }
  start() { this.up = true; this.msgs = []; }
  alive() { return this.up; }
  stop() { this.up = false; this.busy = false; const r = this.rq; this.rq = null; if (r) { r.cut = true; try { r.destroy(); } catch {} } }
  interrupt() { const r = this.rq; if (r) { r.cut = true; try { r.destroy(); } catch {} } }
  // what: the words, or { text, images: [{ type: 'image/jpeg', data: base64 }] }
  send(what) {
    if (!this.up || this.busy) return false;
    const text = what && typeof what === 'object' ? what.text : what, images = (what && what.images) || [];
    const content = images.length ? [...images.map((i) => ({ type: 'image_url', image_url: { url: `data:${i.type};base64,${i.data}` } })), { type: 'text', text: String(text) }] : String(text);
    this.msgs.push({ role: 'user', content });
    // (a picture is sent once: what is kept of that turn afterwards is its words)
    const kept = this.msgs.slice(-KEEP).map((m, n, all) => (n < all.length - 1 && Array.isArray(m.content) ? { role: m.role, content: m.content.filter((c) => c.type === 'text').map((c) => c.text).join('\n') } : m));
    // (Ollama's thinking models think unless told not to, and the answer's few tokens went into that)
    const body = JSON.stringify({ model: this.h.to.model, stream: true, max_tokens: MAX_OUT, temperature: 0, ...(this.h.to.kind === 'local' ? { reasoning_effort: 'none' } : {}), messages: [{ role: 'system', content: this.h.system }, ...kept] });
    const u = new URL(this.h.to.base + '/chat/completions');
    const headers = { 'content-type': 'application/json', accept: 'text/event-stream', 'content-length': Buffer.byteLength(body) };
    if (this.h.key) headers.authorization = `Bearer ${this.h.key}`;
    const ev = (e) => { try { this.h.onEvent(e); } catch {} };
    let said = '', buf = '', done = false;
    const end = (err) => {
      if (done) return; done = true;
      if (this.rq === rq) this.rq = null;
      this.busy = false;
      if (rq.cut) { /* stopped on purpose: nothing was said, and that is no failure */ }
      else if (err) ev({ k: 'text', text: `the helper model did not answer (${err})`, final: true, err: 'request', id: `err${Date.now()}` });
      else if (said.trim()) { this.msgs.push({ role: 'assistant', content: said }); ev({ k: 'text', text: said, final: true, id: `h${Date.now()}` }); }
      ev({ k: 'end' });
    };
    const line = (l) => {
      if (!l.startsWith('data:')) return;
      const d = l.slice(5).trim();
      if (!d || d === '[DONE]') return;
      let j; try { j = JSON.parse(d); } catch { return; }
      const t = j.choices && j.choices[0] && j.choices[0].delta && j.choices[0].delta.content;
      if (typeof t === 'string' && t) { said += t; if (this.h.deltas) ev({ k: 'delta', text: t }); }
      const us = j.usage;
      if (us && Number.isFinite(us.total_tokens)) ev({ k: 'usage', tokens: us.total_tokens, input: us.prompt_tokens || 0, output: us.completion_tokens || 0, cache_read: 0, cache_write: 0 });
    };
    const rq = (this.h.request || (u.protocol === 'https:' ? https : http).request)({ protocol: u.protocol, hostname: u.hostname, port: u.port || undefined, path: u.pathname, method: 'POST', headers, timeout: 60e3 }, (r) => {
      if (r.statusCode < 200 || r.statusCode >= 300) { r.resume(); end(`it answered ${r.statusCode}`); return; }
      r.setEncoding('utf8');
      r.on('data', (c) => { if (said.length > 4e4) return; buf += c; let i; while ((i = buf.indexOf('\n')) >= 0) { line(buf.slice(0, i).replace(/\r$/, '')); buf = buf.slice(i + 1); } });
      r.on('end', () => { if (buf) line(buf); end(''); });
      r.on('error', () => end(said ? '' : 'the answer broke off'));
    });
    rq.on('timeout', () => { rq.destroy(); });
    rq.on('error', (e) => end(said ? '' : String(e && e.code || 'no connection')));
    rq.on('close', () => end(''));
    this.rq = rq; this.busy = true;
    rq.end(body);
    return true;
  }
}

module.exports = { fill, declare, follow, remote, resolve, key, local, HttpStream };
