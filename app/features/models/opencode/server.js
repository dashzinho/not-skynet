// The OpenCode connection behind harnesses/opencode/index.js. Instead of a Claude Code session in a terminal,
// Assistant runs a headless OpenCode server (opencode serve) and talks to it over its v2 HTTP API:
// - requests go in with Assistant's voice instructions as the agent system prompt (POST /api/session/:id/prompt)
// - the live event stream (GET /api/event) is turned into the same events the Claude Code session log gives
//   ({k:'user'} {k:'tool', name, input} {k:'text', text, final} {k:'end'}), so speaking, statuses, the orb, pop-ups and
//   everything else work unchanged
// - "stop" aborts the running request (POST /api/session/:id/interrupt)
// - the terminal pane shows OpenCode's own interface attached to the same session (opencode --server <url> --session <id>)
// The server gets a random password at every launch (it can run commands), the guard runs as a v2 plugin, permissions
// are auto-approved (the Claude launcher's --dangerously-skip-permissions), and free opencode/* model traffic goes
// through the Headroom optimization proxy when it is available. 
'use strict';
const fs = require('fs');
const path = require('path');
const http = require('http');
const crypto = require('crypto');
const { spawn, execFile, execFileSync } = require('child_process');

const API = '/api';
const HEADROOM_PORT = Number(process.env.NOTSKYNET_HEADROOM_PORT || 8791);   // 8787 is Claude Code's proxy
const HEADROOM_TARGET = 'https://opencode.ai/inference/openai/v1';        // the free opencode/* provider

// OpenCode's tool names and inputs, as Claude Code's (statuses, tool icons and the guard know those)
const TOOL_NAMES = require('./tool-names.json');
function claudeTool(name, input) {
  const i = { ...(input || {}) };
  if (i.filePath && !i.file_path) i.file_path = i.filePath;
  return { name: TOOL_NAMES[name] || name, input: i };
}

// OpenCode 2 is installed as @opencode/cli; the npm shim points at its .exe (where.exe only returns the shims).
function findOpencode() {
  const roots = [];
  for (const raw of (() => { try { return execFileSync('where', ['opencode'], { encoding: 'utf8', windowsHide: true }); } catch { return ''; } })().split(/\r?\n/)) {
    const p = raw.trim(); if (!p) continue;
    if (/\.exe$/i.test(p)) return p;
    if (!roots.includes(path.dirname(p))) roots.push(path.dirname(p));
  }
  for (const root of roots) {
    for (const shim of ['opencode.cmd', 'opencode.ps1', 'opencode']) {
      const f = path.join(root, shim);
      if (!fs.existsSync(f)) continue;
      const text = fs.readFileSync(f, 'utf8');
      for (const m of text.matchAll(/((?:node_modules[\\/])[^"'\r\n]*?opencode\.exe|[A-Za-z]:[\\/][^"'\r\n]*?opencode\.exe)/gi)) {
        const exe = path.resolve(root, m[1]);
        if (fs.existsSync(exe)) return exe;
      }
    }
    for (const rel of ['node_modules/@opencode/cli/bin/opencode.exe', 'node_modules/opencode-ai/bin/opencode.exe']) {
      const exe = path.join(root, rel);
      if (fs.existsSync(exe)) return exe;
    }
  }
  return null;
}

// Headroom compresses context and tool output for the free provider too (a private proxy on its own port)
const HR = require('../headroom');
let headroomPromise = null;
function ensureHeadroom(log) {
  if (!headroomPromise) headroomPromise = HR.ensure({ port: HEADROOM_PORT, log, args: ['--mode', 'token', '--no-ccr-inject-tool', '--no-telemetry'],
    env: { OPENAI_TARGET_API_URL: HEADROOM_TARGET, HEADROOM_NO_CCR_INJECT_TOOL: '1', HEADROOM_TELEMETRY: 'off' } });
  return headroomPromise;
}

// Used when no model is set: OpenCode's own default can be a paid model ("requires more credits"). The best free
// model in Assistant's tests (tools, speed, natural answers).
const DEFAULT_MODEL = 'opencode/deepseek-v4.1-flash-free';
// When a free model runs out (the opencode/* free tier has one shared usage cap), the request goes on to the next one
// by itself instead of failing: these are tried in order after the chosen model (tested with Assistant's prompt and tools).
const FALLBACKS = ['opencode/deepseek-v4.1-flash-free', 'openrouter/nvidia/nemotron-3-ultra-550b-a55b:free', 'openrouter/openrouter/free'];
// Errors that another model would not have: out of free usage or credits, rate limited, no tool support
const SWITCH_ERR = /unable to connect|econnrefused|fetch failed|usage limit|limit reached|credits|max_tokens|insufficient|quota|billing|rate.?limit|429|too many requests|overloaded|does not support tools|provider returned error/i;
const PATH_KEY = Object.keys(process.env).find((k) => k.toUpperCase() === 'PATH') || 'PATH';   // ("Path" on Windows: a second spelling would be a second variable)
const RETRY_PRIMARY_MS = 3600e3;   // after an hour on a fallback, try the chosen model again
const modelOf = (s) => { const m = /^([^/\s]+)\/(.+)$/.exec(String(s || '').trim()); return m ? { providerID: m[1], id: m[2] } : undefined; };

// "Para one.\n\nPara two?" -> "Para one. Para two?": plain prose paragraphs are joined (so a closing question is
// spoken too); it stops at the first one that is code, a list, a table or a path, which stays for the terminal.
function joinProse(t) {
  const paras = String(t || '').split(/\r?\n\s*\r?\n/);
  const prose = (p) => !/```|^\s*(?:[-*•|>#]|\d+[.)])\s|[\\]|[A-Za-z]:\/|^\s{4}/m.test(p) && /[.!?]["')\]]?\s*$/.test(p.trim());
  let n = 1;
  while (n < paras.length && prose(paras[n - 1]) && prose(paras[n])) n++;
  return [paras.slice(0, n).map((p) => p.trim().replace(/\s*\n\s*/g, ' ')).join(' ')].concat(paras.slice(n)).join('\n\n');
}

// Turns OpenCode v2 events for one session into Assistant events. Pure (feed it events), so it can be tested.
class EventMapper {
  constructor(emit) { this.emit = emit; this.reset(); }
  reset() { this.texts = new Map(); this.order = []; this.names = new Map(); this.toolsSeen = new Set(); this.userSeen = new Set(); this.ended = false; this.stepError = false; this.failed = false; }
  newTurn() { this.texts.clear(); this.order = []; this.toolsSeen.clear(); this.ended = false; this.stepError = false; this.failed = false; }
  feed(e, sid) {
    const d = e.data || {};
    if (sid && d.sessionID && d.sessionID !== sid) return;
    switch (e.type) {
      case 'session.inbox.enqueued':
      case 'session.inbox.delivered':
        if (!this.userSeen.has(d.inboxID)) { this.userSeen.add(d.inboxID); this.newTurn(); this.emit({ k: 'user' }); }
        return;
      case 'session.execution.started': this.ended = false; this.stepError = false; this.failed = false; return;
      case 'session.tool.input.started': this.names.set(d.id, d.name); return;
      case 'session.tool.called':
        if (this.toolsSeen.has(d.id)) return;
        this.toolsSeen.add(d.id);
        this.flush(false);                                   // text before a tool call is narration
        { const t = claudeTool(this.names.get(d.id) || d.name, d.input);
          this.emit({ k: 'tool', name: t.name, input: t.input, id: d.id }); }
        return;
      case 'session.text.started':
      case 'session.text.delta': {
        const k = d.ordinal || 0;
        if (!this.texts.has(k)) this.order.push(k);
        this.texts.set(k, (this.texts.get(k) || '') + (e.type === 'session.text.delta' ? (d.delta || '') : ''));
        return;
      }
      case 'session.text.ended': this.texts.set(d.ordinal || 0, d.text || ''); return;
      case 'session.step.ended':
        this.flush(d.finish !== 'tool-calls');                // the last step's text is the answer
        if (d.finish === 'error') this.stepError = true;
        return;
      case 'session.execution.failed': {
        const err = d.error || {};
        const msg = (err.data && err.data.message) || err.message || err.name || 'error';
        this.failed = true;
        this.emit({ k: 'text', text: `API Error: ${msg}`, final: true });
        this.end();
        return;
      }
      case 'session.execution.succeeded':
      case 'session.execution.interrupted': this.end(); return;
      case 'session.status': if (d.status && d.status.type === 'idle') this.end(); return;
      default: return;
    }
  }
  end() {
    if (this.ended) return;
    this.ended = true; this.flush(true);
    if (this.stepError && !this.failed) this.emit({ k: 'text', text: 'API Error', final: true });
    this.emit({ k: 'end' });
  }
  flush(final) {
    for (const id of this.order) {
      let t = (this.texts.get(id) || '').trim();
      if (final) t = joinProse(t);
      if (t) this.emit({ k: 'text', text: t, final, id });
    }
    this.texts.clear(); this.order = [];
  }
}

// Reads Server-Sent Events, calling onEvent(json) for each; reconnects after a drop
function subscribe(base, auth, onEvent, log) {
  let stopped = false, req = null;
  const go = () => {
    if (stopped) return;
    req = http.get(base + API + '/event', { headers: { Authorization: auth, Accept: 'text/event-stream' } }, (res) => {
      let buf = '';
      res.setEncoding('utf8');
      res.on('data', (d) => {
        buf += d; let i;
        while ((i = buf.indexOf('\n\n')) >= 0) {
          const chunk = buf.slice(0, i); buf = buf.slice(i + 2);
          const data = chunk.split('\n').filter((l) => l.startsWith('data:')).map((l) => l.slice(5)).join('\n');
          if (!data) continue;
          try { onEvent(JSON.parse(data)); } catch {}
        }
      });
      res.on('end', () => { if (!stopped) setTimeout(go, 1000); });
    });
    req.on('error', (e) => { if (!stopped) { log(`opencode events: ${e.message}`); setTimeout(go, 2000); } });
  };
  go();
  return () => { stopped = true; try { req && req.destroy(); } catch {} };
}

const LS = require('../localserver');
// a model on this PC: one Ollama holds, or one of the server named in settings.json, "local" (features/models/fulllocal.js)
const LOCAL = /^(?:ollama|local)\//;

class OpenCodeServer {
  // h: { assistant, log, cwd, system(), model() }
  constructor(h) { this.h = h; this.proc = null; this.base = null; this.password = crypto.randomBytes(18).toString('hex'); }
  get auth() { return 'Basic ' + Buffer.from('opencode:' + this.password).toString('base64'); }
  async configFile() {
    // His own OpenCode config stays as it is; this config is only for Assistant's server. V2 needs a plugin directory,
    // agent system prompts and permission rules instead of the V1 per-request system/tools fields.
    const f = this.h.configPath || require('../../../core/engine/settings/paths').data('run', 'opencode.json');
    const plugin = 'file:///' + path.join(__dirname, 'guard').replace(/\\/g, '/');
    const cfg = {
      $schema: 'https://opencode.ai/config.json',
      plugins: [plugin],
      default_agent: 'assistant',
      agents: {
        assistant: {
          mode: 'primary',
          system: String((this.h.system && this.h.system()) || ''),
          // --dangerously-skip-permissions equivalent; the guard plugin still denies unsafe calls, and the
          // multiple-choice dialog (AskUserQuestion) stays off like Claude's --disallowedTools.
          // websearch: OpenCode's own search never answered here (23 Dec 2026: "cancelled" after a minute, on every
          // model); without it they use the web ability's lookup.py, as his instructions say.
          permissions: [{ action: '*', resource: '*', effect: 'allow' }, { action: 'question', resource: '*', effect: 'deny' }, { action: 'websearch', resource: '*', effect: 'deny' }],
        },
      },
      compaction: { auto: true, keep: { tokens: 20000 }, buffer: '10%' },
      tool_output: { max_lines: 2000, max_bytes: 51200 },
    };
    // The small helpers (mind/helpermodel.js): each an agent with its own instructions. What keeps a helper from
    // every tool is the guard plug-in, which refuses any call from an agent named helper-* (guard/guard.js): tried
    // 19 Dec 2026, a permission list that denies everything made every request fail, and one that names the tools
    // left others standing.
    for (const [part, system] of Object.entries((this.h.helpers && this.h.helpers()) || {})) cfg.agents[`helper-${part}`] = { mode: 'primary', system: String(system) };
    const model = String((this.h.model && this.h.model()) || '').trim() || DEFAULT_MODEL;
    const selected = modelOf(model);
    if (selected) cfg.model = model;
    // Route only the free opencode/* provider through Headroom; other providers keep their own endpoints.
    const proxy = this.h.noProxy || LOCAL.test(model) ? null : await ensureHeadroom(this.h.log);
    cfg.providers = {};
    if (proxy) cfg.providers.opencode = { settings: { baseURL: proxy + '/v1' } };
    // A local thinking model stalls a spoken conversation: force its reasoning off. The voice model itself
    // is created with a small num_ctx so it stays on the GPU (see the qwen3-voice Ollama model).
    if (selected && selected.providerID === 'ollama') {
      // Where Ollama is and how it is spoken to are given here: OpenCode finds them by itself about a second after it
      // starts, and a request before that failed ("Unsupported package", 23 Dec 2026). So is what the model takes in:
      // OpenCode supposed 200,000 tokens, and would have shortened a long conversation only after Ollama had cut it.
      const own = (this.h.local && this.h.local()) || {}, context = Number(!own.url && own.context) || ((await LS.model(selected.id)) || {}).context;
      cfg.providers.ollama = { package: '@opencode/ai/providers/openai-compatible', settings: { baseURL: LS.ollamaAt() + '/v1', provider: 'ollama' }, models: { [selected.id]: {
        ...(context ? { limit: { context, output: Math.min(8192, Math.floor(context / 4)) } } : {}),
        capabilities: { tools: true, reasoning: { supported: false } },
        settings: { reasoningEffort: 'none' },
        body: { think: false },
      } } };
    }
    if (selected && selected.providerID === 'local') {
      const own = (this.h.local && this.h.local()) || {}, context = Number(own.context);
      cfg.providers.local = { package: '@opencode/ai/providers/openai-compatible', settings: { baseURL: String(own.url).replace(/\/+$/, ''), provider: 'local' }, models: { [selected.id]: {
        ...(context ? { limit: { context, output: Math.min(8192, Math.floor(context / 4)) } } : {}), capabilities: { tools: true } } } };
    }
    if (!Object.keys(cfg.providers).length) delete cfg.providers;
    fs.writeFileSync(f, JSON.stringify(cfg, null, 2));
    return f;
  }
  async start() {
    return new Promise((resolve, reject) => {
      const exe = findOpencode();
      if (!exe) { reject(new Error('OpenCode is not installed (the opencode command was not found)')); return; }
      this.configFile().then((config) => {
        if (this.stopped) { reject(new Error('ended before it had started')); return; }
        // `python` is Assistant's own: a small model writes that and not the path his instructions give, and the PC's
        // Python has none of the packages (23 Dec 2026: a reminder was not saved, "No module named timedlist")
        const env = { ...process.env, [PATH_KEY]: [path.join(this.h.assistant, 'venv', 'Scripts'), process.env.PATH].filter(Boolean).join(path.delimiter), ASSISTANT: '1', NOTSKYNET_HUD: '1', OPENCODE_SERVER_PASSWORD: this.password, OPENCODE_CONFIG: config };
        this.proc = spawn(exe, ['serve', '--port', '0', '--hostname', '127.0.0.1'], { cwd: this.h.cwd, env, windowsHide: true });
        let out = '';
        const done = setTimeout(() => reject(new Error('OpenCode server did not start')), 30000);
        const onData = (d) => {
          out += d;
          const m = /listening on (http:\/\/127\.0\.0\.1:\d+)/.exec(out);
          if (m && !this.base) { this.base = m[1]; clearTimeout(done); resolve(this.base); }
        };
        this.proc.stdout.on('data', onData); this.proc.stderr.on('data', onData);
        this.proc.on('exit', (c) => { clearTimeout(done); if (!this.base) reject(new Error(`OpenCode server exited (${c}): ${out.slice(-200)}`)); this.base = null; if (this.onExit) this.onExit(c); });
      }).catch(reject);
    });
  }
  request(method, p, body) {
    return new Promise((resolve, reject) => {
      if (!this.base) { reject(new Error('OpenCode server not running')); return; }
      const r = http.request(this.base + API + p, { method, headers: { 'Content-Type': 'application/json', Authorization: this.auth }, timeout: 20000 }, (res) => {
        let b = ''; res.setEncoding('utf8'); res.on('data', (d) => (b += d));
        res.on('end', () => { if (res.statusCode >= 400) reject(new Error(`OpenCode ${method} ${p}: ${res.statusCode} ${b.slice(0, 160)}`)); else { try { let v = b ? JSON.parse(b) : null; if (v && Object.prototype.hasOwnProperty.call(v, 'data')) v = v.data; resolve(v); } catch { resolve(b); } } });
      });
      r.on('error', reject); r.on('timeout', () => { r.destroy(new Error('timeout')); });
      if (body) r.write(JSON.stringify(body));
      r.end();
    });
  }
  stop() { this.stopped = true; const p = this.proc; this.proc = null; this.base = null; if (p) execFile('taskkill', ['/F', '/T', '/PID', String(p.pid)], () => {}); }
}

class OpenCodeSession {
  // h: { assistant, log, cwd, onEvent(ev), system() -> voice instructions, model() -> 'provider/model' or '',
  //      local() -> { url, start, context } of the person's own model server (settings.json, "local"), noProxy? }
  constructor(h) {
    this.h = h; this.server = new OpenCodeServer(h); this.sid = null; this.unsub = null; this.listeners = new Set();
    this.model = null; this.switchedAt = 0; this.lastText = null; this.tried = new Set(); this.skipEnd = false;
    this.mapper = new EventMapper((ev) => this.onMapped(ev));
  }
  chosen() { return String((this.h.model && this.h.model()) || '').trim() || DEFAULT_MODEL; }
  // A model on this PC is chosen so that nothing leaves it: when it fails that is said, and no online model is asked.
  chain() { return LOCAL.test(this.chosen()) ? [this.chosen()] : [...new Set([this.chosen(), ...FALLBACKS])]; }
  // Out of free usage (or similar) on this model: say nothing, move the session to the next model and send it again
  onMapped(ev) {
    if (this.skipEnd && ev.k === 'end') { this.skipEnd = false; return; }
    if (ev.k === 'text' && ev.final && /^\s*API Error\b/.test(ev.text) && SWITCH_ERR.test(ev.text) && this.lastText != null) {
      const next = this.chain().find((m) => !this.tried.has(m));
      if (next) {
        this.h.log(`OpenCode: ${this.model} failed (${String(ev.text).slice(11, 90)}); switching to ${next}`);
        this.skipEnd = true;
        this.useModel(next).then(() => this.post(this.lastText));
        return;
      }
    }
    this.h.onEvent(ev);
  }
  async useModel(m) {
    const ref = modelOf(m);
    this.tried.add(m);
    if (!ref || m === this.model) return;
    try { await this.server.request('POST', `/session/${this.sid}/model`, { model: ref }); this.model = m; this.switchedAt = m === this.chosen() ? 0 : Date.now(); }
    catch (e) { this.h.log(`OpenCode: could not switch to ${m}: ${e.message}`); }
  }
  listen(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  // the local model's server, started if it is not answering: '' or why not
  modelUp() { return LS.ensure(this.own, this.h.log, () => !this.stopped); }
  async start() {
    const m = modelOf(this.chosen());
    this.here = LOCAL.test(this.chosen());
    if (this.here) {
      this.own = m.providerID === 'local' ? { ...((this.h.local && this.h.local()) || {}) } : {};
      if (m.providerID === 'local' && !this.own.url) throw new Error('the local model has no address in the settings');
      const why = await this.modelUp(); if (why) throw new Error(why);
    }
    if (this.stopped) throw new Error('ended before it had started');
    await this.server.start();
    const body = { title: 'Assistant' };
    if (m) body.model = m;
    this.model = this.chosen();
    const s = await this.server.request('POST', '/session', body);
    this.sid = s.id;
    this.unsub = subscribe(this.server.base, this.server.auth, (e) => { this.mapper.feed(e, this.sid); for (const fn of this.listeners) { try { fn(e); } catch {} } }, this.h.log);
    return { url: this.server.base, sid: this.sid, password: this.server.password };
  }
  async send(text) {
    // a new request starts with the chosen model again once a while has passed since a switch, or when he picked a new one
    this.tried = new Set([this.model]); this.lastText = text;
    // (one that ended meanwhile, closed by hand say, is started again; asking it as it was could never succeed)
    if (this.here) { const why = await this.modelUp(); if (this.stopped) return null; if (why) { this.h.onEvent({ k: 'text', text: `API Error: ${why}`, final: true }); this.h.onEvent({ k: 'end' }); return null; } }
    const want = this.chosen();
    if (this.model !== want && (!this.switchedAt || Date.now() - this.switchedAt > RETRY_PRIMARY_MS || !FALLBACKS.includes(this.model))) { this.tried.clear(); await this.useModel(want); }
    return this.post(text);
  }
  current() { return this.model; }
  post(text) {
    return this.server.request('POST', `/session/${this.sid}/prompt`, { text }).catch((e) => {
      this.h.log(`opencode send failed: ${e.message}`);
      this.h.onEvent({ k: 'text', text: `API Error: ${e.message}`, final: true });
    });
  }
  abort() { if (this.sid) this.server.request('POST', `/session/${this.sid}/interrupt`).catch(() => {}); }
  stop() {
    this.stopped = true;
    if (this.unsub) this.unsub();
    this.unsub = null; this.server.stop(); this.sid = null;
    // Ollama keeps a model on the graphics card for minutes after its last answer, and one that froze stays frozen until
    // it is unloaded (23 Dec 2026). So it goes with the session: when he moves to another harness, and when a session
    // that stopped answering is started again (engine/plugs/harness.js, hung).
    if ((this.here || LOCAL.test(this.model || '')) && !LS.stop((this.own || {}).url || LS.ollamaAt()) && /^ollama\//.test(this.model || '')) LS.unload(this.model.replace(LOCAL, ''));
  }
  alive() { return !!this.server.base; }
}

// A helper's small session on the server the conversation runs on: a session of its own, as the agent helper-<part>.
// The same handful of members the Claude stream has (claude-code/stream.js StreamSession), for features/models/claude-code/minisession.js.
// h: { session() -> the running OpenCodeSession or null, agent, model() -> 'provider/model' or '', log, onEvent, onExit }
class OpenCodeMini {
  constructor(h) { this.h = h; this.up = false; this.busy = false; this.sid = null; this.S = null; this.off = null; this.timer = null; this.watch = null; this.opening = false; this.mapper = new EventMapper((ev) => this.mapped(ev)); }
  start() { this.up = true; this.open(); }
  open() {
    clearTimeout(this.timer);
    if (!this.up || this.sid || this.opening) return;
    const S = this.h.session();
    // (the conversation's server is not up yet, or is being started again: asked again shortly; until then it answers nothing)
    if (!S || !S.alive() || !S.sid) { this.timer = setTimeout(() => this.open(), 2000); if (this.timer.unref) this.timer.unref(); return; }
    this.opening = true;
    const body = { title: this.h.agent, agent: this.h.agent }, m = modelOf(String((this.h.model && this.h.model()) || '').trim() || S.current() || S.chosen());
    if (m) body.model = m;
    S.server.request('POST', '/session', body).then((s) => {
      this.opening = false;
      if (!this.up) return;
      this.S = S; this.sid = s.id; this.mapper.reset();
      this.off = S.listen((e) => this.mapper.feed(e, this.sid));
      this.watch = setInterval(() => { if (this.S && !this.S.alive()) this.gone('the OpenCode server stopped'); }, 3000); if (this.watch.unref) this.watch.unref();
    }).catch((e) => { this.opening = false; this.gone(`no session (${String(e.message).slice(0, 120)})`); });
  }
  gone(why) { if (!this.up) return; this.stop(); try { this.h.onExit(why); } catch {} }
  mapped(ev) {
    if (ev.k === 'tool' || ev.k === 'user') return;                    // (a helper has no tool: the guard refused it)
    if (ev.k === 'text' && !ev.final) return;
    if (ev.k === 'text' && /^\s*API Error\b/.test(ev.text)) ev = { ...ev, err: 'request' };
    if (ev.k === 'end') this.busy = false;
    try { this.h.onEvent(ev); } catch {}
  }
  alive() { return this.up && !!this.sid && !!this.S && this.S.alive(); }
  // what: the words (a picture is not something this session can be shown)
  send(what) {
    if (!this.alive() || this.busy || (what && typeof what === 'object' && (what.images || []).length)) return false;
    const text = String(what && typeof what === 'object' ? what.text : what);
    this.busy = true; this.mapper.newTurn();
    this.S.server.request('POST', `/session/${this.sid}/prompt`, { text }).catch((e) => {
      this.busy = false;
      try { this.h.onEvent({ k: 'text', text: `API Error: ${e.message}`, final: true, err: 'request' }); this.h.onEvent({ k: 'end' }); } catch {}
    });
    return true;
  }
  interrupt() { if (this.sid && this.S) this.S.server.request('POST', `/session/${this.sid}/interrupt`).catch(() => {}); }
  stop() {
    this.up = false; this.busy = false; clearTimeout(this.timer); clearInterval(this.watch);
    if (this.off) { this.off(); this.off = null; }
    if (this.sid && this.S && this.S.alive()) this.S.server.request('POST', `/session/${this.sid}/interrupt`).catch(() => {});
    this.sid = null; this.S = null;
  }
}

module.exports = { LOCAL, OpenCodeMini, DEFAULT_MODEL, joinProse, OpenCodeSession, OpenCodeServer, EventMapper, claudeTool, findOpencode, modelOf };
