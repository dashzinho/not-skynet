// A focus block: "focus on the report for 45 minutes". For that long everything that can wait is held (the same
// way as during a film or a call: features/reminders/nudger.js busyNow reads the block), what they set themselves still comes
// through (a meeting in ten minutes, a reminder), and he answers when spoken to as always. At the end he says so,
// once. If they have plainly drifted (minutes on a video or a feed), he asks once, and never again in that block.
// Each block is kept (state/logs/focus-log.jsonl) for the week's plan and the time ledger.
// Offers J.focus: { hear({op, mins, what}) -> the line to say ('' = not his to answer), active(), left() }.
'use strict';
const fs = require('fs');
const { every } = require('../../core/engine/run/clock');

const DRIFT = /\b(?:youtube|netflix|twitch|reddit|instagram|tiktok|facebook|twitter|x\.com|9gag|prime video|disney\+?|hbo|crunchyroll|pinterest|tinder|imgur)\b|^(?:steam|steamwebhelper|epicgameslauncher|battle\.net)\b/i;
const words = (s) => new Set(String(s || '').toLowerCase().match(/[a-z0-9]{4,}/g) || []);
// the latest stretch of the record that is all drift: how many seconds it has lasted (0: they are not drifting)
function driftFor(acts, what, now = Date.now() / 1000) {
  const mine = words(what);
  const isDrift = (a) => a && !a.idle && DRIFT.test(`${String(a.app || '').replace(/\.exe$/i, '')} ${a.title || ''}`) && ![...words(`${a.app} ${a.title}`)].some((w) => mine.has(w));
  let i = acts.length - 1;
  if (i < 0 || !isDrift(acts[i])) return 0;
  while (i > 0 && isDrift(acts[i - 1])) i--;
  return now - acts[i].t;
}
const say = (n) => (n >= 60 && n % 60 === 0 ? `${n / 60 === 1 ? 'an hour' : `${n / 60} hours`}` : `${n} minutes`);

module.exports = function focus(J) {
  const FILE = J.P.data('focus.json'), LOG = J.P.data('focus-log.jsonl');
  const read = () => { try { const f = JSON.parse(fs.readFileSync(FILE, 'utf8')); return f && Number.isFinite(f.until) ? f : null; } catch { return null; } };
  const write = (f) => { require('../../core/engine/settings/paths').writeJson(FILE, f); };
  const clear = () => { try { fs.unlinkSync(FILE); } catch {} };
  const keep = (f, kept) => { try { fs.appendFileSync(LOG, JSON.stringify({ t: Math.round(f.started / 1000), mins: Math.round(kept), planned: f.mins, what: f.what || '', drift: !!f.warned }) + '\n'); } catch {} };
  const active = () => { const f = read(); return f && f.until > Date.now() ? f : null; };

  function hear(c) {
    const f = active();
    if (c.op === 'start') {
      const mins = Math.max(5, Math.min(240, Math.round(c.mins || 45)));
      write({ started: Date.now(), until: Date.now() + mins * 60e3, mins, what: String(c.what || '').slice(0, 60) });
      J.log(`focus: ${mins} min${c.what ? ` on ${c.what}` : ''}`);
      return `${say(mins)[0].toUpperCase()}${say(mins).slice(1)}${c.what ? ` on ${c.what}` : ''}. I'll hold what can wait.`;
    }
    if (!f) return '';
    if (c.op === 'left') { const m = Math.max(1, Math.round((f.until - Date.now()) / 60e3)); return `${m} minute${m === 1 ? '' : 's'} left${f.what ? ` on ${f.what}` : ''}.`; }
    if (c.op === 'stop') {
      const kept = (Date.now() - f.started) / 60e3;
      keep(f, kept); clear();
      J.log(`focus: ended by them after ${Math.round(kept)} min`);
      return `Block ended after ${Math.max(1, Math.round(kept))} minute${Math.round(kept) === 1 ? '' : 's'}.`;
    }
    return '';
  }
  function tick() {
    const f = read();
    if (!f) return;
    const asking = !!(J.pendingAsk && J.pendingAsk());           // (a question waits for their yes: nothing is said over it)
    if (f.until <= Date.now()) {
      if (asking) return;
      keep(f, f.mins); clear();
      J.log(`focus: ${f.mins} min done${f.what ? ` (${f.what})` : ''}`);
      // found long after it ended (Assistant was off): it is kept, and nothing is said about it now
      if (Date.now() - f.until > 3 * 60e3 || (J.L.isQuiet && J.L.isQuiet()) || /^on a call/.test(J.L.busyNow() || '')) return;
      // (he may be mid-sentence with them: then it waits for the pause)
      J.say(`That's your ${f.mins === 60 ? 'hour' : say(f.mins)}${f.what ? ` on ${f.what}` : ''}.`, { interrupt: false });
      return;
    }
    if (f.warned || Date.now() - f.started < 5 * 60e3) return;
    let drift = 0; try { drift = driftFor(J.L.recentActivity(12), f.what); } catch {}
    if (drift < 240 || asking || (J.present && !J.present()) || (J.toldToWait && J.toldToWait()) || J.isSpeaking() || J.s.thinking || J.isMuted() || (J.L.isQuiet && J.L.isQuiet())) return;
    f.warned = Date.now(); write(f);
    J.log('focus: they have drifted; asked once');
    J.say(f.what ? `You set this block for ${f.what}. Still on it?` : 'This was a focus block. Still on it?', { interrupt: false });
  }
  J.on('boot', () => every(J, 'focus', 20, tick));
  J.focus = { hear, active: () => !!active(), left: () => { const f = active(); return f ? f.until - Date.now() : 0; }, tick };
};
Object.assign(module.exports, { driftFor, DRIFT });
