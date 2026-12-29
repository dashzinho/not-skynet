"""15 Dec 2026, a week of logs: 18 starts, and for 11 of them nothing said why he had stopped or started. A restart
(engine/run/restart.ps1) now leaves a small note (the reason and the time) that the app reads as it starts, writes as
"started after: restart | update | boot | watchdog | unknown" and deletes; a stop that was asked for is written as
"stopping: <reason>", and the parts that listen for the end ('exit', 'quit', 'shutdown': the first word, the
sentinel, the work beside the conversation) are told, which nothing did before."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), fs = require('fs');
const root = process.argv[1];
const P = require(path.join(root, 'app', 'core', 'engine', 'settings', 'paths.js'));
const C = require(path.join(root, 'app', 'core', 'engine', 'run', 'context.js'));
const f = P.data('start-reason.json');
fs.mkdirSync(path.dirname(f), { recursive: true });
const note = (o) => fs.writeFileSync(f, typeof o === 'string' ? o : JSON.stringify(o));
const out = {};
note({ reason: 'restart', at: Date.now() - 9000 }); out.restart = C.startCause(P, { uptime: 50000 }); out.deleted = !fs.existsSync(f);
note({ reason: 'update', at: Date.now() - 9000 }); out.update = C.startCause(P, { uptime: 50000 });
note({ reason: 'watchdog', at: Date.now() - 2000 }); out.watchdog = C.startCause(P, { uptime: 50000 });
out.boot = C.startCause(P, { uptime: 90 });
out.unknown = C.startCause(P, { uptime: 50000 });
note({ reason: 'restart', at: Date.now() - 3600e3 }); out.stale = C.startCause(P, { uptime: 50000 }); out.staleDeleted = !fs.existsSync(f);
note({ reason: 'rm -rf everything; say hello', at: Date.now() }); out.odd = C.startCause(P, { uptime: 50000 });
note('not json at all'); out.broken = C.startCause(P, { uptime: 50000 });
// a restart.ps1 of Windows PowerShell writes its files with a mark in front
note('﻿' + JSON.stringify({ reason: 'restart', at: Date.now() })); out.bom = C.startCause(P, { uptime: 50000 });
(async () => {
  const J = C.create();
  const got = [];
  for (const e of ['exit', 'quit', 'shutdown']) J.on(e, (r) => got.push(e));
  J.on('shutdown', () => { throw new Error('one listener fails'); });
  out.first = J.shutdown('restart'); out.second = J.shutdown('again');
  out.flag = J.shuttingDown; out.got = got;
  await J.logFlush();
  const log = fs.readFileSync(P.LOG, 'utf8');
  out.stopping = (log.match(/stopping: [^\n]*/g) || []);
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the start's cause is read", False, (r.stderr or r.stdout)[-400:])
        return
    check("a restart leaves its reason, and the start reads it and deletes the note",
          o["restart"].startswith("restart") and o["deleted"] and o["update"].startswith("update") and o["watchdog"].startswith("watchdog"), str(o))
    check("no note, and Windows itself has just started: boot", o["boot"].startswith("boot"), o["boot"])
    check("no note, on a PC that has been up for hours: unknown, said as such", o["unknown"].startswith("unknown"), o["unknown"])
    check("a note from an hour ago is not this start's reason", o["stale"].startswith("unknown") and o["staleDeleted"], o["stale"])
    check("a note is a word from a short list, never a text to copy into the log",
          o["odd"].startswith("unknown") and "rm" not in o["odd"] and o["broken"].startswith("unknown") and o["bom"].startswith("restart"), str(o))
    check("a stop that was asked for is written down with its reason, once", o["stopping"] == ["stopping: restart"] and o["first"] is True and o["second"] is False, str(o["stopping"]))
    check("...and every part that listens for the end is told (nothing ever told them), even when one of them fails",
          o["flag"] is True and sorted(o["got"]) == ["exit", "quit", "shutdown"], str(o["got"]))
    main = open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8").read()
    check("the start line carries the cause", "started after: ${" in main and "startCause(P" in main, "")
    check("the app can be asked to stop (with the key of this run, like anything that steers it), and ends by itself if nobody ends it",
          "J.route('/shutdown'" in main and "J.shutdown(" in main and "taskkill" in main, "")
    ps = open(os.path.join(ROOT, "app", "core", "engine", "run", "restart.ps1"), encoding="utf-8-sig").read()
    check("restart.ps1 leaves the reason before it stops him, asks him to stop, and still ends every process as before",
          "start-reason.json" in ps and "$Reason" in ps and "/shutdown" in ps and "taskkill /F /T /PID $ep.pid" in ps
          and ps.find("start-reason.json") < ps.find("taskkill /F /T /PID $ep.pid"), "")
    check("...and never puts the key of the run on a command line", "NOTSKYNET_KEY" in ps and "-Detached" in ps
          and "$env:NOTSKYNET_KEY" not in ps.split("$cmd =")[1].split("\n")[0], "")
    hs = open(os.path.join(ROOT, "app", "core", "engine", "plugs", "harness.js"), encoding="utf-8").read()
    check("the session is closed with the app, and not started again", "J.on('shutdown'" in hs, "")
