// The desk of the Settings window on the brain screen (25 Dec 2026). That screen is a page, and a page can be driven
// by an AI as well as by a hand, so the window gets no settings object and no message of its own choosing:
//   KEYS    the one fixed list of what it may change, each with its kind and its limits. A key that is not here is
//           refused, and so is a value outside its limits (refused, never pulled inside).
//   HAND    what only the person's own hand changes, in the file: every safety setting, the brain, where the words
//           go. Shown as words and counts, never a light. No row here writes one of them, and none writes the brain's
//           own settings or a key.
//   view    what the window is shown: the listed keys as they are now, hand-only things as words and counts. No key,
//           no address, no path.
// From the page come two messages (screen/os/bridge.js lets only these up): {t:'settingsopen'} and
// {t:'setting', key, value}. The answer goes to the stage alone: {t:'settings', v} and, after a press, key, ok and why.
// A change made elsewhere (by voice, the tray, their profile) is told again while the window is open. The settings file
// itself is read once, at the start: a change made in it by hand shows at the next start.
// What has a handler already goes to it ("as": the message it takes today); the rest is a plain write here.
// Two rows are typed words (the name it calls them, their city): letters only, into their profile and nowhere else.
// (26 Dec 2026, review) Nothing here moves to the wider side, with two exceptions that are said: the spend on unasked work
// may be raised, inside its limits and never to "no limit"; and the three rows of "What it may do" (their calendar, sorting
// mail, playing) go both ways, in their own file (tracking/trust.json). What always asks has no key here. What it may see
// goes off here and never on. An app that cannot work on this PC, or is not for their country, is not switched on. And the words the privacy scrub hides
// (engine/guard/scrub.py: their name, their city) never get fewer: one that is changed here stays hidden ("scrubAlso").
'use strict';
const fs = require('fs');
const path = require('path');
const CAT = require('../plugs/catalogue');
const { TUNING } = require('./settings');
const { everyOf } = require('../../../features/presence/msgwatch');
const LS = require('../../../features/models/localserver');

const NOTICES = ['downloads', 'jobs', 'crashes', 'disk', 'battery', 'memory'];      // (features/presence/sentinel.py)
// a light. unset: what the app does when the file says nothing
const on = { kind: 'flag', unset: true }, off = { kind: 'flag', unset: false };
const set = (key) => ({ ...on, as: (value) => ({ t: 'set', key, value }) });
// a number of the tuning table (engine/settings/settings.js): its limits are the table's
const tuned = (key) => ({ kind: 'measure', lim: TUNING[key].slice(1), unset: TUNING[key][0], as: (value) => ({ t: 'tune', key, value }) });

// a file of theirs that is changed here and written back whole. One that cannot be read as it is (half written, a wrong
// comma) is null and never written over: only a missing one starts anew
function whole(file) {
  if (!fs.existsSync(file)) return {};
  try { const all = JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '')); return all && typeof all === 'object' && !Array.isArray(all) ? all : null; } catch { return null; }
}
// one line of their profile (config/profile.json), the rest of it kept. '' takes the line out. The words that
// leave the line are kept in "scrubAlso", which the privacy scrub reads beside the name and the city, and which only
// their own hand shortens
function profile(J, key, value) {
  const file = J.P.data('profile.json'), words = (s) => String(s || '').trim().split(/\s+/).filter(Boolean);
  const all = whole(file);
  if (!all) return 'Your profile file cannot be read as it is: mend it first.';
  const gone = words(all[key]).filter((w) => !words(value).includes(w));
  if (gone.length) all.scrubAlso = [...new Set([...[].concat(all.scrubAlso || []), ...gone])];
  if (value) all[key] = value; else delete all[key];
  if (!J.P.writeJson(file, all, 2)) return 'It could not be written.';
  J.log(`profile: ${key} changed (Settings)`);
}
// "What it may do": one row each, 'act' (just does it, and no line in the file) or 'ask' (asks first). The voice writes the same
// file, and it is read as the guard reads it (engine/guard/trust.py): anything but 'act' asks, and so does a file that cannot be read (rows: null)
const trustFile = (P) => P.data('tracking', 'trust.json');
const rowsOf = (all) => (!all ? null : all.rows && typeof all.rows === 'object' && !Array.isArray(all.rows) ? all.rows : {});
const may = (row) => ({ kind: 'choice', of: ['act', 'ask'], now: (S, c) => (c.rows === null || !['act', undefined].includes((c.rows || {})[row]) ? 'ask' : 'act'),
  put: (J, v) => {
    const all = whole(trustFile(J.P)); if (!all) return 'The file this is kept in (\u201ctrust.json\u201d) cannot be read as it is: mend it first.';
    const rows = { ...rowsOf(all) }; if (v === 'ask') rows[row] = v; else delete rows[row];
    if (!J.P.writeJson(trustFile(J.P), { ...all, rows }, 1)) return 'It could not be written.';
    J.log(`may: ${row} ${v} (Settings)`);
  } });
const TEACH = 'I want to teach you an app. Ask me which one, and learn it with me.';

// what it may see: off narrows and is a press, on is for their own hand
const narrows = { kind: 'flag', unset: true, may: (v) => (v ? WHY.widen : '') };

const KEYS = {
  // who they are to it: the name it calls them (the first word of their name) and their city
  you: { kind: 'text', re: /^\p{L}[\p{L}\p{M}'-]{0,23}$/u, hint: 'One word, letters only, 24 at most.',
    put: (J, v) => profile(J, 'name', [v, ...String(J.P.profile().name || '').trim().split(/\s+/).slice(1)].join(' ')) },
  city: { kind: 'text', re: /^(?:\p{L}[\p{L}\p{M}' .-]{0,39})?$/u, hint: 'Letters only, 40 at most. Empty for none.', put: (J, v) => profile(J, 'city', v) },
  // how they talk to it
  wake: set('wake'),
  // which microphone: '' the one Windows uses, or one of those there are now (ears/ear.js)
  mic: { kind: 'choice', of: (c) => c.mics || [''], now: (S) => String(S.mic || ''), put: (J, v) => (J.setMic(v).ok ? '' : 'It is not plugged in.') },
  talk: { kind: 'choice', of: ['name', 'follow', 'open'], now: (S) => (S.talk === 'open' ? 'open' : S.follow ? 'follow' : 'name'),
    // (open conversation is refused where it is decided, ears/ear.js: nobody's voice is known yet. What it says there is its
    // spoken reply, "I need to..."; the window says it in its own words)
    put: (J, v, ws) => { const r = J.setTalk(v === 'open' ? 'open' : 'name'); if (!r.ok) return 'It must know your voice first. Say \u201clearn my voice\u201d.'; J.handle({ t: 'set', key: 'follow', value: v === 'follow' }, ws); return ''; } },
  sensitivity: tuned('sensitivity'), silence: tuned('silence'), startTimeout: tuned('startTimeout'), followTimeout: tuned('followTimeout'), openMinutes: tuned('openMinutes'),
  // speaking
  speaks: { kind: 'flag', now: (S, c) => !c.muted, as: (value) => ({ t: 'mute', on: !value }) },
  // (a voice of this PC only: picking one sets the engine that speaks it, voice/speech.js; an address is never a choice)
  voice: { kind: 'choice', of: (c) => c.voices, now: (S, c) => c.voice, put: (J, v) => (J.setVoice(v) ? '' : 'That voice is not on this PC.') },
  volume: tuned('volume'), speed: tuned('speed'), maxChars: tuned('maxChars'),
  dictation: { kind: 'choice', of: ['off', 'light', 'model'], now: (S) => (S.dictationTidy === 'light' || S.dictationTidy === 'model' ? S.dictationTidy : 'off'), as: (value) => ({ t: 'dictationtidy', value }) },
  // how hard it thinks, from its next fresh start on. One program reads it (mind/claude-code): with another it is no choice
  effort: { kind: 'choice', of: ['low', 'medium', 'high'], may: (v, c) => (c.effort === false ? 'What it thinks with now has no such choice.' : ''), now: (S) => { const e = (S['claude-code'] || {}).effort; return e === 'medium' || e === 'high' ? e : 'low'; },
    put: (J, v) => { J.of('claude-code').effort = v; J.save(); J.log(`effort: ${v} (Settings)`); } },
  // a connected account (features/models/claude-code/connectors.js): off only, from its next session on. On is asked of the assistant
  account: { kind: 'account', put: (J, v) => (J.harness.accountOff(v) ? '' : 'It could not be switched off.') },
  // by itself
  nudgesPerDay: tuned('nudgesPerDay'),
  offers: on, colleague: on, homecoming: on, closeDay: on, getReady: on, updateNotice: on,
  // (off is "not set". false in the file was put there by their own hand: shown as that, and left to it)
  autoBriefing: { ...off, bare: false, may: (v, c) => (c.anyHour ? 'It is off by your own hand, in your settings file. Only your own hand changes that.' : '') },
  quiet: { kind: 'choice', of: ['off', '30', '60', 'until'], now: (S, c) => c.quiet, 
    // (mind/intents.js sets it and says nothing when it could not: asked here, so the line can say so)
    put: (J, v) => { J.L.setQuiet(v !== 'off', Number(v) || 0); if (J.L.isQuiet(true) !== (v !== 'off')) return 'Quiet could not be set.'; J.log(`quiet: ${v} (Settings)`); return ''; } },
  notice: on,
  noticeOff: { kind: 'some', of: NOTICES, now: (S) => { const had = [].concat(S.noticeOff || []).map((x) => String(x).toLowerCase()); return NOTICES.filter((n) => had.includes(n) || (n === 'downloads' && S.downloadNotices === false)); },
    // ("downloadNotices": false is the older way to silence downloads: switched on here, it goes too)
    put: (J, v) => { const S = J.settings; if (v.length) S.noticeOff = v; else delete S.noticeOff; if (!v.includes('downloads') && S.downloadNotices === false) delete S.downloadNotices; J.save(); J.log(`noticeOff: ${v.join(' ') || 'none'} (Settings)`); } },
  idleAfter: { kind: 'measure', lim: [5, 120], unset: 15 },
  dailyBudget: { kind: 'measure', lim: [0.25, 20], unset: null },      // dollars a day for unasked work. It may be raised here, up to 20; never 0: that is "no limit"
  messageWatch: { kind: 'measure', lim: [10, 120], unset: 20, or: false, now: (S) => everyOf(S.messageWatch) || false },      // minutes between looks, or off
  // apps: on or off by a plain press, both ways. One that cannot work here stays off (engine/plugs/abilities.js would take a name in
  // "abilities" over what it needs: the country it is for, the program it drives)
  app: { kind: 'app', may: (v, c) => (v.on && (c.barred || {})[v.name]) || '', put: (J, v) => { J.settings.abilities = { ...J.settings.abilities, [v.name]: v.on }; J.save(); J.log(`app ${v.name}: ${v.on ? 'on' : 'off'} (Settings)`); } },
  // what runs by itself: on, off, or erased (engine/run/runs.js)
  run: { kind: 'run', put: (J, v) => J.runs.change(v.id, v.to) },
  // "Teach it an app": one sentence in the conversation, as a tap and never as their spoken word (as screen/display.js takes a tap)
  teach: { kind: 'act', put: (J) => { J.s.viaTap = Date.now(); J.submit(TEACH); J.log('teach an app (Settings)'); } },
  // what it may do without asking
  mayCalendar: may('calendar'), mayMail: may('mail'), mayPlay: may('play'),
  // what it may see
  lookAtScreen: narrows, pointing: narrows,
  // this PC
  stage: set('stage'), popups: set('popups'), popupSounds: set('popupSounds'),
  pcmode: { kind: 'choice', of: ['auto', 'low', 'max'], now: (S) => (['low', 'max'].includes(S.resourceMode) ? S.resourceMode : 'auto'), as: (mode) => ({ t: 'pcmode', mode }) },
  // the brain came up for Settings (screen/desktop.js): put away again, as "give me the screen back" does it
  putaway: { kind: 'act', put: (J) => { J.stage.show(false); J.log('the brain put away again (Settings)'); } },
  // words that do one thing
  hush: { kind: 'act', as: () => ({ t: 'hush' }) },
  restart: { kind: 'act', as: () => ({ t: 'restart' }) },
  // the health check once more (engine/run/doctorpanel.js), and the brain's own program started: the doctor's own cure (engine/run/cure.js)
  check: { kind: 'act', put: (J, v, ws, desk) => (desk.look() ? '' : 'The health check cannot be run now.') },
  startbrain: { kind: 'act', put: (J) => (J.cure && J.cure.heal([{ ok: false, cure: 'brain-run', what: 'the brain\'s own program', why: 'asked for in Settings' }]).length ? '' : 'It is being started already.') },
  // the sign-in of what it thinks with, in that program's own window (features/models/signin.js): nothing of it passes through here
  signin: { kind: 'act', put: (J) => { if (!J.signin || !J.signin.state().can) return 'There is no sign-in to open.'; J.signin.open(); return ''; } },
};

// The safety settings: on unless the file says otherwise, except developer mode. "safe" is the side it should be on.
const SAFETY = {
  speaker: { safe: true, now: (S, c) => !!c.voiceprint && S.speaker !== 0 },      // it knows their voice (ears/listener.py: 0 is off)
  takeBack: { safe: true }, clickMarker: { safe: true }, screenPreflight: { safe: true }, secondLook: { safe: true },
  escapeStop: { safe: true },      // Escape twice stops it (features/presence/escstop.py)
  developer: { safe: false, now: (S) => S.developer === true },
};
const HAND = new Set([...Object.keys(SAFETY), 'brain', 'features', 'harness', 'local', 'localBefore', 'claude-code', 'opencode', 'codex', 'chatterboxVoice', 'pilotFallback', 'screenServer',
  ...Object.values(CAT.parts).map((p) => p.setting)]);
const WHY = { hand: 'Only your own hand changes this, in your settings file.', widen: 'Switching it on is for your own hand, in your settings file.', none: 'Settings does not change that.', value: 'It cannot be set to that.', app: 'There is no app of that name.',
  account: 'Only an account that is on can be switched off here.' };

// the apps that cannot be switched on here, each with why, in words: { name: why }
const barred = (apps) => Object.fromEntries(apps.filter((a) => !a.on && a.missing.length).map((a) => [a.name, a.missing.some((m) => m.startsWith('only for people in ')) ? 'Not for your country.' : 'It cannot work on this PC.']));

// May this key take this value? -> '' or why not, in words for the line. c, as they are now: { voices, apps (names), accounts (the ones a
// press may switch off), barred, effort (is how hard it thinks read at all), anyHour }. First what the value must be, then what the key allows.
function check(key, value, c = {}) {
  if (typeof key !== 'string' || !Object.prototype.hasOwnProperty.call(KEYS, key)) return typeof key === 'string' && HAND.has(key.split('.')[0]) ? WHY.hand : WHY.none;
  const row = KEYS[key], bad = fits(row, value, c);
  return bad || (row.may ? row.may(value, c) : '');
}
function fits(row, value, c) {
  const of = typeof row.of === 'function' ? row.of(c) : row.of;
  if (row.kind === 'flag') return typeof value === 'boolean' ? '' : WHY.value;
  if (row.kind === 'choice') return typeof value === 'string' && of.includes(value) ? '' : WHY.value;
  if (row.kind === 'some') return Array.isArray(value) && value.every((x) => of.includes(x)) && new Set(value).size === value.length ? '' : WHY.value;
  if (row.kind === 'app') return value && typeof value.on === 'boolean' && typeof value.name === 'string' && (c.apps || []).includes(value.name) ? '' : WHY.app;
  if (row.kind === 'run') return value && typeof value.id === 'string' && ['on', 'off', 'erase', 'more', 'less', 'earlier', 'later'].includes(value.to) ? '' : WHY.value;
  if (row.kind === 'account') return typeof value === 'string' && (c.accounts || []).includes(value) ? '' : WHY.account;
  if (row.kind === 'text') return typeof value === 'string' && row.re.test(value) ? '' : row.hint;
  if (row.kind !== 'measure') return '';
  if ('or' in row && value === row.or) return '';
  return typeof value === 'number' && value >= row.lim[0] && value <= row.lim[1] ? '' : `From ${row.lim[0]} to ${row.lim[1]} only.`;
}

// what a listed key is now
function now(key, row, S, c) {
  if (row.now) return row.now(S, c);
  if (row.kind === 'flag') return row.unset ? S[key] !== false : S[key] === true;
  return typeof S[key] === 'number' && Number.isFinite(S[key]) ? S[key] : row.unset;
}
// The health check's rows (engine/run/doctor.py) as the window shows them: how many are well, and what is wrong, in words. Its
// sentences are written for a voice ("restart him") and a reason may name a folder or an address: here it is "it", a
// folder by its own name, a site by its name. What the app puts right by itself (a cure) has no "what to do".
const PLAIN = { he: 'it', him: 'it', his: 'its', himself: 'itself' };
const plainly = (s) => String(s || '').replace(/\w+:\/\/([^\s/,;)]+)[^\s,;)]*/g, '$1').replace(/(?:[A-Za-z]:[\\/]|\\\\)[^\s"',;)]*/g, (p) => `the folder \u201c${p.split(/[\\/]/).filter(Boolean).pop()}\u201d`)
  .replace(/\b(he|him|his|himself)\b/gi, (w) => (w[0] === 'H' ? 'I' : 'i') + PLAIN[w.toLowerCase()].slice(1)).slice(0, 240);
const healthOf = (rows) => ({ well: rows.filter((r) => r.ok === true).length,
  wrong: rows.filter((r) => r.ok === false).slice(0, 8).map((r) => { const what = plainly(r.what); return { what: what.charAt(0).toUpperCase() + what.slice(1), why: plainly(r.why), fix: r.cure ? '' : plainly(r.fix), self: !!r.cure }; }) });
// is what fills this part outside this PC? (as features/models/fulllocal.js reads it)
function outside(value, part) {
  const kind = CAT.kindOf(value);
  return CAT.outside(value, part) && !(kind === 'local' || (kind === 'server' && LS.here(String(value).slice(7).split('#')[0])));
}

// What the window is shown. c: { settings, rows (of trust.json: { calendar | mail | play: 'ask' }, null when it cannot be read), name, you, city, version, voices, labels, voice, muted, quiet, apps (engine/plugs/abilities.js
// list, each with "learnt"), thinks, signin: { can, needs, yes }, voiceprint, leftOut, keys: { part: true | false | null }, accounts: [{ name, label, on, fixed }],
// pc: { idle, game, short, busy } | null, effort (is how hard it thinks read by what it thinks with), health: healthOf() | null, runs: J.runs.list() (engine/run/runs.js), update: 'ready' | 'none' | '' }
function view(c) {
  const S = c.settings, shown = {}, lim = {};
  for (const [key, row] of Object.entries(KEYS)) {
    if (!['flag', 'choice', 'some', 'measure'].includes(row.kind)) continue;
    shown[key] = now(key, row, S, c);
    if (row.kind === 'measure') lim[key] = row.lim;
  }
  const hand = {};
  for (const [key, row] of Object.entries(SAFETY)) { const is = row.now ? row.now(S, c) : S[key] !== false; hand[key] = { on: is, weak: is !== row.safe }; }
  const cc = S['claude-code'] || {}, parts = [];
  for (const [part, p] of Object.entries(CAT.parts)) {
    const value = String(S[p.setting] || '').trim(), out = !!value && outside(value, part), key = (c.keys || {})[part];
    if (p.builtin || out) parts.push({ part, label: p.label, here: !out, key: !out || key == null ? '' : key ? 'found' : 'none' });
  }
  return {
    name: c.name, you: c.you, city: c.city, version: c.version, talkKey: String(S.talkKey || 'ctrl+alt+j').slice(0, 30),
    set: shown, lim, hand,
    kept: { ownSetup: cc.personal === true, startFlags: [].concat(cc.extraArgs || []).length, leftOut: c.leftOut },
    mics: (c.mics || []).filter(Boolean), hears: c.hears || '',
    voices: c.voices.map((id) => ({ id, label: c.labels[id] || id })),
    apps: c.apps.map((a) => ({ name: a.name, about: String(a.manifest.description || ''), on: a.on, own: a.own, reminds: [].concat(a.manifest.nudges || []).length > 0, watches: !!a.manifest.watch, learnt: a.learnt || '',
      why: a.missing.map((m) => (m.startsWith('only for people in ') ? 'Not for your country' : m)).join('. ') })),
    thinks: { with: c.thinks, local: !!S.localBefore, model: String((S.local || {}).model || '').split('/').pop(),
      signed: c.signin.yes === true ? 'yes' : c.signin.yes === false ? 'no' : '', canSign: c.signin.can, needs: c.signin.needs },
    parts,
    watches: c.apps.some((a) => a.on && !!a.manifest.watch),      // an app that is on looks for new messages (features/presence/msgwatch.js)
    accounts: c.accounts.map((a) => ({ name: a.name, label: a.label, on: a.on, fixed: a.fixed, idle: a.idle === true })),
    pc: c.pc,
    brain: !!(S.brain && S.brain.home),
    effort: c.effort !== false, anyHour: S.autoBriefing === false,
    health: c.health || null, runs: c.runs || [], runsOff: c.runsOff === true, update: c.update || '',
  };
}

module.exports = function settingsdesk(J) {
  const S = J.settings, QUIET = J.P.data('quiet'), MUTED = J.P.data('muted');
  let version = ''; try { version = fs.readFileSync(path.join(J.P.ROOT, 'VERSION'), 'utf8').trim(); } catch {}
  // quiet now: 'off', 'until' they say, or the minutes left
  const quiet = () => {
    if (!J.L.isQuiet(true)) return 'off';
    let t = 0; try { t = Number(fs.readFileSync(QUIET, 'utf8')); } catch {}
    return t ? Math.max(1, Math.round((t - Date.now() / 1000) / 60)) : 'until';
  };
  const learnt = (a) => { try { return fs.statSync(a.dir).birthtime.toISOString().slice(0, 10); } catch { return ''; } };
  // the connected accounts, where what it thinks with has any
  const accounts = () => (J.harness && J.harness.accounts ? J.harness.accounts() : []);
  // the PC as it is now, in four words (engine/run/pcmode.js): null until its watcher has said anything
  // the health check: asked when the window opens (not more than once in ten minutes) and by "Check again"; told when it has answered
  let health = null, healthAt = 0;
  const look = () => { if (!J.doctor) return false; healthAt = Date.now(); J.doctor.run((m) => { health = healthOf(m.rows); changed(); }); return true; };
  const mics = () => (J.micChoices ? J.micChoices() : ['']);
  const ctx = () => { const apps = J.abilities.list(); return { voices: J.voiceChoices(), mics: mics(), apps: apps.map((a) => a.name), barred: barred(apps), accounts: accounts().filter((a) => (a.on || a.idle) && !a.fixed).map((a) => a.name),
    effort: J.harnessChosen() === 'claude-code', anyHour: S.autoBriefing === false }; };
  const pcNow = () => { const p = J.pcmode ? J.pcmode.state() : {}, r = p.res; return r || p.idle ? { idle: !!p.idle, game: !!(r && r.game), short: !!(r && r.ram_short), busy: !!(r && r.level >= 1) } : null; };
  function state() {
    const anyOut = Object.entries(CAT.parts).some(([part, p]) => S[p.setting] && outside(S[p.setting], part));
    return view({ settings: S, rows: rowsOf(whole(trustFile(J.P))), name: J.P.assistant(), you: J.P.firstName(), city: String(J.P.profile().city || ''), version, voices: J.voiceChoices(), mics: mics(), hears: (J.ear && J.ear.mic) || '', labels: J.voiceLabels(), voice: J.chosenVoice(),
      muted: J.isMuted(), quiet: quiet(), apps: J.abilities.list().map((a) => ({ ...a, learnt: a.own ? learnt(a) : '' })), thinks: J.harnessDescribe(),
      voiceprint: fs.existsSync(J.P.data('voiceprint.npy')), leftOut: [].concat(J.P.personal().not_personal || []).length, accounts: accounts(), pc: pcNow(), effort: J.harnessChosen() === 'claude-code', health, runs: J.runs ? J.runs.list() : [], runsOff: !!J.runs && J.runs.allOff(), update: J.newversion && J.newversion.state ? J.newversion.state() : '', signin: J.signin ? J.signin.state() : { can: false, needs: '', yes: null },
      keys: anyOut ? Object.fromEntries(J.models.state().map((p) => [p.part, p.key])) : {} });      // (found or not: never the key)
  }

  // one press -> '' or why it was refused. Nothing is changed, saved or handed on before the list has said yes.
  function apply(key, value, ws) {
    const why = check(key, value, ctx());
    if (why) { J.log(`settings: ${String(key).replace(/[^\w.-]/g, '').slice(0, 40)} refused (${why})`); return why; }
    const row = KEYS[key];
    if (row.as) { J.handle(row.as(value), ws); return ''; }
    if (row.put) return row.put(J, value, ws, { look }) || '';
    if (value === row.bare) delete S[key]; else S[key] = value;
    J.save(); J.log(`${key}: ${value} (Settings)`);
    return '';
  }

  let open = false, last = '', timer = null;
  const tell = (more) => { const v = state(); last = JSON.stringify(v); J.sendTo('stage', { t: 'settings', v, ...more }); };
  const fromStage = (fn) => (m, ws) => { if (ws && ws.role === 'stage') fn(m, ws); };
  J.onMessage('settingsopen', fromStage(() => { open = true; tell(); if (J.signin) J.signin.look(); if (Date.now() - healthAt > 600e3) look(); }));
  J.onMessage('setting', fromStage((m, ws) => { const why = apply(m.key, m.value, ws); open = true; tell({ key: typeof m.key === 'string' ? m.key.slice(0, 40) : '', ok: !why, why }); }));

  // changed elsewhere: told again, once, and only when something that is shown is different
  const changed = () => {
    if (!open) return;
    clearTimeout(timer);
    timer = setTimeout(() => { if (open && JSON.stringify(state()) !== last) tell(); }, 300);
    if (timer.unref) timer.unref();
  };
  J.onSave(changed);
  for (const e of ['voice:changed', 'mic:changed', 'harness:switched', 'models:changed', 'signin:changed', 'pc:resources', 'idle']) J.on(e, changed);
  J.on('window:closed', () => { if (!J.hasRole('stage')) open = false; });
  // by the tray or by their own hand it is a file, nothing more: their profile, muted, quiet; by voice, what it may do. (Not the settings file: the app
  // holds the settings it read at its start, so a hand edit could not be shown before the next one)
  const files = [J.P.data('profile.json'), trustFile(J.P), MUTED, QUIET];
  for (const dir of new Set(files.map((f) => path.dirname(f)))) {
    const names = files.filter((f) => path.dirname(f) === dir).map((f) => path.basename(f));
    try { fs.mkdirSync(dir, { recursive: true }); fs.watch(dir, (e, name) => { if (names.includes(name)) changed(); }).unref(); } catch (e) { J.log(`settings: ${names.join(', ')} not watched (${e.code || e.message})`); }
  }
};
Object.assign(module.exports, { KEYS, HAND, check, view, barred, healthOf });
