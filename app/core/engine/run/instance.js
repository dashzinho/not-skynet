// The instance: one person's Assistant (~/.notskynet or NOTSKYNET_HOME), apart from the product (this repository).
//   config/  settings and identity      brain/  what he knows and has become      state/  throwaway
// ensure() runs first thing on every start:
//   - an instance exists already            -> nothing to do
//   - an older install kept it in <repo>/data -> it is copied into the instance by layout.json, and data/ is renamed
//                                               data.migrated (the backup; rollback puts it back)
//   - neither (a fresh install)             -> the instance starts from starter/
// From a shell:  node app/instance.js [--dry | --rollback]
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFile, spawnSync } = require('child_process');
const { came } = require('./clock');

const VERSION = 7;   // the instance format; bump it with a step in upgrade() when the layout changes
// 1: config / brain / state
// 2: the raw record (brain/raw/DATE.jsonl) replaces brain/conversation.jsonl and feedback.jsonl
// 3: sorted (6 Dec 2026, "the .notskynet looks a bit messy still"): the brain's top level is who he is and how he works;
//    what he keeps track of is brain/tracking, the brain's own bookkeeping brain/upkeep, loose notes brain/notes;
//    state/ is logs, live, marks and sending instead of seventy files side by side (moves-3.json)
// 4: (15 Dec 2026) three marks written since that morning (what was kept untold, the outage as it was told, the health
//    line as it was told) lay loose in state/: they go to state/marks with the others (moves-4.json). Moved, not
//    just listed: what waits to be said to them is in the first one, and listing it alone would have lost it once.

// 5: the product's folders became four (29 Dec 2026: the core, the wiki, the features, the gateway). What his own texts and
//    tools say about where a tool of the product is, is rewritten to match.
// 7: app/wiki went into the core's memory (29 Dec 2026): the same once more.
const PARTS = [[/^seed(?=[\\/])/, 'starter'], [/^app([\\/]+)(mind)\1gate\.js/, 'app$1gateway$1gate.js'], [/^app([\\/]+)core\1socket\.js/, 'app$1features$1socket.js'], [/^app([\\/]+)(mind|routine|memory)(?=[\\/])/, 'app$1core$1$2'],
  [/^app([\\/]+)(ears|voice|screen|engines)(?=[\\/])/, 'app$1features$1$2'], [/^abilities([\\/]+)(?=(?:apps|pc|spotify|trains|vscode|weather|web|whatsapp)\b)/, 'app$1features$1abilities$1'], [/^brain([\\/]+)(?=tests[\\/])/, 'app$1core$1memory$1brain$1'], [/^app([\\/]+)wiki\1brain\1(?=tests[\\/])/, 'app$1core$1memory$1brain$1'],
  [/^brain([\\/]+)(?=\w+\.py\b|sources[\\/])/, 'app$1wiki$1brain$1']];
const PLACES = (() => { try { return JSON.parse(fs.readFileSync(path.join(__dirname, 'places.json'), 'utf8')); } catch { return {}; } })();
const placed = (p) => {
  const r = PARTS.find(([rx]) => rx.test(p)), at = r ? p.replace(...r) : p;
  const [, name, end] = /^(.*?)([\\/.]*)$/.exec(at), sep = (/[\\/]+/.exec(name) || ['/'])[0], plain = name.replace(/[\\/]+/g, '/');
  return typeof PLACES[plain] === 'string' && plain !== '_' ? PLACES[plain].split('/').join(sep) + end : at;
};
// ...and a path a tool of his puts together: os.path.join(P.APP, "mind", "workctl.py"), os.path.join(P.ROOT, "app", ...), P.ROUTINE, "remind.py"
const WAS = { APP: 'app', MIND: 'app/core/mind', HARNESSES: 'app/core/mind', ROUTINE: 'app/core/routine', MEMORY: 'app/core/memory', BRAIN_CODE: 'app/core/memory', CORE: 'app/core', WIKI: 'app/wiki' };
const BUILT = /\bP\.(?:ROOT, *(["'])app\1|(APP|MIND|HARNESSES|ROUTINE|MEMORY|BRAIN_CODE|CORE|WIKI)\b)((?:, *(["'])[\w.\/-]+\4)+)/g;
const rebuilt = (all, _, base, rest, q) => {
  const from = `${WAS[base || 'APP']}/${rest.split(',').slice(1).map((x) => x.trim().slice(1, -1)).join('/')}`, to = placed(from);
  return to === from ? all : `P.APP, ${to.split('/').slice(1).map((x) => q + x + q).join(', ')}`;
};
const OLD_PATH = /(?:app|abilities|brain|seed)[\\/]+[\w.\\/-]+/;
function refolder(P, log = () => {}) {
  let n = 0;
  const root = path.basename(P.ROOT).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const named = new RegExp(`((?:\\{PRODUCT\\}|\\$?\\{P\\.ROOT\\}|(?<![\\w.-])(?:not-skynet|${root}))[\\\\/]+)(${OLD_PATH.source})`, 'g'), bare = new RegExp(`(?<![\\w.\\\\/}-])(${OLD_PATH.source})`, 'g');
  // (bare: a text that names the product's files from its folder, as the lists of fixes, goals and undo and BRAIN.md do)
  const one = (f, plain = false) => {
    try {
      const t = fs.readFileSync(f, 'utf8');
      let u = t.replace(named, (_, a, p) => a + placed(p)).replace(/\bP\.ROOT, *(["'])abilities\1/g, 'P.ABILITIES').replace(BUILT, rebuilt)
        // ...and the same with the path in one string, or put in a text
        .replace(/\bP\.ROOT, *(["'])seed\1/g, 'P.STARTER')
        .replace(/\bP\.ROOT, *(["'])((?:app|abilities|seed)\/[\w.\/-]+)\1/g, (_, q, p) => `P.ROOT, ${q}${placed(p)}${q}`)
        .replace(/(\$?\{P\.APP\}\/)([\w.\/-]+)/g, (all, a, p) => { const to = placed(`app/${p}`); return to.startsWith('app/') ? a + to.slice(4) : all; });
      if (plain) u = u.replace(bare, (p) => placed(p));
      if (u !== t) { fs.writeFileSync(f, u); n++; }
    } catch {}
  };
  const walk = (dir, depth) => {
    let names = []; try { names = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
    for (const d of names) {
      const f = path.join(dir, d.name);
      if (d.isDirectory()) { if (depth < 5 && f !== P.CONFIG && !['raw', 'journal', 'proposals', '.git', '__pycache__', 'node_modules'].includes(d.name)) walk(f, depth + 1); }
      else if (/\.(?:md|json|py|js|ps1)$/.test(d.name)) one(f);
    }
  };
  walk(P.BRAIN, 0); one(P.data('schedule.json'));
  for (const f of [path.join(P.BRAIN, 'BRAIN.md'), P.data('fixes.json'), P.data('tracking', 'goals.json'), P.data('undo.jsonl')]) one(f, true);
  if (n) log(`instance: the product's folders have new names, ${n} text${n === 1 ? '' : 's'} updated`);
}
// What git leaves of the old folders: an engine they added goes to the new place, what Python kept for itself is taken away.
function leftFolders(P, log = () => {}) {
  const list = (d) => { try { return fs.readdirSync(d, { withFileTypes: true }); } catch { return []; } };
  for (const part of ['hearing', 'voice']) {
    const from = path.join(P.ROOT, 'app', 'engines', part), to = path.join(P.FEATURES, 'engines', part);
    for (const e of list(from)) {
      if (!e.isFile() || !e.name.endsWith('.py') || fs.existsSync(path.join(to, e.name))) continue;
      try { fs.mkdirSync(to, { recursive: true }); fs.renameSync(path.join(from, e.name), path.join(to, e.name)); log(`instance: the ${part} engine ${e.name} moved to app/features/engines`); } catch {}
    }
  }
  const clear = (d) => {
    for (const e of list(d)) {
      const f = path.join(d, e.name);
      if (e.isDirectory() && e.name === '__pycache__') { for (const c of list(f)) if (c.isFile() && c.name.endsWith('.pyc')) { try { fs.unlinkSync(path.join(f, c.name)); } catch {} } try { fs.rmdirSync(f); } catch {} }
      else if (e.isDirectory() && !e.isSymbolicLink() && e.name !== 'venv') clear(f);
    }
    try { fs.rmdirSync(d); } catch {}          // (only an empty one goes)
  };
  for (const d of ['app/mind', 'app/routine', 'app/memory', 'app/ears', 'app/voice', 'app/screen', 'app/engines', 'app/core/routine', 'app/gateway', 'app/wiki', 'abilities', 'brain', 'seed']) clear(path.join(P.ROOT, ...d.split('/')));
}

// Files that changed place: each is moved if it is still at the old one and nothing is at the new one, and what his
// instructions, skills and notes say about where a file lives is rewritten to match ({STATE}/x -> {STATE}/marks/x).
// Run again it does nothing. Returns what it moved.
const CORE_NOTES = new Set(['BRAIN.md', 'instructions.md', 'persona.md', 'profile.md', 'index.md', 'rework-plan.md']);
function movesOf(n) {
  try { return JSON.parse(fs.readFileSync(path.join(__dirname, `moves-${n}.json`), 'utf8')); } catch { return []; }
}
// {STATE}/x -> {STATE}/marks/x: what a text that names a moved file says after the move
function swapsOf(moves) {
  return moves.map(([from, to]) => {
    const [area, ...rest] = from.split('/'), tag = `{${area.toUpperCase()}}`;
    return [`${tag}/${rest.join('/')}`, `${tag}/${to.split('/').slice(1).join('/')}`];
  });
}
// each file of a moves list that is still at the old place, with nothing at the new one, is moved; returns which
function relocate(P, moves, log = () => {}, done = []) {
  const at = P.area;
  const move = (a, b) => {
    try {
      if (!fs.existsSync(a) || fs.existsSync(b)) return;
      fs.mkdirSync(path.dirname(b), { recursive: true });
      fs.renameSync(a, b);
      done.push(path.relative(P.INSTANCE, b).split(path.sep).join('/'));
    } catch (e) { log(`instance: could not move ${a}: ${e.message}`); }
  };
  for (const [from, to] of moves) move(at(from), at(to));
  return { done, move };
}
function tidy3(P, log = () => {}) {
  const moves = movesOf(3);
  const { done, move } = relocate(P, moves, log);
  // a note left loose in the brain's top level goes under notes/
  try {
    for (const n of fs.readdirSync(P.BRAIN)) {
      if (n.endsWith('.md') && !CORE_NOTES.has(n) && fs.statSync(path.join(P.BRAIN, n)).isFile()) move(path.join(P.BRAIN, n), path.join(P.BRAIN, 'notes', n));
    }
  } catch {}
  // what the brain's own texts say about where things are
  const swaps = swapsOf(moves);
  const texts = [];
  const walk = (dir, depth) => {
    let names = []; try { names = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
    for (const d of names) {
      const f = path.join(dir, d.name);
      if (d.isDirectory()) { if (depth < 4 && f !== P.CONFIG && !['raw', 'journal', 'proposals', '.git', '__pycache__', 'node_modules'].includes(d.name)) walk(f, depth + 1); }
      else if (d.name.endsWith('.md') || d.name === 'ability.json') texts.push(f);
    }
  };
  walk(P.BRAIN, 0);
  let rewritten = 0;
  for (const f of texts) {
    try {
      const t = fs.readFileSync(f, 'utf8');
      let u = t;
      for (const [a, b] of swaps) u = u.split(a).join(b);
      if (u !== t) { fs.writeFileSync(f, u); rewritten++; }
    } catch {}
  }
  if (done.length || rewritten) log(`instance sorted: ${done.length} file${done.length === 1 ? '' : 's'} moved, ${rewritten} text${rewritten === 1 ? '' : 's'} updated`);
  return done;
}

function marker(P) { return path.join(P.CONFIG, 'instance.json'); }

// where an old data/ entry goes: data/brain/* is the brain itself, data/backups/* stays with the state
function target(P, name) {
  if (name === 'brain') return P.BRAIN;
  if (name === 'backups') return P.data('backups');
  return P.data(name);
}

function copy(from, to) {
  fs.mkdirSync(path.dirname(to), { recursive: true });
  fs.cpSync(from, to, { recursive: true, force: false, errorOnExist: false, preserveTimestamps: true });
}

// files of the run that was going when the move happened: rebuilt on start, and run/ holds links into the old place
const SKIP = new Set(['run', 'endpoint.json', 'selfcheck.json']);

function plan(P, legacy) {
  return fs.readdirSync(legacy).filter((n) => !n.startsWith('.') && !SKIP.has(n)).map((n) => [path.join(legacy, n), target(P, n)]);
}

function fromSeed(P, log) {
  for (const area of ['config', 'brain', 'state']) {
    const src = path.join(P.STARTER, area);
    if (fs.existsSync(src)) copy(src, P.area(area));
    else fs.mkdirSync(P.area(area), { recursive: true });
  }
  log('new instance created from seed/');
}

// A skill the product gained after this instance was made is added to it, once: never over one that is there (it is
// theirs, and may have been rewritten for them), and never again after they removed it (the marker remembers which
// were offered).
// 15 Dec 2026, security review, a step on from seedUpdates below: this copied a skill as it lay in starter/ and never
// looked at the manifest, so a folder dropped into starter/brain/skills by a write the change gate does not know became
// a skill of his at the next start. The same rule as there: a new skill is added only when EVERY file in its folder
// is listed in starter/manifest.json and is the last text listed (the product's own, written there with every tested
// change). Otherwise it is left out, said once for that text, and not written down as offered: it is added on the
// start after the manifest lists it. No manifest: nothing is known to be the product's, and nothing is added.
function filesUnder(dir, pre = '') {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? filesUnder(path.join(dir, e.name), `${pre}${e.name}/`) : [`${pre}${e.name}`]));
}
// '' when the skill is the product's as tested; otherwise the hash of what lies there (what "said once" is said of)
function unlistedSkill(P, shipped, n) {
  const dir = path.join(P.STARTER, 'brain', 'skills', n), seen = [];
  let ok = true;
  for (const f of filesUnder(dir).sort()) {
    const rel = `brain/skills/${n}/${f}`, list = Array.isArray(shipped[rel]) ? shipped[rel] : [];
    const h = seedHash(fs.readFileSync(path.join(dir, ...f.split('/')), 'utf8'));
    seen.push(`${f}:${h}`);
    if (!list.length || list[list.length - 1] !== h) ok = false;
  }
  return ok && seen.length ? '' : seedHash(seen.join('\n'));
}
function newSeedSkills(P, log) {
  try {
    const src = path.join(P.STARTER, 'brain', 'skills'), dst = path.join(P.BRAIN, 'skills');
    const names = fs.readdirSync(src).filter((n) => fs.existsSync(path.join(src, n, 'SKILL.md')));
    let m = {}; try { m = JSON.parse(fs.readFileSync(marker(P), 'utf8')); } catch { return; }
    const had = Array.isArray(m.seedSkills) ? m.seedSkills : null;
    // the first time on an instance made before this existed: only the skills the product gained since are new to it
    // (one of the older ones that is missing was removed by them)
    const SINCE = ['house-admin', 'my-evening', 'errands', 'week-plan'];
    const fresh = names.filter((n) => (had ? !had.includes(n) : SINCE.includes(n)));
    if (!fresh.length && had) return;
    let shipped = {};
    try { shipped = JSON.parse(fs.readFileSync(path.join(P.STARTER, 'manifest.json'), 'utf8')).files || {}; } catch {}
    const told = m.seedTold && typeof m.seedTold === 'object' ? { ...m.seedTold } : {};
    const before = JSON.stringify([m.seedSkills, told]);
    const added = [], held = [];
    for (const n of fresh) {
      if (fs.existsSync(path.join(dst, n))) continue;
      const key = `brain/skills/${n}`;
      let odd = 'unread';
      try { odd = unlistedSkill(P, shipped, n); } catch {}
      if (odd) {
        held.push(n);
        if (told[key] !== `unlisted:${odd}`) { told[key] = `unlisted:${odd}`; log(`instance: the skill ${n} was not added: its files in starter/ do not match the manifest`); }
        continue;
      }
      delete told[key];
      try { copy(path.join(src, n), path.join(dst, n)); added.push(n); } catch (e) { log(`instance: could not add the skill ${n}: ${e.message}`); }
    }
    m.seedSkills = [...new Set([...(had || []), ...names.filter((n) => !held.includes(n))])];
    if (Object.keys(told).length) m.seedTold = told; else delete m.seedTold;
    if (JSON.stringify([m.seedSkills, told]) !== before) fs.writeFileSync(marker(P), JSON.stringify(m, null, 2));
    if (added.length) log(`instance: new skill${added.length > 1 ? 's' : ''} from the product: ${added.join(', ')}`);
  } catch {}
}

// The instance follows the product where its person has not changed it. (15 Dec 2026: the instructions were
// rewritten in the product, and the instance that was running had to be brought up to them by hand: starter/ was only
// ever copied on a fresh install.) For his instructions and each seed skill the instance still has, on every start:
//   - the same text as the seed's                       -> nothing
//   - the text of an earlier version the product shipped (starter/manifest.json holds the SHA-256 of every one, written
//     by app/core/engine/run/seedmanifest.js): nobody touched it   -> the old file goes to state/backups/seed-updates/DATE/ and
//                                                          the seed's version takes its place
//   - anything else (they or Assistant rewrote it)         -> left as it is, and said once for that version of the seed
// A skill they removed is not there to compare, so it stays removed (newSeedSkills adds the ones the product gains).
// Hashes are of the text with LF line ends: git's autocrlf puts CRLF in one working tree and not in the next.
// The log lines carry paths and sizes, never a word of the text.
// instancecheck.py is not in the way: it puts instructions back only when ONE edit of his, seen by the change gate
// (its snapshot before, the file after), shrinks them below 60%; a start is no edit, and its check of everything at
// start has no "before" and leaves "shrank" out. So nothing is marked for it here.
function seedHash(text) {
  return require('crypto').createHash('sha256').update(String(text).replace(/\r\n/g, '\n'), 'utf8').digest('hex');
}
// [path under the instance and under starter/, forward slashes]: what the mind reads of the seed
function seedFiles(P) {
  const out = ['brain/instructions.md'];
  try {
    const d = path.join(P.STARTER, 'brain', 'skills');
    for (const n of fs.readdirSync(d).sort()) if (fs.existsSync(path.join(d, n, 'SKILL.md'))) out.push(`brain/skills/${n}/SKILL.md`);
  } catch {}
  return out;
}
const kb = (n) => `${(n / 1024).toFixed(1)} KB`;
function seedUpdates(P, log = () => {}) {
  const done = [];
  try {
    let shipped = {};
    try { shipped = JSON.parse(fs.readFileSync(path.join(P.STARTER, 'manifest.json'), 'utf8')).files || {}; } catch { return done; }
    let m = {}; try { m = JSON.parse(fs.readFileSync(marker(P), 'utf8')); } catch { return done; }
    const told = m.seedTold && typeof m.seedTold === 'object' ? { ...m.seedTold } : {};
    const before = JSON.stringify(told);
    for (const rel of seedFiles(P)) {
      const src = path.join(P.STARTER, ...rel.split('/')), dst = P.area(rel);
      let mine, theirs;
      try { theirs = fs.readFileSync(src, 'utf8'); mine = fs.readFileSync(dst, 'utf8'); } catch { continue; }     // not in this instance: removed, or never had
      const now = seedHash(theirs), have = seedHash(mine);
      if (have === now) { delete told[rel]; continue; }
      const size = (t) => Buffer.byteLength(t.replace(/\r\n/g, '\n'));
      const list = Array.isArray(shipped[rel]) ? shipped[rel] : [];
      // (29 Dec 2026: the move of the folder wrote its new name into the file too, engine/run/moved.js: that is no change of theirs)
      if (list.includes(have) || list.includes(seedHash(mine.replace(/not-skynet-brain/g, 'Brain')))) {
        // 15 Dec 2026, security review: what was copied IN was never looked at. A seed file altered by a write the
        // change gate does not know (engine/guard/changegate.py is a list, and a list is never whole) became his standing
        // instructions at the next start, in every instance nobody had touched. The product's own text is the LAST
        // entry of its list in the manifest (seedmanifest.js writes it there with every tested change): only that
        // text takes the place of an untouched file. Anything else in starter/ leaves the instance as it is, said once
        // for that text. (engine/guard/guardcheck.js names starter/ and this file too: a seed and a manifest altered together.)
        if (list[list.length - 1] !== now) {
          if (told[rel] !== `unlisted:${now}`) { told[rel] = `unlisted:${now}`; log(`instance: ${rel} not updated: the seed file does not match the manifest`); }
          continue;
        }
        try {
          const day = new Date().toLocaleDateString('sv-SE');
          let keep = path.join(P.data('backups'), 'seed-updates', day, ...rel.split('/'));
          if (fs.existsSync(keep)) keep += `.${Date.now()}`;                     // (a second update the same day: the first copy stays)
          fs.mkdirSync(path.dirname(keep), { recursive: true });
          fs.copyFileSync(dst, keep);
          fs.copyFileSync(src, dst);
          const d = size(theirs) - size(mine);
          delete told[rel]; done.push(rel);
          log(`instance: ${rel} updated from the product (was a shipped version, ${d < 0 ? '-' : '+'}${kb(Math.abs(d))})`);
        } catch (e) { log(`instance: could not update ${rel} from the product: ${e.message}`); }
        continue;
      }
      if (told[rel] === now) continue;
      told[rel] = now;
      log(`instance: ${rel} differs from the product and was left as it is (${kb(size(mine))} vs ${kb(size(theirs))})`);
    }
    if (JSON.stringify(told) !== before) {
      if (Object.keys(told).length) m.seedTold = told; else delete m.seedTold;
      fs.writeFileSync(marker(P), JSON.stringify(m, null, 2));
    }
  } catch (e) { log(`instance: the seed was not compared (${e.message})`); }
  return done;
}

// An ability of his with the name of one the product ships wins over it, and with it over every fix the product
// brings (23 Dec 2026: apps he had learnt became the product's). Said once for each, never removed: it is his, and
// "replaces": true in its manifest says it is meant.
function hiddenAbilities(P, log = () => {}) {
  try {
    const m = JSON.parse(fs.readFileSync(marker(P), 'utf8')), was = JSON.stringify(m.hides || []);
    const hides = require('../plugs/abilities').list().filter((a) => a.own && !a.manifest.replaces && fs.existsSync(path.join(P.ABILITIES, a.name, 'ability.json'))).map((a) => a.name);
    for (const n of hides) if (!(m.hides || []).includes(n)) log(`instance: self/abilities/${n} hides the product's own ${n} and its updates: move it to state/backups to use the product's, or put "replaces": true in its ability.json to keep it`);
    if (hides.length) m.hides = hides; else delete m.hides;
    if (JSON.stringify(hides) !== was) fs.writeFileSync(marker(P), JSON.stringify(m, null, 2));
  } catch (e) { log(`instance: his abilities were not compared with the product's (${e.message})`); }
}

// 26 Dec 2026: which of his own fixes wait for a yes is in one record (evolve/fixes.py). An instance from before it
// starts with an empty one: nothing that only stood in a note is offered again. The last self-review's note is copied
// to the backups, says so at its top, and loses its "Status: pending". What they had refused stands among the open items
// only: it goes along into the record, so that no damaged list can lose it (which one is a no: evolve/openitems.py, final).
function fixesRecord(P, log) {
  try {
    const rec = P.data('fixes.json');
    if (fs.existsSync(rec)) return;
    const note = P.data('upkeep', 'selfreview-latest.md');
    let t = ''; try { t = fs.readFileSync(note, 'utf8'); } catch {}
    const rx = /^([ \t>*_-]*Status:[*_ \t]*)pending\b.*$/gim;
    if (rx.test(t)) {
      const keep = path.join(P.data('backups'), 'before-fixes-record');
      fs.mkdirSync(keep, { recursive: true });
      fs.copyFileSync(note, path.join(keep, 'selfreview-latest.md'));
      const nl = t.includes('\r\n') ? '\r\n' : '\n';
      fs.writeFileSync(note, `> This note is older than the record of fixes. Nothing in it waits for an answer: what does is in fixes.py waiting.${nl}${nl}${t.replace(rx, '$1over')}`);
      log('instance: the last self-review offers nothing any more (fixes that wait are in their own record now)');
    }
    let nos = [];
    try {
      nos = JSON.parse(fs.readFileSync(P.data('open-items.json'), 'utf8').replace(/^\uFEFF/, ''))
        .filter((x) => x && x.key && x.status === 'closed' && (x.how === 'refused' || (x.how === 'dropped' && x.needs_him)))
        .map((x) => ({ key: x.key, item: x.key, problem: x.problem || x.key, files: [], state: 'refused', closed: x.closed || new Date().toISOString().slice(0, 10), why: x.note || 'they said no' }));
    } catch {}                                                 // (none there, or not readable: evolve/fixes.py then offers nothing until it is)
    // (written last: a start cut off before it does this again)
    fs.mkdirSync(path.dirname(rec), { recursive: true });
    fs.writeFileSync(rec, JSON.stringify({ fixes: nos, apart: [] }, null, 1), { flag: 'wx' });
  } catch (e) { log(`instance: the record of fixes was not begun (${e.message})`); }
}

function ensure(P, log = () => {}) {
  if (fs.existsSync(marker(P))) { upgrade(P, log); fixesRecord(P, log); newSeedSkills(P, log); seedUpdates(P, log); hiddenAbilities(P, log); return; }
  const legacy = path.join(P.ROOT, 'data');
  let from = 'seed';
  if (fs.existsSync(legacy) && fs.readdirSync(legacy).length) {
    for (const [a, b] of plan(P, legacy)) {
      try { copy(a, b); } catch (e) { log(`instance: could not copy ${a}: ${e.message}`); }
    }
    // anything the seed has that the old install lacked (BRAIN.md, new skills) is added, never overwriting
    for (const area of ['config', 'brain']) {
      const src = path.join(P.STARTER, area);
      if (fs.existsSync(src)) copy(src, P.area(area));
    }
    try { fs.renameSync(legacy, legacy + '.migrated'); } catch (e) { log(`instance: kept data/ in place (${e.message})`); }
    from = 'data/';
    require('../../memory/record/raw').importLegacy(log);   // its conversation and feedback become the raw record
    log(`instance moved from ${legacy} to ${P.INSTANCE} (old copy: data.migrated)`);
  } else {
    fromSeed(P, log);
  }
  fs.mkdirSync(P.CONFIG, { recursive: true });
  fs.writeFileSync(marker(P), JSON.stringify({ version: VERSION, created: new Date().toISOString(), from }, null, 2));
}

// later format changes go here, one step per version
function upgrade(P, log) {
  let m = {};
  try { m = JSON.parse(fs.readFileSync(marker(P), 'utf8')); } catch {}
  const from = m.version || 1;
  if (from >= VERSION) return;
  if (from < 2) require('../../memory/record/raw').importLegacy(log);
  if (from < 3) tidy3(P, log);
  if (from < 4) { const { done } = relocate(P, movesOf(4), log); if (done.length) log(`instance: ${done.length} mark${done.length === 1 ? '' : 's'} moved to state/marks`); }
  if (from < 7) { seedUpdates(P, log); m = P.readObject(marker(P)); refolder(P, log); leftFolders(P, log); try { spawnSync(P.PY, [path.join(P.SETUP, 'notskynet_paths.py')], { windowsHide: true, timeout: 30000 }); } catch {} }      // (first the product's own texts as they are now: one that is not his is not rewritten but replaced)
  m.version = VERSION;
  fs.writeFileSync(marker(P), JSON.stringify(m, null, 2));
  log(`instance upgraded to version ${VERSION}`);
}

// ---- the brain (app/core/memory/brain/README.md): the person's pages, in a folder of their own that other AIs use too ----
// has he kept notes in his own folder? (the record of what was said, brain/raw, stays there either way)
function hasNotes(P) {
  const list = (d) => { try { return fs.readdirSync(d); } catch { return []; } };
  const text = (f) => { try { return fs.readFileSync(f, 'utf8').replace(/\r\n/g, '\n').trim(); } catch { return ''; } };
  const mine = text(path.join(P.BRAIN, 'profile.md'));
  return ['journal', 'research', 'notes'].some((d) => list(path.join(P.BRAIN, d)).length)
    || list(P.BRAIN).some((n) => n.endsWith('.md') && !CORE_NOTES.has(n)) || (!!mine && mine !== text(path.join(P.STARTER, 'brain', 'profile.md')));
}

// who reads for the brain, by who thinks for him (app/core/memory/learn/worker.py)
function readerFor(set) {
  const id = process.env.NOTSKYNET_HARNESS || set.harness || 'claude-code', of = set[id] || {}, held = /^(?:opencode:)?ollama\/(.+)$/.exec(String(of.model || ''));
  if (id === 'claude-code') return { worker: 'claude', model: 'sonnet' };
  if (id === 'codex') return { worker: 'codex', model: '' };
  const own = /^(?:opencode:)?local\/(.+)$/.exec(String(of.model || '')), url = set.local && set.local.url;
  if (own && url) return { worker: 'local', model: own[1], url };
  return held && !/[:-]cloud$/i.test(held[1]) ? { worker: 'ollama', model: held[1] } : null;
}
// While he is told to stay on this PC (features/models/fulllocal.js), so does the brain's reader. null: as it was.
function readsHere(P, worker) {
  if (!P.SHARED || (!process.env.BRAIN_SETTINGS && !P.REAL)) return;
  const file = path.join(P.brainSettings(), 'settings.json'), { meanwhile, ...rest } = P.readObject(file);
  if (worker || meanwhile) P.writeJson(file, worker ? { ...rest, meanwhile: worker } : rest, 2);
}

// A new assistant gets a brain, and keeps what he learns there. One that has notes of its own, or names a brain, is left
// as it is. A trial beside the real one (another NOTSKYNET_HOME) gets one only where BRAIN_HOME says: never the person's.
function newBrain(P, log = () => {}) {
  const set = fs.existsSync(P.SETTINGS) ? P.readJson(P.SETTINGS) : {};
  if (!set || typeof set !== 'object' || Array.isArray(set) || (set.brain && (set.brain.home || set.brain.code)) || hasNotes(P)) return false;
  const given = process.env.BRAIN_HOME;
  if (!given && !P.REAL) return false;
  const there = [P.HOME_REAL, P.HOME_OLD].map(P.pagesIn).find((d) => fs.existsSync(path.join(d, 'me')));      // (one that is there is used, by whichever name)
  const home = path.resolve(given || there || path.join(P.HOME_REAL, 'wiki')), reads = readerFor(set);
  // (what is said is read by the AI they chose to think with, or by none: never sent to another one unasked)
  if (!reads) { log('brain: none was made, the AI they use cannot read for it (app/core/memory/brain/README.md, "worker"): his notes stay in his own folder'); return false; }
  const file = path.join(P.brainSettings(home), 'settings.json');
  if (!P.readObject(file).worker) P.writeJson(file, { ...P.readObject(file), ...reads }, 2);
  const r = spawnSync(P.PY, ['-m', 'brain', 'start'], { cwd: P.WIKI, env: { ...process.env, BRAIN_HOME: home, PYTHONUTF8: '1' }, encoding: 'utf8', windowsHide: true, timeout: 60000 });
  if (r.status !== 0) { log(`brain: none was made (${String(r.stdout || r.stderr || (r.error && r.error.message) || 'it did not answer').trim().split('\n').pop().slice(0, 300)})`); return false; }
  if (!P.writeJson(P.SETTINGS, { ...set, brain: { ...set.brain, home } }, 2)) { log('brain: the settings could not be written, so it is not used yet'); return false; }
  again(P);
  log(`brain: ${r.stdout.trim()}`);
  return true;
}
// where things are was worked out when paths.js was loaded: once more, into the same object, which every part shares
function again(P) {
  const at = require.resolve('../settings/paths');
  delete require.cache[at];
  Object.assign(P, require('../settings/paths'));
  require.cache[at].exports = P;
}

// whether the brain's program is the product's own, not a library that is elsewhere
const oursIs = (P) => P.SHARED && path.resolve(P.SHARED_CODE || P.WIKI).toLowerCase() === path.resolve(P.WIKI).toLowerCase();

// 28 Dec 2026: nothing of this project runs on the PC without him. The brain's program is his to start, and it goes by the
// "owner" file he touches every minute: a few minutes after he is gone it ends (app/core/memory/brain/__main__.py). A restart is shorter
// than that, so a reading goes on through it. What started it at every sign-in to Windows by itself is taken away. A brain
// that is used without him has no such file, and runs as it did.
// In that file stands what they switched off of the accounts both use (off(): the names of the connectors): one switch, and
// the brain reads none of it either (app/core/memory/read/settings.py, switched_off).
// And the hour of reading that has come (hour): with him it is his clock (clock.js, which calls this every minute) that says when
// the brain reads; without him, or once he is gone, it goes by its own (settings.py, told_hour).
function keepBrain(P, log = () => {}, off = () => [], read = '') {
  if (!oursIs(P) || (!process.env.BRAIN_HOME && !P.REAL)) return null;
  const file = path.join(P.brainSettings(), 'owner'), beat = () => { let names = []; try { names = off(); } catch (e) { log(`brain: what is switched off could not be told: ${e.message}`); return; } P.writeJson(file, { pid: process.pid, off: names, gate: { at: P.ENDPOINT, keys: P.data('gateway.json'), read }, hour: came([].concat(P.readObject(path.join(P.brainSettings(), 'settings.json')).reads || '22:00')) / 1000 }); };       // (gate: where an AI that may act is let in, mind/gate.js; read: the key to what the core reads of their accounts, incoming.js)
  beat();
  const link = path.join(process.env.APPDATA || '', 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup', 'Brain.lnk');
  if (fs.existsSync(link) && !process.env.BRAIN_HOME) {
    try { fs.unlinkSync(link); log('brain: it no longer starts with Windows by itself, only with him'); } catch { log('brain: it still starts with Windows by itself (that could not be taken away)'); }
  }
  return beat;
}

// The brain's own program (python -m brain run), outside this process tree: a restart does not cut a reading off. One that runs
// already keeps its lock, and this one ends at once. A brain with a library that is elsewhere has its own way of running.
function runBrain(P, log = () => {}) {
  if (!oursIs(P)) return;
  const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^(NOTSKYNET_|PYTHON|ASSISTANT$)/i.test(k)));       // (nothing of this run, above all not its key)
  // (a process made this way gets none of this environment unless it is handed over)
  const ask = '$s = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ EnvironmentVariables = [string[]]@(Get-ChildItem env: | ForEach-Object { "$($_.Name)=$($_.Value)" }) }; '
    + '$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $env:BRAIN_LINE; CurrentDirectory = $env:BRAIN_AT; ProcessStartupInformation = $s }; exit $r.ReturnValue';
  execFile('powershell.exe', ['-NoProfile', '-Command', ask], { windowsHide: true, timeout: 30000,
    env: { ...env, NOTSKYNET_HOME: P.INSTANCE, BRAIN_HOME: P.KNOWLEDGE, BRAIN_LINE: `"${P.PYW}" -m brain run`, BRAIN_AT: path.resolve(P.WIKI) } }, (e) => { if (e) log(`brain: its program was not started (${String(e.message).split('\n')[0].slice(0, 160)})`); });
}

// 29 Dec 2026: an older version laid the program beside the pages, and AIs were plugged in there. Each start connects anew those
// that still are (app/gateway/read/connect.py, replug), and when none is, that old copy goes: spare, its folder, when nothing on
// the screen goes by it either (moved.js). What a program still holds stays, and the next start tries again.
function clearOld(P, log = () => {}, spare = '') {
  if (!oursIs(P) || !P.REAL) return;
  execFile(P.PY, ['-m', 'brain', 'replug', '--as', 'app'], { cwd: P.WIKI, windowsHide: true, timeout: 600e3, env: { ...process.env, BRAIN_HOME: P.KNOWLEDGE, PYTHONUTF8: '1' } }, (e, out) => {
    for (const line of String(out || '').split(/\r?\n/)) if (line.trim()) log(`brain: ${line.trim()}`);
    if (e) return log(e.code === 3 ? 'brain: the old copy of its program stays, an AI still goes by it' : 'brain: whether an AI still goes by an older place could not be told');
    if (spare) fs.rm(spare, { recursive: true, force: true }, (err) => log(err ? `brain: the old copy of its program is still held (${err.code}): the next start tries again` : 'brain: the old copy of its program is gone'));
  });
}

// puts data/ back and sets the instance aside (nothing is deleted)
function rollback(P, log = console.log) {
  const legacy = path.join(P.ROOT, 'data');
  if (!fs.existsSync(legacy + '.migrated')) return log('nothing to roll back: no data.migrated');
  if (fs.existsSync(legacy)) return log('data/ exists already: not touching it');
  fs.renameSync(legacy + '.migrated', legacy);
  const aside = path.join(path.dirname(P.INSTANCE), `.notskynet.rolled-back-${Date.now()}`);       // (his part only: in one folder with the pages, those stay)
  fs.mkdirSync(aside);
  for (const d of new Set([P.CONFIG, P.BRAIN, P.STATE])) if (fs.existsSync(d)) fs.renameSync(d, path.join(aside, path.basename(d)));
  try { fs.rmdirSync(P.INSTANCE); } catch {}                                       // (only when nothing else is in it)
  log(`rolled back: data/ restored, the instance is at ${aside}`);
}

module.exports = { ensure, readerFor, readsHere, newBrain, keepBrain, runBrain, clearOld, rollback, plan, target, VERSION, newSeedSkills, tidy3, seedUpdates, seedHash, seedFiles, movesOf, swapsOf };

if (require.main === module) {
  const P = require('../settings/paths');
  const arg = process.argv[2];
  if (arg === '--rollback') rollback(P);
  else if (arg === '--dry') {
    const legacy = path.join(P.ROOT, 'data');
    if (fs.existsSync(marker(P))) console.log(`instance exists: ${P.INSTANCE}`);
    else if (fs.existsSync(legacy)) for (const [a, b] of plan(P, legacy)) console.log(`${path.relative(P.ROOT, a)} -> ${b}`);
    else console.log(`fresh install: ${P.INSTANCE} from starter/`);
  } else ensure(P, console.log);
}
