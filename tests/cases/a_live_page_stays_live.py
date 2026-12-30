"""23 Dec 2026: a page of prices written to refresh every minute (<meta name="live">) kept its first figures on his
screen: only the old window's page and the orb's card were refreshed, and only a pop-up was redrawn when its file
changed. A page up on the stage or in a pop-up is refreshed too now, in place, and not while a full-screen app is in front:
a pop-up for a quarter of an hour, the stage as long as it is up (it stays there, and an old price looks like a new one). A refresh is not him showing something: the stage does not come over their windows. A
page they asked for is, even when it is up already. And once the screen is given back its panes are not on screen: what
is still in them is shown anew, and the orb's card gets its new figures."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from blank_pane_noticed import page  # noqa: E402
FRONT = r"""
async function test() {
  out.fronts = []; let v = 0;
  for (const [id, html, how] of [['a', 'one'], ['a', 'two', { refresh: true }], ['a', 'two', { resend: true }], ['a', 'two', { again: true }], ['a', 'three'], ['b', 'one']]) { await stage('full', id, html, ++v, how); out.fronts.push(fronts); await from('full', { t: 'ready' }); }
}
"""
JS = r"""
const fs = require('fs'), path = require('path'), cp = require('child_process'), DIR = process.argv[2], ROOT = process.argv[1];
let ran = 0, tick = null, ahead = 0; const now = Date.now, every = setInterval;
Date.now = () => now() + ahead;
global.setInterval = (f, ms) => { if (String(f).includes('liveRan')) tick = f; return every(f, 1e9); };
const page = (v, view = 'small') => `<meta name="live" content="quotes.py ACME 5d" data-every="60"><h1 data-view="${view}">Acme</h1><div class="stat" data-label="Price" data-value="${v}"></div>`;
cp.execFile = (exe, args, o, cb) => { ran += 1; fs.writeFileSync(path.join(DIR, args[args.length - 1]), page(100 + ran)); cb(null); };
const h = {}, sent = []; let stage = true, full = false;
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: {}, say: () => true,
  P: { DISPLAY: DIR, person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0 }, log: () => {},
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, ...a) => (h[e] || []).forEach((f) => f(...a)), send: () => {}, sendTo: (r, m) => sent.push([r, m]),
  hasRole: () => true, hasMain: () => false, fullScreenNow: () => full, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => Date.now(),
  route: () => {}, onMessage: () => {}, clients: [], openMain: () => {}, healer: { incident: () => {} }, brain: null, helpers: null, workers: null, tray: null, contextLine: () => '',
  abilities: { tool: (t) => (t === 'quotes.py' ? 'quotes.py' : null) }, stage: { shown: () => stage, up: () => stage } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const wait = (ms) => new Promise((r) => setTimeout(r, ms)), out = {};
const up = (role, t) => sent.filter(([r, m]) => r === role && m.t === t && m.open).map(([, m]) => m);
const later = async (min) => { const n = ran; ahead += min * 60e3; tick(); await wait(2100); return ran - n; };      // (what is being refreshed counts as an update for a second and a half)
(async () => {
  await wait(300);
  J.showNow('acme.html', page(100)); await wait(600);
  out.first = up('stage', 'stage').map((m) => [m.id, !!m.refresh]);
  out.ran = await later(2);
  const s = up('stage', 'stage'), last = s[s.length - 1]; out.stage = [s.length, last.id, /data-value="101"/.test(last.html), last.v > s[0].v, last.refresh === true];
  full = true; out.game = await later(2); full = false;
  out.after = await later(2); out.old = await later(15);
  // a mission's page, rewritten as it goes on: in place on the stage too
  J.showNow('mission-3.html', '<h1>Trip</h1><p>one of three</p>'); await wait(600);
  fs.writeFileSync(path.join(DIR, 'mission-3.html'), '<h1>Trip</h1><p>two of three</p>'); await wait(600);
  const m = up('stage', 'stage').pop(); out.mission = [m.id, /two of three/.test(m.html), m.refresh === true];
  // asked for: by voice (the app runs its tool: J.ownPage), then in an answer. Presented, wherever it is already up
  const trip = (n) => fs.writeFileSync(path.join(DIR, 'mission-3.html'), `<h1>Trip</h1><p>${n} of three</p>`), shown = () => { const x = up('stage', 'stage').pop(); return [/(\w+) of three/.exec(x.html)[1], !!x.refresh]; };
  await wait(1200); J.ownPage('mission-3.html'); trip('two'); await wait(600); out.byVoice = shown();
  J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); trip('three'); await wait(600); J.emit('reply:final'); J.s.turnOpen = false; out.inAnswer = shown();
  // the screen given back, with that page still in its pane: shown again, it is a pop-up
  stage = false; J.showNow('mission-3.html', '<h1 data-view="small">Trip</h1><p>done</p>'); await wait(600);
  out.back = up('popup', 'popup').map((x) => x.id);
  // the same with a page of prices, as the orb's card
  stage = true; J.showNow('acme.html', page(100)); await wait(600);
  stage = false; J.showNow('acme.html', page(100, 'card')); await wait(600);
  const before = J.cardState(); await later(2); const after = J.cardState();
  out.card = [before && before.stats[0].value, after && after.stats[0].value === String(100 + ran)];
  // a pop-up is refreshed the same way
  J.showNow('beta.html', page(100)); await wait(600);
  out.popRan = await later(2); const p = up('popup', 'popup').pop(); out.pop = [p.id, new RegExp(`data-value="${100 + ran}"`).test(p.html)];
  out.popOld = await later(15);
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT, tempfile.mkdtemp(prefix="assistant-live-")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the display ran", False, (r.stderr or r.stdout)[-400:]); return
    check("a live page comes up on the stage", o["first"] == [["acme.html", False]], str(o["first"]))
    check("...its tool runs again, and the new figures are sent in place, as a refresh", o["ran"] == 1 and o["stage"] == [2, "acme.html", True, True, True], f'{o["ran"]} {o["stage"]}')
    check("...not while a full-screen app is in front, and again after it", o["game"] == 0 and o["after"] == 1, f'{o["game"]} {o["after"]}')
    check("...and still after a quarter of an hour, as long as the page is up there", o["old"] == 1, str(o["old"]))
    check("a mission's page is kept current on the stage as it is in a pop-up", o["mission"] == ["mission-3.html", True, True], str(o["mission"]))
    check("...asked for by voice while it is up: presented, so the stage comes forward", o["byVoice"] == ["two", False], str(o["byVoice"]))
    check("...and so is one an answer has written", o["inAnswer"] == ["three", False], str(o["inAnswer"]))
    check("shown again after the screen was given back, it is a pop-up", o["back"] == ["mission-3.html"], str(o["back"]))
    check("the orb's card gets its new figures, with the same page left in a pane of the hidden stage", o["card"] == ["100", True], str(o["card"]))
    check("in a pop-up too", o["popRan"] == 1 and o["pop"] == ["beta.html", True], f'{o["popRan"]} {o["pop"]}')
    check("...and no longer once it has been up a quarter of an hour", o["popOld"] == 0, str(o["popOld"]))
    o, err = page(FRONT)
    check("a refresh does not bring the stage over their windows, nor does a page that is only sent again; what he shows does", bool(o) and o["fronts"] == [1, 1, 1, 1, 2, 3], str(o or err))
