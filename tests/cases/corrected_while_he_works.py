"""They correct him while he works, or talk over him: what he had written before he read their words was still said, and then
the new answer; words said over a line of the wait stopped the work they were waiting for; and "that'll do, night" was answered with
the rest of what they had cut off. What is said now follows what the session has really read: the session echoes their words
as it reads them (claude-code/stream.js). The real session, replies, requests, place and queue; only the program behind
the session is made up, and the clock is the test's own."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1];
let now = Date.parse('2027-01-15T10:00:00Z'); const timers = new Map();
Date.now = () => now;
global.setTimeout = (f, ms) => { const id = { unref: () => id }; timers.set(id, { at: now + Math.max(0, ms || 0), f }); return id; };
global.setInterval = (f, ms) => { const id = { unref: () => id }; timers.set(id, { at: now + ms, f, every: ms }); return id; };
global.clearTimeout = global.clearInterval = (id) => { timers.delete(id); };
global.setImmediate = (f) => setTimeout(f, 0);
function go(ms) {
  const end = now + ms;
  for (;;) {
    let next = null, nid = null;
    for (const [id, t] of timers) if (t.at <= end && (!next || t.at < next.at)) { next = t; nid = id; }
    if (!next) break;
    now = Math.max(now, next.at);
    if (next.every) next.at += next.every; else timers.delete(nid);
    next.f();
  }
  now = end;
}
const P = require(path.join(root, 'app/core/engine/settings/paths.js')), ST = require(path.join(root, 'app/features/models/claude-code/stream.js'));
function world(o = {}) {
  const hs = {}, c = { said: [], logs: [], sent: [], stops: 0, lastSay: 0, speaking: false, n: 0, pages: [] };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: { maxChars: 1400 }, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t, opts) => { c.said.push(t); c.lastSay = now; J.emit('spoken', { text: t, interrupt: !!(opts && opts.interrupt), wait: !!(opts && opts.wait) }); return true; },
    isSpeaking: () => c.speaking, isMuted: () => false, lastSayAt: () => c.lastSay, speechEndedAt: () => 0, lastSpoken: () => c.said[c.said.length - 1] || '', lastSpokenEnd: () => c.said[c.said.length - 1] || '',
    walkthroughActive: () => false, isDisplayPath: () => false, send: () => {}, hush: () => { c.speaking = false; }, tellEar: () => {}, lastRequest: () => ({}), route: () => {}, readBody: () => {}, queueRequest: () => {}, runLocal: () => {},
    takeHeldAlone: () => [], holdPages: (x) => x, presentPage: () => true, showNow: (n, h) => c.pages.push(h), screenSeen: () => !!o.screen,
    sessionUp: () => true, sessionReady: () => true, recentSaid: () => [], brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, helpers: { scan: () => {}, list: () => [], active: () => [] } };
  // (the real voice's queue, with something made up that speaks)
  if (o.voice) {
    const other = { speaking: false, send: (m) => { if (m.t === 'say') c.said.push(m.text); if (m.t === 'hush') other.speaking = false; } };
    Object.assign(J, { socket: { voice: 'x', other }, clients: new Set(), onMessage: () => {}, hasMain: () => false, bootAt: now - 60e3, healer: { incident: () => {}, note: () => {}, resting: () => 0 } });
    require(path.join(root, 'app/features/voice/speech.js'))(J);
  }
  let child; const p = () => { child = new EventEmitter(); child.stdout = new EventEmitter(); child.stderr = new EventEmitter(); child.stdin = { writable: true, write: (s) => { const m = JSON.parse(s); if (m.type === 'user') c.sent.push(m); else c.stops++; }, end: () => {} }; child.pid = 0; return child; };
  const s = new ST.StreamSession({ exe: 'x', args: o.old ? [] : ST.STREAM_ARGS, env: {}, cwd: '.', log: () => {}, onEvent: (e) => J.emit('harness', e), onExit: () => {}, spawn: p });
  s.start(); J.harness = { interrupt: (stop) => s.interrupt(stop), handleError: () => false, errorLine: () => '' }; J.sendToHarness = (t) => s.send(t);
  for (const m of ['app/core/mind/replies.js', 'app/core/mind/requests.js', 'app/core/mind/place.js', 'app/core/mind/tray.js']) require(path.join(root, m))(J);
  J.L.isQuiet = () => false;
  const line = (m) => child.stdout.emit('data', JSON.stringify(m) + '\n'), ev = (e) => line({ type: 'stream_event', event: e });
  c.J = J;
  c.echo = (i = c.sent.length - 1) => { if (!o.old) line({ type: 'user', isReplay: true, uuid: c.sent[i].uuid, message: c.sent[i].message }); };
  // a block of text as it is written, whole; then the answer's end or the tool it was written before
  c.begin = () => ev({ type: 'message_start', message: { id: `m${++c.n}` } });
  c.more = (text) => { for (const w of text.split(/(?<= )/)) ev({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: w } }); };
  c.write = (text) => { c.begin(); ev({ type: 'content_block_start', index: 0, content_block: { type: 'text' } }); c.more(text); return `m${c.n}`; };
  c.close = (why = 'end_turn') => { ev({ type: 'content_block_stop', index: 0 }); ev({ type: 'message_delta', delta: { stop_reason: why } }); };
  c.answer = (text) => { c.write(text); c.close(); };
  c.tool = (name = 'WebSearch', input = { query: 'ferry times' }) => { line({ type: 'assistant', message: { id: `m${++c.n}`, content: [{ type: 'tool_use', id: `t${c.n}`, name, input }] } }); };
  c.end = (how) => line({ type: 'result', subtype: how || 'success' });
  c.ask = (t) => { J.submit(t); c.echo(); };
  c.over = (t) => { J.emit('addressed', { barge: true }); J.submit(t, { barge: true, trigger: 'barge' }); };
  c.last = () => (c.sent[c.sent.length - 1] || { message: {} }).message.content || '';
  c.has = (re) => c.said.some((x) => re.test(x));
  return c;
}
const out = {}, OLD = 'The ferry on Friday leaves at nine.', NEW = 'On Saturday it leaves at noon.', LOST = /had written before you read this .* did not hear/i;
const start = (o) => { const c = world(o); c.ask('when does the ferry leave on Friday'); go(1000); c.tool(); go(500); return c; };
// a correction: the answer to the old words is not said, the one to the new words is
{ const c = start(); c.J.submit('actually make it Saturday, sorry'); go(400); const sent = c.sent.length; c.answer(OLD); const before = c.has(/nine/); c.echo(); c.answer(NEW); c.end();
  out.fixed = [sent, before, c.has(/noon/), LOST.test(c.last()), /never ask whether it is one\); what you had written/.test(c.last()), c.last().endsWith('sorry]'), c.J.turn.dropped()]; }
// ...also when the turn ends before it was read: then theirs comes right after, he is at work all the while
{ const c = start(); c.J.submit('actually make it Saturday, sorry'); go(400); c.answer(OLD); c.end(); const at = [c.has(/nine/), c.J.s.turnOpen, c.J.s.thinking, c.J.turn.dropped()]; c.echo(); c.answer(NEW); const said = c.has(/noon/); c.end(); out.unread = [...at, said, c.J.s.turnOpen, c.J.turn.dropped()]; }
// ...corrected twice: the first being read lets nothing through
{ const c = start(); c.J.submit('actually make it Saturday, sorry'); go(400); c.J.submit('no, not Saturday, make it Sunday'); c.echo(); c.answer(NEW); const first = c.has(/noon/); go(400); c.echo(); c.answer('On Sunday there is none.'); c.end(); out.twice = [first, c.has(/there is none/)]; }
// a short no
{ const c = start(); c.J.submit("no don't"); c.answer(OLD); out.no = [c.has(/nine/), LOST.test(c.last())]; }
// an addition, a question: the answer that is ready is said, and nothing tells him it was not
{ const c = start(); c.J.submit('and tell me about the choir on Sunday'); go(2000); c.answer(OLD); c.echo(); c.answer('The choir sings at four.'); c.end(); out.more = [c.has(/nine/), c.has(/at four/), LOST.test(c.last())]; }
// a session that echoes nothing: the hold ends as its words are handed over, and no turn is kept open for them
{ const c = start({ old: true }); c.J.submit('actually make it Saturday, sorry'); go(400); c.answer(NEW); c.end(); out.old = [c.has(/noon/), c.J.s.turnOpen, c.sent.some((m) => m.uuid)]; }
// a report nobody asked for is not what they corrected
{ const c = world(); c.ask('is the lamp shop open'); c.answer('It is.'); c.end(); go(200e3); c.J.emit('harness', { k: 'user' }); out.report = [c.J.turn.overtaken(), c.J.turn.dropped()]; }
// the session dies with the correction unread
{ const c = start(); c.J.submit('actually make it Saturday, sorry'); go(400); const was = c.J.turn.dropped(); c.J.emit('session:lost'); out.lost = [was, c.J.turn.dropped()]; }
// over a line of the wait: the work goes on, and their words are read in it
{ const c = world(); c.ask('when does the ferry leave on Friday'); go(1200); c.tool(); go(3000); const wait = c.said.length; c.over('and how long does it take'); go(2500);
  out.overWait = [wait, c.stops, /^\[\S+ said this while you were still working/.test(c.last()), /NOT heard/.test(c.last()), c.J.turn.dropped()]; c.answer(OLD); out.overWait.push(c.has(/nine/)); }
// over the answer itself: it stops, and the rest of that sentence is not said when it comes back with the next request
{ const c = start(); go(500); c.write('The ferry on Friday leaves at nine. It takes an hour. Th'); c.speaking = true; c.J.emit('speech:piece', OLD); const n = c.said.length; c.over('and what does it cost'); go(800);
  c.close(); c.J.emit('harness', { k: 'text', text: 'The ferry on Friday leaves at nine. It takes an hour. There is a cafe.', final: true, id: 'm2:0' }); c.end('error_during_execution'); const old = c.said.slice(n); c.echo(); c.answer('It costs twelve euros.'); c.end();
  out.overAnswer = [n >= 2, c.stops, old, c.has(/cafe/), c.said[c.said.length - 1], /cut you off/.test(c.last())]; }
// what they say then is his to understand: one note, whether it ends the talk, drops the subject, or is still about it. Words that begin with a stop let no report of the queue's come back
const said = (t) => { const c = start(); go(500); c.write('The ferry on Friday leaves at nine. It takes an hour. There is a cafe on board. Th'); c.speaking = true; c.J.emit('speech:piece', OLD); let over = 0; c.J.tray.over = () => { over++; }; c.over(t); go(800); return [/Only if it is still about that.*keep the thread.*Ended, dropped or left.*it is over: not a word of it unless they ask/.test(c.last()), /NOT heard/.test(c.last()), c.last().endsWith(`said: ${t}]`), over]; };
out.closing = ["That'll do, thanks. Good night.", "I don't want to think about it.", 'Oh, let it be.', 'Anything but that, please.', 'What shall I cook?', 'Leave it on Monday then', 'Is that all?'].map(said);
out.stopped = ['Stop, how long is the crossing?', 'Never mind that. What shall I cook?'].map(said);
// what an answer before it has said is said again when it is asked for
{ const c = world(); c.ask('tell me about the kite in the window'); c.answer('The big red kite in the shop window costs forty euros today.'); c.end(); go(120e3); c.said.length = 0; c.ask('and that kite, what was the price'); c.answer('Right. The big red kite in the shop window costs forty euros today.'); c.end(); out.again = c.has(/forty euros/); }
// a reminder of the app's own that waited while they spoke the correction is no part of the answer it holds back
{ const c = start({ voice: true }); c.J.s.earState = 'transcribing'; c.J.say('Just a reminder: feed the cat.', { interrupt: false, forThem: true }); c.J.submit('actually make it Saturday, sorry'); c.J.s.earState = 'standby'; c.J.emit('ear:state', 'standby'); go(600);
  out.reminder = [c.J.turn.dropped(), c.has(/feed the cat/), c.J.turn.dropped({ part: true }), c.J.turn.dropped({ mind: true })]; }
// ...and one that waited through a long talk of theirs is said after it, once; a line of the app's that waited that long is not
{ const c = world({ voice: true }); c.J.s.earState = 'listening'; c.J.say('Just a reminder: feed the cat.', { interrupt: false, forThem: true }); c.J.say('The lamp shop has a sale.', { interrupt: false }); go(45e3); const n = c.said.length; c.J.s.earState = 'standby'; c.J.emit('ear:state', 'standby'); go(60e3);
  out.longTalk = [n, c.said.filter((x) => /feed the cat/.test(x)).length, c.has(/sale/)]; }
// "stop" with words of theirs still unread, an addition or a correction: those are not answered either; the next request is
out.stop = [['and tell me about the choir on Sunday', 'stop', 2000], ['and tell me about the choir on Sunday', 'never mind', 2000], ['actually make it Saturday, sorry', 'stop', 400]].map(([t, w, ms]) => {
  const c = start(); c.J.submit(t); go(ms); c.J.submit(w); go(300); const n = c.said.length; c.end('error_during_execution'); c.echo(1); c.tool('WebSearch', { query: 'x' }); go(5000); c.answer('The choir sings at four.'); c.end('error_during_execution'); go(500);
  const quiet = c.said.slice(n), open = c.J.s.turnOpen; c.J.submit('is the lamp shop open'); go(900); c.echo(); c.answer('It is open.'); c.end(); return [quiet, open, c.has(/It is open/)]; });
// ...but a cut-in ends the answer only: what they had added is still read
{ const c = start(); c.J.submit('and tell me about the choir on Sunday'); go(2000); c.write('The ferry on Friday leaves at nine. It takes an hour. Th'); c.speaking = true; c.J.emit('speech:piece', OLD); c.over('and the price of the lamp'); c.end('error_during_execution'); c.echo(1); go(900); c.echo(); c.answer('Forty euros, and the choir sings at four.'); c.end(); out.cutKeeps = [c.stops, c.has(/at four/)]; }
// over a line of the wait: a command for the app, an "enough", a noise. The answer they wait for still comes
const overLine = (f) => { const c = world(); c.ask('when does the ferry leave on Friday'); go(1000); c.tool('WebSearch', { query: 'ferry' }); go(400); const line = c.said.length; c.J.emit('addressed', { barge: true }); f(c); go(1000); c.answer(OLD); c.end(); return [line, c.has(/nine/)]; };
out.overLine = [(c) => c.J.emit('heard:local', 'turn the volume down'), (c) => c.J.submit('enough', { barge: true, trigger: 'barge' }), () => {}, (c) => { go(300); c.J.emit('barge:false'); }].map(overLine);
// a noise over the first sentence while the rest is written: all of the rest is said once it is known to be one
{ const c = start(); c.write('The ferry on Friday leaves at nine. It takes an hour. Th'); c.speaking = true; c.J.emit('speech:piece', OLD); go(400); c.J.emit('addressed', { barge: true }); go(300); c.more('ere is a cafe on board. Bring a coat.'); c.close(); c.end(); const held = c.has(/coat/); go(800); c.J.emit('barge:false'); go(100);
  out.noise = [held, c.has(/coat/), c.said.join(' ').split('cafe on board').length]; c.ask('is the lamp shop open'); out.noise.push(/Not a word of this reply/.test(c.last())); }
// what the note of a cut-in says of the last sentence: only of an answer that was written to its end, and not when he is asked to go on
const lastOne = (whole, t) => { const c = start(); go(500); c.write('Once there was a kite. It lived in a shop. Nobody bought it. Then a storm came by. ' + (whole ? '' : 'An')); if (whole) { c.close(); c.end(); } c.speaking = true; for (const s of ['Once there was a kite.', 'It lived in a shop.', 'Nobody bought it.', 'Then a storm came by.']) c.J.emit('speech:piece', s); c.over(t); go(900); return /only its last sentence/.test(c.last()); };
out.lastOne = [lastOne(true, 'what about the lamp'), lastOne(false, 'what about the lamp'), lastOne(true, 'okay, go on')];
// long work after something was said: he does not fall silent for a minute
const gaps = (c, from, ms) => { const at = [from]; const say = c.J.say; c.J.say = (t, o) => { at.push(now); return say(t, o); }; go(ms); at.push(now); return Math.max(...at.slice(1).map((x, i) => x - at[i])) <= 45e3; };
{ const c = start(); c.J.submit('and tell me about the choir on Sunday'); go(2000); c.answer(OLD); c.end(); c.echo(); c.tool(); out.gaps = [gaps(c, now, 60e3)]; }
{ const c = start(); c.write('Friday has two ferries, one moment on the prices.'); c.close('tool_use'); c.tool(); out.gaps.push(gaps(c, now, 90e3)); }
{ const c = start(); go(5000); c.J.sendRequest('[A quick question was answered beside it]', { noWait: true }); c.J.say('It is ten past ten.'); c.J.emit('reply', { text: 'It is ten past ten.', final: true, aside: true }); out.gaps.push(gaps(c, now, 90e3)); }
{ const c = start(); c.answer(OLD); const n = c.said.length; go(90e3); out.gaps.push(c.said.length === n); }
// a helper's report turn begins by itself, and they ask in the same second: the report is not their answer
{ const c = start(); c.answer('I will.'); c.end(); go(200e3); c.begin(); go(300); c.J.emit('heard'); c.J.submit('when is the choir on Sunday'); go(600); c.answer('The lamps are found: three shops have them.'); c.end(); c.echo(); c.answer('The choir sings at four.'); c.end(); const at = c.said.length; go(120e3); out.begins = [/at four/.test(c.said[at - 1]), c.said.slice(0, at).some((x) => /lamps/.test(x)), c.said.slice(at).some((x) => /lamps/.test(x))]; }
// words added and read in the open turn are answered by it: nothing is owed after it
{ const c = start(); c.J.submit('and tell me about the choir on Sunday'); go(2000); c.echo(); c.answer('Friday at nine, the choir at four.'); c.end(); out.owes = c.J.turn.owes(); }
// words that add are no correction, whatever stands in them
const holds = (t) => { const c = start(); c.J.submit(t); go(2000); return c.J.turn.dropped(); };
out.adds = ["and don't forget to add milk to the list", 'and when do I have to leave the house', 'also tell me if there is no train', "oh and I can't wait for Friday", 'and make that call to the kiln shop too'].map(holds);
out.fixes = ['actually make it Saturday, sorry', 'no, not Saturday, make it Sunday', 'make it Sunday', 'and sorry, I meant Saturday'].map(holds);
// a correction in the second in which the request is still being put together: it is sent after it
{ const c = world(); c.J.on('request:compose', (r) => { if (/^when does/.test(r.text)) r.wait.push(new Promise(() => {})); }); c.J.submit('when does the ferry leave on Friday'); go(300); c.J.submit('actually make it Saturday, sorry'); go(700); out.order = [c.sent.length]; }
// he is told how far they had heard him when they corrected him
{ const c = start(); c.write('Friday has a ferry at nine, checking the way back.'); c.close('tool_use'); c.tool(); go(3000); c.J.submit('actually make it Saturday, sorry'); go(400); out.upTo = /did not hear beyond "Friday has a ferry at nine, checking the way back\."/.test(c.last()); }
// "the long version", and something added while he works on it: still the long version
const LONG = 'The ferry on Friday leaves at nine from the old harbour. ' + 'It calls at the small island first, where the choir gets on with all its lamps and kites. '.repeat(4) + 'It is back at six.';
{ const c = world(); c.ask('tell me about the ferry, the long version'); go(1000); c.tool(); go(500); c.J.submit('and put the prices in'); go(2000); c.echo(); c.answer(LONG); c.end(); out.long = c.has(/back at six/); }
// an answer that begins with what he will do is no line of the wait said twice
{ const c = world(); c.ask('will you keep an eye on the price of the lamp'); go(1000); c.tool('WebSearch', { query: 'lamp' }); go(1500); c.answer("I'll look at it every morning. You hear from me when it drops."); c.end(); out.will = c.has(/every morning/); }
// "wait": is he silent but at work, or on his way to it, it holds the work, and "go on" takes it up; over the answer it is for the voice
const HELD = /On hold since they said wait: "when does the ferry leave on Friday"/;
const held = (say, ms = 3000, early) => { const c = world(); c.ask('when does the ferry leave on Friday'); if (!early) { go(1000); c.tool(); } go(ms); say(c); const stops = c.stops; c.answer(OLD); c.end('error_during_execution'); go(60e3); const quiet = !c.has(/nine/), n = c.said.length; go(120e3); const still = c.said.length === n;
  c.J.submit('okay, go on'); go(900); const told = HELD.test(c.last()) && /okay, go on$/.test(c.last()); c.echo(); c.answer(OLD); c.end(); c.J.submit('thank you, and how long does it take'); go(900); return [stops, quiet, still, told, c.has(/nine/), /On hold/.test(c.last())]; };
out.hold = [held((c) => c.J.submit('wait')), held((c) => c.over('Hold on.')), held((c) => c.J.holdOn('Wait.')), held((c) => c.J.submit('wait'), 100, true)];
// ...in whatever words it is said
out.waits = ['Wait wait.', 'Hmm, wait a sec.', 'Wait, hold on.', 'No no, hang on a minute.', 'Um, just a moment please.', 'Give me a second.', 'Hold on, no, wait.'].map((t) => JSON.stringify(held((c) => c.J.submit(t))));
const after = (t) => { const c = start(); go(3000); c.J.submit(t); go(4000); return [c.stops, /On hold since/.test(c.last()), c.last().endsWith(t) || c.last().endsWith(t + ']') || c.last()]; };
// with more behind it it holds too, and his mind, which has what is on hold and their words, goes on with it, changes it or lets it go
out.waitsAndSays = ["Wait, don't do that yet.", 'wait, make it Saturday', 'Hold on, not the ferry.', 'Hang on, I meant the train.', 'Wait, Sam has to see the price first.', 'Hang on, the kites cost more than that.', 'Hold on, the lamp goes to Robin.', 'Wait, also find me a train.', 'Never mind, carry on with the kites.', 'Stop, the choir is off.'].map(after);
// ...and what he answers to that is said, whatever he looks up for it: the app does not take it by itself that they were called away
out.waitsHeard = ['Wait, Sam has to see the price first.', 'Hang on, the kites cost more than that.', 'Never mind, carry on with the kites.', 'Hold on, the number ends in nine.'].map((t) => { const c = start(); go(3000); c.J.submit(t); go(900); c.echo(); c.tool(); go(3000); c.answer('The evening one is cheaper. Shall I take that?'); c.end(); return c.has(/evening one/); });
// called away from the work, as his mind marks it: he goes on with it, a word back is said and nothing else, and what it comes to is kept for their next words, also
// when they say "hold on" to the caller. (What they ordered as they left is answered: nothing of his was at work)
const away = (t, o = {}) => { const c = start(); go(3000); const n = c.said.length; c.J.submit(t, { trigger: 'followup' }); go(300); c.answer(OLD); c.end('error_during_execution'); go(3700); const before = c.said.length - n; c.echo(); c.write('[away] Go, I have it.'); c.close('tool_use'); const word = c.said.slice(n).join(' ');
  c.tool(); go(50e3); const m = c.said.length; c.answer('There are two ferries, and the later one has a cafe.'); c.end(); go(20 * 60e3); const quiet = c.said.length === m; if (o.again) { c.J.submit(o.again, { trigger: 'followup' }); go(5000); }
  c.J.submit('so, what did you find', { trigger: 'followup' }); go(900); const told = /nor is what you wrote under it on the screen: they were called away: "There are two ferries/.test(c.last()); c.echo(); c.answer('Two ferries, and the later one has a cafe.'); c.end(); return [c.stops, before, word, quiet, told, c.said[c.said.length - 1]]; };
out.away = ["Wait, someone's at the door.", 'Hang on a sec, I need to find the letter.', 'Hold on. My tea is boiling over.', "Hang on, the phone's ringing.", "Hold on, Robin's here.", "Someone's at the door, hang on.", 'Just getting the door, one sec.', 'Hang on I need to get the door.', 'Uh, wait, my tea is boiling over.', 'One moment, Clara wants something.'].map((t) => JSON.stringify(away(t))).concat(['hold on', 'one second', 'enough'].map((again) => JSON.stringify(away('Hang on, the door.', { again }))));
out.leaves = ['[away] On it.', '[away, no screen] On it.'].map((w) => { const c = world(); c.ask('Text Sam that I am late, Clara is at the door'); go(500); c.write(w); c.close('tool_use'); c.tool(); go(2000); c.answer('Which Sam, the one from the choir?'); c.end(); return [c.said.join(' '), c.J.toldToWait()]; });
out.forget = ['Forget that.', 'Forget it.', 'Never mind that.'].map((t) => { const c = world(); c.ask('my shed is by the harbour'); c.answer('Noted.'); c.end(); go(20e3); c.J.submit(t); go(900); return c.last().endsWith(t); });
out.waitsOdd = ['Whoa, wait.', 'Oi, hold on.', 'Could you wait a second?', 'Hold off a minute.'].map((t) => JSON.stringify(held((c) => c.J.submit(t))));
out.noWait = ['wait for the kettle', 'wait, what about Sam?', 'hold the line for Sam', 'wait until Clara answers', 'Hang on, I found it, carry on.'].map(after);
{ const c = start(); go(3000); c.J.submit('and tell me about the choir'); go(300); c.J.submit('wait'); go(300); c.J.submit('make it Saturday'); go(900); out.holdChange = [HELD.test(c.last()), /and tell me about the choir/.test(c.last()), /make it Saturday$/.test(c.last())]; }
{ const c = start(); go(500); c.write('The ferry on Friday leaves at nine. It takes an hour. Th'); c.speaking = true; c.J.emit('speech:piece', OLD); c.over('wait'); go(500); c.more('ere is a cafe on board.'); c.close(); c.end(); c.J.submit('go on'); go(900); out.holdVoice = [c.stops, c.has(/cafe/), /On hold/.test(c.last())]; }
{ const c = start(); go(1000); c.J.submit('enough'); go(500); c.answer(OLD); c.end(); out.enough = [c.stops, c.has(/nine/)]; }
// a stop, and then something new, over a line of the wait: the old answer is not said, and he is not left waiting for it
out.stopNew = ['Stop, never mind that. How long is the crossing?', 'Never mind that. How long is the crossing?', 'No, stop. How long is the crossing?'].map((t) => { const c = start(); go(3000); c.over(t); go(300); c.answer(OLD); c.end('error_during_execution'); go(900); const s = c.last(); c.echo(); c.answer('An hour.'); c.end(); return [c.stops, c.has(/nine/), s.endsWith(t), c.has(/An hour/)]; });
out.turns = ['No, the other ferry, when does that one leave?', 'Wait, was that Friday or Saturday?', 'Forget the ferry, is there a train?'].map(holds);
out.plain = ['one of them is vegetarian', 'and one of them is vegetarian, does that matter?', 'how long does it take?'].map(holds);
// "stop" in the moment before their new words are handed over ends those too
{ const c = start(); go(500); c.write('The ferry on Friday leaves at nine. It takes an hour. Th'); c.speaking = true; c.J.emit('speech:piece', OLD); c.over('and what does it cost'); go(300); const n = c.sent.length; c.J.submit('stop'); go(3000); out.soon = [c.sent.length - n]; }
// what "wait" held is in the list of what waits until his mind has it, with the change
{ const c = start(); c.J.submit('wait'); c.end('error_during_execution'); go(4000); const a = !!c.J.holding(); c.J.submit('make it Saturday'); go(900); out.listed = [a, /On hold/.test(c.last()), c.J.holding()]; }
// what they stopped does not come back with a noise over a later line of the wait
out.stale = ['stop', 'wait', 'enough'].map((w) => { const c = start(); go(500); c.write('The ferry on Friday leaves at nine. It takes an hour. Th'); c.speaking = true; c.J.emit('speech:piece', OLD); c.over(w); c.end('error_during_execution'); go(120e3); c.ask('is the lamp shop open'); go(1000); c.tool('WebSearch', { query: 'lamp' }); go(1500); const n = c.said.length; c.J.emit('addressed', { barge: true }); go(24e3); c.J.emit('barge:false'); go(100); return c.said.slice(n).some((x) => /ferry|hour/.test(x)); });
// whose turn it is, from what the session says: they speak while a helper's report is being written, it is read in that turn and answered in it
{ const c = world(); c.ask('look at the lamps'); c.answer('I will.'); c.end(); go(200e3); c.begin(); go(300); c.J.emit('heard'); c.J.submit('when is the choir on Sunday'); go(900); c.echo(); c.answer('The choir sings at four.'); c.end();
  const at = [c.has(/at four/), c.J.turn.owes(), c.J.s.turnOpen]; go(17e3); c.J.emit('heard'); c.J.submit('and where is it'); go(2500); at.push(/while you were still working/.test(c.last())); c.echo(); c.answer('At the old church.'); c.end(); go(300e3);
  let got = 0; const attach = c.J.tray.attach; c.J.tray.attach = (t) => { got++; return attach(t); }; c.begin(); c.answer('The lamps are found.'); c.end(); out.whose = [...at, c.J.turn.owes(), got]; }
{ const c = start(); c.J.submit('and tell me about the choir'); go(2000); c.J.submit('stop'); c.end('error_during_execution'); const owes = [c.J.turn.owes()]; for (let i = 0; i < 2; i++) { go(130e3); c.ask('is it open'); c.answer('It is.'); c.end(); owes.push(c.J.turn.owes()); } out.owedAfterStop = owes; }
// a helper's report that begins right after a stop is no part of what they stopped
{ const c = start(); c.J.submit('stop'); c.end('error_during_execution'); go(1500); c.begin(); c.answer('The lamps are found: three shops have them.'); c.end(); go(120e3); out.afterStop = c.has(/lamps are found/) || c.J.tray.list().length > 0; }
// their new words come first in the note of a cut-in, and he hears it when they called him by name
{ const c = start(); go(500); c.write('The ferry on Friday leaves at nine. It takes an hour. Th'); c.speaking = true; c.J.emit('speech:piece', OLD); c.over('is the cafe open'); go(800); const n = c.last(); out.note = [/Answer what they say now first, always.*keep the thread/.test(n), n.endsWith('They said: is the cafe open]'), n.length]; }
{ const c = world(); c.J.submit('tea or coffee', { trigger: 'wake' }); go(100); const a = c.last(); c.echo(); c.answer('Tea.'); c.end(); go(20e3); c.J.submit('and with milk', { trigger: 'open' }); go(100); out.byName = [a, c.last()]; }
// "wait" and then "stop": what is on hold ends, a helper long at work for them does not
out.spares = [['stop', 4000], ['never mind', 25000]].map(([w, ms]) => { const c = start(); let all = 0; c.J.helpers.active = () => [{ id: 'h1', what: 'Backup of the kites', started: now - 20 * 60e3, state: 'working' }]; go(2000); c.J.submit('wait'); c.end('error_during_execution'); go(ms); const n = c.sent.length; c.J.submit(w); go(4000); const r = [c.has(/Still running: the backup of the kites/), c.sent.length - n]; c.J.submit('is the lamp shop open'); go(900); return [...r, /On hold/.test(c.last())]; });
// the session is not ready yet: what they stop or hold is not sent when it is
const early = (w) => { const c = world(); let ready = false, q = null; const send = c.J.sendToHarness; c.J.sessionReady = () => ready; c.J.sendToHarness = (t) => { if (!ready) { q = t; return false; } return send(t); }; c.J.queueRequest = (t) => { q = t; }; c.J.queuedRequest = () => q;
  c.J.submit('put the ferry in my calendar'); go(2000); if (w) c.J.submit(w); go(500); if (w === 'wait') c.J.submit('go on'); go(500); ready = true; c.J.emit('session:ready'); const t = q; q = null; if (t) c.J.sendToHarness(t); go(500); return c.sent.map((m) => m.message.content); };
out.early = ['', 'stop', 'wait'].map(early);
// asked again of a new session: the answer is the answer to them, not something that came by itself
{ const c = start(); c.answer('Switching the ferry list on.'); let q = null; c.J.queueRequest = (t) => { q = t; }; c.end(); c.J.emit('heard'); c.J.retryLastRequest(); c.J.emit('session:lost'); go(5000); c.J.emit('session:ready'); go(300); c.J.sendToHarness(q); c.echo(); go(1000); c.answer(OLD); c.end(); out.retry = [q, c.has(/nine/), c.J.turn.owes()]; }
// "wait" while he does what the app gave him, or is still looking for what is new: nothing of it is said
{ const c = world(); c.J.sendRequest('[What you set going has come back, and they are free to hear it: ferry times.]'); c.echo(); go(1000); c.tool(); go(2500); c.J.submit('wait'); go(500); c.answer(OLD); c.end('error_during_execution'); go(5000); out.given = [c.stops, c.has(/nine/)]; }
{ const c = world(); let halts = 0; c.J.on('cancelled', () => halts++); c.J.catchUpTakes = (t) => /new/.test(t); c.J.catchUpLooking = () => "what's new?"; c.J.submit("what's new?"); go(2000); c.J.submit('wait'); out.given.push(halts); }
// ...also one his mind began, minutes ago: no turn is open, and it is held with their question
{ const c = world(); c.ask('has Robin written'); c.answer('-'); c.end(); go(70e3); c.J.catchUpLooking = () => 'has Robin written'; c.J.submit('wait'); go(5000); c.J.submit('okay, go on'); go(900); out.look = [/On hold since they said wait: "has Robin written"/.test(c.last())]; }
// "what's new?" in the middle of other work: what they correct next is not held back behind it
out.look.push(...["no don't", 'no, make it Saturday, not Friday'].map((t) => { const c = start(); c.J.catchUpTakes = (x) => /new/.test(x); c.J.submit("what's new?"); go(1500); const n = c.sent.length; c.J.submit(t); go(900); return c.sent.length - n === 1 && c.last().includes('when does the ferry leave on Friday'); }));
// a report held back with a "wait" and told after "go on" is told, also when its last sentence is all the last event has
{ const c = world({ screen: true }); c.ask('look for a good stand'); c.answer('On it.'); c.end(); go(200e3); const R = 'The green stand is the one to get: thirty euros, heavy base, and it does not sink. The cheap one at twelve euros wobbles.';
  c.J.tray.result({ name: 'Kite stands', worker: 3, text: R, self: true }); go(5000); c.echo(); c.J.submit('wait'); c.end('error_during_execution'); go(8000); const back = c.J.tray.list().length; c.J.submit('okay, go on'); go(900); c.echo(); const note = /Waiting for them/.test(c.last()); c.answer('Get the green one. The rest wobbles.'); c.end(); go(300e3); out.heldBack = [back, note, c.J.tray.list().length, c.said.filter((x) => /green one/.test(x)).length];
  // ...and with another question in between, told whole in an answer: gone too
  const d = world({ screen: true }); d.ask('look for a good stand'); d.answer('On it.'); d.end(); go(200e3); d.J.tray.result({ name: 'Kite stands', worker: 3, text: R, self: true }); go(5000); d.echo(); d.J.submit('wait'); d.end('error_during_execution'); go(8000); d.ask('is the lamp shop open'); go(900); d.answer('It is.'); d.end(); go(5000); out.heldBack.push(d.J.tray.list().length); d.ask('which stand was it'); d.answer(R); d.end(); out.heldBack.push(d.J.tray.list().length);
  // ...in other words than "go on", or "go on" only after another question: gone when he has told it, and there while he has not
  out.heldBack.push(...[['okay, tell me'], ['is the lamp shop open', 'okay, go on'], ['is the lamp shop open']].map((l) => { const e = world({ screen: true }); e.ask('look for a good stand'); e.answer('On it.'); e.end(); go(200e3); e.J.tray.result({ name: 'Kite stands', worker: 3, text: R, self: true }); go(5000); e.echo(); e.J.submit('wait'); e.end('error_during_execution'); go(8000);
    for (const q of l) { e.ask(q); go(900); e.echo(); e.answer(/lamp/.test(q) ? 'It is, until six.' : 'Get the green one, thirty euros. The rest wobbles.'); e.end(); go(20e3); } return e.J.tray.list().length; })); }
// another answer stopped leaves what is on hold; "stop everything" does not
out.keeps = ['stop talking', 'stop', 'never mind', 'stop everything'].map((w) => { const c = start(); go(3000); c.J.submit('wait'); c.end('error_during_execution'); go(8000); c.ask('who is Clara bringing to the choir'); go(900); c.write('Robin, as far as I know. She said so on Monday. Th'); go(300); c.J.submit(w); c.end('error_during_execution'); go(70e3); c.J.submit('okay, go on'); go(900); return /on hold since they said wait, "when does the ferry/.test(c.last()); });
// called by name with a short no
{ const c = start(); go(3000); c.J.submit("no don't", { trigger: 'wake' }); go(900); out.namedNo = c.last().startsWith('[Called by name.]'); }
// "one moment" to his own question, also over the middle of it: it is left open, and a bare word long after is no yes to it
{ const fs = require('fs'), F = P.data('ask-pending.json'), c = start(); require(path.join(root, 'app/core/engine/guard/asks.js'))(c.J); go(3000); fs.writeFileSync(F, JSON.stringify({ text: 'Shall I send the mail to Robin?', at: now / 1000, h: 'x', source: 'guard', acts: [{ kind: 'send', target: 'Robin' }], until: now / 1000 + 900 })); c.end(); go(3000);
  const hear = (t) => c.J.asking.hear(t, { trigger: 'open', vouched: true, enrolled: true, score: 0.9, bar: 0.5 }), n = c.said.filter((x) => /Shall I send/.test(x)).length; hear('one moment'); c.over('one moment'); go(120e3); out.askWait = [n, !!c.J.pendingAsk(), hear('okay'), hear('yes, send it')]; try { fs.unlinkSync(F); } catch {} }
// cut off before a word was heard: one place says whether that answer still comes, and no second one asks for it all the same
{ const c = start(); go(500); c.write('The ferry on Friday leaves at nine. It takes an hour. Th'); c.speaking = true; c.over('and put milk on the list'); go(900); out.owedOnce = [/never reached/.test(c.last()), /or add something to do/.test(c.last()), !/did not hear of your answer/.test(c.last()), /still gets done/.test(c.last())]; }
// "wait" over an answer with a tool at work behind it: the mind is told what they did not hear
{ const c = world(); c.ask('when does the ferry leave on Friday'); go(1000); c.write('The ferry on Friday leaves at nine. It takes an hour. There is a cafe on board. '); c.close('tool_use'); c.tool('Write', { file_path: 'x' }); c.speaking = true; c.J.emit('speech:piece', OLD); c.J.emit('speech:piece', 'It takes an hour.'); go(500); c.over('wait'); go(3000); c.end('error_during_execution'); go(9000); c.J.submit('go on'); go(900);
  out.unheard = [c.stops, HELD.test(c.last()), /They had heard 1 of the 3 sentences you were saying; NOT heard: "It takes an hour\. There is a cafe on board\."/.test(c.last())]; }
// "wait", something else, "go on": it is still what is on hold, and not the music; a story they cut off since is nearer
{ const c = start(); go(3000); c.J.submit('wait'); c.end('error_during_execution'); go(8000); let ran = 0; c.J.runLocal = () => { ran++; }; c.J.submit('who is Clara bringing to the choir'); go(900); const first = HELD.test(c.last()); c.echo(); c.answer('Robin, as far as I know.'); c.end(); go(70e3); const n = c.sent.length; c.J.submit('continue'); go(900);
  out.later = [first, ran, c.sent.length - n, /on hold since they said wait, "when does the ferry leave on Friday"/.test(c.last())]; c.echo(); c.answer(OLD); c.end(); go(70e3); c.J.submit('continue'); go(900); out.later.push(ran); }
{ const c = start(); go(3000); c.J.submit('wait'); c.end('error_during_execution'); go(8000); c.ask('tell me the story of the kite'); go(900); c.echo(); c.write('Once there was a kite. It lived in a shop. Nobody bought it. Th'); c.speaking = true; for (const s of ['Once there was a kite.', 'It lived in a shop.']) c.J.emit('speech:piece', s); c.over('go on'); go(900); out.nearer = [/cut you off while you were saying: "Once there was a kite/.test(c.last()), /on hold/i.test(c.last())]; }
// held twice, for two things: both are on hold
{ const c = start(); go(3000); c.J.submit('wait'); c.end('error_during_execution'); go(8000); c.ask('who is Clara bringing to the choir'); go(1000); c.tool(); go(3000); c.J.submit('hold on'); c.end('error_during_execution'); go(5000); c.J.submit('okay, go on'); go(900); out.both = [HELD.test(c.last()), /on Friday" and "who is Clara bringing to the choir"/.test(c.last())]; }
out.polite = ['No worries, and what does it cost?', 'No rush, and does it take bikes?', 'Okay no problem, how long does it take?', 'Not bad, and what does it cost?', 'Stop at the shop on the way, will you?'].map(holds);
// words of a talk he leads that may be for somebody else: no line of the wait before he does something for them
{ const quiet = (o) => { const c = world(); c.J.submit('My cousin says the lamp is nothing.', { trigger: 'open', noConsent: true, voice: 0.7, ...o }); c.echo(); go(9000); const n = c.said.length; c.tool('WebSearch', { query: 'lamp' }); go(3000); return [n > 0, c.said.length > 0]; }; out.led = [quiet({ led: true }), quiet({})]; }
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    env = {**os.environ, "PYTHONUTF8": "1", "NOTSKYNET_HOME": tempfile.mkdtemp(prefix="assistant-corrected-")}
    js = os.path.join(env["NOTSKYNET_HOME"], "case.js")       # (too long for a command line)
    with open(js, "w", encoding="utf-8") as f:
        f.write(JS.replace("process.argv[1]", "process.argv[2]"))
    r = subprocess.run(["node", js, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", errors="replace", timeout=360, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the corrections ran", False, (r.stderr or r.stdout)[-900:]); return
    check("a correction goes to him at once; what he had written before reading it is not said, the new answer is, and he is told which was not heard",
          o["fixed"] == [2, False, True, True, True, True, False], str(o["fixed"]))
    check("...also when his turn ends before he read it: he is still at work on it, and their answer comes", o["unread"] == [False, True, True, True, True, False, False], str(o["unread"]))
    check("...and corrected twice, only what was written after the second is said", o["twice"] == [False, True], str(o["twice"]))
    check("a short no holds back what was written before it too, and he is told so", o["no"] == [False, True], str(o["no"]))
    check("an addition holds back nothing: both answers are said", o["more"] == [True, True, False], str(o["more"]))
    check("a session that does not say what it reads: the answer is said, and no turn is waited for", o["old"] == [True, False, False], str(o["old"]))
    check("a report nobody asked for is not held back by it", o["report"] == [False, False], str(o["report"]))
    check("a lost session ends the hold", o["lost"] == [True, False], str(o["lost"]))
    check("words said over \"on it\" stop nothing: they go to him as said while he works, and the answer is still said",
          o["overWait"][0] >= 1 and o["overWait"][1:] == [0, True, False, False, True], str(o["overWait"]))
    check("over the answer itself it stops, and the rest of the sentence they cut is not said later", o["overAnswer"] == [True, 1, [], False, "It costs twelve euros.", True], str(o["overAnswer"]))
    check("cut off, his mind has one note whatever they say: theirs first, the old answer only if they are still about it", o["closing"] == [[True, True, True, 0]] * 7, str(o["closing"]))
    check("...and a stop in front of something new offers no way back", o["stopped"] == [[True, True, True, 1]] * 2, str(o["stopped"]))
    check("a reminder that waited while they corrected him is said: only the reply is held back", o["reminder"] == [True, True, True, True], str(o["reminder"]))
    check("a reminder that waited while they talked for long is said afterwards, once", o["longTalk"] == [0, 1, False], str(o["longTalk"]))
    check("\"stop\" also ends what they had added and he has not read yet, and the next request is answered", o["stop"] == [[[], False, True]] * 3, str(o["stop"]))
    check("...a cut-in does not", o["cutKeeps"] == [1, True], str(o["cutKeeps"]))
    held = [1, True, True, True, True, False]
    check("\"wait\" while he works in silence, over a line of the wait, from the ears or before the request is on its way holds the work; \"go on\" takes it up, once", o["hold"] == [held] * 4, str(o["hold"]))
    check("...in any words that only ask him to wait", o["waits"] == [json.dumps(held, separators=(",", ":"))] * 7, str(o["waits"]))
    check("...and with more behind it, or behind a stop: it is held, and he reads what they said with what is on hold", o["waitsAndSays"] == [[1, True, True]] * 10, str(o["waitsAndSays"]))
    check("...and his answer to that is said", o["waitsHeard"] == [True] * 4, str(o["waitsHeard"]))
    check("what they ordered as they left is answered, and nothing else comes up", o["leaves"] == [["On it. Which Sam, the one from the choir?", True]] * 2, str(o["leaves"]))
    check("\"forget that\" with nothing at work is for his mind", o["forget"] == [True] * 3, str(o["forget"]))
    gone = json.dumps([1, 0, "Go, I have it.", True, True, "Two ferries, and the later one has a cafe."], separators=(",", ":"))
    check("called away from the work: he goes on with it, only the word back is said, and what it came to is told when they speak again, whatever they said to the caller", o["away"] == [gone] * 13, str(o["away"]))
    check("...however they begin it", o["waitsOdd"] == [json.dumps(held, separators=(",", ":"))] * 4, str(o["waitsOdd"]))
    check("...a wait for something, a question, or a \"carry on\" holds nothing and reaches him", o["noWait"] == [[0, False, True]] * 5, str(o["noWait"]))
    check("...with a change instead, he is told what is on hold, all of it", o["holdChange"] == [True, True, True], str(o["holdChange"]))
    check("...over the answer it is for the voice: the work is left alone", o["holdVoice"] == [0, False, False], str(o["holdVoice"]))
    check("...and \"enough\" holds no work", o["enough"] == [0, True], str(o["enough"]))
    check("a stop with a new question behind it, over a line of the wait: the old answer is not said, the new one is", o["stopNew"] == [[1, False, True, True]] * 3, str(o["stopNew"]))
    check("words that begin with a no or a wait hold back what was written, also as a question; what adds or asks holds back nothing", o["turns"] == [True] * 3 and o["plain"] == [False] * 3, str([o["turns"], o["plain"]]))
    check("\"stop\" right after new words ends those too", o["soon"] == [0], str(o["soon"]))
    check("what a wait held is no longer listed as waiting once his mind was given it", o["listed"] == [True, True, None], str(o["listed"]))
    check("a noise minutes later does not bring back what they stopped", o["stale"] == [False] * 3, str(o["stale"]))
    check("words read in a helper's report are answered there: nothing is owed after it, no false note, and the next report is a report", o["whose"] == [True, False, False, False, False, 1], str(o["whose"]))
    check("a report that begins right after a stop is not lost with it", o["afterStop"] is True, str(o["afterStop"]))
    check("a stop leaves nothing owed", o["owedAfterStop"] == [False] * 3, str(o["owedAfterStop"]))
    check("the note of a cut-in puts their new words first, and is short", o["note"][:2] == [True, True] and o["note"][2] < 700, str(o["note"]))
    check("called by name, he is told so, with those words only", o["byName"] == ["[Called by name.] tea or coffee", "and with milk"], str(o["byName"]))
    check("over a line of the wait a command, an \"enough\" or a noise costs them no answer", o["overLine"] == [[1, True]] * 4, str(o["overLine"]))
    check("a noise while the rest is being written: the rest is said, once, and he is not told it was unheard", o["noise"] == [False, True, 2, False], str(o["noise"]))
    check("the last sentence is left only when it was the last, and they did not ask him to go on", o["lastOne"] == [True, False, False], str(o["lastOne"]))
    check("work that goes on after an answer, a sentence of his or a quick question is not silent; after the answer nothing is added", o["gaps"] == [True] * 4, str(o["gaps"]))
    check("asked as a report's turn begins, the report is not taken for the answer, and comes after it", o["begins"] == [True, False, True], str(o["begins"]))
    check("words read in the open turn are answered with it", o["owes"] is False, str(o["owes"]))
    check("words that add something are no correction", o["adds"] == [False] * 5, str(o["adds"]))
    check("...and corrections still are", o["fixes"] == [True] * 4, str(o["fixes"]))
    check("a correction waits until the request it corrects is on its way", o["order"] == [0], str(o["order"]))
    check("a correction's note says how far they had heard him", o["upTo"] is True, str(o["upTo"]))
    check("the long version stays the long version with something added to it", o["long"] is True, str(o["long"]))
    check("the first sentence of an answer is not dropped for a line of the wait", o["will"] is True, str(o["will"]))
    check("what he said two minutes ago is said again when they ask for it", o["again"] is True, str(o["again"]))
    check("\"wait\" and then \"stop\" or \"never mind\" ends what is on hold, and spares a helper long at work", o["spares"] == [[True, 0, False]] * 2, str(o["spares"]))
    e = o["early"]
    check("stopped or held before the session was ready, it is not sent when it is; held and then \"go on\" goes with what it is", e[0] == ["put the ferry in my calendar"] and e[1] == [] and len(e[2]) == 1 and "On hold since they said wait: \"put the ferry in my calendar\"" in e[2][0] and e[2][0].endswith("go on"), str(e))
    check("a request asked again after a restart is answered as theirs", o["retry"] == ["when does the ferry leave on Friday", True, False], str(o["retry"]))
    check("\"wait\" also holds what the app gave him to tell, and a look for what is new", o["given"] == [1, False, 1], str(o["given"]))
    check("...also a look his mind began for them; and \"what's new?\" in the middle of work holds back no correction", o["look"] == [True] * 3, str(o["look"]))
    check("a report held back and told after \"go on\" is told once; asked about later and told whole, it is gone too", o["heldBack"][:6] == [1, False, 0, 1, 1, 0], str(o["heldBack"]))
    check("...so is one told after other words than \"go on\", or after another question; not told, it is still there", o["heldBack"][6:] == [0, 0, 1], str(o["heldBack"]))
    check("another answer stopped leaves what is on hold; \"stop everything\" does not", o["keeps"] == [True, True, True, False], str(o["keeps"]))
    check("a short no said with his name keeps the note of it", o["namedNo"] is True)
    check("\"one moment\" to his own question leaves it open; a bare \"okay\" minutes later is no yes to it, one that names the act is", o["askWait"] == [1, True, False, True], str(o["askWait"]))
    check("an answer of which no word was heard is owed once, in one sentence", o["owedOnce"] == [True] * 4, str(o["owedOnce"]))
    check("...and over an answer with a tool behind it he is told what they did not hear", o["unheard"] == [1, True, True], str(o["unheard"]))
    check("what is on hold is still there after another question, once, and is not taken for the music", o["later"] == [True, 0, 1, True, 1], str(o["later"]))
    check("...and held twice, both are on hold", o["both"] == [True, True], str(o["both"]))
    check("...but \"go on\" over a story is the story", o["nearer"] == [True, False], str(o["nearer"]))
    check("a politeness that begins with a no corrects nothing", o["polite"] == [False] * 5, str(o["polite"]))
    check("a remark he only heard because he leads them gets no line of the wait until he does something for them", o["led"] == [[False, True], [True, True]], str(o["led"]))
