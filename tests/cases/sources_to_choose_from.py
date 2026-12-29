"""26 Dec 2026: beside their documents the brain may read their calendar and their browser. In "What
it may read" each is a word at the top; the page only asks, the brain's own window decides. No address is typed or shown here.
The real page runs in node, on a made-up brain."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402

JS = r"""
const base = { possible: true, barred: '', running: true, waits: 0, of: 0, lines: 0, held: 0, aside: 0, once: 40, night: 10, reader: 'Halden', leaves: true, names: { documents: 'Documents', history: 'Browser history', calendar: 'Calendar' }, others: { history: '', calendar: '' } };
const S = { documents: { ...base, mode: '' }, calendar: { ...base, mode: '', what: 'Titles and times.', kept: 'Private ones are left out.', how: { once: 'Now, once.', nightly: 'What changed.' }, ready: false, none: 'First give it your address.', connect: 'python -m brain sources calendar connect' } };
const folder = (path, chosen) => ({ path, chosen: !!chosen, all: 3, free: 3, private: 0, away: 0, inside: [] });
const posts = [], before = fetch;
set('fetch', async (u, o) => { const say = (x) => ({ ok: true, status: 200, headers: { get: () => '1' }, json: async () => x });
  if (u === '/api/ask') { const b = JSON.parse(o.body); posts.push(b); if (b.name && b.folders.length) return { ok: false, status: 400, json: async () => { throw new Error('nothing'); } }; return   /* (as server.py does) */ say(S.no ? { ok: false, say: 'Left as it is.' } : { ok: true, say: 'Done.' }); }
  if (u.startsWith('/api/papers')) return say({ folders: [folder('D:\\Papers', S.chosen), folder('D:\\Letters', false)] }); if (u.startsWith('/api/reads')) return say(JSON.parse(JSON.stringify(S[u.split('source=')[1] || 'documents']))); return before(u, o); });
const text = (e) => e.textContent.replace(/\s+/g, ' ').trim(), win = () => ids.wins.children.find((e) => !e.classList.contains('gone'));
const button = (t) => win().all().find((e) => e.tagName === 'BUTTON' && text(e).startsWith(t)), press = async (t) => { const b = button(t); if (!b || b.disabled) return false; b.onclick({}); await rest(); return true; };
const door = ids.new.all().concat(ids.plugs.all()).find((e) => e.tagName === 'BUTTON' && text(e).startsWith('Get to know me')); door.onclick({}); await rest();
out.documents = [!!button('Calendar'), !!button('Browser'), text(win()).includes('From which folders')];
await press('Calendar'); out.first = [text(win()), !!button('Every night'), win().all().some((e) => e.tagName === 'INPUT')];
S.calendar.ready = true; await pass(6000); await press('Every night'); S.calendar.mode = 'nightly'; S.calendar.lines = 3; await pass(6000);
out.on = [text(win()), await press('Stop reading'), await press('Take it all back')];
await press('Documents'); out.back = text(win()).includes('From which folders'); out.posts = posts.splice(0);
const lit = (t) => button(t)?.attributes?.['aria-checked'] ?? button(t)?.ariaChecked, save = () => !!button('Save this change');
await press('Run now'); out.now = [posts.map((p) => p.turn), text(win()).includes('Done.')]; { const t = text(win()); out.above = [t.indexOf('Run now') < t.indexOf('Calendar'), t.split('Run now').length, /instead of tonight: [^.]*\./.exec(t)?.[0]]; } posts.splice(0);
await press('Every night'); out.none = [posts.length, text(win()).includes('Pick a folder first')];
await press('Papers'); S.no = true; out.pending = save(); await press('Save this change'); out.refused = [posts.length, lit('Every night'), text(win()).includes('Left as it is.')];
S.no = false; S.documents.mode = 'nightly'; await press('Every night'); out.yes = [posts.length, posts.at(-1).turn, posts.at(-1).folders, lit('Every night'), save()];
await press('Every night'); out.again = [posts.length, text(win()).includes('It is on already.')];
await press('Letters'); out.changed = [posts.length, save()]; await press('Save this change'); out.saved = [posts.at(-1).folders.length, save()];
S.history = { ...S.calendar, mode: '', ready: true, connect: '' }; await press('Browser'); posts.splice(0); await press('Every night'); await press('Once'); out.other = [posts.map((p) => [p.turn, p.name, p.folders]), text(win()).includes('Done.')]; await press('Documents');
{ const line = async (g, running = true) => { S.documents = { ...S.documents, running, going: g }; await pass(6000); return /(?:Reading now|Done\. Last|It could not|The brain is not running, so|It has not read)[^.]*\./.exec(text(win()))?.[0]; }, now = Date.now() / 1000;
out.ran = [await line({ talks: true, queue: { history: [3, 34] }, stuck: false, last: now }), await line({ talks: false, queue: {}, stuck: false, last: now }), await line({ talks: false, queue: { history: [3, 34] }, stuck: true, last: now }), await line({ talks: false, queue: {}, stuck: false, last: 0 }, false)]; S.documents.running = true; }
S.documents.mode = 'off'; await press('Off'); out.off = [posts.at(-1).turn, lit('Every night')]; out.names = text(win());
"""


def run(check):
    o, err = page(JS)
    o = o or {}
    why = err or json.dumps(o)[:900]
    check("the calendar and the browser stand beside the documents", o and o["documents"] == [True, True, True], why)
    check("before its address was given it says what to type and offers no reading, and no field for it", o and "sources calendar connect" in o["first"][0] and "First give it" in o["first"][0] and o["first"][1:] == [False, False], why)
    check("what is read, what is left out and who reads it are said", o and all(t in o["on"][0] for t in ("Titles and times.", "Private ones are left out.", "It goes to Halden", "Every night it reads what is new", "3 things kept")), why)
    check("the page only asks, by name and without folders", o and [(p["turn"], p.get("name"), p["folders"]) for p in o["posts"]] == [("nightly", "calendar", []), ("off", "calendar", []), ("remove", "calendar", [])], why)
    check("Run now stands once, above the sources, and names what it reads", o and o["above"][:2] == [True, 2] and "your talks with your AIs" in (o["above"][2] or ""), why)
    check("it shows whether it reads now, how far it is, and when it last did", o and o["ran"][0] == "Reading now: your talks, Browser history 3 of 34." and o["ran"][1].startswith("Done.") and "tries again" in o["ran"][2] and "not running" in o["ran"][3], why)
    check("Run now asks for the reading at once and changes no choice", o and o["now"] == [["now"], True], why)
    check("without a folder a press asks nothing and says what is missing", o and o["none"] == [0, True], why)
    check("a folder picked after it brings the one button; a no in the brain's window leaves all as it was", o and o["pending"] is True and o["refused"] == [1, "false", True], why)
    check("a press on how often is the whole choice: it asks at once and nothing is left to press", o and o["yes"] == [2, "nightly", ["D:\\Papers"], "true", False], why)
    check("pressed again with nothing changed it asks nothing", o and o["again"] == [2, True], why)
    check("a folder changed later is not kept until it is saved, and that shows", o and o["changed"] == [2, True] and o["saved"] == [2, False], why)
    check("with folders ticked for the documents, the browser is still asked for without any (26 Dec 2026: it could not be switched on)", o and o["other"] == [[["nightly", "history", []], ["once", "history", []]], True], why)
    check("Off asks to stop", o and o["off"] == ["off", "false"], why)
    check("each source says beside its name whether it is on", o and "Calendaroff" in o["names"].replace(" ", ""), why)
    check("and the documents are as they were", o and o["back"] is True, why)
