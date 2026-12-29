"""15 Dec 2026, a week of logs: the first word (mind/front.js) wrote nothing when it came up (its session is only
named with its first request), counted itself ready the moment it was spawned, and after three quick failures stayed
off until the app was started again, with one line in the log and nothing in his self-check. Now: "front: ready
(model)" once its process has stayed up two seconds (no request is sent to find out: that would be a model call per
start); off, it is tried again about hourly, one start per try; and the self-check says "first word is off"."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1];
// a clock of the test's own: nothing here waits
let now = Date.parse('2027-01-15T10:00:00Z'), seq = 0; const timers = new Map();
Date.now = () => now;
global.setTimeout = (f, ms) => { const id = ++seq; timers.set(id, { at: now + Math.max(0, ms || 0), f }); return { id, unref() {} }; };
global.clearTimeout = (t) => { if (t) timers.delete(t.id); };
function advance(ms) {
  const end = now + ms;
  for (;;) {
    let next = null, nid = 0;
    for (const [id, t] of timers) if (t.at <= end && (!next || t.at < next.at)) { next = t; nid = id; }
    if (!next) break;
    now = Math.max(now, next.at); timers.delete(nid); next.f();
  }
  now = end;
}
const F = require(path.join(root, 'app', 'core', 'mind', 'front.js'));
function world(dies) {
  const w = { spawned: 0, logs: [], dies };
  w.spawn = () => {
    const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0;
    p.stdin = { writable: true, destroyed: false, end() {}, write() { return true; } };
    w.spawned++;
    if (w.dies) setTimeout(() => p.emit('exit', 1), 50);
    return p;
  };
  w.f = new F.Front({ exe: 'x', model: 'haiku', env: {}, cwd: '.', log: (m) => w.logs.push(m), spawn: w.spawn });
  return w;
}
const out = {};
// it comes up and stays up
let w = world(false); w.f.start();
advance(1000); out.early = w.logs.filter((l) => /front: ready/.test(l)).length;
advance(1500); out.ready = w.logs.filter((l) => /front: ready/.test(l)); out.readyFlag = w.f.ready;
// it ends as it starts, three times running: off, said so, and tried again about hourly, one start per try
w = world(true); w.f.start();
advance(120e3); out.off = w.f.off; out.starts = w.spawned; out.offLog = w.logs.filter((l) => /hour/.test(l)).length;
out.neverReady = w.logs.filter((l) => /front: ready/.test(l)).length;
advance(30 * 60e3); out.halfHour = w.spawned;
advance(40 * 60e3); out.hourLater = w.spawned; out.offAgain = w.f.off;
advance(5 * 3600e3); out.sixHours = w.spawned;
// ...and it is back the day its program works again
w.dies = false; advance(3600e3); out.back = [w.f.off, !!(w.f.s && w.f.s.alive()), w.logs.filter((l) => /front: ready/.test(l)).length];
// stopped with the app: no try afterwards
w = world(true); w.f.start(); advance(120e3); const n = w.spawned; w.f.stop(); advance(3 * 3600e3); out.stopped = w.spawned - n;
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the first word runs with a session of the test's own", False, (r.stderr or r.stdout)[-400:])
        return
    check("the log says when the first word is up, with its model, once its process has stayed up two seconds",
          o["early"] == 0 and len(o["ready"]) == 1 and "haiku" in o["ready"][0] and o["readyFlag"] is True, str(o["ready"]))
    check("one that ends as it starts is never called ready, and after three starts it is off and says so",
          o["off"] is True and o["starts"] == 3 and o["offLog"] >= 1 and o["neverReady"] == 0, str(o))
    check("off is not for good: about an hour later it is tried again", o["halfHour"] == 3 and o["hourLater"] == 4, str(o))
    check("...one start per try, never a fast loop (six starts in six hours at most)", o["offAgain"] is True and o["sixHours"] <= 3 + 7, str(o))
    check("...and it is back when its program works again", o["back"][0] is False and o["back"][1] is True and o["back"][2] == 1, str(o["back"]))
    check("stopped with the app, it is not tried again", o["stopped"] == 0, str(o["stopped"]))
    pr = open(os.path.join(ROOT, "app", "features", "presence", "presence.js"), encoding="utf-8").read()
    check("his self-check says when the first word is off", "first word is off" in pr and "J.front.state().off" in pr, "")
    fr = open(os.path.join(ROOT, "app", "core", "mind", "front.js"), encoding="utf-8").read()
    check("no request is sent only to see whether it works (a model call per start)", "front: ready (" in fr and "s.alive()" in fr, "")
