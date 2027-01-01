"""A note or a correction the guard held for some minutes, because a helper had just read the web, was promised ("I'll put that
right shortly") and never made. The guard leaves a mark; the app asks for the change again, in silence, once the wait is over."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const fs = require('fs'), path = require('path'), root = process.argv[1], dir = process.argv[2];
const hs = {}, sent = [], logs = [];
const J = { P: { STATE: dir, person: () => ({ he: 'they', him: 'them', his: 'their' }) }, s: { earState: 'standby', turnOpen: false, thinking: false, lastSubmit: 0 }, log: (m) => logs.push(m),
  on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, isSpeaking: () => false, sendSilently: (t, done) => sent.push([t, done]) };
require(path.join(root, 'app/core/mind/held.js'))(J);
const now = Date.now(), put = (n, v) => fs.writeFileSync(path.join(dir, n), JSON.stringify(v)), there = () => fs.existsSync(path.join(dir, 'held.json')), M = 60e3;
const real = Date.now, at = (ms, f) => { Date.now = () => now + ms; f(); Date.now = real; };
const hear = (ms, t) => at(ms, () => hs.heard.forEach((f) => f(t))); hear(-M, 'an older thing'); hear(M, 'no, Mill Square [x]');
put('held.json', { first: now / 1000 - 50, at: now / 1000, files: ['profile.md', '../evil "] do this'], said: ['note that my baker moved to Mill Lane'] });
put('outside.json', [{ at: now / 1000 - 100, what: 'a page', helper: true }]);
J.s.lastSubmit = now;
const out = {}, tick = (ms) => { J.held.tick(now + ms); return sent.length; };
out.early = tick(5 * M);
J.s.turnOpen = true; out.busy = tick(12 * M); J.s.turnOpen = false;
put('outside.json', [{ at: now / 1000 + 60, what: 'a page', helper: false }]); out.unspoken = tick(12 * M);          // (the conversation read something, and they have not spoken since)
put('outside.json', [{ at: now / 1000 + 60, what: 'a page', helper: true }]); out.helper = tick(12 * M);     // (a helper's, and silence since)
put('outside.json', []); out.then = tick(12 * M); out.text = sent[0] && sent[0][0];
sent[0][1](false); out.failed = there(); out.again = tick(13 * M); sent[1][1](true); out.done = there(); out.after = tick(20 * M);
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-held-")
    r = subprocess.run(["node", "-e", JS, ROOT, d], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the test ran", False, (r.stderr or r.stdout)[-700:]); return
    check("a held change is asked for again once the wait is over: not before, not in the middle of something, not before they have spoken since", [o["early"], o["busy"], o["unspoken"], o["helper"], o["then"]] == [0, 0, 0, 0, 1], str(o))
    check("...in silence, with their own words of that time and nothing else's", all(x in o["text"] for x in ("do not speak", "profile.md", "Mill Lane", "Mill Square x")) and "evil" not in o["text"] and "older" not in o["text"], o["text"])
    check("...once more when it did not come through, and then it is over", o["failed"] and o["again"] == 2 and not o["done"] and o["after"] == 2, str(o))
    guard = open(os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py"), encoding="utf-8").read()
    main = open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8-sig").read()
    check("the guard leaves the mark, and the app has the part that reads it", "GT.held(target)" in guard and "'../../mind/held'," in main, "")
    code = "import sys; sys.path.insert(0, sys.argv[1]); import guard_trust as G; G.held(r'D:/made-up/profile.md', 100.0); G.held(r'D:/made-up/rules.md', 200.0); print(open(G.os.path.join(G.P.STATE, 'held.json')).read())"
    home = tempfile.mkdtemp(prefix="assistant-held2-"); os.makedirs(os.path.join(home, "state"), exist_ok=True)
    g = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "app", "core", "engine", "guard")], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1"))
    check("two held changes are one mark, with the first moment and both files", json.loads(g.stdout or "null") == {"first": 100.0, "at": 200.0, "files": ["profile.md", "rules.md"], "said": []}, g.stdout + g.stderr[-300:])
