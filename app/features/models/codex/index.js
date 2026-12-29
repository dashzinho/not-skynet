// Codex as the assistant's harness (19 Dec 2026): OpenAI's agent program, signed in with a ChatGPT plan (`codex login`)
// or an API key. For someone who has a ChatGPT subscription and no Claude one. See features/models/README.md for the contract.
//
// How it is driven: one `codex exec --json` per request, reading the request from its input and writing what it does
// as lines of JSON; the next request continues the same conversation (`exec resume <id>`). No long-running process:
// Codex's server mode is marked experimental, and this is the form its documentation gives for use from a program.
// "Stop" ends the request's process and what it started.
//
// What was tried against Codex 0.179 with a stand-in model on this PC before a line of this was written, and holds it
// up (tests/cases/codex_harness.py holds the harness to it with a stand-in program):
//   - his instructions go in as `model_instructions_file`: they take the place of Codex's own "you are a coding agent";
//   - the guard is a PreToolUse hook given on the command line, so nothing is written into the person's Codex folder.
//     Codex runs a hook's command through PowerShell: it has to be written `& "exe" "file"`;
//   - A HOOK CODEX DOES NOT TRUST, OR CANNOT START, IS SKIPPED WITHOUT A WORD AND THE COMMAND RUNS. So the hook is
//     passed with the flag that runs it untrusted (its source is this product), and before the harness takes a single
//     request it puts a question to the guard through that very command line and PowerShell, and must be refused
//     (guardReady). Not refused: the harness does not start;
//   - Codex's own sandbox does nothing on Windows but refuse every command, so it runs without it and the guard is the
//     lock, as with the other harnesses. Its documentation says of hooks: "a useful guardrail, not a complete
//     enforcement boundary" (its hosted web search is not asked about, nor input typed into a command already let
//     through). "codex": { "sandbox": "read-only" } in settings.json makes it unable to change anything.
'use strict';
const fs = require('fs');
const path = require('path');
const os = require('os');
const { spawn, execFile, execFileSync } = require('child_process');

const label = 'Codex';
const ADDENDUM = '\n\nYou are running in Codex, not Claude Code: you have one tool that runs a command (PowerShell on this PC) and one that ' +
  'changes files (apply_patch). Where these instructions say Bash, Read, Write, Edit, Glob or Grep, do it with a command. Claude.ai connectors ' +
  '(Gmail, Calendar, Drive) and the Claude in Chrome extension are not available here: when something needs them, say so in one sentence.';

// Where Codex's own program is: the script npm installed (run with node), or a codex.exe.
function findCodex() {
  let found = '';
  try { found = execFileSync('where', ['codex'], { encoding: 'utf8', windowsHide: true }); } catch { return null; }
  for (const raw of found.split(/\r?\n/)) {
    const p = raw.trim(); if (!p) continue;
    if (/\.exe$/i.test(p)) return { exe: p, pre: [] };
    const js = path.join(path.dirname(p), 'node_modules', '@openai', 'codex', 'bin', 'codex.js');
    if (fs.existsSync(js)) return { exe: 'node', pre: [js] };
  }
  return null;
}

// The hook as Codex wants it on its command line (a TOML value), and the command it will run through PowerShell.
function hookCommand(py, guard) { return `& "${py}" "${guard}"`; }
function hookConfig(py, guard) {
  const q = (s) => `'${s}'`;                       // (a TOML literal string: a Windows path has backslashes and no ')
  if (/'/.test(py + guard)) return null;
  return `hooks.PreToolUse=[{matcher="*",hooks=[{type="command",command=${q(hookCommand(py, guard))},timeout=45}]}]`;
}

// Is the guard there, through the command line Codex will use? cb(true) only when it refuses the question.
function guardReady(py, guard, cb, run = execFile) {
  const ps = path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe');
  let done = false; const end = (ok) => { if (!done) { done = true; cb(ok); } };
  try {
    const c = run(ps, ['-NoProfile', '-NonInteractive', '-Command', hookCommand(py, guard)], { windowsHide: true, timeout: 30e3, encoding: 'utf8' },
      (err, out) => end(!err && /"permissionDecision":\s*"deny"/.test(String(out)) && /selfcheck: ok/.test(String(out))));
    c.stdin.on('error', () => {});
    c.stdin.end(JSON.stringify({ hook_event_name: 'PreToolUse', tool_name: '__selfcheck__', tool_input: {}, cwd: process.cwd() }));
  } catch { end(false); }
}

// What Codex writes about one thing it does -> what the app is told ({ k: 'tool' }), or null.
function toolOf(item) {
  const it = item || {};
  if (it.type === 'command_execution') { const c = String(it.command || ''), m = /powershell(?:\.exe)?"?\s+-Command\s+(['"])([\s\S]*)\1\s*$/i.exec(c); return { name: 'Bash', input: { command: m ? m[2] : c } }; }
  if (it.type === 'file_change') return { name: 'Edit', input: { file_path: ((it.changes || [])[0] || {}).path || '', files: (it.changes || []).map((c) => c.path) } };
  if (it.type === 'mcp_tool_call') return { name: `mcp__${it.server || 'codex'}__${it.tool || ''}`, input: it.arguments || {} };
  if (it.type === 'web_search') return { name: 'WebSearch', input: { query: String(it.query || '') } };
  if (it.type === 'tool_call') return { name: it.tool === 'exec_command' ? 'Bash' : String(it.tool || 'tool'), input: {} };
  return null;
}

class CodexSession {
  // h: { bin: { exe, pre }, cwd, instructions (file), hook (the -c value), model() , sandbox(), log, onEvent, onOut, spawn?, env?, extra? }
  constructor(h) { this.h = h; this.thread = null; this.p = null; this.queue = []; this.up = false; }
  start() { this.up = true; }
  alive() { return this.up; }
  busy() { return !!this.p; }
  args() {
    const a = ['exec', '--json', '--skip-git-repo-check', '--dangerously-bypass-hook-trust', '-C', this.h.cwd, '-s', this.h.sandbox(),
      '-c', 'approval_policy="never"', '-c', `model_instructions_file='${this.h.instructions}'`, '-c', this.h.hook];
    const m = this.h.model(); if (m) a.push('-m', m);
    a.push(...(this.h.extra || []));                  // (more settings, for a test against a stand-in model)
    if (this.thread) a.push('resume', this.thread);
    a.push('-');
    return a;
  }
  send(text) {
    if (!this.up) return false;
    if (this.p) { this.queue.push(String(text)); return true; }
    const ev = (e) => { try { this.h.onEvent(e); } catch {} };
    const p = (this.h.spawn || spawn)(this.h.bin.exe, [...this.h.bin.pre, ...this.args()], { cwd: this.h.cwd, env: this.h.env || process.env, windowsHide: true });
    this.p = p;
    let buf = '', held = null, failed = '', said = false, errs = '';
    const flush = (final) => { if (held !== null) { ev({ k: 'text', text: held, final }); said = said || final; held = null; } };
    const line = (l) => {
      let j; try { j = JSON.parse(l); } catch { return; }
      const it = j.item || {};
      if (j.type === 'thread.started' && j.thread_id) this.thread = String(j.thread_id);
      else if (j.type === 'item.started') { const t = toolOf(it); if (t) { flush(false); ev({ k: 'tool', ...t, id: it.id }); this.h.onOut(`\r\n> ${String(t.input.command || t.input.file_path || t.name).slice(0, 300)}\r\n`); } }
      else if (j.type === 'item.completed') {
        if (it.type === 'agent_message') { flush(false); held = String(it.text || ''); this.h.onOut(`\r\n${held}\r\n`); }
        else if (it.type === 'error') { if (it.severity !== 'warning') failed = failed || String(it.message || 'error'); else if (!/bypass-hook-trust/.test(String(it.message))) this.h.log(`codex: ${String(it.message || '').slice(0, 160)}`); }
        else if (it.type !== 'command_execution' && it.type !== 'reasoning') { const t = toolOf(it); if (t) { flush(false); ev({ k: 'tool', ...t, id: it.id }); } }
      }
      else if (j.type === 'turn.completed') {
        const u = j.usage || {};
        const input = (u.input_tokens || 0) - (u.cached_input_tokens || 0);
        ev({ k: 'usage', tokens: (u.input_tokens || 0) + (u.output_tokens || 0), input: Math.max(0, input), cache_read: u.cached_input_tokens || 0, cache_write: u.cache_write_input_tokens || 0, output: u.output_tokens || 0 });
      }
      else if (j.type === 'turn.failed' || j.type === 'error') failed = failed || String((j.error && j.error.message) || j.message || 'the request failed');
    };
    p.stdout.setEncoding('utf8');
    p.stdout.on('data', (d) => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { line(buf.slice(0, i)); buf = buf.slice(i + 1); } });
    p.stderr.setEncoding('utf8');
    p.stderr.on('data', (d) => { if (errs.length < 4000) errs += d; });
    const over = (code) => {
      if (this.p !== p) return;
      this.p = null;
      if (buf.trim()) line(buf);
      if (p.cut) { held = null; }                                  // stopped by the person: nothing more is said
      else if (failed || (code && !said && held === null)) {
        held = null;
        if (!failed) this.h.log(`codex: ended with ${code}: ${errs.replace(/\s+/g, ' ').slice(-300)}`);
        const why = failed || (/not logged in|login/i.test(errs) ? 'not signed in to Codex' : `Codex ended with ${code}`);
        ev({ k: 'text', text: `API Error: ${why.slice(0, 300)}`, final: true, err: /logged in|sign|auth|401/i.test(why) ? 'auth' : /limit|quota|429/i.test(why) ? 'limit' : 'request', id: `err${Date.now()}` });
      } else flush(true);
      ev({ k: 'end' });
      const next = this.queue.shift(); if (next !== undefined && this.up) this.send(next);
    };
    p.on('exit', over);
    p.on('error', (e) => { failed = failed || `Codex could not be started (${e.code || e.message})`; over(-1); });
    ev({ k: 'user' });
    try { p.stdin.end(String(text)); } catch {}
    return true;
  }
  abort() {
    this.queue = [];
    const p = this.p; if (!p) return;
    p.cut = true;
    if (p.pid && process.platform === 'win32') execFile('taskkill', ['/F', '/T', '/PID', String(p.pid)], () => {}); else { try { p.kill(); } catch {} }
  }
  stop() { this.up = false; this.abort(); }
}

// A helper's small session on Codex (mind/helpermodel.js fill): each request is a `codex exec`, as the conversation's
// is, with the helper's instructions in place of his, a sandbox that only reads, and a mark in its environment that
// makes the guard refuse every tool call (NOTSKYNET_HELPER, codex/guard.py). Not started until the guard has proved
// itself through Codex's hook, as the conversation is not. The same members as the Claude stream
// (claude-code/stream.js StreamSession), for features/models/claude-code/minisession.js. Slower to its first word than a session
// that stays open: a helper that needs to be quick finds that out by itself and rests (minisession.js, LATES).
// h: { J, part, model, system, log, onEvent, onExit, spawn?, bin?, proof? }
class CodexMini {
  constructor(h) { this.h = h; this.up = false; this.s = null; }
  start() {
    const J = this.h.J, bin = this.h.bin || findCodex();
    this.up = true;
    if (!bin) { this.gone('Codex is not installed'); return; }
    const py = J.P.PY_STDLIB, guard = path.join(J.P.MODELS, 'codex', 'guard.py'), hook = hookConfig(py, guard);
    const file = J.P.data(`codex-helper-${this.h.part}.md`);
    try { if (!hook) throw new Error('no hook'); fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, String(this.h.system)); } catch (e) { this.gone(`it could not be set up (${e.code || e.message})`); return; }
    (this.h.proof || guardReady)(py, guard, (ok) => {
      if (!this.up) return;
      if (!ok) { this.gone('the safety guard does not answer through Codex\'s hook'); return; }
      const env = { ...process.env, ...J.P.env(), ASSISTANT: '1', NOTSKYNET_HELPER: '1' };
      for (const k of ['NOTSKYNET_KEY', 'NOTSKYNET_SIGN_PUB', 'NOTSKYNET_SELF', 'NOTSKYNET_WORKER']) delete env[k];
      this.s = new CodexSession({ bin, cwd: os.tmpdir(), instructions: file.replace(/\\/g, '/'), hook, model: () => this.h.model || '', sandbox: () => 'read-only', log: this.h.log,
        onEvent: (ev) => { if (ev.k !== 'user' && ev.k !== 'tool' && !(ev.k === 'text' && !ev.final)) { try { this.h.onEvent(ev); } catch {} } }, onOut: () => {}, env, spawn: this.h.spawn, extra: this.h.extra });
      this.s.start();
    });
  }
  gone(why) { if (!this.up) return; this.stop(); this.h.log(`codex helper: ${why}`); try { this.h.onExit(why); } catch {} }
  alive() { return this.up && !!this.s; }
  get busy() { return !!(this.s && this.s.busy()); }
  send(what) { if (!this.alive() || this.busy || (what && typeof what === 'object' && (what.images || []).length)) return false; return this.s.send(String(what && typeof what === 'object' ? what.text : what)); }
  interrupt() { if (this.s) this.s.abort(); }
  stop() { this.up = false; const s = this.s; this.s = null; if (s) s.stop(); }
}
// (its model: the one named, else "helperModel" in this harness's options, else Codex's own choice; never for a picture)
function mini(J, { part, sees, model }) {
  if (sees || !findCodex()) return null;
  const m = model || J.of('codex').helperModel || '';
  return { id: `codex:${m || 'its model'}`, label: `Codex (${m || 'its own choice'})`, model: m || 'codex', make: (h) => new CodexMini({ ...h, J, part, model: m }) };
}

function describe(J) { const m = J.of('codex').model || ''; return [{ id: m || 'default', label: m || "Codex's own choice", active: true, available: true }]; }

function create(J) {
  const opts = () => J.of('codex');
  let session = null, why = '';
  const promptFile = () => J.P.data('codex-instructions.md');
  function start() {
    const bin = findCodex();
    if (!bin) { why = 'Codex is not installed (npm install -g @openai/codex, then codex login)'; J.log(`codex: ${why}`); J.harnessExited(why, self); return; }
    const py = J.P.PY_STDLIB, guard = path.join(J.P.MODELS, 'codex', 'guard.py'), hook = hookConfig(py, guard);
    if (!hook) { why = 'the guard cannot be given to Codex from a folder with an apostrophe in its name'; J.log(`codex: ${why}`); J.harnessExited(why, self); return; }
    try { fs.writeFileSync(promptFile(), J.composePrompt('codex', ADDENDUM).replace(/through Claude Code/g, 'through Codex')); }
    catch (e) { why = `his instructions could not be written (${e.code || e.message})`; J.harnessExited(why, self); return; }
    // (no request is taken before the guard has refused a question put to it the way Codex will put every tool call)
    guardReady(py, guard, (ok) => {
      if (!ok) { why = 'the safety guard does not answer through Codex\'s hook, so Codex is not started'; J.log(`codex: ${why}`); J.healer.incident('session', `Codex: ${why}`, 'not started'); J.harnessExited(why, self); return; }
      const s = new CodexSession({ bin, cwd: J.P.HOME, instructions: promptFile().replace(/\\/g, '/'), hook, model: () => opts().model || '', log: J.log,
        sandbox: () => (['read-only', 'workspace-write'].includes(opts().sandbox) ? opts().sandbox : 'danger-full-access'),
        onEvent: (ev) => { if (session === s) J.emit('harness', ev); }, onOut: (d) => J.termOut(d), env: { ...process.env, ...J.P.env(), ASSISTANT: '1' } });
      session = s; s.start(); why = '';
      J.termOut('\r\nCodex: ready. What it does is shown here.\r\n');
      J.harnessReady(self);
    });
  }
  function errorLine(e) {
    e = String(e || '');
    if (/not signed in|logged in|auth|401/i.test(e)) return "I'm not signed in to Codex. Run codex login in a terminal, then ask again.";
    if (/limit|quota|429/i.test(e)) return 'Codex has hit its usage limit for now. Try again later, or switch me to another harness.';
    return "I can't reach Codex right now. Give it a minute and ask again.";
  }
  const self = {
    start,
    stop: () => { const s = session; session = null; if (s) s.stop(); },
    alive: () => !!(session && session.alive()),
    send: (text) => !!session && session.send(text),
    interrupt: () => { if (session) session.abort(); },
    input: () => {}, resize: () => {},
    handleError: () => false,
    errorLine,
    promptAddendum: () => ADDENDUM,
    options: () => describe(J),
    select: (id) => { opts().model = id === 'default' ? '' : id; J.save(); return 'live'; },     // used from the next request on
    checks: () => (self.alive() ? [] : [why || 'Codex is not running']),
    status: () => ({ model: opts().model || null, thread: session ? session.thread : null }),
    followsLog: () => true,
    signIn: { to: 'Codex', run: 'codex login', needs: 'a ChatGPT plan' },
    // (Codex says it by its exit code: 0 signed in, 1 not; anything else tells nothing)
    signedIn: (cb) => { const bin = findCodex(); if (!bin) return cb(null); execFile(bin, ['login', 'status'], { windowsHide: true, timeout: 20e3 }, (e) => cb(!e ? true : e.code === 1 ? false : null)); },
    watch: () => {},
  };
  return self;
}

function choose(J, id) { const o = J.of('codex'); if (o.model === id) return false; o.model = id; return true; }

module.exports = { id: 'codex', label, aliases: ['codecs', 'chat gpt', 'chatgpt'], describe, choose, create, mini, CodexMini, CodexSession, hookConfig, guardReady, toolOf };
