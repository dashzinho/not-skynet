"""19 Dec 2026: nobody who uses it should have to know of the queue. It is there to help the AI remember, and to let
them talk through several topics at once and come back to one that was put on the side. It had become a
thing he talked about: "is still in the queue. Want it now?", "Okay, queued.", and a note with every request that
told the mind to bring items up itself and listed what had left since. So a result was offered by the app, again
by the app, and again by the mind. Now: the word is never said to them; a result is offered once and after that is
theirs to ask for; the mind is told what waits, not to raise it, and not what came and went. Coming back to what
was put aside is untouched."""
import json, os, re, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const out = {};
  const hs = {}, said = [], logs = [], routes = {};
  let helpers = [], lastSay = 0, lastEnd = '';
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '' },
    log: (m) => logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { said.push(t); lastSay = Date.now(); lastEnd = t; return true; }, isSpeaking: () => false, isMuted: () => false, hasMain: () => true,
    lastSayAt: () => lastSay, lastSpokenEnd: () => lastEnd, lastSpoken: () => lastEnd, route: (p, f) => { routes[p] = f; },
    walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), harness: null,
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    pageTitle: (id) => ({ 'flats.html': 'Flat search', 'flights.html': 'Flight comparison' }[id] || ''), pageNarrated: () => false,
    takeHeldAlone: () => [], holdPages: () => {}, presentPage: () => true,
    helpers: { scan: () => {}, list: () => helpers },
    explore: { active: () => false, page: () => null, busy: () => false, spokeLast: () => false, claim: () => null, follow: () => false } };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  const T = J.tray;
  const report = (text) => { J.emit('harness', { k: 'text', text, final: true, id: `r${Date.now()}${Math.random()}` }); J.emit('harness', { k: 'end' }); };
  const call = (q) => new Promise((done) => { const res = { writeHead: () => res, end: (t) => done(String(t || '')) }; routes['/queue']({}, res, new URL('http://x/queue?' + q)); });
  const note = (text) => { const req = { text, prefix: [] }; J.emit('request:compose', req); return req.prefix.join(' '); };
  const real = Date.now; let ahead = 0; Date.now = () => real() + ahead;
  J.emit('harness', { k: 'end' });

  out.none = (T.hear("what's in the queue"), said.slice(-1)[0]);
  // his question is open: nothing is put on top of it; what they put off themselves is not announced
  J.emit('reply', { text: 'Send it? Running late, see you soon.', final: true }); out.openQ = [T.busy()]; J.emit('heard', 'yes'); ahead += 10e3; out.openQ.push(T.busy()); ahead += 120e3;
  J.s.lastSubmit = Date.now(); J.s.lastUserText = 'Check the trains for tomorrow and tell me later.'; await call('do=add&name=Train+times&say=The+ten+past+nine+runs.'); out.waitsFor = T.list().filter((i) => /train times/i.test(i.name)).map((i) => i.offered);
  J.s.lastUserText = "I'll finish this later."; await call('do=add&name=Kettle+steps&say=Boil+it+twice.'); J.s.lastUserText = ''; out.putOff = T.list().filter((i) => /kettle steps/i.test(i.name)).map((i) => [i.offered, i.declined]); T.list().forEach((i) => T.drop && T.drop(i.id));
  J.emit('heard', 'open the notes app');
  helpers = [{ id: 'h1', what: 'Flat search', state: 'done', lastAt: Date.now() }];
  T.page('h1', 'flats.html');
  report('The flat search is done: seventeen new flats fit what you want and fifty three were passed over, with the two best both in the same street.');
  said.length = 0;
  ahead += 30e3; T.tick();
  out.offer = said.slice();
  T.hear('later');
  out.later = said.slice(1);
  const n = said.length;
  for (const m of [2, 6, 11]) { ahead = m * 60e3 + 30e3; T.tick(); }
  out.again = said.slice(n);
  out.noteWaiting = note('what is the weather like');
  out.asked = (T.hear('do you have anything for me'), said.slice(-1)[0]);
  await call('do=drop&n=all');
  out.noteAfterDrop = note('and tomorrow');
  out.parked = (T.hear('yes'), 0);
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    env = dict(os.environ, NOTSKYNET_HOME=tempfile.mkdtemp(prefix="quiet-"))
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=90, cwd=ROOT, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the queue runs", False, (r.stdout + r.stderr)[-500:])
        return
    q = lambda l: [x for x in l if re.search(r"\bqueued?\b", str(x), re.I)]
    check("nothing is put on top of a question of his that is open, until they have said something", o["openQ"][0] == "asked" and o["openQ"][1] != "asked", str(o["openQ"]))
    check("what they put off themselves is kept for when they ask, and not announced", o["putOff"] == [[9, True]] and o["waitsFor"] == [0], str([o["putOff"], o["waitsFor"]]))
    check("asked for it by that word with nothing there, the answer does not hand the word back", o["none"] == "Nothing's waiting.", str(o["none"]))
    check("a result is offered once, by its name", len(o["offer"]) == 1 and "flat search" in o["offer"][0].lower() and not q(o["offer"]), str(o["offer"]))
    check("\"later\" is taken without the word either", not q(o["later"]), str(o["later"]))
    check("after that it is theirs to ask for: two, six and eleven minutes of silence bring no second offer", o["again"] == [], str(o["again"]))
    check("asked what there is for them, he names it", "flat search" in str(o["asked"]).lower() and not q([o["asked"]]), str(o["asked"]))
    n = o["noteWaiting"]
    check("the mind is told what waits, that the word is not for them, and not to raise it itself",
          "Flat search" in n and "never say" in n and "do not bring" in n.lower() and "bring the next one up yourself" not in n and "is in the queue. Want it now" not in n, n[:500])
    check("...and is not told what came and went: a dropped item leaves no note behind", "dropped" not in o["noteAfterDrop"] and "Since your last note" not in o["noteAfterDrop"], o["noteAfterDrop"][:300])
    src = open(os.path.join(ROOT, "app", "core", "mind", "tray.js"), encoding="utf-8").read() + open(os.path.join(ROOT, "app", "core", "mind", "helpers.js"), encoding="utf-8").read()
    old = ["is still in the queue", "Still in the queue:", "Okay, queued.", "in the queue. Ask", "Queued. Say", "waiting in the queue", "finished and in the queue"]
    check("none of the old lines is left in the code", not [x for x in old if x in src], str([x for x in old if x in src]))
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("his standing instructions say the same: the word is the app's, and the offer is the app's",
          "bring the next one up yourself" not in ins and "is in the queue. Want it now" not in ins and re.search(r"[Nn]ever say the word .queue", ins) is not None, "")
