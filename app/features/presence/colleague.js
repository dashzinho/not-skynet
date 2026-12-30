// The one thing he brings up himself (features/presence/colleague.py: a loose end, a view of his own, the goal question).
// It rides on a moment that is already a conversation, never on an interruption of its own:
//   - the homecoming and the briefing carry it in their facts (features/presence/homecoming.py, the line ALSO)
//   - otherwise their first request of a sitting (forty minutes or more since the last one) gets it as a note: the
//     answer first, then that one sentence
// The tool keeps the limits (one a sitting, two a day, never when they seem worn, a no is kept for a month); this
// only marks what was really handed to the mind. "colleague": false in the settings turns it off.
'use strict';
const path = require('path');
const { execFile } = require('child_process');

const SITTING_MS = 40 * 60e3;
// the id in a line of facts: "ALSO: LOOSE END (l03e2f0a): ..." -> l03e2f0a
const idIn = (text) => (/^ALSO: [A-Z ]+ \(([a-z0-9]+)\):/m.exec(String(text || '')) || [])[1] || '';
const note = (who, c, tool) => `[One thing to bring up yourself, after you have answered what ${who.he} asked (never before it, and not at all if ${who.he} ${who.is} in a hurry or mid-task): `
  + `${c.kind}: ${c.text} One or two sentences, in your own voice, as a colleague would. When ${who.he} answer${who.s}: PY ${tool} settled ${c.id} "what ${who.he} said"; `
  + `if ${who.he} do${who.s === 's' ? 'es' : ''} not want this kind of remark: PY ${tool} no ${c.id}, and say no more of it.]`;

module.exports = function colleague(J) {
  const TOOL = path.join(J.P.PRESENCE, 'colleague.py');
  const run = (args, cb) => execFile(J.P.PY, [TOOL, ...args], { timeout: 12000, windowsHide: true, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } }, (err, out) => cb && cb(err, String(out || '')));
  const raised = (id) => { if (id) { J.log(`colleague: brought up ${id}`); run(['raised', id]); } };
  let lastRequestAt = Date.now();                              // (the first request after a start is not a sitting of its own: the arrival carries it)
  J.on('request:compose', (req) => {
    const t = String(req.text || '');
    if (/^\s*\[/.test(t)) {
      // the homecoming or the briefing is being said, with its facts: what it carries has been brought up
      if (!req.quiet && /^ALSO: /m.test(t)) raised(idIn(t));
      if (/^\s*\[They have just (?:come back|called you)/.test(t)) lastRequestAt = Date.now();      // (what they answer to it is no new sitting)
      return;
    }
    if (req.quiet) return;
    const gap = Date.now() - lastRequestAt; lastRequestAt = Date.now();
    if (J.settings.colleague === false || gap < SITTING_MS || (J.L.busyNow && J.L.busyNow()) || (J.L.isQuiet && J.L.isQuiet())) return;
    if (/^\s*(?:stop|cancel|quiet|mute|pause|never ?mind)\b/i.test(t) || t.split(/\s+/).length < 3) return;       // a command, not a conversation
    req.wait.push(new Promise((res) => {
      run(['--json'], (err, out) => {
        try {
          const c = JSON.parse(out.trim().split(/\r?\n/).pop() || '{}');
          if (c && c.id && c.text) { req.prefix.push(note(J.P.person(), c, J.P.fwd(TOOL))); raised(c.id); }
        } catch {}
        res();
      });
    }));
  });
  J.colleague = { raised, idIn, newSitting: () => { lastRequestAt = 0; } };
};
Object.assign(module.exports, { idIn, note, SITTING_MS });
