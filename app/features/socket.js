// The socket: where a way of talking plugs into the engine (29 Dec 2026: "I want the socket to be plugged to the engine
// directly, just something easy to change"). Voice is one such way, typing on the screen another; the engine needs neither.
//   settings  features.voice = true (or nothing)   the app's own ears and voice (app/features/ears, app/features/voice), by function call as ever
//             features.voice = false               none: nothing listens or speaks, he answers in writing on the screen
//             features.voice = { run: [program, ...arguments] }   another program's, over its own stdin and stdout
//             features.<any name> = { run: [...] } one more way beside it (a chat box, a remote control)
// The setting is changed by their own hand in the settings file only (engine/settings/settingsdesk.js, HAND): it starts a program.
// A program speaks JSON, one object a line, UTF-8 (docs/socket.md has it with an example):
//   to the engine     {t:'said', text, barge?}  what they said (barge: over his voice)     {t:'typed', text}
//                     {t:'stop', what:'voice'|'answer'|'all'}   {t:'hearing', on}   {t:'speaking', on}
//   from the engine   {t:'say', text, interrupt}   {t:'hush'}   {t:'doing', state:'idle'|'thinking'}
//                     {t:'ask', at, what, text}   {t:'ask', over: at}   a question that waits for their yes, and its end
// What comes in this way can ask for anything they can ask for. It is never their yes to a held action: the engine cannot
// know whose voice another program heard (it is written unsigned, engine/guard/consent.py). That yes is a press on the card
// (screen/press.py), or said to his own ears. The program gets no key and no token of the app.
'use strict';
const { spawn } = require('child_process');
const { cleanEnv } = require('./models/claude-code/minisession');

const MOST = 4000, LINE = 64 * 1024, BACK = [1, 2, 5, 15, 60];
const run = (f) => (f && typeof f === 'object' && Array.isArray(f.run) && f.run.length && f.run.every((x) => typeof x === 'string') ? f.run : null);
// what the setting means for his own voice: 'own', 'none', or 'other' (a program's)
const voiceOf = (settings) => { const v = ((settings && settings.features) || {}).voice; return run(v) ? 'other' : v === false ? 'none' : 'own'; };

module.exports = function socket(J) {
  const voice = voiceOf(J.settings), plugs = [];
  // words from a way in that is not his own ears: taken as a tap is, so asked for by them and never a yes
  function take(text, more = {}) {
    text = String(text || '').replace(/\s+/g, ' ').trim().slice(0, MOST);
    if (!text) return false;
    J.emit('heard', text);                     // (a no takes the waiting question away: engine/guard/asks.js)
    const ask = J.pendingAsk && J.pendingAsk();
    if (ask && J.offerTests && J.offerTests.YES_ONLY.test(text)) { J.log('a yes that was not said to his own ears: the press on the card is asked for'); J.say('For that one, press Yes on the card on my screen.', { interrupt: false }); return true; }
    J.s.viaTap = Date.now();
    J.submit(text, more);
    return true;
  }
  const IN = {
    said: (m) => take(m.text, { trigger: 'socket', barge: m.barge === true }),
    typed: (m) => take(m.text, { typed: true }),
    stop: (m) => { if (m.what === 'voice') J.hush(); else J.cancelJob(m.what === 'all' ? { all: true } : { only: 'answer' }); },
    hearing: (m, p) => { if (p.voice) { J.s.earState = m.on ? 'listening' : 'standby'; J.emit('ear:state', J.s.earState); if (m.on) J.emit('addressed'); } },
    speaking: (m, p) => { p.speaking = m.on === true; },
  };
  function plug(name, cmd) {
    const p = { name, voice: name === 'voice', speaking: false, proc: null, tries: 0, over: false };
    p.send = (m) => { try { if (p.proc && p.proc.stdin.writable) p.proc.stdin.write(JSON.stringify(m) + '\n'); } catch {} };
    p.start = () => {
      if (p.over || p.proc) return;
      const at = Date.now(); let proc;
      const gone = (why) => {
        if (p.proc !== proc && proc) return;
        p.proc = null; p.speaking = false;
        if (p.voice) J.s.earState = 'standby';
        if (p.over) return;
        if (Date.now() - at > 60e3) p.tries = 0;
        const wait = BACK[Math.min(p.tries++, BACK.length - 1)];
        J.log(`socket: "${name}" ended (${why}), started again in ${wait} s`);
        const t = setTimeout(p.start, wait * 1000); if (t.unref) t.unref();
      };
      try { proc = p.proc = spawn(cmd[0], cmd.slice(1), { env: cleanEnv(process.env), windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'] }); } catch (e) { return gone(e.message); }
      let buf = '';
      proc.stdout.setEncoding('utf8');
      proc.stdout.on('data', (d) => {
        buf += d; let i;
        while ((i = buf.indexOf('\n')) >= 0) {
          const line = buf.slice(0, i); buf = buf.slice(i + 1);
          let m; try { m = JSON.parse(line); } catch { continue; }
          if (!m || !Object.prototype.hasOwnProperty.call(IN, m.t)) continue;
          try { IN[m.t](m, p); } catch (e) { J.log(`socket: "${m.t}" of "${name}" failed: ${e.message}`); }
        }
        if (buf.length > LINE) buf = '';
      });
      proc.stdin.on('error', () => {});
      proc.on('error', (e) => gone(e.message)); proc.on('exit', (code) => gone(`exit ${code}`));
      J.log(`socket: "${name}" plugged in`);
    };
    plugs.push(p);
    return p;
  }
  for (const [name, f] of Object.entries(J.settings.features || {})) if (run(f)) plug(name, run(f));
  const all = (m) => { for (const p of plugs) p.send(m); };
  J.socket = {
    voice, take,
    // his voice, where it is another program's: what app/features/voice/speech.js hands on instead of saying it
    other: plugs.find((p) => p.voice) || null,
    start: () => { if (voice !== 'own') { J.s.earState = 'standby'; J.log(`socket: his own ears and voice are not started (${voice === 'none' ? 'switched off in the settings' : 'another program speaks for him'})`); } for (const p of plugs) p.start(); },
    plugs: () => plugs.map((p) => ({ name: p.name, up: !!p.proc })),
  };
  // typed on his own screen (screen/os/web/app.js). Only the screen's window has this message
  J.onMessage('typed', (m, ws) => { if (ws && ws.role === 'stage' && typeof m.text === 'string') { J.log('typed on the screen'); J.emit('typed', m.text); take(m.text, { typed: true }); } });
  let doing = '';
  const tell = (state) => { if (state !== doing) { doing = state; all({ t: 'doing', state }); } };
  J.on('request', () => tell('thinking')); J.on('turn:end', () => tell('idle')); J.on('cancelled', () => tell('idle'));
  J.on('ask:waiting', () => { const a = J.pendingAsk && J.pendingAsk(); if (a && a.text) all({ t: 'ask', at: a.at, what: a.what, text: a.text }); });
  J.on('ask:over', (a) => all({ t: 'ask', over: (a && a.at) || 0 }));
  J.on('exit', () => { for (const p of plugs) { p.over = true; if (p.proc) { try { p.proc.kill(); } catch {} } } });
};
Object.assign(module.exports, { voiceOf });
