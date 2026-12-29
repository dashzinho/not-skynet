// What runs by itself, in one list (28 Dec 2026: "at some point I won't even know what is running or not"): the schedule
// (config/schedule.json), the small checks (each app's "nudges", and the app's own), the look for new messages, and the
// brain's evening reading. Settings shows it (Routines): when each runs, when it last did, on or off, and Erase.
// Off and erased are kept where each is read: "off" on the entry of the schedule, "runs" in the settings for a check,
// "paused" in the brain's own settings. An erased entry of the schedule goes to config/schedule-erased.json, so that it
// can be put back by hand.
'use strict';
const fs = require('fs');
const path = require('path');
const A = require('../plugs/abilities');
const S = require('./schedule');
const { OWN, checkId } = require('../../../features/reminders/nudger');

const DAYS = { mon: 'Monday', tue: 'Tuesday', wed: 'Wednesday', thu: 'Thursday', fri: 'Friday', sat: 'Saturday', sun: 'Sunday' };
const and = (l) => (l.length > 1 ? `${l.slice(0, -1).join(', ')} and ${l.at(-1)}` : l[0] || '');
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const every = (min) => (min % 60 ? `every ${min} minutes` : min === 60 ? 'every hour' : `every ${min / 60} hours`);
function daysOf(e) {
  if (e.on) return `once, on ${e.on}`;
  const d = String(e.days || 'daily').toLowerCase();
  return d === 'daily' ? 'every day' : d === 'weekdays' ? 'Monday to Friday' : d === 'weekends' ? 'at the weekend' : `every ${and(d.split(/[ ,]+/).filter(Boolean).map((x) => DAYS[x] || x))}`;
}
const timesOf = (e) => [].concat(e.at || []).map(String);
// (by the name alone, a second one of that name with a number: its time and days can be changed from the list)
function idsOf(all) { const seen = new Map(); return all.map((e) => { const k = `at:${(e && e.name) || ''}`, n = (seen.get(k) || 0) + 1; seen.set(k, n); return n > 1 ? `${k}#${n}` : k; }); }
// how often: the steps of a check in minutes, and of the days of a routine
const STEPS = [5, 10, 20, 30, 60, 120, 180, 240, 360, 720, 1440], DAYSTEPS = ['mon', 'weekdays', 'daily'];
const everyOf = (settings, n) => { const v = Number(((settings || {}).runsEvery || {})[checkId(n)]); return STEPS.includes(v) ? v : n.every; };
const next = (min, to) => (to === 'more' ? STEPS.filter((s) => s < min).pop() : STEPS.find((s) => s > min));
const dayStep = (e) => { const d = String(e.days || 'daily').toLowerCase(), i = DAYSTEPS.indexOf(d); return i >= 0 ? i : 0; };       // (one day, or days of their own: the fewest)
const moved = (t, by) => { const [h, m] = t.split(':').map(Number), x = h * 60 + m + by; return x < 0 || x > 1439 ? '' : `${String(Math.floor(x / 60)).padStart(2, '0')}:${String(x % 60).padStart(2, '0')}`; };
const MOVE = 30;

module.exports = function runs(J) {
  const FILE = J.P.data('schedule.json'), GONE = path.join(path.dirname(FILE), 'schedule-erased.json');
  const raw = () => { try { const v = JSON.parse(fs.readFileSync(FILE, 'utf8').replace(/^\uFEFF/, '')); return Array.isArray(v) ? v : null; } catch { return null; } };
  const brainFile = () => path.join(J.P.brainSettings(), 'settings.json');
  const readBrain = (f) => { try { return J.P.readObject(path.join(J.P.brainSettings(), f)); } catch { return {}; } };

  // to change it: null when it is there and cannot be read (what they chose in it must not be written over)
  const brainSet = () => { let t; try { t = fs.readFileSync(brainFile(), 'utf8'); } catch (e) { return e.code === 'ENOENT' ? {} : null; } try { const v = JSON.parse(t); return v && typeof v === 'object' && !Array.isArray(v) ? v : null; } catch { return null; } };
  const DAMAGED = 'The settings of the brain cannot be read, so they are left as they are.';

  // when it last ran: written down when it ran, or else what the marks of the last days say (schedule.js keeps three)
  function lastOf(state, name) {
    if (((state['#last'] || {})[name])) return +state['#last'][name] || 0;
    return Math.max(0, ...Object.keys(state).filter((k) => state[k] === 'run' && k.startsWith(`${name}|`)).map((k) => Date.parse(`${k.split('@').pop()}T${k.slice(name.length + 1).split('|')[0].padStart(5, '0')}`) || 0));
  }

  // -> [{ id, kind: 'at' | 'check' | 'brain', name, when, last (ms, 0: not known), note, on, now, erase, can: [what of its time can be changed] }]
  function list() {
    const today = S.localDay(new Date()), all = raw() || [], ids = idsOf(all), state = J.P.readObject(J.P.data('schedule-state.json')), busy = J.side && J.side.active && J.side.active(), out = [];
    for (const [i, e] of all.entries()) {
      if (!e || !e.name || !timesOf(e).some((t) => /^\d{1,2}:\d\d$/.test(t)) || (e.on && String(e.on) < today)) continue;
      const how = timesOf(e).map((t) => state[`${e.name}|${t}|${e.on || e.days || 'daily'}@${today}`]).filter(Boolean).pop();
      out.push({ id: ids[i], kind: 'at', can: e.on ? [] : [...(dayStep(e) > 0 ? ['less'] : []), ...(dayStep(e) < 2 ? ['more'] : []), ...(timesOf(e).every((t) => moved(t, -MOVE)) ? ['earlier'] : []), ...(timesOf(e).every((t) => moved(t, MOVE)) ? ['later'] : [])], name: String(e.name).slice(0, 60), when: cap(`${daysOf(e)} at ${and(timesOf(e))}`), last: lastOf(state, e.name), on: e.off !== true, now: !!(busy && busy.name === e.name), erase: true,
        note: { missed: 'missed today', skipped: 'left out today', deferred: 'waits for the usage limit' }[how] || '' });
    }
    out.sort((a, b) => a.when.localeCompare(b.when));
    if (J.P.SHARED) {
      const b = readBrain('settings.json'), reads = [].concat(b.reads || '22:00').map(String), n = readBrain('night.json');
      out.unshift({ id: 'brain', kind: 'brain', can: ['earlier', 'later'].filter((w) => reads.every((t) => moved(t, w === 'later' ? MOVE : -MOVE))), name: 'The brain reads your day', when: `Every day at ${and(reads)}`, last: (+n.done || 0) * 1000, note: '', on: b.paused !== true, now: n.open === true && +n.after > 0, erase: false });
    }
    const nudger = J.nudger || {}, set = J.settings.runs || {};
    for (const n of [...A.nudges(), ...OWN]) {
      const id = checkId(n); if (set[id] === 'erased') continue;
      const min = everyOf(J.settings, n), key = n.run.join(' '), bad = (nudger.fails || {})[key];
      out.push({ id, kind: 'check', can: ['less', 'more'].filter((w) => next(min, w)), name: cap(n.name && n.name !== n.ability ? n.name : `${n.ability} check`).slice(0, 80), when: cap(`${every(min)}${n.hours[0] <= 0 && n.hours[1] >= 24 ? '' : `, ${n.hours[0]}:00 to ${n.hours[1]}:00`}`), last: +(nudger.ranAt || {})[key] || 0,
        note: bad && bad.n ? 'it failed last time' : '', on: set[id] !== 'off', now: false, erase: true });
    }
    if (A.list().some((a) => a.on && a.manifest.watch)) {
      const w = J.settings.messageWatch, min = typeof w === 'number' && w > 0 ? w : 20;
      out.push({ id: 'messages', kind: 'check', can: w === false ? [] : ['less', 'more'].filter((x) => { const y = next(min, x); return y >= 10 && y <= 120; }), name: 'New messages', when: `Every ${min} minutes`, last: 0, note: '', on: w !== false, now: false, erase: false });
    }
    return out;
  }

  // Everything off (Settings, Routines): each one keeps its own on or off for when it is over. Their own reminders and what
  // they set for one date still come: they asked for those themselves
  const allOff = () => J.settings.runsOff === true;
  function changeAll(to) {
    if (to !== 'on' && to !== 'off') return 'All of it can only be switched on or off.';
    if (J.P.SHARED) { const its = brainSet(); if (!its) return DAMAGED; const { held, ...rest } = its; if (!J.P.writeJson(brainFile(), to === 'off' ? { ...rest, held: true } : rest, 2)) return 'It could not be changed now.'; }
    if (to === 'off') J.settings.runsOff = true; else delete J.settings.runsOff;
    J.save(); J.log(`routines: everything ${to} (by hand or voice)`);
    return '';
  }

  // One change -> '' or why not. to: 'on' | 'off' | 'erase', or of its time 'more' | 'less' (often) | 'earlier' | 'later'; id 'all': on and off
  function change(id, to) {
    if (id === 'all') return changeAll(to);
    const it = list().find((r) => r.id === id);
    if (!it) return 'That is not in the list any more.';
    if (to === 'erase' && !it.erase) return 'This one can only be switched off.';
    const time = ['more', 'less', 'earlier', 'later'].includes(to);
    if (time && !it.can.includes(to)) return to === 'more' || to === 'less' ? `It cannot run ${to} often.` : `It cannot run ${to}.`;
    if (it.kind === 'at') {
      const all = raw(), i = idsOf(all).indexOf(id), [e] = to === 'erase' ? all.splice(i, 1) : [all[i]];
      if (to === 'erase') {
        let gone = []; try { gone = [].concat(JSON.parse(fs.readFileSync(GONE, 'utf8'))); } catch {}
        if (!J.P.writeJson(GONE, [...gone, { ...e, erased: S.localDay(new Date()) }].slice(-50), 2)) return 'It could not be erased now.';
      } else if (time) {
        const was = timesOf(e);
        if (to === 'more' || to === 'less') e.days = DAYSTEPS[dayStep(e) + (to === 'more' ? 1 : -1)];
        else { const at = was.map((t) => moved(t, to === 'later' ? MOVE : -MOVE)); e.at = Array.isArray(e.at) ? at : at[0]; }
        settle(e, was);
      } else if (to === 'on') delete e.off; else e.off = true;
      if (!J.P.writeJson(FILE, all, 2)) return 'It could not be changed now.';
    } else if (it.kind === 'brain') {
      const its = brainSet(); if (!its) return DAMAGED;
      const { paused, ...rest } = its, by = to === 'later' ? MOVE : -MOVE, was = [].concat(rest.reads || '22:00').map(String), at = was.map((t) => moved(t, by));
      if (!J.P.writeJson(brainFile(), time ? { ...its, reads: Array.isArray(rest.reads) ? at : at[0], readsAfter: readsAfter(was, at) } : to === 'off' ? { ...rest, paused: true } : rest, 2)) return 'It could not be changed now.';
    } else if (id === 'messages') {
      if (time) { const w = J.settings.messageWatch; J.settings.messageWatch = next(typeof w === 'number' && w > 0 ? w : 20, to); } else if (to === 'on') { if (J.settings.messageWatch === false) delete J.settings.messageWatch; } else J.settings.messageWatch = false;
      J.save();
    } else if (time) {
      const n = [...A.nudges(), ...OWN].find((x) => checkId(x) === id);
      J.settings.runsEvery = { ...J.settings.runsEvery, [id]: next(everyOf(J.settings, n), to) }; J.save();
    } else {
      const set = { ...J.settings.runs }; if (to === 'on') delete set[id]; else set[id] = to === 'erase' ? 'erased' : 'off';
      J.settings.runs = set; J.save();
    }
    J.log(`routine "${it.name}": ${to === 'erase' ? 'erased' : time ? `${to}${/e/.test(to) && (to === 'more' || to === 'less') ? ' often' : ''}` : to} (by hand or voice)`);
    return '';
  }

  // The same for the brain's reading: no hour counts that lies before now, nor today's new one when the old one has been read
  function readsAfter(was, at) {
    const now = Date.now(), done = (+readBrain('night.json').done || 0) * 1000, on = (t) => { const [h, m] = t.split(':').map(Number); return new Date().setHours(h, m, 0, 0); };
    return Math.max(now, ...was.map((t, i) => (on(t) <= now && done >= on(t) ? on(at[i]) : 0))) / 1000;
  }

  // A time that was changed is for the next time: what has run, or lies behind the clock now, is not run (again). Of the last days
  // too: the hours a routine may still start in can go past midnight. (what had run is looked up as it stood before: one new
  // time can be the next one's old)
  function settle(e, was) {
    const file = J.P.data('schedule-state.json'), state = J.P.readObject(file), now = new Date(), ran = Object.keys(state).filter((x) => state[x] === 'run');
    for (let back = 0; back <= S.LOOK_BACK; back++) {
      const at = new Date(now.getFullYear(), now.getMonth(), now.getDate() - back), day = S.localDay(at);
      timesOf(e).forEach((t, i) => {
        const k = `${e.name}|${t}|${e.days || 'daily'}@${day}`, [h, m] = t.split(':').map(Number);
        if (ran.some((x) => x.startsWith(`${e.name}|${was[i]}|`) && x.endsWith(`@${day}`))) state[k] = 'run';
        else if (!ran.includes(k) && new Date(at).setHours(h, m, 0, 0) <= +now) state[k] = 'skipped';
      });
    }
    J.P.writeJson(file, state);
  }

  // The one a spoken name means: all its words are in one name of the list and in no other
  function find(said) {
    const words = (s) => String(s).toLowerCase().normalize('NFKD').replace(/[^a-z0-9 ]+/g, ' ').split(/\s+/).filter((w) => w && !/^(?:the|my|your|a|of|routine|routines|check|checks|run|round|daily|nightly|weekly)$/.test(w)), want = words(said);
    if (!want.length) return null;
    const hits = list().filter((r) => { const has = words(`${r.name} ${r.id.split(':')[1] || ''}`); return want.every((w) => has.includes(w)); });
    return hits.length === 1 ? hits[0] : null;
  }
  J.runs = { list, change, find, allOff };
};
Object.assign(module.exports, { idsOf, everyOf, STEPS });
