// The guards are what they were when they were last tested: looked at once, when the app starts.
// 14 Dec 2026, review. What keeps the product from being changed in place is a list of the ways a command can write
// (engine/guard/changegate.py), and a list is never whole: a write spelled a way it does not know lands in the product folder
// with no test run, and the files it could land in include the guards themselves. A guard changed that way would go
// on answering "go ahead" with nobody the wiser. The product changes only by a person's hand, in a worktree that is tested and
// then merged (evolve/change.py), so in the folder that runs, every safety file is exactly the one git holds. At start the
// two are compared, and a difference is put in the repair record and said.
// This finds a change; it does not prevent one, and a change that was also committed is not found. Offers
// J.guardCheck(cb): cb({ ok, changed: [files], why }).
'use strict';
const path = require('path');
const { execFile } = require('child_process');

// what decides whether something is done without their yes, and whose word a yes is
const FILES = ['app/core/engine/guard/guard.py', 'app/core/engine/guard/guard_io.py', 'app/core/engine/guard/guard_more.py', 'app/core/engine/guard/guard_code.py', 'app/core/engine/guard/guard_local.py','app/core/engine/guard/guard_routine.py', 'app/core/engine/guard/act.py', 'app/core/engine/guard/asks.js', 'app/core/engine/guard/judge.js', 'app/core/engine/guard/guard_send.py', 'app/core/engine/guard/trust.py',
  'app/core/engine/guard/guard_unattended.py', 'app/core/engine/guard/guard_wall.py',
  // 22 Dec 2026: these decide too, and were not named. (tests/cases/every_guard_file_is_watched.py follows the guards'
  // own imports, so the next one split off cannot be left out.)
  'app/core/engine/guard/guard_records.py', 'app/core/engine/guard/guard_trust.py', 'app/core/mind/mailtimer.py', 'app/core/engine/guard/created.py', 'app/core/engine/settings/notskynet_paths.py', 'app/core/engine/settings/layout.json',
  'app/core/engine/guard/changegate.py', 'app/features/models/opencode/guard/guard.js', 'app/features/models/codex/guard.py', 'app/features/models/codex/index.js', 'app/core/engine/guard/guardproof.js', 'app/core/engine/plugs/harness.js', 'app/core/engine/guard/consent.py', 'app/core/engine/guard/turnsig.py', 'app/core/engine/guard/screenrisk.py', 'app/core/mind/pilot.js',
  'app/core/engine/run/instancecheck.py', 'app/core/engine/guard/lands.py', 'app/core/evolve/change.py', 'app/core/evolve/fixguard.py', 'app/core/engine/run/server.js', 'app/core/engine/guard/guardcheck.js', 'app/features/presence/watch.py',
  // 15 Dec 2026, security review: what becomes his standing instructions at a start, and what decides that it does.
  // An instance nobody touched takes its instructions and skills from starter/ (engine/run/instance.js, seedUpdates), by the
  // list in starter/manifest.json. (A folder is named as git takes it: every file git holds under it.)
  'starter/brain', 'starter/manifest.json', 'app/core/engine/run/instance.js', 'app/core/engine/run/seedmanifest.js',
  // what may be written in the brain, and what of it only the person may ask for
  'app/core/memory/write/write.py', 'app/core/memory/write/keys.py', 'app/core/memory/write/quote.py', 'app/core/memory/write/outside.py', 'app/core/memory/brain/__init__.py', 'app/core/memory/brain/__main__.py', 'app/core/memory/read/store.py', 'app/core/memory/read/settings.py', 'app/core/memory/learn/links.py', 'app/core/memory/learn/projects.py', 'app/core/memory/learn/mains.py', 'app/gateway/read/connect.py', 'app/gateway/act/gate.py',
  // 26 Dec 2026: what it may read by itself, whose yes that is, and what is left out before an AI sees it
  'app/core/memory/learn/ask.py', 'app/core/memory/learn/lookup.py', 'app/features/sources', 'app/core/memory/learn/intake.py'];

// the lines of `git status --porcelain` -> the files they name (a renamed file is named by both its names)
function changedIn(porcelain) {
  const out = [];
  for (const line of String(porcelain || '').split(/\r?\n/)) {
    if (line.length < 4) continue;
    for (const f of line.slice(3).split(' -> ')) out.push(f.trim().replace(/^"|"$/g, ''));
  }
  return out;
}

// 15 Dec 2026, security review: git was asked with --untracked-files=no, so a file it has never seen was not there
// for this check, and that is what a skill dropped into starter/ is (engine/run/instance.js adds a skill the product gained;
// it now asks the manifest too), and a file dropped into app/features/sources is a source of the brain (documents.py there; also one .gitignore covers).
// In those two, and only there, a file git does not hold is named like a changed one:
// nothing of the product is written there by running it. Still one question to git, of the named files and starter/
// alone (it walks no other folder; some 20 ms here); what it says of the rest of starter/ that this check never named
// (starter/config, starter/state as git holds them) is left out as before.
const named = (f) => FILES.some((n) => f === n || f.startsWith(`${n}/`));
function check(root, cb, run = execFile) {
  run('git', ['-C', root, 'status', '--porcelain', '--untracked-files=all', '--ignored', '--', ...FILES, 'starter'], { windowsHide: true, timeout: 20000 }, (err, stdout) => {
    // (not a git folder, or no git on this PC: there is nothing to compare with, and that is said in the log only)
    if (err) return cb({ ok: true, changed: [], why: `not compared (${String(err.message || err).split('\n')[0].slice(0, 120)})` });
    const lines = String(stdout || '').split(/\r?\n/).filter((l) => (l.startsWith('!! ') ? changedIn(l).some((f) => f.startsWith('app/features/sources/') && !f.includes('__pycache__')) : l.startsWith('?? ') ? changedIn(l).some((f) => /^(?:starter|app\/features\/sources)\//.test(f)) : changedIn(l).some(named)));
    const changed = changedIn(lines.join('\n'));
    cb({ ok: !changed.length, changed, why: '' });
  });
}

module.exports = function guardcheck(J) {
  J.guardCheck = (cb) => check(J.P.ROOT, cb);
  // after the start, so a slow disk never delays the first word
  const t = setTimeout(() => J.guardCheck((r) => {
    if (r.why) { J.log(`guards: ${r.why}`); return; }
    if (r.ok) { J.log('guards: as tested'); return; }
    const names = r.changed.map((f) => path.basename(f)).join(', ');
    J.healer.incident('guards', `safety files differ from the tested ones: ${r.changed.join(', ')}`, 'reported; nothing was put back',
      // (the person who builds Assistant edits these on purpose: it is written down for them, not said every start)
      J.settings && J.settings.developer ? {} : { tell: `Some of my safety files were changed outside a tested change: ${names}. Until that is looked at, do not take my word that I asked before acting.` });
  }), 15000);
  if (t.unref) t.unref();
};
module.exports.check = check;
module.exports.FILES = FILES;
