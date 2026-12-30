// What he says about himself at a change they would otherwise have to find out (27 Dec 2026: "by audio cues I meant him talking,
// not beeps"). Three lines, each once, never while he is muted, in quiet mode or already talking:
//   "I'm back."                 a restart is over, as soon as he hears and can answer (not after Windows starts: the greeting has that)
//   "I'll stay light ..."       a game opens while he is awake: he lets go of the graphics card sooner, and says so once per game
//   "Sorry, say that again?"    they called him and spoke, and no words came of it (ears/listener.py: "unheard"); he then listens
// Falling idle by himself he does not announce: that is up to a hundred times a week, and the screen shows it.
'use strict';
const LINES = { back: "I'm back.", game: "I'll stay light while you play. Just call me.", again: 'Sorry, say that again?' };
const BACK_MOST = 45000;         // his natural voice is waited for this long; after it the lighter one says it

module.exports = function cues(J) {
  const may = () => !J.isMuted() && !J.L.isQuiet() && !J.isSpeaking() && !(J.pendingAsk && J.pendingAsk());
  const tell = (which, opts) => { if (!may()) return false; J.log(`cue: ${LINES[which]}`); J.say(LINES[which], opts); return true; };

  if (/^(?:restart|update)/.test(J.startedAfter || '')) {
    const since = Date.now(), t = setInterval(() => {
      const voice = J.running && (J.running.get().voice || {}).state, waited = Date.now() - since;
      if (waited > 3 * 60000 || J.s.thinking || J.s.turnOpen) { clearInterval(t); return; }          // (too late to be news, or they are talking already)
      if (!J.sessionReady() || !(J.ear.ready || J.socket && J.socket.voice !== 'own') || !(voice === 'ready' || voice === 'off' || waited > BACK_MOST)) return;
      clearInterval(t); tell('back');
    }, 500);
  }

  const told = new Set();        // the games it was said for: opened again, it is no news
  let game;                      // undefined: not told yet (one that was open when he started is no news)
  J.on('pc:resources', (m) => {
    const now = m.playing || '', was = game; game = now;
    if (!now || was === undefined || was === now || told.has(now) || m.mode === 'max' || J.s.thinking || J.s.turnOpen || J.idleMode && J.idleMode.off()) return;
    if (tell('game')) told.add(now);
  });

  J.on('ear:unheard', () => tell('again', { now: true }));
};
