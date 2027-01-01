"""30 Dec 2026: "he makes long phrases quite often without showing it to me on screen. Almost everything he says must be shown
on screen with more details. The voice should just be like the short tldr." Counted over a week: of 247 answers of thirty words
or more, 57 had a page. The app does it now: his first lines and his closing question are said, the whole goes on the screen.
The real replies.js, phrasing.js and answerpage.js; the screen is made up."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const out = {};
function seen(o = {}) {
  const c = world(o); c.pages = [];
  c.J.showNow = (name, html) => { c.pages.push([name, html]); }; c.J.screenSeen = () => o.blind !== true;
  c.stream = (text) => { const id = `s${++c.n}`; for (let i = 7; i < text.length; i += 7) c.J.emit('harness', { k: 'text', text: text.slice(0, i), partial: true, id }); c.J.emit('harness', { k: 'text', text, final: true, id }); };
  return c;
}
const got = (c) => ({ said: c.said.join(' '), pages: c.pages.map((p) => p[1]), note: c.note('and tomorrow') });
const LIST = 'Take the Kestrel, it is the quiet one.\n\n## Why\n- **Noise**: 58 decibels\n- Price: 299 francs\n\n| Model | Price |\n|---|---|\n| Kestrel | 299 |\n\nShall I put it on your list?';
const TIGHT = 'Three things are left for the trip.\n- the tickets\n- the hotel in Porto Nova\n- a <script>alert(1)</script> charger';
const LONG = Array.from({ length: 9 }, (_, k) => `Reason number ${k + 1} is that the harbour is closed.`).join(' ');
let c = seen(); c.ask('which vacuum should I get'); c.answer(LIST); c.end(); out.list = got(c); out.name = c.pages[0] && c.pages[0][0];
c = seen(); c.ask('which vacuum should I get'); c.stream(LIST); c.end(); out.streamed = got(c);
c = seen(); c.ask('what is left'); c.stream(TIGHT); c.end(); out.tight = got(c);
c = seen(); c.ask('why is it late'); c.answer(LONG); c.end(); out.long = got(c);
c = seen(); c.ask('why is it late'); c.answer('It is late.\n\nThe harbour is closed.'); c.end(); out.short = got(c);
c = seen({ blind: true }); c.ask('which vacuum should I get'); c.answer(LIST); c.end(); out.blind = got(c);
c = seen(); c.ask('which vacuum should I get'); c.J.emit('display:written', 'own.html'); c.answer(LIST); c.end(); out.own = got(c);
c = seen(); c.J.on('reply:final', () => c.J.emit('display:shown', 'x')); c.ask('which vacuum should I get'); c.answer(LIST); c.end(); out.withIt = got(c);
c = seen(); c.J.pendingAsk = () => ({}); c.ask('which vacuum should I get'); c.answer(LIST); c.end(); out.waits = got(c);
c = seen(); c.J.explore = { claim: () => null, follow: () => false, active: () => true }; c.ask('and the price'); c.answer(LIST); c.end(); out.going = got(c);
c = seen(); c.ask('explain it in full'); c.answer(LONG); c.end(); out.full = got(c);
c = seen(); c.ask('Tell me a long tale about a lost kite.'); c.answer(LONG); c.end(); out.tale = got(c).said.split(' ').length;
{ const J = c.J, OTHER = Array.from({ length: 12 }, (_, i) => `The forecast for Bergen has showers number ${i} coming.`).join(' ');
  const go = (t, reply = LONG) => { c.said.length = 0; J.emit('heard', t); J.s.lastUserText = t; const m = `[They cut you off while you were saying: "${LONG.slice(0, 300)}". They had heard 2 of its 9 sentences; NOT heard: "${LONG.slice(300, 700)}". Keep the thread and go on from there.] ${t}`; J.emit('request', { text: m, raw: m }); J.emit('harness', { k: 'user' }); c.answer(reply); c.end(); return got(c).said.split(' ').length; };
  const story = () => { c.ask('Tell me a long tale about a lost kite.'); c.answer(LONG); c.end(); };
  // a remark, one misheard, one with no such word in it, a second one on top; then something else asked for, with and without a question mark
  out.goesOn = [go('Oh, lovely.'), go('Haw clever kite.'), go('Poor old man.'), go('What colour is it?'), go('Did the ' + LONG.toLowerCase().match(/\b(?!the|and|was)[a-z]{4,}\b/)[0] + ' come back?')];
  for (const [no, r] of [['What is the weather in Bergen?', OTHER], ['Tell me the weather in Bergen.', OTHER], ['No, something else.', OTHER], ['Just give me the short version.', LONG], ['Tell me the ending in one sentence.', LONG], ['Open the notes app.', LONG]]) { story(); out.goesOn.push(go(no, r)); } }
c = seen(); { const note = '[They said this while you were still working on what they asked before ("tell me a story"). Do not go on with the step.] What about Bergen?'; c.said.length = 0; c.J.emit('heard', 'What about Bergen?'); c.J.s.lastUserText = 'What about Bergen?'; c.J.emit('request', { text: note, raw: note }); c.J.emit('harness', { k: 'user' }); c.answer(LONG); c.end(); out.note = got(c).said.split(' ').length; }
c = seen(); c.ask('write to Robin that I come'); c.stream('Changed: "I come on Sunday, but I will be late." Want it sent?\n\n> **To:** Robin Vale\n> **Re:** Sunday choir\n>\n> I come on Sunday, but I will be late.'); c.end(); out.mail = c.said.join(' ');
out.about = ['Tell me a bit about that story', 'Tell me the top news story', 'Read me a quick summary of the story', 'Tell me a very long fairy tale', 'Tell me a story', 'Walk me through repotting a plant, step by step', 'Walk me through it'].map((x) => require('./app/features/voice/phrasing.js').wantsAll(x));
c = seen(); c.ask('explain why it is late'); c.answer(LONG); c.end(); out.explain = got(c);
c = seen(); c.ask('which vacuum should I get'); c.narrate(LIST); c.answer('I noted it.'); c.end(); out.before = got(c);
// what a review of 30 Dec found
const VERDICT = '## Verdict\n\nTake the Kestrel now.\n\n- a\n- b';
for (const how of ['answer', 'stream']) { c = seen(); c.ask('which one'); c[how](VERDICT); c.end(); out['verdict_' + how] = got(c); }
c = seen(); c.ask('read it out to me'); c.stream('Here is what is left:\n- the tickets\n- the hotel\n- the charger'); c.end(); out.colon = got(c);
c = seen(); c.ask('which one'); c.answer('[chuckle] ' + LIST.replace('Shall', '[happy] Shall')); c.end(); out.sounds = got(c);
c = seen(); c.ask('which one'); c.J.emit('display:written', 'own.html'); c.answer(LIST); c.end(); const was = Date.now; Date.now = () => was() + 60e3; c.answer('The flights are compared.\n\n- Tap 210\n- Swiss 260'); Date.now = was; out.next = [c.pages.length, (c.pages[0] || ['', ''])[1]];
c = seen(); c.ask('show me the budget page'); c.J.emit('harness', { k: 'tool', name: 'Bash', input: { command: 'python pages.py show budget' } }); c.answer('Food went up.\n\n- Rent 1\n- Food 2'); c.end(); out.again = got(c);
c = seen(); c.J.emit('request', { raw: '[They have just called you after a while]', text: 'x' }); c.answer('Your parcel is here. Was that you?'); c.end(); c.J.emit('request', { raw: 'not now', text: 'not now' }); c.answer('By the way, Porto Nova play at eight.\n\n- one\n- two'); c.end(); out.going2 = c.pages.length;
c = seen(); c.ask('how does it go'); c.answer('```js\nconst a = 1;\n\nconst b = 2;\n```\n\nIt works.'); c.end(); out.code = got(c);
const TABLE = '| Model | Price |\n|---|---|\n| Kestrel | 299 |';
const each = (q, text) => ['answer', 'stream'].map((how) => { c = seen(); c.ask(q); c[how](text); c.end(); return [c.said.join(' '), c.pages.length]; });
out.underHead = each('which one', '# Verdict\nTake the Kestrel now, it is quiet.\n\n- a\n- b');
out.tableFirst = each('which one', `${TABLE}\n\nThe Kestrel is the cheaper one.`); out.detail = each('compare them in detail', `Take the Kestrel.\n\n${TABLE}\n\nIt is the quiet one.`);
out.soundLine = each('which one', '[happy]\n\nTake the Kestrel.\n\n- a\n- b'); out.headShort = each('how is it', '## The Kestrel wins\n\nIt is quiet.\n\nIt is cheap.');
c = seen(); c.J.emit('request', { raw: '[They have just called you after a while]', text: 'x' }); c.answer('Your parcel is here. Was that you?'); c.end(); c.ask('compare the two flights for me'); c.answer('Here it is.\n\n- one\n- two'); c.end(); out.asksElse = c.pages.length;
// what is said is the first paragraph, and his own question if it closes the answer
out.second = each('is it open', 'The harbour is closed until Friday.\n\nThe ferry goes from the north quay.');
out.question = each('is it open', 'The harbour is closed until Friday.\n\nThe ferry goes from the north quay. Shall I book it?');
out.quoted = each('write to Robin', 'Here is a note for Robin.\n\n> The choir sings on Sunday.\n> Will you come?');
out.long1 = each('is it open', `${Array.from({ length: 5 }, (_, k) => `Reason number ${k + 1} is that the harbour is closed.`).join(' ')} Shall I look for another one?\n\nThe ferry goes from the north quay.`);
// a table, a rule and a line of links in the middle of prose, for someone who sees no screen
c = seen({ blind: true }); c.ask('which one'); c.stream('Take the Kestrel.\n| Kestrel | 299 |\n---\nIt is quiet.\nSources: [a shop](https://example.org)'); c.end(); out.rows = c.said.join(' ');
// with a page of his own up already nothing more is drawn: what stands below his first lines is not lost
c = seen(); c.ask('is it open'); c.J.emit('display:written', 'own.html'); c.answer('The harbour is closed until Friday.\n\nThe ferry goes from the north quay.'); c.end(); out.noPage = got(c).said;
// "[whole]", the mind's own mark that they asked for all of it: the limit is lifted, and what stands below the first lines is still only shown
const ALL = 'For the lamp soup you need two onions, one leek, three carrots, half a pumpkin, a litre of stock, a cup of cream, some thyme, a pinch of salt, black pepper, four slices of old bread, a spoon of butter, a handful of chives, and, if you have it, a small glass of white wine. It all goes in one pot, in that order, on a low flame for forty minutes, with the cream at the very end.', BELOW = '\n\n## Soup\n- Onions: 2\n- Leek: 1';
out.whole = each('what goes in it', '[whole] ' + ALL + BELOW); out.unmarked = each('what goes in it', ALL + BELOW)[0][0].split(' ').length;
out.toned = each('what goes in it', '[happy] [whole] ' + ALL + BELOW); out.twice = each('read out the whole list, start to finish', ALL + BELOW);
out.titled = each('start to finish', ALL + '\n\nThe soup, for four:\n| Thing | How much |\n|---|---|\n| Leek | 1 |');
const TALE = Array.from({ length: 5 }, (_, k) => `Part ${k + 1} of the tale of the kite, which flew over the harbour and the lamps and the choir on the hill.`);
out.parts = each('what happened to the kite', '[whole] ' + TALE.join('\n\n')); out.items = each('what is left', '[whole] Here it is:\n- the tickets\n- the hotel');
out.names = ['Around 1916, E. C. Vale made one. It was good.', 'He said, "Mr. Vale, come here." It worked.', 'He said, \u201cMr. Vale, come here.\u201d It worked.', 'Take vitamin C. Then rest.'].map((t) => require('./app/features/voice/phrasing.js').sentences(t).length);
c = seen({ blind: true }); c.ask('what goes in it'); c.answer('[whole] ' + ALL + BELOW); c.end(); out.wholeBlind = got(c);
// ...but an opening that names no items, for someone who cannot look: the items below it are said, and nothing of it twice
const OPEN = 'Right, this is the soup Clara makes for the choir every autumn, and it keeps for a week, so take the big red pot from the top shelf. You need onions, stock and lamp oil.\n\n## What goes in\n- Two onions, chopped small\n- 4 large carrots\n- A litre of stock\n- Lamp oil\n\nWant the method next?';
// (the mark that they cannot see it holds for this very answer, before its length is decided)
const marked = (c) => { c.marks = []; c.J.understood = (m) => { c.marks.push(m); if (m === 'no screen') c.J.awayFromScreen = () => true; }; return c; };
out.kitchen = ['answer', 'stream'].map((how) => { c = marked(seen()); c.ask('read me all of it, I am by the kettle'); c[how]('[no screen] [whole] ' + OPEN); c.end(); return c.said.join(' '); });
out.blindItems = ['answer', 'stream'].map((how) => { c = seen({ blind: true }); c.ask('what goes in it'); c[how]('[whole] ' + OPEN); c.end(); return c.said.join(' '); });
// a mark is heard by nobody, in any order or case, and counts only in the answer to words of theirs: not in a report's, not in a turn of the app's own
const mark = (text, note, how) => { c = marked(seen()); if (note) { c.J.emit('request', { raw: note, text: note }); c.J.emit('harness', { k: 'user' }); } else c.ask('that is the door'); c[how](text); c.end(); return [c.said.join(' '), [...new Set(c.marks)].join()]; };
out.marks = ['answer', 'stream'].flatMap((how) => [mark('[away] Go, take it.', '', how), mark('[happy] [Alone] [no screen] Good to hear.', '', how), mark('[away] -', '', how), mark('[away]', '', how), mark('[alone] The lamps are found.', '[What you set going has come back.]', how), mark('It says [alone] on the lamp.', '', how)]);
c = marked(seen()); c.ask('look at the lamps'); c.answer('I will.'); c.end(); c.J.emit('harness', { k: 'text', text: '[alone] The lamps are found.', final: true, id: 'late' }); out.marks.push([c.said.join(' '), c.marks.join()]);
c = seen(); c.ask('what goes in it'); c.J.emit('display:written', 'own.html'); c.answer('[whole] ' + ALL + BELOW); c.end(); out.wholePage = got(c);
// an account they asked for, or a later paragraph with a caution, is said to its end when it is plain talk and not long; notes, and talk that is long are not
const ENDS = ['Clara built a kite of old sails and flew it from the harbour wall. It was seen from three islands.', 'One night the line broke, and the kite went north over the sea.', 'Years later a boy found it on a beach in the north, and it still flew. Sleep well.'], flat = ENDS.join(' ');
out.plain = each('tell me about Clara', ENDS.join('\n\n')); out.flat = flat; out.oneBlock = each('who was Clara', `${flat} They keep it in the hall by the harbour now.`).map(([s]) => s.split(' ').length);
out.catch = each('is it open', 'The harbour is closed until Friday.\n\nThe ferry goes from the north quay. Be careful on the steps.');
out.notes = [...each('is it open', 'The harbour is closed until Friday.\n\nNotes: seen on the site of the port; the map is from May.')];
out.longer = each('who was Clara', `${ENDS[0]}\n\n${LONG}`);
out.goShorter = ['Yeah go on, but shorter.', 'Go on then.', 'Carry on, quickly.', 'Can we go on Saturday?', "Go on, what's the forecast?"].map((q) => each(q, LONG).map(([s]) => s.split(' ').length));
// nobody sees the screen: an entry told in words is not read again from the list under it, and one that was not told is
const CAL = 'The dentist is on Friday at quarter past eight, in Harbour Street. Choir is on Sunday at six.\n\n- Fri 1 Jan, 20:15-21:15: Dentist, Harbour Street 4\n- Sun 3 Jan, 18:00-19:30: Choir\n- Mon 4 Jan, 09:00: Ferry to the islands';
out.calendar = [CAL, CAL.replace('\n\n', '\n')].flatMap((cal) => ['answer', 'stream'].map((how) => { c = seen({ blind: true }); c.ask('what is ahead'); c[how](cal); c.end(); return c.said.join(' '); }));
// ...in full, day and hour and all, when it was not that very day and hour that he told
out.untold = [['You have two calls with Robin, the first at ten.', '10:00 Call with Robin', '15:30 Call with Robin'],
  ['Choir is on Monday at seven this week, and there is a second evening.', 'Mon 4 Jan, 19:00: Choir', 'Thu 7 Jan, 20:30: Choir'],
  ['Choir is on Monday at half past seven.', 'Mon 4 Jan, 19:00: Choir', 'Mon 11 Jan, 19:45: Choir'],
  ['Take the ferry at eight, it is the quickest.', '08:00 ferry, arrives 09:10', '10:00 ferry, arrives 11:40', '14:30 ferry, arrives 16:10'],
  ['Light the lamp at eight.', '08:00: the lamp', '20:00: the lamp'],
  ['The ferry leaves at eight. Choir is on Sunday.', '08:00: Choir'], ['Choir is on Friday at six.', 'Fri 1 Jan, 18:00: Choir, hall 12']].map(([first, ...l]) => { c = seen({ blind: true }); c.ask('what is ahead'); c.answer(`${first}\n\n${l.map((x) => `- ${x}`).join('\n')}`); c.end(); const s = c.said.join(' '); return l.map((x) => s.includes(x)); });
// not at the screen, said some requests ago (mind/requests.js remembers it): what stands below is said, up to seventy-five words, and the page is there for later
const gone = (q, text, how = 'answer', note) => { c = seen(); c.J.awayFromScreen = () => true; if (note) { c.J.s.lastUserText = q; c.J.emit('request', { raw: note, text: note }); c.J.emit('harness', { k: 'user' }); } else c.ask(q); c[how](text); c.end(); return [c.said.join(' '), c.pages.length]; };
const THREE = 'I would take the Kestrel, it is the quiet one.\n\nThe Osprey is stronger but louder, and costs forty more. The Heron is the cheap one, and its battery lasts twenty minutes.';
out.gone = [...['answer', 'stream'].map((h) => gone('which vacuum should I get', THREE, h)), gone('which vacuum should I get', THREE, 'answer', '[What you set going has come back, and they are free to hear it. Vacuums: x]'), gone('which vacuum should I get', LIST)];
out.goneLong = gone('why is it late', Array.from({ length: 20 }, (_, k) => `Reason number ${k + 1} is that the harbour is closed.`).join(' '))[0].split(' ').length;
// at the screen: what they asked about is never what is left out, in their own days and where they want advice; the detail still is
const WEEK = 'A quiet one, mostly.\n\nThe dentist is on Friday at quarter past eight, and choir is on Sunday at six.', DO = 'That is a hard one, and nothing has to be settled tonight.\n\nThe kinder people count for a lot, if the money still covers your life.';
out.askedAbout = [['What\'s on this week?', WEEK], ['Do I have anything on tomorrow?', WEEK], ['What does my week look like?', WEEK], ...['How does my week look?', 'Am I free on Friday?', 'Any plans for the weekend?', "What's happening this week?", 'Do I have any appointments?', 'Run me through the week.', "What's the plan for this week?", "How's Sunday looking?"].map((q) => [q, WEEK]), ['What do I do?', DO], ['What would you do?', DO]].map(([q, t]) => each(q, t).every(([s]) => s === t.replace('\n\n', ' ')));
// ...but not once more what the first lines told, in figures; another thing at that hour or on that day, and it is said
const NEXT = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'][(new Date().getDay() + 1) % 7];
out.again2 = [['The choir is tomorrow at quarter past eight, in the old church.', `${NEXT} 2 Jan, 20:15, choir, Harbour Street 4.`, 0], ['Two calls, at ten and half past three.', 'At 10:00 the call is with Robin, at 15:30 the call is with Clara.', 0], ['The ferry goes tomorrow at twelve past one.', `${NEXT} 2 Jan, 13:12, ferry, north quay.`, 0],
  ['Tomorrow the dentist is at nine.', 'The choir sings at nine in the evening.', 1], ['Tomorrow you have the dentist at nine.', 'Robin also comes by tomorrow, for the blue lamp.', 1], ['Tomorrow morning is free.', "Clara's birthday is tomorrow, and there is no present yet.", 1], ['Football with Sam on Saturday, the ferry on Sunday.', 'On Sunday the choir needs you too, and on Saturday Robin moves house.', 1], ['Choir at six, and that is it.', 'The ferry goes at half past nine.', 1]].map(([a, b, w]) => each("What's on tomorrow?", `${a}\n\n${b}`).every(([s]) => s === (w ? `${a} ${b}` : a)));
out.slant = require('./app/features/screen/answerpage.js').page('Two lamps.\n\n*One more, for later.* It is 2 * 3 * 4 wide, **and *very* old**.', '');
out.detail2 = [['Who sings in the choir?', WEEK], ['When does the ferry leave?', 'At nine, from the north quay.\n\nOn Saturday it leaves at eleven, and on Sunday there is none.'], ['What\'s on my screen?', WEEK], ['Should I take the ferry?', 'Yes, take the one at nine.\n\nThe bus is cheaper, but it goes at six.'], ["What's the weather on Saturday?", 'Dry, with a light wind.\n\nSunday brings rain from the west.']].map(([q, t]) => each(q, t).every(([s]) => s === t.split('\n\n')[0]));
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    from replyworld import WORLD
    home = tempfile.mkdtemp(prefix="assistant-tldr-")
    r = subprocess.run(["node", "-e", WORLD + JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the answers ran", False, (r.stderr or r.stdout)[-600:]); return
    want = "Take the Kestrel, it is the quiet one. Shall I put it on your list?"
    a = o["list"]
    check("his first lines and his closing question are said, and nothing of the list", a["said"] == want, a["said"])
    page = (a["pages"] or [""])[0]
    check("the whole of it is on the screen, drawn by the app: the words said, the list, the table", len(a["pages"]) == 1 and o["name"] == "answer.html" and "<b>Noise</b>: 58" in page and "<td class=\"num\">299</td>" in page and "Take the Kestrel" in page and "<h1 data-view=\"small\">Which vacuum should I get</h1>" in page and "<h2>Why</h2>" in page, page)
    check("...and his mind is told so, not that they missed it", "on their screen. Do not say it again" in a["note"] and "NOT what came after" not in a["note"], a["note"])
    check("...and that what stands only there is named when they ask whether that is all", "asked whether that is all, name what stands only there" in a["note"], a["note"])
    check("the same while the answer is still being written", o["streamed"]["said"] == want and len(o["streamed"]["pages"]) == 1, str(o["streamed"])[:300])
    t = o["tight"]
    check("a list right under the first line is shown, not read out", t["said"] == "Three things are left for the trip." and len(t["pages"]) == 1, t["said"])
    check("no text can bring a tag of its own", "<script" not in t["pages"][0] and "&lt;script&gt;" in t["pages"][0], t["pages"][0][-200:])
    check("one long paragraph: some forty words are said, all of it is shown", len(o["long"]["said"].split()) <= 40 and o["long"]["said"].endswith("closed.") and "number 9" in o["long"]["pages"][0], o["long"]["said"])
    check("a short answer is simply said, with no page", o["short"]["said"] == "It is late. The harbour is closed." and not o["short"]["pages"], str(o["short"]))
    check("nobody can see the screen: it is said as before", "58 decibels" in o["blind"]["said"] and not o["blind"]["pages"], str(o["blind"]))
    check("a page he wrote himself, or one that comes with the answer, is not covered", not o["own"]["pages"] and not o["withIt"]["pages"] and "NOT what came after" in o["own"]["note"], str([o["own"], o["withIt"]])[:400])
    check("a question that waits for their yes changes nothing: the app puts it itself", o["waits"]["said"] == want and len(o["waits"]["pages"]) == 1, o["waits"]["said"])
    check("an overview he is going through is not covered either", not o["going"]["pages"], str(o["going"])[:300])
    told = [s for s, _ in o["gone"]]
    check("not at the screen, said earlier: all three are told, also in a report that comes back by itself, with the page there for later", all("Osprey" in s and "Heron" in s for s in told[:3]) and "58 decibels" in told[3] and o["gone"][3][1] == 1, str(o["gone"]))
    check("...within the limit of a talk with no screen", 60 < o["goneLong"] <= 75, str(o["goneLong"]))
    check("at the screen, what they asked about in their own days, or what to do, is said; the detail beside an answer is not", o["askedAbout"] == [True] * 13 and o["detail2"] == [True] * 5, str([o["askedAbout"], o["detail2"]]))
    check("...what the first lines told already is not read again from the lines under them", o["again2"] == [True] * 8, str(o["again2"]))
    check("one star on either side is slanted on the page, a sum is not", "<i>One more, for later.</i>" in o["slant"] and "2 * 3 * 4" in o["slant"] and "<b>and <i>very</i> old</b>" in o["slant"], o["slant"])
    check("a tale is told whole, also when he goes on with it after a remark, however it was heard; anything else is answered short again", o["tale"] == 81 and [n > 40 for n in o["goesOn"]] == [True] * 5 + [False] * 6, str([o["tale"], o["goesOn"]]))
    check("the lines over a message that was just said are not read out after his question", o["mail"].endswith("Want it sent?"), o["mail"])
    check("...by their own words, not by the note of the app around them; a summary or the news is no tale", o["note"] <= 40 and o["about"] == [False, False, False, True, True, False, True], str([o["note"], o["about"]]))
    check("\"in full\" is said in full; \"explain\" is said short and shown", len(o["full"]["said"].split()) == 81 and len(o["explain"]["said"].split()) <= 40 and len(o["explain"]["pages"]) == 1, str([o["full"]["said"][-60:], o["explain"]["said"][-60:]]))
    check("a list written before he went on working is on the screen too", len(o["before"]["pages"]) == 1 and "58 decibels" in o["before"]["pages"][0], str(o["before"])[:300])
    for how in ("answer", "stream"):
        check(f"a heading at the top is not the verdict ({how})", o["verdict_" + how]["said"] == "Take the Kestrel now.", o["verdict_" + how]["said"])
    check("read out while it is written, a list after a colon keeps its first item", all(x in o["colon"]["said"] for x in ("tickets", "hotel", "charger")), o["colon"]["said"])
    check("his sounds are never printed", "[" not in o["sounds"]["pages"][0] and "chuckle" not in o["sounds"]["pages"][0] and "happy" not in o["sounds"]["note"], str(o["sounds"])[:500])
    check("what comes by itself after an answer has a page of its own, with nothing of the one before", o["next"][0] == 1 and "Tap 210" in o["next"][1] and "Kestrel" not in o["next"][1], str(o["next"]))
    check("a page he brings up again is not covered", not o["again"]["pages"], str(o["again"])[:300])
    check("a short answer of theirs in the catch-up leaves its page up", o["going2"] == 0, str(o["going2"]))
    check("code is shown, and what follows it is said", o["code"]["said"] == "It works.", o["code"]["said"])
    check("a line right under the heading is said once", all("Kestrel now" in s and s.count("Kestrel") == 1 and "Verdict" not in s and p == 1 for s, p in o["underHead"]), str(o["underHead"]))
    check("a table is on the screen, wherever it stands and however they asked", all(p == 1 and s for s, p in o["tableFirst"] + o["detail"]), str([o["tableFirst"], o["detail"]]))
    check("a sound on its own line does not swallow the first words", all("Take the Kestrel." in s and p == 1 for s, p in o["soundLine"]), str(o["soundLine"]))
    check("a heading that is not said is shown", all(p == 1 for s, p in o["headShort"]), str(o["headShort"]))
    first = "The harbour is closed until Friday."
    north = " The ferry goes from the north quay."
    check("a second paragraph, however short, is on the screen and not said", o["second"] == [[first, 1]] * 2, str(o["second"]))
    check("...but his own question at the end of it is", o["question"] == [[first + " Shall I book it?", 1]] * 2, str(o["question"]))
    check("...and so is one with a caution in it", o["catch"] == [[first + north + " Be careful on the steps.", 1]] * 2, str(o["catch"]))
    check("an account they asked for is said to its ending, and stands on the screen; one paragraph that is not long is never cut", o["plain"] == [[o["flat"], 1]] * 2 and o["oneBlock"] == [61, 61], str([o["plain"], o["oneBlock"]]))
    check("...but notes, or talk that runs on below the first lines are only shown", o["notes"] == [[first, 1]] * 2 and all(len(s.split()) <= 40 and p == 1 for s, p in o["longer"]), str([o["notes"], o["longer"]]))
    check("\"go on\" lifts the limit with more said after it, a day out or another question does not", o["goShorter"][:3] == [[81, 81]] * 3 and len(o["goShorter"]) == 5 and max(sum(o["goShorter"][3:], [])) <= 40, str(o["goShorter"]))
    check("...and an entry is left out only when its own day and hour were told", o["untold"] == [[True, True], [False, True], [True, True], [True, True, True], [True, True], [True], [True]], str(o["untold"]))
    check("with no screen to look at, an entry he told is not read again from the list, and one he did not tell is", all(s.count("entist") == 1 and s.count("hoir") == 1 and "20:15" not in s and "21" not in s and "Ferry to the islands" in s for s in o["calendar"]), str(o["calendar"]))
    check("...and a question in a text he quotes is not his", o["quoted"] == [["Here is a note for Robin.", 1]] * 2, str(o["quoted"]))
    check("a first paragraph a little over the limit is said whole, once, its question last", all(s.count("Reason") == 5 and s.count("Shall") == 1 and s.endswith("another one?") and p == 1 for s, p in o["long1"]), str(o["long1"]))
    check("a row of a table, a rule and a line of links are never read out, also between two sentences", o["rows"] == "Take the Kestrel. It is quiet.", o["rows"])
    check("when no page of the answer comes, its second paragraph is said", o["noPage"] == first + " The ferry goes from the north quay.", o["noPage"])
    alls = " ".join(o["whole"][0][0].split())
    check("marked as whole, every item is said, however he asked, and the list below it is shown and not read out", alls.startswith("For the lamp soup") and alls.endswith("at the very end.") and o["whole"] == [[alls, 1]] * 2 and o["unmarked"] < 45, str([o["whole"], o["unmarked"]]))
    check("...with a sound of his in front, too", all(s.endswith("at the very end.") and "whole" not in s and p == 1 for s, p in o["toned"]), str(o["toned"]))
    check("...and by their own words: the list is not read out after the spoken lines, nor the line over a table", o["twice"] == [[alls, 1]] * 2 and o["titled"] == [[alls, 1]] * 2, str([o["twice"], o["titled"]]))
    check("...a tale in several paragraphs is told to its end, and items under a short line are read", all(s.count("of the tale") == 5 for s, _ in o["parts"]) and all("tickets" in s and "hotel" in s for s, _ in o["items"]), str([o["parts"], o["items"]]))
    check("...and with no screen it is not said twice either", o["wholeBlind"]["said"] == alls and not o["wholeBlind"]["note"], str(o["wholeBlind"]))
    read = [s for s in o["kitchen"] + o["blindItems"]]
    turn = [["Go, take it.", "away"], ["[happy] Good to hear.", "alone,no screen"], ["", "away"], ["", "away"], ["The lamps are found.", ""], ["It says [alone] on the lamp.", ""]]
    check("what his mind marks before its answer is heard by nobody, whole or as it is written, and counts only in the answer to words of theirs", o["marks"] == turn * 2 + [["I will.", ""]], str(o["marks"]))
    check("...asked for all of it with no screen to look at, the items under a long opening are said, with their amounts and without the heading, the closing question last", len(read) == 4 and all(all(x in s for x in ("Two onions, chopped small.", "4 large carrots.")) and s.count("amp oil") == 1 and "What goes in" not in s and s.endswith("Want the method next?") for s in read), str(read))
    check("...and what was left to a page of his own is told to his mind", "on their screen. Do not say it again" in o["wholePage"]["note"], str(o["wholePage"])[:500])
    check("initials and titles in a name end no sentence, a closing quote does", o["names"] == [2, 2, 2, 2], str(o["names"]))
    check("a request in the middle of the catch-up is a request", o["asksElse"] == 1, str(o["asksElse"]))
