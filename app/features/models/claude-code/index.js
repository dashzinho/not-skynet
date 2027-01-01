// Claude Code as Assistant's harness: an interactive Claude Code session in a terminal (node-pty), followed through its
// session log (transcript.js), on a model provider of his choice (providers.js: his Claude plan, or any Anthropic-compatible one).
// Everything Claude-Code-specific is here: how it is started, its hooks (the .py/.ps1 files here, given to this session only through
// its own settings file, never his global one), Assistant's skills as a plugin, the Headroom proxy and its usage
// limits. See harnesses/README.md for the contract.
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile, execFileSync, spawn } = require('child_process');
const { TranscriptWatcher, projectDir } = require('./transcript');
const PR = require('./providers');
const HR = require('../headroom');
const CN = require('./connectors');
const ST = require('./stream');
const crypto = require('crypto');

// The CLI binary, without a shell (a shell would drop the empty arguments): claude.exe next to the npm shim, or on PATH
function findClaude() {
  try {
    const out = execFileSync('where', ['claude'], { encoding: 'utf8', windowsHide: true }).split(/\r?\n/).filter(Boolean);
    for (const p of out) {
      if (/\.exe$/i.test(p)) return p;
      const exe = path.join(path.dirname(p), 'node_modules', '@anthropic-ai', 'claude-code', 'bin', 'claude.exe');
      if (fs.existsSync(exe)) return exe;
    }
  } catch {}
  return null;
}

const PROXY_PORT = 8787;
// The Headroom proxy only when settings ask for it ("proxy": true in this harness's options). Measured on 19-21 Nov 2026
// over 946 requests: it removed 2.6% of the tokens and added a second or more to one call in ten (up to 8 s, once 5.4 s
// to save 353 tokens); a spoken answer takes several calls, so it cost more in waiting than it saved.
// Tools a voice session never uses, removed so their definitions are not sent with every call: they cost ~21k tokens
// a call (Artifact alone ~15k), re-read on every step of every turn. Measured over 123 sessions: AskUserQuestion
// blocks a voice session (nobody clicks), the others were used once (Artifact) or never.
// Workflow too (14 Dec 2026): not used once in the 737 tool calls of the week before, ~1.7k tokens on every step.
// And the built-ins that are loaded on demand and never were (14 Dec 2026): none of them called in that week. Timed work
// is his schedule's (config/schedule.json), worktrees are change.py's, and nobody reads a notification from a session.
const UNUSED_TOOLS = ['AskUserQuestion', 'Artifact', 'SendFeedback', 'ScheduleWakeup', 'ReportFindings', 'ListAgents', 'Workflow',
  'CronCreate', 'CronDelete', 'CronList', 'DesignSync', 'EnterWorktree', 'ExitWorktree', 'NotebookEdit', 'PushNotification', 'RemoteTrigger', 'McpTaskCheck'];
// ToolSearch: connector tools (Gmail, Calendar) are deferred and only load through it. Left out of this list on 10 Dec
// 2026, routines then found "no Gmail connector loaded" and reported a quiet inbox.
const SIDE_TOOLS = ['Read', 'Write', 'Edit', 'Glob', 'Grep', 'WebFetch', 'WebSearch', 'Bash', 'PowerShell', 'Skill', 'Agent', 'TodoWrite', 'ToolSearch'];
const label = 'Claude Code';

// options he can switch to inside this harness: its providers
function describe(J) {
  const want = J.of('claude-code').provider || 'claude';
  return PR.list(J).map((p) => ({ id: p.id, label: p.label, aliases: p.aliases, active: p.id === want, available: p.available, why: p.why }));
}
function choose(J, id) {
  const p = PR.get(J, id);
  if (!p) return false;
  const o = J.of('claude-code');
  if (o.provider === id) return false;
  o.provider = id;
  return true;
}

// Never, whatever is said: keys and credentials, the global Claude settings, wiping a disk
const DENY = [
  // (an Edit rule covers Write too: Claude Code warns that Write(...) deny rules never match)
  'Edit(~/.ssh/**)', 'Edit(~/.aws/**)', 'Edit(~/.gnupg/**)', 'Edit(~/.claude/settings.json)', 'Edit(~/.claude/settings.local.json)', 'Edit(~/.claude/.credentials.json)',
  // (a server named in these starts with the next session, as a program with all their rights)
  'Edit(~/.claude.json)', 'Edit(~/.mcp.json)',
  'Bash(rm -rf /:*)', 'Bash(rm -rf ~:*)', 'Bash(rm -rf C:/:*)', 'Bash(diskpart:*)', 'Bash(format:*)',
  'PowerShell(Format-Volume:*)', 'PowerShell(Clear-Disk:*)', 'PowerShell(diskpart:*)',
];
// Their keys and what the brain keeps locked: closed to reading and searching in the conversation too. (A rule and not the guard,
// which would start a Python before every file it reads. Tried: it holds for Read, and Grep and Glob leave such files out.)
const shut = (J) => [...(J.P.SHARED ? [`${J.P.fwd(path.resolve(J.P.brainSettings()))}/locked/**`] : []), `${J.P.fwd(path.resolve(J.P.CONFIG))}/keys.json`].map((f) => `Read(${f})`);
// "personal": true in this harness's options brings the person's own Claude Code setup (settings, skills, plugins,
// instructions) into Assistant's session, as before 23 Nov 2026. Also used by itself when a session will not start without it.
// What this run of the app has learnt about starting sessions. It lives with the app, not in one session object (a new
// one is made for every start: a counter kept there never got past one) and not in his settings (a fallback taken
// once would be saved and stick for good).
const run = (J) => (J._ccRun = J._ccRun || { personalFallback: false, noStream: false, streamFails: 0, pid: 0 });
const personal = (J) => J.of('claude-code').personal === true || run(J).personalFallback;
// the session about to be started is the streaming one ("stream": true in this harness's options, and it stays up:
// the same question as `streaming` in create(), asked where the hooks are written)
const streams = (J) => J.of('claude-code').stream === true && !run(J).noStream;
// the tools progress.py leaves out of the action log (its own list: tests/cases/progress_hook_for_nothing.py compares)
const QUIET_TOOLS = 'Bash|PowerShell|Write|Edit|NotebookEdit|TodoWrite|ToolSearch|Read|Grep|Glob';
// The hooks, for this session only (Claude Code merges --settings into his own settings)
function writeSettings(J) {
  const H = __dirname;
  const ps = (f) => ({ type: 'command', command: 'powershell.exe', args: ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(H, f)] });
  const py = (exe, f) => ({ type: 'command', command: exe, args: [f] });
  const s = { hooks: {
    PreToolUse: [
      // (19 Dec 2026: the web tools too, so that what a turn read from outside is noted: engine/guard/guard_trust.py)
      { matcher: 'Bash|PowerShell|Monitor|Write|Edit|MultiEdit|NotebookEdit|WebFetch|WebSearch', hooks: [py(J.P.PY_STDLIB, path.join(J.P.GUARD, 'guard.py'))] },
      // connector tools that send, answer an invitation, share or delete: asked every time (engine/guard/guard_send.py)
      { matcher: 'mcp__.*', hooks: [py(J.P.PY_STDLIB, path.join(J.P.GUARD, 'guard_send.py'))] },
      // a helper started in the foreground holds the conversation until it returns (7 of 29 in the week before
      // 14 Dec 2026): sent back to be started in the background (foreground.py). This session only: a run beside the
      // conversation (writeSideSettings) keeps nobody waiting.
      { matcher: 'Agent|Task|Bash|PowerShell|Read|Grep|Glob|WebFetch|WebSearch|mcp__.*', hooks: [py(J.P.PY_STDLIB, path.join(H, 'foreground.py'))] },
      // progress.py does two things: it says the line written before a tool call, and it writes the call into the
      // action log unless it is one of QUIET_TOOLS (the guard writes those). What it says is thrown away while the
      // app follows a streaming session's own words (voice/speech.js, /say from a hook), so there it started a
      // Python before every command and file read for nothing: part of the up to 140 ms of hooks before a
      // PowerShell look-up (live benchmark, 14 Dec 2026). A streaming session asks it only for the tools it writes
      // down; the terminal session, where it is what speaks, for every tool as before.
      streams(J) ? { matcher: `^(?!(?:${QUIET_TOOLS})$).*`, hooks: [py(J.P.PY_STDLIB, path.join(H, 'progress.py'))] } : { hooks: [py(J.P.PY_STDLIB, path.join(H, 'progress.py'))] },
    ],
    // the change gate, after an edit: a broken data file or gutted instructions are put back, a broken tool reported
    PostToolUse: [{ matcher: 'Write|Edit|MultiEdit|NotebookEdit', hooks: [{ ...py(J.P.PY_STDLIB, path.join(J.P.GUARD, 'changegate.py')), args: [path.join(J.P.GUARD, 'changegate.py'), 'post'] }] },
      // a site that refuses the page reader is read in their own browser (refused.py). Not for a run beside the conversation, which has none
      { matcher: 'WebFetch', hooks: [py(J.P.PY_STDLIB, path.join(H, 'refused.py'))] }],
  },
  // a second layer behind the guard, enforced by Claude Code itself: things Assistant never does, even with a yes
  permissions: { deny: [...DENY, ...shut(J)] } };
  // The two hooks of the terminal session: the answer read aloud when a turn ends (speak.ps1), and a prompt typed
  // into the terminal hushing the voice, with a chime (ack.py). A streaming session has no terminal to type into and
  // its words are spoken as they are written: what speak.ps1 sends is thrown away there (voice/speech.js, /say from
  // a hook while the harness follows its own output), and ack.py leaves at once on the app's own requests. Yet the
  // session waited for them at the end of every turn: measured over the 384 turns of the week before 14 Dec 2026,
  // 1.33 s at the median and 3.6 s for one turn in ten. So they are given to the terminal session only.
  if (!streams(J)) Object.assign(s.hooks, {
    Stop: [{ hooks: [ps('speak.ps1')] }],
    // (one small Python start, not PowerShell: it runs before every request is taken)
    UserPromptSubmit: [{ hooks: [py(J.P.PYW_STDLIB, path.join(H, 'ack.py'))] }],
  });
  // Only what is his: the session does not carry the person's own Claude Code setup (their instructions file for
  // coding, Claude Code's own memory, which Assistant's brain replaces), and thinks as briefly as a conversation needs.
  // Measured 23 Nov 2026 on a bare session: 32.4k tokens before its first word with the personal setup, 23.3k without.
  if (!personal(J)) {
    const home = J.P.fwd(J.P.HOME);
    Object.assign(s, { claudeMdExcludes: ['**/.claude/CLAUDE.md', `${home}/.claude/CLAUDE.md`, `${home}/CLAUDE.md`, `${home}/CLAUDE.local.md`],
      autoMemoryEnabled: false, effortLevel: J.of('claude-code').effort || 'low', skipDangerousModePermissionPrompt: true });
  }
  const f = path.join(J.P.RUN, 'claude-code-settings.json');
  fs.mkdirSync(J.P.RUN, { recursive: true });
  fs.writeFileSync(f, JSON.stringify(s, null, 2));
  return f;
}
// The same guards for a routine run beside the conversation (mind/side.js), in a file of its own (the sweep of
// leftover sessions looks for the session's file by name): nothing that speaks, acknowledges or shows progress.
function writeSideSettings(J) {
  const py = (f, ...a) => ({ type: 'command', command: J.P.PY_STDLIB, args: [f, ...a] });
  const s = { hooks: {
    PreToolUse: [
      // (what it reads, searches and fetches too: engine/guard/guard_unattended.py keeps it from the app's address and the
      // guards' own files, and from fetching this PC)
      { matcher: 'Bash|PowerShell|Monitor|Write|Edit|MultiEdit|NotebookEdit|Read|Glob|Grep|WebFetch', hooks: [py(path.join(J.P.GUARD, 'guard.py'))] },
      { matcher: 'mcp__.*', hooks: [py(path.join(J.P.GUARD, 'guard_send.py'))] },
    ],
    PostToolUse: [{ matcher: 'Write|Edit|MultiEdit|NotebookEdit', hooks: [py(path.join(J.P.GUARD, 'changegate.py'), 'post')] }],
  }, permissions: { deny: [...DENY, ...shut(J)] } };
  if (!personal(J)) {
    const home = J.P.fwd(J.P.HOME);
    Object.assign(s, { claudeMdExcludes: ['**/.claude/CLAUDE.md', `${home}/.claude/CLAUDE.md`, `${home}/CLAUDE.md`, `${home}/CLAUDE.local.md`],
      autoMemoryEnabled: false, effortLevel: J.of('claude-code').effort || 'low', skipDangerousModePermissionPrompt: true });
  }
  const f = path.join(J.P.RUN, 'routine-guards.json');
  fs.mkdirSync(J.P.RUN, { recursive: true });
  fs.writeFileSync(f, JSON.stringify(s, null, 2));
  return f;
}
// what `claude auth status` printed: true, false (also for a login whose end has passed), or null when it cannot be told
function loggedIn(out, now = Date.now()) {
  let o = null; try { o = JSON.parse(out); } catch {}
  if (!o || typeof o.loggedIn !== 'boolean') return null;
  return o.loggedIn && !(o.authMethod === 'claude.ai' && Date.parse(o.loginExpiresAt) < now);
}
// what a finished side run printed (stream-json, one object a line) -> { ok, text, calls, tokens, usd, tools, why }
function sideResult(out, code) {
  let calls = 0, tokens = 0, last = null, kind = '', failText = '';
  // (15 Dec 2026: and in its parts, as the conversation's are: stream.js, usageParts)
  const parts = { input: 0, cache_read: 0, cache_write: 0, output: 0 };
  const seen = new Set(), tools = new Set();
  for (const l of String(out || '').split(/\r?\n/)) {
    if (!l.startsWith('{')) continue;
    let m; try { m = JSON.parse(l); } catch { continue; }
    if (m.type === 'assistant' && m.message && Array.isArray(m.message.content)) for (const b of m.message.content) if (b && b.type === 'tool_use') tools.add(String(b.name));
    if (m.type === 'assistant' && m.message && m.message.usage) {
      // one step of the model is printed once per piece of its answer (its words, each tool call), every time with
      // the whole step's usage: counted once (3 Dec 2026: a run of two steps was metered as six, 329,000 tokens)
      const id = m.message.id;
      if (id && seen.has(id)) continue;
      if (id) seen.add(id);
      // (a message that only says the session could not work, a login run out: not a step of the model)
      const fk = ST.failKind(m);
      if (fk) { kind = fk; failText = ST.textOf(m); continue; }
      if (!m.parent_tool_use_id) calls++;                        // (its own helper's steps, if it started one, are read but are not its calls)
      tokens += ST.usageTokens(m.message.usage);
      const p = ST.usageParts(m.message.usage); for (const k of Object.keys(parts)) parts[k] += p[k];
    }
    if (m.type === 'result') last = m;
  }
  if (!last) return { ok: false, started: calls > 0, calls, tokens, parts, why: failText || `no result (exit code ${code})`, ...(kind ? { kind } : {}) };
  // (a step is printed with what it had written at its first moment; the run's own last line has what it wrote in
  // all, where it says so: the larger of the two, never less than was counted)
  const wrote = last.usage && last.usage.output_tokens;
  if (Number.isFinite(wrote) && wrote > parts.output) parts.output = wrote;
  const usd = Number.isFinite(last.total_cost_usd) ? last.total_cost_usd : undefined;
  if (last.is_error) return { ok: false, started: true, calls, tokens, parts, usd, why: String(last.result || failText || last.subtype || 'it failed'), ...(kind ? { kind } : {}) };
  return { ok: true, text: String(last.result || ''), calls, tokens, parts, usd, tools: [...tools] };
}

// Assistant's skills (his brain's and his abilities') as a Claude Code plugin, so this session sees them and his other sessions do not
function writeSkillsPlugin(J) {
  const dir = path.join(J.P.RUN, 'claude-code-plugin');
  fs.mkdirSync(path.join(dir, '.claude-plugin'), { recursive: true });
  fs.writeFileSync(path.join(dir, '.claude-plugin', 'plugin.json'), JSON.stringify({ name: 'assistant', description: "Assistant's own skills", version: '1.0.0' }, null, 2));
  // one link per skill (his own, and those of his enabled abilities), never a copy: a copy would go stale and his
  // edits would land in it
  const sk = path.join(dir, 'skills');
  try {
    try { if (fs.lstatSync(sk).isSymbolicLink() || !fs.lstatSync(sk).isDirectory()) fs.rmSync(sk, { recursive: true, force: true }); } catch {}
    fs.mkdirSync(sk, { recursive: true });
    const want = new Map(J.abilities.allSkills().map((s) => [s.name, s.dir]));
    for (const name of fs.readdirSync(sk)) {
      let to = null; try { to = path.resolve(fs.readlinkSync(path.join(sk, name))); } catch {}
      // a link whose skill moved is dangling: it looks absent to existsSync but still blocks a new link, so unlink it
      if (!want.has(name) || to !== path.resolve(want.get(name))) { try { fs.unlinkSync(path.join(sk, name)); } catch { fs.rmSync(path.join(sk, name), { recursive: true, force: true }); } }
    }
    const there = (p) => { try { fs.lstatSync(p); return true; } catch { return false; } };
    for (const [name, d] of want) if (!there(path.join(sk, name))) fs.symlinkSync(d, path.join(sk, name), 'junction');
  } catch (e) { J.log(`skills plugin: ${e.message}`); }
  return dir;
}

function create(J) {
  const pty = J.require('node-pty');
  const opts = () => J.of('claude-code');
  const useProxy = () => opts().proxy === true;
  const exe = findClaude();
  let term = null, ready = false, runningOn = null, note = '', direct = false;
  // the streaming session (stream.js), when settings ask for it: "stream": true in this harness's options
  let stream = null, streamLog = null;
  const streaming = () => opts().stream === true && !run(J).noStream;
  const proxy = { up: false, downSince: 0, upSince: 0, restartAt: null };
  const watcher = new TranscriptWatcher({ dir: projectDir(J.P.HOME), log: J.log, onEvent: (ev) => J.emit('harness', ev) });
  // his connectors: only the ones he uses ride along (connectors.js)
  const CFILE = J.P.data('connectors.json');
  let conn = null, off = [];
  function connectors() {
    if (!conn) {
      const fresh = !fs.existsSync(CFILE);
      conn = CN.load(CFILE);
      // once: what the past sessions say. The connectors found there were on the account before today, so they are
      // judged by their use alone (the two weeks of grace are for one he adds from now on)
      if (fresh) { CN.scan(projectDir(J.P.HOME), conn, { limit: 80, uses: true, tools: true }); for (const k of Object.keys(conn.seen)) conn.seen[k] = 0; }
      // once: which tools he uses again and again, from the last sessions (from then on they are counted as they are used)
      else if (!Object.keys(conn.tools || {}).length) { const t = { seen: {}, used: {}, tools: {} }; CN.scan(projectDir(J.P.HOME), t, { limit: 80, uses: true, tools: true }); conn.tools = t.tools; }
    }
    CN.scan(projectDir(J.P.HOME), conn, { limit: 3 });
    CN.save(CFILE, conn);
    return conn;
  }
  // (the app's events are listened to once, whichever session is the current one: a session is created per restart)
  const mine = { tool: null, turnEnd: null };
  J._cc = mine;
  if (!J._ccOnce) { J._ccOnce = true; J.on('harness', (ev) => J._cc && J._cc.tool(ev)); J.on('turn:end', () => J._cc && J._cc.turnEnd()); J.on('cancelled', () => J._cc && J._cc.cancel && J._cc.cancel()); }
  const used = (tool, talk = true) => {       // (talk: used in the conversation, so it counts for what a session loads first)
    const sv = CN.serverOf(tool);
    if (sv && conn) { const was = conn.used[sv] || 0; conn.used[sv] = Date.now(); if (!conn.seen[sv]) conn.seen[sv] = Date.now(); if (talk) CN.count(conn, tool); if (Date.now() - was > 3600e3) CN.save(CFILE, conn); }
  };
  mine.tool = (ev) => { if (ev.k === 'tool') used(ev.name); };
  let pendingSwitch = null;
  if (J.route) J.route('/connector', (req, res, url) => {
    const c = url.searchParams.get('c'), name = url.searchParams.get('name') || '';
    const say = (t) => res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' }).end(t);
    if (!['list', 'new', 'on', 'off'].includes(c)) return say('Usage: connectors.py list | new | on NAME | off NAME');
    if (c === 'new') { if (Date.now() - (J._newConnectorAt || 0) < 10 * 60e3) return say('Your session has just started again for this. Is its tool not there, then it is not connected on their account: say so, and do not run this again.'); J._newConnectorAt = Date.now(); pendingSwitch = 'a new one'; return say('Your session starts again by itself in a moment, and this request is asked once more. Say only that you are having a look at it, and end your turn. Is its tool not there then, say so: do not connect it again.'); }
    const st = connectors(), cfg = CN.sane(opts().connectors);
    if (c === 'list') { const p = CN.plan(st, cfg); return say(`On: ${p.on.map(CN.label).join(', ') || 'none'}. Left out: ${p.off.map(CN.label).join(', ') || 'none'}.`); }
    const on = c === 'on';
    // (two connectors can be called the same: switching on means the one that is off, switching off the one that is on)
    const hit = CN.find(st, name, (sv) => off.includes(sv) === on);
    if (!hit) return say(`No connector called "${name}" on this account. There are: ${Object.keys(st.seen).map(CN.label).join(', ') || 'none'}.`);
    if (hit.ambiguous) return say(`"${name}" could be ${hit.ambiguous.map(CN.label).join(' or ')}: ask which, then use that name.`);
    const sv = hit.server;
    if (!on && CN.ALWAYS.has(sv)) return say(`${CN.label(sv)} is how you use the browser: it is never left out.`);
    opts().connectors = CN.choose(cfg, sv, on, st); J.save(); if (J.tellBrain) J.tellBrain();
    J.log(`connector ${sv}: ${on ? 'on' : 'off'}`);
    if (on && off.includes(sv)) { pendingSwitch = sv; return say(`${CN.label(sv)} is being switched on: your session restarts by itself in a moment and this request is asked again. Say only that you are switching it on, and end your turn.`); }
    if (!on && pendingSwitch === sv) pendingSwitch = null;
    say(on ? `${CN.label(sv)} is on.` : `${CN.label(sv)} is left out from the next session on.`);
  });
  mine.cancel = () => { pendingSwitch = null; };       // he said stop: the switch stays chosen, but nothing is asked again
  mine.turnEnd = (() => {
    if (!pendingSwitch || !(term || stream)) return;
    const sv = pendingSwitch; pendingSwitch = null;
    J.retryLastRequest(); J.restartHarness(`connector ${CN.label(sv)} switched on`);
  });
  const poll = setInterval(() => { try { watcher.poll(); } catch (e) { J.log(`transcript error ${e.message}`); } }, 150);

  // the connector tools he uses regularly, named so the session loads them together, early (connectors.js usual())
  function usualTools() {
    let u = []; try { u = conn ? CN.usual(conn, off) : []; } catch {}
    return u.length >= 2 ? `\n\nTOOLS YOU USUALLY NEED\n- The first time in a session you load any connector tool, load all of these in that same ToolSearch call, with whatever else the task needs: select:${u.join(',')}. They are the ones ${J.P.person().he} use${J.P.person().s} again and again. One load early costs little; a load later sends the whole conversation again, so never load them one family at a time.` : '';
  }
  // the provider in use: the chosen one if it is set up, otherwise his Claude plan
  function provider() {
    const p = PR.get(J, opts().provider || 'claude');
    return p && p.available ? p : PR.get(J, 'claude');
  }

  async function start({ cols, rows }) {
    const startCalled = Date.now();
    if (!exe) throw new Error('Claude Code is not installed (claude was not found)');
    const p = provider(); runningOn = p.id;
    note = p.webSearch ? '' : `[Note: this session runs on ${p.label}. The WebSearch tool does not work here: for anything online use the WebFetch tool, or Chrome.]`;
    let env = { ...process.env, ASSISTANT: '1', NOTSKYNET_HUD: '1', ...J.P.env() };
    delete env.ANTHROPIC_BASE_URL; delete env.ANTHROPIC_AUTH_TOKEN;
    // a Claude Code started from inside another one (Assistant restarted by a Claude session) would think it is a
    // sub-session and keep no session log, which is how Assistant follows it: it must be a session of its own
    for (const k of Object.keys(env)) if (/^(?:CLAUDECODE|CLAUDE_CODE_(?:CHILD_SESSION|ENTRYPOINT|SSE_PORT|SESSION_ID|PARENT.*))$/.test(k)) delete env[k];
    if (p.isClaude && !direct && useProxy()) {
      const url = await HR.ensure({ port: PROXY_PORT, log: J.log });
      if (url) env.ANTHROPIC_BASE_URL = url;
    }
    env = { ...env, ...PR.env(p) };
    if (!p.isClaude) J.log(`session on ${p.label}`);
    try { execFileSync(J.P.PY, [path.join(__dirname, 'trust.py'), J.P.HOME], { windowsHide: true, timeout: 10000 }); } catch {}
    // (the connectors only on his own Claude account: another provider has none)
    try { off = p.isClaude ? CN.plan(connectors(), CN.sane(opts().connectors)).off : []; } catch (e) { off = []; J.log(`connectors: ${e.message}`); }
    if (off.length) J.log(`connectors left out (not used in a month): ${off.map(CN.label).join(', ')}`);
    const sid = crypto.randomUUID();
    const args = ['--model', opts().model || 'sonnet', '--dangerously-skip-permissions', '--settings', writeSettings(J),
      '--append-system-prompt-file', J.writePrompt('claude-code', self.promptAddendum()), '--disallowedTools', [...UNUSED_TOOLS, ...off.map((sv) => `mcp__${sv}`)].join(','),
      '--session-id', sid];
    if (!personal(J)) args.push('--setting-sources', 'project,local');
    if (J.abilities.allSkills().length) args.push('--plugin-dir', writeSkillsPlugin(J));
    for (const a of opts().extraArgs || []) args.push(String(a));
    watcher.reset(); watcher.prefer = path.join(projectDir(J.P.HOME), `${sid}.jsonl`);
    if (streaming()) {
      const began = Date.now();
      // A command that takes longer than this goes on in the background by itself, and he is told when it ends (26 Dec
      // 2026: a clean-up held the conversation for minutes, "what are you doing?" with it; that he should hand such work
      // over was only asked of him). Tried with both shells: moved, reported, and the mind called when it is done.
      env.BASH_DEFAULT_TIMEOUT_MS = env.BASH_MAX_TIMEOUT_MS = '15000';
      const s = new ST.StreamSession({ exe, args: [...ST.STREAM_ARGS, ...args], env, cwd: J.P.HOME, log: J.log,
        onEvent: (ev) => J.emit('harness', ev), onOut: (t) => J.termOut(t),
        onExit: (code) => {
          if (stream !== s) return;
          stream = null;
          // it will not stay up: back to the terminal session, said in the repair record, so he is never left without a mind
          if (!run(J).stopping && Date.now() - began < 20000 && ++run(J).streamFails >= 2) {
            run(J).noStream = true;
            J.healer.incident('session', `the streaming session stopped at once, twice (exit code ${code})`, 'back to the terminal session');
          }
          J.harnessExited(`Claude Code exited (${code})`, self);
        } });
      stream = s; streamLog = watcher.prefer; ready = false;
      s.start();
      run(J).pid = s.p ? s.p.pid : 0; run(J).stopping = false;
      J.log(`claude started as a streaming session (${Math.round((Date.now() - startCalled) / 100) / 10} s after the session was asked for)`);
      setTimeout(() => { if (stream === s && s.alive() && !ready) { ready = true; J.harnessReady(self); } }, 1500);
      setTimeout(() => { if (stream === s && s.alive()) run(J).streamFails = 0; }, 25000);       // it stayed up
      return;
    }
    // (this session's log looks like one of theirs: the brain that learns from those is told which are his, app/features/sources/tools/claude_code.py)
    try { const f = J.P.data('own-sessions.txt'); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.appendFileSync(f, `${sid}\n`); } catch {}
    term = pty.spawn(exe, args, { name: 'xterm-256color', cols, rows, cwd: J.P.HOME, env });
    const mine = term, spawnedAt = Date.now();
    run(J).pid = term.pid; run(J).stopping = false;
    J.log(`claude started (${Math.round((spawnedAt - startCalled) / 100) / 10} s after the session was asked for)`);
    let seen = '', answered = false, promptSeen = 0, allOut = '';
    // Without the personal setup Claude Code may stop at a question his settings used to answer (a confirmation
    // screen). Its list of choices draws the same pointer as the prompt, so the screen is looked at for the question
    // itself, and a session showing it is never taken for ready: it is started again with the personal setup, for
    // this run of the app, and the repair record says so.
    const asking = () => /Yes, I accept|No, exit/i.test(allOut.replace(/\x1b\[[0-9;?]*[A-Za-z]/g, ' '));
    let fellBack = false;
    const fallBack = () => {
      if (fellBack || ready || term !== mine || personal(J)) return;
      fellBack = true; run(J).personalFallback = true;
      J.healer.incident('session', 'Claude Code asked a question at start without the personal setup', 'started it with the personal setup instead (until the app restarts)');
      J.restartHarness('needs the personal setup');
    };
    setTimeout(() => { if (!ready && term === mine) J.log(`session ready by the 20 s fallback: its prompt was not recognised (markers seen: ${JSON.stringify([...new Set(allOut.match(/❯|›|⏵⏵|shift\+tab|for shortcuts|bypass|│ >|> /g) || [])])}, ${allOut.length} chars)`); markReady(mine); }, 20000);
    mine.onData((d) => {
      J.termOut(d);
      if (!ready && allOut.length < 200000) allOut += d;     // for the fallback's log line: what it showed instead
      if (!ready && asking()) { setTimeout(fallBack, 1500); return; }
      if (!ready && !promptSeen && /❯|│ >|\? for shortcuts|⏵⏵|shift\+tab to cycle/.test(d)) { promptSeen = Date.now(); setTimeout(() => { if (asking()) return; J.log(`claude prompt after ${Math.round((promptSeen - spawnedAt) / 100) / 10} s`); markReady(mine); }, 800); }
      // "do you trust this folder" (trust.py usually prevents it): accept it once
      if (!answered && seen.length < 20000) {
        seen += d.replace(/\x1b\[[0-9;?]*[A-Za-z]/g, '');
        if (/trust (?:the files in )?this (?:folder|directory)|Do you trust/i.test(seen)) { answered = true; J.log('trust prompt detected: accepting'); setTimeout(() => { if (term === mine) mine.write('\r'); }, 400); }
      }
    });
    mine.onExit(() => { if (term !== mine) return; term = null; J.harnessExited('Claude Code exited', self); });
  }
  function markReady(t) { if (t !== term || ready) return; ready = true; J.harnessReady(self); }

  function stop() {
    clearInterval(poll);
    run(J).stopping = true;
    if (stream) { const s = stream; stream = null; s.stop(); return; }
    if (!term) return;
    const pid = term.pid; term = null;
    execFile('taskkill', ['/F', '/T', '/PID', String(pid)], () => {});   // the whole tree: claude and anything it started
  }
  // Only one session may run: a leftover from a restart whose kill did not take is closed
  function sweep() {
    // (only sessions: another claude.exe of the app's, if any, is started without this harness's settings file)
    const ps = `Get-CimInstance Win32_Process -Filter "ParentProcessId=${process.pid}" | Where-Object { $_.Name -eq 'claude.exe' -and $_.CommandLine -like '*claude-code-settings.json*' } | ForEach-Object { $_.ProcessId }`;
    execFile('powershell.exe', ['-NoProfile', '-Command', ps], { windowsHide: true, timeout: 15000 }, (err, out) => {
      if (err) return;
      // the session that is current for the APP (this object may be an old one whose timer is still running:
      // 23 Nov 2026, every restart had its new session closed as a "leftover" by the old object's sweep)
      const keep = run(J).pid || -1;
      for (const id of String(out).split(/\s+/).map(Number).filter((n) => n && n !== keep)) { J.log(`closing a leftover session ${id}`); execFile('taskkill', ['/F', '/T', '/PID', String(id)], () => {}); }
    });
  }
  const sweepTimer = setInterval(sweep, 60000);

  function send(text, words) {
    if (stream) {
      if (note) { text = `${note} ${text}`; note = ''; }
      // it would not take the request (its input is closed): asked again of a fresh session, never lost
      if (!stream.send(text, words)) { J.queueRequest(text); J.restartHarness('the session would not take a request'); }
      return;
    }
    watcher.expect(String(text).replace(/[\x00-\x1f\x7f]/g, ' '));
    if (note) { text = `${note} ${text}`; note = ''; }
    // bracketed paste, so the words land in the prompt as typed text, then Enter
    term.write(`\x1b[200~${text.replace(/[\x00-\x1f\x7f]/g, ' ')}\x1b[201~`);
    setTimeout(() => { if (term) term.write('\r'); }, 200);
  }

  // A usage limit on the provider in use: he says when it resets and stays where he is (no automatic switching)
  // 15 Dec 2026: "out until" was known here only, and only changed the words: the schedule kept sending routines
  // into the limit, and "is still out until" was said for every turn that failed, the ones nobody asked for too.
  // The limit is now the app's to know (features/models/usage.js, J.usage): everything that starts work by itself asks there.
  // What is said: for a request of theirs one line, at once (the first of a limit says it was reached, a later one
  // that it still is: someone who asks is never left in silence); for a turn nobody asked for (o.asked === false:
  // a routine, a helper's report), nothing.
  let outUntil = 0;
  function handleError(text, kind, o = {}) {
    if (kind && kind !== 'limit' && kind !== 'unknown') return false;
    if (!PR.isLimit(text)) return false;
    const from = PR.get(J, runningOn) || PR.get(J, 'claude');
    const until = PR.resetAt(text);
    const U = J.usage && typeof J.usage.limit === 'function' ? J.usage : null;
    const was = U ? U.limit(until, { from: 'failure' }) : { first: !(outUntil > Date.now()), told: outUntil > Date.now(), until, known: !!until };
    outUntil = was.until || Date.now() + 3600e3;
    // (26 Dec 2026: a monthly spend limit names no time, and "until about" an hour on was said, which was false)
    const when = was.known === false ? '' : new Date(outUntil).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
    if (was.first) { J.log(`${from.label} usage limit reached (${String(text).slice(0, 100)}); ${when ? `back about ${when}` : 'it does not say until when'}`); J.healer.incident('model', `${from.label} hit its usage limit`, when ? `waiting until ${when}` : 'waiting, the end is not known', { repair: false }); }
    if (o.asked === false) return true;
    J.say(!when ? (was.told ? `${from.label} is still at its usage limit, and I don't know when that ends.` : `${from.label} has hit its usage limit, and it doesn't say until when.`)
      : was.told ? `${from.label} is still out until about ${when}.` : `${from.label} has hit its usage limit until about ${when}.`, { interrupt: false });
    if (U) U.markTold();
    return true;
  }
  function errorLine(e) {
    e = String(e || ''); const who = (PR.get(J, runningOn) || {}).label || 'Claude';
    if (/credits|max_tokens|insufficient|quota|billing|payment|spend limit/i.test(e)) return `${who} needs credits I don't have. The limit resets later.`;
    if (/rate.?limit|429|overloaded|too many requests/i.test(e)) return `${who} is overloaded right now. Give it a minute and ask again.`;
    return `I can't reach ${who} right now. Give it a minute and ask again.`;
  }

  // self-healing: the proxy (Claude only)
  function watch(now) {
    if (!useProxy() || runningOn !== 'claude' || !term || now - (J.harnessStartedAt ? J.harnessStartedAt() : 0) < 120000) return;
    if (proxy.up) { proxy.downSince = 0; proxy.upSince = proxy.upSince || now; } else { proxy.upSince = 0; proxy.downSince = proxy.downSince || now; }
    const act = HR.action({ up: proxy.up, downFor: proxy.downSince ? now - proxy.downSince : 0, upFor: proxy.upSince ? now - proxy.upSince : 0,
      triedRestartAgo: proxy.restartAt == null ? null : now - proxy.restartAt, direct, idle: J.idle() });
    if (act === 'restart') { proxy.restartAt = now; J.healer.incident('proxy', 'the Headroom proxy is not answering', 'restarted it with the session'); J.restartHarness('proxy down'); }
    else if (act === 'direct') { direct = true; J.healer.incident('proxy', 'the Headroom proxy is still down', 'talking to Claude directly until it is back', { tell: 'The Headroom proxy is down, so I am talking to Claude directly for now.' }); J.restartHarness('proxy still down: direct'); }
    else if (act === 'back') { direct = false; proxy.restartAt = null; J.healer.incident('proxy', 'the Headroom proxy is healthy again', 'back through the proxy'); J.restartHarness('proxy back'); }
  }
  let stats = { up: false };
  const statTimer = setInterval(async () => {
    if (!useProxy()) { proxy.up = false; return; }
    stats = await HR.stats(PROXY_PORT);
    if (stats.up !== proxy.up) J.log(`Headroom proxy ${stats.up ? 'answering' : `not answering (${stats.why || '?'})`}`);
    proxy.up = stats.up;
  }, 5000);

  // One routine, beside the conversation (mind/side.js): its own process, no conversation, no record of its own in
  // the sessions folder (so it is never taken for the session), the same guards, and nobody to answer it.
  // lean: the tools it is not given (default: those a walled routine never needs). self: a run started for a change
  // to himself (mind/workers.js): its memory is open, so it is given no web and no connector
  // (NOTSKYNET_SELF, read by the guard).
  function side({ text, promptFile, model, wall, timeoutMs, onDone, env: more, onData, lean: leanOpt, self: selfRun }) {
    if (!exe) return null;
    const p = provider();
    let env = { ...process.env, ASSISTANT: '1', NOTSKYNET_UNATTENDED: '1', ...J.P.env() };
    if (wall) env.NOTSKYNET_WALL = '1'; else delete env.NOTSKYNET_WALL;
    delete env.NOTSKYNET_WORKER; delete env.NOTSKYNET_SELF; delete env.NOTSKYNET_KEY;      // (the key: nobody attends this run, engine/run/server.js)
    if (!wall) env.NOTSKYNET_SELF = '1';                           // (a routine with its memory open reads only his own logs: side.js)
    delete env.ANTHROPIC_BASE_URL; delete env.ANTHROPIC_AUTH_TOKEN; delete env.NOTSKYNET_HUD;
    for (const k of Object.keys(env)) if (/^(?:CLAUDECODE|CLAUDE_CODE_(?:CHILD_SESSION|ENTRYPOINT|SSE_PORT|SESSION_ID|PARENT.*))$/.test(k)) delete env[k];
    env = { ...env, ...PR.env(p), ...(more || {}) };
    delete env.NOTSKYNET_KEY;       // (more: a worker's own places, mind/workers.js)
    delete env.NOTSKYNET_SIGN_PUB;  // (nor the key that checks their words: no line of the record is a yes for it, engine/guard/consent.py)
    // A walled routine is the helper and has its skill in its request (mind/side.js): it needs neither the tool that
    // starts helpers, nor the one that loads skills (with their list), nor a second shell. Measured 3 Dec 2026 on a
    // bare run: PowerShell 3,900 tokens, Agent 2,600, Skill and the list of his skills 5,400, on every step.
    const lean = Array.isArray(leanOpt) ? leanOpt : wall ? ['PowerShell', 'Agent', 'Skill'] : [];
    // Nobody attends it: the browser and the screen are the conversation's (10 Dec 2026: nothing but the routine's
    // own words kept a side run from clicking Send in a signed-in page).
    const never = ['mcp__claude-in-chrome', 'mcp__computer-use', ...(selfRun ? ['WebFetch', 'WebSearch'] : [])];     // (and no connector at all: engine/guard/guard_send.py)
    // (what is switched off now, not what was when the conversation began: one switch, and it counts for the next routine too)
    const gone = p.isClaude ? CN.plan(conn || CN.load(CFILE), CN.sane(opts().connectors)).off : [];
    const args = ['-p', '--output-format', 'stream-json', '--verbose', '--no-session-persistence',
      '--model', model || opts().routineModel || opts().model || 'sonnet', '--dangerously-skip-permissions', '--settings', writeSideSettings(J),
      '--append-system-prompt-file', promptFile, '--disallowedTools', [...new Set([...UNUSED_TOOLS, ...lean, ...never, ...gone.map((sv) => `mcp__${sv}`)])].join(',')];
    // Its tools are named, not what is left after taking some away: 10 Dec 2026, Monitor (a shell no hook saw),
    // Workflow (helpers again) and the Cron tools were all there because nobody had listed them.
    args.push('--tools', SIDE_TOOLS.filter((t) => !lean.includes(t) && !never.includes(t)).join(','));
    if (!personal(J)) args.push('--setting-sources', 'project,local');
    if (!lean.includes('Skill') && J.abilities.allSkills().length) args.push('--plugin-dir', writeSkillsPlugin(J));
    let child, out = '', tail = '', err = '', over = false, finished = false;
    try { child = spawn(exe, args, { cwd: J.P.HOME, env, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] }); } catch (e) { J.log(`side: ${e.message}`); return null; }
    const kill = () => { if (child.pid) execFile('taskkill', ['/F', '/T', '/PID', String(child.pid)], () => {}); };
    const timer = setTimeout(() => { over = true; kill(); }, Math.max(60e3, timeoutMs || 15 * 60e3));
    // (whole characters, and the end of the output is always kept: past 40 MB the result line, which comes last, was
    // dropped, and a job that had finished was reported as failed)
    child.stdout.setEncoding('utf8');
    child.stdout.on('data', (d) => { if (out.length < 40e6) out += d; else tail = (tail + d).slice(-2e6); if (onData) { try { onData(String(d)); } catch {} } });
    child.stderr.on('data', (d) => { if (err.length < 4000) err += d; });
    child.on('error', (e) => { if (finished) return; finished = true; clearTimeout(timer); onDone({ ok: false, started: false, why: e.message }); });
    const end = (code) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      const r = sideResult(tail ? out + String.fromCharCode(10) + tail : out, code);
      for (const t of r.tools || []) if (/^mcp__/.test(t) && CN.own(CN.serverOf(t))) used(t, false);        // (what only a routine uses is used)
      if (over) { r.ok = false; r.started = true; r.why = `stopped after ${Math.round((timeoutMs || 15 * 60e3) / 60e3)} minutes, unfinished`; }
      else if (!r.ok && !r.started && err.trim()) r.why = `${r.why}: ${err.trim().split(/\r?\n/).pop().slice(0, 160)}`;
      onDone(r);
    };
    child.on('close', end);
    // (something it started may outlive it holding its output open: then 'close' never comes and the run stayed
    // "working" for good)
    child.on('exit', (code) => { const t = setTimeout(() => { if (finished) return; try { child.stdout.destroy(); child.stderr.destroy(); } catch {} end(code); }, 5000); if (t.unref) t.unref(); });
    try { child.stdin.end(text); } catch {}
    return { stop: kill, pid: child.pid };
  }

  // Is there a login to think with? cb(true), cb(false), or cb(null) when it cannot be told or is not needed (another
  // provider has its own key). Asked of Claude Code itself, which looks on this PC only.
  function signedIn(cb) {
    if (!exe || !provider().isClaude) return cb(null);
    const env = { ...process.env }; delete env.ANTHROPIC_BASE_URL; delete env.ANTHROPIC_AUTH_TOKEN;      // (as a session is started)
    execFile(exe, ['auth', 'status'], { cwd: J.P.HOME, env, windowsHide: true, timeout: 20e3, encoding: 'utf8' }, (e, out) => {
      cb(loggedIn(out));
    });
  }

  const self = {
    side,
    start: (a) => start(a).catch((e) => { J.healer.incident('session', `Claude Code did not start: ${e.message}`, 'trying again'); J.harnessExited(e.message, self); }),
    stop: () => { stop(); clearInterval(sweepTimer); clearInterval(statTimer); },
    alive: () => !!term || !!(stream && stream.alive()),
    lastActivity: () => (stream && stream.lastAt) || 0,      // when the streaming session last wrote anything at all (engine/plugs/harness.js: hung)
    send, interrupt: (stop) => { if (stream) stream.interrupt(stop); else if (term) term.write('\x1b'); },          // Escape ends a running turn
    input: (d) => { if (term) term.write(d); },
    resize: (c, r) => { if (term) term.resize(c, r); },
    handleError, errorLine, watch,
    // which connectors were left out, and how to bring one back
    promptAddendum: () => usualTools() + (off.length ? `\n\nCONNECTORS LEFT OUT\n- These connectors of theirs are not in this session because they have not been used for a month (it keeps every request light): ${off.map(CN.label).join(', ')}. If they ask for something one of them does: PY ${J.P.fwd(path.join(__dirname, 'connectors.py'))} on NAME, say in a few words that you are switching it on, and end your turn; your session restarts by itself and the request comes again. "connectors.py list" shows all of them.` : ''),
    // the connected accounts as Settings shows them, and one switched off there, from the next session on (off only)
    accounts: () => (provider().isClaude ? CN.shown(conn || CN.load(CFILE), opts().connectors) : []),
    accountOff: (sv) => {
      const st = conn || CN.load(CFILE);
      if (CN.ALWAYS.has(sv) || !Object.prototype.hasOwnProperty.call(st.seen, sv)) return false;
      opts().connectors = CN.choose(opts().connectors, sv, false, st); J.save(); if (J.tellBrain) J.tellBrain();
      J.log(`connector ${sv}: off (Settings)`);
      if (pendingSwitch === sv) pendingSwitch = null;
      return true;
    },
    options: () => describe(J).map((o) => ({ ...o, active: o.id === runningOn })),
    checks: () => (useProxy() && runningOn === 'claude' && !direct && !proxy.up ? ['the Headroom proxy is not answering'] : []),
    status: () => ({ proxy: stats, provider: runningOn }),
    followsLog: () => (stream ? true : watcher.live()),
    signIn: { to: 'Claude', run: 'claude auth login', needs: 'a paid Claude plan' },
    signedIn,
    transcript: () => (stream ? streamLog : watcher.file || null),          // the session's transcript (its helpers' are next to it: mind/helpers.js)
  };
  return self;
}

// A small session of this harness, for a helper (mind/helpermodel.js fill): a Claude model by its weight, or the one
// named. It is the `claude -p` that features/models/claude-code/minisession.js starts by itself when handed the program.
function mini(J, { weight, model }) {
  const exe = findClaude();
  if (!exe) return null;
  const m = model || (weight === 'full' ? 'sonnet' : 'haiku');
  return { id: `claude:${m}`, label: `Claude Code (${m})`, model: m, exe };
}

module.exports = { id: 'claude-code', label, aliases: ['claude code'], describe, choose, create, mini, providers: PR, findClaude, sideResult, loggedIn, writeSettings };
