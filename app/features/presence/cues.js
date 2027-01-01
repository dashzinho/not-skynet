// What he says about himself at a change they would otherwise have to find out (27 Dec 2026: "by audio cues I meant him talking,
// not beeps"). Four lines, each once, never while he is muted, in quiet mode or already talking:
//   "I'm back."                 a restart is over, as soon as he hears and can answer (not after Windows starts: the greeting has that)
//   "I'll stay light ..."       a game opens while he is awake: he lets go of the graphics card sooner, and says so once per game
//   "I'm fully awake."          called after a rest while his own voice was still loading: said in it, once it is there
//   "Sorry, say that again?"    they called him and spoke, and no words came of it (ears/listener.py: "unheard"); he then listens
// Falling idle by himself he does not announce: that is up to a hundred times a week, and the screen shows it.
'use strict';
const LINES = { back: "I'm back.", game: "I'll stay light while you play. Just call me.", again: 'Sorry, say that again?' };
const RESTED = 20 * 60000, LOADS = 5 * 60000, LATE = 90000, SOON = 6000;      // (a load of a few seconds nobody noticed)
const BACK_MOST = 45000;         // his natural voice is waited for this long; after it the lighter one says it

module.exports = function cues(J) {
  const may = () => !J.isMuted() && !J.L.isQuiet() && !J.isSpeaking() && !(J.pendingAsk && J.pendingAsk());
  const tell = (which, opts) => { const line = LINES[which] || which; if (!may()) return false; J.log(`cue: ${line}`); J.say(line, opts); return true; };

  if (/^(?:restart|update)/.test(J.startedAfter || '')) {
    const since = Date.now(), t = setInterval(() => {
      const voice = J.running && (J.running.get().voice || {}).state, waited = Date.now() - since;
      if (waited > 3 * 60000 || J.s.thinking || J.s.turnOpen) { clearInterval(t); return; }          // (too late to be news, or they are talking already)
      if (!J.sessionReady() || !(J.ear.ready || J.socket && J.socket.voice !== 'own') || !(voice === 'ready' || voice === 'off' || waited > BACK_MOST)) return;
      clearInterval(t); tell(voice === 'ready' ? `I'm back. ${awake()}` : 'back');
    }, 500);
  }

  const told = new Set();        // the games it was said for: opened again, it is no news
  let game;                      // undefined: not told yet (one that was open when he started is no news)
  J.on('pc:resources', (m) => {
    const now = m.playing || '', was = game; game = now;
    if (!now || was === undefined || was === now || told.has(now) || m.mode === 'max' || J.s.thinking || J.s.turnOpen || J.idleMode && J.idleMode.off()) return;
    if (tell('game')) told.add(now);
  });

  // They could not tell when he was all there. Said once at a real waking: in a game he rests after a minute, and thirty of
  // these a day would be the opposite of a butler. Ready before they called: his hello has it (awakeLine, catchup.js).
  let talked = J.startedAfter ? Date.now() : 0, waking = 0, there = 0, askedAt = 0;
  const voice = () => (J.running && J.running.get().voice || {}).state, awake = () => `I'm fully awake${J.P && J.P.title && J.P.title() ? `, ${J.P.title()}` : ''}.`;
  J.awakeLine = () => (voice() === 'ready' && J.ear.ready && !J.ear.rest && (!J.sessionReady || J.sessionReady()) ? awake() : '');
  const called = () => {
    const now = Date.now(), rested = now - talked > RESTED || !!(J.idleMode && J.idleMode.told()); talked = now; askedAt = 0;
    if (rested && !waking) setTimeout(() => { if (voice() === 'loading' && !(J.idleMode && J.idleMode.told())) { waking = now; there = 0; } }, 1500);
  };
  J.on('addressed', called); J.on('heard', called); J.on('asked', () => { askedAt = Date.now(); });
  setInterval(() => {
    if (!waking) return;
    const now = Date.now(), v = voice();
    if (v === 'ready' && !there) { there = now; if (now - waking < SOON) waking = 0; }
    if (there ? v !== 'ready' || now - there > LATE : v !== 'loading' || now - waking > LOADS) waking = 0;
    // (in a pause of the talk: not on the heels of his own words, whose question opens the listening a second later, nor into their answer)
    if (!waking || !there || J.s.thinking || J.s.turnOpen || J.s.earState !== 'standby' || J.speechEndedAt && now - J.speechEndedAt() < 3000 || now - askedAt < 20000) return;
    if (tell(awake())) waking = 0;
  }, 500);

  J.on('ear:unheard', () => tell('again', { now: true }));
};
