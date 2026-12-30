// Housekeeping: the weekly cleanup, and labelling voice clips from what happened next (for the replay tests).
'use strict';
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

module.exports = function housekeeping(J) {
  // heavy work waits while the PC is busy (a game, a big build): checked again in half an hour
  function busy() {
    try { const s = JSON.parse(fs.readFileSync(J.P.data('resources.json'), 'utf8')); return Date.now() / 1000 - s.at < 30 && (s.cpu_heavy || s.game); } catch { return false; }
  }
  function weekly() {
    let last = 0; try { last = parseFloat(fs.readFileSync(J.P.data('cleanup.last'), 'utf8')) * 1000; } catch {}
    if (Date.now() - last < 7 * 86400000) return;
    if (busy()) { J.log('weekly cleanup: the PC is busy, in 30 min'); setTimeout(weekly, 30 * 60000); return; }
    try { spawn(J.P.PYW, [path.join(J.P.RUNS, 'cleanup.py')], { detached: true, stdio: 'ignore', windowsHide: true }).unref(); } catch {}
  }
  J.on('boot', weekly);

  // a clip rejected as "not him" that he repeats within 40 s, and that is then accepted, was him
  let lastReject = null;
  const words = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9'\s]/g, ' ').split(/\s+/).filter(Boolean);
  J.on('ear:clip', (m) => {
    if (m.kind === 'rejected') lastReject = { id: m.id, text: m.text || '', at: Date.now() };
    if (m.kind === 'ok' && lastReject && Date.now() - lastReject.at < 40000) {
      const a = new Set(words(lastReject.text)), b = words(m.text);
      if (b.length && b.filter((w) => a.has(w)).length / Math.max(a.size, b.length) >= 0.4) {
        try { fs.writeFileSync(J.P.data('clips', lastReject.id + '.label.json'), JSON.stringify({ speaker: 'accept', text: m.text, why: 'he repeated it and it was accepted' })); } catch {}
        J.log(`clip ${lastReject.id}: labelled as him (he repeated it)`);
      }
      lastReject = null;
    }
  });
};
