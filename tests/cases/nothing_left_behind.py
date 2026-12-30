"""The first evening with the queue: work was started and never reported on at the end. What the
log showed, each of them something asked for or promised that simply went missing:
- called by name while he was speaking, he stopped, and the three sentences that were left were never said or kept
  ("why is it not in the queue, since you did not mention it yet?");
- a second request made while the first was being answered replaced it ("you did not answer my question");
- a question asked while the journal was being written before a fresh session was answered in silence, and the fresh
  session then ended the self-test he had just promised to report on;
- the briefing, sent away unopened ("before that, go back to the budget"), was gone from the queue;
- a finished result came up over a page put up twenty seconds before;
- "the chart is on screen" was said thirteen seconds before the chart was."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const HTML = '<h1>Evening briefing</h1><section data-overview data-say="All quiet tonight."><div data-open="mail">Mail</div></section>'
  + '<section data-detail="mail" data-title="Mail" data-say="Five promotions and nothing that needs you."><p>x</p></section>'
  + '<section data-detail="money" data-title="Money" data-say="Your cash is unchanged."><p>w</p></section>';
function world(withRequests) {
  try { fs.rmSync(P.data('queue.json'), { force: true }); } catch {}
  const hs = {}, open = {}; let k = 0;
  const c = { said: [], logs: [], held: [], routes: {}, shown: [], sent: [], speaking: false, lastSay: 0, lastEnd: '', speechEnd: 0, helpers: [] };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t, o) => { c.said.push(t); c.lastSay = Date.now(); c.lastEnd = t; J.emit('spoken', { text: t, interrupt: !!(o && o.interrupt) }); return true; },
    isSpeaking: () => c.speaking, isMuted: () => false, speechEndedAt: () => c.speechEnd,
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => c.lastEnd, lastSpoken: () => c.lastEnd, route: (p, f) => { c.routes[p] = f; },
    walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), harness: { interrupt: () => {}, handleError: () => false, errorLine: () => '' }, hush: () => {}, tellEar: () => {},
    sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => c.sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    pageTitle: (id) => ({ 'briefing.html': 'Evening briefing', 'budget.html': 'Budget' }[id] || ''), pageNarrated: (id) => id === 'briefing.html',
    takeHeldAlone: () => [], holdPages: (ids) => { c.held.push(...ids); return ids; }, presentPage: (id, o) => { c.shown.push([id, !!(o && o.speak)]); return true; },
    runLocal: (li, text) => J.sendRequest(text),            // (nothing in the background: the mind answers, mind/local-actions.js)
    helpers: { scan: () => {}, list: () => c.helpers, active: () => c.helpers.filter((h) => h.state === 'working') } };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/place.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  require(path.join(root, 'app/features/screen/explore.js'))(J, { G: require(path.join(root, 'app/features/screen/glance.js')), popupsOn: () => true,
    page: (id) => (id === 'briefing.html' ? { id, html: HTML } : null),
    open: (pg, size, o) => { const s = o && o.slot != null ? o.slot : k++; open[s] = pg.id; return s; }, close: (s) => { delete open[s]; }, isOpen: (s) => s in open });
  if (withRequests) require(path.join(root, 'app/core/mind/requests.js'))(J);
  c.J = J; c.T = J.tray; c.X = J.explore;
  c.text = (text, o) => J.emit('harness', { k: 'text', text, final: true, id: `r${Math.random()}`, ...(o || {}) });
  c.end = () => J.emit('harness', { k: 'end' });
  c.ask = (q) => { J.emit('heard', q); J.s.lastUserText = q; J.emit('request', { text: q }); J.emit('harness', { k: 'user' }); };
  c.answer = (q, a) => { c.ask(q); c.text(a); c.end(); };
  c.call = (q) => { let body = ''; c.routes['/queue']({}, { writeHead: () => ({ end: (t) => { body = t; } }) }, new URL(`http://x/queue?${q}`)); return body; };
  c.play = (n) => { c.speaking = true; for (const s of J.L.sentences(c.said[c.said.length - 1]).slice(0, n)) J.emit('speech:piece', s); };
  c.byName = () => { J.emit('addressed', { barge: false }); c.speaking = false; c.speechEnd = Date.now(); };
  c.cutIn = () => { J.emit('addressed', { barge: true }); c.speaking = false; c.speechEnd = Date.now(); };
  c.hear = (t) => { J.emit('heard', t); return c.T.hear(t); };
  c.note = (text) => { const r = { text: text || 'what is the weather', prefix: [] }; J.emit('request:compose', r); return r.prefix.join(' '); };
  c.names = () => c.T.list().map((i) => i.name);
  c.last = () => c.said[c.said.length - 1] || '';
  c.end();
  return c;
}
const ANSWER = 'Month by month you would walk about ninety kilometres. The chart is up for you. Now the library mail. The second book has just been sent to your branch and has a shelf number. The mail gives no pickup day, so nothing was noted yet. I will pass it on once a day is fixed.';
const WEATHER = 'Tomorrow is dry and mild, twelve degrees by the afternoon with a light wind from the west.';
const realNow = Date.now; let shift = 0; Date.now = () => realNow() + shift;
const later = (s) => { shift += s * 1000; };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const out = {};
  let c;

  // ---- called by name while he was speaking: the rest is kept by the app, the mind is told, he asks once ----
  c = world();
  c.ask('plot next year month by month, and check the library mail');
  c.J.say(ANSWER); c.play(4); c.byName();
  c.J.emit('heard', 'there was a delay before the chart came up');
  const n1 = c.note('there was a delay before the chart came up');
  out.name = [/called you while you were still speaking/.test(n1), /had heard 3 of its 6 sentences/.test(n1), /NOT heard: "The second book has just been sent/.test(n1),
    /kept that unheard rest in the queue as #1/.test(n1), /do not say it now/.test(n1), c.T.shown().map((x) => [x.name, x.part, x.done, x.left])];
  c.ask('there was a delay before the chart came up'); later(1); c.text('Sorry about that delay.'); c.end(); c.speechEnd = Date.now();
  later(5); c.T.tick(); const early = c.last();
  later(14); c.T.tick(); const asked = c.last();
  later(40); c.T.tick(); c.T.tick();
  out.nameAsk = [early, asked, c.said.filter((s) => /^I hadn't finished/.test(s)).length];
  c.lastEnd = asked;
  const y = c.hear('Yes.');
  out.nameYes = [y, c.last().slice(0, 60), /Month by month|The chart is up/.test(c.last()), /pass it on once a day is fixed/.test(c.last()), c.names()];
  // (his name after his last word cuts nothing: nothing is kept, nothing is told)
  c = world();
  c.ask('is it going to rain'); c.J.say('No rain tomorrow. A light wind from the west.'); c.play(2); c.speaking = false; later(6); c.byName();
  out.nameAfter = [c.note('and on sunday'), c.names()];

  // ---- cut off to be corrected: the rest of that answer is not wanted ----
  c = world();
  c.ask('how far did I walk there'); c.J.say(ANSWER); c.play(2); c.cutIn();
  const n2 = c.T.cutNote('no no, those numbers are steps, not metres');
  out.corrected = [c.names(), /kept that unheard rest/.test(n2), /work it into this answer/.test(n2)];
  // cut off for something else (they talked over him): kept, and the mind's own answer that covers it lets it go
  c = world();
  c.ask('plot next year and check the library mail'); c.J.say(ANSWER); c.play(4); c.cutIn();
  const n3 = c.T.cutNote('you need to show numbers on the screen');
  const keptNames = c.names();
  c.ask('what about the book then'); later(1);
  c.text('The second book has just been sent to your branch with a shelf number, the mail gives no pickup day so nothing was noted, and I will pass it on once a day is fixed.'); c.end();
  out.covered = [/kept that unheard rest in the queue as #1/.test(n3), keptNames, c.names()];
  // "Assistant, stop": kept, never asked about
  c = world();
  c.ask('plot next year and check the library mail'); c.J.say(ANSWER); c.play(4); c.byName(); c.J.emit('cancelled');
  out.stopKeeps = c.note('what is the weather');

  // ---- sent away unopened, the overview is still theirs to call back; left alone unopened, it is not kept ----
  c = world();
  c.X.start('briefing.html', { speak: true }); c.X.end('closed');
  later(2); c.answer('what is the weather tomorrow', WEATHER); c.speechEnd = Date.now(); later(20); c.T.tick();
  out.sentAway = [c.names(), c.said.filter((s) => /^Back to/.test(s)).length];
  c.said.length = 0; const q = c.hear("what's in the queue");
  out.sentAwayListed = [q, c.last()];
  c = world();
  c.X.start('briefing.html', { speak: true }); c.X.end('not used for 15 minutes');
  out.leftAlone = c.names();

  // ---- they are out all day: what was never offered waits a day, and once offered there is time for their yes ----
  c = world();
  c.J.emit('heard', 'open the notes app');
  c.helpers = [{ id: 'm1', what: 'Morning briefing', state: 'done', lastAt: Date.now() }]; c.T.page('m1', 'budget.html');
  c.text('The morning briefing is done: nothing in the mail needs you today, the parcel is on its way and the weather in Oslo stays dry until the evening, with a light wind from the west.'); c.end();
  out.outAllDay = [c.names().length];
  later(10 * 3600); c.T.tick(); out.outAllDay.push(c.names().length);
  c.J.emit('heard', 'hello there'); c.J.pageUp = () => true; later(30); c.T.tick(); out.outAllDay.push(c.T.list().map((i) => i.offered));
  later(20); c.T.tick(); out.outAllDay.push(c.names().length);
  later(6.1 * 3600); c.T.tick(); out.outAllDay.push(c.names().length);
  c = world();
  c.J.emit('heard', 'open the notes app');
  c.helpers = [{ id: 'm2', what: 'Morning briefing', state: 'done', lastAt: Date.now() }]; c.T.page('m2', 'budget.html');
  c.text('The morning briefing is done: nothing in the mail needs you today, the parcel is on its way and the weather in Oslo stays dry until the evening, with a light wind from the west.'); c.end();
  c.speaking = true; later(24.1 * 3600); c.T.tick(); out.outAllDay.push(c.names().length);

  // ---- a page put up a moment ago is being read: what finishes meanwhile is asked about, not put on top ----
  c = world();
  c.J.emit('heard', 'show me the budget'); later(30);
  const quiet = c.T.busy();
  c.J.emit('display:shown', 'budget.html'); later(20);
  out.reading = [quiet, c.T.busy()];
  later(100); out.readingOver = c.T.busy();

  // ---- a second request while the first is being answered: both are named to the mind ----
  c = world(true);
  c.J.submit('did you use the new route for that forecast');
  c.J.s.thinking = true;
  c.J.submit('for the second walk I have found the map by the way');
  await wait(2100);
  out.both = [c.sent.length, /did you use the new route for that forecast/.test(c.sent[1] || ''), /one more request, not a replacement/.test(c.sent[1] || ''), /I have found the map by the way\]$/.test(c.sent[1] || '')];

  // ---- he asks during housekeeping: its silence is lifted, his answer is said, and whoever sent it is told no ----
  c = world(true);
  let done = 'never';
  c.J.sendSilently('[Housekeeping: write the journal, then reply done.]', (ok) => { done = ok; });
  c.J.emit('harness', { k: 'user' });
  c.text('Journal note that must not be heard.');
  const silentSaid = c.said.length;
  later(30);
  c.J.submit('what is the status of the stuff you are doing');
  c.J.emit('harness', { k: 'user' });
  c.text('The helper has finished its changes and its self-test is still running.');
  c.text('done');
  c.end();
  out.housekeeping = [silentSaid, c.said.filter((s) => /self-test is still running/.test(s)).length, c.said.filter((s) => /^\W*done\W*$/i.test(s)).length, done, c.logs.some((l) => /he asked during housekeeping/.test(l))];
  // (left alone, it ends as before)
  c = world(true);
  done = 'never';
  c.J.sendSilently('[Housekeeping]', (ok) => { done = ok; }); c.J.emit('harness', { k: 'user' }); c.text('done'); c.end();
  out.housekeepingAlone = [done, c.said.length];
  // (23 Dec 2026: at the usage limit its turn ends with the notice and nothing done: that was a success too)
  c = world(true);
  done = 'never'; const told = [];
  c.J.harness.handleError = (text, kind, o) => { told.push([kind, o.asked]); return true; };
  c.J.sendSilently('[Housekeeping]', (ok) => { done = ok; }); c.J.emit('harness', { k: 'user' }); c.text("You've hit your limit", { err: 'limit' }); c.end();
  out.housekeepingAtTheLimit = [done, told, c.said.length];

  // ---- what still runs under the session ----
  const sw = require(path.join(root, 'app/core/memory/record/working.js'));
  const T0 = 1e12;
  const procs = [
    { ProcessId: 10, ParentProcessId: 1, Name: 'node.exe', At: T0 - 5000, Cmd: 'node app/core/engine/run/main.js' },
    { ProcessId: 20, ParentProcessId: 10, Name: 'claude.exe', At: T0, Cmd: 'claude --settings x/claude-code-settings.json' },
    { ProcessId: 21, ParentProcessId: 20, Name: 'conhost.exe', At: T0 + 9e5, Cmd: 'conhost' },
    { ProcessId: 22, ParentProcessId: 20, Name: 'node.exe', At: T0 + 2000, Cmd: 'node some-server.js' },
    { ProcessId: 23, ParentProcessId: 20, Name: 'node.exe', At: T0 + 9e5, Cmd: 'node tradingview-mcp/src/server.js' },
    { ProcessId: 24, ParentProcessId: 20, Name: 'rg.exe', At: T0 + 9e5, Cmd: 'rg --ant-search-server' },
    { ProcessId: 30, ParentProcessId: 10, Name: 'python.exe', At: T0 + 9e5, Cmd: 'python listener.py' },
  ];
  const idle = sw(procs, 10);
  const busy = sw(procs.concat([{ ProcessId: 40, ParentProcessId: 20, Name: 'powershell.exe', At: T0 + 6e5, Cmd: 'powershell -c x' }, { ProcessId: 41, ParentProcessId: 40, Name: 'python.exe', At: T0 + 6e5 + 500, Cmd: 'python app/core/evolve/change.py finish something' }]), 10);
  const search = sw(procs.concat([{ ProcessId: 42, ParentProcessId: 20, Name: 'rg.exe', At: T0 + 6e5, Cmd: 'rg boats D:/made-up' }]), 10);
  out.working = [idle, busy.length, /change\.py finish/.test(busy.join(' ')), search.length];

  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-leftbehind-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=300,
                       env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the nothing-left-behind test ran", False, (r.stdout + r.stderr)[-600:])
        return
    if o.get("error"):
        check("the nothing-left-behind test ran", False, o["error"][:900])
        return
    check("called by name while speaking: the mind is told what was heard and what was not, and that the app kept the rest",
          o["name"][:5] == [True] * 5 and o["name"][5] == [["Rest of what I was saying", True, 3, 3]], str(o["name"]))
    check("when what came in between is over he asks once whether they want the rest, not in the first seconds",
          o["nameAsk"][0] != o["nameAsk"][1] and o["nameAsk"][1] == "I hadn't finished what I was telling you. Want the rest?" and o["nameAsk"][2] == 1, str(o["nameAsk"]))
    check("a yes says the rest and only the rest, and it leaves the queue",
          o["nameYes"][0] is True and o["nameYes"][1].startswith("Here is the rest. The second book has just been sent") and not o["nameYes"][2] and o["nameYes"][3] and o["nameYes"][4] == [], str(o["nameYes"]))
    check("his name said after he had finished cuts nothing: nothing kept, nothing told", o["nameAfter"] == ["", []], str(o["nameAfter"]))
    check("cut off to be corrected: the rest of that answer is let go, and the mind is only told what was not heard",
          o["corrected"] == [[], False, True], str(o["corrected"]))
    check("cut off for something else: kept; and when the mind's next answer covers it, it leaves the queue by itself",
          o["covered"] == [True, ["Rest of what I was saying"], []], str(o["covered"]))
    check("\"Assistant, stop\" keeps nothing to ask about", "kept that unheard rest" not in o["stopKeeps"], str(o["stopKeeps"]))
    check("an overview sent away before any topic was opened stays in the queue, theirs to call back, and is not asked about",
          o["sentAway"] == [["Evening briefing"], 0], str(o["sentAway"]))
    check("\"what's in the queue\" names it", o["sentAwayListed"][0] is True and "the evening briefing" in o["sentAwayListed"][1], str(o["sentAwayListed"]))
    check("an overview nobody touched for a quarter of an hour is not unfinished business", o["leftAlone"] == [], str(o["leftAlone"]))
    check("what came while they were out is still there ten hours later, is offered, stays for their yes, and goes six hours after the offer; never offered, after a day",
          o["outAllDay"] == [1, 1, [1], 1, 0, 0], str(o["outAllDay"]))
    check("a page put up a moment ago in a conversation is being read, and for a while only", o["reading"] == ["", "reading"] and o["readingOver"] == "", str([o["reading"], o["readingOver"]]))
    check("a request made while another is being answered names the earlier one, and says neither replaces the other",
          o["both"] == [2, True, True, True], str(o["both"]))
    check("a question asked during housekeeping is answered out loud, the housekeeping's own word is not, and its sender is told it did not go through",
          o["housekeeping"] == [0, 1, 0, False, True], str(o["housekeeping"]))
    check("housekeeping left alone ends as before, in silence", o["housekeepingAlone"] == [True, 0], str(o["housekeepingAlone"]))
    check("housekeeping that only met the usage limit did not go through: its sender and the app are told, he is not",
          o["housekeepingAtTheLimit"] == [False, [["limit", False]], 0], str(o["housekeepingAtTheLimit"]))
    check("what runs under the session, started well after it, is work, a search of its own too; its console, its connectors, the harness's search helper and the app's own parts are not",
          o["working"] == [[], 2, True, 1], str(o["working"]))
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    mem, dsp = src("app", "core", "memory", "record", "index.js"), src("app", "features", "screen", "display.js")
    check("a fresh session waits while something still runs under this one, and not for ever",
          "stillWorking.sure(procs, process.pid)" in mem and "2 * 3600e3" in mem and "the fresh session waits" in mem, "")
    check("a page held for the end of the answer comes up when he starts speaking about it",
          "function upNow()" in dsp and "release('he is already speaking about it')" in dsp and dsp.count("upNow();") >= 2, "")
