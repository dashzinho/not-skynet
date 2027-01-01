// Assistant: the background app. This file only wires the parts together; each part is one module that gets the shared
// context (engine/run/context.js) and adds what it offers to it. A new feature is a new module in the list below; a new
// agent harness is a new folder in mind/ (see features/models/README.md).
//
//   core/       the local web server (window, orb, pop-up, tools), self-healing, settings, the PC's resources
//   voice/      speaking
//   ears/       the listener (wake word, voiceprint, transcription)
//   mind/       the agent harness that does the thinking, requests in, local actions, replies out
//   memory/     what Assistant knows about him (journal, record, recall)
//   screen/     pages, pop-ups, the card, walkthroughs, the desktop parts
//   routine/    schedule, reminders, presence, housekeeping
'use strict';
const fs = require('fs');
const http = require('http');

// (an instance under the product's earlier name is brought over before anything looks for it: engine/run/moved.js)
const movedHere = require('./moved').move();
const movedHome = require('./moved').home(undefined, undefined, require('./single').running, require('./single').terminalsOpen);       // (...and into ~/Brain, unless he is running there)
const movedFolder = require('./moved').folder(undefined, undefined, require('./single').running, require('./single').terminalsOpen);   // (...which is ~/not-skynet-brain now)
const P = require('../settings/paths');
// One instance: a second start, while one is running, asks that one to open its window and ends here, before any
// part is loaded (14 Dec 2026, engine/run/single.js: loading the parts marked the running one's workers as failed, deleted
// their folders and emptied its routines' file, three times in a week).
if (require('./single').running(P.ENDPOINT)) {
  try { fs.appendFileSync(P.LOG, `${new Date().toLocaleTimeString('en-GB')} a second start: Assistant is already running, its window was asked for\n`); } catch {}
  process.exit(0);
}
// the instance (his config, brain and state) exists before anything reads it; every child process finds it too
const bootLog = [];
bootLog.push(...require('./moved').downloads(P));
if (movedHere.moved) bootLog.push(`the instance was brought to its new folder (${movedHere.rewritten} of his own files now use the new names)`);
if (movedHere.kept === 'held') bootLog.push(`the instance is still in its earlier folder (it could not be moved: ${movedHere.why}); it is used there`);
if (movedHome.moved) bootLog.push(`his own part is in the Brain folder now, in self and state (${movedHome.rewritten} of his files name the new place)`);
if (['held', 'pages'].includes(movedHome.kept)) bootLog.push(`his own part stays in its earlier folder for now (${movedHome.why})`);
if (movedFolder.moved) bootLog.push(`what is theirs is in the not-skynet-brain folder now, with wiki and learning in it (${movedFolder.rewritten} of his files name the new place)`, ...movedFolder.said);
if (['held', 'pages'].includes(movedFolder.kept)) bootLog.push(`their folder keeps its earlier name for now (${movedFolder.why})`);
const instance = require('./instance');
instance.ensure(P, (m) => bootLog.push(m));
instance.newBrain(P, (m) => bootLog.push(m));
Object.assign(process.env, P.env());
P.installPython();
fs.mkdirSync(P.LOGS, { recursive: true });
for (const m of bootLog) fs.appendFileSync(P.LOG, `${new Date().toLocaleTimeString('en-GB')} ${m}\n`);

const J = require('./context').create();
J.log('--- server start');
// why this start (15 Dec 2026: 11 of a week's 18 starts had no cause in the log; engine/run/context.js, startCause)
try { J.startedAfter = require('./context').startCause(P); J.log(`started after: ${J.startedAfter}`); } catch (e) { J.log(`started after: unknown (${e.message})`); }
// one bad event (a malformed line, a file locked by another process) must never take the whole assistant down
process.on('uncaughtException', (e) => J.log(`uncaught ${e && e.stack ? e.stack.split('\n').slice(0, 3).join(' | ') : e}`));
process.on('unhandledRejection', (e) => J.log(`unhandled rejection ${e && e.message ? e.message : e}`));
J.abilities = require('../plugs/abilities');
J.L = require('./local');
J.G = require('../../../features/screen/glance');

const MODULES = [
  './server',
  '../../../features/socket',
  './health',
  './doctorpanel',
  './cure',
  './newversion',
  './running',
  '../../../features/voice/speech',
  '../../../features/writing/writing',
  '../../../features/voice/autovoice',
  '../../../features/ears/ear',
  '../plugs/harness',
  '../../../features/models/fulllocal',
  '../../../features/models/usage',
  '../../memory/record',
  '../../memory/record/autorecall',
  '../../mind/prompt',
  '../../mind/requests',
  '../../mind/lane',
  '../../mind/pilot',
  '../../mind/local-actions',
  '../../mind/facts',
  '../../mind/dictation',
  '../../mind/replies',
  '../../mind/timing',
  '../../../features/models/signin',
  '../../mind/place',
  '../../mind/side',
  '../../mind/helpers',
  '../../memory/record/happened',
  '../../mind/tray',
  '../../mind/secondlook',
  '../../mind/workers',
  '../plugs/incoming',
  '../../../gateway/act/gate',
  '../guard/asks',
  '../../mind/threads',
  '../../mind/missions',
  '../../../features/screen/display',
  '../../../features/screen/home',
  '../../../features/screen/desktop',
  '../../../features/screen/look',
  '../../../features/screen/pointing',
  '../../../features/screen/preflight',
  '../../../features/screen/skynet',
  './schedule',
  '../../../features/presence/watch',
  '../../../features/presence/sentinel',
  '../../../features/reminders/reminders',
  '../../mind/held',
  '../../../features/presence/notify',
  './meter',
  '../../../features/presence/presence',
  '../../../features/presence/lookaround',
  '../../../features/presence/catchup',
  '../../../features/presence/together',
  '../../../features/presence/colleague',
  '../../../features/presence/focus',
  './ready',
  '../../../features/presence/msgwatch',
  '../../../features/presence/awaken',
  './idle',
  '../../../features/presence/cues',
  './pcmode',
  './housekeeping',
  './footprint',
  '../guard/guardcheck',
  '../plugs/models',
  './runs',
  '../settings/settingsdesk',
];
for (const m of MODULES) {
  try { require(m)(J); } catch (e) { J.log(`module ${m} failed to load: ${e && e.stack ? e.stack.split('\n').slice(0, 3).join(' | ') : e}`); throw e; }
}
J.prefetch = new (require('../../mind/prefetch').Prefetch)({ assistant: P.ROOT, py: P.PY, log: J.log });
const { every } = require('./clock');
const ahead = () => { try { if (J.settings.runsOff !== true) J.prefetch.tick(); } catch (e) { J.log(`prefetch error ${e.message}`); } };      // (everything off: runs.js)
every(J, 'prefetch', 60, ahead, 30);
J.on('resumed', () => setTimeout(ahead, 20000));

// a window connecting is told how the app stands: whether it hears, and the quiet that ends a request (the old full
// window's hint). Nothing else: the settings are shown by the desk, to the brain's screen alone (engine/settings/settingsdesk.js)
const hello = () => ({ t: 'hello', earState: J.s.earState, earReady: J.ear.ready || J.socket.voice !== 'own', silence: J.settings.silence });
J.onConnect(() => J.send(hello()));

// Asked to stop (engine/run/restart.ps1 before it ends every process, the tray's Quit, a signal): "stopping: <reason>" in
// the log, shuttingDown set, and the parts that listen are told so they close what they started (J.shutdown,
// engine/run/context.js). With the key of this run, like everything that steers the app. Whoever asked ends the processes
// a moment later, as it always did; if nobody does, the app ends its own tree (never a half-stopped app left behind).
function stopping(reason) {
  if (!J.shutdown(reason)) return;
  const t = setTimeout(() => {
    try { require('child_process').execFile('taskkill', ['/F', '/T', '/PID', String(process.pid)], { windowsHide: true }, () => process.exit(0)); } catch { process.exit(0); }
    setTimeout(() => process.exit(0), 3000);
  }, 15000);
  if (t.unref) t.unref();
}
J.route('/shutdown', (req, res, url) => {
  const reason = String(url.searchParams.get('reason') || 'asked to').replace(/[^a-z ]/gi, '').slice(0, 30) || 'asked to';
  // in: seconds from now (restart.ps1 asks two seconds before it ends everything: a reply still being said, or the
  // session that ran the restart and has yet to say so, is not cut short any earlier than it was)
  const wait = Math.max(0, Math.min(10, Number(url.searchParams.get('in')) || 0)) * 1000;
  res.writeHead(200).end('ok');
  const t = setTimeout(() => stopping(reason), wait); if (t.unref) t.unref();
});
for (const sig of ['SIGINT', 'SIGTERM', 'SIGBREAK', 'SIGHUP']) { try { process.on(sig, () => { stopping(`signal ${sig}`); setTimeout(() => process.exit(0), 1500); }); } catch {} }

function boot() {
  J.server.listen(0, '127.0.0.1', () => {
    fs.writeFileSync(P.ENDPOINT, JSON.stringify({ port: J.server.address().port, token: J.TOKEN, pid: process.pid }));
    process.on('exit', () => { try { fs.unlinkSync(P.ENDPOINT); } catch {} });
    if (J.socket.voice === 'own') { J.startTts(); if (!process.env.NOTSKYNET_HUD_NO_EAR) J.startEar(); }
    J.socket.start();
    if (!process.env.NOTSKYNET_HUD_NO_TERM) J.startHarness(110, 30);
    if (!process.env.NOTSKYNET_HUD_NO_ORB) J.startOrb();
    // the pop-ups only when there is no stage (it starts them when he gives the screen back)
    if (!process.env.NOTSKYNET_HUD_NO_ORB && J.settings.popups !== false && J.settings.stage === false) setTimeout(J.startPopup, 3000);
    if (!process.env.NOTSKYNET_HUD_NO_ORB && J.settings.stage !== false) setTimeout(J.startStage, 2000);   // his screen (screen/stage.pyw)
    if (!process.env.NOTSKYNET_HUD_NO_TRAY) J.startTray();
    J.startActivity();
    if (!process.env.NOTSKYNET_HUD_NO_BRAIN) { const CN = require('../../../features/models/claude-code/connectors'); J.accountsOff = () => CN.ownerOff(CN.load(P.data('connectors.json')), J.of('claude-code').connectors); J.tellBrain = instance.keepBrain(P, J.log, J.accountsOff, J.incoming.key); if (J.tellBrain) every(J, 'brain', 60, J.tellBrain); instance.runBrain(P, J.log); setTimeout(() => instance.clearOld(P, J.log, movedFolder.spare), 15000); }
    J.emit('boot');
    if (process.argv.includes('--open')) J.openSettings();
  });
}

// single instance: if one is already running, just ask it to open its window (asked once already, before the parts
// were loaded, engine/run/single.js: this is for the one that was slow to answer then)
let prev = null; try { prev = JSON.parse(fs.readFileSync(P.ENDPOINT, 'utf8')); } catch {}
if (prev) {
  http.get({ host: '127.0.0.1', port: prev.port, path: `/open?t=${prev.token}`, timeout: 1500 }, (r) => { r.resume(); process.exit(0); })
    .on('error', () => boot()).on('timeout', () => boot());
} else boot();
