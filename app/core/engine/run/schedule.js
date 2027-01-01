// His own schedule (config/schedule.json). Two kinds of entry:
//
//   a request for the mind, once a day, when Assistant is idle and he is not in a game or a call (it waits up to two
//   hours for that), sent like a spoken request, marked as scheduled:
//     {"name": "Cart check", "at": "18:40", "days": "daily", "prompt": "Run your cart-watch skill. Only speak if something is cheaper."}
//   "within": minutes it may wait instead of the two hours. The review of himself waits 18 hours unless it says so: a
//   night the PC was off or a game stood open is caught up the same day, once they have left the PC alone, never twice.
//
//   an action at an exact time, run by Assistant himself with no model, whatever else is going on (idle, busy, a game,
//   no session), within "within" minutes of its time (default 30) and never after:
//     {"name": "Message to Sam", "at": "10:00", "on": "2026-11-25", "run": ["{ABILITY:whatsapp}/whatsapp.py", "send-standing", "sam-1"]}
//   run: a Python tool and its arguments ({PRODUCT} {BRAIN} {CONFIG} {STATE} {ABILITY:name} are replaced). The tool is the one that
//   checks it may act (an approval recorded beforehand); this file only keeps the time.
//
// days: daily | weekdays | weekends | mon,wed,fri. on: one date only (YYYY-MM-DD). Each entry runs once per day it is due.
// off: true keeps it in the list and never runs it (Settings, Routines).
// at: one time, or a list of times for something done several times a day.
// 24 Nov 2026: five messages approved the day before never went out, nor the nightly review, nor the cart check: the
// file had been saved with a byte-order mark, this module could not read it and said nothing, for a whole day. And a
// message at ten is not a request "for when he is idle, within two hours". So: a byte-order mark is no obstacle, a
// file that cannot be read is said, exact actions run by themselves one after another, and what failed or was missed
// (today or on a day Assistant was off) is told: aloud when it can be, otherwise from the queue in a pause.
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');
const SIDE = require('../../mind/side');
const { unheard } = require('../../mind/replies');
const { every } = require('./clock');

const DOW = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];
const LOOK_BACK = 3;                    // days: an occurrence missed while Assistant was off is still told this long after
const pad = (n) => String(n).padStart(2, '0');
const localDay = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
// [list, error]: the entries, or why the file cannot be used (a missing file is an empty schedule)
function read(file) {
  let text;
  try { text = fs.readFileSync(file, 'utf8'); } catch { return [[], '']; }
  try {
    const v = JSON.parse(text.replace(/^\uFEFF/, ''));
    if (!Array.isArray(v)) return [[], 'it is not a list of entries'];
    // several times a day: "at": ["09:30", "12:30", "18:30"] is one entry per time (1 Dec 2026: an inbox looked at
    // through the day, not once)
    return [v.flatMap((e) => (e && Array.isArray(e.at) ? e.at.map((t) => ({ ...e, at: String(t) })) : [e])), ''];
  } catch (e) { return [[], String(e.message).slice(0, 120)]; }
}
const valid = (e) => !!(e && e.name && /^\d{1,2}:\d{2}$/.test(e.at || ''));
const isExact = (e) => Array.isArray(e.run) && e.run.length > 0;
const WAIT = 120, REVIEW_WAIT = 18 * 60;      // minutes a request for the mind may wait; the review: until the evening, before the brain's own reading
const withinOf = (e) => (isExact(e) ? Math.max(1, Math.min(720, Number(e.within) || 30))
  : Math.max(1, Math.min(REVIEW_WAIT, Number(e.within) || (SIDE.isReview(e.name, e.prompt) ? REVIEW_WAIT : WAIT))));
const QUIET_MS = 10 * 60e3;                   // a review caught up by day: no key, no mouse and no word to him for this long
// is the entry due on this calendar day (a Date at any time of that day)
function onDay(e, day) {
  // (an entry with an end: "until": "2026-12-14" runs on that day for the last time. 11 Dec 2026: the date was
  // written, nothing read it, and the run that should have taken its own entry out was not able to.)
  if (e.until && /^\d{4}-\d{2}-\d{2}$/.test(String(e.until)) && localDay(day) > String(e.until)) return false;
  if (e.on) return String(e.on) === localDay(day);
  const d = String(e.days || 'daily').toLowerCase(), dow = DOW[day.getDay()];
  return d === 'daily' || (d === 'weekdays' && !['sat', 'sun'].includes(dow)) || (d === 'weekends' && ['sat', 'sun'].includes(dow)) || d.split(/[ ,]+/).includes(dow);
}
// The occurrences of an entry that matter at `now`: today's and the last days' (a window can cross midnight, and a
// day Assistant was off still has to be told). Each: { key, day, start, end } in real time, the end not included.
function occurrences(e, now, back = LOOK_BACK) {
  if (!valid(e)) return [];
  const [hh, mm] = e.at.split(':').map(Number), out = [];
  for (let i = back; i >= 0; i--) {
    const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() - i);
    if (!onDay(e, day)) continue;
    const start = new Date(day.getFullYear(), day.getMonth(), day.getDate(), hh, mm).getTime();
    out.push({ key: `${e.name}|${e.at}|${e.on || e.days || 'daily'}`, day: localDay(day), start, end: start + withinOf(e) * 60e3 });
  }
  return out;
}
// (kept for callers and tests: today's occurrence in minutes, or null)
function dueToday(e, now) {
  if (!valid(e) || e.off === true || !onDay(e, now)) return null;
  const [hh, mm] = e.at.split(':').map(Number);
  return { due: hh * 60 + mm, within: withinOf(e), exact: isExact(e) };
}
// An entry for one date ("on") whose day is past and can no longer be told as missed never runs again, and nothing
// took it out: the file only grew. (15 Dec 2026: an entry for 6 Dec was still in it, read on every tick.) Such
// entries, and only those (a date that is written out and lies more than LOOK_BACK days back: nothing with "days",
// nothing whose date cannot be read), are taken out of the file, which is otherwise written back as it was (its
// indentation, its line ends), whole or not at all, and not at all if anything else wrote it meanwhile.
// -> [{ name, on }] of what was taken out.
const pastOneOff = (e, now) => !!(e && typeof e === 'object' && !Array.isArray(e) && typeof e.on === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(e.on)
  && e.on < localDay(new Date(now.getFullYear(), now.getMonth(), now.getDate() - LOOK_BACK - 1)));
function prune(file, now = new Date()) {
  let text, before;
  try { before = fs.statSync(file).mtimeMs; text = fs.readFileSync(file, 'utf8'); } catch { return []; }
  let v;
  try { v = JSON.parse(text.replace(/^\uFEFF/, '')); } catch { return []; }
  if (!Array.isArray(v)) return [];
  const gone = v.filter((e) => pastOneOff(e, now));
  if (!gone.length) return [];
  const indent = (/\n([ \t]+)\S/.exec(text) || [])[1];
  let out = JSON.stringify(v.filter((e) => !pastOneOff(e, now)), null, /\n/.test(text.trim()) ? (indent || 2) : 0) + (/\n$/.test(text) ? '\n' : '');
  if (/\r\n/.test(text)) out = out.replace(/\n/g, '\r\n');
  try {
    fs.writeFileSync(file + '.tmp', out);
    if (fs.statSync(file).mtimeMs !== before) { fs.unlinkSync(file + '.tmp'); return []; }
    fs.renameSync(file + '.tmp', file);
  } catch { try { fs.unlinkSync(file + '.tmp'); } catch {} return []; }
  return gone.map((e) => ({ name: String(e.name || ''), on: e.on }));
}
// why a tool failed, from what it printed: its own error (the last line of JSON on stdout) before any warning on stderr
function reasonOf(out, errOut, err) {
  for (const l of String(out || '').trim().split(/\r?\n/).reverse()) {
    try { const o = JSON.parse(l); if (o && (o.error || o.why)) return String(o.error || o.why).slice(0, 200); } catch {}
  }
  const last = (s) => String(s || '').trim().split(/\r?\n/).filter(Boolean).pop() || '';
  return (last(out) || last(errOut) || String((err && err.message) || 'it failed')).slice(0, 200);
}

module.exports = function schedule(J) {
  const FILE = J.P.data('schedule.json'), STATE = J.P.data('schedule-state.json');
  const tell = [];                       // what he must hear about and could not be said then: the queue brings it in a pause (mind/tray.js)
  const queue = [];                      // exact actions wait their turn: two at the same minute never run over each other
  let running = false, badAt = 0, overTold = '', overSaid = '', prunedAt = 0;
  // (what the schedule runs is one of his own tools, a file of the product: never code on the line, never a file from elsewhere)
  // (...or one of the abilities in his memory: a message approved for a time is sent by the ability that took the yes.
  // 11 Dec 2026: those were refused with everything else outside the product. The real file, not a link to one.)
  const own = (argv) => {
    let p = path.resolve(String(argv[0] || ''));
    try { p = fs.realpathSync(p); } catch {}
    const under = (root) => { let r = path.resolve(root); try { r = fs.realpathSync(r); } catch {} return p.toLowerCase().startsWith(r.toLowerCase() + path.sep); };
    return /\.py$/i.test(p) && (under(J.P.ROOT) || under(path.join(J.P.BRAIN, 'abilities'))) ? argv : ['-c', 'import sys; print("Not one of my own tools: not run."); sys.exit(1)'];
  };
  const fill = (s) => String(s).replace(/\{(PRODUCT|BRAIN|CONFIG|STATE)\}/g, (_, k) => ({ PRODUCT: J.P.ROOT, BRAIN: J.P.BRAIN, CONFIG: J.P.CONFIG, STATE: J.P.STATE }[k]))
    .replace(/\{ABILITY:([\w-]+)\}/g, (m, name) => { const a = J.abilities && J.abilities.enabled().find((x) => x.name === name); return a ? a.dir : m; });
  const readState = () => { try { const v = JSON.parse(fs.readFileSync(STATE, 'utf8').replace(/^\uFEFF/, '')); return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch { return {}; } };
  const save = (state) => { try { fs.writeFileSync(STATE + '.tmp', JSON.stringify(state)); fs.renameSync(STATE + '.tmp', STATE); } catch { try { fs.writeFileSync(STATE, JSON.stringify(state)); } catch {} } };
  // said now when it can be (not muted, not in quiet mode, not while he is talking or being answered); otherwise the
  // queue brings it when nothing is being asked. `quiet`: only recorded (for the nightly review), never said.
  function report(line, why, action, quiet) {
    J.log(`schedule: ${why}`);
    if (J.healer) J.healer.incident('schedule', why, action, { repair: false });      // (a report, e.g. entries missed while the PC was off: not a repair)
    if (quiet) return;
    // (15 Dec 2026: nor into an empty room or the night: "I missed ..." was said whoever was there, and counted as
    // told. The one rule for that: mind/replies.js, unheard. Then it is kept, across a restart
    // too, and told with his next request. Never on his phone: it is about the app, 30 Dec 2026.)
    let said = false;
    try { said = !unheard(J) && !J.s.thinking && !J.s.turnOpen && J.s.earState === 'standby' && J.say(line, { interrupt: false }) !== false; } catch {}
    if (said || tell.includes(line)) return;
    tell.push(line); while (tell.length > TELL_MAX) tell.shift();
    keepTell();
  }
  const ranNow = (s, name) => { s['#last'] = { ...s['#last'], [name]: Date.now() }; };       // when each last ran: for the list of what runs by itself (runs.js)
  const mark = (k, v, name) => { const s = readState(); s[k] = v; if (name) ranNow(s, name); save(s); };
  // The usage limit of the mind (features/models/usage.js). 15 Dec 2026: a routine due while the limit was reached was sent
  // into it, failed in a second and was marked "run": lost for the day. While the limit is reached a request for
  // the mind is now put off, "deferred" in the state and not "run": it runs after the reset if its time (two hours
  // from "at") has not passed by then, as one that waited for him to be idle does, and is left out if it has (in
  // the log, never said). Never a pile of them: of one routine at most one occurrence waits, the latest (an inbox
  // looked at every hour is looked at once after the reset, not three times in a row). An exact action needs no
  // model and runs at its time as always.
  const limited = () => { try { return !!(J.usage && J.usage.out()); } catch { return false; } };
  const deferredAt = new Map();          // key -> the start of that occurrence (this run of the app; unknown counts as older)
  const sentAs = new Map();              // routine name -> { k, start, end } of the occurrence last sent
  function defer(state, k, name, start) {
    for (const x of Object.keys(state)) {
      if (x === k || state[x] !== 'deferred' || !x.startsWith(`${name}|`)) continue;
      if ((deferredAt.get(x) || 0) > start) { state[k] = 'skipped'; deferredAt.delete(k); return false; }      // a later one already waits
      state[x] = 'skipped'; deferredAt.delete(x);
    }
    state[k] = 'deferred'; deferredAt.set(k, start);
    return true;
  }
  // A routine that was sent and met the limit before it did anything (mind/side.js, mind/replies.js: `clean`) has
  // not run: it waits for the reset like the others. One that had begun its work is not run twice.
  J.on('routine:limited', (m) => {
    const name = String((m && m.name) || ''), o = sentAs.get(name);
    if (!o || !m.clean || Date.now() >= o.end) return;
    const s = readState();
    if (s[o.k] !== 'run') return;
    const kept = defer(s, o.k, name, o.start);
    save(s); sentAs.delete(name);
    J.log(`schedule: "${name}" met the usage limit before it did anything: ${kept ? 'put off until the limit is over' : 'left out, a later run of it already waits'}`);
  });
  // what is still to be told is kept with the state ('#tell'): it lived in memory only, and a restart lost it
  const TELL_MAX = 6;
  const keepTell = () => mark('#tell', tell.slice());
  // 15 Dec 2026, security review: what is read back from the file is whatever the file holds, whoever wrote it since
  // (a routine reads other people's mail, and the state file is one write away from it; engine/guard/guard_unattended.py now
  // refuses that write, and nothing rests on that alone). A line read back is no longer the app's own word: it is
  // held as kept lines are (mind/replies.js), without brackets or quotes of its own (SIDE.inert), cut to length, as
  // something to tell and never something to do.
  const TELL_CHARS = 240;
  for (const l of [].concat(readState()['#tell'] || []).slice(-TELL_MAX)) { const t = typeof l === 'string' ? SIDE.inert(l, TELL_CHARS) : ''; if (t && !tell.includes(t)) tell.push(t); }
  // one at a time. An action is "queued" in the state until it starts and "run" from then on, so one that was still
  // waiting when Assistant was restarted is found again (and run if its time has not passed, told if it has).
  function next() {
    if (running || !queue.length) return;
    const { e, k, end } = queue.shift();
    // taken out of the schedule while it waited (a message cancelled a moment ago): not run, and nothing to tell
    if (!read(FILE)[0].some((x) => x && x.off !== true && x.name === e.name && x.at === e.at && JSON.stringify(x.run) === JSON.stringify(e.run))) { J.log(`scheduled (exact): "${e.name}" was removed before its turn`); return next(); }
    if (Date.now() >= end) {                                     // it waited behind another past its own time: never after
      mark(k, 'missed');
      report(`I missed "${e.name}" at ${e.at}: something before it took too long. It was not done.`, `"${e.name}" at ${e.at} was missed (it waited behind another action past its time)`, 'not done');
      return next();
    }
    running = k;
    mark(k, 'run', e.name);
    J.log(`scheduled (exact): ${e.name}`);
    execFile(J.P.PY, own(e.run.map(fill)), { timeout: 5 * 60e3, windowsHide: true, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } }, (err, out, errOut) => {
      running = false;
      if (!err) J.log(`scheduled (exact) done: ${e.name}`);
      else {
        const why = reasonOf(out, errOut, err);
        // stopped halfway (the five minutes ran out, or the tool says an earlier try was cut off): it may have happened
        const unsure = !!(err.killed || /cut off|may or may not|it may be out:/i.test(why));
        report(unsure ? `The scheduled action "${e.name}" at ${e.at} was cut off partway, so I can't tell whether it was done. Please check.`
          : `The scheduled action "${e.name}" at ${e.at} failed, so it was not done.`, `"${e.name}" failed: ${why}`, unsure ? 'unknown' : 'not done');
      }
      next();
    });
  }
  // A review caught up by day: only when the PC was left alone for a while, nothing is full screen (a film in a
  // browser too, which busyNow lets pass) and nobody has spoken to him. idle.txt (presence/activity.py) is written
  // anew every few seconds: an old one is from before the PC slept, and says nothing about who just woke it.
  const leftAlone = () => {
    if (J.idleMode && J.idleMode.lastActive && Date.now() - J.idleMode.lastActive() < QUIET_MS) return false;
    try {
      const f = J.P.data('idle.txt');
      if (Date.now() - fs.statSync(f).mtimeMs > 60e3 || !(parseFloat(fs.readFileSync(f, 'utf8')) * 1000 >= QUIET_MS)) return false;
    } catch { return false; }
    const a = J.L.recentActivity ? J.L.recentActivity(1)[0] : null;
    return !a || !!(!a.mic && (!a.fs || /^explorer$/i.test(a.app || '')));
  };
  function tick() {
    const [list, bad] = read(FILE);
    if (bad) {
      let m = 0; try { m = fs.statSync(FILE).mtimeMs; } catch {}
      if (m !== badAt) { badAt = m; report('My schedule file cannot be read, so nothing scheduled will run until it is fixed.', `schedule.json cannot be read (${bad})`, 'nothing scheduled runs'); }
      return;
    }
    badAt = 0;
    // (when it loads, and once a day: what was for one day long past is taken out of the file, and said in the log once)
    if (Date.now() - prunedAt > 24 * 3600e3) {
      prunedAt = Date.now();
      const gone = prune(FILE);
      if (gone.length) J.log(`schedule: ${gone.length} entr${gone.length === 1 ? 'y' : 'ies'} for a day long past taken out of the file: ${gone.map((g) => `"${g.name}" (${g.on})`).join(', ').slice(0, 300)}`);
    }
    const state = readState();
    const now = new Date(), t = now.getTime();
    const alive = Number(state['#alive']) || 0;                  // the last time this schedule was looked at, by any run of Assistant
    const first = !alive;                                        // (a schedule never looked at before: nothing old is "missed")
    const mindFree = J.sessionUp() && J.sessionReady() && !J.s.thinking && !J.isSpeaking() && J.s.earState !== 'listening';
    // a routine that runs beside the conversation (mind/side.js) does not need the mind to be free, only its turn
    const sideOk = !!(J.side && typeof J.side.can === 'function' && typeof J.side.active === 'function');
    const sideFree = sideOk && !J.side.active();
    const allOff = J.settings && J.settings.runsOff === true;
    let sent = false, changed = false;
    const live = new Set(['#alive', '#tell', '#last']), seen = new Map(), missed = [], missedQuiet = [];
    const waiting = new Set(queue.map((q) => q.k));
    for (const e of list) {
      const exact = valid(e) && isExact(e);
      for (const o of occurrences(e, now)) {
        // (two entries with the same name, time and days are still two: the second gets a number)
        const base = `${o.key}@${o.day}`, n = seen.get(base) || 0; seen.set(base, n + 1);
        const k = n ? `${base}#${n + 1}` : base;
        live.add(k);
        if (e.off === true || (allOff && !e.on)) continue;       // (switched off in Settings, Routines: runs.js. What they set for one date still comes)
        // the state kept by the version before this one ({name: day}): what ran today then has run
        if (first && !state[k] && o.day === localDay(now) && state[e.name] === o.day) { state[k] = 'run'; changed = true; }
        if (state[k] === 'queued' && !waiting.has(k) && !(running && running === k)) {       // it was waiting when Assistant was restarted
          if (t < o.end) { queue.push({ e, k, end: o.end }); waiting.add(k); continue; }
          state[k] = 'missed'; changed = true;                   // its time passed meanwhile: told, whenever Assistant last looked
          missed.push({ name: e.name, when: `at ${e.at}`, why: 'I was restarted while it was waiting its turn' });
          continue;
        }
        const put = state[k] === 'deferred';                     // (put off at the usage limit: not done, see `defer`)
        if ((state[k] && !put) || t < o.start) continue;         // done or told already, or not yet
        if (t >= o.end) {                                        // its time passed and it never ran
          state[k] = 'missed'; changed = true; deferredAt.delete(k);
          if (put) { J.log(`schedule: "${e.name}" at ${e.at} was not run: the usage limit lasted past its time`); continue; }
          // Told only when Assistant was not looking then (off, or the file could not be read). An entry added or
          // changed after its time has not been missed, on any of the days it would have been due.
          // (one for an exact time runs at the first look inside its window: not run and looked at since its start, it was added after it)
          if (first || alive >= (exact ? o.start : o.end)) continue;
          const when = o.day === localDay(now) ? `at ${e.at}` : `on ${o.day} at ${e.at}`;
          if (exact) missed.push({ name: e.name, when });
          else if (e.prompt) missedQuiet.push(`"${e.name}" ${when}`);
          continue;
        }
        if (exact) { state[k] = 'queued'; changed = true; queue.push({ e, k, end: o.end }); waiting.add(k); continue; }
        // several of its times are due at once (it was off, or waited behind something): the newest does the work of all
        if (e.prompt && !e.on && list.some((x) => x.name === e.name && x.prompt === e.prompt && !x.on && x.off !== true && valid(x) && !isExact(x) && occurrences(x, now).some((n) => n.start > o.start && n.start <= t && t < n.end))) {
          state[k] = 'skipped'; changed = true; deferredAt.delete(k); J.log(`schedule: "${e.name}" at ${e.at} left out: a later time of it is due too`);
          continue;
        }
        if (e.prompt && limited()) {                             // the mind's usage limit is reached: put off, not marked as run
          if (!put) { const kept = defer(state, k, e.name, o.start); changed = true; J.log(`schedule: "${e.name}" at ${e.at} ${kept ? 'put off: the usage limit is reached' : 'left out: the usage limit is reached and a later run of it already waits'}`); }
          continue;
        }
        if (e.prompt && !e.on && SIDE.isReview(e.name, e.prompt)) {
          // (once a day, also when its time was changed after it ran)
          if (!put && state['#last'] && localDay(new Date(state['#last'][e.name] || 0)) === localDay(now)) { state[k] = 'run'; changed = true; J.log(`schedule: "${e.name}" at ${e.at} left out: it ran today already`); continue; }
          if (t >= o.start + WAIT * 60e3 && !leftAlone()) continue;
        }
        // (a focus block holds what can wait; what they were told would happen at this hour does not wait for it)
        const busy = J.L.busyNow();
        const beside = !!(e.prompt && sideOk && J.side.can(e));
        // ("anytime": something they approved for this very time, a timed send: it does not wait for a game or a call to
        // end. 6 Dec 2026: a mail approved for 11:00 sat waiting behind a game he had open.)
        if (!e.prompt || sent || !(beside ? sideFree : mindFree) || (busy && !e.anytime && !(e.on && /^in a focus block/.test(busy)))) continue;
        // today's budget for work nobody asked for is used up (engine/run/meter.js): further runs of a routine wait for
        // tomorrow. Never its first run of the day (so the nightly review and the first look at the inbox always
        // happen), never what they were told would happen at this hour ("on"), never "essential": true.
        const ranToday = Object.keys(state).some((x) => x.startsWith(`${e.name}|`) && x.includes(`@${o.day}`) && state[x] === 'run');
        if (!e.essential && !e.on && ranToday && J.meter && J.meter.over()) {
          state[k] = 'skipped'; changed = true;
          J.log(`schedule: "${e.name}" at ${e.at} left out: today's budget for unasked work is used up`);
          overTold = o.day;
          continue;
        }
        state[k] = 'run'; changed = true; deferredAt.delete(k); ranNow(state, e.name);
        sentAs.set(e.name, { k, start: o.start, end: o.end });
        J.log(`scheduled: ${e.name}${put ? ' (put off at the usage limit, which is over)' : ''}`);
        const toMind = () => J.sendRequest(`[Scheduled task "${e.name}", not asked just now. Nothing you write is spoken or shown, except an answer that begins with TELL: `
        + `(then one or two sentences, said to ${J.P.person().him}). Begin with TELL: only when the result is worth ${J.P.person().his} attention now and you have not already sent ${J.P.person().him} a note of it; `
        // (14 Dec 2026, as a routine beside the conversation is asked, mind/side.js: of the 53 results of the week
        // before, 9 were "could not run, the connector is not loaded", filed as quiet results, and nobody was told)
        + SIDE.NOTE_ASK(J.P.person()) + 'otherwise just finish. If something the task must read cannot be reached (a connector or tool is missing, not loaded, signed out or failing), '
        + `never report that nothing is new: begin your last message with UNREACHABLE: and what could not be read.] ${e.prompt}`, { quiet: true });
        if (!beside || !J.side.run(e.name, e.prompt, { model: e.model, first: e.first, wall: e.wall !== false, timeoutMs: Number(e.minutes) > 0 ? Number(e.minutes) * 60e3 : 0, fallback: toMind })) toMind();
        sent = true;                                             // one request at a time
      }
    }
    // requests for the mind missed while Assistant was off: one entry for the review, never a "repair" each (30 Nov 2026:
    // eight at once made the healer call the schedule a failing part and rest it for a quarter of an hour)
    if (missedQuiet.length) J.log(`schedule: missed while not running: ${missedQuiet.join('; ').slice(0, 400)}`);
    if (missed.length) {                                         // one sentence, however many (a week away is not twelve sentences)
      const what = missed.length === 1 ? `"${missed[0].name}" ${missed[0].when}` : `${missed.length} scheduled actions (${[...new Set(missed.map((m) => `"${m.name}"`))].slice(0, 4).join(', ')})`;
      const why = missed.every((m) => m.why) ? missed[0].why : 'I was not running then';
      report(`I missed ${what}, because ${why}. ${missed.length === 1 ? 'It was' : 'They were'} not done.`,
        `missed while not running: ${missed.map((m) => `"${m.name}" ${m.when}`).join('; ').slice(0, 400)}`, 'not done');
    }
    // what no entry can still ask about is forgotten (the file never grows); old-style keys go too
    for (const k of Object.keys(state)) if (!live.has(k)) { delete state[k]; changed = true; }
    if (JSON.stringify(state['#tell'] || []) !== JSON.stringify(tell)) { state['#tell'] = tell.slice(); changed = true; }      // (told meanwhile: this tick's copy is the old one)
    if (changed || t - alive > 55e3) { state['#alive'] = t; save(state); }
    next();
  }
  every(J, 'schedule', 30, tick);
  J.on('request:compose', (req) => {
    if (/^\[/.test(req.text || '')) return;
    // (said on the day it happened, or not at all: the next morning it is no longer true)
    if (overTold && overTold === localDay(new Date()) && overSaid !== overTold) { overSaid = overTold; req.prefix.push("[Your budget: today's budget for work nobody asked for is used up, so further runs of your routines wait until tomorrow. Say so in one clause if it matters to what they ask.]"); }
  });
  // What could not be said is not put beside a request (26 Dec 2026: "tell them now, before anything else" stood in
  // front of what he asked): the queue takes it and brings it when nothing is being asked (mind/tray.js, fold).
  const take = () => { const l = tell.splice(0).map((x) => SIDE.inert(x, TELL_CHARS)); if (l.length) keepTell(); return l; };
  J.schedule = { tick, take, pending: () => tell.slice(), queued: () => queue.length + (running ? 1 : 0) };
};
Object.assign(module.exports, { LOOK_BACK, read, dueToday, occurrences, reasonOf, localDay, prune });
