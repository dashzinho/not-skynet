// Runs the selected harness (harnesses/<name>, see harnesses/README.md): starts it, brings it back when it dies,
// queues a request while it is (re)starting, keeps a copy of its terminal for the main window, and switches harness or
// option (provider, model) by setting or by voice ("switch to OpenCode", "back to Claude").
// Offers J.harness (the running one), J.harnesses (all of them), J.sendToHarness(text), J.harnessReady(),
// J.harnessExited(why), J.restartHarness(why), J.switchTo(word), J.termOut(data), J.sessionUp(), J.sessionReady().
'use strict';
const fs = require('fs');
const path = require('path');

// What a harness may leave out (features/models/README.md, the contract). 22 Dec 2026: these were called optional and called
// without a look, so a harness with only the few it needs brought the app down at its first error.
const OPTIONAL = {
  interrupt() {}, handleError: () => false, followsLog: () => true, promptAddendum: () => '', options: () => [], checks: () => [], status: () => ({}),
  errorLine: () => "I can't reach my session right now. Give it a minute and ask again.",
};

module.exports = function manager(J) {
  // every harnesses/<name>/index.js
  const all = new Map();
  for (const name of fs.readdirSync(J.P.MODELS)) {
    const f = path.join(J.P.MODELS, name, 'index.js');
    if (!fs.existsSync(f)) continue;
    try { const h = require(f); if (h && h.id && h.create) all.set(h.id, h); } catch (e) { J.log(`harness ${name} could not be loaded: ${e.message}`); }
  }
  let fallback = null;              // the harness used for this run because the chosen one is not installed
  const chosen = () => (fallback && all.has(fallback) ? fallback : all.has(process.env.NOTSKYNET_HARNESS) ? process.env.NOTSKYNET_HARNESS : all.has(J.settings.harness) ? J.settings.harness : 'claude-code');

  // a copy of the harness's terminal, so a window that opens later shows the real screen and history
  const { Terminal: HeadlessTerm } = require('@xterm/headless');
  const { SerializeAddon } = require('@xterm/addon-serialize');
  const mirror = new HeadlessTerm({ cols: 110, rows: 30, scrollback: 4000, allowProposedApi: true });
  const mirrorSer = new SerializeAddon(); mirror.loadAddon(mirrorSer);

  let cur = null, ready = false, startedAt = 0, deaths = [], size = { cols: 110, rows: 30 }, queued = null, downSince = 0, pendingStart = null;
  const missing = new Set();      // harnesses found not installed since this start

  function start(cols = size.cols, rows = size.rows) {
    if (process.env.NOTSKYNET_HUD_NO_TERM) return;
    clearTimeout(pendingStart); pendingStart = null;
    size = { cols, rows };
    const H = all.get(chosen());
    cur = H.create(J);
    cur.id = H.id;
    for (const k of Object.keys(OPTIONAL)) if (typeof cur[k] !== 'function') cur[k] = OPTIONAL[k];
    ready = false; startedAt = Date.now(); downSince ||= startedAt; J.s.turnOpen = false; opened = false;
    J.emit('session:start', { harness: H.id });
    // (19 Dec 2026) No harness is started before the guard has answered two questions put to it the way a hook puts
    // them (engine/guard/guardproof.js): a guard that cannot be started says nothing, and to a hook nothing is "go ahead".
    // (J.guardProof: for a test, whose harness is not a real one.)
    const mine = cur;
    (J.guardProof || ((cb) => require('../guard/guardproof').prove(J.P, cb)))((p) => {
      if (cur !== mine || J.shuttingDown) return;
      if (!p || !p.ok) {
        const why = (p && p.why) || 'no answer';
        J.healer.incident('guards', `the safety guard did not pass its question before ${H.label} was started: ${why}`, 'the session is not started; tried again shortly',
          { tell: "My safety guard is not answering, so I have not started my session. I'll keep trying; if it stays like this, run install.ps1 with -Check." });
        exited(`the safety guard does not answer (${why})`, mine);
        return;
      }
      try { mine.start({ cols, rows }); } catch (e) { J.healer.incident('session', `${H.label} did not start: ${e.message}`, 'trying again'); exited(e.message, mine); }
    });
  }
  let sending = null;
  J.on('cancelled', () => clearTimeout(sending));              // ("stop" in the moment before it goes out)
  function harnessReady(h = cur) {
    if (h !== cur || ready) return;
    ready = true; downSince = 0;
    J.log(`session ready (${describe()})`);
    J.emit('session:ready');
    if (queued) { const q = queued; queued = null; clearTimeout(sending); sending = setTimeout(() => J.sendToHarness(q), 300); }
  }
  // the session ended by itself (crash, update, exit): bring it back so Assistant never goes deaf; back off if it keeps dying
  function exited(why, h = cur) {
    if (h !== cur || J.shuttingDown) return;
    try { if (J.helpers) J.helpers.scan(); } catch {}        // what its helpers last wrote is read while the session is still known
    try { cur.stop(); } catch {}
    cur = null; ready = false; downSince = Date.now(); J.send({ t: 'exit' });
    const now = Date.now();
    deaths = deaths.filter((t) => now - t < 600000); deaths.push(now);
    const wait = Math.max(J.healer.resting('session'), Math.min(60000, 2000 * 2 ** (deaths.length - 1)));
    // the chosen harness is not installed: after a second try, on to one not tried yet (said once), instead of
    // retrying forever. Claude Code first; a PC with only OpenCode gets OpenCode, though the setting starts on Claude Code.
    // (only the harness's own "is not installed": "404 Not Found" or "model not found" from one that IS installed
    // must not move him off it. And the choice is kept for this run only: a harness missing for a moment, while it
    // updates itself, does not change his setting for good.)
    // (full local, features/models/fulllocal.js: never on to a harness that is not on this PC)
    if (/is not installed/i.test(String(why)) && deaths.length >= 2 && !J.settings.localBefore) {
      missing.add(chosen());
      const to = ['claude-code', ...all.keys()].find((id) => all.has(id) && !missing.has(id));
      if (to) {
        const from = all.get(chosen()).label, label = all.get(to).label;
        fallback = to; deaths = [];
        J.healer.incident('session', `${from} is not installed`, `on to ${label}`, { tell: `${from} is not installed, so I'm on ${label}.` });
      }
    }
    J.log(`session stopped (${why}); starting again in ${Math.round(wait / 1000)} s`);
    // It fell over while a request of theirs was being answered: said, in one line, and not asked again by itself
    // (it may have done half of it). 11 Dec 2026: such a request ended in silence.
    try {
      const lr = J.lastRequest ? J.lastRequest() : {};
      if (J.s.turnOpen && lr && lr.at && Date.now() - lr.at < 180e3) { J.s.turnOpen = false; if (J.setThinking) J.setThinking(false); J.say('My session dropped in the middle of that, so it is not finished. Ask me again in a moment.', { interrupt: false }); }
    } catch {}
    J.emit('session:lost');
    pendingStart = setTimeout(() => { pendingStart = null; if (!cur && !J.shuttingDown) start(); }, wait);
  }
  function stop() { if (!cur) return; const h = cur; cur = null; ready = false; J.log(`closing the ${h.id} session`); try { h.stop(); } catch (e) { J.log(`stop failed: ${e.message}`); } }
  function restart(why) { J.log(`restarting the session: ${why}`); try { if (J.helpers) J.helpers.scan(); } catch {} stop(); J.emit('session:lost'); setTimeout(() => { if (!cur) start(); }, 1500); }

  // The first thing a new session is handed carries what a session starts with and what is not in its instructions:
  // his journal (memory/record/index.js, openingBlock; 15 Dec 2026: it was in the instructions, and changed them at every
  // refresh). Here and not where a request is composed, because not everything that reaches a session was composed:
  // a request that waited for the session to be ready, one asked again after a restart, the housekeeping. Once per
  // session, whatever comes first.
  // words: what the person said of it, for the panel; the rest of a request is notes of the app's, and those are not shown
  let opened = false;
  function send(text, words = '') {
    if (!cur || !ready || !cur.alive()) { queued = text; return false; }
    if (!opened) {
      opened = true;
      let o = ''; try { o = J.brain && J.brain.openingBlock ? J.brain.openingBlock(String(text)) : ''; } catch (e) { J.log(`session opening: ${e.message}`); }
      if (o) text = `${o} ${text}`;
    }
    cur.send(text, words);
    askedAt = heardAt = Date.now(); toolOpen = false;      // (the watchdog below: a request is with the session from now)
    return true;
  }
  function describe() {
    if (!cur) return all.get(chosen()).label;
    const o = (cur.options && cur.options()) || [];
    const a = o.find((x) => x.active);
    return `${all.get(cur.id).label}${a ? `, ${a.label}` : ''}`;
  }

  // "use OpenCode", "back to Claude": a harness by name, or an option inside one
  function resolve(word) {
    const w = String(word || '').toLowerCase().replace(/[^a-z0-9]+/g, '');
    for (const [id, H] of all) {
      const names = [id, H.label, ...(H.aliases || [])].map((x) => String(x).toLowerCase().replace(/[^a-z0-9]+/g, ''));
      if (names.includes(w)) return { harness: id };
    }
    for (const [id, H] of all) {
      for (const o of (H.describe ? H.describe(J) : [])) {
        const names = [o.id, o.label, ...(o.aliases || [])].map((x) => String(x).toLowerCase().replace(/[^a-z0-9]+/g, ''));
        if (names.includes(w)) return { harness: id, option: o.id, available: o.available !== false, label: o.label, why: o.why };
      }
    }
    return null;
  }
  // -> { ok, changed, label, why }
  function switchTo(word) {
    const r = resolve(word);
    if (!r) return { ok: false, why: 'unknown' };
    const H = all.get(r.harness);
    if (r.option && !r.available) return { ok: false, label: r.label, why: r.why || 'unavailable' };
    let changed = false;
    if (r.option) {
      // an option belongs to its harness's settings, chosen even before switching to it
      const opts = J.of(r.harness);
      if (H.choose) changed = H.choose(J, r.option) || changed;
      else if (opts.option !== r.option) { opts.option = r.option; changed = true; }
      J.save();
    }
    // (asking for the harness he is already on, through the fallback, makes it his choice: no restart, which would end his helpers)
    if (fallback && fallback === r.harness) { fallback = null; missing.clear(); J.settings.harness = r.harness; J.save(); }
    else if (chosen() !== r.harness || fallback) { fallback = null; missing.clear(); J.settings.harness = r.harness; J.save(); changed = true; }
    if (changed) {
      J.log(`switching to ${r.harness}${r.option ? ' / ' + r.option : ''}`);
      if (cur && cur.id === r.harness && r.option && cur.select && cur.select(r.option, { live: true }) === 'live') { /* switched without a restart */ }
      else restart(`switching to ${r.harness}${r.option ? ' ' + r.option : ''}`);
      J.emit('harness:switched');
    }
    return { ok: true, changed, label: r.option ? r.label : H.label };
  }

  // to a harness whose options were set already (features/models/fulllocal.js), also when it is the one in use
  function moveTo(id, why) {
    fallback = null; missing.clear(); J.settings.harness = id; J.save();
    restart(why);
    J.emit('harness:switched');
  }

  J.onMessage('in', (m) => { if (cur && cur.input) cur.input(m.d); });
  J.onMessage('size', (m) => {
    if (!(m.cols > 1 && m.rows > 1)) return;
    size = { cols: m.cols, rows: m.rows };
    // no session yet: start one, unless one is already waiting out its backoff (a window resizing must not skip it)
    if (cur) { if (cur.resize) cur.resize(m.cols, m.rows); mirror.resize(m.cols, m.rows); } else if (!process.env.NOTSKYNET_HUD_NO_TERM && !pendingStart && !deaths.length) start(m.cols, m.rows);
  });
  J.onMessage('restart', () => { J.log('session restart requested'); restart('restart requested'); });
  J.onConnect((ws) => { if (ws.role === 'main') { try { ws.send(JSON.stringify({ t: 'out', d: mirrorSer.serialize() })); } catch (e) { J.log(`mirror failed ${e.message}`); } } });

  // A session that took a request and then says nothing at all. 15 Dec 2026: "never ready" below was the only check,
  // and a streaming session is called ready by a timer 1.5 s after it starts, so nothing ever fired for a session
  // whose connection hung: he waited for good. Hung is: a request was handed over (send), and for HUNG_MS nothing
  // came from the session, no event and no output of any kind (cur.lastActivity: every line it writes, a long thought
  // or a long file being written included), while no tool of his is at work. A tool is at work from its call until
  // the session writes again or the turn ends (as in mind/requests.js: the harness reports a call, never its
  // result), so a build that runs for an hour is never taken for a hang. Then one repair is recorded and the session
  // restarted, once: the new session has been asked nothing, so nothing fires again until a request is. A session
  // that keeps hanging is left alone while the healer rests it (eight repairs in an hour). The request that hung is
  // not asked again by itself (it may be half done); nothing is said beyond what the healer says of any repair.
  const HUNG_MS = 90e3;
  let askedAt = 0, heardAt = 0, toolOpen = false;
  J.on('harness', (ev) => {
    if (!ev || ev._late) return;
    heardAt = Date.now();
    if (ev.k === 'tool') toolOpen = true; else if (ev.k === 'text' || ev.k === 'end' || ev.k === 'user') toolOpen = false;
    if (ev.k === 'end' && !ev.more) askedAt = 0;
  });
  // (a request he stopped is over, whether or not the session says so; and only while the conversation itself still
  // holds the request open, J.s.turnOpen: a terminal session does not report the end of a turn that was stopped)
  for (const e of ['session:start', 'session:lost', 'cancelled']) J.on(e, () => { askedAt = 0; toolOpen = false; });
  const hungMs = () => (cur && cur.hungAfter && cur.hungAfter()) || HUNG_MS;      // (a harness may know its model needs longer)
  function hung(now) {
    if (!cur || !ready || !askedAt || toolOpen || !J.s.turnOpen) return false;
    let raw = 0; try { raw = (cur.lastActivity && cur.lastActivity()) || 0; } catch {}
    return now - Math.max(askedAt, heardAt, raw, J.s.lastOut || 0) > hungMs();
  }
  // closed with the app (J.shutdown, engine/run/context.js), and not started again
  J.on('shutdown', () => { clearTimeout(pendingStart); pendingStart = null; stop(); });

  // watchdog: started but never ready; asked and silent; the harness's own parts (proxies and the like)
  setInterval(() => {
    const now = Date.now();
    if (now - J.bootAt < 60000 || J.shuttingDown) return;
    if (cur && !ready && now - startedAt > 120000) { J.healer.incident('session', 'the session never became ready', 'restarted it'); restart('never ready'); return; }
    if (hung(now)) {
      askedAt = 0;
      if (J.healer.resting('session') > 0) { J.log('session: no answer again; it is resting after too many repairs, so it is not restarted now'); return; }
      J.healer.incident('session', `the session took a request and wrote nothing for ${Math.round(hungMs() / 1000)} s (no tool at work)`, 'restarted it');
      restart('no answer');
      return;
    }
    if (cur && cur.watch) { try { cur.watch(now); } catch (e) { J.log(`harness watch: ${e.message}`); } }
  }, 10000);

  Object.assign(J, {
    harnesses: all,
    harnessChosen: chosen,                         // its id, running or not (what a helper follows: mind/helpermodel.js)
    harnessDescribe: describe,
    harnessReady, harnessExited: exited,
    restartHarness: restart, startHarness: start, stopHarness: stop,
    sendToHarness: send, switchTo, moveTo, resolveHarness: resolve,
    queueRequest: (text) => { queued = text; },   // sent to the next session once it is ready
    termOut: (d) => { J.s.lastOut = Date.now(); J.send({ t: 'out', d }); mirror.write(d); },
    sessionUp: () => !!(cur && cur.alive()),
    sessionReady: () => ready,
    harnessStartedAt: () => startedAt,
    harnessDownFor: () => (downSince ? Date.now() - downSince : 0),
    queuedRequest: () => queued,
  });
  Object.defineProperty(J, 'harness', { get: () => cur });
};
