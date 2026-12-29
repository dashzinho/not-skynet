"""26 Dec 2026: the brain fills itself every night, and nobody saw with what. The screen has one window for it, "Came in this
week" (app/features/screen/os/web/week.js): by where it is from, the newest first, of a private page only the number of lines. What
stands in it is worked out by app/core/memory/read/lately.py and app/features/screen/os/reader.py (app/core/memory/brain/tests/test_lately.py, tests/screen).
The real page runs here in node, on made-up lines."""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402

JS = r"""
const day = (n) => { const d = new Date(Date.now() - n * 864e5); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const lines = Array.from({ length: 30 }, (_, i) => ({ at: `${day(i < 5 ? 0 : 1)}T09:00`, page: 'harbour', title: 'Harbour', text: [`Line ${i} with `, { to: 'mika', text: 'Mika' }] }));
const WEEK = { wrong: '', began: '', cleared: false, total: 35, from: [{ name: 'Halden Code', known: true, count: 33, says: '', days: 1, came: [...lines, { at: `${day(1)}T09:00`, page: 'mika', title: 'Mika', lines: 2 }] },
  { name: 'Your documents', known: true, count: 2, says: '469 documents are only online and are not read.', days: 0, came: [{ at: `${day(1)}T09:00`, page: 'harbour', title: 'Harbour', lines: 2 }] }] };
let told = WEEK; const before = fetch; set('fetch', async (u) => (u === '/api/week' ? (net.asked.push(u), { ok: !!told, status: told ? 200 : 503, headers: { get: () => '1' }, json: async () => told }) : before(u)));
const text = (e) => e.textContent.replace(/\s+/g, ' ').trim(), win = () => ids.wins.children.find((e) => !e.classList.contains('gone')), has = (e, c) => e.classList.contains(c), asked = () => net.asked.filter((u) => u === '/api/week').length;
const press = async (t, from) => { const b = from.all().find((e) => e.tagName === 'BUTTON' && text(e).startsWith(t)); if (!b) return false; b.onclick({}); await rest(); return true; }, facts = () => win().all().filter((e) => has(e, 'fact'));

out.before = asked(); out.door = await press('Came in this week', ids.new); out.asked = asked();
out.now = text(win().all().find((e) => has(e, 'now'))); out.words = win().all().filter((e) => has(e, 'word')).map(text); out.heads = win().all().filter((e) => e.tagName === 'H2').map(text);
out.first = [facts().length, text(facts()[0]), facts()[0].all().filter((e) => e.dataset.to).map((e) => e.dataset.to), text(win()).includes('12 of 31')];
await press('Show more', win()); out.more = facts().length; out.private = text(facts().at(-1)); out.days = text(win()).includes('And 1 line in your days.'); out.end = await press('Show more', win());
await press('Your documents', win()); out.documents = [facts().length, text(facts()[0]), text(win()).includes('469 documents are only online and are not read.')];
await screenOf.openWeek(); out.once = ids.wins.children.length;
// it stays open beside a page, is no page itself, and is asked again only when the brain changed
await pass(60000); out.quiet = asked(); out.why = [text(win()).includes('only the number of lines is shown')]; screenOf.openPage('harbour'); await rest(); out.beside = screenOf.ui.wins.length;
const say = async (w) => { told = w; screenOf.clear(); await rest(); await press('Came in this week', ids.new); await rest(); return text(win().all().find((e) => has(e, 'now'))); };
out.empty = await say({ wrong: '', began: '', cleared: false, total: 0, from: [] }); out.wrong = await say({ wrong: 'This brain keeps no history.', total: 0, from: [] });
out.cleared = [await say({ ...WEEK, cleared: true, total: 3, from: [{ name: 'Origin not kept', known: false, count: 3, says: '', days: 0, came: lines.slice(0, 3) }] }), text(win()).includes('the history went with it')]; out.plain = text(win()).includes('only the number of lines is shown');
out.gone = await say(null); told = WEEK; const failed = asked(); await pass(30000); out.back = [text(win().all().find((e) => has(e, 'now'))), asked() - failed]; screenOf.clear(); await rest();
screenOf.ask('this week'); await rest(); out.typed = text(ids.hits);
"""


def run(check):
    o, err = page(JS)
    o = o or {}
    check("the window is opened under what is new, and only then the history is asked", o and (o["before"], o["door"], o["asked"]) == (0, True, 1), err or str(o))
    check("it says how much came from where, and the days with the newest first", o and o["now"] == "35 lines, from 2 places." and o["words"] == ["Halden Code33 lines", "Your documents2 lines"] and o["heads"] == ["Today", "Yesterday"], err or str(o))
    check("a line has its words, its page and its links; twelve at first, and a way to the rest", o and o["first"] == [12, "Line 0 with MikaHarbour", ["mika", "harbour"], True] and o["more"] == 31 and o["end"] is False, err or str(o))
    check("of a private page and of the days only a number", o and o["private"] == "2 lines on Mika" and o["days"], err or str(o))
    check("the documents say what of them is not read", o and o["documents"] == [1, "2 lines on Harbour", True], err or str(o))
    check("there is one of it, it asks nothing while nothing changes, and a page opens beside it", o and (o["once"], o["quiet"], o["beside"]) == (1, 1, 2), err or str(o))
    check("an empty week, no history, a history that was cleared and a brain that is gone are each said", o and o["empty"] == "Nothing came in this week." and o["wrong"] == "This brain keeps no history." and o["cleared"] == ["3 lines.", True]
          and o["gone"] == "The brain is not answering.", err or str(o))
    check("it says why there is only a number, where there is one", o and o["why"] == [True] and o["plain"] is False, err or str(o))
    check("after a failure it asks again by itself, until it has an answer", o and o["back"] == ["35 lines, from 2 places.", 1], err or str(o))
    check("it is found by typing", o and "Came in this week" in o["typed"], err or str(o))
    settings = open(os.path.join(ROOT, "app", "features", "screen", "os", "web", "settings.js"), encoding="utf-8").read()
    server = open(os.path.join(ROOT, "app", "features", "screen", "os", "server.py"), encoding="utf-8").read()
    check("Settings has a door to it, and the screen's program hands the file out", "door('Came in this week', openWeek)" in settings and '"week.js": "text/javascript"' in server)
