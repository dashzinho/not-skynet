"""26 Dec 2026: "take the screen" worked and "Computer, take the screen" did nothing; the conversation had no command to put
its own screen away, take it back or fill it; and it said "closed" of things that were still there. Now the two commands for
the screen (screen/pages.py, app/features/abilities/pc/skynet.py) do what a person can, look afterwards, and print what is there."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const ROOT = process.argv[1], routes = {}, on = {}, shown = []; process.chdir(ROOT);
const I = require(ROOT + '/app/core/mind/intents.js'), out = {};
out.said = ['Computer, take the screen.', 'Computer, you can take over the screen again.', 'No I said take back the screen', 'I said close it', 'Take the screen'].map((s) => I.localIntent(s));
out.mind = ['I said no', 'I said I would call my brother', 'computer science is hard', 'No'].map((s) => I.localIntent(s));
let up = true, stuck = false, wins = ['"Budget"', 'terminal "Claude"'], answers = true, brainPages = [];
const J = { P: { data: (f) => process.argv[2] + '/' + f, readJson: (f, d) => (String(f).endsWith('docked.json') ? [{ name: 'Chrome' }] : d), writeJson() {}, ABILITIES: 'x', fwd: (x) => x, PY: 'py' }, settings: {}, abilities: { tool: () => null },
  stage: { shown: () => up, show: (v) => { up = v; shown.push(v); } }, log() {}, say() {}, on() {}, emit() {}, onConnect() {}, hasRole: () => true, onMessage: (t, f) => { on[t] = f; }, route: (p, f) => { routes[p] = f; },
  sendTo: (_, m) => { if (m.t !== 'screen' || !m.n || !answers) return; const r = { n: m.n, ok: true };
    if (m.do === 'look') Object.assign(r, { on: wins, behind: ['"Old"'] }); if (m.do === 'size' && !wins.length) r.ok = false;
    setTimeout(() => on.screendone(r, { role: 'stage' }), 1); } };
require(ROOT + '/app/features/screen/skynet.js')(J);
const call = (p, q, h = routes) => new Promise((done) => h[p]({}, { writeHead: () => ({ end: done }) }, new URL('http://x' + p + '?' + q)));
// the display, with the same screen
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: { stage: false, popups: true }, say: () => true, P: { DISPLAY: process.argv[2], person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: {}, clients: [],
  log() {}, on() {}, emit() {}, send() {}, sendTo() {}, onMessage() {}, hasRole: () => false, hasMain: () => false, fullScreenNow: () => false, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0, contextLine: () => '', route: (p, f) => { routes[p] = f; }, stage: { shown: () => false, up: () => false },
  skynet: { ...J.skynet, state: () => ({ pages: brainPages }), closePage: () => { if (!brainPages.length) return false; if (!stuck) wins = wins.filter((w) => !w.includes('Budget')); return true; } } };
require(ROOT + '/app/features/screen/display.js')(new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } }));
(async () => {
  out.hide = JSON.parse(await call('/skynet', 'do=hide')); out.show = JSON.parse(await call('/skynet', 'do=show')); out.shown = shown;
  out.full = JSON.parse(await call('/skynet', 'do=full'));
  out.none = await call('/dcmd', 'c=close'); brainPages = ['Budget']; stuck = true; out.stuck = await call('/dcmd', 'c=close'); stuck = false; out.closed = await call('/dcmd', 'c=close');
  out.find = await call('/dcmd', 'c=find&arg=nothing'); wins = []; out.nofull = JSON.parse(await call('/skynet', 'do=full'));
  J.settings.stage = false; out.off = JSON.parse(await call('/skynet', 'do=show')); J.settings.stage = true;
  answers = false; out.silent = await J.skynet.seen(1); console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT.replace("\\", "/"), tempfile.mkdtemp(prefix="assistant-own-").replace("\\", "/")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the screen's commands ran", False, (r.stderr or r.stdout)[-600:]); return
    s = o["said"]
    check("a name in front, or \"I said\", does not lose a command said to the screen", s[0] == s[1] == s[2] == s[4] == {"stage": True} and s[3] == {"display": "hide"}, str(s))
    check("...and what is no command stays for the mind", not any((x or {}).get("stage") or (x or {}).get("display") for x in o["mind"]), str(o["mind"]))
    check("the screen can be put away and taken back by the conversation, and it says how it stands", o["shown"] == [False, True] and "put away" in o["hide"]["seen"] and "Budget" in o["show"]["seen"], str(o))
    check("what is there is named: pages, terminals, docked apps, and what is out of sight", all(x in o["full"]["seen"] for x in ("'Budget'", "terminal 'Claude'", "Chrome (docked)", "out of sight: 'Old'")), str(o["full"]))
    check("closing says what is gone, by name", o["closed"].startswith("closed: 'Budget'") and "Chrome (docked)" in o["closed"], o["closed"])
    check("...and never closed of what is still there", o["stuck"].startswith("NOT closed: it is still there") and "'Budget'" in o["stuck"] and o["none"].startswith("NOT closed"), str([o["stuck"], o["none"]]))
    check("a page it does not find, nothing to make bigger, a screen that is off: said as it is", o["find"].startswith("NOT done") and not o["nofull"]["ok"] and "nothing open" in o["nofull"]["say"] and "off in settings" in o["off"]["say"], str(o))
    check("a screen that does not answer is not guessed at", "did not answer" in o["silent"], o["silent"])
