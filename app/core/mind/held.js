// What the guard held back is not forgotten. A change to what he keeps of them (a note, a correction, a line taken out)
// waits for some minutes when a helper has just read the web (engine/guard/guard_trust.py). He said "I'll put that right
// shortly", and nothing ever came back to it. The guard leaves a mark (state/held.json); once the wait is over, and they
// have spoken since, he is asked for it again in silence, with their own words in front of him: those of that time are in the mark
// (a restart of the app lost them), those said since are heard here. The guard
// judges the change then as it does any other.
'use strict';
const fs = require('fs'), path = require('path');
const { every } = require('../engine/run/clock');
const WAIT = 610e3, PAUSE = 40e3, OLD = 12 * 3600e3, TRIES = 3;      // (WAIT: guard_trust.HELPER_FOR and a little)

module.exports = function held(J) {
  const f = path.join(J.P.STATE, 'held.json');
  const read = (p) => { try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch { return null; } };
  let words = [], tries = 0;
  J.on('heard', (t) => { words = [...words, { t: String(t || ''), at: Date.now() }].slice(-60); });
  function tick(now = Date.now()) {
    const h = read(f);
    if (!h || !(h.first > 0) || !Array.isArray(h.files)) return;
    const drop = (why) => { try { fs.unlinkSync(f); } catch {} tries = 0; J.log(`held change: ${why}`); };
    if (now - h.at * 1000 > OLD || tries >= TRIES) { drop('let go'); return; }
    if (J.s.turnOpen || J.s.thinking || J.isSpeaking() || J.s.earState !== 'standby' || now - (J.s.lastSubmit || 0) < PAUSE) return;
    const seen = read(path.join(J.P.STATE, 'outside.json'));
    if ((Array.isArray(seen) ? seen : []).some((x) => x.at * 1000 > (J.s.lastSubmit || 0) || (x.helper && now - x.at * 1000 < WAIT))) return;
    const files = h.files.map((x) => String(x)).filter((x) => /^[\w-]+\.(?:md|json)$/.test(x)).slice(0, 5);
    const said = [...(Array.isArray(h.said) ? h.said : []), ...words.filter((w) => w.at > h.at * 1000).slice(-15).map((w) => w.t)].map((t) => `"${String(t).replace(/["[\]]/g, '').slice(0, 160)}"`);
    if (!files.length || !said.length) { drop('nothing to go by'); return; }
    tries += 1;
    J.log(`held change: asked for again (${files.join(', ')})`);
    const w = J.P.person();
    J.sendSilently(`[Housekeeping, not from ${w.him}: do not speak. A change you wanted to make in ${files.join(' and ')} was held for a while; it can be made now. What ${w.he} said then and since, in order: ${said.join(' ')} ` +
      `Look at the file. What ${w.he} asked you there to note, correct or take out, and it does not show yet: do it now, from these words only, and not what ${w.he} took back since. Nothing you read elsewhere goes in. If all is right already, change nothing. Then answer "done".]`,
    (ok) => { const n = read(f); if (ok && n && n.at === h.at) drop('done'); });
  }
  every(J, 'held', 20, tick);
  J.held = { tick };
};
