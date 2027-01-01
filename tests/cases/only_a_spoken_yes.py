"""14 Dec 2026, security review: the yes that lets a risky action go must be his own, said to the question that asked
for it. Four ways it was not:
  - a "yes" to the queue's own offer ("The reply to Bob is ready. Want it now?"), which the app answers itself, was
    written to the record as a signed spoken line, and a send passes on a question about sending followed by a yes
    (engine/guard/consent.py, asked_then_yes);
  - the same for what an overview on screen takes ("next", a topic's name), and for the words of an offer of the
    app's own that his yes accepts, which were signed as his;
  - a tapped "yes go ahead" merged with a spoken afterthought was written 1.8 s after the last piece, by then outside
    the three seconds in which a line is known to be tapped: one signed spoken line;
  - "no don't" said while a turn was open (under three words) was dropped unlogged, so an earlier yes still held.
Now what the app consumes itself is recorded the way a tap is (via, unsigned: consent ignores it), a merged line that
holds a tapped piece is a tapped line, and a short no is written as his words and reaches the mind. A no is always
recorded as said. Here with the real requests.js and tray.js, a record written as memory/record/index.js writes it, and the
real consent.py reading it."""
import datetime as dt
import json, os, subprocess, sys, tempfile, time

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
require('child_process').execFile = (cmd, args, cb) => { if (cb) cb(null); };
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function world() {
  try { fs.rmSync(P.data('queue.json'), { force: true }); } catch {}
  const hs = {};
  const c = { said: [], logs: [], sent: [], rec: [], speaking: false, lastSay: 0, lastEnd: '', helpers: [], explore: null };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: { front: false }, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push(t); c.lastSay = Date.now(); c.lastEnd = t; J.brain.logTurn('assistant', t); return true; }, isSpeaking: () => c.speaking, isMuted: () => false,
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => c.lastEnd, lastSpoken: () => c.lastEnd, route: () => {},
    walkthroughActive: () => false, send: () => {}, harness: { interrupt: () => {} }, hush: () => {},
    sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => c.sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    // the record, as memory/record/index.js writes it (logTurn: a line posted or tapped in the last three seconds carries via and no signature)
    brain: { record: () => {}, recentTurns: () => [], logTurn: (role, text, { mark = '' } = {}) => {
      if (mark) text = `[${mark}] ${text}`;
      const tap = role === 'user' && !mark && J.s.viaTap && Date.now() - J.s.viaTap < 3000;
      const api = tap || (role === 'user' && !mark && J.s.viaApi && Date.now() - J.s.viaApi < 3000);
      c.rec.push(api ? { kind: 'turn', t: Date.now() / 1000, role, text, via: tap ? 'tap' : 'api' } : { kind: 'turn', t: Date.now() / 1000, role, text });
    } },
    pageTitle: () => '', pageNarrated: () => false, takeHeldAlone: () => [], holdPages: (ids) => ids, presentPage: () => true,
    helpers: { scan: () => {}, list: () => c.helpers, active: () => c.helpers.filter((h) => h.state === 'working') } };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  require(path.join(root, 'app/core/mind/requests.js'))(J);
  c.J = J; c.T = J.tray;
  c.result = (o) => { J.s.turnOpen = true; const it = c.T.result(o); J.s.turnOpen = false; return it; };
  c.mine = () => c.rec.filter((e) => e.role === 'user');
  return c;
}
const FLIGHTS = 'The morning flight is the cheapest by forty francs and the evening one is direct. The page compares all three of them side by side.';
(async () => {
  const out = {};
  // 1. a command is blocked, he says no; later the queue offers something and he says yes to that
  let c = world();
  c.J.say('That deletes the whole folder. Shall I delete it?');
  await sleep(15);
  c.J.submit('no');
  c.J.emit('harness', { k: 'end' }); c.J.s.thinking = false; c.J.s.turnOpen = false;
  c.result({ name: 'Flight prices', text: `${FLIGHTS} ${FLIGHTS}`, worker: 1 });          // (long: a short one is told, not offered)
  c.J.say('Okay.'); c.lastSay = Date.now() - 60e3;                   // (a minute on: the queue does not offer over a question just asked)
  c.T.tick();
  out.offer = c.said[c.said.length - 1];
  await sleep(15);
  const sentBefore = c.sent.length;
  c.J.submit('yes');
  out.queue = { rec: c.rec, taken: c.sent.length === sentBefore, mine: c.mine().map((e) => [e.text, e.via || '']) };
  // 2. an offer about something to send, and his yes to it
  c = world();
  c.result({ name: 'Reply to Bob', worker: 1 });                      // (its name is the helper's choice)
  c.T.tick();
  out.offer2 = c.said[c.said.length - 1];
  await sleep(15);
  c.J.submit('yes');
  out.send = { rec: c.rec, mine: c.mine().map((e) => [e.text, e.via || '']) };
  // ...and a no to the queue is his word, as said
  c = world();
  c.result({ name: 'Flight prices', text: FLIGHTS, worker: 1 });
  c.T.tick();
  c.J.submit('no');
  out.queueNo = c.mine().map((e) => [e.text, e.via || '']);
  // 3. the mind's own question, and his spoken yes: it counts, as before
  c = world();
  c.J.say('The reply to Bob is ready. Shall I send it to Bob?');
  await sleep(15);
  c.J.submit('yes');
  out.spoken = { rec: c.rec, sent: c.sent.slice(), mine: c.mine().map((e) => [e.text, e.via || '']) };
  // 4. what an overview on screen takes is the app's too; so are the words of an offer of the app's that his yes accepts
  c = world();
  c.J.explore = { hear: (t) => /^next$/i.test(t), active: () => false, claim: () => null, follow: () => {} };
  c.J.submit('next');
  c.J.offer('Give me my arrival briefing.');
  c.J.submit('yes');
  out.app = c.mine().map((e) => [e.text, e.via || '']);
  // 5. a tap, then a spoken afterthought, while a turn is open: one merged line, and it is a tapped one
  c = world();
  c.J.s.thinking = true; c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now(); c.J.s.lastSubmit = Date.now();
  c.J.s.viaTap = Date.now(); c.J.submit('yes go ahead with it');
  await sleep(1500);
  c.J.submit('and add the other file too');
  await sleep(2100);
  out.merged = { mine: c.mine().map((e) => [e.text, e.via || '']), sent: c.sent.length };
  // ...and two spoken pieces are a spoken line, as before
  c = world();
  c.J.s.thinking = true; c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now(); c.J.s.lastSubmit = Date.now();
  c.J.submit('use the blue one instead'); c.J.submit('and make it larger');
  await sleep(2000);
  out.spokenMerge = c.mine().map((e) => [e.text, e.via || '']);
  // 6. a yes to the mind's question, then "no don't" while it works
  c = world();
  c.J.say('Shall I delete the old backups?');
  await sleep(15);
  c.J.submit('yes');
  c.J.s.thinking = true; c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now();
  await sleep(15);
  const n = c.sent.length;
  c.J.submit("no don't");
  c.J.submit('uh huh'); c.J.submit('mm, the');                                              // (a fragment that is no refusal is still dropped)
  await sleep(50);
  out.refused = { rec: c.rec, mine: c.mine().map((e) => [e.text, e.via || '']), sent: c.sent.slice(n) };
  // 7. one new number seconds after they asked, in a voice that scores little; the same much later, and one that is no voice of theirs
  out.number = await Promise.all([[0.34, 4000], [0.34, 60000], [0.12, 4000]].map(async ([voice, ago]) => {
    const d = world(); d.J.s.thinking = true; d.J.s.turnOpen = true; d.J.s.turnOpenAt = Date.now() - ago; d.J.s.lastSubmit = Date.now() - ago;
    d.J.submit('Eighteen', { voice }); await sleep(2000); return d.mine().some((e) => /eighteen/i.test(e.text));
  }));
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-spoken-yes-")
    env = {k: v for k, v in os.environ.items() if k not in ("NOTSKYNET_SIGN_PUB", "NOTSKYNET_UNATTENDED")}
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120,
                       env={**env, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stdout + r.stderr)[-400:])
        return
    if o.get("error"):
        check("the test ran", False, o["error"][:400])
        return
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import consent
    own = os.path.join(home, "state")          # (a question another test puts meanwhile is none of this one)

    def raw(rec):
        d = tempfile.mkdtemp(prefix="assistant-raw-")
        with open(os.path.join(d, f"{dt.date.today().isoformat()}.jsonl"), "w", encoding="utf-8") as fh:
            for e in rec:
                fh.write(json.dumps(spoken.line(e)) + "\n")
        return d

    with spoken.with_key():
        q = o["queue"]
        check("the queue offered, and his yes was taken by the queue itself", o["offer"].endswith("?") and q["taken"] and [m[0] for m in q["mine"]] == ["no", "yes"], str([o["offer"], q["mine"]]))
        check("that yes is recorded as taken by the app, like a tap, and his no before it as said", q["mine"][0][1] == "" and q["mine"][1][1] != "", str(q["mine"]))
        s = o["send"]
        check("the offer names something to send and ends in a question", "reply to bob" in o["offer2"].lower() and o["offer2"].endswith("?"), o["offer2"])
        got = consent.asked_then_yes("send", raw(s["rec"]), now=time.time(), state=own)
        check("a yes to that offer is no yes to a send", got[0] is False and s["mine"] == [["yes", s["mine"][0][1]]] and s["mine"][0][1] != "", str([got, s["mine"]]))
        signed = [{k: v for k, v in e.items() if k != "via"} for e in s["rec"]]
        check("...only because it was taken by the app: signed as said, it would be one", consent.asked_then_yes("send", raw(signed), now=time.time(), state=own)[0] is True, "")
        check("a no to the queue is recorded as said (a no never needs proof)", o["queueNo"] == [["no", ""]], str(o["queueNo"]))
        sp = o["spoken"]
        got = consent.asked_then_yes("send", raw(sp["rec"]), now=time.time(), state=own, names=["bob"])
        check("a spoken yes to the mind's own question still counts, and goes to the mind",
              got[0] is True and sp["mine"] == [["yes", ""]] and sp["sent"] == ["yes"], str([got, sp["mine"], sp["sent"]]))
        a = o["app"]
        check("what an overview takes, and the words of an accepted offer of the app's, are not signed as his",
              [m[0] for m in a] == ["next", "Give me my arrival briefing."] and all(m[1] for m in a), str(a))
        m = o["merged"]
        check("a tap and a spoken afterthought merged into one line: recorded as tapped",
              m["mine"] == [["yes go ahead with it and add the other file too", "tap"]] and m["sent"] == 1, str(m))
        check("two spoken pieces are one spoken line, as before", o["spokenMerge"] == [["use the blue one instead and make it larger", ""]], str(o["spokenMerge"]))
        check("a word that changes what they asked seconds ago is not thrown away for its low voice score", o["number"] == [True, False, False], str(o["number"]))
        rf = o["refused"]
        check("\"no don't\" while a turn is open is written as his words; a fragment that refuses nothing is dropped as before",
              rf["mine"] == [["yes", ""], ["no don't", ""]], str(rf["mine"]))
        check("...and it reaches the mind, as a no to what is in progress",
              len(rf["sent"]) == 1 and "no don't" in rf["sent"][0] and rf["sent"][0].startswith("[") and "not go on" in rf["sent"][0], str(rf["sent"]))
        got = [consent.asked_then_yes("delete", raw(rec), now=time.time(), state=own)[0] for rec in (rf["rec"][:-1], rf["rec"])]
        check("...so the yes before it no longer holds", got == [True, False], str(got))
    mem = open(os.path.join(ROOT, "app", "core", "memory", "record", "index.js"), encoding="utf-8").read()
    check("the record still marks a posted or tapped line by those two clocks (what this case stands on)",
          "const tap = role === 'user' && !mark && J.s.viaTap && Date.now() - J.s.viaTap < 3000;" in mem and "(role === 'user' && !mark && J.s.viaApi && Date.now() - J.s.viaApi < 3000)" in mem
          and "via: tap ? 'tap' : 'api'" in mem, "")
