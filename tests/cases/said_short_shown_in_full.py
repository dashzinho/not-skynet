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
    check("the same while the answer is still being written", o["streamed"]["said"] == want and len(o["streamed"]["pages"]) == 1, str(o["streamed"])[:300])
    t = o["tight"]
    check("a list right under the first line is shown, not read out", t["said"] == "Three things are left for the trip." and len(t["pages"]) == 1, t["said"])
    check("no text can bring a tag of its own", "<script" not in t["pages"][0] and "&lt;script&gt;" in t["pages"][0], t["pages"][0][-200:])
    check("one long paragraph: some forty words are said, all of it is shown", len(o["long"]["said"].split()) <= 40 and o["long"]["said"].endswith("closed.") and "number 9" in o["long"]["pages"][0], o["long"]["said"])
    check("a short answer is simply said, with no page", o["short"]["said"] == "It is late. The harbour is closed." and not o["short"]["pages"], str(o["short"]))
    check("nobody can see the screen: it is said as before", "58 decibels" in o["blind"]["said"] and not o["blind"]["pages"], str(o["blind"]))
    check("a page he wrote himself, or one that comes with the answer, is not covered", not o["own"]["pages"] and not o["withIt"]["pages"] and "NOT what came after" in o["own"]["note"], str([o["own"], o["withIt"]])[:400])
    check("while a question waits for their yes everything is said", "58 decibels" in o["waits"]["said"], o["waits"]["said"])
    check("an overview he is going through is not covered either", not o["going"]["pages"], str(o["going"])[:300])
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
    check("a request in the middle of the catch-up is a request", o["asksElse"] == 1, str(o["asksElse"]))
