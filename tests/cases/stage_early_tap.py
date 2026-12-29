"""22 Dec 2026: what is planned while he is still speaking (mind/pilot.js prepare, 0.45.0) was never measured live: the
screen benchmark asks by a tap, and the ears' "early" words come only from his voice. A tap of its own, "stageearly",
hands words to the pilot as the ears would at a pause. Only while muted (the benchmark's own condition), never a
request: it asks nothing in his name and does nothing; the request is the tap that follows."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const DIR = process.argv[2], ROOT = process.argv[1];
const h = {}, msgs = {}, submitted = [], prepared = [];
let muted = false;
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: {}, say: () => true,
  P: { DISPLAY: DIR, person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0 }, log: () => {},
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, ...a) => (h[e] || []).forEach((f) => f(...a)), send: () => {}, sendTo: () => {},
  hasRole: () => true, hasMain: () => false, fullScreenNow: () => false, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0,
  route: () => {}, onMessage: (t, f) => { msgs[t] = f; }, clients: [], openMain: () => {}, healer: { incident: () => {} },
  brain: null, contextLine: () => '', submit: (t) => submitted.push(t), stage: { shown: () => true },
  isMuted: () => muted, pilot: { prepare: (t) => prepared.push(t) } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const out = {};
(async () => {
  out.has = typeof msgs.stageearly === 'function';
  if (out.has) {
    msgs.stageearly({ text: 'press the Bold button' }); out.unmuted = prepared.slice();
    muted = true; msgs.stageearly({ text: '  press the Bold button ' }); msgs.stageearly({ text: 42 }); msgs.stageearly({ text: '   ' });
    out.muted = prepared.slice(); out.submitted = submitted.slice();
  }
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-early-tap-")
    r = subprocess.run(["node", "-e", JS, ROOT, d], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the stage ran", False, (r.stderr or r.stdout)[-400:]); return
    check("there is a tap for words heard at a pause", o["has"] is True)
    if not o["has"]:
        return
    check("not muted: it hands nothing on", o["unmuted"] == [], str(o["unmuted"]))
    check("muted: the words go to the pilot as the ears would give them, and nothing else", o["muted"] == ["press the Bold button"], str(o["muted"]))
    check("it is never a request: nothing is asked in his name", o["submitted"] == [], str(o["submitted"]))
