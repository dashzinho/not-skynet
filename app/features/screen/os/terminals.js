// The terminals: each a PowerShell in a Windows pseudo console, in a process of its own (shell.js), mostly with Claude
// started in it, carried to the screen over a socket on this computer. They belong to this process, not to the page: a page that is loaded again finds them
// as they were. server.py starts it, reads its port from the first line it prints, and ends it by letting go of stdin.
'use strict';
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const { WebSocketServer } = require('ws');
const { fork } = require('child_process');
const bridge = require('./bridge');
const { Terminal } = require('@xterm/headless');
const { SerializeAddon } = require('@xterm/addon-serialize');
const path = require('path');

if (!process.env.NOTSKYNET_SCREEN) throw new Error('server.py starts this');
const { token: TOKEN, origins: ORIGINS, claude: CLAUDE, assistant: ASSISTANT } = JSON.parse(process.env.NOTSKYNET_SCREEN);
const SCROLLBACK = 5000, FULL = 2e6;            // lines kept for a page that comes back; bytes waiting for a slow page before the program is held
const terms = new Map(), whole = (n, low, high, usual) => (Number.isFinite(n) ? Math.max(low, Math.min(high, Math.trunc(n))) : usual);
let page = null;                                // the one screen the terminals are on: the last to ask
let kept = false;                                // that screen was the assistant's: what runs in it goes on without a screen
let front = null;                               // the terminal in hand, as the page says: the one the assistant is told about
const GIT = [process.env.ProgramFiles, process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'Programs')].filter(Boolean).map((d) => path.join(d, 'Git', 'bin', 'bash.exe'));
const START = {
  claude: () => ['powershell.exe', ['-NoLogo', '-NoExit', '-Command', CLAUDE || 'claude']], powershell: () => ['powershell.exe', ['-NoLogo']], cmd: () => ['cmd.exe', []],
  codex: () => ['powershell.exe', ['-NoLogo', '-NoExit', '-Command', 'codex']], opencode: () => ['powershell.exe', ['-NoLogo', '-NoExit', '-Command', 'opencode']],
  bash: () => { const exe = GIT.find((f) => fs.existsSync(f)); if (!exe) throw new Error('there is no Bash on this computer.'); return [exe, ['--login', '-i']]; },
};

// A Claude here is a person's own, as in any terminal: nothing of ours, and nothing of a Claude this was started from.
function clean(env) {
  const inside = 'CLAUDECODE' in env, out = { COLORTERM: 'truecolor' };
  for (const [k, v] of Object.entries(env)) if (k !== 'NOTSKYNET_SCREEN' && !(inside && /^(CLAUDE|ANTHROPIC_)/i.test(k))) out[k] = v;
  return out;
}

const count = () => process.stdout.write(`open ${terms.size}\n`);               // server.py is not replaced while there are any
const tell = (m) => { if (page) page.send(JSON.stringify(m)); };
// Claude turns a sign at the head of its title while it works. What it prints says nothing: a status line may tick all day.
const AT_WORK = /^[\u25d0-\u25d7\u2800-\u28ff]/;
setInterval(() => { if (kept && terms.size || [...terms.values()].some((t) => AT_WORK.test(t.title))) process.stdout.write('at work\n'); }, 5000).unref();       // server.py stays up for it

function open({ cwd, cols, rows, ref, kind }) {
  let folder = false; try { folder = fs.statSync(cwd).isDirectory(); } catch { /* it is gone */ }
  if (!folder) return tell({ t: 'failed', ref, text: 'That folder is not there any more.' });
  cols = whole(cols, 20, 400, 100); rows = whole(rows, 5, 200, 30);
  if (!Object.hasOwn(START, kind)) kind = 'claude';
  const t = { id: crypto.randomUUID(), cwd, kind, typed: 0, heard: 0, asked: `${cols} ${rows}`, title: '', out: '', held: null, timer: null, started: Date.now() };
  let file, args; try { [file, args] = START[kind](); } catch (e) { return tell({ t: 'failed', ref, text: `The terminal did not start: ${e.message}` }); }
  t.shell = fork(path.join(__dirname, 'shell.js'), [JSON.stringify({ file, args, cwd, cols, rows })], { env: clean(process.env), execArgv: [], stdio: ['ignore', 'ignore', 'ignore', 'ipc'] });
  // xterm has to know what is behind it: when a window grows, Windows draws the screen again and old lines would be lost
  t.screen = new Terminal({ cols, rows, scrollback: SCROLLBACK, allowProposedApi: true, windowsPty: { backend: 'conpty', buildNumber: +os.release().split('.')[2] } }); measure(t.screen); follow(t); t.pack = new SerializeAddon(); t.screen.loadAddon(t.pack);
  t.screen.onTitleChange((title) => { t.title = title.slice(0, 200); });
  const heard = (d) => { t.screen.write(d); t.news = true; t.heard = Date.now(); if (t.held) { t.held.push(d); return; } t.out += d; t.timer ||= setTimeout(() => flush(t), 8); };
  t.shell.on('message', (m) => { if (!terms.has(t.id)) return; if (m.out) heard(m.out); if (m.size) t.screen.write('', () => { if (terms.has(t.id)) t.screen.resize(...m.size); }); });
  const ended = () => { if (!terms.delete(t.id)) return; count(); if (front === t) front = null; if (!t.held) flush(t); tell({ t: 'ended', id: t.id, soon: Date.now() - t.started < 3000 }); t.screen.dispose(); };
  t.shell.on('disconnect', ended).on('error', ended);      // (not 'exit': what it sent last may still be on its way then)
  terms.set(t.id, t); count(); tell({ t: 'opened', ref, id: t.id, cwd });
}
const ask = (t, m) => { if (t.shell.connected) t.shell.send(m, () => {}); };       // (one that has just ended is not told)
// What the copy for a page that comes back leaves out: whether the cursor is hidden, and how the mouse is told.
function follow(t) {
  t.modes = new Map([[25, true]]);
  for (const final of ['h', 'l']) t.screen.parser.registerCsiHandler({ prefix: '?', final }, (params) => { for (const p of params) if (p === 25 || p === 1006 || p === 1016) t.modes.set(p, final === 'h'); return false; });
}
const modes = (t) => [...t.modes].map(([p, on]) => `\x1b[?${p}${on ? 'h' : 'l'}`).join('');
function flush(t) {
  clearTimeout(t.timer); t.timer = null; if (!t.out) return;
  tell({ t: 'out', id: t.id, d: t.out }); t.out = '';
  if (page && page.bufferedAmount > FULL && !t.paused) { t.paused = true; ask(t, { hold: true }); wait(t); }
}
// Another size waits for a short pause in what is printed: Windows draws the screen again for it, and a line on its way is lost.
function fitted(t, late) {
  if (!terms.has(t.id)) return; const size = t.want.join(' '); if (size === t.asked) return;
  if (Date.now() - t.heard < 60 && Date.now() < late) { t.sizing = setTimeout(() => fitted(t, late), 30); return; }
  t.asked = size; ask(t, { size: t.want });                     // the picture here follows once it is done there: what was printed before comes first
}
const wait = (t) => setTimeout(() => { if (!terms.has(t.id)) return; if (page && page.bufferedAmount > FULL / 4) return wait(t); t.paused = false; ask(t, { hold: false }); }, 50);
function end(t) { terms.delete(t.id); count(); if (front === t) front = null; clearTimeout(t.timer); ask(t, { close: true }); t.screen.dispose(); }

// The page gets each terminal as it looks now; what is printed while that is being drawn up follows it.
function show(t, ws) {
  if (t.timer) { clearTimeout(t.timer); t.timer = null; } t.out = ''; const held = t.held = [];
  t.screen.write('', () => {
    if (t.held !== held) return; t.held = null; if (page !== ws || !terms.has(t.id)) return;
    tell({ t: 'term', id: t.id, cwd: t.cwd, kind: t.kind, title: t.title, cols: t.screen.cols, rows: t.screen.rows, screen: t.pack.serialize({ scrollback: SCROLLBACK }) + modes(t) });
    if (held.length) tell({ t: 'out', id: t.id, d: held.join('') });
  });
}

// ---------- the assistant ----------
let told;                                       // the terminal it was last told about; undefined: nothing yet
const him = bridge(ASSISTANT || '', tell, () => { told = undefined; });
// The last lines, each whole: a key that runs over two rows would not be known for one (the app hides them).
function lines(t) {
  const b = t.screen.buffer.active, out = []; let rest = '', runs = false;
  for (let i = b.baseY + t.screen.rows - 1; i >= 0 && out.length < 60; i--) {
    const row = b.getLine(i); if (!row) continue; const l = row.translateToString(!runs) + rest; runs = row.isWrapped; rest = runs ? l : ''; if (!runs && (l || out.length)) out.unshift(l);
  }
  return out;
}
setInterval(() => { if (!him.on() || told === front && !front?.news) return; told = front; if (front) front.news = false; him.send({ t: 'screenlines', lines: front ? lines(front) : [], typed: front ? front.typed : 0 }); }, 1000).unref();

const on = {
  open,
  front: (_, t) => { front = t || null; },
  type({ text, enter }, t) {                    // what the assistant types: text only, no keys
    if (!t || typeof text !== 'string') return; t.typed = Date.now(); ask(t, { in: text.replace(/[\x00-\x08\x0a-\x1f\x7f-\x9f]/g, ' ') });
    if (enter) setTimeout(() => { if (terms.has(t.id)) ask(t, { in: '\r' }); }, 120);         // apart, or a program takes it for a part of the text
  },
  assistant: ({ m }) => him.heard(m),
  in: (m, t) => { if (!t || typeof m.d !== 'string') return; if (!/^\x1b\[[IO]$/.test(m.d)) t.typed = Date.now(); ask(t, { in: m.d }); },
  size: (m, t) => { if (!t) return; t.want = [whole(m.cols, 20, 400, 100), whole(m.rows, 5, 200, 30)]; clearTimeout(t.sizing); fitted(t, Date.now() + 600); },
  close: (_, t) => { if (t) end(t); },
};
const same = (a, b) => typeof a === 'string' && a.length === b.length && crypto.timingSafeEqual(Buffer.from(a), Buffer.from(b));
let measure; const widths = import('./web/widths.mjs').then((m) => { ({ measure } = m); });          // (a module: an older Node cannot require it)
const server = new WebSocketServer({ host: '127.0.0.1', port: 0, maxPayload: 8e6, verifyClient: ({ origin }) => ORIGINS.includes(origin) }, () => widths.then(() => process.stdout.write(`${server.address().port}\n`)));
server.on('connection', (ws) => {
  let known = false; const late = setTimeout(() => ws.terminate(), 3000);
  ws.on('error', () => ws.terminate());
  ws.on('close', () => { clearTimeout(late); if (page === ws) { page = null; him.stop(); } });
  ws.on('message', (data) => {
    let m; try { m = JSON.parse(data); } catch { return; } if (!m || typeof m !== 'object') return;
    if (!known) {
      if (m.t !== 'hello' || !same(m.token, TOKEN)) return ws.terminate();
      known = true; clearTimeout(late); ws.his = m.assistant === true && !!ASSISTANT;
      if (page?.his && !ws.his) { ws.send('{"t":"taken","his":true}'); return ws.close(); }        // another window never takes the assistant's screen
      if (page) { page.send('{"t":"taken"}'); page.close(); }
      page = ws; kept = ws.his; tell({ t: 'all', ids: [...terms.keys()] }); for (const t of terms.values()) show(t, ws); told = undefined; if (ws.his) him.start(); else him.stop(); return;
    }
    if (page === ws && Object.hasOwn(on, m.t)) try { on[m.t](m, terms.get(m.id)); } catch { /* the program ended in between: 'ended' is on its way */ }
  });
});

const stop = () => { him.stop(); for (const t of [...terms.values()]) end(t); setTimeout(() => process.exit(0), 300); };
process.stdin.on('end', stop).on('error', stop).resume();
