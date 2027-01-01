// Reminders (brain/tracking/reminders.json, written by features/reminders/remind.py): each one is spoken when it is due.
// A reminder leaves the file only when it has reached him: said (the voice took it), or put on his phone. Until then
// it stays and is tried again at every look, so it is said the moment he unmutes. (15 Dec 2026: it was taken out of
// the file first and said second, and muted the voice says nothing: such a reminder was gone without a word.)
// He set it for that time, so it is said at that time, night or not, there or not; when he is not at the PC it goes
// to his phone as well. The log says how late it was, never what it was.
'use strict';
const fs = require('fs');
const { every } = require('../../core/engine/run/clock');
const { timeWords } = require('../voice/phrasing');
const { inert, ownWords } = require('../../core/mind/side');

// (a guess at whether it is something to do, "Just reminding you to ...", was wrong for "Rice")
// (due: ten minutes late or more, it says when it was for. "Just a reminder", days late, was heard as now)
function spoken(text, { due = 0, now = Date.now() } = {}) {
  const t = String(text || '').trim().replace(/[.!]+$/, '').replace(/^to\s+/i, '');
  if (!due || now - due * 1000 < 600e3) return t ? `Just a reminder: ${t}.` : 'Just a reminder.';
  const d = new Date(due * 1000), noon = (x) => new Date(x).setHours(12, 0, 0, 0), days = Math.round((noon(now) - noon(d)) / 864e5);
  const at = timeWords(d).replace(/^It's |\.$/g, ''), name = (o) => d.toLocaleDateString('en-GB', o);
  const when = !days ? at : days === 1 ? `yesterday at ${at}` : days < 7 ? `${name({ weekday: 'long' })} at ${at}` : name({ weekday: 'long', day: 'numeric', month: 'long' });
  return `This one was for ${when}${t ? `: ${t}` : ''}.`;
}

// With somebody else in the room, on the phone or at the door (J.companyHere, J.toldToWait) it is said that there is one, and not what it is: the app
// cannot tell a clinic from a kettle. Said whole when marked as one that anybody may hear (remind.py --anyone). Its words then come from his mind, when
// they ask or say they are alone (request:compose, below), or with the next hourly turn once nobody is about. Nor is it said why, or anything shown
const HUSH = "Just a reminder: there's one for you.", AGAIN = 3600;
// told that there is one. Counted from when it is due: moved, or come round again (tick), it is a new one
const told = (r) => r.kept >= r.due;

// One that repeats ("every": ["mon"]): the next of its days, at the same time by the clock on the wall.
function nextOf(r, now = Date.now()) {
  const DAYS = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];
  if (!Array.isArray(r.every) || !r.every.some((d) => DAYS.includes(d))) return 0;
  const d = new Date((r.from || r.due) * 1000);      // (from: the time it had before it was moved, once, perhaps over midnight)
  const [h, m] = Array.isArray(r.clock) ? r.clock : [d.getHours(), d.getMinutes()];          // (kept: a night the clocks change moves it once, not for good)
  do { d.setDate(d.getDate() + 1); d.setHours(h, m); } while (d.getTime() <= now || !r.every.includes(DAYS[d.getDay()]));
  return d.getTime() / 1000;
}

module.exports = function reminders(J) {
  const f = J.P.data('reminders.json');
  const read = () => { try { const v = JSON.parse(fs.readFileSync(f, 'utf8').replace(/^\uFEFF/, '')); return Array.isArray(v) ? v : null; } catch { return null; } };
  const key = (r) => `${r && r.due}|${r && r.text}`;
  const phoneTried = new Map(), waiting = new Set(), sending = new Set();     // key -> last try; keys said to be waiting (logged once); on their way
  const write = (list) => { try { fs.writeFileSync(f + '.tmp', JSON.stringify(list)); fs.renameSync(f + '.tmp', f); } catch { try { fs.writeFileSync(f, JSON.stringify(list)); } catch {} } };
  // taken out once it has reached him: the file as it is now (remind.py may have added one since), written whole or not at all
  function done(r) {
    const list = read();
    if (!list) return;
    const k = key(r), i = list.findIndex((x) => key(x) === k);
    if (i < 0) return;
    const next = nextOf(r);
    // (said: "done, I took it" is about this one, and remind.py must not take off the next, however near it is)
    if (next) list[i] = { ...list[i], due: next, from: undefined, said: Date.now() / 1000 }; else list.splice(i, 1);
    write(list);
    phoneTried.delete(k); waiting.delete(k);
  }
  const hushed = (r) => !r.anyone && !!((J.companyHere && J.companyHere()) || (J.toldToWait && J.toldToWait()));
  // said without its words: marked in the file, so that it is not said twice, nor lost over a restart
  function keep(r) {
    const list = read(), i = list ? list.findIndex((x) => key(x) === key(r)) : -1;
    if (i >= 0) { list[i] = { ...list[i], kept: Math.ceil(Date.now() / 1000) }; write(list); }
  }
  const toPhone = (line) => (J.notifyPhone && J.phoneAvailable && J.phoneAvailable(true) ? J.notifyPhone(line, { again: true, must: true }).catch(() => false) : Promise.resolve(false));
  // They speak, or have just spoken and are being answered: it may be that very thing, done ("oven's off"), and is off the list a moment
  // later. So one that falls due just then waits in the file: while they speak, two minutes at most, and until a quarter of a minute after
  // their words. A long answer or a long piece of work holds nothing: it may be the eggs. -> how many seconds more
  function holdFor(late) {
    const s = J.s || {};
    if (s.earState === 'listening' || s.earState === 'transcribing') return late < 120 ? 15 : 0;
    return (s.thinking || s.turnOpen) && late < 60 ? Math.max(0, 15 - (Date.now() - (s.lastSubmit || 0)) / 1000) : 0;
  }
  const soon = (ms) => { const t = setTimeout(tick, ms); if (t.unref) t.unref(); };
  function tick() {
    const list = read();
    if (!list || !list.length) return;
    const asked = !!(J.pendingAsk && J.pendingAsk());           // (not over a question that waits for their yes, but two minutes late at most, and their phone does not wait)
    const now = Date.now() / 1000;
    let hinted = false;
    for (const r of list) for (let n; r && told(r) && (n = nextOf(r, r.due * 1000)) && n <= now;) { Object.assign(r, { due: n, from: undefined }); write(list); }
    for (const r of list.filter((x) => x && x.due <= now)) {
      const k = key(r), hush = hushed(r), full = spoken(r.text, { due: r.due }), line = hush ? HUSH : full, late = Math.max(0, Math.round(now - r.due));
      const away = !!(J.present && !J.present());
      const known = told(r) && (away || now - r.kept < AGAIN), silent = known || (hush && hinted);              // (two at once: told once)
      if (sending.has(k)) continue;
      if (silent && !known) keep(r);
      if (silent && !away) continue;                          // (away, its words go to their phone all the same)
      const wait = away ? 0 : holdFor(late);
      if (wait) { soon(wait * 1000 + 100); continue; }
      if (asked && late <= 120 && !away && !(J.isMuted && J.isMuted())) continue;
      let said = false;
      if (!silent && (!asked || late > 120)) try { said = J.say(line, { interrupt: false, forThem: !away }) !== false; } catch {}
      if (said) {
        if (hush) { keep(r); hinted = true; } else done(r);
        J.log(`reminder: said${hush ? ' without its words (somebody else is in the room)' : ''}, ${late} s late${away ? ' (he is not at the PC: to his phone as well)' : ''}`);
        if (!hush && away) toPhone(full);
        if (!hush || !away) continue;
      }
      // not said (muted, or no sound), and at the PC: shown on the screen now, and said once it can be (features/presence/watch.js
      // keeps it until then). Not in the middle of an answer: then at the next look
      if (!away && J.announce) {
        if (J.s && (J.s.thinking || J.s.turnOpen)) continue;
        J.announce(line, 'reminder', { phone: !hush, show: true }); if (hush) { keep(r); hinted = true; } else done(r); J.log(`reminder: shown, ${late} s late (not said)`); continue;
      }
      // not said (muted, or the voice is not up yet): his phone, asked once a minute; it stays in the file meanwhile
      // (asked, not sent: features/presence/notify.js sends one line again only after 1, 5 and 15 minutes, and never one that
      // may have gone already. 15 Dec 2026: this loop sent the same note every minute)
      if (!hush && !waiting.has(k)) { waiting.add(k); J.log(`reminder: due and not said (${J.isMuted && J.isMuted() ? 'muted' : 'no voice'}), kept until it reaches him`); }
      if (Date.now() - (phoneTried.get(k) || 0) < 60e3) continue;
      phoneTried.set(k, Date.now()); sending.add(k);
      toPhone(full).then((ok) => { sending.delete(k); if (ok) { done(r); J.log(`reminder: on his phone, ${late} s late`); } });
    }
  }
  every(J, 'reminders', 15, tick);
  if (J.on) {
    J.on('turn:end', () => soon(500)); J.on('ear:state', (s) => { if (s === 'standby') soon(500); });
    // What is due soon, with their words: the app says it and his mind hears that it is done, and neither told the other
    J.on('request:compose', (r) => {
      if (!r || r.quiet || !r.prefix || !ownWords(r.text)) return;
      const now = Date.now() / 1000, plans = J.P.readJson ? J.P.readJson(J.P.data('deadlines.json'), []) : [];
      const near = (l, secs) => (Array.isArray(l) ? l : []).filter((x) => x && x.src !== 'agenda' && x.due - now < secs && (now - x.due < 600 || told(x))).slice(0, 4);
      const row = (x, tool) => `"${inert(String(x.text || ''), 80)}" at ${new Date(x.due * 1000).toTimeString().slice(0, 5)}${x.every ? ', one that repeats' : ''}${told(x) ? ', of which they were only told that there is one, for somebody else was here: when they ask, or say they are alone, say it and take it off' : ''} (${tool})`;
      const all = [...near(read(), 600).map((x) => row(x, 'remind.py')), ...near(plans, 3600).filter((x) => x.due > now).map((x) => row(x, 'nudge.py'))];
      if (all.length) r.prefix.push(`[Still to be said to them soon: ${all.join('; ')}. If what they say now means that one is done or past, take it off in this same step (its tool, done "text": one that repeats comes back the next time); else not a word about it.]`);
    });
  }
  J.reminders = { tick, kept: () => (read() || []).filter((r) => r && told(r)).map((r) => r.text) };
};
module.exports.spoken = spoken;
module.exports.nextOf = nextOf;
