// The health check, for the app itself: J.doctor.run(cb) runs engine/run/doctor.py (the one list of what is wrong and what
// to do about it: the installer and his own voice read the same) and gives cb { ok, rows, say }.
// One run at a time; a run that fails says so as a row, never as silence. (19 Dec 2026)
// (25 Dec 2026: the old settings window asked for it with a message and drew the list. It went with that window;
// the check runs by itself after a start and once a day, engine/run/cure.js, and for Settings, where This PC shows what it
// found: engine/settings/settingsdesk.js.)
'use strict';
const path = require('path');
const { execFile } = require('child_process');

module.exports = function doctorpanel(J) {
  let busy = false;
  const failed = (why) => ({ ok: false, say: 'The health check could not be run.',
    rows: [{ part: 'product', what: 'the health check itself', ok: false, why: String(why).slice(0, 200), fix: 'run install.cmd in the product folder again: it adds only what is missing' }] });
  function run(cb) {
    if (busy) return;
    busy = true;
    execFile(J.P.PY, [path.join(J.P.ROOT, 'app', 'core', 'engine', 'run', 'doctor.py'), '--json'], { timeout: 120000, windowsHide: true, maxBuffer: 4 * 1024 * 1024 }, (err, out) => {
      busy = false;
      let got = null;
      try { got = JSON.parse(String(out || '').trim().split('\n').pop()); } catch {}
      // (it ends with 1 when it found a problem: that is an answer, not a failure)
      cb(got && Array.isArray(got.rows) ? { ok: !!got.ok, rows: got.rows, say: String(got.say || '') } : failed(err ? err.code || err.message : 'it printed nothing'));
    });
  }
  J.doctor = { run };
};
