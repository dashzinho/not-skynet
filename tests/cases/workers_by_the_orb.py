"""14 Dec 2026, a week of use reviewed: what is at work is shown by the orb, but only the helpers of his own session.
A job in a session of its own (mind/workers.js) ran for twenty minutes with nothing by the orb to say so. Now the jobs
at work are listed with the helpers, three in all, and one waiting its turn says so."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const DIR = process.argv[2], ROOT = process.argv[1];
const h = {}; let helpers = [], workers = [];
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: {}, say: () => true,
  P: { DISPLAY: DIR, person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0 }, log: () => {},
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: () => {}, send: () => {}, sendTo: () => {},
  hasRole: () => true, hasMain: () => false, fullScreenNow: () => false, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0, lastSpoken: () => '', status: () => '',
  route: () => {}, onMessage: () => {}, clients: [], openMain: () => {}, healer: { incident: () => {} }, brain: null, tray: null, pendingAsk: null, contextLine: () => '', stage: { shown: () => false },
  helpers: { list: () => helpers }, workers: { rows: () => workers } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const now = Date.now(), min = 60000, out = {};
const H = (what, mins) => ({ what, state: 'working', started: now - mins * min, lastAt: now, step: 'reading', steps: [] });
// nothing but jobs of their own: one at work, one waiting its turn
workers = [{ what: 'Flight comparison', state: 'working', started: now - 20 * min, step: 'Reading the fares' }, { what: 'Tax summary', state: 'waiting', started: now - 2 * min, step: '' }];
out.alone = J.captions().bg;
// with his helpers: three in all, those at work before one that waits
helpers = [H('Mail check', 3), H('Price watch', 1)];
out.mixed = J.captions().bg;
// no jobs, or an app without them: as before
workers = []; out.none = J.captions().bg.map((x) => x.what);
base.workers = null; out.without = J.captions().bg.map((x) => x.what);
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-captions-")
    r = subprocess.run(["node", "-e", JS, ROOT, d], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the captions ran", False, (r.stderr or r.stdout)[-400:]); return
    a = {x["what"]: x for x in o["alone"]}
    check("a job at work in a session of its own is by the orb, with its step and its minutes",
          a.get("Flight comparison", {}).get("state") == "working" and a["Flight comparison"].get("step") == "Reading the fares" and a["Flight comparison"].get("mins") == 20, json.dumps(o["alone"]))
    check("one waiting its turn says so", a.get("Tax summary", {}).get("state") == "waiting" and "turn" in a["Tax summary"].get("step", "").lower(), json.dumps(o["alone"]))
    names = [x["what"] for x in o["mixed"]]
    check("with his helpers: three in all, what is at work first", len(names) == 3 and "Flight comparison" in names and "Tax summary" not in names and {"Mail check", "Price watch"} <= set(names), str(names))
    check("no jobs (or none in this app): the helpers as before", o["none"] == o["without"] and set(o["none"]) == {"Mail check", "Price watch"}, f'{o["none"]} {o["without"]}')
