// An instance made under the product's earlier name is brought to today's names, once, before anything reads it:
//   ~/.aissistant  ->  ~/.notskynet, and in what the assistant wrote for himself (tools, abilities, notes, settings)
//   the module, the settings' prefix and the folder are spelled the new way.
// Run first thing by main.js. It does nothing when the new folder exists, when the folder is given by NOTSKYNET_HOME,
// or when there is no earlier one. A folder that cannot be moved (something still holds a file in it) is used where it
// is for this run, so nobody starts as a stranger next to their own data.
//
// Why (20 Dec 2026): the product was renamed. Without this, the first start after the update would have made a new,
// empty instance beside the old one.
'use strict';
const fs = require('fs'), os = require('os'), path = require('path');

const WAS = '.aissistant', NOW = '.notskynet';
const RULES = [[/aissistant_paths/g, 'notskynet_paths'], [/AISSISTANT_/g, 'NOTSKYNET_'], [/aissistant\.pth/g, 'notskynet.pth'], [/(?<![A-Za-z0-9_)\]])\.aissistant\b/g, NOW]];
// what he wrote and what is read as settings; never his history (journal, raw, index), a browser profile or packages
const AREAS = [['brain', ['.git', 'raw', 'journal', 'index']], ['config', ['browser']], [path.join('state', 'apps'), []], [path.join('state', 'run'), []]];
const TEXT = /\.(?:py|pyw|js|json|md|ps1|vbs|cmd|txt|html|css|ya?ml|toml|sh)$/i;

let missed = 0;                 // files that should have been changed and could not be
function rewriteFile(p, rules) {
  try {
    if (fs.statSync(p).size > 2000000) return 0;
    const buf = fs.readFileSync(p), s = buf.toString('utf8');
    if (!Buffer.from(s, 'utf8').equals(buf)) return 0;                             // not text after all: left alone
    let t = s;
    for (const [rx, to] of rules) t = t.replace(rx, to);
    if (t === s) return 0;
    // (whole or not at all: a start may be cut off here)
    try { fs.accessSync(p, fs.constants.W_OK); fs.writeFileSync(`${p}.tmp`, t); fs.renameSync(`${p}.tmp`, p); return 1; } catch { try { fs.rmSync(`${p}.tmp`, { force: true }); } catch {} missed++; return 0; }
  } catch { return 0; }
}

function rewrite(root, areas = AREAS, rules = RULES) {
  let n = 0;
  const walk = (dir, skip) => {
    let list = [];
    try { list = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
    for (const e of list) {
      const p = path.join(dir, e.name);
      if (e.isSymbolicLink()) continue;
      if (e.isDirectory()) { if (!skip.includes(e.name) && e.name !== 'node_modules' && e.name !== '__pycache__') walk(p, skip); continue; }
      if (TEXT.test(e.name)) n += rewriteFile(p, rules);
    }
  };
  for (const [area, skip] of areas) walk(path.join(root, area), skip);
  return n;
}

// -> { moved, rewritten } | { kept: reason }
function move(home = os.homedir(), env = process.env) {
  if (env.NOTSKYNET_HOME) return { kept: 'given' };
  const was = path.join(home, WAS), now = path.join(home, NOW);
  if (fs.existsSync(now)) return { kept: 'there' };
  if (!fs.existsSync(path.join(was, 'config')) && !fs.existsSync(path.join(was, 'brain'))) return { kept: 'none' };
  try { fs.renameSync(was, now); } catch (e) {
    env.NOTSKYNET_HOME = was;                                                    // this run goes on where the data is
    return { kept: 'held', why: String(e && e.code || e) };
  }
  const rewritten = rewrite(now);
  try { fs.mkdirSync(path.join(now, 'state'), { recursive: true }); fs.writeFileSync(path.join(now, 'state', 'moved.json'), JSON.stringify({ from: WAS, at: new Date().toISOString(), rewritten }) + '\n'); } catch {}
  return { moved: true, rewritten };
}

// 29 Dec 2026: ~/.notskynet  ->  ~/Brain, so that what is theirs is one folder beside the program:
//   brain -> self,  config -> self/settings,  state -> state.  The pages, settings and engine that are there stay untouched.
// Each step is one rename on the same drive: whole, or not at all. The settings go last, and only with them there is the
// new place the one that is used (settings/paths.js). A step that cannot be done puts the others back, and this run goes on
// at the old place; a start that was cut off in between is finished by the next one: ~/.notskynet/moving.json says how far it
// came, and what a stray program made again at the old place meanwhile is set aside. Nothing is copied, merged or deleted.
const STEPS = [['state', ['state']], ['brain', ['self']], ['config', ['self', 'settings']]];
const SEP = '(\\\\\\\\|\\\\|/|["\'] *, *r?["\'])';                     // as a path, a path inside JSON, or handed to a join
const PLACES = [['config', (s) => `Brain${s}self${s}settings`], ['brain', (s) => `Brain${s}self`], ['state', (s) => `Brain${s}state`]]
  .map(([was, to]) => [new RegExp(`\\.notskynet${SEP}${was}(?![\\w-])`, 'g'), (_, s) => to(s)]);
const OWN = [['self', ['.git', 'raw', 'journal', 'days', 'index', 'browser', 'proposals', 'archive']], [path.join('state', 'apps'), []], [path.join('state', 'worknotes'), []], [path.join('state', 'live'), ['skynet-window']]];
const LISTS = ['work.json', 'created.json', path.join('marks', 'nudge-state.json'), path.join('logs', 'undo.jsonl')];

function filled(dir) {          // whether there is any file in it (empty folders a stray program made again do not count)
  try { return fs.readdirSync(dir, { withFileTypes: true }).some((e) => !e.isDirectory() || filled(path.join(dir, e.name))); } catch { return false; }
}
function bare(dir) { for (const e of fs.readdirSync(dir)) bare(path.join(dir, e)); fs.rmdirSync(dir); }

// -> "" or what went wrong
function repair(work) {
  try {
    const copies = fs.existsSync(work) ? fs.readdirSync(work).map((n) => path.join(work, n)).filter((d) => fs.existsSync(path.join(d, '.git'))) : [];
    if (copies.length) require('child_process').execFileSync('git', ['-C', path.resolve(__dirname, '..', '..', '..', '..'), 'worktree', 'repair', ...copies], { windowsHide: true, timeout: 60000, stdio: 'ignore' });
    return '';
  } catch (e) { return String(e.message).split('\n')[0].slice(0, 200); }
}

function home(root = os.homedir(), env = process.env, answers = () => false, screen = () => false) {
  const was = path.join(root, NOW), one = path.join(root, 'Brain'), given = env.NOTSKYNET_HOME, mark = path.join(was, 'moving.json');
  const same = (a, b) => path.resolve(a).toLowerCase() === path.resolve(b).toLowerCase();
  if (given && !same(given, was)) return { kept: 'given' };
  if (fs.existsSync(path.join(root, FOLDER, 'self', 'settings', 'instance.json'))) return { kept: 'there' };       // (brought on already: folder() below)
  const done = () => fs.existsSync(path.join(one, 'self', 'settings', 'instance.json'));
  const forget = () => { for (const k of ['NOTSKYNET_HOME', 'NOTSKYNET_STATE', 'NOTSKYNET_CONFIG']) delete env[k]; };
  if (done() && !fs.existsSync(mark)) { if (given) forget(); return { kept: 'there' }; }
  let begun = [], again = 0; try { ({ begun = [], again = 0 } = JSON.parse(fs.readFileSync(mark, 'utf8'))); } catch {}
  const note = () => { fs.writeFileSync(mark + '.tmp', JSON.stringify({ begun, again }) + '\n'); fs.renameSync(mark + '.tmp', mark); };
  if (!done()) {
    if (!fs.existsSync(path.join(was, 'config', 'instance.json'))) return { kept: 'none' };
    if (fs.existsSync(path.join(one, 'me'))) return { kept: 'pages', why: 'the pages lie in ~/Brain itself' };
    if (!begun.length && answers(path.join(was, 'state', 'endpoint.json'))) return { kept: 'running' };
    if (!begun.length && screen(path.join(was, 'state'))) return { kept: 'held', why: 'a terminal is open on the screen' };
    try {
      // the history of his folder leaves the settings out before they are in it (keys, voiceprint)
      const self = [begun.includes('brain') && path.join(one, 'self'), path.join(was, 'brain')].find((d) => d && filled(d)), list = self && path.join(self, '.gitignore');
      if (list && !/^\/settings\/\r?$/m.test(fs.existsSync(list) ? fs.readFileSync(list, 'utf8') : '')) fs.appendFileSync(list, '\n/settings/\n');
      fs.mkdirSync(one, { recursive: true });
      for (const [from, to] of STEPS) {
        const a = path.join(was, from), b = path.join(one, ...to);
        if (!fs.existsSync(a)) continue;                                          // (done by a start that was cut off, or never there)
        if (fs.existsSync(b)) {
          if (!filled(b)) bare(b);
          else if (!filled(a)) { bare(a); continue; }
          else if (begun.includes(from)) { fs.renameSync(a, path.join(one, 'state', `left-${from}-${Date.now()}`)); continue; }
          else throw new Error(`there is something in both ${a} and ${b}`);
        }
        fs.mkdirSync(path.dirname(b), { recursive: true });
        if (!begun.includes(from)) { begun.push(from); note(); }
        fs.renameSync(a, b);
      }
    } catch (e) {
      // everything goes back, also what a start before this one had moved: never half here and half there
      for (const [from, to] of STEPS.filter(([f]) => begun.includes(f)).reverse()) {
        const a = path.join(was, from), b = path.join(one, ...to);
        try {
          if (!filled(b)) continue;
          if (filled(a)) fs.renameSync(a, `${a}-left-${Date.now()}`); else if (fs.existsSync(a)) bare(a);
          fs.renameSync(b, a);
        } catch {}
      }
      if (!STEPS.some(([from, to]) => begun.includes(from) && filled(path.join(one, ...to)))) { try { fs.rmSync(mark, { force: true }); } catch {} }
      return { kept: 'held', why: String((e && (e.code ? `${e.code} ${e.path || ''}` : e.message)) || e) };
    }
  }
  forget();
  let rewritten = 0; missed = 0;
  for (const [area, skip] of OWN) rewritten += rewrite(one, [[area, skip]], PLACES);
  for (const f of LISTS) rewritten += rewriteFile(path.join(one, 'state', f), PLACES);
  // git keeps where each work copy is: told before anything of it tidies up what it takes for gone
  repair(path.join(one, 'state', 'work'));
  try { fs.writeFileSync(path.join(one, 'state', 'moved.json'), JSON.stringify({ from: NOW, at: new Date().toISOString(), rewritten }) + '\n'); } catch {}
  // (an empty folder of the old name would be taken for the place by a copy of the program from before)
  // (what could not be written now is tried again by the next starts, three times at most)
  try { if (missed && again < 3) { again++; note(); } else { fs.rmSync(mark, { force: true }); fs.rmdirSync(was); } } catch {}
  return { moved: true, rewritten, ...(missed ? { missed } : {}) };
}

// 29 Dec 2026: ~/Brain  ->  ~/not-skynet-brain, and in it  pages -> wiki,  settings -> learning  (self and state keep their names).
// One rename takes the whole folder: it is done or it is not. From then on every state in between is one that all readers
// accept (settings/paths.js), so nothing is ever put back: what is left to do is done by the next start, and each step may run
// twice. That there is something left says moving.json at the top of the folder, where he cannot write himself (the guard closes
// all of it but self and state). It holds no path: what is moved, and where to, stands here alone.
const FOLDER = 'not-skynet-brain', NAMES = [['pages', 'wiki'], ['settings', 'learning']];
// (what makes each of them the real one: a folder of the new name without it, beside one that has it, is somebody's stray)
const REAL = { wiki: 'me', learning: 'settings.json' };
function aside(a, b, to) {
  if (!fs.existsSync(path.join(a, REAL[to])) || fs.existsSync(path.join(b, REAL[to]))) return '';
  for (let n = 1; ; n++) { const c = `${b}-before-${n}`; if (!fs.existsSync(c)) { fs.renameSync(b, c); return path.basename(c); } }
}
const pause = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
// done as soon as it can be, or what stood in the way in the end
function soon(what, ms) {
  for (const late = Date.now() + ms; ;) { try { what(); return null; } catch (e) { if (Date.now() >= late) return e; } pause(250); }
}
const why = (e) => String((e && (e.code ? `${e.code} ${e.path || ''}` : e.message)) || e).trim();

// what he wrote, and the settings, name the new place: after his home folder in any spelling, and as parts handed to a join
function placesIn(root, now) {
  const today = (n) => { const to = Object.fromEntries(NAMES)[n.toLowerCase()]; return to && fs.existsSync(path.join(now, to)) ? to : n; };
  const [drive, ...rest] = path.resolve(root).split(/[\\/]/), esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const his = [`(?:${esc(drive)}|/${esc(drive[0] || '')})`, ...rest.map(esc)].join('[\\\\/]+');
  return [
    [new RegExp(`((?:${his}|~|\\$HOME|\\$\\{HOME\\}|%USERPROFILE%|\\$env:USERPROFILE)["']?[\\\\/]+)(?:not-skynet-)?Brain(?![\\w-]|\\.\\w)(?:([\\\\/]+)(pages|settings)(?![\\w-]|\\.\\w))?`, 'gi'),
      (_, before, sep, part) => before + FOLDER + (part ? sep + today(part) : '')],
    [/(?<![\w.\\/-])(?:not-skynet-brain|Brain)([\\/]+|["'] *[,/] *r?["'])(self|state|pages|settings)(?![\w-])/g, (_, sep, part) => FOLDER + sep + today(part)],
  ];
}

// An AI that is open now has its way into the brain from the old program beside the pages, which would find none there any more and
// answer as if nothing were known: those are ended, so that it sees a lost connection.
function endOld(...homes) {
  const ask = "$at = $env:OLD_ENGINES -split '\\|'; Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object { $p = $_; $p.CommandLine -match ' -m brain mcp( |$)' -and "
    + "($at | Where-Object { \"$($p.ExecutablePath)\".StartsWith($_, 'OrdinalIgnoreCase') -or \"$($p.CommandLine)\".TrimStart('\"').StartsWith($_, 'OrdinalIgnoreCase') }) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }";
  try { require('child_process').execFileSync('powershell.exe', ['-NoProfile', '-Command', ask], { windowsHide: true, timeout: 20000, stdio: 'ignore', env: { ...process.env, OLD_ENGINES: homes.map((d) => path.join(d, 'engine') + path.sep).join('|') } }); } catch {}
}

// The brain's own program is asked to stop, and waited for: it ends when it is not reading. -> whether nothing of it runs
function stopped(at, ms) {
  const sets = ['learning', 'settings'].map((n) => path.join(at, n)).find((d) => fs.existsSync(d)), lock = sets && path.join(sets, 'run.lock');
  if (!lock || !fs.existsSync(lock)) return true;
  // (a file that a program holds open cannot be renamed, not even to its own name)
  const free = () => fs.renameSync(lock, lock), stop = path.join(sets, 'stop');
  if (!soon(free, 0)) return true;
  try { fs.writeFileSync(stop, ''); } catch {}
  const held = soon(free, ms);
  try { fs.rmSync(stop, { force: true }); } catch {}             // (held: it goes on where it is)
  return !held;
}

function folder(root = os.homedir(), env = process.env, answers = () => false, screen = () => false, wait = 20000) {
  const was = path.join(root, 'Brain'), now = path.join(root, FOLDER), low = (p) => path.resolve(p).toLowerCase();
  const inside = (p, d) => low(p) === low(d) || low(p).startsWith(low(d) + path.sep), told = ['NOTSKYNET_HOME', 'NOTSKYNET_STATE', 'NOTSKYNET_CONFIG', 'BRAIN_HOME', 'BRAIN_SETTINGS'].filter((k) => env[k]);
  if (told.some((k) => ![was, now, path.join(root, NOW)].some((d) => inside(env[k], d)))) return { kept: 'given' };
  const lived = (d) => fs.existsSync(path.join(d, 'self', 'settings', 'instance.json')), forget = () => { for (const k of told) if (!inside(env[k], now)) delete env[k]; };
  const at = lived(now) ? now : was, mark = path.join(now, 'moving.json');
  if (at === now) forget();
  if (!lived(at)) return { kept: 'none' };
  if (answers(path.join(at, 'state', 'endpoint.json'))) return { kept: 'running' };
  if (at === now && !fs.existsSync(mark)) return { kept: 'there', spare: spare(now, screen) };
  if (at === was) {
    if (fs.existsSync(path.join(was, 'me'))) return { kept: 'pages', why: 'the pages lie in ~/Brain itself' };
    if (fs.existsSync(path.join(root, NOW, 'moving.json'))) return { kept: 'held', why: 'the move before this one is not finished' };
    if (filled(now)) return { kept: 'held', why: `there is something in ${now} already` };
  }
  if (screen(path.join(at, 'state'))) return { kept: 'held', why: 'a terminal is open on the screen' };
  if (!stopped(at, wait)) return { kept: 'held', why: 'the brain is reading' };
  let again = 0; try { again = JSON.parse(fs.readFileSync(mark, 'utf8')).again || 0; } catch {}
  const note = (d) => { const f = path.join(d, 'moving.json'); fs.writeFileSync(`${f}.tmp`, JSON.stringify({ again }) + '\n'); fs.renameSync(`${f}.tmp`, f); };
  if (at === was) {
    try { if (fs.existsSync(now)) bare(now); note(was); } catch (e) { return { kept: 'held', why: why(e) }; }
    // (a second start at the same moment may have done it)
    const held = soon(() => { if (!lived(now) || lived(was)) fs.renameSync(was, now); }, Math.min(wait, 5000));
    if (held) { try { fs.rmSync(path.join(was, 'moving.json'), { force: true }); } catch {} return { kept: 'held', why: why(held) }; }
    endOld(was, now);
    forget();
  }
  const said = [];
  // (git keeps where each work copy is: told before anything tidies up what it takes for gone)
  const lost = repair(path.join(now, 'state', 'work'));
  if (lost) said.push(`git was not told where the work copies are now (${lost})`);
  let left = false;
  for (const [from, to] of NAMES) {
    const a = path.join(now, from), b = path.join(now, to);
    if (!fs.existsSync(a)) continue;
    if (filled(b)) {
      let kept = ''; const held = soon(() => { kept = aside(a, b, to); }, Math.min(wait, 3000));
      if (held) { left = true; said.push(`${from} keeps its name for now (${why(held)})`); continue; }
      said.push(kept ? `another folder called ${to} is ${kept} now` : `there is something in both ${from} and ${to}: ${to} is used`);
      if (!kept) continue;
    }
    const held = soon(() => { if (fs.existsSync(b)) bare(b); fs.renameSync(a, b); }, Math.min(wait, 3000));
    if (held) { left = true; said.push(`${from} keeps its name for now (${why(held)})`); }
  }
  // his settings first: they say where the pages are
  const rules = placesIn(root, now), first = path.join(now, 'self', 'settings', 'settings.json');
  missed = 0;
  // (with their last good copy, which stands in for them when they are damaged: settings.js)
  let rewritten = rewriteFile(first, rules) + rewriteFile(path.join(now, 'state', 'backups', 'settings.good.json'), rules);
  if (missed) { left = true; said.push('his settings could not be written'); }
  for (const f of [path.join('marks', 'plugged.json'), ...LISTS]) rewritten += rewriteFile(path.join(now, 'state', f), rules);
  for (const [area, skip] of OWN) rewritten += rewrite(now, [[area, skip]], rules);
  try { fs.writeFileSync(path.join(now, 'state', 'moved.json'), JSON.stringify({ from: 'Brain', at: new Date().toISOString(), rewritten }) + '\n'); } catch {}
  // (a file that could not be written is tried again by the next starts, three times at most; a name for as long as it takes)
  try { if (left || missed && again < 3) { again++; note(now); } else fs.rmSync(mark, { force: true }); } catch {}
  return { moved: true, rewritten, said, ...(missed ? { missed } : {}), spare: spare(now, screen) };
}

// The program an older version laid beside the pages, when nothing on the screen goes by it any more (instance.js, clearOld), else ""
function spare(now, screen) {
  const old = path.join(now, 'engine');
  try { return fs.readdirSync(old).every((n) => /^(?:(?:brain|venv|new)(?:\.new|\.old)?|LICENSE\.md|__pycache__)$/.test(n)) && !screen(path.join(now, 'state')) ? old : ''; } catch { return ''; }
}

// 29 Dec 2026: what was only downloaded (the voice engines, 4 GB, and the speech models) lies in the program's own folder
// downloads/, not among what is theirs. One rename each, on one drive: what cannot go stays, is found where it is
// (settings/paths.js), and is tried again at the next start. Only for the person's own instance and the program itself: a work
// copy (its .git is a file) is deleted one day, with what is in it.
function downloads(P) {
  const said = [], to = path.join(P.ROOT, 'downloads'), was = path.join(P.STATE, 'voice-engines');
  try { if (!P.REAL || fs.statSync(path.join(P.ROOT, '.git')).isFile()) return said; } catch {}
  for (const [a, b] of [[path.join(P.ROOT, 'model'), path.join(to, 'model')], ...['chatterbox', 'smart-turn'].map((n) => [path.join(was, n), path.join(to, 'voice-engines', n)])]) {
    const k = { model: 'MODEL', chatterbox: 'CHATTERBOX' }[path.basename(a)];
    try {
      if (!fs.existsSync(a) || fs.lstatSync(a).isSymbolicLink() || fs.existsSync(b)) continue;
      fs.mkdirSync(path.dirname(b), { recursive: true });
      fs.renameSync(a, b); if (k) P[k] = b;                                 // (worked out when paths.js was loaded)
      said.push(`${path.basename(a)} is in downloads now`);
    } catch (e) { said.push(`${path.basename(a)} stays where it was for now (${e.code || e.message})`); }
  }
  return said;
}

module.exports = { downloads, move, home, folder, rewrite, WAS, NOW };
