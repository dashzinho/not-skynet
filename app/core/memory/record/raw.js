// The raw record (docs/ARCHITECTURE.md, contract 2): everything that happened, append-only, one file per day:
//   brain/raw/YYYY-MM-DD.jsonl   {"id": "r-20261121-000123", "at": ISO time, "t": epoch seconds, "kind": "turn", ...}
// kinds: turn (role, text), feedback, page, event, research, unheard (text: what they cut off). Nothing edits it except forget (memory/record/forget.py).
// It is the ground truth: everything else in the brain can be rebuilt from it.
'use strict';
const fs = require('fs');
const path = require('path');
const P = require('../../engine/settings/paths');

const DIR = P.RAW;
const BENCH = 'bench';     // `via` of a turn of the live benchmarks (raw.py says the same)
const day = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
let seq = { day: '', n: 0 };
// a write that fails loses memory: whoever runs the brain is told (memory/record/index.js reports it to the healer)
let onError = () => {};

function nextId(d) {
  const k = day(d);
  if (seq.day !== k) {
    let n = 0;
    // (the highest number there, not how many lines: after a forget there are fewer, and an id was given out twice)
    // (a line that was cut off, by a crash or a power cut, is ended: the next one would be lost with it)
    const f = path.join(DIR, `${k}.jsonl`);
    try { const had = fs.readFileSync(f, 'utf8'); if (had && !had.endsWith('\n')) fs.appendFileSync(f, '\n'); for (const m of had.matchAll(/^\{"id":\s*"r-\d{8}-(\d+)"/gm)) n = Math.max(n, +m[1]); } catch {}
    seq = { day: k, n };
  }
  seq.n += 1;
  return `r-${k.replace(/-/g, '')}-${String(seq.n).padStart(6, '0')}`;
}

// adds one entry; returns its id
function append(kind, fields = {}, when = new Date()) {
  const e = { id: nextId(when), at: when.toISOString(), t: Math.round(when.getTime() / 1000), kind, ...fields };
  try { fs.mkdirSync(DIR, { recursive: true }); fs.appendFileSync(path.join(DIR, `${day(when)}.jsonl`), JSON.stringify(e) + '\n'); } catch (err) { onError(err); }
  return e.id;
}

// the entries of the last `days` days (newest last), optionally only some kinds
function recent(days = 2, kinds = null) {
  const out = [];
  let files = [];
  try { files = fs.readdirSync(DIR).filter((f) => /^\d{4}-\d{2}-\d{2}\.jsonl$/.test(f)).sort().slice(-Math.max(1, days)); } catch {}
  for (const f of files) {
    let lines = [];
    try { lines = fs.readFileSync(path.join(DIR, f), 'utf8').split('\n'); } catch {}
    for (const l of lines) {
      if (!l.trim()) continue;
      try { const e = JSON.parse(l); if (!kinds || kinds.includes(e.kind)) out.push(e); } catch {}
    }
  }
  return out;
}

// once: an older brain's conversation.jsonl and feedback.jsonl become the raw record (the old files go to state/backups)
function importLegacy(log = () => {}) {
  const legacy = [[P.data('brain', 'conversation.jsonl'), (e) => ({ kind: 'turn', role: e.role, text: e.text })],
    [P.data('feedback.jsonl'), (e) => { const { t, ...rest } = e; return { ...rest, kind: 'feedback', what: rest.kind }; }]];
  const all = [];
  for (const [f, map] of legacy) {
    let lines = [];
    try { lines = fs.readFileSync(f, 'utf8').split('\n').filter(Boolean); } catch { continue; }
    for (const l of lines) { try { const e = JSON.parse(l); if (e && e.t) all.push({ t: e.t, ...map(e) }); } catch {} }
  }
  if (!all.length) return 0;
  all.sort((a, b) => a.t - b.t);
  for (const e of all) { const { t, kind, ...fields } = e; append(kind, fields, new Date(t * 1000)); }
  const bk = P.data('backups', `brain-before-raw-${Date.now()}`);
  fs.mkdirSync(bk, { recursive: true });
  for (const [f] of legacy) { try { if (fs.existsSync(f)) fs.renameSync(f, path.join(bk, path.basename(f))); } catch {} }
  log(`brain: ${all.length} old entries are now the raw record (old files in ${bk})`);
  return all.length;
}

module.exports = { append, recent, importLegacy, DIR, BENCH, day, onError: (fn) => { onError = fn; } };
