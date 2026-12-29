"""26 Dec 2026, a week of his own logs: with "idleAfter" set to five minutes, three of fifteen first requests after a
rest took 7.3 to 7.8 s to be answered and began in the stand-in voice. After those five minutes both heavy parts
were told to rest: the natural voice (three gigabytes of the graphics card, which a game needs) and the model that
hears a request, which then had to come back before the words could be read.
The two now rest at different times: the natural voice after "idleAfter" minutes, as set; the hearing never before
fifteen. With the default (fifteen) nothing changes, both rest together; "go to sleep" still rests both at once; a
request wakes both."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

IDLE = r"""const path = require('path');
const { mock } = require('node:test');
const root = process.argv[1];
function world(settings) {
  mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 11, 26, 10, 0).getTime() });
  const hs = {}, ear = [], voice = [], logs = [], t0 = Date.now();
  const at = () => Math.round((Date.now() - t0) / 60e3);
  const J = { settings, s: { thinking: false, turnOpen: false }, P: { data: (...p) => path.join(root, 'no-such-folder', ...p) }, log: (m) => logs.push(`${at()}: ${m}`),
    on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { (hs[e] || []).forEach((f) => f(a)); },
    tellEar: (c) => /^asleep/.test(c) || ear.push(`${at()}: ${c}`), ttsWrite: (o) => voice.push(`${at()}: ${o.op} ${o.on ? 1 : 0}`), isSpeaking: () => false };
  require(path.join(root, 'app/core/engine/run/idle.js'))(J);
  const min = (n) => { for (let i = 0; i < n * 3; i++) mock.timers.tick(20e3); };
  return { J, ear, voice, logs, min, done: () => mock.timers.reset() };
}
const out = {};
let w = world({ idleAfter: 5 }); w.min(40);
out.five = { ear: w.ear.slice(), voice: w.voice.slice(), logs: w.logs.slice() };
w.J.emit('request');
out.fiveWoken = { ear: w.ear.slice(1), voice: w.voice.slice(1), on: w.J.idleMode.on() };
w.min(7); w.J.emit('request');                    // the voice rested again, the hearing had not
out.fiveAgain = { ear: w.ear.slice(2), voice: w.voice.slice(2) };
w.done();
w = world({}); w.min(40);
out.usual = { ear: w.ear, voice: w.voice, logs: w.logs.length }; w.done();
w = world({ idleAfter: 30 }); w.min(40);
out.thirty = { ear: w.ear, voice: w.voice }; w.done();
w = world({ idleAfter: 0 }); w.min(60);
out.never = { ear: w.ear, voice: w.voice }; w.done();
w = world({ idleAfter: 5 }); w.J.idleMode.sleep(); w.min(1);
out.asked = { ear: w.ear, voice: w.voice }; w.done();
console.log(JSON.stringify(out));
process.exit(0);
"""

def node(check, what, js, *args):
    r = subprocess.run(["node", "-e", js, ROOT, *args], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check(what, False, (r.stderr or r.stdout)[-500:])
        return None


def run(check):
    o = node(check, "the idle mode runs with a clock of the test's own", IDLE)
    if o:
        x = o["five"]
        check("set to five minutes, the natural voice rests after five", x["voice"] == ["5: idle 1"], str(x["voice"]))
        check("...and the model that hears a request not before fifteen", x["ear"] == ["15: idle 1"], str(x["ear"]))
        check("...each said in the log once", len(x["logs"]) == 2 and "natural voice" in x["logs"][0] and "hearing" in x["logs"][1], str(x["logs"]))
        x = o["fiveWoken"]
        check("a request wakes both", x["ear"] == ["40: idle 0"] and x["voice"] == ["40: idle 0"] and x["on"] is False, str(x))
        x = o["fiveAgain"]
        check("seven minutes on only the voice had rested, and only it is woken", x["voice"] == ["45: idle 1", "47: idle 0"] and x["ear"] == [], str(x))
        x = o["usual"]
        check("with the usual fifteen minutes both rest together, as before", x["voice"] == ["15: idle 1"] and x["ear"] == ["15: idle 1"] and x["logs"] == 1, str(x))
        x = o["thirty"]
        check("set to longer than fifteen, both at that time", x["voice"] == ["30: idle 1"] and x["ear"] == ["30: idle 1"], str(x))
        check("set to never, neither", o["never"] == {"ear": [], "voice": []}, str(o["never"]))
        x = o["asked"]
        check("asked to sleep, both at once", x["voice"] == ["0: idle 1"] and x["ear"] == ["0: idle 1"], str(x))
