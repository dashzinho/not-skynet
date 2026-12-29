// Self-healing: each part is checked every 10 s and only the one that stopped answering is restarted (lib/heal.js
// logs every repair to data/heal.jsonl). The harness checks its own parts (J.harness.watch), the display the pop-up
// window, the desktop module the orb; here: the listener and the voice.
'use strict';
const { Healer } = require('./heal');
const { unheard } = require('../../mind/replies');

module.exports = function health(J) {
  J.healer = new Healer({ file: J.P.data('heal.jsonl'), log: J.log, say: (t) => !unheard(J) && J.say(t, { interrupt: false, pace: 0.95 }) });
  // What is wrong right now, where the health check reads it (engine/run/doctor.py, 19 Dec 2026): the problems he may
  // mention (features/presence/presence.js) and the parts not ready yet, written when they change and once a minute, so that
  // a file not touched for a while means he is not running.
  const fs = require('fs');
  let told = '', toldAt = 0;
  const problems = () => {
    let p = []; try { p = J.nudger && J.nudger.h && J.nudger.h.checks ? J.nudger.h.checks() : []; } catch {}
    let parts = {}; try { parts = J.running ? J.running.get() : {}; } catch {}
    const body = JSON.stringify({ problems: p.map((x) => String(x).slice(0, 200)), parts });
    if (body === told && Date.now() - toldAt < 60000) return;
    told = body; toldAt = Date.now();
    try { fs.writeFileSync(J.P.data('problems.json'), JSON.stringify({ at: Date.now() / 1000, ...JSON.parse(body) })); } catch {}
  };
  // Once a day: is there still a login to think with? One that ran out is said now, not at their next request.
  let loginAt = 0;
  function login(now) {
    if (now - loginAt < 24 * 3600e3 || (J.awakenWaits && J.awakenWaits()) || !J.harness || typeof J.harness.signedIn !== 'function') return;
    loginAt = now;
    J.harness.signedIn((yes) => { if (yes === false && J.mindFailed) J.mindFailed('auth', false, 'looked at once a day'); });
  }
  setInterval(() => {
    const now = Date.now();
    if (!J.shuttingDown) problems();
    if (now - J.bootAt < 60000 || J.shuttingDown) return;           // give everything a minute to start
    login(now);
    // hearing: the listener reports the microphone level several times a second; silence means it hung
    // (a long request is transcribed in one go, with no level updates meanwhile: give that more time)
    const E = J.ear;
    if (E.proc && !process.env.NOTSKYNET_HUD_NO_EAR && now - E.lastMsg > (J.s.earState === 'transcribing' ? 150000 : 30000)) {
      J.healer.incident('hearing', `the listener stopped answering for ${Math.round((now - E.lastMsg) / 1000)} s`, 'restarted it');
      E.healing = true; E.lastMsg = now;
      try { E.proc.kill(); } catch {}
    }
    // voice: pinged every 10 s, it answers at once even mid-sentence
    const T = J.tts;
    if (T.proc && now - T.lastPong > 30000) {
      J.healer.incident('voice', 'the voice engine stopped answering', 'restarted it');
      T.healing = true; T.lastPong = now;
      try { T.proc.kill(); } catch {}
    }
  }, 10000);
};
