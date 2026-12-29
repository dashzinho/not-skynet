"""22 Nov 2026 (Assistant's own fix, merged with this test): the "Waking up" floater is a moment, not a page to keep,
but it stayed up when he was still speaking 8 seconds after the answer (the one check found him talking and never
looked again). Now it looks again every few seconds and closes it once he has finished, and gives up waiting after
about a minute and a half, never closing it while he is mid-sentence before that."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const ev = {}, timers = [], hides = [];
let now = 0, speaking = true, page = 'waking-up.html';
global.setTimeout = (f, ms) => { timers.push({ at: now + ms, f }); return timers.length; };
global.setInterval = () => 0;
const J = new Proxy({
  on: (e, f) => { (ev[e] = ev[e] || []).push(f); }, emit: (e, x) => (ev[e] || []).forEach((f) => f(x)),
  log() {}, settings: {}, isSpeaking: () => speaking, popupPage: () => page,
  displayCommand: (c) => { if (c === 'hide') { hides.push(now); page = null; } },
  P: new Proxy({ profile: () => ({}), data: (...p) => require('path').join(require('os').tmpdir(), ...p) }, { get: (t, k) => t[k] || ((...a) => '') }),
}, { get: (t, k) => (k in t ? t[k] : () => undefined) });
function run(ms) { const end = now + ms; for (;;) { timers.sort((a, b) => a.at - b.at); const t = timers[0]; if (!t || t.at > end) break; timers.shift(); now = t.at; t.f(); } now = end; }
require('./app/features/presence/awaken.js')(J);
timers.length = 0;
J.emit('turn:end');
run(20000);
const whileSpeaking = hides.length;
speaking = false;
run(6000);
const afterDone = hides.length ? hides[0] : null;
// a second time: he talks for ever, it still goes in the end
page = 'waking-up.html'; speaking = true; hides.length = 0;
J.emit('turn:end'); run(200000);
console.log(JSON.stringify({ whileSpeaking, afterDone, gaveUp: hides.length > 0 }));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the wake-up floater logic ran", False, (r.stderr or r.stdout)[-400:])
        return
    check("it is not closed while he is still speaking", o["whileSpeaking"] == 0, str(o))
    check("it closes within a few seconds of him finishing", o["afterDone"] is not None and o["afterDone"] <= 26000, str(o))
    check("it gives up waiting and closes in the end, even if he keeps talking", o["gaveUp"], str(o))
