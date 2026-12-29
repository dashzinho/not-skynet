"""23 Dec 2026: with his screen turned off in the settings and a game in front, an answer with a page started the
browser window, over the game on a PC with one screen: no pop-up may open there, and the window was what was left. The
same happened while the pop-ups' own window was still starting. Such a page is the orb's card now (seen when they
leave the game, "show me" opens it). The window opens by itself only for who turned off both his screen and the
pop-ups, and never over a full-screen app."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const DIR = process.argv[2], ROOT = process.argv[1];
const h = {}, sent = [], settings = { stage: false }; let full = false, host = true, opened = 0;
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings, say: () => true,
  P: { DISPLAY: DIR, person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0 }, log: () => {},
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, ...a) => (h[e] || []).forEach((f) => f(...a)), send: () => {}, sendTo: (r, m) => sent.push([r, m]),
  hasRole: (r) => r === 'popup' && host, hasMain: () => false, fullScreenNow: () => full, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0,
  route: () => {}, onMessage: () => {}, clients: [], openMain: () => { opened += 1; }, healer: { incident: () => {} }, brain: null, helpers: null, workers: null, tray: null, contextLine: () => '',
  stage: { shown: () => false, up: () => false } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const wait = (ms) => new Promise((r) => setTimeout(r, ms)), out = {};
let n = 0;
async function put(name, o) {
  settings.popups = o.popups; full = !!o.full; host = o.host !== false; opened = 0; sent.length = 0;
  J.showNow(`page-${++n}.html`, '<h1 data-view="popup">Report</h1><p>text</p>'); await wait(600);
  out[name] = opened ? 'window' : sent.some(([r, m]) => r === 'popup' && m.t === 'popup' && m.open) ? 'pop-up' : J.cardState() ? 'card' : 'nothing';
  J.displayCommand('hide');
}
(async () => {
  await wait(300);
  await put('popups', { popups: true });
  await put('popups, game', { popups: true, full: true });
  await put('popups, host starting', { popups: true, host: false });
  await put('neither', { popups: false });
  await put('neither, game', { popups: false, full: true });
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT, tempfile.mkdtemp(prefix="assistant-nowindow-")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the display ran", False, (r.stderr or r.stdout)[-400:]); return
    check("his screen off, pop-ups on: a pop-up", o["popups"] == "pop-up", str(o))
    check("...with a game in front: the orb's card, never the window", o["popups, game"] == "card", str(o))
    check("...while the pop-ups' window is still starting: the card too", o["popups, host starting"] == "card", str(o))
    check("both turned off: the window, as they chose", o["neither"] == "window", str(o))
    check("...but not over a game", o["neither, game"] == "card", str(o))
