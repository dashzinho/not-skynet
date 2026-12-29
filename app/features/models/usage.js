// The usage limit, as one thing the whole app knows.
//
// 15 Dec 2026: the mind runs on the person's own plan, and that plan has a limit. When it was reached, one variable
// inside the harness knew (claude-code/index.js, outUntil) and it changed nothing but the words: the schedule went
// on sending routines into the limit and marked each one as run, lost for the day; a routine beside the conversation
// that failed at it was written off without a word to anyone; and every turn that failed said "is still out until",
// the turns nobody had asked for too. Here the limit is a state, J.usage, that whoever starts work by itself asks:
//
//   out     the limit is reached: nothing that would start a turn by itself starts (engine/run/schedule.js defers its
//           routines without marking them run; mind/side.js, features/presence/msgwatch.js, engine/run/ready.js and the welcome
//           and the briefing of features/presence/presence.js do not begin). Their own requests still go to the mind: it may
//           be over sooner than was said, and someone who asks gets an answer or the line that says why not.
//   until   when it resets, in ms (as the failing turn said, or Claude Code's own notice of the limit; when neither
//           says, as with a monthly spend limit: an hour on, and if it still holds then two, four, up to a day, until
//           something works). Once it has passed, `out` is over by itself.
//   near    Claude Code said the limit is close. ONLY recorded and logged: at what point work nobody asked for should
//           pause before the limit is the person's decision, and nothing here acts on it.
//   told    they have heard of this limit (the harness says it, in its own words: handleError). Once per limit for
//           what nobody asked; see there.
//
// It is set by the harness from a turn that failed at the limit (limit()), and from Claude Code's notice between
// messages ({ k: 'ratelimit' } on 'harness', claude-code/stream.js, whose shape is read tolerantly: its field NAMES
// are logged once per run, so that the real shape can be learnt from the log, and never a value but the status word
// and the reset time). It ends when a turn of the session succeeds, when a routine beside it succeeds, or when
// `until` passes. Kept across a restart (state: usage.json), so a restart in the middle of a limit neither sends the
// routines into it again nor tells them of it twice; what is read back is believed only as far as it can be true
// (a reset time in the future, within eight days).
// Emits 'usage' with the state whenever it changes. Offers J.usage: { out(), limit(until, o), ok(), markTold(), state() }.
'use strict';
const fs = require('fs');
const FILES = require('../../core/engine/settings/paths');   // (readObject, writeJson: one way to read and write a JSON file)

const HOUR = 3600e3, DAY = 24 * HOUR, FAR = 8 * 86400e3;
const hm = (t) => new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });

module.exports = function usage(J) {
  const FILE = (() => { try { return J.P.data('usage.json'); } catch { return ''; } })();
  const st = { out: false, until: null, near: false, told: false, from: '', known: true, wait: 0 };       // (wait: the last wait for an end nobody gave)
  // an "out" that only the notice claimed and a working turn disproved (the plan may go on past its limit): the
  // notice is not believed again until the reset time it gave has passed
  let notBefore = 0, keysLogged = false;
  const state = () => ({ out: st.out, until: st.until, near: st.near, told: st.told });
  const save = () => { if (FILE) FILES.writeJson(FILE, st); };
  const changed = () => { save(); try { J.emit('usage', state()); } catch {} };
  if (FILE) {
    try {
      const v = JSON.parse(fs.readFileSync(FILE, 'utf8').replace(/^﻿/, '')), now = Date.now();
      if (v && v.wait > 0 && v.wait <= DAY) st.wait = v.wait;
      if (v && v.out === true && typeof v.until === 'number' && v.until > now && v.until - now < FAR) {
        st.out = true; st.until = v.until; st.told = v.told === true; st.from = v.from === 'event' ? 'event' : 'failure'; st.known = v.known !== false;
        J.log(`usage: the limit reached before the restart still holds, until about ${hm(st.until)}`);
      }
    } catch {}
  }
  function over(why) {
    if (!st.out) return;
    st.out = false; st.until = null; st.told = false; st.from = '';
    J.log(`usage: the limit is over (${why})`);
    changed();
  }
  // is the limit reached now (a reset time that has passed ends it)
  function out(now = Date.now()) {
    if (st.out && st.until && now >= st.until) over('its reset time has passed');
    return st.out;
  }
  // the limit is reached, until `until` (ms; unknown or past: see `until` above). -> { first: a new limit, told: they have heard of it, until, known: whether that time was given }
  function limit(until, o = {}) {
    const now = Date.now();
    let t = Number(until);
    const known = Number.isFinite(t) && t > now;
    const first = !out(now);
    if (!known) t = now + (first ? (st.wait = Math.min(DAY, st.wait * 2 || HOUR)) : HOUR);
    t = Math.min(t, now + FAR);
    // (15 Dec 2026, review: the notice gave a reset three days away, then a turn failed with a text no reset time was
    // read from, and "an hour on" replaced the three days: the routines went back into the limit every hour. A reset
    // time that is not known never replaces one that is known and still ahead.)
    if (!known && !first && st.until > now) t = st.until; else st.known = known;
    st.out = true; st.until = t;
    if (first) { st.told = false; st.from = o.from === 'event' ? 'event' : 'failure'; J.log(`usage: the limit is reached, ${known ? `until about ${hm(t)}` : `with no end given, looked at again about ${hm(t)}`}: nothing starts by itself until then`); }
    else if (o.from !== 'event') st.from = 'failure';
    changed();
    return { first, told: st.told, until: t, known: st.known };
  }
  // a turn worked: whatever was said of a limit, it is over
  function ok() {
    if (st.wait) { st.wait = 0; if (!st.out) save(); }
    if (!st.out) return;
    if (st.from === 'event') notBefore = st.until || 0;
    over('a turn succeeded');
  }
  function notice(ev, now = Date.now()) {
    if (!keysLogged) { keysLogged = true; J.log(`usage: Claude Code's notice of the limit, its fields: ${String(ev.keys || '').slice(0, 300)} (status "${String(ev.said || '').slice(0, 24)}", ${ev.until ? `reset about ${hm(ev.until)}` : 'no reset time read'})`); }
    if (ev.status === 'out') {
      if (now < notBefore) return;
      limit(ev.until, { from: 'event' });
    } else if (ev.status === 'near') {
      if (!st.near) { st.near = true; J.log(`usage: near the limit${ev.until ? ` (it resets about ${hm(ev.until)})` : ''}: recorded, nothing is changed by it`); changed(); }
    } else if (ev.status === 'ok') {
      if (st.near) { st.near = false; J.log('usage: no longer near the limit'); changed(); }
    }
  }
  J.on('harness', (ev) => {
    // (the session's own events only: a line the app kept for a pause or brought back from the queue is old news)
    if (!ev || ev._late || ev._asked || ev._unasked) return;
    if (ev.k === 'ratelimit') { notice(ev); return; }
    if (ev.k === 'text' && ev.final && !ev.partial && !ev.err && String(ev.text || '').trim() && !/^\s*API Error\b/i.test(String(ev.text))) ok();
  });
  J.usage = { out, limit, ok, state, markTold: () => { if (st.out && !st.told) { st.told = true; save(); } } };
};
