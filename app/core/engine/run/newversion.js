// A new version is out: he finds that out by himself, and says so once.
// A few minutes after a start and once a day he asks the updater (engine/run/update.py check) whether the release he
// follows has moved. When it has, and he can take it, he mentions it one time for that version, at the PC only:
// "say update yourself if you want it". Updating stays the person's yes (update.py apply checks it).
// He stays quiet when there is nothing new, when the source cannot be reached, when this install has changes of its
// own (updating is then a person's job at the keyboard), and for a version he mentioned already.
// Off: "updateNotice": false in the settings.
//
// Why (20 Dec 2026): he could update himself when asked, but nobody knew when there was something to ask for.
'use strict';
const fs = require('fs'), path = require('path');
const { execFile } = require('child_process');
const { every } = require('./clock');

const AFTER = 6 * 60, EVERY = 24 * 3600;

module.exports = function newversion(J) {
  const FILE = path.join(J.P.STATE, 'newversion.json');
  const read = () => { try { return JSON.parse(fs.readFileSync(FILE, 'utf8')) || {}; } catch { return {}; } };
  let known = '';       // what the last look found, for Settings: 'ready' a new version can be taken, 'none' there is none, '' not known
  // what the updater's check said -> the sentence he says, or '' when there is nothing to say
  function take(r) {
    if (J.settings && J.settings.updateNotice === false) return '';
    if (!r || !r.ok || !(r.new > 0) || !r.can_apply) return '';
    const v = String(r.version || '').trim(), key = v || `+${r.new}`;
    if (read().mentioned === key) return '';
    try { fs.mkdirSync(path.dirname(FILE), { recursive: true }); fs.writeFileSync(FILE, JSON.stringify({ mentioned: key, at: Date.now() }) + '\n'); } catch {}
    const line = `There is a new version of me${v ? `, ${v}` : ''}. Say "update yourself" whenever you want it.`;
    J.log(`update: a new version is out (${key}): mentioned once`);
    if (J.announce) J.announce(line, 'update', { phone: false });
    return line;
  }
  function check() {
    if (J.settings && J.settings.updateNotice === false) return;
    execFile(J.P.PY, [path.join(J.P.RUNS, 'update.py'), 'check'], { windowsHide: true, timeout: 240000, env: { ...process.env, ...(J.P.env ? J.P.env() : {}) } }, (err, out) => {
      let r = null; try { r = JSON.parse(String(out || '').trim().split('\n').pop()); } catch {}
      if (!r) { J.log('update: the daily look for a new version gave no answer'); return; }
      known = !r.ok ? '' : r.new > 0 ? (r.can_apply ? 'ready' : '') : 'none';
      take(r);
    });
  }
  J.newversion = { take, check, state: () => known };
  every(J, 'new version', EVERY, check, AFTER);
};
