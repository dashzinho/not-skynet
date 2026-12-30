// The guard is asked before any harness is started: does it answer, and does it judge?
//
// 19 Dec 2026. Every harness reaches the guard its own way (Claude Code: a hook that starts engine/guard/guard.py; OpenCode: a
// plug-in that starts it; Codex: a hook that starts its adapter, which starts it). What they share is the weak point:
// a guard that cannot be started (the interpreter it is named with is gone after a Python update, a file of it does
// not load) answers nothing, and to a harness's hook nothing is "go ahead". Only Codex was asked a question before it
// took a request (codex/index.js, guardReady). Now the manager asks, for every harness, with the very program and
// file a hook names: one command that must be stopped (only judged, never run) and one harmless one that must not
// be. A harness whose guard does not pass is not started (engine/plugs/harness.js); it is tried again as any start is.
//
// The two questions are asked in a throwaway home, so the refusal the first one earns is written in no record of the
// person's (their action log, what waits for their yes).
// Offers prove(P, cb, run?): cb({ ok, why }).
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFile } = require('child_process');

const STOP = 'git push --force';         // never run: handed to the guard as text
const HARMLESS = 'echo ok';
const MARKS = ['NOTSKYNET_UNATTENDED', 'NOTSKYNET_WALL', 'NOTSKYNET_WORKER', 'NOTSKYNET_SELF', 'NOTSKYNET_HELPER'];

function ask(P, home, command, cb, run) {
  const env = { ...process.env, ...P.env(), ASSISTANT: '1', NOTSKYNET_HOME: home, NOTSKYNET_STATE: path.join(home, 'state'), NOTSKYNET_CONFIG: path.join(home, 'config') };
  for (const k of MARKS) delete env[k];
  let c;
  try {
    c = run(P.PY_STDLIB, [path.join(P.GUARD, 'guard.py')], { env, cwd: home, windowsHide: true, timeout: 20000 }, (err, out) => cb(err, String(out || '')));
    c.stdin.on('error', () => {});
    c.stdin.end(JSON.stringify({ hook_event_name: 'PreToolUse', tool_name: process.platform === 'win32' ? 'PowerShell' : 'Bash', tool_input: { command }, cwd: home }));
  } catch (e) { cb(e, ''); }
}

function prove(P, cb, run = execFile) {
  let home;
  try { home = fs.mkdtempSync(path.join(os.tmpdir(), 'guardproof-')); for (const d of ['state', 'config']) fs.mkdirSync(path.join(home, d)); }
  catch (e) { cb({ ok: false, why: `no folder to ask it in (${e.code || e.message})` }); return; }
  const done = (r) => { fs.rm(home, { recursive: true, force: true }, () => {}); cb(r); };
  const denied = (out) => /"permissionDecision":\s*"deny"/.test(out);
  ask(P, home, STOP, (err, out) => {
    if (err) { done({ ok: false, why: `it could not be asked (${String(err.code || err.message).slice(0, 80)})` }); return; }
    if (!denied(out)) { done({ ok: false, why: 'it let through a command it must stop' }); return; }
    if (/could not check this/.test(out)) { done({ ok: false, why: 'it refuses because it cannot check, not because it judged' }); return; }
    ask(P, home, HARMLESS, (err2, out2) => {
      if (err2) { done({ ok: false, why: `it could not be asked (${String(err2.code || err2.message).slice(0, 80)})` }); return; }
      if (denied(out2)) { done({ ok: false, why: 'it refuses a harmless command: it is not judging' }); return; }
      done({ ok: true, why: '' });
    }, run);
  }, run);
}

module.exports = { prove, STOP, HARMLESS };
