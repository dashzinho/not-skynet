// Is Assistant already running (the endpoint file of a live instance that answers)? Asked before anything else is loaded.
//
// The app looked only after every part had been loaded (engine/run/main.js), and loading is not looking: the workers' list
// marks jobs still at work as failed and deletes their folders (mind/workers.js), and the routines' file is written
// empty (mind/side.js). Three times in the week before 14 Dec 2026 a second start, with one already running, did
// that to the running one's work. So the second start now asks first, and leaves.
//
// It must be answered before the parts load, and loading does not wait: the question is put by a small process of
// its own, waited for (two seconds at most), so that starting stays one straight line. Only when the file names a
// process that is alive: a normal start (no file, or the file of an instance that is gone) costs nothing. An
// instance that does not answer in time counts as not running, as before (main.js asks once more, as it always did).
'use strict';
const fs = require('fs'), path = require('path');
const { spawnSync } = require('child_process');

// (the port and the token come on its input, not on its command line, which any process can read)
const PROBE = "let d='';process.stdin.on('data',(c)=>d+=c).on('end',()=>{const p=JSON.parse(d);"
  + "require('http').get({host:'127.0.0.1',port:p.port,path:'/open?t='+encodeURIComponent(p.token||''),timeout:1500},(r)=>{r.resume();process.exit(r.statusCode===200?0:1);})"
  + ".on('error',()=>process.exit(1)).on('timeout',()=>process.exit(1));});";

const alive = (pid) => { try { process.kill(pid, 0); return true; } catch (e) { return !!e && e.code === 'EPERM'; } };

// true: another instance is running and has been asked to open its window (this start has nothing left to do)
function running(endpointFile) {
  let prev = null; try { prev = JSON.parse(fs.readFileSync(endpointFile, 'utf8')); } catch { return false; }
  if (!prev || !Number.isInteger(prev.port) || !Number.isInteger(prev.pid) || prev.pid === process.pid || !alive(prev.pid)) return false;
  try {
    const r = spawnSync(process.execPath, ['-e', PROBE], { input: JSON.stringify({ port: prev.port, token: String(prev.token || '') }), timeout: 4000, windowsHide: true, stdio: ['pipe', 'ignore', 'ignore'] });
    return r.status === 0;
  } catch { return false; }
}

// The screen's own program outlives a restart, for the terminals in it, and knows only the folders it was started with. True:
// a terminal is open in it. With none open it is asked to end; the screen starts a new one.
const SCREEN = "let d='';process.stdin.on('data',(c)=>d+=c).on('end',()=>{const p=JSON.parse(d),ask=(w,then)=>"
  + "require('http').get({host:'127.0.0.1',port:p.port,path:'/'+w,headers:{'X-Key':p.key},timeout:1500},(r)=>{let b='';r.on('data',(c)=>b+=c).on('end',()=>then(b));})"
  + ".on('error',()=>process.exit(1)).on('timeout',()=>process.exit(1));"
  + "ask('who',(b)=>{if(JSON.parse(b).terminals)process.exit(0);ask('end',()=>setTimeout(()=>process.exit(1),500));});});";
function terminalsOpen(state) {
  try {
    const { port, key, pid } = JSON.parse(fs.readFileSync(path.join(state, 'screen.json'), 'utf8'));
    if (!Number.isInteger(port) || !Number.isInteger(pid) || !alive(pid)) return false;
    return spawnSync(process.execPath, ['-e', SCREEN], { input: JSON.stringify({ port, key: String(key || '') }), timeout: 6000, windowsHide: true, stdio: ['pipe', 'ignore', 'ignore'] }).status === 0;
  } catch { return false; }
}

module.exports = { running, terminalsOpen };
