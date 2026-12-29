// What happens on the PC, noticed without being asked (features/presence/sentinel.py runs beside the app and prints a line per
// thing): a download or a long job finished, a program crashed, the disk, the battery, memory. Said through the same
// way as a watch that came true (features/presence/watch.js: aloud when he can be spoken to, shown when muted, on his phone
// when he is away, and to the mind with his next request).
// (1 Dec 2026: "he only notices what he is told to check.")
'use strict';
const path = require('path');
const { spawn } = require('child_process');

module.exports = function sentinel(J) {
  let proc = null, deaths = 0, up = false, due = null;      // up: the app has started it once; due: a start that is waiting
  const later = (ms) => { due = setTimeout(() => { due = null; start(); }, ms); };
  const told = new Map();                                    // key -> when: nothing is said twice
  function start() {
    up = true;
    if (proc || J.settings.notice === false || process.env.NOTSKYNET_HUD_NO_TERM) return;
    proc = spawn(J.P.PY, ['-u', path.join(J.P.PRESENCE, 'sentinel.py')], { windowsHide: true, env: { ...process.env, ...(J.P.env ? J.P.env() : {}) } });
    let buf = '';
    proc.on('error', (e) => J.log(`sentinel: could not start (${String(e.message).slice(0, 120)})`));
    proc.stdout.on('data', (d) => {
      buf += String(d);
      let i;
      while ((i = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, i).trim(); buf = buf.slice(i + 1);
        let o = null;
        try { o = JSON.parse(line); } catch { continue; }
        if (o.error) { J.log(`sentinel: ${o.error}`); continue; }
        if (!o.say || told.has(o.key)) continue;
        told.set(o.key, Date.now());
        if (told.size > 300) for (const k of [...told.keys()].slice(0, 100)) told.delete(k);
        J.log(`noticed (${o.kind}): ${o.say}`);
        // a finished download is a word at the PC at most, never a phone push; "downloadNotices": false silences it
        if (o.kind === 'downloads' && J.settings.downloadNotices === false) continue;
        if (J.announce) J.announce(o.say, o.kind, { phone: o.kind !== 'downloads' });
      }
    });
    proc.stderr.on('data', (d) => { const s = String(d).trim(); if (s) J.log(`sentinel stderr ${s.slice(0, 200)}`); });
    proc.on('exit', (code) => {
      proc = null;
      if (J.s.quitting) return;
      deaths += 1;
      J.log(`sentinel stopped (${code})${deaths <= 5 ? ', starting it again in a minute' : ', left off'}`);
      if (deaths <= 5) later(60e3);
    });
  }
  J.on('boot', () => later(20e3));
  // (26 Dec 2026: the light in Settings was switched on and nothing watched until the next start of the app: the setting was read once)
  J.onSave(() => { if (up && !proc && !due && deaths <= 5 && J.settings.notice !== false) start(); });
  J.on('quit', () => { try { if (proc) proc.kill(); } catch {} });
  J.sentinel = { running: () => !!proc };
};
