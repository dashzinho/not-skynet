"""8 Dec 2026: what he finishes in the background while they use him for something else goes in the queue when the
time comes to present it, and he asks whether they want to see it. On a no it stays in the queue, and they can ask him
to go through it later. Before, someone asked for the briefing, then "in the meantime open the music
app": the briefing's overview, written by its helper during that answer, came up as the other answer's page, the answer
was taken for the briefing's headline, and the briefing's own report was said a hundred seconds later, after he had
gone through half of it. Now a helper's report and the pages it wrote are one thing (mind/tray.js): said at once when
nobody is busy, otherwise queued whole, offered in one question, and presented by the app on a yes or its name."""
import json, os, re, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const out = {};
  const hs = {}, said = [], logs = [], held = [], routes = {}, shown = [];
  let main = true, speaking = false, lastSay = 0, lastEnd = '', alone = [], helpers = [], overview = null, exploreSpoke = false;
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '' },
    log: (m) => logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { said.push(t); lastSay = Date.now(); lastEnd = t; return true; }, isSpeaking: () => speaking, isMuted: () => false, hasMain: () => main,
    lastSayAt: () => lastSay, lastSpokenEnd: () => lastEnd, lastSpoken: () => lastEnd, route: (p, f) => { routes[p] = f; },
    walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), harness: null,
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    // the display, as the queue sees it
    pageTitle: (id) => ({ 'briefing.html': 'Evening briefing', 'flats.html': 'Flat search' }[id] || ''), pageNarrated: (id) => id === 'briefing.html',
    takeHeldAlone: () => alone.splice(0), holdPages: (ids) => held.push(...ids), presentPage: (id, o) => { shown.push([id, !!(o && o.speak)]); return true; },
    helpers: { scan: () => {}, list: () => helpers },
    explore: { active: () => !!overview, page: () => overview, busy: () => !!overview, spokeLast: () => exploreSpoke, claim: () => null, follow: () => false } };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  const T = J.tray;
  const report = (text) => { J.emit('harness', { k: 'text', text, final: true, id: `r${Date.now()}${Math.random()}` }); J.emit('harness', { k: 'end' }); };
  const BRIEF = 'Evening: nothing in the mail needs you and nothing is due, though the parcel tracking would not load for the second order. Your savings account is unchanged and the football tonight starts at nine. The briefing is on your screen, so where do you want to start?';
  const FLATS = 'The flat search is done: seventeen new flats fit what you want and fifty three were passed over, with the two best both in the same street. The shortlist and the list are refreshed and the page shows every one of them by price.';
  J.emit('harness', { k: 'end' });                               // (whatever comes now comes by itself)

  // ---- nobody is busy: said at once, and the pages its helper wrote come up with it ----
  helpers = [{ id: 'h0', what: 'Server check', state: 'done', lastAt: Date.now() }];
  T.page('h0', 'server.html');
  report('Your server check is done and nothing was down for more than a minute today.');
  out.free = [said.length, held.slice(), T.list().length];
  said.length = 0; held.length = 0;

  // ---- kept while they spoke, and nothing is on the screen that would give way: shown at the next pause, not asked ----
  main = false; J.emit('heard', 'open the notes app');
  helpers = [{ id: 'f1', what: 'Your Flights: Porto', state: 'done', lastAt: Date.now() }]; T.page('f1', 'flights.html');
  report(FLATS); T.tick(); out.freeSoon = [said.length, held.length, T.list().length];
  await sleep(3100);
  { const real = Date.now; Date.now = () => real() + 60e3; J.emit('harness', { k: 'end' }); T.tick(); Date.now = real; }
  out.freeShown = [held.slice(), said.some((t) => /\?$/.test(t) && /ready/.test(t)), T.list().length];
  said.length = 0; held.length = 0;
  // ...with a page of his up in a window of its own, it is asked
  J.pageUp = () => true; J.emit('heard', 'open the notes app');
  helpers = [{ id: 'f2', what: 'Your Flights: Faro', state: 'done', lastAt: Date.now() }]; T.page('f2', 'flights.html');
  report(FLATS); await sleep(3100);
  { const real = Date.now; Date.now = () => real() + 60e3; J.emit('harness', { k: 'end' }); T.tick(); Date.now = real; }
  out.pageUp = [held.slice(), said.slice()];
  delete J.pageUp; J.emit('heard', 'yes'); T.hear('yes'); said.length = 0; held.length = 0; main = true;

  // ---- they are in the middle of something: the report is kept whole with its page, and nothing is said ----
  J.emit('heard', 'open the notes app');
  helpers = [{ id: 'h1', what: 'Evening daily briefing', state: 'done', lastAt: Date.now() }];
  T.page('h1', 'matches.html'); T.page('h1', 'briefing.html');
  J.emit('harness', { k: 'text', text: 'Evening: nothing in the', final: false, partial: true, id: 'p1' });
  report(BRIEF);
  out.kept = [said.length, T.list().map((i) => [i.name, i.pages.join(','), i.offered, i.text === BRIEF])];
  // a sentence with no page is not worth a question: it waits for a pause, as before
  report('Done, the label is added.');
  out.small = [T.list().length, logs.some((l) => /held until a pause/.test(l) && /label is added/.test(l))];

  // ---- the offer: not over their words, not on top of a question of his own; then once, in one question ----
  T.tick(); out.tooSoon = said.length;
  lastEnd = 'Shall I send it?'; lastSay = Date.now();          // (before the wait: the queue looks by itself too, and with no question open it offers, as it should)
  await sleep(3100);
  lastEnd = 'Shall I send it?'; lastSay = Date.now(); T.tick(); out.afterHisQuestion = said.length;
  lastEnd = 'The notes app is starting.'; T.tick();
  out.offer = [said.slice(), T.list()[0].offered];
  T.tick(); out.once = said.length;
  // "no": it stays, and is not asked again
  out.no = [T.hear('No, later.'), said[said.length - 1], T.list().map((i) => [i.name, i.declined])];
  said.length = 0; T.tick(); out.notAgain = said.length;
  // the mind is told what they have not heard, once
  const r1 = { text: 'what is the weather', prefix: [] }; J.emit('request:compose', r1);
  const r2 = { text: 'and tomorrow', prefix: [] }; J.emit('request:compose', r2);
  const r3 = { text: '[Scheduled task "x"] y', prefix: [] }; J.emit('request:compose', r3);
  out.note = [r1.prefix.length, /NOT yet heard/.test(r1.prefix[0] || '') && /#\d+ "Evening briefing"/.test(r1.prefix[0]) && /queuectl\.py show N/.test(r1.prefix[0]), r2.prefix.length, r3.prefix.length];
  J.emit('harness', { k: 'end' });
  // an ordinary request is not taken for it
  out.other = [T.hear('Can you open Spotify and play something'), T.hear('What is the briefing saying about my parcel today then'), T.hear('yes')];
  // its name brings it up: the report as written, its page held for it, no model
  out.byName = [T.hear('Okay, can you do the brief now?'), held.slice(), said.length ? said[0].slice(0, 30) : '', T.list().length];
  said.length = 0; held.length = 0;

  // ---- going through an overview: asked as a choice; "carry on" is left to the overview and keeps it queued ----
  overview = 'briefing.html'; exploreSpoke = true; lastEnd = 'Where next: money or football?'; lastSay = Date.now();
  helpers = [{ id: 'h2', what: 'Full flat search rerun', state: 'done', lastAt: Date.now() }];
  T.page('h2', 'flats.html');
  report(FLATS);
  T.tick();
  out.also = [said.slice(), T.hear('Carry on.'), T.list().map((i) => [i.name, i.declined])];
  said.length = 0;
  // later: "what's in the queue" with one waiting presents it; the overview they were in stays a word away
  out.queueAsk = [T.hear("What's in the queue?"), said[said.length - 1], held.length]; said.length = 0;
  out.queue = [T.hear('Yes.'), held.slice(), said.length, T.list().map((i) => [i.name, i.back])];
  out.back = [T.hear('Back to the briefing.'), shown.slice(), said[said.length - 1], T.list().length];
  said.length = 0; held.length = 0; overview = null; exploreSpoke = false;

  // ---- two waiting: named in one line, chosen by a word; one shown another way leaves; one told in an answer leaves ----
  J.emit('heard', 'x');
  helpers = [{ id: 'h3', what: 'Flight comparison', state: 'done', lastAt: Date.now() }]; T.page('h3', 'flights.html'); report(FLATS.replace(/flat search/g, 'flight comparison'));
  helpers = [{ id: 'h4', what: 'Evening daily briefing', state: 'done', lastAt: Date.now() }]; T.page('h4', 'briefing.html'); report(BRIEF);
  out.two = [T.hear('What is ready?'), said[said.length - 1], T.hear('The second one.'), held.slice(), T.list().map((i) => i.name)];
  J.emit('display:shown', 'flights.html');
  out.shown = T.list().length;
  helpers = [{ id: 'h5', what: 'Evening daily briefing', state: 'done', lastAt: Date.now() }]; T.page('h5', 'briefing.html'); J.emit('harness', { k: 'end' }); report(BRIEF);
  const n = T.list().length;
  J.emit('reply', { final: true, text: 'Nothing in the mail needs you and nothing is due, though the parcel tracking would not load for the second order. Your savings account is unchanged.' });
  out.told = [n, T.list().length];
  const call0 = (q) => { let body = ''; routes['/queue']({}, { writeHead: () => ({ end: (t) => { body = t; } }) }, new URL(`http://x/queue?${q}`)); return body; };
  for (const i of T.list()) call0(`do=drop&n=${i.id}`);
  call0('do=add&name=Parcel%20check&say=' + encodeURIComponent(BRIEF));
  J.emit('reply', { final: true, text: 'Nothing in the mail needs you.' });
  const n1 = T.list().length;
  J.emit('reply', { final: true, text: BRIEF.replace('Evening: n', 'N') });
  out.toldPlain = [n1, T.list().length];
  out.empty = [T.hear("What's in the queue?"), said[said.length - 1], T.hear('What is ready?')];

  // ---- the mind uses it: its own closing question naming an item is the offer, and it can add something of its own ----
  helpers = [{ id: 'h7', what: 'Flight comparison', state: 'done', lastAt: Date.now() }]; T.page('h7', 'flights.html'); J.emit('harness', { k: 'end' }); report(FLATS);
  J.emit('reply', { final: true, text: "That's the budget closed. The flight comparison is in the queue. Want it now?" }); lastEnd = 'Want it now?';
  held.length = 0;
  out.mindOffer = [T.hear('Yes.'), held.slice(), T.list().length];
  out.mindAdd = [/^Queued as "Renewal went up"/.test(call0('do=add&name=Renewal%20went%20up&say=Your%20insurance%20renewal%20is%20up%20eight%20percent.')), /^Not added/.test(call0('do=add&name=x')), T.list().map((i) => i.name)];
  J.emit('session:start');
  const q1 = { text: 'thanks, what else', prefix: [] }; J.emit('request:compose', q1);
  out.mindNote = [/never say it to/.test(q1.prefix[0] || ''), /do not bring one up yourself/.test(q1.prefix[0] || ''), /not offered yet/.test(q1.prefix[0] || '')];
  out.unheard = [/one that answers what .{2,5} speaks? of now/.test(q1.prefix[0] || '')]; for (const i of T.list()) out.unheard.push(call0(`do=drop&n=${i.id}`));

  // ---- "queue the brief": the overview they are in is put aside as it stands, and comes back the same ----
  let ended = '', resumed = null;
  J.explore = { active: () => !!overview, page: () => overview, busy: () => !!overview, spokeLast: () => true, claim: () => null, follow: () => false, title: () => 'Evening briefing',
    snapshot: () => ({ id: overview, title: 'Evening briefing', seen: ['mail', 'money'], done: ['Mail and parcels', 'Money'], left: ['Football', 'Needs your call'], cur: 'money', said: {}, closing: '' }),
    end: (why) => { ended = why; overview = null; }, resume: (s) => { resumed = s; overview = s.id; return true; } };
  overview = 'briefing.html'; said.length = 0;
  out.notPark = T.hear('Okay, put the holiday photos on the side for now.');
  out.park = [T.hear('Okay, queue the brief for now.'), ended, said[said.length - 1], T.list().map((i) => [i.name, i.back, i.snap.left.join('|')])];
  const q2 = { text: 'what is the weather', prefix: [] }; J.emit('request:compose', q2);
  out.parkNote = /put aside part-way, done: Mail and parcels, Money; left: Football, Needs your call/.test(q2.prefix[0] || '');
  out.unpark = [T.hear('Can you open the daily brief again?'), resumed && resumed.seen.join(','), T.list().length];
  overview = null; J.explore.active = () => false;

  // ---- the real overview: put aside and brought back with what was opened ----
  {
    const open = {}; let k = 0; const said2 = [];
    const JX = { L: J.L, P, log: () => {}, on: () => {}, say: (t) => said2.push(t), isSpeaking: () => false, s: {}, lastSayAt: () => 0, speechEndedAt: () => 0 };
    const html = '<h1>Evening briefing</h1><section data-overview data-say="All quiet."><div data-open="mail">Mail</div></section>'
      + '<section data-detail="mail" data-title="Mail" data-say="Five promotions."><p>x</p></section><section data-detail="money" data-title="Money" data-say="All cash."><p>y</p></section><section data-detail="football" data-title="Football" data-say="Nine tonight."><p>z</p></section>';
    require(path.join(root, 'app/features/screen/explore.js'))(JX, { G: require(path.join(root, 'app/features/screen/glance.js')), popupsOn: () => true, page: (id) => (id === 'b.html' ? { id, html } : null),
      open: (pg, size, o) => { const s = o && o.slot != null ? o.slot : k++; open[s] = pg.id; return s; }, close: (s) => { delete open[s]; }, isOpen: (s) => s in open });
    JX.explore.start('b.html'); JX.explore.open('mail', 'named');
    const snap = JX.explore.snapshot(); JX.explore.end('put aside');
    out.real = [snap.done, snap.left, JX.explore.active(), JX.explore.resume(snap), JX.explore.active(), said2[said2.length - 1], JX.explore.snapshot().seen];
  }

  // ---- 9 Dec 2026, three testers and six hundred phrases ----
  {
    const fresh = () => { for (const i of T.list()) call0(`do=drop&n=${i.id}`); said.length = 0; held.length = 0; };
    const add3 = () => { const real = Date.now; Date.now = () => real() - 11 * 60e3; call0('do=add&name=Evening%20briefing&say=' + encodeURIComponent(BRIEF)); call0('do=add&name=Flight%20prices&say=' + encodeURIComponent(FLATS)); call0('do=add&name=League%20rankings&say=' + encodeURIComponent(FLATS + ' More.')); Date.now = real; };      // (what he queues himself is offered ten minutes later: they have passed)
    const offer = () => { lastEnd = 'Done.'; lastSay = Date.now(); T.tick(); return said.length; };
    fresh(); overview = null; J.explore.active = () => !!overview; exploreSpoke = false;
    await sleep(3100);
    // a yes that answers a question of his own is not the queue's
    add3(); out.sOffer = offer();
    lastEnd = 'Shall I move the dentist to Friday?'; lastSay = Date.now();
    out.sOtherQ = [T.hear('Yes.'), T.hear('No.'), T.list().length];
    fresh(); add3(); offer(); J.pendingAsk = () => ({ text: 'Send it?' });
    out.sConsent = [T.hear('Yes.'), T.hear('Go ahead.'), T.list().length];
    J.pendingAsk = null;
    // words that only sound like a choice
    const never = ['Wait a second.', 'The first one was wrong.', 'On the other hand, play the last song.', 'Be brief.', 'Open the pricing page.', 'Tell me about pricing.', 'First open the music.', 'Okay, thanks.', 'Finish this first.'];
    out.sNever = never.map((p) => { fresh(); add3(); offer(); const r = T.hear(p); return r === true && logs.slice(-2).some((l) => /presenting/.test(l)) ? p : ''; }).filter(Boolean);
    // with no question open: another thing that shares a word with one of them is not it; the queue elsewhere is not this one
    fresh(); add3(); offer(); T.hear('Later.'); said.length = 0;
    out.sQuiet = ['Open league.', 'Read my mail.', "What's in the queue on the music app?", 'Do the briefing again.', 'Show me the weather.', 'What is the price of flights to Oslo?'].map((p) => T.hear(p));
    // ...and the natural ways of saying it are understood
    const take = (p, setup) => { fresh(); add3(); if (setup) setup(); const r = T.hear(p); return r === true ? '' : p; };
    out.sYes = ['Yeah, go on.', 'Sure, go ahead.', 'Uh, yes please.', "Let's hear it.", 'The flights one.', 'Number two.', 'Show me the flight prices.'].map((p) => take(p, offer)).filter(Boolean);
    out.sNo = ['Not right now.', 'Never mind.', 'In a few minutes.', 'Give me a minute.', 'None of them.', 'Not the first one.', 'No, flight prices.'].map((p) => { fresh(); add3(); offer(); const r = T.hear(p); return r === true && T.list().length === 3 ? '' : p; }).filter(Boolean);
    out.sList = ["What's waiting?", 'Anything waiting?', 'What have you got for me?', 'Show me the queue.', 'What’s in the queue?'].map((p) => take(p)).filter(Boolean);
    // one of several chosen: the next bare yes is not a yes to the one after
    fresh(); add3(); offer(); T.hear('The first one.'); out.sNext = [T.hear('Okay.'), T.list().length];
    // presented in full, as an answer they asked for
    const lateEv = []; J.on('harness', (ev) => { if (ev && ev._late) lateEv.push(ev); });
    fresh(); add3(); offer(); T.hear('The first one.');
    out.sWhole = lateEv.length === 1 && lateEv[0]._asked === true && !lateEv[0]._unasked && lateEv[0].text === BRIEF;
    // muted: it cannot be said, so it stays
    fresh(); add3(); offer(); J.isMuted = () => true; out.sMuted = [T.hear('The first one.'), T.list().length]; J.isMuted = () => false;
    // names that can be said after "the"
    fresh();
    for (const nm of ['Build the evening briefing page', 'API status check', 'Your server check', 'the flat search']) call0('do=add&name=' + encodeURIComponent(nm) + '&say=' + encodeURIComponent(FLATS));
    T.hear("What's in the queue?"); out.sNames = said[said.length - 1];
    // asked about once: the same page again takes over what was already answered
    fresh(); { const real = Date.now; Date.now = () => real() - 11 * 60e3; call0('do=add&name=Evening%20briefing&page=briefing.html'); Date.now = real; } offer(); T.hear('No, later.');
    call0('do=add&name=Evening%20briefing&page=briefing.html&say=' + encodeURIComponent(BRIEF));
    out.sOnce = T.list().map((i) => [i.offered, i.declined]);
    // what the app presented is told to the mind; then the queue is empty
    fresh(); J.emit('session:start'); add3(); offer(); T.hear('The first one.');
    const m1 = { text: 'what was the second point', prefix: [] }; J.emit('request:compose', m1);
    for (const i of T.list()) call0(`do=drop&n=${i.id}`);
    const m2 = { text: 'and now', prefix: [] }; J.emit('request:compose', m2);
    const m3 = { text: 'and now', prefix: [] }; J.emit('request:compose', m3);
    out.sNote = [/"Evening briefing" was presented by the app/.test(m1.prefix[0] || ''), m2.prefix.length === 0, m3.prefix.length];
    // two helpers that finish together: each report with its own page and name
    fresh(); J.emit('heard', 'x'); J.emit('harness', { k: 'end' });
    helpers = [{ id: 'k1', what: 'Evening daily briefing', state: 'done', lastAt: Date.now() - 200e3 }, { id: 'k2', what: 'Full flat search rerun', state: 'done', lastAt: Date.now() }];
    T.page('k1', 'briefing.html'); T.page('k2', 'flats.html');
    report(BRIEF); report(FLATS);
    out.sPair = T.list().map((i) => [i.name, i.pages.join(','), i.text === BRIEF ? 'brief' : 'flats']);
    // a request made while a helper's report is being written: its answer is an answer, not a report
    fresh(); J.emit('harness', { k: 'end' });
    J.emit('harness', { k: 'user' }); J.emit('request', { text: 'what is the weather tomorrow' });    J.emit('harness', { k: 'end' }); J.emit('harness', { k: 'user' });
    said.length = 0; J.emit('harness', { k: 'text', text: 'Tomorrow is dry and mild, twelve degrees by the afternoon with a light wind from the west and no rain expected before the evening hours at all, so no coat needed.', final: true, id: 'w1' }); J.emit('harness', { k: 'end' });
    out.sOwed = [T.list().length, logs.some((l) => /queue: kept/.test(l) && /Tomorrow is dry/.test(l))];
    fresh();
  }

  // ---- his own tool ----
  helpers = [{ id: 'h6', what: 'Flight comparison', state: 'done', lastAt: Date.now() }]; J.emit('harness', { k: 'end' }); report(FLATS);
  const call = (q) => { let body = ''; routes['/queue']({}, { writeHead: () => ({ end: (t) => { body = t; } }) }, new URL(`http://x/queue?${q}`)); return body; };
  out.ctl = [call('do=list').slice(0, 24), /Presenting "Flight comparison"/.test(call(`do=show&n=${T.list()[0].id}`)), call('do=drop&n=999')];

  // ---- whose page is it: the helper whose own steps name the file ----
  const dir = fs.mkdtempSync(path.join(require('os').tmpdir(), 'assistant-helpers-')), sub = path.join(dir, 'session', 'subagents');
  fs.mkdirSync(sub, { recursive: true });
  const line = (name, input) => JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { content: [{ type: 'tool_use', name, input }] } });
  fs.writeFileSync(path.join(sub, 'agent-a1.jsonl'), [line('Bash', { command: 'python matches.py' }), line('Write', { file_path: 'C:/x/display/briefing.html', content: '<h1>x</h1>' })].join('\n') + '\n');
  fs.writeFileSync(path.join(sub, 'agent-a1.meta.json'), JSON.stringify({ description: 'Evening daily briefing', requestShape: 'background' }));
  fs.writeFileSync(path.join(sub, 'agent-a2.jsonl'), line('Read', { file_path: 'C:/x/display/briefing.html' }) + '\n');
  fs.writeFileSync(path.join(sub, 'agent-a2.meta.json'), JSON.stringify({ description: 'A helper he waits for' }));
  const H = {}; const J2 = { L: J.L, P, settings: {}, s: {}, log: () => {}, on: (e, f) => { (H[e] = H[e] || []).push(f); }, emit: () => {}, harness: { transcript: () => path.join(dir, 'session.jsonl') } };
  require(path.join(root, 'app/core/mind/helpers.js'))(J2);
  J2.helpers.scan();
  out.wrote = [J2.helpers.wrote('briefing.html'), J2.helpers.wrote('riefing.html'), J2.helpers.around().map((h) => h.id)];
  // offered and left lying for more than an hour: no answer to "anything else?" any more, and still there when they ask what waits
  const lain = (mins, text) => {
    const at = Date.now() - mins * 60e3, on = {};
    fs.writeFileSync(P.data('queue.json'), JSON.stringify({ at, items: [{ id: 1, at, firstAt: at, offeredAt: at, offered: 1, declined: false, pages: [], text: 'The kite list is not in yet.', name: 'Kite list', helper: 'k1', asks: false }] }));
    require(path.join(root, 'app/core/mind/tray.js'))({ ...J, on: (e, f) => { (on[e] = on[e] || []).push(f); }, emit: () => {} });
    const r = { text, prefix: [] }; on['request:compose'].forEach((g) => g(r)); return /Kite list/.test(r.prefix.join(' '));
  };
  out.lain = [lain(10, 'anything else?'), lain(120, 'anything else?'), lain(120, "what's in the queue")];
  // a long result nobody has opened yet: told at once when they asked for it themselves, offered when they did not
  const own = (asked) => {
    const at = Date.now(), lines = [];
    fs.writeFileSync(P.data('queue.json'), JSON.stringify({ at, items: [{ id: 1, at, firstAt: at, offered: 0, declined: false, pages: [], text: 'The ferry firm wrote twice. ' + 'The second letter moves the summer sailing by one hour and changes nothing else. '.repeat(6), name: 'Ferry letters', helper: 'k1', asks: false }] }));
    const J3 = { ...J, askedFor: () => asked, say: (t) => { lines.push('offer: ' + t); return true; }, on: () => {}, emit: (e, ev) => { if (ev && ev.k === 'text') lines.push('told: ' + ev.text); } };
    require(path.join(root, 'app/core/mind/tray.js'))(J3); J3.tray.tick(); return lines.map((x) => x.slice(0, 32));
  };
  out.own = [own(true), own(false)];
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-queue-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120,
                       env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the queue's test ran", False, (r.stdout + r.stderr)[-400:])
        return
    if o.get("error"):
        check("the queue's test ran", False, o["error"][:400])
        return
    check("with nobody busy a helper's report is said at once, and the page that helper wrote comes up with it",
          o["free"][0] == 1 and o["free"][1] == ["server.html"] and o["free"][2] == 0, str(o["free"]))
    check("a result kept while they spoke is shown at the next pause when nothing on the screen gives way, and nothing is asked",
          o["freeSoon"][:2] == [0, 0] and o["freeShown"] == [["flights.html"], False, 0], str([o["freeSoon"], o["freeShown"]]))
    check("...but with a page of his up in a window of its own he is asked first", o["pageUp"][0] == [] and any("in place of this" in t for t in o["pageUp"][1]), str(o["pageUp"]))
    check("while they are busy the report is kept whole with its helper's pages, and nothing of it is said",
          o["kept"] == [0, [["Evening briefing", "matches.html,briefing.html", 0, True]]], str(o["kept"]))
    check("a sentence with no page is not queued: it waits for a pause as before", o["small"] == [1, True], str(o["small"]))
    check("the offer is not made over their words or on top of a question of his own",
          o["tooSoon"] == 0 and o["afterHisQuestion"] == 0, str([o["tooSoon"], o["afterHisQuestion"]]))
    check("then it is offered once, in one question",
          o["offer"] == [["The evening briefing is ready. Shall I show it in place of this, or later?"], 1] and o["once"] == 1, str([o["offer"], o["once"]]))
    check("a no keeps it, says how to get it, and it is not asked again",
          o["no"][0] is True and "Ask for it" in o["no"][1] and "queue" not in o["no"][1] and o["no"][2] == [["Evening briefing", True]] and o["notAgain"] == 0, str([o["no"], o["notAgain"]]))
    check("a report that lay for an hour is no answer to \"anything else?\", and is there when they ask what waits", o["lain"] == [True, False, True], str(o["lain"]))
    check("a long result they asked for is told, not announced; one that came by itself is offered", o["own"][0][:1] and o["own"][0][0].startswith("told: The ferry firm wrote") and o["own"][1][:1] and o["own"][1][0].startswith("offer:"), str(o["own"]))
    check("the mind is told once what they have not heard yet, and never in a request of the app's own", o["note"] == [1, True, 0, 0], str(o["note"]))
    check("an ordinary request, a question about it and a stray yes are not taken for the queue", o["other"] == [False, False, False], str(o["other"]))
    check("its name brings it up: the report as written and its page, with no model",
          o["byName"][0] is True and o["byName"][1] == ["matches.html", "briefing.html"] and o["byName"][2].startswith("Evening: nothing in the mail") and o["byName"][3] == 0, str(o["byName"]))
    check("during an overview it is offered as a choice, and \"carry on\" is left to the overview and keeps it queued",
          o["also"] == [["The flat search is ready. Shall I show it in place of this, or later?"], False, [["Flat search", True]]], str(o["also"]))
    check("\"what's in the queue\" with one waiting says which and asks; their yes presents it, and the overview they were in stays a word away",
          o["queueAsk"] == [True, "One thing is waiting: the flat search. Want it now?", 0] and o["queue"][0] is True and o["queue"][1] == ["flats.html"] and o["queue"][2] == 1 and o["queue"][3] == [["Evening briefing", True]], str(o["queue"]))
    check("\"back to the briefing\" puts it back without presenting it again",
          o["back"][0] is True and o["back"][1] == [["briefing.html", False]] and o["back"][2] == "Back to the evening briefing." and o["back"][3] == 0, str(o["back"]))
    check("two waiting are named in one line and chosen by a word",
          o["two"][0] is True and "flight comparison and the evening briefing" in o["two"][1] and o["two"][2] is True and o["two"][3] == ["briefing.html"] and o["two"][4] == ["Flight comparison"], str(o["two"]))
    check("one whose page was shown another way leaves the queue; told in an answer, it stays while its page is unseen", o["shown"] == 0 and o["told"] == [1, 1], str([o["shown"], o["told"]]))
    check("a report with no page leaves when the mind told all of it, not when one sentence of an answer resembles it", o["toldPlain"] == [1, 0], str(o["toldPlain"]))
    check("asked for an empty queue he says so, and \"what is ready\" with nothing waiting goes to the mind",
          o["empty"][0] is True and "Nothing's waiting" in o["empty"][1] and o["empty"][2] is False, str(o["empty"]))
    check("his own tool lists, presents and refuses a number that is not there",
          re.match(r"#\d+ Flight comparison", o["ctl"][0]) and o["ctl"][1] is True and "no such item" in o["ctl"][2], str(o["ctl"]))
    u = o["unheard"]
    check("one that answers what they speak of is the mind's to tell; dropped unheard, its words come back to be told",
          u[0] is True and len(u) > 1 and all("NOT heard it" in x for x in u[1:]) and any("eight percent" in x for x in u[1:]), str(u))
    check("the mind's own closing question that names an item is the offer: their yes is answered by the app",
          o["mindOffer"][0] is True and o["mindOffer"][1] == ["flights.html"] and o["mindOffer"][2] == 0, str(o["mindOffer"]))
    check("the mind can put something of its own there, and is told the word is the app's and the offer is the app's",
          o["mindAdd"] == [True, True, ["Renewal went up"]] and o["mindNote"] == [True, True, True], str([o["mindAdd"], o["mindNote"]]))
    check("\"queue the brief\" puts the overview aside as it stands, and a topic put aside inside it is not taken for that",
          o["notPark"] is False and o["park"][0] is True and o["park"][1] == "put aside" and o["park"][2].startswith("Set aside.") and o["park"][3] == [["Evening briefing", True, "Football|Needs your call"]], str([o["notPark"], o["park"]]))
    check("the mind knows what was done and what is left of it, and asking for it brings it back as it was",
          o["parkNote"] is True and o["unpark"] == [True, "mail,money", 0], str([o["parkNote"], o["unpark"]]))
    check("the real overview comes back with what was opened still opened, and says where they were",
          o["real"][0] == ["Mail"] and o["real"][1] == ["Money", "Football"] and o["real"][2] is False and o["real"][3] is True and o["real"][4] is True
          and o["real"][5].startswith("Back to the evening briefing. We've done mail.") and o["real"][6] == ["mail"], str(o["real"]))
    check("a page belongs to the background helper whose own steps name it; a helper he waits for is not one",
          o["wrote"] == ["a1", None, ["a1"]], str(o["wrote"]))
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    d, q = src("app", "features", "screen", "display.js"), src("app", "core", "mind", "requests.js")
    check("a page a background helper writes during another answer is kept for its own report, never shown as that answer's page",
          "written by a helper (kept for its own report)" in d and "J.tray.page(helper, show)" in d and "if (mainWrote.has(name)) return null;" in d and "if (!turn || mainRunning) return null;" in d, "")
    check("an overview nobody came to explain is queued while they are busy, not opened over what they are doing",
          "queued (they are busy; nobody came to explain it)" in d, "")
    check("the queue hears them before the overview and before the mind", 0 < q.find("J.tray.hear(text)") < q.find("J.explore.hear(text)"), "")
    check("his instructions say the queue is the app's to present", "queuectl.py show N" in src("starter", "brain", "instructions.md") and "'../../mind/tray'" in src("app", "core", "engine", "run", "main.js"), "")
    # 9 Dec 2026: what three testers found
    check("a yes or a no that answers a question of his own, or one that waits for their yes, is never taken by the queue",
          o["sOffer"] == 1 and o["sOtherQ"] == [False, False, 3] and o["sConsent"] == [False, False, 3], str([o["sOffer"], o["sOtherQ"], o["sConsent"]]))
    check("words that only sound like a choice present nothing (\"wait a second\", \"be brief\", \"the first one was wrong\")", o["sNever"] == [], str(o["sNever"]))
    check("with no question open, another thing that shares a word with a queued one is not taken for it", o["sQuiet"] == [False] * 6, str(o["sQuiet"]))
    check("the natural ways of saying yes, no and \"what's waiting\" are understood", o["sYes"] == [] and o["sNo"] == [] and o["sList"] == [], str([o["sYes"], o["sNo"], o["sList"]]))
    check("after one of several is chosen, a bare okay is not a yes to the next", o["sNext"] == [False, 2], str(o["sNext"]))
    check("a report they said yes to is said in full, as an answer they asked for", o["sWhole"] is True and "ev._asked ? 'explain it' : asked(written), ev._asked ? QUEUE_CHARS : settings.maxChars" in src("app", "core", "mind", "replies.js"), str(o["sWhole"]))
    check("muted, it cannot be said: it stays in the queue", o["sMuted"] == [False, 3], str(o["sMuted"]))
    check("names are said as things (\"the evening briefing\", \"the API status check\"), never \"the your\" or \"the build\"",
          "the evening briefing" in o["sNames"] and "the API status check" in o["sNames"] and "the server check" in o["sNames"] and "the the" not in o["sNames"], str(o["sNames"]))
    check("two helpers that finish together each keep their own report, name and page",
          sorted(o["sPair"]) == [["Evening briefing", "briefing.html", "brief"], ["Flat search", "flats.html", "flats"]], str(o["sPair"]))
    check("a page already answered \"later\" is not asked about again when its report arrives", o["sOnce"] == [[1, True]], str(o["sOnce"]))
    check("the mind is told what the app presented, and nothing of what was only dropped", o["sNote"] == [True, True, 0], str(o["sNote"]))
    check("the answer to a request made while a helper's report was being written is not put in the queue", o["sOwed"] == [0, False], str(o["sOwed"]))
