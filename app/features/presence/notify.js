// Reaching him while he is away from the PC. At the PC nothing goes to his phone, muted and in quiet mode too: it is on the
// screen there, or it waits (30 Dec 2026: far too many of them, most while the person sat there). An enabled ability may offer a way
// to put a short note on his phone ("notify": ["tool.py", "arg"] in its ability.json: the tool is given the text and
// decides itself whether it may send, e.g. a note to his own chat that he allowed once). Everything Assistant notices on
// his own (a deadline coming up, a watch that came true, what a scheduled task found) goes there when it cannot be
// said, instead of waiting for the next time he talks.
// (1 Dec 2026: "I need him to proactively check stuff and notify me. Literally like my assistant." The heads-ups
// existed, but only aloud, only at the PC, and he had been muted all day.)
// Offers J.present() (is he at the PC now), J.notifyPhone(text) -> Promise<bool>, J.phoneAvailable() (is there a way, is it day, is
// he away). What he did not ask for himself (no `again`, no `key`) is held to three notes a day; what must be in time
// (`must`, or a `key`) goes also while a film or a call is on and nobody has touched the PC for five minutes.
// "phoneNotes": false in settings turns the phone off; notes go out between 8 and 22 only.
//
// What the tool answers (its last line of output, JSON; without one, its exit code says whether it went):
//   {"ok": true}                    sent
//   {"ok": false, "error": "..."}   not sent. "not allowed" in the error: nothing is tried for half an hour
//   "pending": true                 (optional, with either ok) taken and waiting on its side: it will go, or he will
//                                   be asked. It counts as sent and is never sent again from here
//                                   "in use" in the error: they are in that app themselves (a call); no try is counted,
//                                   and nothing is tried for five minutes
//   "cap": true                     (optional) its limit for the day is reached: nothing more is tried until tomorrow
// A note is never sent twice on a guess (15 Dec 2026: a reminder that the tool had taken and was holding, and one it
// was still sending when its three minutes ran out, were sent again every minute by the callers, so notes could
// arrive twice). So: a tool stopped by the time limit may have sent it, and that line is not sent again by itself;
// after any other failure the same line is tried again after 1, 5 and 15 minutes and then given up, with a log line.
// A note whose words change by the minute ("in 57 minutes") carries opts.key, what it is about: its tries are counted by
// that, and it is given up after two. Two failures with one cause are said aloud, once a day: nothing arrives there.
// Callers may ask as often as they like: a line that is waiting, given up or possibly sent answers false at once.
'use strict';
const fs = require('fs');
const { execFile } = require('child_process');

module.exports = function notify(J, opts = {}) {
  const timeoutMs = opts.timeoutMs || 180000;             // (a test waits less)
  const idleSeconds = () => { try { return parseFloat(fs.readFileSync(J.P.data('idle.txt'), 'utf8')); } catch { return NaN; } };
  // at the PC: something typed or moved in the last five minutes (unknown counts as there: nothing is sent on a guess)
  J.present = () => { const s = idleSeconds(); return !Number.isFinite(s) || s < 300; };
  // ...or a film, a game or a call, which takes no key or mouse for a while: two hours at most, he may have left it open. What must
  // reach him in time (his own reminder or deadline) does not wait for that: it would be lost if he had gone out
  const atPc = (must) => { if (J.present()) return true; const a = !must && idleSeconds() < 2 * 3600 && J.L && J.L.recentActivity && J.L.recentActivity(1)[0]; return !!(a && (a.fs || a.mic)); };
  const hoursOk = () => { const h = new Date().getHours(); return h >= 8 && h < 22; };
  const tool = () => (J.settings.phoneNotes === false ? null : (J.abilities.notifier ? J.abilities.notifier() : null));
  J.phoneAvailable = (must) => !!tool() && hoursOk() && !atPc(must);
  // The mind knows when he cannot be heard, and how to reach him then (1 Dec 2026: "if he is muted, he should know
  // he is muted, and that if he needs to contact me it should be done via WhatsApp")
  J.on('request:compose', (req) => {
    if (!J.isMuted || !J.isMuted()) return;
    const t = atPc() ? null : tool();
    req.prefix.push('[You are muted: nothing you say is heard, your answer is only shown as text on your screen. Keep it to one or two short sentences'
      + (t ? `, and if something must reach them when they are not looking at it, put it on their phone: PY ${t.join(' ')} <text> (one short note; it says if it is not allowed).` : '.')
      // (26 Dec 2026: it said that "unmute" turns the voice back on when no spoken word did, mind/intents.js; asked
      // to unmute, the mind then went through its own files and removed the mute itself)
      + ' If they ask why you are silent, or want your voice back, tell them you are muted and that saying "unmute", or the mute switch in the orb\'s menu or in your settings, turns your voice back on.'
      + ' It is their setting: never change it yourself.]');
  });
  const OWN_A_DAY = 3;
  let ownDay = '', ownSent = 0;
  let last = { text: '', at: 0 }, refusedAt = 0, capUntil = 0, busyUntil = 0;
  const BACKOFF = [60e3, 5 * 60e3, 15 * 60e3], FORGET = 6 * 3600e3;
  const tried = new Map();        // line -> { at, fails, nextAt, flying, maybe, gaveUp }: forgotten after six hours, when the same words are news again
  let brokenDay = '';
  const short = (line) => line.slice(0, 80);
  J.notifyPhone = (text, opts = {}) => new Promise((res) => {
    const t = tool(), line = String(text || '').replace(/\s+/g, ' ').trim().slice(0, 600);
    if (!t || !line || !hoursOk() || atPc(opts.must || opts.key)) return res(false);
    const now = Date.now(), own = !opts.again && !opts.key, today = new Date().toDateString();
    if (ownDay !== today) { ownDay = today; ownSent = 0; }
    for (const [k, v] of tried) if (!v.flying && now - v.at > FORGET) tried.delete(k);
    if (!opts.again && line === last.text && now - last.at < 6 * 3600e3) return res(true);     // the same note twice says nothing new
    if (now - refusedAt < 30 * 60e3) return res(false);                                // not allowed (yet): not tried on every tick
    if (now < busyUntil) return res(false);                                            // they are in that app themselves
    if (now < capUntil) return res(false);                                             // the day's limit: tomorrow
    if (own && ownSent >= OWN_A_DAY) return res(false);                                // (what he did not ask for: it waits until he is back)
    const k = opts.key || line, was = tried.get(k);
    if (was && (was.flying || was.maybe || was.gaveUp || now < was.nextAt)) return res(false);
    const s = was || { at: now, fails: 0, nextAt: 0 };
    s.flying = true; s.at = now; tried.set(k, s);
    execFile(J.P.PY, [...t, line], { timeout: timeoutMs, windowsHide: true, maxBuffer: 2e6 }, (err, out) => {
      s.flying = false; s.at = Date.now();
      let o = null;
      try { o = JSON.parse(String(out || '').trim().split(/\r?\n/).pop()); } catch {}
      if (!o || typeof o !== 'object') o = null;
      const why = String((o && o.error) || (err && err.message) || 'no answer');
      // taken and held by the tool (it waits for him, or for its own turn): as good as sent, and never sent again
      const held = !!(o && (o.pending === true || (!o.ok && /do not (?:send|try)(?: it)? again/i.test(why))));
      const ok = held || !!(o ? o.ok : !err);
      if (ok) {
        tried.delete(k); last = { text: line, at: Date.now() }; if (own) ownSent += 1;
        J.log(held ? `notify: taken by the notifier and waiting there, not sent again: ${line.slice(0, 120)}` : `notify: on his phone: ${line.slice(0, 120)}`);
        return res(true);
      }
      if ((o && o.cap === true) || /\bdaily (?:cap|limit)\b/i.test(why)) {
        const d = new Date(); d.setHours(24, 0, 0, 0); capUntil = d.getTime();
        tried.delete(k);
        J.log(`notify: the notifier's limit for the day is reached, nothing more goes to his phone until tomorrow: ${short(line)}`);
      } else if (o && /\bin use\b/i.test(why)) {
        if (s.fails) s.nextAt = 0; else tried.delete(k);
        busyUntil = Date.now() + 5 * 60e3;
        J.log(`notify: ${String(why).slice(0, 80)}, it waits: ${short(line)}`);
      } else if (!o && err && err.killed) {
        // stopped by the time limit in the middle of sending: it may be on his phone already
        s.maybe = true;
        J.log(`notify: no answer in ${Math.round(timeoutMs / 1000)} s, so it may or may not be on his phone; not sent again by itself: ${short(line)}`);
      } else {
        if (/not allowed/i.test(why)) refusedAt = Date.now();
        s.fails += 1;
        const wait = opts.key && s.fails > 1 ? 0 : BACKOFF[s.fails - 1];
        const cause = (o ? why : `exit ${err && err.code}`).replace(/\d+/g, '#'), today = new Date().toDateString();
        if (s.fails > 1 && s.cause === cause && brokenDay !== today && !/not allowed/i.test(why) && J.announce) {
          brokenDay = today; J.announce('Notes to your phone are not going through, so for now I can only tell you things here.', 'phone', { phone: false });
        }
        s.cause = cause;
        if (wait) s.nextAt = Date.now() + wait; else s.gaveUp = true;
        J.log(`notify: not sent to his phone (${String(why).slice(0, 140)}): ${line.slice(0, 80)} (${wait ? `tried again in ${Math.round(wait / 60e3)} min at the earliest` : `given up after ${s.fails} tries`})`);      // (which note it was could not be told from the log)
      }
      res(false);
    });
  });
};
