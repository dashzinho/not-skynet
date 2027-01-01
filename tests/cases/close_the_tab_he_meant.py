"""16 Dec 2026, 19:35, his first evening with 0.21.0: he had two browser tabs opened for him and said "can you close
the first tab that you open?", then "close that out and do the brief", then "can you close the tab?". All three were
taken as "hide your own page", done in silence. A page of Assistant's was up the first time, nothing the next two, and
the conversation never saw any of the three ("I can't see the earlier requests you mention").

Now: "hide" with nothing of Assistant's showing is a request for the conversation, which has the tools to close a tab;
a tab told apart as the first, the second, the last or by a site's name is a browser's tab; and "close that and do
the brief" asks for more than closing."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const I = require('./app/core/mind/intents.js');
const out = {}, kind = (t) => { const r = I.localIntent(t); return r ? (r.display || 'local') : 'mind'; };
out.browser = ['Can you close the first tab that you open?', 'close the first Amazon tab', 'close the second tab', 'Close the last tab you opened', 'close the amazon.fr tab', 'close the other tab'].map(kind);
out.more = ['Yeah, close that out and do the brief.', 'close it and give me the briefing', 'close that and then read it to me'].map(kind);
out.own = ['Can you close the tab?', 'close it', 'Close the window.', 'Okay, so can you close the tab now, like the Assistant app that you open? Close it, please.', 'close the page', 'hide your screen'].map(kind);
// the instant action itself: with something showing it is hidden in silence; with nothing, the conversation is asked
function world(showing) {
  const c = { sent: [], cmds: [], said: [] };
  const J = { L: {}, P: { PY: 'python' }, abilities: { tool: () => null }, brain: { logTurn() {} }, skynet: { on: () => false, closePage: () => false }, log() {}, say: (t) => c.said.push(t), sendRequest: (t) => c.sent.push(t),
    displayCommand: (cmd) => { c.cmds.push(cmd); return cmd === 'hide?' ? showing : true; } };
  require('./app/core/mind/local-actions.js')(J); c.J = J; return c;
}
let c = world(true); c.J.runLocal({ display: 'hide' }, 'Can you close the tab?'); out.shown = { sent: c.sent, cmds: c.cmds, said: c.said };
c = world(false); c.J.runLocal({ display: 'hide' }, 'Can you close the tab?'); out.nothing = { sent: c.sent, cmds: c.cmds, said: c.said };
console.log(JSON.stringify(out));
"""

DISPLAY = r"""
const ROOT = process.argv[1], routes = {}, asked = [], on = {};
let brain = [];
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: { stage: false, popups: true }, say: () => true,
  P: { DISPLAY: process.argv[2], person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0 }, log: () => {}, on: (e, f) => { const was = on[e]; on[e] = (x) => { if (was) was(x); f(x); }; }, emit: () => {}, send: () => {}, sendTo: () => {},
  hasRole: () => false, hasMain: () => false, fullScreenNow: () => false, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0, route: (p, f) => { routes[p] = f; }, onMessage: () => {}, clients: [], openMain: () => {},
  healer: { incident: () => {} }, brain: null, helpers: null, workers: null, tray: null, contextLine: () => '', stage: { shown: () => false, up: () => false },
  skynet: { state: () => ({ pages: brain }), closePage: () => { if (!brain.length) return false; asked.push('pageoff'); return true; } } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const close = () => { let said = ''; routes['/dcmd']({}, { writeHead: () => ({ end: (t) => { said = t; } }) }, new URL('http://x/dcmd?c=close')); return said; };
const out = { none: close(), up: [J.pageUp()] };
brain = ['Boats']; out.brain = [close(), asked.length];
J.showNow('page-1.html', '<h1>Report</h1><p>text</p>');
setTimeout(() => { out.up.push(J.pageUp()); out.both = [close(), asked.length];
  // somebody is heard: the page of an answer goes, any other stays, and one they ask for while the company is there stays too
  const wait = (ms) => new Promise((r) => setTimeout(r, ms)); let here = false; J.companyHere = () => here;
  (async () => { out.company = []; for (const f of ['answer.html', 'page-2.html']) { here = false; J.showNow(f, `<h1>The ${f} lamps</h1><p>text</p>`); await wait(700); const up = J.pageUp(); here = true; await wait(700); out.company.push([up, J.pageUp()]); }
    close(); on.request({}); J.showNow('answer.html', '<h1>The kites</h1><p>text</p>'); await wait(1000); out.company.push(J.pageUp());
    // ...but one they asked for before is not put up in front of them
    close(); here = false; await wait(400); on.request({}); await wait(50); here = true; await wait(400); J.showNow('answer.html', '<h1>The lamps</h1><p>text</p>'); await wait(1000); out.company.push(J.pageUp()); console.log(JSON.stringify(out)); process.exit(0); })(); }, 700);
"""


def run(check):
    r = subprocess.run(["node", "-e", DISPLAY, ROOT, tempfile.mkdtemp(prefix="assistant-close-")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the display ran", False, (r.stderr or r.stdout)[-500:]); return
    # (24 Dec 2026: "close that node" was answered "Closed", and the brain's page was still open)
    check("asked to close with nothing open, his tool says so", o["none"] == "nothing to do", str(o))
    check("a page of his that is up is known to be up (what is ready asks before it takes its place)", o["up"] == [False, True], str(o["up"]))
    check("...with only a page of the brain open it is that one that closes", o["brain"] == ["done", 1], str(o))
    check("...with one of his own as well, his closes, and what stays open is said", "Still open" in o["both"][0] and "Boats" in o["both"][0] and o["both"][1] == 1, str(o))
    check("the page of an answer closes when somebody else is heard; another page stays, and so does what they ask for after that, not what they had asked for before", o["company"] == [[True, False], [True, True], True, False], str(o["company"]))
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-500:]); return
    check("a tab told apart as first, second, last, other or by a site is a browser's: for the conversation", o["browser"] == ["mind"] * 6, str(o["browser"]))
    check("closing and something more is for the conversation", o["more"] == ["mind"] * 3, str(o["more"]))
    check("his own page is still closed at once by the words he has always used", o["own"] == ["hide"] * 6, str(o["own"]))
    check("with a page of his showing it is hidden, and nothing is sent", o["shown"] == {"sent": [], "cmds": ["hide?"], "said": []}, str(o["shown"]))
    check("with nothing showing, his words go to the conversation", o["nothing"]["sent"] == ["Can you close the tab?"] and o["nothing"]["cmds"] == ["hide?"], str(o["nothing"]))
