"""18 Dec 2026, a day of his log: the inbox watch runs every three hours, hands its round to a helper and ends its own
(quiet) turn with "the round is running in a helper". The helper's report came a few seconds later as a turn of its
own, and "a scheduled request's silence ends with its own turn": the report was treated as something he had asked
for. Away from the PC it went into the queue each time ("Nothing new in the inbox"), was offered aloud when he came
back, four times that day, and by the evening the offer read "Still in the queue: the inbox watch round, the inbox
watch round and the inbox watch round".

Here: the report of a helper that a scheduled task started is held to that task's own rule (TELL: is told, anything
else is kept quiet and filed); a helper he asked for is queued as before; and a second result under the same name
takes the place of the first, whichever helper wrote it."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
let off = 0; const realNow = Date.now; Date.now = () => realNow() + off;
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
function world() {
  try { fs.rmSync(P.data('queue.json'), { force: true }); } catch {}
  const hs = {};
  const c = { said: [], logs: [], phone: [], helpers: [] };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push(t); return true; }, isSpeaking: () => false, isMuted: () => false, present: () => false,
    lastSayAt: () => 0, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {},
    walkthroughActive: () => false, send: () => {}, harness: { interrupt: () => {}, handleError: () => false }, hush: () => {}, setStatus: () => {}, setThinking: () => {}, lastRequest: () => ({}),
    isDisplayPath: () => false, explore: null, phoneAvailable: () => false,
    sessionUp: () => true, sessionReady: () => true, sendToHarness: () => {}, recentSaid: () => [], queueRequest: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    pageTitle: () => '', pageNarrated: () => false, takeHeldAlone: () => [], holdPages: (ids) => ids, presentPage: () => true,
    helpers: { scan: () => {}, list: () => c.helpers, active: () => c.helpers.filter((h) => h.state === 'working') } };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  let n = 0;
  // a request whose turn hands the work to a helper and ends; the helper reports in a turn of its own
  c.round = (request, what, report, bare) => {
    J.emit('request', request);
    J.emit('harness', { k: 'user' });
    J.emit('harness', { k: 'text', text: 'The round is running in a helper.', final: true });
    J.emit('harness', { k: 'end' });
    off += 2000;
    const h = { id: 'h' + (++n), what, background: true, state: 'working', lastAt: Date.now(), steps: [] };
    c.helpers.push(h); J.emit('helper', { ...h, event: 'start' });
    off += 12000;
    h.state = 'done'; h.lastAt = Date.now(); J.emit('helper', { ...h, event: 'done' });
    off += 1000;
    if (!bare) J.emit('harness', { k: 'user' });          // (bare: the report's turn comes with no opening of its own, as on 19 Dec 2026)
    J.emit('harness', { k: 'text', text: report, final: true });
    J.emit('harness', { k: 'end' });
    off += 3 * 3600e3 / 4;
  };
  c.J = J; c.T = J.tray;
  return c;
}
const SCHED = { text: '[Scheduled task "Inbox watch", not asked just now. Nothing you write is spoken or shown, except an answer that begins with TELL: ...] Run it.', quiet: true };
const ASKED = { text: 'look into the three insurance offers in the background' };
const names = (c) => c.T.list().map((i) => i.name);
const out = {};
let c = world();
c.round(SCHED, 'Inbox watch round', 'Nothing in the inbox needs them. The four new threads were all promotions, and the rest was read already.');
c.round(SCHED, 'Inbox watch round', 'Only two promotions came in, from a game shop and an exchange. That is all there was this round.');
c.round(SCHED, 'Inbox watch round', 'Three new threads came in, all promotions or newsletters. That includes a Christmas promotion from the sports shop.');
out.quiet = { queue: names(c), said: c.said.length, filed: c.logs.filter((l) => /^kept quiet \(scheduled\)/.test(l) && /promotion/.test(l)).length };
c = world();
c.round(SCHED, 'Inbox watch round', 'TELL: The landlord wrote about the lease and wants an answer today.');
const req = { text: 'what time is it', prefix: [] }; c.J.emit('request:compose', req); const kept = c.J.turn.takeKept().join(' ');
out.tell = { queue: names(c), kept: c.logs.filter((l) => /^kept for a pause \(scheduled/.test(l) && /landlord wrote/.test(l)).length,
  next: (kept.match(/landlord wrote/g) || []).length, beside: /landlord/.test(req.prefix.join(' ')), raw: /TELL:\s*The landlord/.test(kept) };
// what he asked for himself is queued as before, and the same name twice is one entry with the newer result
c = world();
c.round(ASKED, 'Insurance offers', 'The second offer is the cheapest by forty francs a year and covers the same damage, and the first one has the lower excess of the three.');
out.asked = names(c);
c.round(ASKED, 'Insurance offers', 'Looked again with the new quote: the third offer is now the cheapest by twenty francs a year, and it has the same cover as the second one.');
out.again = [names(c), c.T.list().map((i) => /third offer/.test(i.text))];
// a scheduled task's helper does not make the next asked-for helper quiet
c = world();
c.round(SCHED, 'Inbox watch round', 'Nothing new came in this round, only a newsletter.');
c.round(ASKED, 'Insurance offers', 'The second offer is the cheapest by forty francs a year and covers the same damage, and the first one has the lower excess of the three.');
out.after = names(c);
// 19 Dec 2026: the report's turn came with no opening of its own (five rounds that day), and the rule above was only
// applied where a turn opens
c = world();
c.round(SCHED, 'Inbox watch round', 'Nothing new in the inbox, and nothing needs you.', true);
c.round(SCHED, 'Inbox watch round', 'One new message came in, and it needs nothing from you.', true);
out.bare = { queue: names(c), said: c.said.length, filed: c.logs.filter((l) => /^kept quiet \(scheduled\)/.test(l) && /inbox|message/.test(l)).length };
c = world();
c.round(ASKED, 'Insurance offers', 'The second offer is the cheapest by forty francs a year and covers the same damage, and the first one has the lower excess of the three.', true);
out.bareAsked = [names(c), c.logs.filter((l) => /held to that task's rule|^kept quiet \(scheduled\)/.test(l)).length];
console.log(JSON.stringify(out)); setTimeout(() => process.exit(0), 20);
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60,
                       env={**os.environ, "NOTSKYNET_HOME": __import__("tempfile").mkdtemp(prefix="assistant-quiet-helpers-")})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the rounds can be played", False, (r.stderr or r.stdout)[-400:]); return
    q = o["quiet"]
    check("a scheduled task's helper that has nothing to tell is not put in the queue, round after round", q["queue"] == [], str(q["queue"]))
    check("...nothing of it is said, and each round is filed as kept quiet", q["said"] == 0 and q["filed"] == 3, str(q))
    t = o["tell"]
    check("what such a helper marks TELL: reaches him by that task's way (nobody there: kept for a pause, once, without the mark), not by the queue",
          t["kept"] == 1 and t["next"] == 1 and not t["raw"] and t["queue"] == [], str(t))
    check("a helper he asked for is queued while he is away, as before", o["asked"] == ["Insurance offers"], str(o["asked"]))
    check("the same name again is one entry, with the newer result", o["again"] == [["Insurance offers"], [True]], str(o["again"]))
    check("a scheduled helper before it does not make an asked-for one quiet", o["after"] == ["Insurance offers"], str(o["after"]))
    b = o["bare"]
    check("the same when the report's turn comes with no opening of its own: not queued, not said, filed", b["queue"] == [] and b["said"] == 0 and b["filed"] == 2, str(b))
    check("...and a helper he asked for, reported the same bare way, is not made quiet by it", o["bareAsked"][1] == 0, str(o["bareAsked"]))
