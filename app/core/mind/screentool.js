// The screen tool kept running (app/features/abilities/pc/screend.py): asked over a pipe where a new Python was started for every
// list and every batch of steps. (16 Dec 2026; the design: a part that stays up, asked over a
// pipe. Measured here: a tenth of a second and more for each call, and a request makes two or three.)
//
// What stays as it was: the pilot hands the guard the same command line, and only what the guard let through is sent
// here; one call at a time; a call that takes too long is ended by ending the process, and what it had printed by
// then is its answer (code -1), as a tool that was stopped. What is new to say:
//   - null is the answer when nothing was done (it could not be started, or it ended before it began the call): the
//     caller starts the tool the old way. Once a call was begun it is never done a second time.
//   - the process ending by itself with nothing wrong in the middle of a call is that call's end (a press the app did
//     not answer ends the tool so: elements.py _late).
'use strict';
const { spawn: realSpawn } = require('child_process');

module.exports = function screenTool(h) {
  // h: { py, script, env(), log(msg), spawn? }
  let child = null, buf = '', ready = false, seq = 0, cur = null, chain = Promise.resolve(), waiters = [], off = false;
  const spawn = h.spawn || realSpawn;
  function gone(code) {
    child = null; ready = false; buf = '';
    for (const w of waiters.splice(0)) w(false);
    const c = cur; cur = null;
    if (!c) return;
    clearTimeout(c.timer);
    // not begun: nothing was done. Begun: what it printed is its answer; stopped by us or broken is -1.
    c.done(!c.begun ? (c.stale ? 'stale' : null) : { code: code === 0 && !c.killed ? 0 : -1, out: c.lines.length ? `${c.lines.join('\n')}\n` : '' });
  }
  function take(line) {
    let m = null; try { m = JSON.parse(line); } catch { return; }
    if (m.ready) { ready = true; for (const w of waiters.splice(0)) w(true); return; }
    const c = cur;
    if (!c || m.id !== c.id) return;
    if (m.go) c.begun = true;
    else if (m.line !== undefined) c.lines.push(String(m.line));
    else if (m.stale) c.stale = true;                     // (it ends itself now; the caller starts a new one and asks again)
    else if (m.code !== undefined) { cur = null; clearTimeout(c.timer); c.done({ code: m.code, out: c.lines.length ? `${c.lines.join('\n')}\n` : '' }); }
  }
  function up() {
    if (child) return true;
    try {
      const p = spawn(h.py, [h.script], { env: h.env(), windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'] });
      if (!p || !p.stdout || !p.stdin) return false;
      child = p; buf = ''; ready = false;
      p.stdout.setEncoding('utf8');
      p.stdout.on('data', (d) => { if (p !== child) return; buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const l = buf.slice(0, i); buf = buf.slice(i + 1); if (l.trim()) take(l); } });
      p.stdin.on('error', () => {});
      p.on('error', () => { if (p === child) gone(-1); });
      p.on('exit', (code) => { if (p === child) gone(code); });
      return true;
    } catch (e) { h.log(`screen tool: not started (${e.message})`); child = null; return false; }
  }
  const whenReady = (ms) => (ready ? Promise.resolve(true) : new Promise((res) => { const t = setTimeout(() => { const i = waiters.indexOf(w); if (i >= 0) waiters.splice(i, 1); res(false); }, ms); const w = (ok) => { clearTimeout(t); res(ok); }; waiters.push(w); }));
  async function one(argv, onChild, ms, again) {
    if (off || !up()) return null;
    if (!(await whenReady(8000))) { if (child) { try { child.kill(); } catch {} } return null; }
    const p = child;
    if (!p) return null;
    const r = await new Promise((done) => {
      const c = cur = { id: ++seq, lines: [], begun: false, killed: false, stale: false, done };
      c.timer = setTimeout(() => { c.killed = true; try { p.kill(); } catch {} }, ms);
      if (onChild) onChild({ kill() { c.killed = true; try { p.kill(); } catch {} } });
      try { p.stdin.write(`${JSON.stringify({ id: c.id, argv })}\n`); } catch { try { p.kill(); } catch {} }
    });
    if (r === 'stale') return again ? null : one(argv, onChild, ms, true);   // (the tool's files changed: a new one, once)
    return r;
  }
  return {
    // -> { code, out } as a started tool gives it, or null when nothing was done and the old way should be taken
    call(argv, onChild, ms) { const r = chain.then(() => one(argv, onChild, ms)).catch((e) => { h.log(`screen tool: ${e && e.message}`); return null; }); chain = r.then(() => {}); return r; },
    warm() { if (!off) up(); },
    stop() { off = true; const p = child; if (p) { try { p.stdin.end(); } catch {} try { p.kill(); } catch {} } },
    alive: () => !!child && ready,
  };
};
