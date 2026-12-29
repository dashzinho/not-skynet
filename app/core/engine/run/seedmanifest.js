// After changing starter/brain/instructions.md or a seed skill, run `node app/core/engine/run/seedmanifest.js` and commit starter/manifest.json with it (the self-test fails until you do).
//
// starter/manifest.json: for each seed file the mind reads (his instructions and every skill), the SHA-256 of every
// version the product ever shipped, oldest first, over the text with LF line ends. app/core/engine/run/instance.js reads it on
// every start (seedUpdates): an instance file that is still one of these was never touched by its person, so it is
// brought up to the current one; anything else is theirs and is left. (15 Dec 2026: the instructions were rewritten
// and the instance that was running had to be updated by hand.)
// The versions come from git (`git log --follow`, `git show <rev>:<path>`), plus the file as it is now in the working
// tree; each older version is also counted as the sorting of 6 Dec 2026 left it in an instance (instance.js tidy3
// rewrote {STATE}/x to {STATE}/marks/x in his texts: that was the product's doing, not an edit of theirs).
// Hashes already in the manifest are kept (a shallow clone has no history to read them from again).
//   node app/core/engine/run/seedmanifest.js           write starter/manifest.json
//   node app/core/engine/run/seedmanifest.js --check   exit code 1 if a seed file's current text is not in it
'use strict';
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const I = require('./instance');

const ROOT = path.resolve(__dirname, '..', '..', '..', '..');
const STARTER = path.join(ROOT, 'starter');
const FILE = path.join(STARTER, 'manifest.json');
const git = (...a) => execFileSync('git', a, { cwd: ROOT, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, stdio: ['ignore', 'pipe', 'ignore'] });

// every version of one seed file in the history, oldest first (the path it had in each commit: it may have moved)
function versions(rel) {
  const out = [];
  let log = '';
  try { log = git('log', '--follow', '--format=%x00%H', '--name-only', '--', `starter/${rel}`); } catch { return out; }
  for (const block of log.split('\0').slice(1)) {
    const [rev, ...names] = block.split('\n').map((s) => s.trim()).filter(Boolean);
    for (const name of names) { try { out.push(git('show', `${rev}:${name}`)); } catch {} }
  }
  return out.reverse();
}

function build() {
  let old = {};
  try { old = JSON.parse(fs.readFileSync(FILE, 'utf8')).files || {}; } catch {}
  const swaps = I.swapsOf(I.movesOf(3));
  const sorted = (t) => { let u = t; for (const [a, b] of swaps) u = u.split(a).join(b); return u; };
  const files = {};
  for (const rel of I.seedFiles({ STARTER })) {
    const hashes = [...(old[rel] || [])];
    const add = (t) => { const h = I.seedHash(t); if (!hashes.includes(h)) hashes.push(h); };
    for (const t of versions(rel)) { add(t); add(sorted(t)); }
    // (15 Dec 2026: instance.js updates an instance only to the LAST entry, so the text as it is now is always the
    // last one, also when it is a version shipped before: a seed file put back to an earlier text)
    const cur = I.seedHash(fs.readFileSync(path.join(STARTER, ...rel.split('/')), 'utf8'));
    if (hashes.includes(cur)) hashes.splice(hashes.indexOf(cur), 1);
    hashes.push(cur);
    files[rel] = hashes;
  }
  return files;
}

function missing() {
  let have = {};
  try { have = JSON.parse(fs.readFileSync(FILE, 'utf8')).files || {}; } catch {}
  return I.seedFiles({ STARTER }).filter((rel) => (have[rel] || []).slice(-1)[0] !== I.seedHash(fs.readFileSync(path.join(STARTER, ...rel.split('/')), 'utf8')));
}

if (require.main === module) {
  if (process.argv[2] === '--check') {
    const m = missing();
    if (m.length) console.log(`not the last entry of starter/manifest.json at their current text:${m.join(', ')} (run: node app/core/engine/run/seedmanifest.js)`);
    process.exit(m.length ? 1 : 0);
  }
  const files = build();
  const doc = { _: 'SHA-256 (text with LF line ends) of every version the product shipped of each seed file the mind reads, oldest first. Written by app/core/engine/run/seedmanifest.js; read by app/core/engine/run/instance.js (seedUpdates). Never edited by hand.', files };
  fs.writeFileSync(FILE, JSON.stringify(doc, null, 1) + '\n');
  console.log(`starter/manifest.json: ${Object.keys(files).length} files, ${Object.values(files).reduce((n, h) => n + h.length, 0)} versions`);
}

module.exports = { build, missing, versions };
