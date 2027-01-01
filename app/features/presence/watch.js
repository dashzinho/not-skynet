// "Tell me when...": watches (features/presence/watch.py). The app repeats each watch's cheap check (a file, a program, a window
// title, the output of a command) and says so, once, when it comes true: no model, nothing while nothing happens.
// (1 Dec 2026: "I want to go beyond clicks": he should not have to keep looking at a download, a build or a price.)
// Said at once when it can be (not muted, not quiet mode, not while he is talking or being answered, and at night
// only if he was talking to Assistant in the last half hour); otherwise kept and said as soon as it can be. It is never put
// beside a request of his (26 Dec 2026): what only ran out or was dropped waits in the queue for a pause (mind/tray.js).
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');
const { unheard } = require('../../core/mind/replies');
const { every } = require('../../core/engine/run/clock');

module.exports = function watch(J) {
  const FILE = J.P.data('watches.json');
  const TOOL = path.join(J.P.PRESENCE, 'watch.py');
  const pending = [];                                        // came true, not yet said
  const tell = [];                                           // not reached him yet, whichever way it is said
  let running = false;
  // what came true and has not reached him yet is kept on disk: the watch itself is gone once it fires, so a restart
  // in between would lose it for good (review, 1 Dec 2026)
  const KEPT = J.P.data('watch-untold.json');
  const since = new Map();                                   // when each pending line came true
  const pcOnly = new Set();                                  // lines that are never worth a phone push (a finished download)
  const shown = new Set();                                   // on the screen already, while he is muted
  const kindOf = new Map();                                  // line -> what it tells of, when only its latest state counts ('seen:', a watch's event: each one counts)
  // shown on a page with others and not said (a pile, below): line -> when it came true. Theirs to ask for, for a day
  const paged = new Map();
  const keep = () => { try { fs.writeFileSync(KEPT, JSON.stringify({ pending, tell, at: Object.fromEntries(since), kinds: Object.fromEntries(kindOf), pc: pending.filter((l) => pcOnly.has(l)), paged: Object.fromEntries(paged) })); } catch {} };
  try { const k = JSON.parse(fs.readFileSync(KEPT, 'utf8')); for (const l of k.pc || []) pcOnly.add(String(l)); for (const l of k.pending || []) pending.push(String(l)); for (const l of k.tell || []) tell.push(String(l)); for (const l of pending) { since.set(l, Number((k.at || {})[l]) || Date.now()); if ((k.kinds || {})[l]) kindOf.set(l, String(k.kinds[l])); } for (const [l, at] of Object.entries(k.paged || {})) paged.set(l, Number(at) || Date.now()); } catch {}
  // (26 Dec 2026: three notes that memory was full, from three hours of a muted afternoon, were all kept to be said in
  // a row. Of what tells how something stands now, the newest takes the place of the one before it; and what waited
  // is said with its time.)
  const OLD = 10 * 60e3;
  // (a repeating watch on a command reads one state again and again, a score or a price: the same goes for it. Any other
  // repeating watch tells of events, a file and then another file, and keeps each)
  function arrive(line, kind) {
    for (const p of kind ? pending.slice() : []) {
      if (p === line || kindOf.get(p) !== kind) continue;
      if (firedAt.has(p) && !flying.has(p)) firedAt.set(line, firedAt.get(p));      // (its minute of waiting goes on, or one that changes every half a minute never reached the phone)
      firedAt.delete(p); gone(p); const i = tell.indexOf(p); if (i >= 0) tell.splice(i, 1);
      J.log(`watch: replaced by a newer one: ${p}`);
    }
    if (!pending.includes(line)) pending.push(line);
    if (!tell.includes(line)) tell.push(line);
    paged.delete(line);
    if (kind) kindOf.set(line, kind);
    since.set(line, Date.now());
  }
  function gone(line) { const i = pending.indexOf(line); if (i >= 0) pending.splice(i, 1); shown.delete(line); kindOf.delete(line); since.delete(line); paged.delete(line); }
  const dated = (line) => {
    const at = since.get(line) || paged.get(line); if (!at || Date.now() - at < OLD) return line;
    const d = new Date(at), day = d.toDateString() === new Date().toDateString() ? '' : ` on ${d.toLocaleDateString('en-GB', { weekday: 'long' })}`;
    return `At ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}${day}: ${line}`;
  };
  let keptSig = JSON.stringify({ pending, tell });
  setInterval(() => { const s = JSON.stringify({ pending, tell }); if (s !== keptSig) { keptSig = s; keep(); } }, 3000);
  const any = () => { try { return fs.statSync(FILE).size > 4; } catch { return false; } };
  // (15 Dec 2026: and not into an empty room. It was said whether he was there or not, and taken out of what the
  // mind tells with his next request because it "had been said". The one rule for that: mind/replies.js, unheard.
  // Away, it stays kept: on his phone after a minute, as before, or said when he is back.)
  const free = () => { const why = unheard(J, { late: true }); return (!why || why === 'muted') && !J.isSpeaking() && !J.s.thinking && !J.s.turnOpen
    && J.s.earState === 'standby' && !(J.dictation && J.dictation.on()); };
  const canSay = () => free() && !J.isMuted();
  // came true and still unsaid after a minute, with him away from the PC: his phone (at the PC it is on the screen, below)
  const firedAt = new Map(), phoned = new Set(), flying = new Set();       // flying: on its way to the phone now, so not said as well
  function toPhone() {
    if (!J.notifyPhone || !J.phoneAvailable || !J.phoneAvailable()) return;
    const away = !!(J.present && !J.present());
    for (const line of pending.slice()) {
      if (pcOnly.has(line)) continue;
      if (!firedAt.has(line)) firedAt.set(line, Date.now());
      if (!away || phoned.has(line) || Date.now() - firedAt.get(line) < 60e3) continue;
      phoned.add(line); flying.add(line);
      J.notifyPhone(line, { again: true }).catch(() => false).then((ok) => {       // (a watch that fires again is news again)
        flying.delete(line);                                   // (not gone through: it is still pending, and said when he is back)
        setTimeout(() => phoned.delete(line), ok ? 0 : 10 * 60e3);
        if (!ok) return;
        gone(line);
        const i = tell.indexOf(line); if (i >= 0) tell.splice(i, 1);
        firedAt.delete(line);
      });
    }
  }
  const show = (line) => { shown.add(line); J.emit('reply:final'); J.emit('reply', { text: line, final: true, aside: true }); };
  // Results of watches that piled up while nothing could be said (six scores in a row, once): the newest two are said, all
  // of them are on the screen. Only what a watch saw: a reminder, or a line that asks something, is always said.
  const PILE = 3;
  function pile() {
    const l = pending.filter((x) => /^(?:watch|seen):/.test(kindOf.get(x) || '') && !x.includes('?') && !flying.has(x));
    if (l.length <= PILE || !J.showNow || !J.screenSeen || !J.screenSeen()) return;
    const esc = (s) => s.replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c])), all = l.map(dated);
    if (J.say(`${all.slice(-2).map((x) => (/[.!]$/.test(x) ? x : `${x}.`)).join(' ')} And ${l.length - 2} more, on your screen.`, { interrupt: false }) === false) return;
    // (the mark: a watch's line may hold what others wrote)
    J.showNow('watch-results.html', `<!--assistant-inert--><h1 data-view="small">What I was watching</h1>\n<ul>${all.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>\n`);
    l.forEach((x, i) => {
      const at = since.get(x) || Date.now(); gone(x); firedAt.delete(x);
      if (i < l.length - 2) paged.set(x, at); else tell.splice(tell.indexOf(x), 1);
    });
    J.log(`watch: ${l.length} results at once: two said, all on the screen`);
  }
  function flush() {
    toPhone();
    // muted: he does not speak, so it is put on screen as a line of his (the caption), and is said once he may speak
    // (1 Dec 2026: the first live watch came true into silence, he was muted)
    for (const line of pending) {
      if (!(free() && J.isMuted()) || shown.has(line) || flying.has(line)) continue;
      show(line);
      J.log(`watch: shown, not said (muted): ${line}`);
    }
    if (canSay()) pile();
    while (canSay()) {
      const line = pending.find((l) => !flying.has(l));
      if (line === undefined) break;
      if (J.say(dated(line), { interrupt: false }) === false) break;
      gone(line);
      const i = tell.indexOf(line); if (i >= 0) tell.splice(i, 1);          // said aloud: the mind need not repeat it
      J.log(`watch: said: ${line}`);
    }
  }
  function tick() {
    flush();
    if (running || !any()) return;
    running = true;
    execFile(J.P.PY, [TOOL, 'tick'], { timeout: 120000, windowsHide: true, maxBuffer: 2e6 }, (err, out) => {
      running = false;
      if (err) { J.log(`watch: check failed: ${String(err.message).slice(0, 160)}`); return; }
      for (const ln of String(out || '').split(/\r?\n/)) {
        let o = null;
        try { o = JSON.parse(ln); } catch { continue; }
        if (o.say) {
          J.log(`watch: came true: ${o.name} (${o.kind})`);
          arrive(o.say, o.repeat && o.kind === 'command' ? `watch:${o.name}` : `seen:${o.say}`);
          if (J.fx) J.fx('heard');
        } else if (o.expired) {
          J.log(`watch: ran out without happening: ${o.expired}`);
          tell.push(`I stopped watching for ${o.expired}: it did not happen in the time set.`);
        } else if (o.refused) {
          // (14 Dec 2026: its command is read by the safety guard each time it is due, features/presence/watch.py allowed)
          J.log(`watch: its command is not one that only reads, dropped: ${o.refused} (${o.why})`);
          if (J.healer) J.healer.incident('watch', `the command of the watch on ${o.refused} ${o.why}`, 'dropped');
          tell.push(`I stopped watching ${o.refused}: its command ${o.why}, and a watch may only read.`);
        } else if (o.broken) {
          J.log(`watch: could not be checked, dropped: ${o.broken} (${o.why})`);
          if (J.healer) J.healer.incident('watch', `the watch on ${o.broken} could not be checked (${o.why})`, 'dropped');
          tell.push(`I had to stop watching ${o.broken}: its check kept failing.`);
        }
      }
      flush();
    });
  }
  every(J, 'watch', 10, tick);
  // for the queue: what is not going to be said from here
  // (all: they asked what there is, so also what was only shown; that does not come up by itself again)
  const left = (all) => {
    for (const [l, at] of paged) if (Date.now() - at > 24 * 3600e3) { paged.delete(l); const i = tell.indexOf(l); if (i >= 0) tell.splice(i, 1); }
    return tell.filter((l) => !pending.includes(l) && (all || !paged.has(l)));
  };
  // (all: they asked what there is, so also what waits here to be said, muted or in the middle of something)
  const take = (all, shown = all) => {
    const l = all ? [...new Set([...left(shown), ...pending])] : left(), out = l.map(dated);
    for (const x of l) { const i = tell.indexOf(x); if (i >= 0) tell.splice(i, 1); gone(x); }
    return out;
  };
  J.watch = { tick, take, left, pending: () => pending.slice() };
  // anything else noticed for him (features/presence/sentinel.js) reaches him the same way
  // said or shown at the PC only, unless opts.phone is true: what he asked for, or a question that waits for him (Dec 2026: a
  // note per finished download, a full disk or a crash in his own chat while he was away was of no use to him)
  // (features/presence/sentinel.py: how the PC stands, whichever program it names, and each drive by itself. A download is
  // an event: none takes another's place)
  const stateOf = (why, line) => (why === 'memory' || why === 'battery' ? why : why === 'disk' ? line.replace(/\d+/g, '#') : '');
  J.announce = (line, why, opts = {}) => { const t = String(line || '').trim(); if (!t || pending.includes(t)) return;
    if (opts.phone !== true) { pcOnly.add(t); if (pcOnly.size > 200) pcOnly.delete(pcOnly.values().next().value); }
    else pcOnly.delete(t);
    if (opts.show) show(t);                                   // (his own reminder, not said: on the screen now, whatever he is doing)
    arrive(t, stateOf(why, t)); if (J.fx) J.fx('heard'); flush(); };
};
