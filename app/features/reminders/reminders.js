// Reminders (brain/tracking/reminders.json, written by features/reminders/remind.py): each one is spoken when it is due.
// A reminder leaves the file only when it has reached him: said (the voice took it), or put on his phone. Until then
// it stays and is tried again at every look, so it is said the moment he unmutes. (15 Dec 2026: it was taken out of
// the file first and said second, and muted the voice says nothing: such a reminder was gone without a word.)
// He set it for that time, so it is said at that time, night or not, there or not; when he is not at the PC it goes
// to his phone as well. The log says how late it was, never what it was.
'use strict';
const fs = require('fs');
const { every } = require('../../core/engine/run/clock');

// Said like a person (22 Nov 2026: "Reminder. stretch"): "remind me to stretch" keeps "stretch", so it is something
// to do: "Just reminding you to stretch."; anything else ("the parcel", "that Maya called"): "Just a reminder: ...".
function spoken(text) {
  const t = String(text || '').trim().replace(/[.!]+$/, '');
  if (!t) return 'Just a reminder.';
  if (/^(?:the|a|an|my|your|his|her|their|our|that|this|it|there|today|tomorrow)\b/i.test(t) || /^[A-Z][a-z]+ (?:is|has|called|said)\b/.test(t)) return `Just a reminder: ${t}.`;
  return `Just reminding you to ${t.replace(/^to\s+/i, '')}.`;
}

module.exports = function reminders(J) {
  const f = J.P.data('reminders.json');
  const read = () => { try { const v = JSON.parse(fs.readFileSync(f, 'utf8').replace(/^\uFEFF/, '')); return Array.isArray(v) ? v : null; } catch { return null; } };
  const key = (r) => `${r && r.due}|${r && r.text}`;
  const phoneTried = new Map(), waiting = new Set(), sending = new Set();     // key -> last try; keys said to be waiting (logged once); on their way
  // taken out once it has reached him: the file as it is now (remind.py may have added one since), written whole or not at all
  function done(r) {
    const list = read();
    if (!list) return;
    const k = key(r), i = list.findIndex((x) => key(x) === k);
    if (i < 0) return;
    list.splice(i, 1);
    try { fs.writeFileSync(f + '.tmp', JSON.stringify(list)); fs.renameSync(f + '.tmp', f); } catch { try { fs.writeFileSync(f, JSON.stringify(list)); } catch {} }
    phoneTried.delete(k); waiting.delete(k);
  }
  const toPhone = (line) => (J.notifyPhone && J.phoneAvailable && J.phoneAvailable(true) ? J.notifyPhone(line, { again: true, must: true }).catch(() => false) : Promise.resolve(false));
  function tick() {
    const list = read();
    if (!list || !list.length) return;
    const asked = !!(J.pendingAsk && J.pendingAsk());           // (not over a question that waits for their yes, but two minutes late at most, and their phone does not wait)
    const now = Date.now() / 1000;
    for (const r of list.filter((x) => x && x.due <= now)) {
      const k = key(r), line = spoken(r.text), late = Math.max(0, Math.round(now - r.due));
      if (sending.has(k)) continue;
      const away = !!(J.present && !J.present());
      if (asked && late <= 120 && !away && !(J.isMuted && J.isMuted())) continue;
      let said = false;
      if (!asked || late > 120) try { said = J.say(line, { interrupt: false }) !== false; } catch {}
      if (said) {
        done(r);
        J.log(`reminder: said, ${late} s late${away ? ' (he is not at the PC: to his phone as well)' : ''}`);
        if (away) toPhone(line);
        continue;
      }
      // not said (muted, or no sound), and at the PC: shown on the screen now, and said once it can be (features/presence/watch.js
      // keeps it until then). Not in the middle of an answer: then at the next look
      if (!away && J.announce) {
        if (J.s && (J.s.thinking || J.s.turnOpen)) continue;
        J.announce(line, 'reminder', { phone: true, show: true }); done(r); J.log(`reminder: shown, ${late} s late (not said)`); continue;
      }
      // not said (muted, or the voice is not up yet): his phone, asked once a minute; it stays in the file meanwhile
      // (asked, not sent: features/presence/notify.js sends one line again only after 1, 5 and 15 minutes, and never one that
      // may have gone already. 15 Dec 2026: this loop sent the same note every minute)
      if (!waiting.has(k)) { waiting.add(k); J.log(`reminder: due and not said (${J.isMuted && J.isMuted() ? 'muted' : 'no voice'}), kept until it reaches him`); }
      if (Date.now() - (phoneTried.get(k) || 0) < 60e3) continue;
      phoneTried.set(k, Date.now()); sending.add(k);
      toPhone(line).then((ok) => { sending.delete(k); if (ok) { done(r); J.log(`reminder: on his phone, ${late} s late`); } });
    }
  }
  every(J, 'reminders', 15, tick);
  J.reminders = { tick };
};
module.exports.spoken = spoken;
