"""9 Dec 2026, the second round on the queue, and on doing several things at once. Three testers drove several helpers at once
through the real modules and tried six thousand phrases. What they found, and what is held here:
a scheduled task's silence swallowed every helper report after it; a question asked while a report was being written got
the report as its answer; a report was lost when they were muted or had cut in on something else; "stop talking" killed
the search running in the background; a restart lost the helpers at work without a word; a queued report was cut to the
length of the words used to ask for it; and with several results waiting there was no "all of them", "the next one",
"drop the flights one" or "clear the queue"."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402

JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function world() {
  try { fs.rmSync(P.data('queue.json'), { force: true }); } catch {}
  const hs = {}, c = { said: [], logs: [], held: [], routes: {}, shown: [], speaking: false, lastSay: 0, lastEnd: '', helpers: [], overview: null, muted: false };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '' },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { if (c.muted) return false; c.said.push(t); c.lastSay = Date.now(); c.lastEnd = t; return true; }, isSpeaking: () => c.speaking, isMuted: () => c.muted,
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => c.lastEnd, lastSpoken: () => c.lastEnd, route: (p, f) => { c.routes[p] = f; },
    walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), harness: null, hush: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    pageTitle: (id) => ({ 'briefing.html': 'Evening briefing', 'flats.html': 'Flat search', 'flights.html': 'Flight prices' }[id] || ''), pageNarrated: (id) => id === 'briefing.html',
    takeHeldAlone: () => [], holdPages: (ids) => { c.held.push(...ids); return ids; }, presentPage: (id, o) => { c.shown.push([id, !!(o && o.speak)]); return true; },
    helpers: { scan: () => {}, list: () => c.helpers },
    explore: { active: () => !!c.overview, page: () => c.overview, busy: () => !!c.overview, spokeLast: () => false, claim: () => null, follow: () => false } };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  c.J = J; c.T = J.tray;
  c.text = (text, o) => J.emit('harness', { k: 'text', text, final: true, id: `r${Math.random()}`, ...(o || {}) });
  c.end = () => J.emit('harness', { k: 'end' });
  c.report = (text) => { c.text(text); c.end(); };
  c.call = (q) => { let body = ''; c.routes['/queue']({}, { writeHead: () => ({ end: (t) => { body = t; } }) }, new URL(`http://x/queue?${q}`)); return body; };
  c.addNow = (name, say, page) => c.call(`do=add&name=${encodeURIComponent(name)}&say=${encodeURIComponent(say)}${page ? `&page=${page}` : ''}`);
  c.add = (...a) => { const n = Date.now; Date.now = () => n() - 601e3; try { return c.addNow(...a); } finally { Date.now = n; } };          // (ten minutes later: what the mind puts there is not offered in the same breath)
  c.offer = () => { if (!c.said.length) { c.lastEnd = 'Done.'; c.lastSay = Date.now(); c.T.tick(); } return c.said[c.said.length - 1]; };   // (its own timer may have asked already)
  c.note = (text) => { const r = { text: text || 'what is the weather', prefix: [] }; J.emit('request:compose', r); return r.prefix.join(' '); };
  c.names = () => c.T.list().map((i) => i.name);
  c.end();
  return c;
}
const BRIEF = 'Evening: nothing in the mail needs you and nothing is due, though the parcel tracking would not load for the second order. Your savings account is unchanged and the football tonight starts at nine. The briefing is on your screen, so where do you want to start?';
const FLATS = 'The flat search is done: seventeen new flats fit what you want and fifty three were passed over, with the two best both in the same street. The shortlist and the list are refreshed and the page shows every one of them by price.';
const LONG = Array.from({ length: 8 }, (_, k) => `Point ${k + 1} of the flight prices is that the fare on that day stays about the same as before.`).join(' ');
const WEATHER = 'Tomorrow is dry and mild, twelve degrees by the afternoon with a light wind from the west and no rain expected before the evening hours at all, so no coat needed.';
(async () => {
  const out = {};
  let c;

  // ---- a scheduled task's silence ends with its own turn ----
  c = world();
  c.helpers = [{ id: 'j', what: 'Flat search', state: 'done', lastAt: Date.now() }]; c.T.page('j', 'flats.html');
  c.J.emit('request', { text: '[Scheduled task "check mail"] x', quiet: true, raw: '[Scheduled task "check mail"] x' }); c.J.emit('harness', { k: 'user' });
  c.text('Nothing new.'); c.end();
  c.report(FLATS);
  out.quiet = [c.said.length, c.held.slice(), c.logs.filter((l) => /kept quiet/.test(l)).length];

  // ---- asked while a helper's report is being written: the report is the helper's, the next turn is the answer ----
  c = world();
  c.helpers = [{ id: 'b', what: 'Evening daily briefing', state: 'done', lastAt: Date.now() }]; c.T.page('b', 'briefing.html');
  c.J.emit('harness', { k: 'tool', name: 'Read', input: {} });                    // (the report's turn is at work)
  c.J.emit('heard', 'what is the weather tomorrow'); c.J.emit('request', { text: 'what is the weather tomorrow' }); c.J.emit('harness', { k: 'user' });
  c.report(BRIEF);
  const mid = [c.said.length, c.names()];
  c.report(WEATHER);
  out.swap = [mid, c.said.length === 1 && /^Tomorrow is dry/.test(c.said[0]), c.names()];
  // ...and what comes by itself after that answer is a report again
  c.helpers.push({ id: 'j', what: 'Flat search', state: 'done', lastAt: Date.now() }); c.T.page('j', 'flats.html');
  c.report(FLATS);
  out.swapAfter = c.names();

  // ---- they cut in, and what they said was handled here (no request): the next report, minutes later, is still said ----
  c = world();
  c.J.emit('addressed', { barge: true });
  const realNow = Date.now; Date.now = () => realNow() + 60e3;
  c.helpers = [{ id: 'j', what: 'Flat search', state: 'done', lastAt: Date.now() }];
  c.report(FLATS);
  out.cutIn = [c.said.length, c.logs.some((l) => /not spoken \(he cut in\)/.test(l))];
  Date.now = realNow;

  // ---- muted: a report is kept, whatever its size; and with their question open, a second report is not said over it ----
  c = world(); c.muted = true;
  c.helpers = [{ id: 'j', what: 'Flat search', state: 'done', lastAt: Date.now() }];
  c.report('The flat search found two new flats.');      // (19 Dec 2026: one that found nothing is no item at all, tests/cases/nothing_is_not_an_item.py)
  out.muted = [c.names(), c.T.busy()];
  c = world(); c.addNow('Weekend packing', BRIEF); c.lastEnd = 'Stopping there.'; c.lastSay = Date.now() - 5000; c.T.tick(); out.sameBreath = c.said.length;
  c = world(); c.add('Evening briefing', BRIEF); await sleep(3100);
  const q1 = c.offer();
  c.helpers = [{ id: 'j', what: 'Flat search', state: 'done', lastAt: Date.now() }]; c.T.page('j', 'flats.html');
  c.report(FLATS);
  out.overOffer = [q1, c.T.busy(), c.said.length, c.names()];

  // ---- a queued report they ask for is said as written, however short the words that asked ----
  c = world(); c.add('Flight prices', LONG); await sleep(50);
  c.J.s.lastUserText = 'Show me the flight prices.';
  out.whole = [c.T.hear('Show me the flight prices.'), c.said.join(' ').split(/\s+/).length, LONG.split(/\s+/).length];
  // cut off while it is being said: back in the queue, and the mind is not told they heard it
  c = world(); c.add('Flight prices', LONG); c.T.hear('Show me the flight prices.');
  c.J.emit('addressed', { barge: true });
  const n1 = c.note();
  out.cut = [c.names(), /cut off while the app was saying it/.test(n1), /was presented by the app/.test(n1), c.T.hear('The flight prices.')];
  // presented while an answer is in the making: its page is put up directly, the answer's own page is left alone
  c = world(); c.add('Flat search', FLATS, 'flats.html');
  const lateEv = []; c.J.on('harness', (ev) => { if (ev && ev._late) lateEv.push(ev); });
  c.J.s.turnOpen = true; c.T.hear('Show me the flat search.');
  out.midTurn = [c.shown.slice(), c.held.length, lateEv.length === 1 && lateEv[0]._nopage === true];
  c.J.s.turnOpen = false;

  // ---- several waiting ----
  const three = () => { const w = world(); w.add('Evening briefing', BRIEF); w.add('Flight prices', FLATS); w.add('League rankings', WEATHER); return w; };
  c = three(); await sleep(3100); c.offer();
  // a yes does not say which; the answer to "which one?" is taken
  out.which = [c.T.hear('Yes.'), c.said[c.said.length - 1], c.T.hear('The second one.'), c.names()];
  // "the next one" after one was chosen; then "the other one" when one is left
  out.next = [c.T.hear('The next one.'), c.names(), c.T.hear('And the other one.'), c.names()];
  // "all of them": one after the other
  c = three(); await sleep(3100); c.offer();
  const all = [c.T.hear('All of them.'), c.names().length];
  const now0 = Date.now; Date.now = () => now0() + 60e3; c.T.tick(); all.push(c.names().length); Date.now = () => now0() + 120e3; c.T.tick(); all.push(c.names().length); Date.now = now0;
  out.all = all;
  // a no is a no to all that waited; listed is offered: nothing is asked again a moment later
  c = three(); await sleep(3100);
  const l1 = [c.T.hear('What is waiting?'), c.said[c.said.length - 1], c.T.hear('Later.')];
  c.said.length = 0; c.lastEnd = 'Done.'; c.T.tick();
  out.listed = [l1, c.said.length, c.T.list().map((i) => i.offered)];
  // something he said after the question closes it: their "ok" is not a yes to the queue
  c = three(); await sleep(3100); c.offer(); c.J.say('Your timer for the pasta is done.');
  out.stale = [c.T.hear('Ok.'), c.names().length];
  // two that the same word names
  c = world(); c.add('Flight prices', FLATS); c.add('Flight comparison', BRIEF); await sleep(3100); c.offer();
  out.same = [c.T.hear('The flights one.'), c.said[c.said.length - 1], c.names().length];
  // spoken management, by the app
  c = three();
  out.drop = [c.T.hear('Drop the flights one.'), c.said[c.said.length - 1], c.names(), c.T.hear('Clear the queue.'), c.said[c.said.length - 1], c.names()];
  c = three();
  out.notDrop = [c.T.hear('Delete the flight prices email.'), c.T.hear('Skip this song.'), c.T.hear('Forget it.'), c.names().length];
  // one waiting: "is anything waiting?" is answered; "go through the queue" presents it
  c = world(); c.add('Flight prices', FLATS);
  out.one = [c.T.hear('Is anything waiting?'), c.said[c.said.length - 1], c.names().length, c.T.hear('Go through the queue.'), c.names().length];
  // the queue is full: the oldest result goes and the mind is told; what they put aside is never the one to go
  c = world();
  for (let k = 1; k <= 9; k++) c.add(`Result number ${k}`, FLATS);
  out.full = [c.names().length, c.names()[0], /"Result number 1" was dropped/.test(c.note())];

  // ---- whose report: not the helper that finished minutes ago, when the report does not speak of its work ----
  c = world(); c.J.emit('heard', 'x');
  c.helpers = [{ id: 'b', what: 'Evening daily briefing', state: 'done', lastAt: Date.now() - 300e3 }]; c.T.page('b', 'briefing.html');
  c.report('The download of the installer finished and the file is in your downloads folder now, ready to run whenever you want to do that, and it took about four minutes at the speed the line has today.');
  out.notHis = c.T.list().map((i) => [i.name, i.pages.length]);
  // ...nor the one that finished, when it speaks of the one that failed
  c = world(); c.J.emit('heard', 'x');
  c.helpers = [{ id: 'b', what: 'Evening daily briefing', state: 'done', lastAt: Date.now() }, { id: 'f', what: 'Flight comparison', state: 'stopped', lastAt: Date.now() - 30e3 }]; c.T.page('b', 'briefing.html');
  c.report('The flight comparison hit an error on the fares site and stopped before it had anything to compare, so the flight comparison is not done and would have to be started again later when the site is back.');
  c.report(BRIEF);
  out.failed = c.T.list().map((i) => [i.name, i.pages.join(',')]);
  // a helper sent back to work reports again as itself
  c = world(); c.J.emit('heard', 'x');
  const h = { id: 'j', what: 'Flat search', state: 'done', lastAt: Date.now() - 5000 }; c.helpers = [h]; c.T.page('j', 'flats.html');
  c.report(FLATS); c.call(`do=drop&n=${c.T.list()[0].id}`);
  h.lastAt = Date.now(); c.T.page('j', 'flats.html'); c.report(FLATS.replace('seventeen', 'nineteen'));
  out.again = c.T.list().map((i) => [i.name, i.pages.join(',')]);

  // ---- his tool: what was presented stays readable; a background command's end waits for a pause and is told to the mind ----
  c = world(); c.add('Flight prices', LONG); c.T.hear('Show me the flight prices.');
  out.saidTool = [c.call('do=said').includes('Point 8 of the flight prices'), /^Dropped 0|Nothing to drop/.test(c.call('do=drop&n=all'))];
  c = world(); c.J.emit('heard', 'x'); c.call('do=job&name=the%20backup&ok=1&tail=42%20files%20copied');
  const j1 = c.said.length; const nowJ = Date.now; Date.now = () => nowJ() + 60e3; c.lastEnd = 'Done.'; c.T.tick(); Date.now = nowJ;
  out.job = [j1, c.said.slice(), /Background job: "the backup" finished, its last line: "42 files copied"/.test(c.note())];
  // the stage card: what they put aside is not shown as ready
  c = world();
  c.J.explore = { active: () => !!c.overview, page: () => c.overview, busy: () => !!c.overview, spokeLast: () => true, claim: () => null, follow: () => false, title: () => 'Evening briefing',
    snapshot: () => ({ id: c.overview, title: 'Evening briefing', seen: ['mail'], done: ['Mail'], left: ['Money', 'Football'], cur: 'mail', said: {}, closing: '' }), end: () => { c.overview = null; }, resume: () => true };
  c.overview = 'briefing.html'; c.T.hear('Queue the brief.');
  out.card = c.T.shown();
  // a new result for the page they put aside is offered like any other
  c.helpers = [{ id: 'b', what: 'Evening daily briefing', state: 'done', lastAt: Date.now() }]; c.J.emit('heard', 'x'); c.T.page('b', 'briefing.html'); c.report(BRIEF);
  out.anew = c.T.list().map((i) => [i.name, i.back, i.offered]);

  // ---- the helpers themselves (the real module, over transcripts in a temp session) ----
  const dir = fs.mkdtempSync(path.join(require('os').tmpdir(), 'assistant-mt-')), sub = path.join(dir, 'session', 'subagents');
  fs.mkdirSync(sub, { recursive: true });
  const A = (content, stop) => JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { content, stop_reason: stop || null } });
  const tool = (name, input) => A([{ type: 'tool_use', name, input }], 'tool_use');
  const live = P.data('helpers.json');
  fs.mkdirSync(path.dirname(live), { recursive: true });
  fs.writeFileSync(live, JSON.stringify({ at: Date.now() / 1000, helpers: [{ id: 'old1', what: 'Flight comparison', state: 'working', started: Date.now() - 300e3, lastAt: Date.now() - 20e3 }, { id: 'old2', what: 'Flat search', state: 'done', started: 1, lastAt: 2 }] }));
  const H = {}; const J2 = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: {}, log: () => {}, on: (e, f) => { (H[e] = H[e] || []).push(f); }, emit: () => {}, harness: { transcript: () => path.join(dir, 'session.jsonl') } };
  require(path.join(root, 'app/core/mind/helpers.js'))(J2);
  const note2 = (text, quiet) => { const r = { text: text || 'what is the weather', prefix: [], quiet: !!quiet }; (H['request:compose'] || []).forEach((f) => f(r)); return r.prefix.join(' '); };
  const quietNote = note2('[Scheduled task] carry on', true), lostNote = note2();       // (nothing at work: "nothing of it is running" is true)
  out.lost = [/"Flight comparison" was cut off/.test(lostNote) && /NOT finished/.test(lostNote), /Flat search/.test(lostNote), note2(), quietNote];
  fs.writeFileSync(path.join(sub, 'agent-a1.meta.json'), JSON.stringify({ description: 'Evening briefing', requestShape: 'background' }));
  fs.writeFileSync(path.join(sub, 'agent-a1.jsonl'), tool('Bash', { command: 'python x.py', description: 'Fetch the mail' }) + '\n');
  J2.helpers.scan();
  const b1 = note2(), b2 = note2('and tomorrow'), b3 = note2('how is the briefing going');
  out.bgNote = [/"Evening briefing" \(id a1\) working/.test(b1) && /helperctl\.py show/.test(b1), b2, /"Evening briefing"/.test(b3) && !/helperctl\.py show/.test(b3)];
  // its own progress line is the step
  fs.appendFileSync(path.join(sub, 'agent-a1.jsonl'), A([{ type: 'text', text: 'Mail is read, checking the parcels now.' }], 'tool_use') + '\n');
  await sleep(30); J2.helpers.scan();
  out.step = J2.helpers.list()[0].step;
  // helpers.json is not rewritten when nothing changed
  const m1 = fs.statSync(live).mtimeMs; await sleep(60); J2.helpers.scan(); J2.helpers.scan();
  out.persist = fs.statSync(live).mtimeMs === m1;
  // he stopped it himself: stopped now, and said so
  (H['harness'] || []).forEach((f) => f({ k: 'tool', name: 'TaskStop', input: { task_id: 'a1' } }));
  out.stopped = [J2.helpers.list()[0].state, J2.helpers.active().length, /I stopped the evening briefing/.test(J2.helpers.say())];
  // a page a helper only read is not its page; a foreground helper's page is the answer's
  fs.writeFileSync(path.join(sub, 'agent-r1.meta.json'), JSON.stringify({ description: 'Reader', requestShape: 'background' }));
  fs.writeFileSync(path.join(sub, 'agent-r1.jsonl'), tool('Bash', { command: 'type C:\\x\\display\\laptops.html' }) + '\n');
  fs.writeFileSync(path.join(sub, 'agent-f1.meta.json'), JSON.stringify({ description: 'Laptop comparison' }));
  fs.writeFileSync(path.join(sub, 'agent-f1.jsonl'), tool('Write', { file_path: 'C:/x/display/compare.html', content: 'x' }) + '\n');
  J2.helpers.scan();
  out.wrote = [J2.helpers.wrote('laptops.html'), J2.helpers.wroteBy('compare.html'), J2.helpers.wrote('compare.html')];
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-multitask-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=300,
                       env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the multi-task test ran", False, (r.stdout + r.stderr)[-400:])
        return
    if o.get("error"):
        check("the multi-task test ran", False, o["error"][:600])
        return
    check("a helper's report after a scheduled task is said with its page, not swallowed by that task's silence",
          o["quiet"] == [1, ["flats.html"], 1], str(o["quiet"]))
    check("asked while a helper's report is being written: the report goes to the queue and the answer is said as the answer",
          o["swap"] == [[0, ["Evening briefing"]], True, ["Evening briefing"]], str(o["swap"]))
    check("what comes by itself after that answer is a report again", o["swapAfter"] == ["Evening briefing", "Flat search"], str(o["swapAfter"]))
    check("after a cut-in that was handled without a request, the next helper's report is still said", o["cutIn"] == [1, False], str(o["cutIn"]))
    check("muted, a report is kept in the queue whatever its size", o["muted"] == [["Flat search"], "muted"], str(o["muted"]))
    check("what the mind has just put there is not offered in the same breath", o["sameBreath"] == 0, str(o["sameBreath"]))
    check("with the queue's question open, a second report is kept and not said over it",
          o["overOffer"][1] == "asked" and o["overOffer"][2] == 1 and o["overOffer"][3] == ["Evening briefing", "Flat search"], str(o["overOffer"]))
    check("a queued report they ask for is said as written, however short the words that asked for it", o["whole"][0] is True and o["whole"][1] == o["whole"][2], str(o["whole"]))
    check("cut off while it is being said, it is back in the queue and the mind is not told they heard it",
          o["cut"] == [["Flight prices"], True, False, True], str(o["cut"]))
    check("presented while an answer is in the making, its page is put up directly and the answer's page is left alone",
          o["midTurn"] == [[["flats.html", False]], 0, True], str(o["midTurn"]))
    check("a yes to several does not say which: he asks, and the answer to that is taken",
          o["which"][0] is True and o["which"][1] == "Which one: the evening briefing, the flight prices or the league rankings?" and o["which"][2] is True
          and o["which"][3] == ["Evening briefing", "League rankings"], str(o["which"]))
    check("\"the next one\" and \"the other one\" bring the rest of what was offered", o["next"] == [True, ["League rankings"], True, []], str(o["next"]))
    check("\"all of them\" presents them one after the other", o["all"] == [True, 2, 1, 0], str(o["all"]))
    check("what was listed has been offered, and a later is a later to all of it: nothing is asked again a moment after",
          o["listed"][0][0] is True and "Which one?" in o["listed"][0][1] and o["listed"][0][2] is True and o["listed"][1] == 0 and o["listed"][2] == [1, 1, 1], str(o["listed"]))
    check("something he said after the question closes it: their ok is not a yes to the queue", o["stale"] == [False, 3], str(o["stale"]))
    check("two that the same word names: he asks which", o["same"] == [True, "Which one: the flight prices or the flight comparison?", 2], str(o["same"]))
    check("\"drop the flights one\" and \"clear the queue\" are done by the app",
          o["drop"][0] is True and o["drop"][1] == "Dropped the flight prices." and o["drop"][2] == ["Evening briefing", "League rankings"]
          and o["drop"][3] is True and o["drop"][4].startswith("Cleared: two things dropped") and o["drop"][5] == [], str(o["drop"]))
    check("deleting a mail, skipping a song and \"forget it\" drop nothing from the queue", o["notDrop"] == [False, False, False, 3], str(o["notDrop"]))
    check("one waiting: \"is anything waiting?\" is answered first, \"go through the queue\" presents it",
          o["one"] == [True, "One thing is waiting: the flight prices. Want it now?", 1, True, 0], str(o["one"]))
    check("a full queue lets the oldest result go, and the mind is not told what came and went", o["full"] == [8, "Result number 2", False], str(o["full"]))
    check("a report that does not speak of a helper's work is not given that helper's name and page", o["notHis"] == [["Something I finished", 0]], str(o["notHis"]))
    check("the mind's line about a helper that failed does not take the finished helper's name and page",
          sorted(o["failed"]) == [["Evening briefing", "briefing.html"], ["Something I finished", ""]], str(o["failed"]))
    check("a helper sent back to work reports again under its own name, with its page", o["again"] == [["Flat search", "flats.html"]], str(o["again"]))
    check("what the app presented stays readable for the mind, whole", o["saidTool"] == [True, True], str(o["saidTool"]))
    check("a background command's end is said at a pause, never over a conversation, and the mind is told its last line",
          o["job"] == [0, ["Finished the backup."], True], str(o["job"]))
    check("the card by the orb shows what they put aside as put aside, with how far they were",
          len(o["card"]) == 1 and o["card"][0].get("parked") is True and o["card"][0].get("done") == 1 and o["card"][0].get("left") == 2, str(o["card"]))
    check("a new result for a page they put aside is offered like any other", o["anew"] == [["Evening briefing", False, 0]], str(o["anew"]))
    check("helpers that were at work when the app went down are told as cut off, once, and not in a quiet request whose answer nobody hears", o["lost"] == [True, False, "", ""], str(o["lost"]))
    check("the note about a helper at work goes when it changes or they ask, not with every request, and its how-to once",
          o["bgNote"] == [True, "", True], str(o["bgNote"]))
    check("a helper's own progress line is its step", o["step"] == "Mail is read, checking the parcels now.", str(o["step"]))
    check("helpers.json is not rewritten when nothing changed", o["persist"] is True, str(o["persist"]))
    check("a helper he stopped himself is stopped at once, and said so", o["stopped"] == ["stopped", 0, True], str(o["stopped"]))
    check("a page a helper only read is not its page, and a foreground helper's page is not a background one's",
          o["wrote"][0] is None and o["wrote"][1] == {"id": "f1", "background": False} and o["wrote"][2] is None, str(o["wrote"]))
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    q, d, bg, ins = src("app", "core", "mind", "requests.js"), src("app", "features", "screen", "display.js"), src("app", "core", "mind", "background.py"), src("starter", "brain", "instructions.md")
    check("\"stop talking\" and \"be quiet\" stop his voice and the answer, not the work in the background",
          "QUIET_RE.test(k)) { cancelJob({ only: 'answer' })" in q and "if (o.only === 'answer') return;" in q and q.find("if (o.only === 'answer') return;") < q.find("taskkill"), "")
    check("a request kept until the session is ready is a request: its answer is not taken for something nobody asked for",
          "J.emit('request', { text, quiet: !!opts.quiet, raw: text });" in q, "")
    check("a background helper's overview written between answers is kept for its own report, and what waits in the queue keeps its page",
          "J.tray.orphans && narrated(show)" in d and "J.tray.pages()" in d and "queued (another answer has its own page)" in d, "")
    s, err = page("""const card = async (x) => { await app({ t: 'state', d: { cap: { ready: [{ name: 'Evening briefing', mins: 3, ...x }] } } }); return words('doing'); };
      out.aside = await card({ parked: true, done: 1, left: 2 }); out.part = await card({ part: true, done: 2, left: 1 }); out.ready = await card({});""")
    check("the screen shows what was put aside as put aside, and how to come back to it, never as ready", s and "Put aside, 1 of 3 done: say \u201cback to\u201d" in s["aside"]
          and "Part heard, 2 of 3 done" in s["part"] and "Ready when you are" in s["ready"] and "Ready" not in s["aside"] + s["part"], err or str(s))
    check("a background command reports its end through the queue", '"do": "job"' in bg, "")
    check("his instructions: stop talking is not stop everything, three helpers at most, a stalled helper is offered again",
          "never what runs in the background" in ins and "three helpers at once at most" in ins and "offer to start it again" in ins, "")
