// Signing in to what it thinks with, from Settings: is there a login, and a word that opens the sign-in.
// The harness says both (signIn and signedIn, features/models/README.md); the login itself is between the person and its own
// program, in a window of its own: nothing of it passes through here.
//
// J.signin: state() -> { can, needs, yes } as it was last looked at (yes: true, false, or null: it cannot be told, or
// none is needed); look() asks again; open() opens the sign-in and looks until it is done. 'signin:changed' is said
// when the answer is another, for whoever shows it (engine/settings/settingsdesk.js).
//
// Why (22 Dec 2026): a login that was never made, or ran out, was mended by typing a command in a terminal, which is
// where someone who installed with a double click is lost.
'use strict';
const os = require('os');
const { spawn } = require('child_process');

const EVERY = 5e3, FOR = 10 * 60e3;

module.exports = function signin(J, o = {}) {
  const show = o.open || ((run) => spawn('cmd.exe', ['/c', `start "Sign in" cmd.exe /c "${run} || pause"`], { cwd: os.homedir(), windowsHide: true, stdio: 'ignore', windowsVerbatimArguments: true }).unref());
  let timer = null, last = null;
  const tell = (yes) => { if (yes !== last) { last = yes; J.emit('signin:changed'); } };
  const state = () => { const s = (J.harness && J.harness.signIn) || {}; return { can: !!s.run, needs: s.needs || '', yes: last }; };
  const ask = (cb) => { const h = J.harness; if (!h || typeof h.signedIn !== 'function') cb(null); else h.signedIn(cb); };
  function wait(since, h) {
    clearTimeout(timer);
    timer = setTimeout(() => ask((yes) => {
      if (J.harness !== h && yes !== true) { tell(yes); return; }
      if (yes !== true) { if (Date.now() - since < (o.for || FOR)) wait(since, h); return; }
      tell(true); J.log('signed in (Settings)');
      if (J.mindFailure && J.mindFailure.mark) J.mindFailure.mark('auth');
      // (the session was started without a login. Before their first meeting features/presence/awaken.js does this itself.)
      if (!(J.awakenWaits && J.awakenWaits()) && J.restartHarness) J.restartHarness('signed in');
    }), o.every || EVERY);
    if (timer.unref) timer.unref();
  }
  const look = () => ask(tell);
  function open() {
    const s = J.harness && J.harness.signIn;
    if (!s || !s.run) { tell(null); return; }
    ask((yes) => {
      tell(yes);
      if (yes === true) return;
      J.log(`sign-in to ${s.to}: its window is opened`);
      try { show(s.run); } catch (e) { J.log(`sign-in window: ${e.message}`); }
      wait(Date.now(), J.harness);
    });
  }
  J.on('harness:switched', look);
  J.signin = { state, look, open };
};
