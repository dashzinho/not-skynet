// The message watch: while they are at the PC, Assistant looks at their chats for them, so they do not have to. Every
// twenty minutes a tool with no model (features/presence/msgwatch.py) asks each ability that can list unread chats what is new;
// only when something is does the mind hear of it, and it says nothing unless a message needs them. An answer that
// can be drafted is drafted and waits for one yes; nothing is ever sent, opened or marked read by the watch.
//   - only while they are at the PC (away, their phone tells them), never over a film, a game, a call or a focus block
//   - never an app that is not running, never the app they are in right now
//   - the mind is woken a dozen times a day at most, and not once the day's budget for unasked work is used up
//   - "messageWatch": false in the settings turns it off; a number is the minutes between looks (10 to 120, default 20)
// Offers J.msgwatch: { tick(), every() }.
'use strict';
const path = require('path');
const { execFile } = require('child_process');
const clock = require('../../core/engine/run/clock');

const PER_DAY = 12, HOURS = [8, 22];
// minutes between looks, from the setting (false or 0: off)
function everyOf(v) {
  if (v === false || v === 0 || v === '0' || v === 'off') return 0;
  const n = Number(v);
  return Number.isFinite(n) && n > 0 ? Math.max(10, Math.min(120, Math.round(n))) : 20;
}
const dayKey = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

module.exports = function msgwatch(J) {
  let lastLook = 0, looking = false, day = '', woken = 0;
  const every = () => (J.settings.runsOff === true ? 0 : everyOf(J.settings.messageWatch));
  function tick(now = Date.now()) {
    const min = every();
    if (!min || looking || now - lastLook < min * 60e3) return false;
    const h = new Date(now).getHours();
    if (h < HOURS[0] || h >= HOURS[1]) return false;
    if (dayKey(new Date(now)) !== day) { day = dayKey(new Date(now)); woken = 0; }
    if (woken >= PER_DAY) return false;
    if (!(J.present ? J.present() : true) || J.L.busyNow() || J.L.isQuiet()) return false;
    const beside = !!(J.side && typeof J.side.can === 'function' && J.side.can({ prompt: 'message watch' }));
    if (beside ? !!J.side.active() : (!J.sessionUp() || !J.sessionReady() || J.s.thinking || J.s.turnOpen || J.isSpeaking() || J.s.earState === 'listening')) return false;
    if (J.meter && J.meter.over()) return false;
    if (J.usage && J.usage.out()) return false;                  // (15 Dec 2026: nor while the mind's usage limit is reached, features/models/usage.js: the look would wake a mind that cannot answer)
    lastLook = now; looking = true;
    execFile(J.P.PY, [path.join(J.P.PRESENCE, 'msgwatch.py'), 'look'], { timeout: 4 * 60e3, windowsHide: true, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } }, (err, out) => {
      looking = false;
      const found = String(out || '').trim();
      if (err || !found) return;                                 // nothing new: the mind is not woken
      woken++;
      const who = J.P.person();
      J.log(`message watch: ${found.split('\n').length - 1} chat(s) with something new`);
      const what = `Your message-watch skill, on what follows (they are at the PC).\n${found}`;
      const toMind = () => J.sendRequest(`[Scheduled task "Message watch", not asked just now. Nothing you write is spoken or shown, except an answer that begins with TELL: `
        + `(then one or two sentences, said to ${who.him}). Begin with TELL: only when a message needs ${who.him} now; otherwise just finish.] ${what}`, { quiet: true });
      if (!beside || !J.side.run('Message watch', what, { fallback: toMind })) toMind();
    });
    return true;
  }
  J.on('boot', () => { lastLook = Date.now() - Math.max(0, every() - 3) * 60e3; clock.every(J, 'message watch', 60, () => tick()); });
  J.msgwatch = { tick, every };
};
Object.assign(module.exports, { everyOf });
