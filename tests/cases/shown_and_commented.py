"""A background job's report was read out to its end, two minutes of it at times, with nothing on the screen: its brief allowed
120 words, and nothing in the app held a long one back. Now the brief asks for 45 and a page for the rest, and a
report that runs on all the same is said by its first sentences while all of it stands on the screen (mind/tray.js,
inBrief). What asks something is said whole: a yes is not taken before its reasons are heard. All made up."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const path = require('path'), fs = require('fs'), root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js')), L = require(path.join(root, 'app/core/engine/run/local.js'));
fs.mkdirSync(P.DISPLAY, { recursive: true }); fs.mkdirSync(P.RUN, { recursive: true });
const HEAD = 'The night train to Oslo is the one to take. It is forty cheaper than the flight and Sam sleeps on the way.';
const TAIL = 'The flight leaves at six in the morning, so it needs a hotel near the airport as well. The bus is slower than both and has no toilet. Two bags are free on the train and one in the plane. The last cheap beds go at the end of the month. The return is the same price on every day but Sunday. The operator is <b>new</b> & small.';
const LONG = `${HEAD} ${TAIL}`;
function world(over = {}) {
  for (const f of ['queue.json', 'work.json']) try { fs.rmSync(P.data(f), { force: true }); } catch {}
  const hs = {}, c = { said: [], pages: [], held: [], runs: [], routes: {}, speaking: false };
  const J = { L, P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '' }, log() {},
    on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push(t); J.emit('spoken', { text: t }); return true; }, isSpeaking: () => c.speaking, isMuted: () => false, speechEndedAt: () => 0, lastSayAt: () => 0, lastSpokenEnd: () => '', lastSpoken: () => '',
    route: (p, f) => { c.routes[p] = f; }, walkthroughActive: () => false, setThinking() {}, setStatus() {}, send() {}, lastRequest: () => ({}), hush() {}, tellEar() {}, brain: { record() {}, recentTurns: () => [], logTurn() {} },
    pageTitle: (id) => id, pageNarrated: (id) => id === 'overview.html', takeHeldAlone: () => [], holdPages: (ids) => { c.held.push(...ids); return ids; }, presentPage: () => true,
    showNow: (n, h) => c.pages.push([n, h]), screenSeen: () => true, writeRoutinePrompt: () => 'x', helpers: { scan() {}, list: () => [], active: () => [] },
    harness: { side: (a) => { c.runs.push(a); return { pid: 1, stop() {} }; } }, ...over };
  for (const f of ['place', 'replies', 'tray', 'workers']) require(path.join(root, `app/core/mind/${f}.js`))(J);
  J.emit('harness', { k: 'end' });
  c.J = J; c.T = J.tray; c.all = () => c.said.join(' ');
  c.note = () => { const r = { text: 'and the weather', prefix: [] }; J.emit('request:compose', r); return r.prefix.join(' '); };
  c.told = () => { let b = ''; c.routes['/queue']({}, { writeHead: () => ({ end: (t) => { b = t; } }) }, new URL('http://x/queue?do=said')); return b; };
  return c;
}
const say = (text, over, more) => { const c = world(over); c.T.result({ name: 'Oslo trip', text, worker: 1, ...more }); return c; };
(async () => {
  const out = { long: L.wordsOf(LONG) };
  let c = say(LONG);
  out.head = [c.all(), c.pages.map((p) => p[0]), L.sentences(LONG).every((s) => c.pages[0][1].includes(s.replace('&', '&amp;').replace('<b>', '&lt;b&gt;').replace('</b>', '&lt;/b&gt;'))), /^<!--assistant-inert-->/.test(c.pages[0][1])];
  out.note = c.note(); out.told = c.told().includes('has no toilet');
  // whole: one that asks, in whatever way or place; one nobody can see; one of ordinary length; one that is not a worker's
  const whole = (c, t) => L.sentences(t).every((s) => s.includes('<') || c.all().includes(s)) && c.pages.length === 0 && !/on your screen/.test(c.all());
  const ASK = `${LONG} Shall I book the train?`, EARLY = `${HEAD} Shall I book it? ${TAIL}`, UNLESS = `${HEAD} I will cancel the hotel unless you say no. ${TAIL}`;
  c = world(); c.T.add({ text: LONG }); const helper = c.T.list()[0]; if (helper) c.T.present(helper);
  out.whole = [whole(say(ASK), ASK), whole(say(EARLY), EARLY), whole(say(UNLESS), UNLESS), whole(say(LONG, { screenSeen: () => false }), LONG), whole(say(HEAD), HEAD), c.pages.length === 1,
    whole(say(LONG, {}, { pages: ['overview.html'] }), LONG)];
  c = say(LONG, { isMuted: () => true }); out.muted = [c.said.length, c.pages.length, c.T.list().length];
  // with a page of its own that one is shown, and no other is said to hold it all
  c = say(LONG, {}, { pages: ['trains.html'] }); out.own = [c.all(), c.pages.length, c.held];
  // cut off: what was only on the page is not lost; cut on the last line: it was presented
  c = say(LONG); c.speaking = true; c.J.emit('speech:piece', 'It is forty cheaper than the flight and Sam sleeps on the way.'); c.J.emit('addressed', { barge: true }); c.speaking = false;
  out.cut = [c.T.list().map((i) => i.name), /NOT heard to the end/.test(c.note())]; c.said.length = 0; c.pages.length = 0; c.T.hear('back to the oslo trip'); out.back = [c.all(), c.pages.length];
  c = say(LONG); c.speaking = true; c.J.emit('speech:piece', "It's all on your screen."); c.J.emit('addressed', { barge: true }); out.cutLast = [c.T.list().length, /only a part of it/.test(c.note())];
  // a request without a question mark is a request: none of these is left on the page alone
  const ENDS = ['I can delete the six old copies if you like.', 'Let me know whether I should delete them.', 'Tell me which of the two you want.', 'It waits for approval from you.', 'I will send it once you agree.', 'I need an okay from you.', 'Otherwise I order the blue one tonight.',
    'I will book it unless you\u2019d rather fly.', 'It is up to you.', 'You still have to choose a seat.', 'It goes out as soon as you confirm.', 'It goes ahead unless I hear from you.'];
  out.ends = ENDS.filter((e) => !whole(say(`${LONG} ${e}`), `${LONG} ${e}`));
  // bad news that comes late is said; with more of it, and a page of its own that may not hold it, all of it is
  const BAD = 'However, the payment to the firm failed twice.', LEAK = 'The second lock could not be opened.';
  c = say(`${LONG} ${BAD}`); out.bad = [c.all(), c.pages[0][1].includes(BAD)];
  c = say(`${LONG} ${BAD}`, {}, { pages: ['trains.html'] }); out.badOwn = [c.all(), c.note()];
  c = say(`${LONG} ${BAD} ${LEAK}`, {}, { pages: ['trains.html'] }); out.badTwo = whole(c, `${LONG} ${BAD} ${LEAK}`);
  // lines without full stops are sentences of their own
  const ROWS = Array.from({ length: 14 }, (_, i) => `- Cabin number ${i + 1} on the lower deck has two beds and a small window`);
  c = say(ROWS.join('\n')); out.rows = [L.wordsOf(c.all()), c.pages.length === 1 && c.pages[0][1].includes('Cabin number 14 on')];
  // through a worker: a report longer than what may be said is still whole on the page
  const HUGE = `${HEAD} ${Array.from({ length: 60 }, (_, i) => `Bed number ${i + 1} is free on the lower deck.`).join(' ')}`;
  c = world(); c.J.workers.start({ name: 'Oslo trip', brief: 'Compare the train, the bus and the flight to Oslo by price and time, and say which one to take.' });
  c.runs[0].onDone({ ok: true, text: HUGE, calls: 1, tokens: 1 }); await new Promise((r) => setTimeout(r, 1500));
  out.huge = [L.wordsOf(c.all()), c.pages.length === 1 && c.pages[0][1].includes('Bed number 60 is free'), /in its notes/.test(c.all() + (c.pages[0] || [])[1])]; out.brief = c.runs[0].text;
  // ...and one that asks keeps its question, with the reason and the risk before it
  const LAST = 'The old copies hold the only photos of the trip. Deleting them cannot be undone. Shall I delete them?';
  const huge = async (over, text) => { const c = world(over); c.J.workers.start({ name: 'Oslo trip', brief: 'Compare the train, the bus and the flight to Oslo by price and time, and say which one to take.' });
    c.runs[0].onDone({ ok: true, text, calls: 1, tokens: 1 }); await new Promise((r) => setTimeout(r, 1500)); return [c.all().startsWith(HEAD) && c.all().endsWith(LAST), c.all().length <= 1000, /Part of it is on your screen/.test(c.all()), /only in its notes/.test(c.all()), c.pages.length === 1 && c.pages[0][1].includes('Bed number 60 is free'), c.note()]; };
  out.asksHuge = [await huge({}, `${HUGE} ${LAST}`), await huge({ screenSeen: () => false }, `${HUGE} ${LAST}`)];
  // the same rule as for any answer: a table, its header and notes under the first lines are seen and not said, however short it all is
  const ANSWER1 = 'Take the early train, it is the cheapest. Ten of them in a day? Hardly.', T = '| Train | Leaves | Price |\n|---|---|---|\n| Early | 7:10 | 20 |\n| Late | 21:40 | 35 |';
  out.under = [`${ANSWER1}\n\n${T}`, `${ANSWER1}\n\nFares: from the site of the line; the map was not checked.\n\nTable: early 20, late 35 (from the board)`].map((t) => { const c = say(t); return [c.all(), c.pages.length === 1 && c.pages[0][1].includes('35')]; });
  c = world(); c.J.workers.start({ name: 'Oslo trip', brief: 'Compare the train, the bus and the flight to Oslo by price and time, and say which one to take.' });
  c.runs[0].onDone({ ok: true, text: `${HEAD}\n\n${T}\n${Array.from({ length: 60 }, (_, i) => `| Train ${i} | 7:10 | 20 |`).join('\n')}`, calls: 1, tokens: 1 }); await new Promise((r) => setTimeout(r, 1500)); out.under.push([c.all(), c.pages.length === 1]);
  // (a line that leads up to a long list: its first entries are said. More than one caution below the first lines: each of them)
  c = say(`I found these hotels by the harbour:\n\n${Array.from({ length: 10 }, (_, i) => `- Hotel number ${i + 1}: 80 euros a night, breakfast included, two minutes on foot`).join('\n')}`); out.leadsUp = [L.wordsOf(c.all()) <= 50, c.all().includes('Hotel number 1:'), c.all().includes('Hotel number 10'), c.pages.length];
  out.cautions = say('Take the Anchor, it is the quiet one.\n\nIt cannot be cancelled after Friday. The lift is out of order, so careful with the cases.\n\nSources: two review pages').all();
  // (plain talk a little longer than asked for is said to its end)
  const PLAIN = `${HEAD}\n\n${TAIL.split('. ').slice(0, 3).join('. ')}.`; c = say(PLAIN); out.plainWhole = [L.wordsOf(PLAIN) > 50, c.all() === PLAIN.replace(/\s+/g, ' '), c.pages.length];
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 700) })); process.exit(0); });
"""


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=60, env=dict(os.environ, NOTSKYNET_HOME=home))
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        o = {"error": (r.stderr or r.stdout)[-600:]}
    if o.get("error"):
        check("the reports run", False, o["error"]); return
    head = "The night train to Oslo is the one to take. It is forty cheaper than the flight and Sam sleeps on the way."
    b = o["brief"]
    check("a job is asked for 45 words and a page for the rest; a question of its own keeps its reason and its risk, whatever the length",
          "at most 45 words" in b and "120 words" not in b and "write one whenever there is more to tell" in b and "with its reason and its risk said right before it, also when that makes it longer" in b, b[-900:])
    check("a long report is said by its first sentences and says where the rest is; the page holds every sentence, marked as words from outside",
          o["long"] > 80 and o["head"] == [head + " It's all on your screen.", ["last-report.html"], True, True], str(o["head"]))
    check("the mind is told what was not heard, and can read all of it", "heard only a part of it" in o["note"] and "it is known now" not in o["note"] and o["told"], o["note"])
    check("said whole: a report that asks, one nobody can see, a short one, and an overview; a helper's long one is said short, with its page", o["whole"] == [True] * 7, str(o["whole"]))
    check("muted, it waits", o["muted"] == [0, 0, 1], str(o["muted"]))
    check("with a page of its own that page is shown, and no more is said of it", o["own"] == [head + " The page is on your screen.", 0, ["trains.html"]], str(o["own"]))
    check("said whole: a report that asks without a question mark", o["ends"] == [], str(o["ends"]))
    bad = "However, the payment to the firm failed twice."
    check("bad news that comes late is said before the screen is named", o["bad"] == [f"{head} {bad} It's all on your screen.", True] and o["badOwn"][0] == f"{head} {bad} The page is on your screen.", str((o["bad"], o["badOwn"][0])))
    check("...with a page of its own that may not hold it, more than one makes it whole, and the mind is told what is not known", o["badTwo"] is True and "NOT said and may not be on its page" in o["badOwn"][1] and "put on the screen" in o["note"], o["badOwn"][1])
    check("a list without full stops is not one sentence", o["rows"][0] <= 47 and o["rows"][1], str(o["rows"]))
    seen, unseen = o["asksHuge"]
    check("a report too long to be said keeps its question, reason and risk; the rest is shown, or said to be missing",
          seen[:5] == [True, True, True, False, True] and "put on the screen" in seen[5] and unseen[:5] == [True, True, False, True, False] and "NOT said" in unseen[5] and "known now" not in seen[5] + unseen[5], str(o["asksHuge"]))
    check("cut off in its first sentences it is kept, and goes on with what was only on the page", o["cut"] == [["Oslo trip"], True] and "forty cheaper" in o["back"][0] and "has no toilet" in o["back"][0] and "It's all on your screen" not in o["back"][0] and o["back"][1] == 0, str((o["cut"], o["back"])))
    check("...cut on its last line it was presented", o["cutLast"] == [0, True], str(o["cutLast"]))
    check("a report too long to be said is whole on the page", o["huge"][0] <= 47 and o["huge"][1:] == [True, False], str(o["huge"]))
    first = "Take the early train, it is the cheapest. Ten of them in a day? Hardly. It's all on your screen."
    check("a table with its header, and notes under the first lines, are seen and not said", o["under"] == [[first, True]] * 2 + [[head + " It's all on your screen.", True]], str(o["under"]))
    check("of a line and a long list its first entries are said, and the rest is seen", o["leadsUp"] == [True, True, False, 1], str(o["leadsUp"]))
    check("every caution below the first lines is said while there is room", o["cautions"] == "Take the Anchor, it is the quiet one. It cannot be cancelled after Friday. The lift is out of order, so careful with the cases. It's all on your screen.", o["cautions"])
    check("a report in plain sentences that is not long is said to its end", o["plainWhole"] == [True, True, 0], str(o["plainWhole"]))
    # the real answer to "would it be seen", taken from the display as it is written
    line = next((l for l in open(os.path.join(ROOT, "app", "features", "screen", "display.js"), encoding="utf-8") if "screenSeen:" in l), "")
    js = "const at = (here, busy, main, pops) => { const J = { s: {}, present: () => here, L: { busyNow: () => busy }, hasMain: () => main }, popupsOn = () => pops; return ({ %s }).screenSeen(); };" % line.strip()
    r = subprocess.run(["node", "-e", js + "console.log(JSON.stringify([at(true, '', false, true), at(true, '', true, false), at(false, '', true, true), at(true, 'full screen in a game', true, true), at(true, '', false, false)]))"], capture_output=True, text=True, timeout=30)
    check("the screen is seen with somebody there, nothing over it and a place for the page", r.stdout.strip() == "[true,true,false,false,false]", r.stdout + r.stderr[-300:])
