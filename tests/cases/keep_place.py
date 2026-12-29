"""9 Dec 2026: they can go between the items in the queue until each is done, as in a queue that remembers. Before,
when he was cut off and then asked to resume, he began anywhere and did not remember which items they had already
gone through. What is left unfinished keeps its place (mind/place.js, mind/tray.js, screen/explore.js): a report
cut off part-way goes on from the sentence that was cut; an overview knows the topic he was cut off in; an answer of the
mind's that was cut off for another subject can be kept by name; and when what came in between is over he asks once
whether to go back."""
import json, os, subprocess, tempfile

from cases.stage_space import on_screen

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const HTML = '<h1>Evening briefing</h1><section data-overview data-say="All quiet tonight."><div data-open="mail">Mail</div></section>'
  + '<section data-detail="mail" data-title="Mail" data-say="Five promotions and nothing that needs you."><p>x</p></section>'
  + '<section data-detail="parcels" data-title="Parcels" data-say="One parcel is at the depot."><p>y</p></section>'
  + '<section data-detail="football" data-title="Football" data-say="The match starts at nine tonight. The line-up is out at eight. Two players are doubtful. The weather is dry."><p>z</p></section>'
  + '<section data-detail="money" data-title="Money" data-say="Your cash is unchanged."><p>w</p></section>';
const OTHER = '<h1>Weekend plan</h1><section data-overview data-say="Two days."><div data-open="sat">Sat</div></section>'
  + '<section data-detail="sat" data-title="Saturday" data-say="Market in the morning."><p>x</p></section><section data-detail="sun" data-title="Sunday" data-say="A walk."><p>y</p></section>';
function world() {
  try { fs.rmSync(P.data('queue.json'), { force: true }); } catch {}
  const hs = {}, open = {}; let k = 0;
  const c = { said: [], logs: [], held: [], routes: {}, shown: [], speaking: false, lastSay: 0, lastEnd: '', speechEnd: 0, helpers: [], muted: false };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '' },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t, o) => { if (c.muted) return false; c.said.push(t); c.lastSay = Date.now(); c.lastEnd = t; J.emit('spoken', { text: t, interrupt: !!(o && o.interrupt) }); return true; },
    isSpeaking: () => c.speaking, isMuted: () => c.muted, speechEndedAt: () => c.speechEnd,
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => c.lastEnd, lastSpoken: () => c.lastEnd, route: (p, f) => { c.routes[p] = f; },
    walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), harness: null, hush: () => {}, tellEar: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    pageTitle: (id) => ({ 'briefing.html': 'Evening briefing', 'flats.html': 'Flat search', 'flights.html': 'Flight prices', 'other.html': 'Weekend plan' }[id] || ''), pageNarrated: (id) => id === 'briefing.html' || id === 'other.html',
    takeHeldAlone: () => [], holdPages: (ids) => { c.held.push(...ids); return ids; }, presentPage: (id, o) => { c.shown.push([id, !!(o && o.speak)]); return true; },
    helpers: { scan: () => {}, list: () => c.helpers, active: () => c.helpers.filter((h) => h.state === 'working') } };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/place.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  require(path.join(root, 'app/features/screen/explore.js'))(J, { G: require(path.join(root, 'app/features/screen/glance.js')), popupsOn: () => true,
    page: (id) => (id === 'briefing.html' ? { id, html: HTML } : id === 'other.html' ? { id, html: OTHER } : null),
    open: (pg, size, o) => { const s = o && o.slot != null ? o.slot : k++; open[s] = pg.id; return s; }, close: (s) => { delete open[s]; }, isOpen: (s) => s in open });
  c.J = J; c.T = J.tray; c.X = J.explore;
  c.text = (text, o) => J.emit('harness', { k: 'text', text, final: true, id: `r${Math.random()}`, ...(o || {}) });
  c.end = () => J.emit('harness', { k: 'end' });
  c.ask = (q) => { J.emit('heard', q); J.s.lastUserText = q; J.emit('request', { text: q }); J.emit('harness', { k: 'user' }); };
  c.answer = (q, a) => { c.ask(q); c.text(a); c.end(); };
  c.call = (q) => { let body = ''; c.routes['/queue']({}, { writeHead: () => ({ end: (t) => { body = t; } }) }, new URL(`http://x/queue?${q}`)); return body; };
  c.add = (name, say, page) => c.call(`do=add&name=${encodeURIComponent(name)}&say=${encodeURIComponent(say)}${page ? `&page=${page}` : ''}`);
  // the voice starts on the first n sentences of what was said last
  c.play = (n) => { c.speaking = true; for (const s of J.L.sentences(c.said[c.said.length - 1]).slice(0, n)) J.emit('speech:piece', s); };
  c.cutIn = () => { J.emit('addressed', { barge: true }); c.speaking = false; c.speechEnd = Date.now(); };
  c.hear = (t) => { J.emit('heard', t); return c.T.hear(t); };
  c.note = (text) => { const r = { text: text || 'what is the weather', prefix: [] }; J.emit('request:compose', r); return r.prefix.join(' '); };
  c.names = () => c.T.list().map((i) => i.name);
  c.last = () => c.said[c.said.length - 1] || '';
  c.end();
  return c;
}
const LONG = Array.from({ length: 8 }, (_, k) => `Point ${k + 1} of the flight prices is that the fare on that day stays about the same as before.`).join(' ');
const WEATHER = 'Tomorrow is dry and mild, twelve degrees by the afternoon with a light wind from the west.';
const realNow = Date.now; let shift = 0; Date.now = () => realNow() + shift;
const later = (s) => { shift += s * 1000; };
(async () => {
  const out = {};
  let c;

  // ---- how far he got ----
  c = world();
  c.J.say('One is said. Two is said. Three is being said when they speak. Four was never said.');
  c.play(3); c.J.emit('addressed', { barge: true });
  { const p = c.J.place.last(); out.place = p ? [p.heard, p.total, p.rest] : null; }
  // (they spoke after he had finished: nothing was cut)
  c = world();
  c.J.say('One is said. Two is said.'); c.play(2); c.speaking = false; later(5); c.J.emit('addressed', { barge: true });
  out.placeNone = c.J.place.last();

  // ---- a queued report cut off part-way: back in the queue with its place, and it goes on from there ----
  c = world();
  c.add('Flight prices', LONG, 'flights.html');
  c.call('do=show&n=1');
  const first = c.last();
  c.play(3); c.cutIn();
  c.end();
  out.cut = [/^Point 1 of/.test(first), c.T.shown(), /heard 2 of its 8 sentences/.test(c.note())];
  const back = c.hear('back to the flight prices');
  out.cutBack = [back, c.last().slice(0, 70), /Point 1 of|Point 2 of/.test(c.last()), /Point 3 of/.test(c.last()) && /Point 8 of/.test(c.last()), c.names()];
  // ...cut again, further on: it knows
  c.play(4); c.cutIn();
  out.cutTwice = c.T.shown().map((x) => [x.part, x.done, x.left]);

  // ---- it was not them (a noise): he goes on from the sentence that was cut, and nothing is left in the queue ----
  c = world();
  c.add('Flight prices', LONG, 'flights.html'); c.call('do=show&n=1'); c.play(3); c.J.emit('addressed', { barge: true });
  c.J.emit('barge:false');
  out.falseCut = [c.last().slice(0, 10), /Point 8 of/.test(c.last()), c.names()];

  // ---- the way back is offered once, when what came in between is over ----
  c = world();
  c.add('Flight prices', LONG, 'flights.html'); c.call('do=show&n=1'); c.play(3); c.cutIn();
  c.T.tick();
  const before = c.said.length;                                   // (nothing has come in between yet: not asked)
  later(2); c.answer('what is the weather tomorrow', WEATHER); c.speechEnd = Date.now();
  later(5); c.T.tick(); const soon = c.said.length;
  later(14); c.T.tick(); const asked = c.last();
  later(30); c.T.tick(); c.T.tick(); const once = c.said.filter((s) => /^Want the rest of/.test(s)).length;
  out.wayBack = [before === 1, soon - before, asked, once];
  c.lastEnd = asked; const no = c.hear('Not now.');
  out.wayBackNo = [no, c.last(), c.names()];
  later(120); c.T.tick(); later(200); c.T.tick();
  out.wayBackQuiet = c.said.filter((s) => /^Want the rest of|still in the queue/.test(s)).length;
  // (they said stop: he does not ask about the rest, but it is there)
  c = world();
  c.add('Flight prices', LONG, 'flights.html'); c.call('do=show&n=1'); c.play(3); c.J.emit('addressed', { barge: false }); c.J.emit('cancelled'); c.speaking = false;
  later(2); c.answer('what is the weather tomorrow', WEATHER); c.speechEnd = Date.now(); later(20); c.T.tick();
  out.stopped = [c.said.filter((s) => /^Want the rest of/.test(s)).length, c.T.shown().length, c.T.list().length];
  c.T.keep({ id: 'shops.html', title: 'Shop prices', done: [], left: ['One', 'Two'] }, 'closed'); out.closedCard = [c.T.shown().length, c.T.list().filter((x) => x.back).map((x) => x.name)];

  // ---- the overview: cut off in a topic, something else, put aside, and back knowing all of it ----
  c = world();
  c.X.start('briefing.html', { speak: true });
  c.X.open('mail', 'named'); c.X.open('parcels', 'named'); c.X.open('football', 'named');
  c.play(1); c.cutIn();                                            // (one sentence of football's four had begun)
  c.ask('what is the weather tomorrow');
  const noteMid = c.note();
  c.text(WEATHER); c.end(); c.speechEnd = Date.now();
  out.ovCut = [/Opened: Mail, Parcels\./.test(noteMid), c.logs.some((l) => /Football was cut off before it was heard/.test(l))];
  const parked = c.hear('queue the brief');
  out.ovPark = [parked, c.T.list().map((i) => [i.name, i.snap.done, i.snap.left, i.snap.mid])];
  c.T.tick(); const n0 = c.said.length;                             // (nothing in between since they put it aside: not asked)
  later(3); c.answer('and on Sunday', 'Sunday is dry as well.'); c.speechEnd = Date.now();
  later(16); c.T.tick();
  const offerLine = c.last();
  const yes = c.hear('Yes.');
  out.ovBack = [!c.said.slice(0, n0).some((s) => /^Back to the evening briefing\?/.test(s)), offerLine, yes, c.last(), c.X.active(), c.names()];
  // "next" from there is the topic he was cut off in
  c.X.hear('next');
  out.ovNext = c.last().slice(0, 40);

  // (they said "next" over a topic's line: they had heard enough, and it stays done)
  c = world();
  c.X.start('briefing.html', { speak: true }); c.X.open('football', 'named'); c.play(1); c.cutIn();
  c.J.emit('heard', 'next'); c.X.hear('next');
  out.ovNextKeeps = c.X.snapshot().done;

  // ---- an overview that ends with topics left keeps its place; one never opened, or finished, does not ----
  c = world();
  c.X.start('briefing.html', { speak: true }); c.X.open('mail', 'named');
  c.X.start('other.html', { speak: true });                         // (another overview takes its place)
  out.kept = c.T.list().map((i) => [i.name, i.back, i.snap.done, i.snap.left.length]);
  c.X.end('not used for 15 minutes');                               // (the weekend plan was never opened, and nobody sent it away)
  out.keptNot = c.names();
  const wb = c.hear('where were we');
  out.keptBack = [wb, c.last().slice(0, 60), c.X.page(), c.names()];
  // closed by them: kept, theirs to call back, never asked about
  c = world();
  c.X.start('briefing.html', { speak: true }); c.X.open('mail', 'named'); c.X.end('closed');
  later(2); c.answer('what is the weather tomorrow', WEATHER); c.speechEnd = Date.now(); later(20); c.T.tick();
  out.closed = [c.names(), c.said.filter((s) => /^Back to/.test(s)).length];

  // ---- an answer of the mind's cut off for another subject: the mind is told how far, and can keep the place ----
  c = world();
  out.keepNothing = /Nothing to keep/.test(c.call('do=keep&name=Flight%20comparison'));
  c.ask('compare the flights for me in full');
  c.J.emit('display:shown', 'flights.html');
  c.J.say('The morning flight is the cheapest of the three. The noon one is forty more and lands at two. The evening one is the dearest but it is direct. All three leave from the same terminal. The cheapest fare has no bag included. Adding a bag makes the noon one the better deal.');
  c.play(2); c.cutIn();
  const cn = c.T.cutNote('what is the weather tomorrow');
  out.ansNote = [/had heard 1 of its 6 sentences/.test(cn), /NOT heard: "The noon one is forty more/.test(cn), /The app has kept that unheard rest in the queue as #1 "Rest of what I was saying"/.test(cn), /queuectl\.py keep "short name"/.test(cn)];
  c.ask('what is the weather tomorrow');
  const kept = c.call('do=keep&name=Flight%20comparison'); later(1);
  c.text(WEATHER); c.end(); c.speechEnd = Date.now();
  out.ansKept = [/^Kept as "Flight comparison"/.test(kept), c.T.shown().map((x) => [x.name, x.part, x.done, x.left]), /an answer of yours cut off part-way: \w+ heard 1 of its 6 sentences/.test(c.note())];
  later(16); c.T.tick();
  const ansOffer = c.last();
  c.held.length = 0;
  const ay = c.hear('Yes.');
  out.ansBack = [ansOffer, ay, c.last().slice(0, 95), /The morning flight/.test(c.last()), /Adding a bag/.test(c.last()), c.held.slice(), c.names()];
  // (a few words left, and no page: told how far, with nothing to keep)
  c = world();
  c.ask('is it going to rain'); c.J.say('No rain tomorrow. A light wind from the west.'); c.play(2); c.cutIn();
  out.ansShort = [/had heard 1 of its 2 sentences/.test(c.T.cutNote()), /keep "its short name"/.test(c.T.cutNote())];

  // ---- 15 Dec 2026: the mind is told what was HEARD when they cut in, not the last piece handed to the voice ----
  c = world();
  c.ask('tell me about the flights');
  c.J.say('One is said. Two is being said when they speak.');
  c.speaking = true; c.J.emit('speech:piece', 'One is said.'); c.J.emit('speech:piece', 'Two is being said when they speak.');
  c.J.say('Three is only waiting. Four is waiting too.');          // (handed to the voice, not begun)
  c.cutIn();
  out.heardQuote = c.J.turn.takeCutOff();
  // (the voice did not say where it was: as before, the last line)
  c = world();
  c.ask('tell me about the flights'); c.J.say('No rain tomorrow.'); c.speaking = false; later(6); c.cutIn();
  out.heardNone = c.J.turn.takeCutOff();

  // ---- 15 Dec 2026: the rest the app kept leaves by itself; the mind is not asked to drop it ----
  const FLIGHTS = 'The morning flight is the cheapest of the three. The noon one is forty more and lands at two. The evening one is the dearest but it is direct. All three leave from the same terminal. The cheapest fare has no bag included. Adding a bag makes the noon one the better deal.';
  const cutAnswer = () => { const w = world(); w.ask('compare the flights for me'); w.J.say(FLIGHTS); w.play(2); w.cutIn(); w.cn = w.T.cutNote('what is the weather tomorrow'); w.ask('what is the weather tomorrow'); later(1); w.text(WEATHER); w.end(); w.speechEnd = Date.now(); return w; };
  c = cutAnswer();
  out.expNote = [/kept that unheard rest in the queue as #1/.test(c.cn), /lets it go by itself/.test(c.cn), /drop 1\b/.test(c.cn)];
  out.expKept = c.names();                                         // (the request they cut in with was answered: it is still there)
  later(3); c.answer('when does the match start tonight', 'The match starts at nine tonight and the line-up is out an hour before.');
  out.expMoved = [c.names(), c.logs.filter((l) => /let go by the app \(the conversation moved on/.test(l)).length, /let go by the app, unheard/.test(c.note()), /drop/.test(c.logs.filter((l) => /let go by the app/.test(l)).join(' '))];
  // (they ask about what was cut: it has not moved on)
  c = cutAnswer();
  later(3); c.answer('is the noon flight with a bag', 'Give me a second to look that up for you now.');
  out.expSame = c.names();
  // (ten minutes, nothing asked: gone, and never offered after that)
  c = cutAnswer();
  later(601); c.T.tick(); c.T.tick();
  out.expTime = [c.names(), c.logs.filter((l) => /let go by the app \(ten minutes/.test(l)).length];
  // (one the mind named is its own decision: it stays)
  c = cutAnswer();
  c.call('do=keep&name=Flight%20comparison'); later(3); c.answer('when does the match start tonight', 'The match starts at nine tonight and the line-up is out an hour before.');
  later(601); c.T.tick();
  out.expNamed = c.names();

  // ---- "the flights first", said while several are being made ----
  c = world();
  c.helpers = [{ id: 'j', what: 'Flat search', state: 'working', lastAt: Date.now(), started: Date.now() }, { id: 'f', what: 'Flight prices', state: 'working', lastAt: Date.now(), started: Date.now() }];
  const fw = c.hear('the flights first');
  const fwLine = c.last();
  out.firstNot = c.hear('the budget first');                       // (nothing of that name is being made: his to understand)
  for (const h of c.helpers) { h.state = 'done'; h.lastAt = Date.now(); }
  c.T.page('j', 'flats.html'); c.T.page('f', 'flights.html');
  c.J.emit('heard', 'x');
  c.text('The flat search is done: seventeen new flats fit what you want and fifty three were passed over, with the two best both in the same street, and the page shows them.'); c.end();
  c.text('The flight prices are in: the morning one is the cheapest by forty and the evening one is direct, and the page compares all three of them side by side for you.'); c.end();
  later(30); c.said.length = 0; c.lastEnd = 'Done.'; c.T.tick();
  out.first = [fw, fwLine, c.names(), c.last()];

  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-keepplace-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=300,
                       env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the keep-place test ran", False, (r.stdout + r.stderr)[-600:])
        return
    if o.get("error"):
        check("the keep-place test ran", False, o["error"][:900])
        return
    check("cut off while speaking: the sentences before the one being said were heard, that one and the rest were not",
          o["place"] == [2, 4, "Three is being said when they speak. Four was never said."], str(o["place"]))
    check("they spoke after he had finished: nothing was cut", o["placeNone"] is None, str(o["placeNone"]))
    check("a queued report cut off part-way is back in the queue with how far it got, shown as part heard, and the mind is told",
          o["cut"][0] and o["cut"][1] and o["cut"][1][0].get("part") is True and o["cut"][1][0].get("done") == 2 and o["cut"][1][0].get("left") == 6 and o["cut"][2], str(o["cut"]))
    check("brought back, it goes on from the sentence that was cut, to its end, and says nothing they had heard",
          o["cutBack"][0] is True and o["cutBack"][1].startswith("Back to the flight prices. Picking up where I stopped. Point 3 of") and not o["cutBack"][2] and o["cutBack"][3] and o["cutBack"][4] == [],
          str(o["cutBack"]))
    check("a cut-in that was not them: he goes on from the sentence that was cut, and it is not left in the queue as cut off",
          o["falseCut"] == ["Point 3 of", True, []], str(o["falseCut"]))
    check("cut off again further on, it knows that too", o["cutTwice"] == [[True, 3, 5]], str(o["cutTwice"]))
    check("the way back is not offered before something came in between, nor in the first seconds after it; then once, by name",
          o["wayBack"][0] and o["wayBack"][1] == 1 and o["wayBack"][2] == "Want the rest of the flight prices?" and o["wayBack"][3] == 1, str(o["wayBack"]))
    check("a no to the way back leaves it there, and he does not ask again",
          o["wayBackNo"][0] is True and o["wayBackNo"][1].startswith("Okay.") and o["wayBackNo"][2] == ["Flight prices"] and o["wayBackQuiet"] == 1, str([o["wayBackNo"], o["wayBackQuiet"]]))
    check("they said stop: he does not ask about the rest, nothing of it stays on the screen, and it is kept for when they ask", o["stopped"] == [0, 0, 1], str(o["stopped"]))
    check("a page they closed leaves no card on the screen, and comes back when they ask for it", o["closedCard"] == [0, ["Shop prices"]], str(o["closedCard"]))
    check("a topic of the overview cut off before it was heard is open again when what they said goes elsewhere, and the mind is told so",
          o["ovCut"] == [True, True], str(o["ovCut"]))
    check("put aside after that, the overview keeps what was done, what is left, and the topic he was part-way through",
          o["ovPark"] == [True, [["Evening briefing", ["Mail", "Parcels"], ["Football", "Money"], "Football"]]], str(o["ovPark"]))
    check("when what came in between is over he asks once to go back, naming what is left; a yes brings it back as it was",
          o["ovBack"][0] and o["ovBack"][1] == "Back to the evening briefing? Football and Money are left." and o["ovBack"][2] is True
          and o["ovBack"][3].startswith("Back to the evening briefing. We've done mail and parcels, and I was part-way through football.") and o["ovBack"][4] is True and o["ovBack"][5] == [],
          str(o["ovBack"]))
    check("\"next\" from there is the topic he was cut off in", o["ovNext"].startswith("The match starts at nine"), str(o["ovNext"]))
    check("\"next\" said over a topic's line means they heard enough: it stays done", o["ovNextKeeps"] == ["Parcels", "Football"] or "Football" in o["ovNextKeeps"], str(o["ovNextKeeps"]))
    check("an overview that another one replaces keeps its place in the queue; one that was never opened does not",
          o["kept"] == [["Evening briefing", True, ["Mail"], 3]] and o["keptNot"] == ["Evening briefing"], str([o["kept"], o["keptNot"]]))
    check("\"where were we\" brings back the one left last", o["keptBack"][0] is True and o["keptBack"][1].startswith("Back to the evening briefing. We've done mail.") and o["keptBack"][2] == "briefing.html" and o["keptBack"][3] == [],
          str(o["keptBack"]))
    check("an overview they closed is kept for them to call back, and never asked about", o["closed"] == [["Evening briefing"], 0], str(o["closed"]))
    check("with no answer cut off there is nothing to keep", o["keepNothing"] is True, "")
    check("cut off in an answer, the mind is told how many sentences were heard, what was not, and that the app has kept the rest",
          o["ansNote"] == [True, True, True, True], str(o["ansNote"]))
    check("the mind keeps its place by name: shown as part heard, and in its note", o["ansKept"][0] and o["ansKept"][1] == [["Flight comparison", True, 1, 5]] and o["ansKept"][2], str(o["ansKept"]))
    check("the way back to that answer is offered, and a yes goes on from what was not heard, with its page",
          o["ansBack"][0] == "Want the rest of the flight comparison?" and o["ansBack"][1] is True and o["ansBack"][2].startswith("Back to the flight comparison. Picking up where I stopped. The noon one is forty more")
          and not o["ansBack"][3] and o["ansBack"][4] and o["ansBack"][5] == ["flights.html"] and o["ansBack"][6] == [], str(o["ansBack"]))
    check("a few words left and no page: told how far, with nothing to keep", o["ansShort"] == [True, False], str(o["ansShort"]))
    check("cut off with more waiting to be said: the mind is told what was heard, up to the sentence being said, not the last piece handed to the voice",
          o["heardQuote"] == "One is said. Two is being said when they speak.", str(o["heardQuote"]))
    check("...and when nothing was being said any more, the last line as before", o["heardNone"] == "No rain tomorrow.", str(o["heardNone"]))
    check("the rest the app kept: the mind is told it is kept, and no longer asked to drop it", o["expNote"] == [True, True, False], str(o["expNote"]))
    check("...it is there while the request they cut in with is answered", o["expKept"] == ["Rest of what I was saying"], str(o["expKept"]))
    check("...and leaves by itself when another request about something else was answered, with a line in the log, and nothing for the mind to carry",
          o["expMoved"] == [[], 1, False, False], str(o["expMoved"]))
    check("...not when they ask about what was cut", o["expSame"] == ["Rest of what I was saying"], str(o["expSame"]))
    check("...and after ten minutes in any case", o["expTime"] == [[], 1], str(o["expTime"]))
    check("...but one the mind named stays", o["expNamed"] == ["Flight comparison"], str(o["expNamed"]))
    check("\"the flights first\", said while it is being made, puts that result first in what he offers; a name nobody is working on is not taken",
          o["first"][0] is True and o["first"][1] == "Okay, the flight prices first when it's done." and o["firstNot"] is False
          and o["first"][3] == "Two things are ready. The flight prices are in: the morning one is the cheapest by forty. The flat search is done: seventeen new flats fit what you want and fifty three. Which one shall I open?", str([o["first"], o["firstNot"]]))
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    sp, rq, ins, qc, mn = src("app", "features", "voice", "speech.js"), src("app", "core", "mind", "requests.js"), src("starter", "brain", "instructions.md"), src("app", "core", "mind", "queuectl.py"), src("app", "core", "engine", "run", "main.js")
    check("the voice tells which line cuts the one before it, and the place-keeper is loaded", "J.emit('spoken', { text, interrupt: !!opts.interrupt })" in sp and "'../../mind/place'," in mn, "")
    check("a cut-in tells the mind how far it had got", "J.tray.cutNote(text)" in rq, "")
    s = on_screen("""state({ cap: { ready: [{ name: 'Flight prices', part: true, done: 2, left: 6, mins: 4 }, { name: 'The brief', parked: true, done: 1, left: 3 }, { name: 'Flat search' }] } }); out.ready = $('doing').children.map((c) => c.textContent);""")
    check("the screen draws a report heard in part as such, one put aside, and one that is only ready",
          s.get("ready") == ["Flight prices4 minPart heard, 2 of 8 done: say “back to” and its name", "The briefnowPut aside, 1 of 4 done: say “back to” and its name", "Flat searchnowReady when you are: say its name"], str(s))
    check("his instructions: what was left unfinished keeps its place, and he keeps his own when cut off for another subject",
          "What was left unfinished stays in the queue with its place" in ins and 'queuectl.py keep "short name"' in ins and "never start such a thing again from the top" in ins, "")
    check("his tool can keep the place", '"do": "keep"' in qc, "")
