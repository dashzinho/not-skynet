"""14 Dec 2026: several things at once. In the week before, of 26 results put in the queue 5 were presented: one helper
that kept reporting was queued anew each time (eight entries for one name) and three real results left because "the
queue is full"; fifteen requests were made behind a running turn and heard nothing for 16 s at the median; and the
first word (mind/front.js) was only asked for once the request had ended, though the words were known a pause earlier.
Here: the same helper or worker reporting again replaces its entry; what they said while he was busy is acknowledged
at once; the listener hands over the early words and the first word is got ready on them, and said by nobody else."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const hs = {}, said = [], logs = [];
const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: true, turnOpenAt: Date.now(), thinking: true, lastUserText: '' },
  log: (m) => logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
  say: (t) => { said.push(t); return true; }, isSpeaking: () => false, isMuted: () => false,
  lastSayAt: () => 0, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {},
  walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), harness: null,
  brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
  pageTitle: () => '', pageNarrated: () => false, takeHeldAlone: () => [], holdPages: () => {}, presentPage: () => true,
  helpers: { scan: () => {}, list: () => [] } };
require(path.join(root, 'app/core/mind/replies.js'))(J);
require(path.join(root, 'app/core/mind/tray.js'))(J);
const out = {};
J.tray.result({ name: 'Flight search', text: 'The flight search is half way: four of nine routes are priced so far and the cheapest is on the Tuesday.', worker: 7 });
J.tray.result({ name: 'Flight search', text: 'The flight search is done: nine routes priced, the cheapest is on the Tuesday and the page has them all.', worker: 7 });
J.tray.result({ name: 'Tax letter', text: 'The tax letter is drafted: two pages, with the three figures you gave and the deadline in its first line.', worker: 8 });
out.names = J.tray.list().map((i) => i.name); out.text = (J.tray.list().find((i) => /Flight/.test(i.name)) || {}).text || '';
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the queue runs", False, (r.stderr or r.stdout)[-400:])
        return
    check("the same worker reporting again is one entry, the newer", len(o["names"]) == 2 and "done" in o["text"], str(o))
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    tray, req, ear, lis, front = src("app", "core", "mind", "tray.js"), src("app", "core", "mind", "requests.js"), src("app", "features", "ears", "ear.js"), src("app", "features", "ears", "listener.py"), src("app", "core", "mind", "front.js")
    check("the rest of a cut answer leaves the queue before a result", "find((i) => i.cut && !isOpen(i)) ||" in tray)
    check("what is said behind a running turn is acknowledged at once", "J.say(L.ack('noted', text), { interrupt: false })" in req and "J.s.turnOpen && Date.now() - J.s.turnOpenAt < 15 * 60e3" in req)
    ph = json.loads(src("app", "features", "voice", "phrases.json"))
    check("there are words for it in every language", all(len(ph[k].get("noted", [])) >= 2 for k in ph if not k.startswith("_")))
    check("the listener hands over the early words, three or more", 'emit("early", text=t)' in lis and "len(t.split()) >= 3" in lis)
    check("the first word is got ready on them", "m.e === 'early' && J.front" in ear and "function prepare(text)" in front)
    # prepare() never speaks: the only J.say of the module is in bridge()
    check("only a request that was made is ever spoken to", front.count("J.say(") == 1 and front.index("J.say(") > front.index("function bridge("))
