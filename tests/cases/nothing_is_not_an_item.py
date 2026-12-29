"""19 Dec 2026: he repeated himself, and put things in the queue that were of no use to anybody, though nobody should
have to know of the queue at all. Counted in the logs kept: 71 results were put in the queue, 39 offered aloud, 14 ever presented,
and at least 20 of the 71 said only that nothing was new. Each leak had been closed where it showed (a watch round,
a helper with no turn of its own); the next path leaked again. Now there is one gate, at the door (mind/tray.js):
a result nobody asked for, with no page, that says nothing needs them is not an item, whichever way it came. What
they asked for is always kept: "nothing arrived" is then the answer. And a topic has one item: a newer result under
the same name takes the older one's place."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
(async () => {
  const out = {};
  const hs = {}, said = [], logs = [], routes = {};
  let helpers = [];
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '' },
    log: (m) => logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { said.push(t); return true; }, isSpeaking: () => false, isMuted: () => false,
    lastSayAt: () => 0, lastSpokenEnd: () => '', lastSpoken: () => '', route: (p, f) => { routes[p] = f; },
    walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), harness: null,
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    pageTitle: (id) => ({ 'inbox.html': 'Inbox overview' }[id] || ''), pageNarrated: () => false,
    takeHeldAlone: () => [], holdPages: () => {}, presentPage: () => true,
    helpers: { scan: () => {}, list: () => helpers },
    explore: { active: () => false, page: () => null, busy: () => false, spokeLast: () => false, claim: () => null, follow: () => false } };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  const T = J.tray;
  const report = (text) => { J.emit('harness', { k: 'text', text, final: true, id: `r${Date.now()}${Math.random()}` }); J.emit('harness', { k: 'end' }); };
  const names = () => T.list().map((i) => i.name);
  const call = (q) => new Promise((done) => { const res = { writeHead: () => res, end: (t) => done(String(t || '')) }; routes['/queue']({}, res, new URL('http://x/queue?' + q)); });
  J.emit('harness', { k: 'end' });

  // what the gate reads
  out.empty = ['Nothing new in the inbox, and nothing needs you.', 'Nothing needs him: one new thread, a promotion, now archived.', 'One new message came in, and it needs nothing from you.',
    'No new mail since this morning.', 'All quiet. Two newsletters were filed.', 'Inbox watch: nothing to report.', 'Checked both accounts. Nothing needs you today.'].map((t) => T.empty(t));
  out.full = ['Nothing new in the inbox, but the invoice from the garage is due on Friday.', 'One new message needs you: the landlord asks about the keys.', 'Nothing needs you today except the parcel, which is held at customs.',
    'The flat search is done: seventeen new flats fit what you want.', 'No new mail, however the calendar has a clash on Tuesday at ten.', ''].map((t) => T.empty(t));

  // they are mid-conversation; a watch round nobody asked for reports that nothing is new
  J.emit('heard', 'open the notes app');
  helpers = [{ id: 'h1', what: 'Inbox watch round', state: 'done', lastAt: Date.now() }];
  report('Nothing new in the inbox, and nothing needs you. Two promotions were archived and the newsletter was filed under reading, as the rules say, and the rest of the labels are as they were this morning.');
  out.dropped = [names(), said.length, logs.some((l) => /queue: not kept/.test(l)), logs.some((l) => /held until a pause/.test(l))];

  // the same watch, and this round something does need them: kept
  J.emit('heard', 'and the table');
  helpers = [{ id: 'h2', what: 'Inbox watch round', state: 'done', lastAt: Date.now() }];
  report('One new message needs you: the landlord asks whether Thursday works for the keys, and wants an answer by tomorrow evening so that the caretaker can be told in time for the handover.');
  out.kept = names();

  // ...and with a page it is kept whatever its first words are (the briefing begins "nothing in the mail needs you")
  J.emit('heard', 'next');
  helpers = [{ id: 'h3', what: 'Inbox overview', state: 'done', lastAt: Date.now() }];
  T.page('h3', 'inbox.html');
  report('Nothing needs you in the inbox today. The overview is on your screen with the three threads that are still open, each with where it stands and who is waiting for whom at the moment.');
  out.paged = names();

  // what they asked for is theirs: "nothing arrived" is the answer
  await call('do=drop&n=all');
  J.emit('heard', 'check in the background whether the parcel arrived');
  J.emit('request', { text: 'check in the background whether the parcel arrived', raw: 'check in the background whether the parcel arrived' });
  J.emit('helper', { id: 'h4', event: 'start' });
  J.emit('harness', { k: 'end' });
  helpers = [{ id: 'h4', what: 'Parcel check', state: 'done', lastAt: Date.now() }];
  const how = T.add({ text: 'Nothing new on the parcel: it has not arrived, and the tracking still shows the depot it reached on Tuesday, with no delivery slot given and no note from the courier about a second attempt so far today.', final: true });
  out.asked = [names(), how, J.askedFor('h4'), J.askedFor('h1')];

  // one item per topic: the mind adds the same thing twice, and a result under a name already waiting takes its place
  await call('do=drop&n=all');
  await call('do=add&name=Flight%20comparison&say=' + encodeURIComponent('Three flights fit, the cheapest on Friday morning.'));
  await call('do=add&name=flight%20comparison&say=' + encodeURIComponent('Four flights fit now, the cheapest on Thursday evening.'));
  out.once = T.list().map((i) => [i.name, /Thursday/.test(i.text)]);
  out.mindNothing = [await call('do=add&name=Inbox%20check&say=' + encodeURIComponent('Nothing new in the inbox, and nothing needs you.')), T.list().length];
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    env = dict(os.environ, NOTSKYNET_HOME=__import__("tempfile").mkdtemp(prefix="gate-"))
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=90, cwd=ROOT, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the queue runs", False, (r.stdout + r.stderr)[-500:])
        return
    check("the gate knows a report that only says nothing needs them, however it is put", all(o["empty"]), str(o["empty"]))
    check("...and one that has something after all (\"but\", \"except\", \"needs you:\"), or is about something else", not any(o["full"]), str(o["full"]))
    check("a result nobody asked for that says nothing is new is not an item: not kept, not offered, not said at a pause either", o["dropped"] == [[], 0, True, False], str(o["dropped"]))
    check("the same watch is kept the round something needs them", len(o["kept"]) == 1, str(o["kept"]))
    check("a result with a page is kept whatever its first words are", "Inbox overview" in o["paged"], str(o["paged"]))
    check("what they asked for is theirs: its \"nothing arrived\" is the answer, and is kept for them", o["asked"] == [["Parcel check"], True, True, False], str(o["asked"]))
    check("a topic has one item: the newer result takes the place of the one waiting under that name", len(o["once"]) == 1 and o["once"][0][1], str(o["once"]))
    check("the mind cannot queue a nothing either, and is told so", o["mindNothing"][1] == 1 and "Not queued" in o["mindNothing"][0], str(o["mindNothing"]))
