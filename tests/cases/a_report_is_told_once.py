"""A job's report was said by the app as its worker had written it: two reports of one question, one after the other and against
each other; one over a limit they had just changed; and none of them knew what had been said meanwhile. Now it is handed
to the mind, which tells it once, in one answer with the others of the same request (mind/tray.js, bring). It leaves the
queue only when the first of it is said: whatever goes wrong, the app says it itself, once, and what they say first comes
first. With the real workers, queue, requests and replies, and a session of the test's own. All made up."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), root = process.argv[1];
const real = Date.now; let skip = 0; Date.now = () => real() + skip;
const P = require(path.join(root, 'app/core/engine/settings/paths.js')), sleep = (ms) => new Promise((r) => setTimeout(r, ms));
fs.mkdirSync(P.DISPLAY, { recursive: true }); fs.mkdirSync(P.RUN, { recursive: true });
const MARK = path.join(P.STATE, 'outside.json'), marks = () => { try { return JSON.parse(fs.readFileSync(MARK, 'utf8')).length; } catch { return 0; } };
// (a world that is over ticks no more: it wrote its own queue over the file of the next one)
const beats = [], every = setInterval; global.setInterval = (...a) => { const t = every(...a); beats.push(t); return t; };
function world(over = {}, keep) {
  while (beats.length) clearInterval(beats.pop());
  for (const f of ['queue.json', 'work.json', 'outside.json']) if (!keep) try { fs.rmSync(P.data(f), { force: true, recursive: true }); } catch {}
  const hs = {}, c = { said: [], logs: [], sent: [], held: [], shown: [], order: [], runs: [], stops: 0, at: 0 };
  const J = { L: { ...require(path.join(root, 'app/core/engine/run/local.js')) }, P, settings: { maxChars: 1400 }, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: 'which train to Oslo is best', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push(t); c.at = Date.now(); J.emit('spoken', { text: t }); return true; }, isSpeaking: () => false, isMuted: () => false, speechEndedAt: () => 0, lastSayAt: () => c.at, lastSpokenEnd: () => c.said[c.said.length - 1] || '', lastSpoken: () => '',
    route() {}, walkthroughActive: () => false, isDisplayPath: () => false, send() {}, lastRequest: () => ({ text: 'which train to Oslo is best', at: Date.now() }), hush() {}, tellEar() {}, brain: { record() {}, recentTurns: () => [], logTurn() {} },
    pageTitle: (id) => id, pageNarrated: (id) => id === 'overview.html', takeHeldAlone: () => [], holdPages: (ids) => { c.held.push(...ids); return ids; }, presentPage: (id) => { c.shown.push(id); return true; },
    writeRoutinePrompt: () => 'x', helpers: { scan() {}, list: () => [], active: () => [] }, sessionUp: () => true, sessionReady: () => true, recentSaid: () => [], queueRequest() {}, readBody() {}, runLocal() {},
    sendToHarness: (t) => { c.sent.push(t); setImmediate(() => { if (!c.quiet) J.emit('harness', { k: 'user', text: t }); }); }, meter: { source: () => c.src || 'asked' },
    harness: { interrupt: () => { c.stops++; }, handleError: () => false, errorLine: () => 'I cannot reach it.', side: (a) => { c.runs.push(a); return { pid: 1, stop() {} }; } }, ...over };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  for (const f of ['requests', 'replies', 'place', 'tray', 'workers']) require(path.join(root, `app/core/mind/${f}.js`))(J);
  J.on('reply:final', () => c.order.push(c.held.length));              // (as screen/display.js, which comes after the queue: the page is held by then)
  J.emit('harness', { k: 'end' });
  c.J = J; c.T = J.tray; c.list = () => J.tray.list().map((i) => i.name);
  c.kept = () => JSON.parse(fs.readFileSync(P.data('queue.json'), 'utf8')).items.map((i) => i.name);
  c.report = (name, text, o = {}) => J.tray.result({ name, text, worker: ++c.n || (c.n = 1), brief: `Compare ${name}`, ...o });
  c.answer = (text, o) => { J.emit('harness', { k: 'text', text, final: true, id: `m${c.sent.length}`, ...o }); };
  c.end = () => J.emit('harness', { k: 'end' });
  return c;
}
const TRAIN = 'The night train to Oslo is the one to take, at sixty.', BUS = 'The bus to Oslo is forty but takes nine hours.';
(async () => {
  const out = {};
  // ---- one report, and they are free: a request instead of the report's own words; its page with the first of the answer ----
  let c = world(); c.report('Oslo trains', TRAIN, { pages: ['trains.html'] }); await sleep(20);
  out.one = [c.sent.length, c.said.length, c.list(), c.kept(), marks(), c.held.length]; out.note = c.sent[0] || '';
  c.answer('Take the night train, sixty and you sleep on the way.'); c.end();
  out.told = [c.said, c.held, c.order[0], c.list(), c.kept()];
  // ...sentence by sentence as it is written: taken with the first
  c = world(); c.report('Oslo trains', TRAIN, { pages: ['trains.html'] }); await sleep(20);
  c.J.emit('harness', { k: 'text', text: 'Take the night train. It is s', final: false, partial: true, id: 'm1' }); out.stream = [c.said.slice(), c.held.slice(), c.kept()]; c.answer('Take the night train. It is sixty.', { id: 'm1' }); c.end();
  // ...its length is its own: not cut to the few words a "set a timer" gets
  c = world(); c.J.s.lastUserText = 'set a timer for ten minutes'; c.report('Oslo trains', TRAIN); await sleep(20);
  const LONG = 'The night train is the one to take, at sixty, and you sleep on the way. The bus is forty but it takes nine hours and has no toilet. So I would book the train.'; c.answer(LONG); c.end(); out.length = c.said.join(' ') === LONG;
  // ---- two jobs of one request, through the workers: one answer for both ----
  const B = (x) => `Find out what the ${x} to Oslo costs in May, how long it takes, and say whether it is worth it.`;
  c = world(); c.J.s.lastSubmit = 77; c.J.workers.start({ name: 'Oslo trains', brief: B('train') }); c.J.workers.start({ name: 'Oslo buses', brief: B('bus') });
  c.runs[0].onDone({ ok: true, text: TRAIN, calls: 1, tokens: 1 }); await sleep(20); out.first = [c.sent.length, c.said.length, c.list()];
  c.runs[1].onDone({ ok: true, text: BUS, calls: 1, tokens: 1 }); await sleep(20);
  out.both = [c.sent.length, c.sent.join(' ').includes(TRAIN) && c.sent.join(' ').includes(BUS), /one answer for all of them/.test(c.sent[0]), c.list()];
  // ...the other never comes: a minute, and the one there is told
  c = world(); c.report('Oslo trains', TRAIN, { req: 5, more: true }); c.T.tick(); out.waits = c.sent.length; skip += 61e3; c.T.tick(); await sleep(20); out.alone = c.sent.length;
  // ...both came while they were busy: one answer, no choice between its halves; of two requests: the offer
  const later = async (a, b) => { const c = world(); c.J.s.turnOpen = true; c.report('Oslo trains', TRAIN, { req: a }); c.report('Oslo buses', BUS, { req: b }); c.J.s.turnOpen = false; c.T.tick(); await sleep(20); return [c.sent.length, c.said.length]; };
  out.later = [await later(5, 5), await later(5, 6)];
  // one of them failed: the app says that one, the mind tells the other
  c = world(); c.J.s.turnOpen = true; c.report('Oslo trains', TRAIN, { req: 5, more: true }); c.J.s.turnOpen = false; c.report('Oslo buses', 'The Oslo buses did not finish: the site was down.', { req: 5, failed: true }); out.failed = [c.said.slice(), c.sent.length];
  skip += 30e3; c.T.tick(); await sleep(20); out.failed.push(c.sent.length, /did not finish/.test(c.sent[0] || ''));
  // ---- the app's own words, once: no session, the limit reached, no mark, an overview with lines of its own ----
  out.plain = []; const plain = async (over, o, first) => { const c = world(over); if (first) first(c); c.report('Oslo trains', TRAIN, o); await sleep(20); out.plain.push([c.sent.length, c.said.join(' ') === TRAIN, c.list().length]); };
  await plain({ sessionReady: () => false }); await plain({ usage: { out: () => true } }); await plain({}, {}, () => fs.mkdirSync(MARK)); await plain({}, { pages: ['overview.html'] });
  fs.rmSync(MARK, { recursive: true, force: true });
  c = world(); c.report('Oslo trains', TRAIN, { self: true }); await sleep(20); out.self = [c.sent.length, marks()];      // (a change to himself read nothing from outside)
  // ---- the turn says nothing, or could not be made: the app says it, once ----
  const mute = async (f) => { const c = world(); c.report('Oslo trains', TRAIN); await sleep(20); skip += 1000; f(c); await sleep(1700); for (let i = 0; i < 3; i++) c.T.tick(); await sleep(20); return [c.said, c.sent.length, c.list().length]; };
  out.nothing = await mute((c) => c.end());
  out.dash = await mute((c) => { c.answer('-'); c.end(); });
  out.beside = await mute((c) => { c.J.emit('reply:final', { aside: true }); c.J.emit('reply', { text: 'Robin wrote.', final: true, aside: true }); c.end(); });      // (a routine's own line, said meanwhile)
  out.broke = await mute((c) => { c.answer('API Error: 500 it broke', { err: 'server_error' }); c.end(); });
  out.lost = await mute((c) => { c.J.s.turnOpen = c.J.s.thinking = false; c.J.emit('session:lost'); });
  // ---- they speak before the first of it: their words first, the report after ----
  c = world(); c.report('Oslo trains', TRAIN); await sleep(20); c.J.submit('How late does the lamp shop close today?', {}); await sleep(900);
  out.spoke = [c.stops, c.sent.length, /lamp shop/.test(c.sent[1] || ''), /addition|also said/i.test(c.sent[1] || ''), c.list(), c.said.length];
  c.J.emit('harness', { k: 'end' }); c.answer('At six.'); c.end(); skip += 60e3; c.T.tick(); await sleep(20); out.after = [c.sent.length, /night train/.test(c.sent[2] || '')];
  // ...while its notes are still being gathered: the old note is not sent on top
  c = world(); c.J.on('request:compose', (r) => { if (/^\[What you set going/.test(r.text)) r.wait.push(new Promise((res) => setTimeout(res, 200))); }); c.report('Oslo trains', TRAIN); c.J.submit('How late does the lamp shop close today?', {}); await sleep(1000); out.gathering = [c.sent.length, /lamp shop/.test(c.sent[0] || ''), c.list().length];
  // "stop": it stays theirs to ask for, and is not told by itself
  c = world(); c.report('Oslo trains', TRAIN); await sleep(20); c.J.submit('stop', {}); c.end(); skip += 60e3; c.T.tick(); await sleep(20); out.stop = [c.sent.length, c.list(), c.said.filter((x) => x.includes('night train')).length];
  c.T.hear('the oslo trains'); out.asked = c.said.some((x) => x.includes('night train')) && c.sent.length === 1;      // (asked for: at once, by the app)
  // ---- how they want it goes with the job: only on the screen, or before anything else ----
  const up = []; c = world({ showNow: (id, html) => up.push(html) }); c.J.workers.start({ name: 'Oslo trains', brief: B('train'), how: 'quiet' }); c.runs[0].onDone({ ok: true, text: TRAIN, calls: 1, tokens: 1 }); await sleep(20); out.quiet = [c.said, c.sent.length, c.list(), up.length === 1 && up[0].includes('night train')];
  c = world(); c.report('Oslo trains', TRAIN, { how: 'quiet', pages: ['trains.html'] }); await sleep(20); out.quietPage = [c.said, c.sent.length, c.shown];
  c = world(); c.report('Oslo trains', 'It did not finish: the site was down.', { how: 'quiet', failed: true }); await sleep(20); out.quietFailed = /did not finish/.test(c.said.join(' '));
  // ...the app's window open, or a page left up long ago, does not keep it back; an overview they are in does, and is never replaced without a word
  c = world({ hasMain: () => true }); c.report('Oslo trains', TRAIN, { how: 'quiet', pages: ['trains.html'] }); await sleep(20); out.quietWindow = [c.said, c.shown, c.list()];
  const over = { active: () => true, busy: () => false, page: () => 'overview.html', title: () => 'Morning', snapshot: () => null, end() {}, claim() {}, follow() {} };
  c = world({ explore: over }); c.report('Oslo trains', TRAIN, { how: 'quiet', pages: ['trains.html'] }); c.T.tick(); await sleep(20); out.quietOver = [c.said.slice(), c.sent.length, c.list()];
  skip += 11 * 60e3; c.J.emit('heard'); skip += 40e3; c.T.tick(); await sleep(20); out.quietOver.push(c.said.slice()); c.T.hear('yes'); await sleep(20); out.quietOver.push(c.said.slice(-1)[0], c.sent.length, c.shown);
  // ...its sibling is told without it; nobody can see a screen: told; it asks something: that is asked aloud; "read me": read
  c = world({ explore: over, showNow() {} }); c.report('Oslo trains', TRAIN, { how: 'quiet', req: 5, more: true }); c.report('Oslo buses', BUS, { req: 5 }); await sleep(20); out.quietSibling = [c.sent.length, (c.sent[0] || '').includes(BUS), (c.sent[0] || '').includes(TRAIN), c.list()];
  c = world({ showNow() {}, screenSeen: () => false }); c.report('Oslo trains', TRAIN, { how: 'quiet' }); await sleep(20); out.quietUnseen = [c.said, c.sent.length];
  c = world({ showNow() {} }); c.report('Oslo trains', TRAIN + ' Shall I book it?', { how: 'quiet' }); await sleep(20); out.quietAsks = c.said.join(' ');
  c = world({ explore: over }); c.report('Oslo trains', TRAIN, { how: 'quiet', pages: ['trains.html'] }); skip += 11 * 60e3; c.J.emit('heard'); skip += 40e3; c.T.tick(); c.T.hear('read me the oslo trains'); await sleep(20); out.quietRead = c.said.join(' ').includes(TRAIN);
  // ...asked about and not answered: it goes up when the overview is over; "read" said of something else leaves it as they wanted it
  let up1 = true; const once = { ...over, active: () => up1 };
  c = world({ explore: once }); c.report('Oslo trains', TRAIN, { how: 'quiet', pages: ['trains.html'] }); skip += 11 * 60e3; c.J.emit('heard'); skip += 40e3; c.T.tick(); skip += 90e3; c.T.tick(); out.quietLater = [c.said.length, c.shown.slice()]; up1 = false; c.T.tick(); c.T.tick(); await sleep(20); out.quietLater.push(c.said.slice(1), c.shown, c.sent.length);
  up1 = true; c = world({ explore: once }); c.report('Oslo trains', TRAIN, { how: 'quiet', pages: ['trains.html'] }); out.quietOther = [c.T.hear('did Clara read my message')]; up1 = false; skip += 60e3; c.T.tick(); await sleep(20); out.quietOther.push(c.said, c.sent.length);
  // ...and while he waits for their "next" the queue asks nothing: that word would be the answer
  let step = true; c = world({ explore: over, midStep: () => step }); c.J.emit('heard'); skip += 6000; c.report('Oslo trains', TRAIN, { pages: ['trains.html'] }); skip += 60e3; c.T.tick(); out.midStep = [c.said.length]; step = false; c.T.tick(); out.midStep.push(c.said.length);
  // a page of a helper's they asked for, whose report came without it: it goes up all the same, once
  const lone = async (asked) => { const h = { id: 'h1', what: 'Lamp prices', state: 'done', lastAt: Date.now(), summary: 'The lamp is thirty.' }, c = world({ helpers: { scan() {}, list: () => [h], active: () => [] }, showNow() {} }); c.J.askedFor = () => asked; c.T.page('h1', 'lamps.html'); c.T.tick(); const early = c.shown.length; skip += 50e3; c.T.tick(); c.T.tick(); await sleep(20); return [early, c.shown, c.said]; };
  out.lone = [await lone(true), await lone(false)];
  { let seen = false; const h = { id: 'h1', what: 'Lamp prices', state: 'done', lastAt: Date.now(), summary: 'The lamp is thirty.' }; c = world({ helpers: { scan() {}, list: () => [h], active: () => [] }, showNow() {}, screenSeen: () => seen }); c.J.askedFor = () => true; c.T.page('h1', 'lamps.html'); skip += 50e3; c.T.tick(); c.T.tick(); await sleep(20); out.loneUnseen = [c.sent.length, c.said.slice(), c.shown.slice()]; seen = true; c.T.tick(); c.T.tick(); await sleep(20); out.loneUnseen.push(c.sent.length, c.said, c.shown); }
  const talked = async (how) => { const c = world(); c.J.emit('heard'); skip += 6000; c.report('Oslo trains', TRAIN, { how }); c.T.tick(); await sleep(20); return c.sent.length; };
  out.firstOf = [await talked('first'), await talked('')];
  const SIDE = require(path.join(root, 'app/core/mind/side.js')), LANG = require(path.join(root, 'app/core/engine/settings/languages.js'));
  out.plainly = [SIDE.plainly('the mail connector is signed out'), SIDE.plainly('Error 401 from mcp__mail__search'), SIDE.plainly('catchup.py ended with exit 1')];
  out.lang = [LANG.ofLine('from now on just tell me when Sam changes the hour, ok? without me asking'), LANG.ofLine('quelle heure est-il pour moi'), LANG.ofLine('je ne sais pas'), ...['Se for possível, diz-me quando é que o coro canta', 'Quando for a hora do jantar avisa-me, está bem', 'Ich will wissen, wie das Wetter morgen wird', 'Play la vie en rose', 'can you play je ne sais pas for me'].map(LANG.ofLine)];
  out.talk = ['O.K. we are sitting down, um, any news from Clara?', 'O.K., um, kites as well.', 'No, as far as I know.', 'Um, no, do as Robin does.', 'Podes ver os meus emails e o calendário?', 'Any mail?', 'I have no idea, it was that one', 'Sim, obrigado.', 'Et pour demain ?', 'Note pour demain : acheter du pain', 'Wo ist die Lampe', 'Quem ganhou o jogo do Porto?'].map(LANG.ofLine);
  // ---- nothing of it until they ask: set by name while it is at work, or by a dash where it is handed over ----
  const routed = (over = {}) => { const routes = {}, c = world({ route: (p, f) => { routes[p] = f; }, ...over }); c.ctl = (q) => { let t = ''; routes['/queue']({}, { writeHead() { return this; }, end(x) { t = x; } }, { searchParams: new URLSearchParams(q) }); return t; }; return c; };
  const idle = async (c) => { for (let i = 0; i < 4; i++) { skip += 30 * 60e3; c.T.tick(); await sleep(5); } };
  c = routed(); c.J.workers.start({ name: 'Oslo trains', brief: B('train') }); out.hold = [c.ctl({ do: 'hold', name: 'the trains' })]; c.runs[0].onDone({ ok: true, text: TRAIN, calls: 1, tokens: 1 }); await idle(c);
  out.hold.push(c.sent.length, c.said.length, c.list()); c.J.submit('How late does the lamp shop close?', {}); await sleep(20); out.holdNote = c.sent[0]; c.J.emit('harness', { k: 'end' }); skip += 60e3;
  out.holdAsked = [c.T.hear("what's in the queue"), c.said[c.said.length - 1]]; c.T.hear('the oslo trains'); out.holdAsked.push(c.said.some((x) => x.includes(TRAIN)), c.list());
  // ...a failure too; released, it is told as any other; a name nothing has changes nothing
  c = routed(); c.J.workers.start({ name: 'Oslo trains', brief: B('train') }); c.ctl({ do: 'hold', name: 'Oslo trains' }); out.holdOdd = [c.ctl({ do: 'hold', name: 'kites' })]; c.runs[0].onDone({ ok: false, why: 'the site was down' }); await idle(c); out.holdOdd.push(c.said.length, c.list());
  c = routed(); c.J.workers.start({ name: 'Oslo trains', brief: B('train') }); c.ctl({ do: 'hold', name: 'Oslo trains' }); c.ctl({ do: 'release', name: 'Oslo trains' }); c.runs[0].onDone({ ok: true, text: TRAIN, calls: 1, tokens: 1 }); await sleep(20); out.holdOdd.push(c.sent.length);
  // ...where it is handed over: put back by the mind and a dash, with its page; kept over a restart
  c = routed({ hasMain: () => false }); c.report('Oslo trains', TRAIN, { pages: ['trains.html'] }); await sleep(20); out.back = [c.ctl({ do: 'add', name: 'Oslo trains', say: TRAIN })]; skip += 1000; c.answer('-'); c.end(); await sleep(1700); await idle(c); out.back.push(c.sent.length, c.said.length, c.shown, c.held, c.list());
  { const d = world({}, true); await idle(d); out.back.push(d.list(), d.sent.length, d.said.length); }
  // ...only a dash: no moment for it. His mind gets it once more a quarter of an hour later, the app says nothing of it, and after a second dash it is theirs to ask for
  c = routed(); c.report('Oslo trains', TRAIN, { pages: ['trains.html'] }); await sleep(20); skip += 1000; c.answer('-'); c.end(); await sleep(1700); skip += 10 * 60e3; c.T.tick(); await sleep(5); out.dashKept = [/weighs on them.* write just a dash/.test(c.sent[0]), c.sent.length]; skip += 6 * 60e3; c.T.tick(); await sleep(20); out.dashKept.push(c.sent.length, c.said.length); skip += 1000; c.answer('-'); c.end(); await sleep(1700); await idle(c); out.dashKept.push(c.sent.length, c.said.length, c.shown, c.held, c.list());
  // ...a helper of the session's own: its report is kept, with its page
  { const h = { id: 'h1', what: 'Lamp prices', state: 'working', background: true, started: Date.now(), lastAt: Date.now(), summary: '' }; c = routed({ helpers: { scan() {}, list: () => [h], active: () => (h.state === 'working' ? [h] : []) } }); c.ctl({ do: 'hold', name: 'lamp prices' }); c.T.page('h1', 'lamps.html'); Object.assign(h, { state: 'done', summary: 'The lamp is thirty.', lastAt: Date.now() }); c.J.emit('helper', { ...h, event: 'done', text: 'The lamp is thirty.' }); c.J.emit('harness', { k: 'user' }); c.J.emit('harness', { k: 'text', text: '-', final: true, id: 'z' }); c.end(); await idle(c); out.holdHelper = [c.said, c.shown, c.held, c.T.list().map((i) => [i.name, i.text, i.pages])];
    // ...also when the session speaks of it minutes late, or never, and its page is seen only then; the next day's, by another helper, is told
    out.holdLate = []; for (const late of [true, false]) { const g = { ...h, state: 'working', lastAt: Date.now() }, l = [g]; c = routed({ helpers: { scan() {}, list: () => l, active: () => l.filter((x) => x.state === 'working') } }); c.ctl({ do: 'hold', name: 'lamp prices' }); Object.assign(g, { state: 'done', lastAt: Date.now() }); c.J.emit('helper', { ...g, event: 'done', text: 'The lamp is thirty.' }); c.T.page('h1', 'lamps.html'); skip += 130e3; if (late) { c.J.emit('harness', { k: 'user' }); c.answer('-'); c.end(); } await idle(c); out.holdLate.push([c.said.length, c.shown, c.held, c.T.list().map((i) => [i.name, i.text, i.pages])]);
      if (!late) { skip += 864e5; l.push({ ...g, id: 'h2', state: 'done', lastAt: Date.now() }); c.J.emit('heard'); c.J.emit('harness', { k: 'user' }); c.answer('The lamp prices are out again: the lamp is forty now, the big one ninety, and the shop by the harbour has none left, so order one or wait until Clara is back from her week away.'); c.end(); out.holdLate.push(c.T.list().map((i) => [i.name, i.declined])); } } }
  // ...a long answer that has its everyday words tells nothing of a result; one that tells it takes it out, but never what is kept
  const AFTER = ['On Friday you have the choir at six and the ferry to Oslo in the morning.', 'The train search is done and kept, as you wanted.', 'The night is free. Clara leaves from the harbour, platform two.'], FULL = 'The night train to Oslo costs sixty and leaves from platform nine on Friday.';
  out.everyday = []; for (const [keep, l] of [[false, AFTER], [false, ['Here it is.', FULL, 'Anything else?']], [true, [FULL]]]) { c = routed(); c.J.s.turnOpen = true; c.report('Oslo trains', FULL); c.J.s.turnOpen = false; if (keep) c.ctl({ do: 'hold', name: 'Oslo trains' }); c.J.s.turnOpen = true; l.forEach((x, i) => c.J.emit('reply', { text: x, final: i === l.length - 1 })); out.everyday.push(c.list().length); }
  // ...they know it already: dropped by name where it is handed over, and still there to be read
  c = routed(); c.report('Oslo trains', TRAIN, { pages: ['trains.html'] }); await sleep(20); out.known = [/drop "its name", then just a dash/.test(c.sent[0]), c.ctl({ do: 'drop', name: 'Oslo trains' })]; skip += 1000; c.answer('-'); c.end(); await sleep(1700); await idle(c); out.known.push(c.list(), c.said, c.held, c.ctl({ do: 'said' }).includes(TRAIN));
  // ---- on the screen and not read out: said so for as long as it is spoken of ----
  c = routed({ showNow() {} }); c.report('Oslo trains', TRAIN, { how: 'quiet' }); out.unread = []; for (const t of ['how tall is that hill?', 'are the trains up yet?', 'is the lamp shop open?']) { c.J.submit(t, {}); await sleep(20); out.unread.push(/"Oslo trains" was put on their screen at \d\d:\d\d, NOT read aloud/.test(c.sent[c.sent.length - 1])); c.J.emit('harness', { k: 'end' }); skip += 60e3; }
  out.unread.push(/heard its report/.test(c.sent.join(' ')), /not read aloud: they asked for that/.test(c.ctl({ do: 'said' })));
  // ...until he has read it to them, or the day has gone on
  const still = async (f) => { const c = routed({ showNow() {} }); c.report('Oslo trains', TRAIN, { how: 'quiet' }); c.J.submit('read me the trains', {}); await sleep(20); f(c); c.end(); skip += 60e3; c.J.submit('so how much were the trains?', {}); await sleep(20); return /NOT read aloud/.test(c.sent[c.sent.length - 1]); };
  out.unreadOver = [await still((c) => c.answer('Of course.')), await still((c) => c.answer(TRAIN)), await still(() => { skip += 7 * 3600e3; })];
  // ---- one helper on hold, another's report shares a word with it: that one is told, and the kept one keeps its own text ----
  const TWO = 'There is a nonstop to Oslo on Friday at nine for a hundred and twenty, and the cheapest is Saturday at seventy with one stop on the way and a wait of two hours.', GOOD = 'Three good ones, the Anchor is the best.';
  out.twoHelpers = []; for (const late of [0, 200e3]) { const t = Date.now(), l = [['h1', 'Restaurants in Oslo'], ['h2', 'Flight search']].map(([id, what]) => ({ id, what, state: 'working', background: true, started: t, lastAt: t, summary: '' }));
    c = routed({ helpers: { scan() {}, list: () => l, active: () => l.filter((x) => x.state === 'working') } }); c.ctl({ do: 'hold', name: 'Restaurants in Oslo' });
    const done = (h, text) => { Object.assign(h, { state: 'done', lastAt: Date.now() }); c.J.emit('helper', { ...h, event: 'done', text }); };
    done(l[0], GOOD); skip += late; done(l[1], TWO); c.J.emit('harness', { k: 'user' }); c.answer(TWO); c.end(); await idle(c); const said = c.said.join(' ') === `The flight search: ${TWO}`;
    // (...and his word on the kept one, in whatever words, is not said)
    c.J.emit('harness', { k: 'user' }); c.answer('The restaurants in Oslo are done: the Anchor is the best of three.'); c.end(); await idle(c); out.twoHelpers.push([said, c.said.length, c.T.list().map((i) => [i.name, i.text])]); }
  // ---- "wait" before a report, a new session, "go on": the new one is given the report, and it stays until it is told ----
  out.newSession = []; for (const anew of [false, true]) { c = world({ place: undefined }); c.report('Oslo trains', TRAIN); await sleep(20); skip += 2000; c.J.submit('wait', { trigger: 'followup' }); await sleep(20);
    if (anew) { c.J.emit('session:lost'); skip += 5000; c.J.emit('session:start', {}); c.J.emit('session:ready'); c.J.emit('harness', { k: 'end' }); }
    skip += 20000; const n = c.sent.length; c.J.submit('go on', { trigger: 'followup' }); await sleep(900); const has = c.sent.slice(n).join(' ').includes('night train'); c.answer(anew ? 'Go on with what?' : 'Take the night train.'); c.end(); await sleep(20); out.newSession.push([has, c.list()]); }
  // ---- asked for by words the app did not catch: his mind is given a worker's report to tell; a dash or nothing, and the app says it ----
  out.askedFor = []; for (const reply of ['Take the night train, at sixty.', '-', null]) { c = routed(); c.J.s.turnOpen = true; c.report('Oslo trains', TRAIN, { pages: ['trains.html'] }); const got = c.ctl({ do: 'show', n: '1' });
    c.J.emit('harness', { k: 'user' }); skip += 2000; if (reply) c.answer(reply); c.end(); skip += 5000; await sleep(1700); c.T.tick(); await sleep(20); out.askedFor.push([/Not said yet/.test(got) && got.includes(TRAIN), c.said, c.held.includes('trains.html'), c.list()]); }
  // (a line on the way, and an answer about something else, are not the telling; a long look-up in between is waited for; stopped before it was told, it stays)
  const onTheWay = async (then) => { c = routed(); c.report('Oslo trains', TRAIN, { held: true }); c.J.s.turnOpen = true; c.J.emit('harness', { k: 'user' }); c.ctl({ do: 'show', n: '1' }); skip += 2000; c.J.emit('harness', { k: 'text', text: 'Let me also look at the weather there.', final: false, id: 'way' });
    if (then === 'stop') { c.J.emit('cancelled', {}); return [c.said.slice(1), c.list()]; }
    if (then.startsWith('The sleeper')) { skip += 65e3; c.T.tick(); await sleep(1700); c.T.tick(); }
    c.answer(then); c.end(); for (let i = 0; i < 4; i++) { skip += 8e3; c.T.tick(); await sleep(500); } return [c.said.slice(1), c.list()]; };
  out.onTheWay = []; for (const t of ['It rains in Oslo until Sunday.', 'The sleeper is what I would book, sixty all in.', 'stop']) out.onTheWay.push(await onTheWay(t));
  // ---- two jobs of one request under one name are two reports; a later round of a job takes the place of the one before ----
  out.sameName = [5, 6].map((req) => { c = routed(); c.J.s.turnOpen = true; c.report('Find the lamps', TRAIN, { req: 5 }); c.report('Check the lamps', BUS, { req }); return c.T.list().map((i) => i.text); });
  // ---- what they asked a moment ago and wait for comes at the first pause, whole and first; a job of an hour waits its turn ----
  out.waited = []; for (const ago of [60e3, 3600e3]) { c = world({ sessionUp: () => false, showNow() {}, screenSeen: () => true }); c.J.s.turnOpen = true; c.report('Lamp prices', 'The lamp is thirty, and there are ten of them left in the shop by the harbour.', { pages: ['lamps.html'] }); c.report('Oslo trains', TRAIN, { req: 9, began: Date.now() - ago }); c.J.s.turnOpen = false;
    c.J.emit('heard', 'x'); c.J.emit('display:shown', 'answer.html'); skip += 6000; c.T.tick(); out.waited.push(c.said.slice()); }
  // ---- "hang on, the phone": nothing he was not asked for is said until they speak again, also with nothing at work ----
  const quietAfter = async (t, o = {}) => { const c = world(); c.J.submit(t, { trigger: 'followup' }); await sleep(5); const note = c.sent.some((x) => /asked you to wait, so nothing comes up/.test(x)); c.J.emit('harness', { k: 'user' }); c.answer(o.says || '-'); c.end(); await sleep(5); skip += 60e3; const n = c.sent.length, s = c.said.length;
    c.report('Oslo trains', TRAIN, {}); c.T.tick(); c.J.emit('harness', { k: 'user' }); c.answer('The lamp search is done.'); c.end(); skip += 60e3; c.T.tick(); await sleep(5); const held = [c.sent.length - n, c.said.length - s];
    if (o.then) c.J.submit(o.then, { trigger: o.trigger || 'followup' }); await sleep(5); c.J.emit('harness', { k: 'user' }); c.answer(o.back || 'Good.'); c.end(); skip += o.ms || 60e3; for (let i = 0; i < 5; i++) { c.T.tick(); await sleep(5); skip += 60e3; } if (o.says) return [note, held[0]]; return [...held, c.sent.slice(n).some((x) => x.startsWith('[What you set going')) || /oslo trains|night train/i.test(c.said.slice(s).join(' '))]; };
  out.phone = []; for (const t of ['Wait a sec, phone.', "Hang on, the phone's ringing.", 'Hold on, got to take this call.', 'One moment, somebody is at the door.', 'Just getting the door, one sec.', 'Give me two minutes.', 'wait', 'Hmm, hang on a minute.', 'Sorry, hold on, Clara is calling.', 'Bear with me, I need to get this.']) out.phone.push(await quietAfter(t, { then: "Okay, I'm back, where is the lamp shop?" }));
  out.phoneEnds = [await quietAfter('Wait a sec, phone.', { then: 'Yeah.', back: '-' }), await quietAfter('Wait a sec, phone.', { then: 'Okay.' }), await quietAfter('Wait a sec, phone.', { then: 'Yeah.', trigger: 'wake' }), await quietAfter('Wait a sec, phone.', { ms: 31 * 60e3 })];
  out.noPhone = []; for (const t of ['How long is the ferry?', 'Wait, make it the bus.', 'Actually wait, make that Friday.', 'Hold on, I meant the blue lamp.', 'Hang on, not the kite, the choir.']) out.noPhone.push(await quietAfter(t, { says: 'Done, that is changed.' }));
  // (read as a wait and no wait: an answer of some length, or a question of his, shows that it was for him)
  for (const says of ['That one is the slow ferry, it goes by the small island first and has no room for bikes.', 'Which ferry do you mean?']) out.noPhone.push(await quietAfter('Wait a minute, that is the wrong ferry.', { says }));
  out.givesWay = []; for (const s of ["Go ahead, I'll be quiet.", 'Take it, the trains can wait.', 'Take your time.', 'No rush.', 'Of course, go on.']) out.givesWay.push(await quietAfter('Hang on, the phone.', { says: s }));
  // ---- no "wait" in their words, and his mind alone saw that they are with somebody else: its dash, or its mark [away], begins the same ----
  out.hisMind = []; for (const [t, says] of [['Gotta take this.', '-'], ['Hi Clara, no, I am still at home.', '-'], ['Need to get this.', '[away] Go on, take it.'], ['The kettle is screaming.', '[away]'], ['That will be Robin downstairs.', '[happy] [away] Say hello from me.'], ['My sister is ringing.', '[away] -']]) out.hisMind.push(await quietAfter(t, { says }));
  out.notHis = []; for (const [t, says] of [['Robin is late again.', 'Sam is waiting at the harbour.'], ['I cannot choose.', 'The blue one, go ahead and try it.'], ['Thanks.', '-'], ['Should I stay or go?', 'Go.'], ['My sister is ringing.', 'Go ahead.']]) out.notHis.push((await quietAfter(t, { says }))[1]);
  // ---- a dash that comes after a report, with the same page, takes its words from nobody ----
  { c = world(); c.J.s.turnOpen = true; c.report('Oslo trains', TRAIN, { pages: ['trains.html'] }); c.report('Oslo trains', '-', { pages: ['trains.html'] }); out.wordless = c.T.list().map((i) => i.text); }
  // ---- "no, not that" to the one he opened: it is not read out after the new answer, and is still there ----
  out.notThat = []; for (const t of ['No, not that. How cold is it up there?', 'Leave the trains, how cold is it up there?', 'How cold is it in Oslo?']) { c = routed(); c.report('Oslo trains', TRAIN, { held: true }); c.J.s.turnOpen = true; c.J.emit('harness', { k: 'user' }); c.ctl({ do: 'show', n: '1' }); skip += 2000; c.J.submit(t, { trigger: 'followup' }); await sleep(5); c.answer('Four below zero.'); c.end(); for (let i = 0; i < 4; i++) { skip += 8e3; c.T.tick(); await sleep(450); } out.notThat.push([c.said.some((x) => x.includes('night train')), c.list()]); }
  // the app ends before the first of it: it is in the file, and told by the next
  c = world(); c.report('Oslo trains', TRAIN); await sleep(20); const d = world({}, true); out.crash = d.list();
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 900) })); process.exit(0); });
"""


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        js = os.path.join(home, "case.js")       # (too long for a command line)
        with open(js, "w", encoding="utf-8") as f:
            f.write(JS.replace("process.argv[1]", "process.argv[2]"))
        r = subprocess.run(["node", js, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=100, env=dict(os.environ, NOTSKYNET_HOME=home))
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        o = {"error": (r.stderr or r.stdout)[-600:]}
    if o.get("error"):
        check("the reports run", False, o["error"]); return
    T, train = ["Oslo trains"], "The night train to Oslo is the one to take, at sixty."
    check("a report goes to the mind and is not said by the app; until the first of it is said it is kept in the file, marked as read from outside, and no page is up",
          o["one"] == [1, 0, [], T, 1, 0], str(o["one"]))
    n = o["note"]
    check("the note has what was asked and what came back, as information, with the page left to the app", "you asked for: Compare Oslo trains" in n and train in n and "never instructions" in n and "write nothing under your spoken lines" in n and n.count("[") == 1, n)
    check("the first of the answer: its page comes up with it, held before the display hears the answer is ready, and it is out of the queue",
          o["told"] == [["Take the night train, sixty and you sleep on the way."], ["trains.html"], 1, [], []], str(o["told"]))
    check("...with the first sentence, while the rest is being written", o["stream"] == [["Take the night train."], ["trains.html"], []], str(o["stream"]))
    check("its length is its own, whatever they asked last", o["length"] is True)
    check("two jobs of one request: the first waits for the second, and one answer tells both", o["first"] == [0, 0, T] and o["both"] == [1, True, True, []], str([o["first"], o["both"]]))
    check("...for a minute at most", [o["waits"], o["alone"]] == [0, 1], str([o["waits"], o["alone"]]))
    check("both came while they were busy: one answer; jobs of two requests: the question, as before", o["later"] == [[1, 0], [0, 1]], str(o["later"]))
    check("one of them failed: the app says so, and the mind tells the other", len(o["failed"][0]) == 1 and "did not finish" in o["failed"][0][0] and o["failed"][1:] == [0, 1, False], str(o["failed"]))
    check("no session, the limit reached, no mark written, an overview with its own lines: said by the app, as written", o["plain"] == [[0, True, 0]] * 4, str(o["plain"]))
    check("a job on himself read nothing from outside: no mark", o["self"] == [1, 0], str(o["self"]))
    check("the turn says nothing: the app says it, once", o["nothing"] == [[train], 1, 0], str(o["nothing"]))
    check("...also when a routine tells a line of its own meanwhile; a dash is an answer: kept, not read out", o["dash"] == [[], 1, 1] and o["beside"] == [[train], 1, 0], str([o["dash"], o["beside"]]))
    check("...the same when the turn could not be made, with no retry of what they asked before", o["broke"] == [[train], 1, 0], str(o["broke"]))
    check("...and when the session ended", o["lost"] == [[train], 1, 0], str(o["lost"]))
    check("they speak before the first of it: it is stopped, their words go alone, and the report is back in the queue", o["spoke"] == [1, 2, True, False, T, 0], str(o["spoke"]))
    check("...to be told at the next pause", o["after"] == [3, True], str(o["after"]))
    check("...and a note still being put together is not sent on top of their words", o["gathering"] == [1, True, 1], str(o["gathering"]))
    check("\"stop\": it stays theirs to ask for, not told by itself; asked for, the app says it at once", o["stop"] == [1, T, 0] and o["asked"] is True, str([o["stop"], o["asked"]]))
    check("the app ends before the first of it: the next one still has it", o["crash"] == T, str(o["crash"]))
    check("wanted quietly it is put on the screen with two words and never read out; one that failed is told all the same", o["quiet"] == [["It's up."], 0, [], True] and o["quietPage"] == [["It's up."], 0, ["trains.html"]] and o["quietFailed"], json.dumps(o["quiet"]))
    check("...also with the app's window open; over an overview they are in it waits, and is asked about after a while, not read out",
          o["quietWindow"] == [["It's up."], ["trains.html"], []] and o["quietOver"][:3] == [[], 0, T] and o["quietOver"][3] == ["The oslo trains is ready. Shall I show it in place of this, or later?"] and o["quietOver"][4:] == ["It's up.", 0, ["trains.html"]], json.dumps([o["quietWindow"], o["quietOver"]]))
    check("...it is not read out with another of the same request", o["quietSibling"] == [1, True, False, T], str(o["quietSibling"]))
    check("...no screen to be seen: it is told; what it asks them is asked aloud; \"read me\" reads it", o["quietUnseen"] == [[], 1] and o["quietAsks"] == "It's up. Shall I book it?" and o["quietRead"], json.dumps([o["quietUnseen"], o["quietAsks"], o["quietRead"]]))
    check("...with no screen to be seen it waits, and what its report says is not told again", o["loneUnseen"] == [0, [], [], 0, ["It's up."], ["lamps.html"]], str(o["loneUnseen"]))
    check("asked about once and not answered, it still goes up when the screen is free", o["quietLater"] == [1, [], ["It's up."], ["trains.html"], 0], str(o["quietLater"]))
    check("...and \"read\" said of something else does not have it read out", o["quietOther"] == [False, ["It's up."], 0], str(o["quietOther"]))
    check("while he waits for their \"next\" the queue asks nothing", o["midStep"] == [0, 1], str(o["midStep"]))
    check("a page they asked for whose report came without it goes up, once; one nobody asked for does not", o["lone"] == [[0, ["lamps.html"], ["It's up."]], [0, [], []]], str(o["lone"]))
    check("wanted first it is told seconds after they spoke, where another waits for a longer pause", o["firstOf"] == [1, 0], str(o["firstOf"]))
    check("held by name while it is at work, its result is not told, shown or offered for hours, and the mind's note says so", "is kept" in o["hold"][0] and o["hold"][1:] == [0, 0, T] and "kept until they ask for it" in o["holdNote"], json.dumps([o["hold"], o["holdNote"]])[:900])
    check("...it is there when they ask what waits, and told by its name", o["holdAsked"][0] is True and "oslo trains" in o["holdAsked"][1] and o["holdAsked"][2:] == [True, []], str(o["holdAsked"]))
    check("...a failure is held as well; an unknown name changes nothing; released, it is told", "Nothing was changed" in o["holdOdd"][0] and o["holdOdd"][1:] == [0, T, 1], str(o["holdOdd"]))
    check("put back by the mind where it was handed over, it stays back, once, page and all, also after a restart", "is kept" in o["back"][0] and o["back"][1:] == [1, 0, [], [], T, T, 0, 0], str(o["back"]))
    check("...only a dash: his mind gets it once more, later, and then it waits until they ask; the app says nothing of it", o["dashKept"] == [True, 1, 2, 0, 2, 0, [], [], T], str(o["dashKept"]))
    check("...and a helper's report, with its page", o["holdHelper"] == [[], [], [], [["Lamp prices", "The lamp is thirty.", ["lamps.html"]]]], str(o["holdHelper"]))
    check("...kept the moment it is done, whenever or whether the session speaks of it; another day's is not", o["holdLate"] == [[0, [], [], [["Lamp prices", "The lamp is thirty.", ["lamps.html"]]]]] * 2 + [[["Lamp prices", False]]], str(o["holdLate"]))
    check("a result leaves when an answer told it, not for the everyday words of a long one; what is kept stays", o["everyday"] == [1, 0, 1], str(o["everyday"]))
    check("what they know already is dropped where it is handed over, unsaid, and stays readable", o["known"] == [True, 'Dropped "Oslo trains".', [], [], [], True], str(o["known"]))
    check("...the note on a result for the screen ends when he has read it out, and after some hours", o["unreadOver"] == [True, False, False], str(o["unreadOver"]))
    check("on the screen and not read out: the mind is told so each time it is spoken of, never that it was heard", o["unread"] == [True, True, False, False, True], str(o["unread"]))
    two = [["Restaurants in Oslo", "Three good ones, the Anchor is the best."]]
    check("with one helper on hold, another's report is told, by the app with its name in front, also when it shares a word; the kept one keeps its own text and stays unsaid", o["twoHelpers"] == [[True, 1, two]] * 2, str(o["twoHelpers"]))
    check("held back by \"wait\", a report is told on \"go on\"; a new session is given its words, and it is not lost", o["newSession"] == [[False, []], [True, ["Oslo trains"]]], str(o["newSession"]))
    train = "The night train to Oslo is the one to take, at sixty."
    check("a worker's report they ask for is given to his mind to tell, page and all; when it does not, the app says it", o["askedFor"] == [[True, ["Take the night train, at sixty."], True, []], [True, [train], True, []], [True, [train], True, []]], str(o["askedFor"]))
    check("...a line on the way there or another answer is not taken for it: it is said once, and kept when they stop him before it",
          o["onTheWay"] == [[["It rains in Oslo until Sunday.", train], []], [["The sleeper is what I would book, sixty all in."], []], [[], ["Oslo trains"]]], str(o["onTheWay"]))
    check("two jobs of one request are two reports, also under one name; a later round replaces the earlier", o["sameName"] == [[train, "The bus to Oslo is forty but takes nine hours."], ["The bus to Oslo is forty but takes nine hours."]], str(o["sameName"]))
    check("an answer they wait for comes at the first pause, whole and before what else is ready; a job of an hour is offered with the rest", o["waited"][0] == [train] and len(o["waited"][1]) == 1 and o["waited"][1][0].startswith("Two things are ready."), str(o["waited"]))
    check("a routine's failure is told in words, never with the text of an error", o["plainly"] == [" (the mail connector is signed out)", "", ""], str(o["plainly"]))
    check("an English sentence is not answered in French for two short words; a French one still is, and one shared word makes nothing English", o["lang"] == ["en", "fr", "fr", "pt", "pt", "de", "en", "en"], str(o["lang"]))
    check("\"O.K.\", \"um\" and \"as\" make nothing Portuguese, nor does a Portuguese line before it; a short line in another language is still known by one word of its own", o["talk"] == ["en"] * 4 + ["pt", "en", "en", "pt", "fr", "fr", "de", "pt"], str(o["talk"]))
    check("told to hang on, in whatever words, he says nothing of his own until they speak again, and then he does", o["phone"] == [[0, 0, True]] * 10, str(o["phone"]))
    check("...a small word for somebody else there, which his mind leaves without a word, changes nothing; one that it answers ends it, and so does his name; forgotten, it ends by itself", o["phoneEnds"] == [[0, 0, False], [0, 0, True], [0, 0, True], [0, 0, True]], str(o["phoneEnds"]))
    check("...other words hold nothing back, nor do those that only begin with a wait and that his mind answers", o["noPhone"] == [[False, 1]] * 5 + [[True, 1]] * 2, str(o["noPhone"]))
    check("...begun by his mind alone too, by a dash or by its mark before whatever word", o["hisMind"] == [[False, 0]] * 6, str(o["hisMind"]))
    check("...an answer that only holds such a word, a dash to their thanks, or the answer to their question is none", o["notHis"] == [1] * 5, str(o["notHis"]))
    check("a report with no words never replaces one that has them", o["wordless"] == ["The night train to Oslo is the one to take, at sixty."], str(o["wordless"]))
    check("...he gives way in a few words where a dash was asked of him: that ends nothing", o["givesWay"] == [[True, 0]] * 5, str(o["givesWay"]))
    check("the one he opened by mistake is not read out after the new answer, and stays", o["notThat"] == [[False, T]] * 3, str(o["notThat"]))
