// Settings (data/settings.json): his choices from Settings and by voice. Numeric tuning has a default and
// limits. Old keys from earlier versions are moved to their new names once, so nothing he chose is lost.
'use strict';
const fs = require('fs');
const path = require('path');
const P = require('./paths');
const BACKUPS = path.join(P.STATE, 'backups');
const GOOD = path.join(BACKUPS, 'settings.good.json');   // the last copy that was saved whole

// Numeric tuning: [default, min, max]. Those in EAR_KEYS go to the listener (EAR_KEYS).
const TUNING = {
  silence: [2, 0.8, 10],          // seconds of quiet that end a request (a complete short sentence ends it sooner: ears/listener.py turn_limit)
  startTimeout: [8, 3, 30],       // seconds to wait for him to start after the wake word
  followTimeout: [6, 2, 30],      // seconds to wait for an answer in follow-up mode
  openMinutes: [5, 1, 30],        // open conversation: minutes after an exchange in which he is spoken to without his name
  sensitivity: [0.35, 0.1, 0.9],  // wake-word score threshold (lower = easier to wake)
  turnModel: [1, 0, 2],           // the model that hears whether he is done (ears/turnend.py): 0 off, 1 its opinion is logged with each request and it may cut a long patient wait to 1.5 s, 2 it also shortens or lengthens the others a little
  volume: [1, 0, 2],              // loudness of replies and chimes (1 = normal, 2 = boosted)
  speed: [1.05, 0.7, 1.6],        // speech rate of replies
  maxChars: [1400, 150, 3000],    // how much of a reply is read aloud (the length itself follows the question)
  nudgesPerDay: [3, 0, 12],       // how many things Assistant may mention unasked in a day (features/reminders/nudger.js; his own deadlines and reminders are never counted)
};
const EAR_KEYS = { silence: 'silence', startTimeout: 'start', followTimeout: 'follow', sensitivity: 'wake', volume: 'volume', turnModel: 'turn' };

// harness: which agent harness runs his requests (a folder in harnesses/). Each harness keeps its own options under
// its name, for example "claude-code": { provider: "kimi" } or "opencode": { model: "opencode/..." }.
function migrate(s) {
  if (s.agent && !s.harness) s.harness = s.agent === 'opencode' ? 'opencode' : 'claude-code';
  s['claude-code'] = s['claude-code'] || {};
  s.opencode = s.opencode || {};
  const cc = s['claude-code'];
  // GLM and the automatic provider switching on a usage limit were dropped (21 Nov 2026)
  if (cc.provider === 'glm') delete cc.provider;
  delete cc.fallback; delete cc.swap;
  if (s.opencodeModel && !s.opencode.model) s.opencode.model = s.opencodeModel;
  for (const k of ['agent', 'backend', 'glmFallback', 'quickModel', 'opencodeModel', 'opencodeQuickModel']) delete s[k];
  delete cc.quickModel; delete s.opencode.quickModel;      // the quick lane is gone (23 Nov 2026)
  // how he is spoken to: "name" (By name: his name first, then a short listening after each reply) or "open" (Open
  // conversation: ears/openconv.py). "openTrial": true counts, in By name, what Open conversation would have answered, and in
  // Open conversation what "openSoon": true (any words in the first minute) would have.
  if (s.talk !== 'open') s.talk = 'name';
  if (s.maxChars === 600) s.maxChars = 1400;      // the old default cut real answers short
  return s;
}

const read = (f) => { const v = JSON.parse(fs.readFileSync(f, 'utf8').replace(/^﻿/, '')); if (!v || typeof v !== 'object' || Array.isArray(v)) throw new Error('not an object'); return v; };

function load() {
  let s = { wake: true, follow: false, stream: true, harness: 'claude-code' };
  for (const k in TUNING) s[k] = TUNING[k][0];
  // his file; if it is broken (a bad hand edit), it is kept aside and the last good copy is used, never the
  // defaults saved over his choices
  if (fs.existsSync(P.SETTINGS)) {
    try { return migrate({ ...s, ...read(P.SETTINGS) }); } catch (e) {
      const stamp = new Date().toISOString().replace(/[:.]/g, '-');
      try { fs.mkdirSync(BACKUPS, { recursive: true }); fs.copyFileSync(P.SETTINGS, path.join(BACKUPS, `settings.broken-${stamp}.json`)); } catch {}
      try { fs.appendFileSync(P.LOG, `${new Date().toLocaleTimeString('en-GB')} settings.json is broken (${e.message}): kept as backups/settings.broken-${stamp}.json, using the last good copy
`); } catch {}
      try { return migrate({ ...s, ...read(GOOD) }); } catch {}
    }
  }
  return migrate(s);
}

function create() {
  const settings = load();
  // What was changed in the file by hand while he runs stays in it: every save wrote his own copy over it, so it was gone
  // before the restart that would have read it. It is kept in the file alone: what runs has it from the next start on, as
  // ever. A key he changes himself after that (a press, a word) is his again; a group of them (the apps) counts as one key. byHand: { key: its value, undefined = taken out }
  let wrote = null, mine = {};
  const byHand = {}, same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const keepHand = () => {
    let file; try { file = read(P.SETTINGS); } catch { file = wrote; }
    for (const k of new Set([...Object.keys(file), ...Object.keys(wrote)])) if (!same(file[k], wrote[k])) byHand[k] = file[k];
    for (const k of Object.keys(byHand)) if (!same(settings[k], mine[k])) delete byHand[k];
  };
  // written next to the file, then moved over it: a crash halfway never leaves a broken settings file
  const save = () => {
    try {
      if (wrote) keepHand();
      const next = JSON.stringify({ ...settings, ...byHand }, null, 2);
      fs.mkdirSync(path.dirname(P.SETTINGS), { recursive: true });
      fs.writeFileSync(P.SETTINGS + '.tmp', next); fs.renameSync(P.SETTINGS + '.tmp', P.SETTINGS);
      wrote = JSON.parse(next); mine = JSON.parse(JSON.stringify(settings));
      try { fs.mkdirSync(BACKUPS, { recursive: true }); fs.copyFileSync(P.SETTINGS, GOOD); } catch {}
    } catch (e) { try { fs.appendFileSync(P.LOG, `${new Date().toLocaleTimeString('en-GB')} could not save the settings: ${e.message}\n`); } catch {} }
  };
  save();   // so the hooks and the listener always find the file
  // whoever shows the settings is told when they were saved, by anyone (engine/settings/settingsdesk.js)
  const told = [];
  const saved = () => { save(); for (const fn of told) { try { fn(); } catch {} } };
  // harness options: settings.of('claude-code').provider
  const of = (name) => (settings[name] = settings[name] || {});
  return { settings, save: saved, onSave: (fn) => told.push(fn), of, TUNING, EAR_KEYS };
}

module.exports = { create, TUNING, EAR_KEYS };
