// Speaking up unprompted, at the right moments only: deadlines and reminders coming up, what an ability asks to
// mention (an FPL deadline, a budget inbox: each ability's "nudges" in its ability.json), greeting him when he comes
// back after a break, and the launch self-check. Never while he is busy (full screen, a call), muted or in quiet mode.
'use strict';
const fs = require('fs');
const P = require('../../core/engine/settings/paths');
const A = require('../../core/engine/plugs/abilities');
const { pickFresh } = require('../voice/phrasing');
const { isQuiet, runPy } = require('../../core/mind/intents');

// ---------------- presence: what he is doing, and whether to stay quiet ----------------
const profileName = () => P.firstName();
// Last entries of the activity log (written by features/presence/activity.py whenever something changes)
function recentActivity(n = 60) {
  try {
    const f = P.data('activity.jsonl');
    const fd = fs.openSync(f, 'r'), size = fs.fstatSync(fd).size, len = Math.min(size, 20000);
    const b = Buffer.alloc(len); fs.readSync(fd, b, 0, len, size - len); fs.closeSync(fd);
    return b.toString('utf8').split('\n').filter(Boolean).slice(-n).map((l) => { try { return JSON.parse(l); } catch { return null; } }).filter(Boolean);
  } catch { return []; }
}
// He is in a full-screen game or film, or another app has the microphone (a call): no unprompted talking.
// Returns the reason, or ''. Replies to what he asks are never held back.
// a focus block they asked for (features/presence/focus.js): held like a film or a call, until it ends
let focusSeen = { at: 0, v: null };
function focusNow() {
  if (Date.now() - focusSeen.at < 3000) return focusSeen.v;
  let v = null;
  try { const f = JSON.parse(fs.readFileSync(P.data('focus.json'), 'utf8')); if (f && f.until > Date.now()) v = f; } catch {}
  focusSeen = { at: Date.now(), v };
  return v;
}
function busyNow() {
  const f = focusNow();
  if (f) return `in a focus block${f.what ? ` (${f.what})` : ''}`;
  const a = recentActivity(1)[0];
  if (!a || Date.now() / 1000 - a.t > 6 * 3600) return '';
  if (a.mic) return `on a call in ${a.mic}`;
  if (a.fs && !/^(?:explorer|msedge|chrome|firefox|opera|brave)$/i.test(a.app || '')) return `full screen in ${a.app}`;
  return '';
}
// Watches for him coming back after a break (idle for 40+ minutes, then active for a little while)
class Presence {
  constructor(onReturn) { this.onReturn = onReturn; this.armed = null; this.lastGreet = 0; }
  tick() {
    const acts = recentActivity(80);
    if (acts.length < 2) return;
    const cur = acts[acts.length - 1];
    if (cur.idle) return;
    // the last idle stretch: when it started and when he came back
    let i = acts.length - 1;
    while (i >= 0 && !acts[i].idle) i--;
    if (i < 0) return;
    const backAt = acts[i + 1].t;
    let j = i; while (j > 0 && acts[j - 1].idle) j--;
    const awayMin = (backAt - acts[j].t) / 60 + 3;            // idle is flagged after 3 minutes without input
    const before = j > 0 ? acts[j - 1].t : acts[j].t;
    if (awayMin < 40 || Date.now() / 1000 - backAt > 300 || Date.now() - this.lastGreet < 30 * 60000) return;
    // a stray mouse nudge in an empty room is not a return: wait until he has been active for 20 s
    if (Date.now() / 1000 - backAt < 25 || this.armed === backAt) return;
    let idleS = 999; try { idleS = parseFloat(fs.readFileSync(P.data('idle.txt'), 'utf8')); } catch {}
    if (!(idleS < 15)) return;                                  // no input since: nobody is really there yet
    this.armed = backAt; this.lastGreet = Date.now();
    const firstToday = new Date(before * 1000).toDateString() !== new Date().toDateString() || new Date(before * 1000).getHours() < 5;
    this.onReturn(awayMin, firstToday);
  }
}

// ---------------- proactive nudges + self-check ----------------
// Assistant's own, beside what the abilities ask: once a week, what he learned about them, for them to look over
// (memory/record/learned.py --nudge: silent unless a week has passed and there is something to show).
const OWN = [{ run: [require('path').join(P.RECORD, 'learned.py'), '--nudge'], name: 'What I learned about you', every: 120, hours: [10, 21], repeat: 100, whenSensible: true, page: 'learned.html' },
  // what has to be paid, renewed or replaced (mind/admin.py): one sentence when one reaches a day it is told on.
  // The sentence belongs to the stage ("Coming up", "Close now", "Overdue") and carries the full date; the tool
  // itself knows what was said and when (it reads this state), so each stage is said once and what is overdue again
  // every four days. (repeat: only a guard against the same sentence twice in three days)
  { run: [require('path').join(P.MIND, 'admin.py'), '--nudge'], name: 'Bills and renewals', every: 180, hours: [9, 21], repeat: 72 },
  // Working together (each tool prints its sentence and, on a second line "OFFER: ...", what a plain yes then asks for):
  // a kind of thing they always say yes to, proposed to be done unasked (engine/guard/trust.py). (26 Dec 2026: the desk, the
  // week and a takeover are no longer offered out of nothing: the homecoming and the briefing name what waits.)
  { run: [require('path').join(P.GUARD, 'trust.py'), '--nudge'], name: 'Things you always say yes to', every: 240, hours: [10, 21], repeat: 24 * 14, whenSensible: true, offers: true },
  // a day or two before they travel: what falls into the time away (features/presence/away.py), offered to be sorted out
  { run: [require('path').join(P.PRESENCE, 'away.py'), '--nudge'], name: 'Before you travel', every: 120, hours: [9, 21], repeat: 48, whenSensible: true, offers: true }];
// what a check is called where it is switched off or erased (settings: "runs"; runs.js)
const checkId = (n) => `check:${n.ability || 'own'}:${[require('path').basename(n.run[0]), ...n.run.slice(1)].join(' ')}`;
const FAILS_MAX = 3;           // a check that fails this often in a row is stopped: tried once a day from then on, or at once when its file changes
// (the time first: put behind words of any shape, "be there, then walk down in 15 minutes" told them the wrong thing)
const span = (mins) => (mins >= 90 ? `about ${Math.round(mins / 60)} hours` : mins <= 1 ? 'a minute' : `${mins} minutes`);
const ahead = (text, mins) => `In ${span(mins)}: ${String(text).trim().replace(/[.!]+$/, '')}.`;
class Nudger {
  // hooks: say(text, opts) -> bool, isSpeaking(), isThinking(), isMuted(), log(msg), checks() -> [problems], showPage(name, html),
  // unheard() -> why nothing should be said now or '' (mind/replies.js), asking() -> a question waits for their yes, announce(text)
  constructor(h) {
    this.h = h; this.lastNudge = 0; this.held = new Set();
    this.stateFile = P.data('nudge-state.json');
    this.state = {}; try { this.state = JSON.parse(fs.readFileSync(this.stateFile, 'utf8')); } catch {}
    const kept = (v) => (v && typeof v === 'object' && !Array.isArray(v) ? v : {});
    this.ranAt = kept(this.state.ranAt);   // ability nudge -> when it last ran (kept: a restart is no reason to run them all again)
    this.fails = kept(this.state.fails);   // -> { n: failures in a row, tool: when its file was last changed }
  }
  since(id) { const ms = Date.now() - (this.ranAt[id] || 0); return ms < 0 ? Infinity : ms; }        // (a time that lies ahead: the clock was wrong once)
  // somebody else is in the room (core/mind): what has a time is announced without saying what it is, and the rest waits
  company() { return !!(this.h.company && this.h.company()); }
  asking() { return !!(this.h.asking && this.h.asking()); }
  save() { this.state.ranAt = this.ranAt; this.state.fails = this.fails; try { fs.writeFileSync(this.stateFile, JSON.stringify(this.state)); } catch {} }
  // urgent: something of his own that starts within minutes (a meeting, a deadline he set). A film or a game in
  // full screen does not hold that back (a call still does), nor the pause between two heads-ups.
  // left: the minutes until it begins. In the last five it is said even beside an open question: after that it is no use
  // own: what they set themselves has no closing hour, and waits for an answer to be over but not for a lull: the hours, the
  // lulls and the pauses are for what he brings up himself
  sensible(urgent, left = Infinity, own = false) { return !this.holds(urgent, left, own); }
  // why it is not said now, or ''
  holds(urgent, left = Infinity, own = false) {
    const hr = new Date().getHours(), busy = busyNow();
    if (this.asking() && !(urgent && left <= 5)) return 'a question waits for their yes';       // (never over it)
    if (!own && this.company()) return 'somebody else is in the room';
    if (isQuiet()) return 'quiet mode';
    if (this.h.isMuted()) return 'muted';
    if (this.h.isSpeaking()) return 'he is speaking';
    if (left > 2 && this.h.talking && this.h.talking()) return 'they are speaking';       // (it may be that very thing, done; after that it waits with the voice: speak)
    if (!own && (hr < (urgent ? 7 : 8) || hr >= (urgent ? 23 : 22))) return 'the hour';
    if (urgent) return /^on a call/.test(busy) ? busy : '';
    if (busy) return busy;
    if (own) return (this.h.midAnswer || this.h.isThinking)() ? 'an answer is open' : '';
    if (this.h.unheard && this.h.unheard()) return this.h.unheard();
    return this.h.isThinking() ? 'in the middle of a talk' : Date.now() - this.lastNudge > 5 * 60000 ? '' : 'something was said a moment ago';
  }
  // The most useful single thing to mention right now, or ''
  upcoming() {
    if (this.company()) return '';
    const now = Date.now() / 1000;
    let list = []; try { list = JSON.parse(fs.readFileSync(P.data('deadlines.json'), 'utf8')); } catch {}
    const next = (Array.isArray(list) ? list : []).filter((d) => !d.off && d.due > now && d.due - now < 4 * 3600).sort((a, b) => a.due - b.due)[0];
    if (next) {
      const mins = Math.round((next.due - now) / 60);
      return ahead(next.text, mins);
    }
    let rem = []; try { rem = JSON.parse(fs.readFileSync(P.data('reminders.json'), 'utf8')); } catch {}
    const r = (Array.isArray(rem) ? rem : []).filter((x) => x.due > now && x.due - now < 3600).sort((a, b) => a.due - b.due)[0];
    if (r) return `You've a reminder in ${span(Math.round((r.due - now) / 60))}: ${r.text}.`;
    return '';
  }
  // He is back at the PC after a long break: greet him like a person would, with one useful thing if there is one
  greet(awayMin, firstToday) {
    const hr = new Date().getHours();
    if (this.asking() || isQuiet() || this.h.isMuted() || this.h.isSpeaking() || this.h.isThinking() || busyNow() || hr < 6 || hr >= 23) return;
    const name = profileName();
    const part = hr < 12 ? 'Morning' : hr < 18 ? 'Afternoon' : 'Evening';
    const n = name && Math.random() < 0.6 ? `, ${name}` : '';
    const hello = firstToday ? pickFresh([`${part}${n}.`, `Good ${part.toLowerCase()}${n}.`])
      : awayMin > 180 ? pickFresh([`${part}${n}. Welcome back.`, `There you are${n}.`, `Welcome back${n}.`])
        : pickFresh([`Welcome back${n}.`, `Hey${n}, welcome back.`, `${part}${n}.`]);
    const news = this.upcoming();
    this.lastNudge = Date.now();
    this.h.log(`greeting after ${Math.round(awayMin)} min away`);
    this.h.say(news ? `${hello} ${news}` : hello, { interrupt: false, pace: 0.97 });
  }
  // How a thing worth telling reaches him now: 'say' (he is at the PC and can be spoken to), 'phone' (he is away
  // and a note can go to his phone), or '' (not now: mid-conversation, a call, the night).
  // own: something he set himself (a deadline). theirWord: they told him of it, so it is said into the room at night too;
  // what only stands in their calendar at night waits until somebody is there
  route(urgent, left, own, theirWord = own) {
    const here = this.h.present ? this.h.present() : true;
    if (here && this.sensible(urgent, left, own)) return 'say';
    if (!here && this.h.phoneOk && this.h.phoneOk(own) && Date.now() - this.lastNudge > 2 * 60000) return 'phone';
    // something of his own that starts within minutes, no input for a while (a film) and no phone to reach: it is
    // said into the room rather than not at all (review, 1 Dec 2026: it was never delivered)
    if (urgent && !here && this.sensible(true, left, theirWord)) return 'say';
    return '';
  }
  canShow() {
    if (!this.h.show || !(this.h.isMuted() || isQuiet()) || this.h.isThinking()) return false;
    return !this.h.present || this.h.present() || !(this.h.phoneOk && this.h.phoneOk(true));
  }
  // once: what this note is about, for the phone (its words change by the minute: features/presence/notify.js)
  async tell(text, key, how, urgent, once) {
    if (how === 'say') return this.speak(text, key, !!once) !== false;
    if (how === 'show') { this.lastNudge = Date.now(); this.h.log(`nudge (shown): ${text}`); this.h.show(text); return true; }
    if (how !== 'phone') return false;
    this.lastNudge = Date.now();
    let ok = await this.h.phone(text.replace(/ Want me to [^.?!]*\?$/, ''), once);       // (a question he cannot answer from his phone is left out)
    if (!ok && urgent && this.sensible(true)) return this.speak(text, key, !!once) !== false;      // (the phone refused: aloud, then)
    if (ok && key) { this.state[key] = Date.now(); this.save(); }
    if (ok) this.h.log(`nudge (to his phone): ${text}`);
    return ok;
  }
  // theirs: something with a time that they set or that is in their calendar. Said however long they talk, as a reminder is (voice/speech.js)
  speak(text, key, theirs = false) {
    this.lastNudge = Date.now();
    if (key) { this.state[key] = Date.now(); this.save(); }
    this.h.log(`nudge: ${text}`);
    return this.h.say(text, { interrupt: false, pace: 0.97, ...(theirs && (!this.h.present || this.h.present()) ? { forThem: true } : {}) });
  }
  async tick() {
    // 1. deadlines and appointments (deadlines.json, filled with features/reminders/nudge.py from the calendar or by voice)
    const f = P.data('deadlines.json');
    let list = []; try { list = JSON.parse(fs.readFileSync(f, 'utf8')); } catch {}
    list = (Array.isArray(list) ? list : []).filter((d) => d && typeof d === 'object' && Number.isFinite(d.due));     // (one bad entry stopped every nudge)
    if (list.length) {
      const now = Date.now() / 1000; let dirty = false;
      for (const d of list) {
        d.fired = Array.isArray(d.fired) ? d.fired : [];
        for (const lead of [...(Array.isArray(d.lead) ? d.lead : [60, 10])].sort((a, b) => b - a)) {
          const left = (d.due - now) / 60;
          // (a focus block holds what HE would mention; a deadline they set themselves comes through it at every lead, as a call never does)
          const is = left <= lead && left > 0 && !d.fired.includes(lead);
          // (muted or in quiet mode at the PC, or with no phone to reach: on the screen, without a word)
          // (one that was held until the last quarter of an hour is as urgent as one set for it)
          const urgent = lead <= 15 || left <= 15 || /^in a focus block/.test(busyNow()), k = `${d.text}|${d.due}|${lead}`;
          const how = is ? this.route(urgent, left, true, d.src !== 'agenda') || (this.canShow() ? 'show' : '') : '';        // (never for what has already begun)
          if (is && !how && !this.held.has(k)) { this.held.add(k); this.h.log(`nudge held (${this.h.present && !this.h.present() ? 'they are not at the PC' : this.holds(urgent, left, true)}), said as soon as it can be: ${d.text}, ${span(Math.round(left))} ahead`); }
          if (left <= 0 && !d.fired.includes(lead) && this.held.delete(k)) this.h.log(`nudge never said, it was held until it began: ${d.text}`);
          if (how) {
            const line = `Heads up. ${how !== 'phone' && this.company() ? `Something of yours starts in ${span(Math.max(1, Math.round(left)))}. Ask me what.` : ahead(d.text, Math.round(left))}`;
            // (every lead this one covers is done with it: "in 8 minutes" is not said for the hour's and the ten minutes' lead both)
            if (await this.tell(line, '', how, urgent, k)) { for (const l of (Array.isArray(d.lead) ? d.lead : [60, 10])) if (l >= left && !d.fired.includes(l)) d.fired.push(l); if (!d.fired.includes(lead)) d.fired.push(lead); dirty = true; }
          }
        }
      }
      // (a note to his phone can take minutes: what nudge.py or agenda.py added to the file meanwhile is kept, and
      // only the "said" marks are carried over to it)
      if (dirty) {
        let fresh = null; try { fresh = JSON.parse(fs.readFileSync(f, 'utf8')); } catch {}
        if (Array.isArray(fresh)) {
          const mine = new Map(list.map((d) => [`${d.text}|${d.due}`, d]));
          list = fresh.filter((d) => d && typeof d === 'object' && Number.isFinite(d.due));
          for (const d of list) { const m = mine.get(`${d.text}|${d.due}`); if (m) d.fired = [...new Set([...(Array.isArray(d.fired) ? d.fired : []), ...m.fired])]; }
        }
      }
      const keep = list.filter((d) => d.due > Date.now() / 1000 - 3600);
      // whole or not at all: features/presence/agenda.py and nudge.py read and write the same file
      // (on Windows the swap is refused while the other side has the file open: then it is written in place)
      if (dirty || keep.length !== list.length) {
        const out = JSON.stringify(keep);
        try { fs.writeFileSync(f + '.tmp', out); fs.renameSync(f + '.tmp', f); }
        catch { try { fs.writeFileSync(f, out); } catch {} try { fs.unlinkSync(f + '.tmp'); } catch {} }
      }
    }
    // 2. what enabled abilities ask to mention: each one's tool runs every so often; the first line it prints is said
    //    (once: the same line is not said again for repeatHours)
    //    Only so many a day (settings: nudgesPerDay, 3): what he set himself (a deadline, a reminder, his calendar)
    //    is always said; what Assistant thinks worth mentioning must stay rare enough to be listened to.
    const hr = new Date().getHours(), today = new Date().toDateString();
    if (this.state.day !== today) { this.state.day = today; this.state.said = 0; this.state.offers = 0; this.save(); }
    const cap = this.h.cap ? this.h.cap() : 3;
    // (what their own abilities have to say comes before what he would like to bring up himself)
    const set = P.settingsFile(), off = set.runs || {}, often = set.runsEvery || {};
    for (const n of set.runsOff === true ? [] : [...A.nudges(), ...OWN]) {
      const id = n.run.join(' ');
      if (off[checkId(n)]) continue;
      if (hr < n.hours[0] || hr >= n.hours[1] || this.since(id) < (Number(often[checkId(n)]) || n.every) * 60000) continue;
      if (n.whenSensible && this.route() !== 'say') continue;      // it shows a page as it speaks: only when he is there to be spoken to
      // The day's count is for remarks. An offer to sit down together (the desk, the week, a standing: n.offers) is
      // not one of them: it has its own limit of two a day, so it never uses up what their own checks have to say.
      const capped = (this.state.said || 0) >= cap;
      if (capped && this.heldDay !== today) { this.heldDay = today; this.h.log(`nudges: ${cap} said today, the rest wait for tomorrow`); }
      if (n.offers ? (this.state.offers || 0) >= 2 : capped) continue;
      let tool = 0; try { tool = fs.statSync(n.run[0]).mtimeMs; } catch {}
      const bad = this.fails[id] && this.fails[id].tool === tool ? this.fails[id] : { n: 0, tool };
      if (bad.n >= FAILS_MAX && this.since(id) < 24 * 3600e3) continue;       // (stopped, and said so, below; a day without a network must not end it for good)
      this.ranAt[id] = Date.now();
      let failed = '';
      const all = await new Promise((res) => runPy(n.run, (err, o) => res(err ? (failed = err.killed ? 'stopped, it took too long' : String(err.message || err).trim().split('\n').pop().trim().slice(0, 160) || 'it failed', []) : String(o || '').split('\n').map((l) => l.trim()).filter(Boolean))));
      if (failed) {
        bad.n += 1; this.fails[id] = bad;
        const name = n.name || require('path').basename(n.run[0], '.py');
        this.h.log(`nudge check failed (${bad.n} in a row): ${name}: ${failed}${bad.n >= FAILS_MAX ? '; stopped, tried again in a day' : ''}`);
        if (bad.n === FAILS_MAX && this.h.announce) this.h.announce(`My own check "${name}" failed ${FAILS_MAX} times in a row, so I stopped it for now.`);
      } else delete this.fails[id];
      this.save();
      const out = all[0] && !/^OFFER:/.test(all[0]) ? all[0] : '';
      const offer = (all.find((l) => /^OFFER:\s*\S/.test(l)) || '').replace(/^OFFER:\s*/, '');
      const decline = (all.find((l) => /^DECLINE:\s*\S/.test(l)) || '').replace(/^DECLINE:\s*/, '');
      if (offer && !n.offers && (this.state.offers || 0) >= 2) continue;       // (a remark that carries an offer counts as one too)
      // (a line that counts down says one thing: "in 10 hours" and "in 9 hours" were six notes. Once, and once more in the last three hours)
      const key = `nudge:${out.replace(/,? ?\bin (?:about )?(\d+) (minute|hour|day)s?\b/g, (m, n2, u) => (u === 'minute' || (u === 'hour' && +n2 <= 3) ? ' soon' : ''))}`;
      const how = out && Date.now() - (this.state[key] || 0) > n.repeat * 3600000 ? this.route() : '';
      if (how) {
        if (how === 'say' && n.page && this.h.ownPage) this.h.ownPage(n.page);      // the page it wrote is his own: shown as he says the line
        if (await this.tell(out, key, how)) {
          if (n.offers || offer) this.state.offers = (this.state.offers || 0) + 1; else this.state.said = (this.state.said || 0) + 1;       // (only what was really said counts)
          this.save();
          // a plain "yes" now asks for exactly this; a plain "no" is told to the tool that offered, so it does not come back
          if (how === 'say' && offer && this.h.offer) this.h.offer(offer, decline ? () => runPy([n.run[0], ...decline.split(/\s+/)], () => {}) : null, decline ? `PY ${n.run[0]} ${decline}` : '');
        }
      }
    }
  }
  // Launch self-check: speak only if something is broken (second look a minute later, so slow starts do not cry wolf)
  selfCheck(round = 1) {
    const problems = this.h.checks();
    try { fs.writeFileSync(P.data('selfcheck.json'), JSON.stringify({ at: new Date().toISOString(), round, problems })); } catch {}
    if (!problems.length) { this.h.log('self-check ok'); return; }
    this.h.log(`self-check round ${round}: ${problems.join('; ')}`);
    if (round < 2) { setTimeout(() => this.selfCheck(2), 60000); return; }
    const spoken = !(this.h.unheard && this.h.unheard()) && this.h.say(`Heads up. Startup check found a problem: ${problems.join(', and ')}.`, { interrupt: false, pace: 0.92 });
    if (!spoken) this.h.showPage('selfcheck.html', `<h1>Startup check</h1><p class="bad">Something is not working.</p><ul>${problems.map((p) => `<li>${p}</li>`).join('')}</ul>`);
  }
}

module.exports = { OWN, checkId, Presence, Nudger, busyNow, recentActivity };
