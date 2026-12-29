// What the health check finds that the app can put right, it puts right, and he says in a sentence what he changed.
// A row of engine/run/doctor.py that names a cure is his to deal with, not the person's. The check runs a few minutes
// after a start and once a day.
//
// A cure is a small, reversible change, listed here: adding one is adding an entry. A setting is changed at most once in
// thirty days: when the person puts it back, that is their word, and he does not argue. What was only missing is tried
// again after `again`; apply() may return a promise, and then nothing is said before it has worked.
//
// Why (20 Dec 2026): the check said what was wrong and what to do about it, and left the doing to someone who was
// expected to understand a settings file. "Not enough memory for this voice" is his to solve.
'use strict';
const fs = require('fs'), path = require('path');
const { execFile } = require('child_process');
const { every } = require('./clock');

const AFTER = 4 * 60, EVERY = 24 * 3600, AGAIN_MS = 30 * 24 * 3600 * 1000;

const CURES = {
  'voice-kokoro': {
    apply(J) { J.settings.voiceEngine = 'kokoro'; J.save(); },
    say: (r) => `My natural voice does not fit this PC: ${r.why}. I have switched to my lighter voice.`,
  },
  // (an update made by a version that did not look at the Python packages leaves the new ones out)
  'python-packages': {
    again: 24 * 3600 * 1000,
    apply: (J) => new Promise((ok, no) => execFile(J.P.PY, [path.join(J.P.ROOT, 'app', 'core', 'engine', 'run', 'update.py'), 'packages'], { windowsHide: true, timeout: 30 * 60000 }, (e, out) => {
      let r = {}; try { r = JSON.parse(String(out).trim().split('\n').pop()); } catch {}
      if (r.ok) ok(); else no(new Error(r.why || (e && e.message) || 'no answer'));
    })),
    say: () => 'Some of my Python packages were missing. I have installed them.',
  },
  'brain-run': { again: 0, apply: (J) => require('./instance').runBrain(J.P, J.log) },
};

module.exports = function cure(J) {
  const FILE = path.join(J.P.STATE, 'cures.json');
  const read = () => { try { return JSON.parse(fs.readFileSync(FILE, 'utf8')) || {}; } catch { return {}; } };
  const keep = (name, was) => { const done = read(); if (was) done[name] = was; else delete done[name]; try { fs.mkdirSync(path.dirname(FILE), { recursive: true }); fs.writeFileSync(FILE, JSON.stringify(done) + '\n'); } catch {} };
  const doing = new Set();
  // -> the names of the cures applied now
  function heal(rows, now = Date.now()) {
    const done = read(), applied = [];
    for (const r of Array.isArray(rows) ? rows : []) {
      const c = r && r.ok === false && r.cure && CURES[r.cure];
      if (!c || applied.includes(r.cure) || doing.has(r.cure)) continue;
      if (done[r.cure] && now - done[r.cure].at < (c.again ?? AGAIN_MS)) { J.log(`health: ${r.what}: tried once lately, left as it is`); continue; }
      const tried = { at: now, why: String(r.why || '').slice(0, 200) };
      const could = () => { J.log(`health: put right by himself: ${r.what} (${r.why})`); if (J.announce && c.say) J.announce(c.say(r), 'health', { phone: false }); };
      const couldNot = (e) => J.log(`health: could not put right ${r.what}: ${String(e && e.message || e).slice(0, 200)}`);
      let later; try { later = c.apply(J); } catch (e) { couldNot(e); continue; }
      applied.push(r.cure);
      if (!later) { keep(r.cure, tried); could(); continue; }
      doing.add(r.cure);
      // (a failed one is written down: until it is tried again, doctor.py puts it to the person)
      later.then(() => { keep(r.cure); could(); }, (e) => { keep(r.cure, tried); couldNot(e); }).finally(() => doing.delete(r.cure));
    }
    return applied;
  }
  const check = () => { if (J.doctor) J.doctor.run((m) => heal(m.rows)); };
  J.cure = { heal, check, CURES: Object.keys(CURES) };
  every(J, 'cure', EVERY, check, AFTER);
};
