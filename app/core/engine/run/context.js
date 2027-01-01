// The shared context every module gets: paths, settings, the log, a small event bus and the state that several
// modules read. Each module adds what it offers (J.say, J.submit, J.harness, ...), so modules never import each
// other: one feature is one module, and a new one only needs adding to the list in main.js.
//
// Events (J.on / J.emit), the seams between modules:
//   heard {text, trigger, barge, voice}  a request was spoken (from the listener)
//   request {text}                       a request was handed to the harness
//   harness {k: user|tool|text|end, ...} what the harness is doing (from harnesses/*)
//   reply {text, final}                  something is being said in answer
//   turn:end                             the harness finished a request
//   spoken {text}                        Assistant said something (any source)
//   speech:sound                         something of it is heard from now (the voice makes it first)
//   session:start / session:ready        a harness session started / can take requests
'use strict';
const fs = require('fs');
const path = require('path');
const { EventEmitter } = require('events');
const P = require('../settings/paths');
const S = require('../settings/settings');

const LOG_LIMIT = 2000000;
// 15 Dec 2026, a week of logs: of 18 starts, 11 had nothing that said why he had stopped or started. Whoever stops
// him on purpose leaves a small note first (engine/run/restart.ps1, the tray's watchdog: {"reason", "at"}); the start reads
// it, says it in the log and deletes it. The reason is a word from a short list, never a text copied into the log;
// a note older than ten minutes is not this start's. No note: "boot" when Windows itself started a few minutes
// ago, else "unknown" (he was ended without a word: a crash, a kill, the PC switched off).
const CAUSES = { restart: 'restart', update: 'update', watchdog: 'watchdog (the tray found him gone and started him)' };
function startCause(paths = P, o = {}) {
  const f = paths.data('start-reason.json'), now = o.now || Date.now();
  let note = null;
  try { note = JSON.parse(fs.readFileSync(f, 'utf8').replace(/^\uFEFF/, '')); } catch {}
  try { fs.unlinkSync(f); } catch {}
  const fresh = note && typeof note === 'object' && Math.abs(now - Number(note.at)) < 600e3;
  if (fresh && Object.prototype.hasOwnProperty.call(CAUSES, String(note.reason))) return CAUSES[String(note.reason)];
  const up = o.uptime == null ? require('os').uptime() : o.uptime;
  if (!fresh && up < 600) return `boot (Windows started ${Math.round(up / 60)} min ago)`;
  return fresh ? 'unknown (a note with a reason not known here)' : 'unknown (no note of a restart, and he did not stop by himself)';
}

function create(o = {}) {
  fs.mkdirSync(P.LOGS, { recursive: true });
  // the log: one line per event; when it gets big the old one is kept as assistant.old.log, so tuning data survives
  // (15 Dec 2026: looked at only here, at the start, so an app that ran for weeks grew it without end. Now also
  // while it runs, at the same limit: logBytes counts what is in the file.)
  const logLimit = o.logLimit || LOG_LIMIT;
  let logBytes = 0;
  try { logBytes = fs.statSync(P.LOG).size; if (logBytes > logLimit) { fs.renameSync(P.LOG, P.LOG_OLD); logBytes = 0; } } catch {}
  // each line carries the time of day; the date is written once as its own line ("--- day 2026-11-23") at the start
  // and whenever it changes, so every line can be dated for certain (23 Nov 2026: the health report guessed midnights
  // from lines a second out of order and dated two days of requests weeks back: "0 requests")
  let logDay = '', logQueue = Promise.resolve();
  const log = (msg) => {
    const d = new Date(), day = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`, t = d.toLocaleTimeString('en-GB');
    const one = String(msg).replace(/\s*\r?\n\s*/g, ' | ');           // one event, one line
    // past its limit: the file becomes assistant.old.log in its turn in the queue (after the lines before it, before
    // this one), and the new file begins with the day, so each of its lines can still be dated
    const turn = logBytes > 0 && logBytes + one.length + 40 > logLimit;
    if (turn) { logBytes = 0; logDay = ''; }
    const mark = day !== logDay ? `${t} --- day ${day}\n` : '';
    logDay = day;
    const text = `${mark}${t} ${one}\n`;
    logBytes += Buffer.byteLength(text);
    // one write after another: separate appends land in any order (23 Nov 2026: "Eight." logged before "Six.")
    if (turn) logQueue = logQueue.then(() => fs.promises.rename(P.LOG, P.LOG_OLD)).catch(() => {});
    logQueue = logQueue.then(() => fs.promises.appendFile(P.LOG, text)).catch(() => {});
  };
  const bus = new EventEmitter();
  bus.setMaxListeners(50);
  const cfg = S.create();
  const J = {
    P, log, ...cfg,
    bootAt: Date.now(),
    shuttingDown: false,
    on: (e, fn) => bus.on(e, (...a) => { try { fn(...a); } catch (err) { log(`${e} handler error: ${err && err.stack ? err.stack.split('\n').slice(0, 2).join(' | ') : err}`); } }),
    emit: (e, ...a) => bus.emit(e, ...a),
    logFlush: () => logQueue,                 // resolves when every line so far is in the file
    // He is being stopped on purpose (a restart, the tray's Quit, a signal): said in the log with the reason, and
    // every part that listens for the end is told. 15 Dec 2026: three parts listened ('exit' the small sessions, 'quit'
    // the sentinel, 'shutdown' the work beside the conversation and the session) and nothing ever told them, nor
    // set shuttingDown, so a part ending with the app was "repaired". Once; the process itself is ended by
    // whoever asked (engine/run/main.js sees to it that it does end). Returns false when it was already stopping.
    shutdown: (reason) => {
      if (J.shuttingDown) return false;
      J.shuttingDown = true; J.s.quitting = true;
      log(`stopping: ${String(reason || 'asked to').replace(/[^\w ,.()-]/g, ' ').slice(0, 60)}`);
      for (const e of ['shutdown', 'quit', 'exit']) { try { bus.emit(e, reason); } catch (err) { log(`${e}: ${err && err.message}`); } }
      return true;
    },
    // shared state, read by several modules (each field has one owner that writes it)
    s: {
      thinking: false,          // conversation: a request is being worked on (the orb shows it)
      turnOpen: false,          // conversation: the harness has an open request
      turnOpenAt: 0,
      earState: 'starting',     // ear: starting | standby | listening | transcribing | paused | offline
      lastSubmit: 0,            // conversation: when he last asked something
      lastUserText: '',
      lastOut: 0,               // harness: when its terminal last printed something
    },
    // the app's own packages, for code outside app/ (the harnesses)
    require: (name) => require(path.join(P.APP, 'node_modules', name)),
  };
  return J;
}

module.exports = { create, startCause, LOG_LIMIT };
