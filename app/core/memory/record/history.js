// The brain's history: the brain is its own git repository (never pushed anywhere), so how he grew can be read back
// and any bad change undone. Every change is a commit with a one-line reason. The raw record is not in it (it is
// append-only already, and forgetting must be able to take things out of it for good).
//
//   ensure()            make the brain a repository if it is not one yet
//   commit(reason)      commit whatever changed (no-op when nothing did); calls back with the commit id or null
//   revert(id, why)     undo one commit (a new commit, nothing lost)
//   revertSince(base, why, keep)  undo everything after base in one commit, keeping the paths in keep
//   forgetHistory()     after a "forget": the history is squashed into one commit, so nothing forgotten survives in it
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');
const P = require('../../engine/settings/paths');

// (his settings lie in the same folder: keys and voiceprint are never in its history)
const IGNORE = ['raw/', '/settings/', '*.tmp', '.DS_Store', 'Thumbs.db'].join('\n') + '\n';
let onError = () => {};

const DIR = P.BRAIN;
let queue = Promise.resolve();
const git = (args) => new Promise((res) => execFile('git', ['-C', DIR, ...args], { windowsHide: true, timeout: 60000 },
  (err, out, errOut) => res({ ok: !err, out: String(out || '').trim(), err: String(errOut || (err && err.message) || '').trim() })));
// one git command at a time, in order
const serial = (fn) => (queue = queue.then(fn, fn));

function ensure() {
  return serial(async () => {
    fs.mkdirSync(DIR, { recursive: true });
    const list = path.join(DIR, '.gitignore');
    if (!fs.existsSync(list)) fs.writeFileSync(list, IGNORE);
    else if (!/^\/settings\/\r?$/m.test(fs.readFileSync(list, 'utf8'))) fs.appendFileSync(list, '\n/settings/\n');
    const there = fs.existsSync(path.join(DIR, '.git'));
    if (!there && !(await git(['init', '-q'])).ok) return false;
    // (...and said once more where no undone commit takes it away)
    const own = path.join(DIR, '.git', 'info', 'exclude');
    try { if (!/^\/settings\/\r?$/m.test(fs.existsSync(own) ? fs.readFileSync(own, 'utf8') : '')) { fs.mkdirSync(path.dirname(own), { recursive: true }); fs.appendFileSync(own, '\n/settings/\n'); } } catch {}
    if (there) return true;
    await git(['config', 'user.name', 'Assistant']);
    await git(['config', 'user.email', 'assistant@localhost']);
    await git(['config', 'core.autocrlf', 'false']);
    await git(['add', '-A']);
    await git(['commit', '-q', '-m', 'The brain as it was when its history began']);
    return true;
  });
}

function commit(reason) {
  return serial(async () => {
    if (!fs.existsSync(path.join(DIR, '.git'))) return null;
    await git(['add', '-A']);
    const st = await git(['status', '--porcelain']);
    if (!st.ok || !st.out) return null;
    const msg = String(reason || 'learnt something').replace(/\s+/g, ' ').trim().slice(0, 200);
    const r = await git(['commit', '-q', '-m', msg]);
    if (!r.ok) { onError(new Error(r.err || 'git commit failed')); return null; }
    return (await git(['rev-parse', '--short', 'HEAD'])).out || null;
  });
}

function revert(id, why) {
  return serial(async () => {
    const r = await git(['revert', '--no-edit', id]);
    if (!r.ok) { await git(['revert', '--abort']); return false; }
    if (why) await git(['commit', '--amend', '-q', '-m', `Undo ${id}: ${String(why).slice(0, 160)}`]);
    return true;
  });
}

// Undo every commit after `base` in one new commit, except the paths in `keep` (23 Nov 2026: undoing a bad tidy
// also threw away the day's journal page it had written, which is a record of the day, not a reorganisation).
function revertSince(base, why, keep = []) {
  return serial(async () => {
    const tip = (await git(['rev-parse', '--short', 'HEAD'])).out;
    if (!tip || !base || tip === base) return true;               // nothing since: nothing to undo
    const r = await git(['revert', '--no-commit', `${base}..${tip}`]);
    if (!r.ok) { await git(['revert', '--abort']); return false; }
    for (const k of keep) await git(['checkout', tip, '--', k]);    // fails harmlessly when the path is not there
    const st = await git(['status', '--porcelain']);
    if (st.ok && !st.out) { await git(['revert', '--quit']); return true; }
    const c = await git(['commit', '-q', '-m', `Undo ${base}..${tip}${why ? `: ${String(why).slice(0, 160)}` : ''}`]);
    if (!c.ok) { await git(['revert', '--abort']); return false; }
    return true;
  });
}

function forgetHistory() {
  return serial(async () => {
    if (!fs.existsSync(path.join(DIR, '.git'))) return false;
    const branch = (await git(['rev-parse', '--abbrev-ref', 'HEAD'])).out || 'master';
    await git(['checkout', '-q', '--orphan', 'forgotten']);
    await git(['add', '-A']);
    await git(['commit', '-q', '-m', 'History reset after forgetting something']);
    await git(['branch', '-D', branch]);
    await git(['branch', '-m', branch]);
    await git(['reflog', 'expire', '--expire=now', '--all']);
    await git(['gc', '-q', '--prune=now']);
    return true;
  });
}

const log = (n = 20) => serial(async () => (await git(['log', `-${n}`, '--pretty=%h %ad %s', '--date=format:%Y-%m-%d %H:%M'])).out);
const head = () => serial(async () => (await git(['rev-parse', '--short', 'HEAD'])).out || null);

module.exports = { ensure, commit, revert, revertSince, forgetHistory, log, head, DIR, onError: (fn) => { onError = fn; } };
