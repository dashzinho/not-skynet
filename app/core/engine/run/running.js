// What is running: Assistant aware of his own parts, as they start, load, wait or step aside, so he can say it like a
// person ("my voice is still loading", "I'm waiting on my mind to start", "I'm loading my French") instead of going
// quiet. Parts: mind (the harness session), hearing (wake word + speech model, GPU or CPU), voice (natural or twin),
// languages (the natural voice's other-language model), display (the pop-up window).
// Each has a state (starting | loading | ready | off | failed), since when, and a detail. Kept current from the
// parts' own events; written to state/live/running.json for status.py; one bracket line for his prompt whenever a part is
// not ready; and the stall line he says while a request waits names what it is waiting on.
// Offers J.running: { get(), set(part, state, detail), line(), waitingOn(), say() }.
'use strict';
const fs = require('fs');

const LABEL = { mind: 'my mind', hearing: 'my hearing', voice: 'my natural voice', languages: 'my other-language voice', display: 'my display' };

module.exports = function running(J) {
  const parts = {};
  const file = J.P.data('running.json');
  let writeTimer = null;
  function save() {
    clearTimeout(writeTimer);
    writeTimer = setTimeout(() => { try { fs.writeFileSync(file, JSON.stringify({ at: Date.now() / 1000, parts })); } catch {} }, 200);
  }
  // (a voice that is switched off or another program's, core/socket.js, is no part of his that could be missing)
  const his = (part) => !['hearing', 'voice', 'languages'].includes(part) || !(J.socket && ['none', 'other'].includes(J.socket.voice));
  function set(part, state, detail = '') {
    if (!his(part)) return;
    const p = parts[part];
    if (p && p.state === state && p.detail === detail) return;
    // took: how long its last load was, so that the next one can be shown as far as it is
    const took = p && p.state === 'loading' && state === 'ready' ? Date.now() - p.since : p && p.took;
    parts[part] = { state, detail, since: p && p.state === state ? p.since : Date.now(), ...(took && { took }) };
    if (!p || p.state !== state) J.log(`running: ${part} ${state}${detail ? ` (${detail})` : ''}`);
    save();
    J.emit('running', { part, state, detail });
  }
  const secs = (p) => Math.round((Date.now() - p.since) / 1000);

  // ---- the parts' own events ----
  set('mind', 'starting'); set('hearing', 'starting'); set('voice', 'starting');
  J.on('session:start', () => set('mind', 'starting'));
  J.on('session:ready', () => set('mind', 'ready'));
  J.on('session:lost', () => set('mind', 'starting', 'restarting'));
  J.on('ear:event', (m) => {
    // (only on its way up: 29 Dec 2026, another microphone was taken while he heard well, nothing was loaded anew, and he said
    // "my hearing is still loading" for ten minutes)
    if (m.e === 'mic' && !(parts.hearing && parts.hearing.state === 'ready')) set('hearing', 'loading', 'the speech model');
    if (m.e === 'model') set('hearing', parts.hearing && parts.hearing.state === 'ready' ? 'ready' : 'loading', m.device === 'gpu' ? 'big model, graphics card' : 'small model, processor');
    if (m.e === 'ready') set('hearing', 'ready', parts.hearing ? parts.hearing.detail : '');
    if (m.e === 'error') set('hearing', parts.hearing && parts.hearing.state === 'ready' ? 'ready' : 'failed', String(m.message || '').slice(0, 80));
  });
  J.on('ear:exit', () => set('hearing', 'starting', 'restarting'));
  J.on('pc:engine', (m) => {
    if (m.name === 'chatterbox-loading') set('voice', 'loading');
    else if (m.name === 'chatterbox') set('voice', 'ready', 'natural');
    else if (m.name === 'kokoro') set('voice', 'off', `the lighter twin is speaking${m.why ? `: ${m.why}` : ''}`);
    else if (m.name === 'idle') set('voice', 'off', 'idle, let go for the PC');
    else if (m.name === 'chatterbox-languages-loading') set('languages', 'loading');
    else if (m.name === 'chatterbox-languages') set('languages', m.ready ? 'ready' : 'off');
  });
  J.on('voice:ready', () => { if (J.settings.voiceEngine !== 'chatterbox') set('voice', 'ready', require('../plugs/catalogue').outside(J.settings.voiceEngine, 'voice') ? 'the voice engine you set, Kokoro behind it' : 'Kokoro'); });
  // the display has no events of its own: its connection, looked at every few seconds
  setInterval(() => {
    const up = J.hasRole && J.hasRole('popup');
    if (up && (!parts.display || parts.display.state !== 'ready')) set('display', 'ready');
    if (!up && parts.display && parts.display.state === 'ready') set('display', 'starting', 'restarting');
  }, 5000);

  // ---- what he can say about it ----
  const notReady = () => Object.entries(parts).filter(([k, p]) => p.state !== 'ready' && !(k === 'languages' && p.state === 'off'));
  function line() {
    const nr = notReady();
    if (!nr.length) return '';
    return `[Running: ${nr.map(([k, p]) => `${LABEL[k] || k} ${p.state === 'off' ? 'is off' : `is ${p.state}`}${p.detail ? ` (${p.detail})` : ''}, for ${secs(p)} s`).join('; ')}. `
      + 'If it matters to what he asked, say so in a few words like a person ("my voice is still loading, one moment"); never pretend it is ready.]';
  }
  // what a waiting request is waiting on, as a short line he can say
  function waitingOn() {
    const order = ['mind', 'voice', 'languages'];             // (not his hearing: what they asked has been heard)
    for (const k of order) {
      const p = parts[k];
      if (p && (p.state === 'starting' || p.state === 'loading')) return { part: k, secs: secs(p) };
    }
    return null;
  }
  const PHR = require('../../../features/voice/phrasing'), SAY = PHR.RUNNING_SAY;
  function say() {
    const w = waitingOn();
    if (!w || w.part === 'voice') return '';      // (the lighter one speaks meanwhile: nothing they ask waits for it, 27 Dec 2026)
    // (15 Dec 2026: picked at random with no memory, so the same line came twice running; the picker of every other
    // stock line, voice/phrasing.js: not one said in the last hour, else the one said longest ago)
    return PHR.pickFresh(SAY[w.part]);
  }
  J.on('request:compose', (req) => { const l = line(); if (l) req.prefix.push(l); });
  J.running = { get: () => JSON.parse(JSON.stringify(parts)), set, line, waitingOn, say };
};
