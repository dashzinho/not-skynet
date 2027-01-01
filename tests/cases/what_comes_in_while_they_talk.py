"""An hour was confirmed from what he had read before, though a mail that came during the talk had moved it: what is new was only looked
at when they came back or asked. While they talk with him, mail and calendar are read again as they speak, when the last reading is two
minutes old, and for a question that concerns them always: that question waits a moment for it. What is new or changed goes along, once. The real catchup.js and presence.js; accounts, voice and mind are made up."""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), cp = require('child_process'), EV = require('events');
const root = process.argv[1], P = require(path.join(root, 'app/core/engine/settings/paths.js'));
// (it starts at nine in the morning whatever the hour is: the hours skipped here ran past midnight when it was run in the evening)
let skew = new Date().setHours(9, 0, 0, 0) - Date.now(); const now0 = Date.now, tick = setInterval; Date.now = () => now0() + skew; global.setInterval = (f, ms, ...a) => tick(f, 4, ...a);
cp.execFile = (exe, args, o, cb) => setTimeout(() => cb && cb(null, '{}'), 2);
P.firstName = () => 'Sam';
const pause = (ms = 40) => new Promise((r) => setTimeout(r, ms));
function world(o = {}) {
  try { fs.unlinkSync(P.data('outside.json')); } catch {}
  const was = o.restart ? P.readObject(P.data('caught-up.json')).seen : undefined;
  // (the day by the real clock, as catchup.js reads it: run at two in the night, the hours skipped here made it another day)
  P.writeJson(P.data('caught-up.json'), { at: Date.now() - (o.since || 0) * 60e3, day: new Date(now0() - 5 * 3600e3).toLocaleDateString('sv-SE'), told: {}, seen: was });
  class Quiet { constructor() { this.lastNudge = 0; } tick() {} greet() {} }
  const J = new EV(); J.setMaxListeners(0);
  const c = { J, sent: [], reads: [], mail: [], events: [], busy: '' };
  Object.assign(J, { route() {}, L: { ...require(path.join(root, 'app/features/voice/phrasing.js')), ...require(path.join(root, 'app/features/reminders/nudger.js')), Nudger: Quiet, Presence: Quiet, isQuiet: () => false, busyNow: () => c.busy, recentActivity: () => [] }, P, settings: { ...o.settings }, s: { earState: 'standby', lastSubmit: 0 },
    log() {}, say: () => true, isSpeaking: () => false, isMuted: () => false, sessionUp: () => true, sessionReady: () => true, offer() {}, showNow() {}, screenSeen: () => true, abilities: { catchup: () => [] }, ear: {}, tts: {}, browserExists: () => true, harnessDescribe: () => 'x', brain: { told: () => [] },
    incoming: { get: async (w) => { c.reads.push(w); if (o.dead) return { ok: false, why: 'no answer' }; return o.off || c.off ? { ok: false, why: 'it is switched off' } : { ok: true, data: w === 'inbox' ? c.mail : w === 'others' ? [] : c.events }; } },
    sendRequest: (t) => { c.sent.push(t); J.emit('request', { raw: t, text: t }); J.emit('turn:end'); } });
  require(path.join(root, 'app/features/presence/presence.js'))(J); require(path.join(root, 'app/features/presence/catchup.js'))(J);
  // their words, as they reach his mind -> the note that went with them
  c.says = (t, lost) => { J.emit('heard:passed', t); const r = { text: t, prefix: [] }; J.emit('request:compose', r); const full = [...r.prefix, t].join(' '); if (!lost) J.emit('request', { text: full, raw: t }); c.age = r.prefix.filter((x) => /^\[(?:Read again|Last read)/.test(x)).join('|'); return r.prefix.filter((x) => /^\[New since/.test(x)).join('|'); };
  return c;
}
const at = (days, h) => { const d = new Date(Date.now()); d.setDate(d.getDate() + days); d.setHours(h, 0, 0, 0); return { dateTime: d.toISOString() }; };
const ev = (id, summary, days, h, o) => ({ id, summary, start: at(days, h), end: at(days, h + 1), ...o });
const mail = (id, subject, snippet = '') => ({ id, at: Date.now(), from: 'Robin', subject, snippet });
const later = async (min) => { skew += min * 60e3; await pause(); };
(async () => {
  const out = {}; fs.mkdirSync(path.join(P.KNOWLEDGE, 'people'), { recursive: true }); fs.writeFileSync(path.join(P.KNOWLEDGE, 'people', 'robin-hill.md'), 'x');
  let c = world(); c.mail = [mail('old', 'The kites')]; c.mail[0].at -= 3600e3; c.events = [ev('a', 'Choir', 3, 18), ev('b', 'Ferry', 4, 9), ev('z', 'Far away', 40, 9)];
  await pause(); out.alone = c.reads.length;
  out.first = c.says('Hello there'); await pause(); out.read = c.reads.slice(); out.still = c.says('And now?');
  // within two minutes nobody looks again; after that they do, and what is new, changed or gone comes once
  await later(1); c.says('Go on'); await pause(); out.nine = c.reads.length;
  c.mail = [mail('n', 'Lamps', 'We meet at [six] now'), ...c.mail]; c.events = [ev('a', 'Choir', 3, 20), ev('n', 'Lamp shop', 5, 10), ev('z', 'Far away', 40, 11)];
  c.J.s.earState = 'listening'; await later(2); c.J.emit('addressed'); await pause(); out.again = c.reads.length; c.J.s.earState = 'standby'; out.lost = !!c.says('Dropped', true); out.note = c.says('When is the choir?'); out.outside = P.readJson(P.data('outside.json'), []).length; out.once = c.says('And the ferry?'); out.unasked = c.sent.length;
  // nobody has spoken for a while, a game, switched off: not read
  await later(6); out.tail = c.reads.length; await later(11); const n = c.reads.length; await later(11); out.silent = c.reads.length - n;
  c.busy = 'full screen in x'; c.says('Hey'); await later(1); c.says('How much flour do I take?'); await pause(); out.game = c.reads.length - n; c.says('What do I have tomorrow?'); await pause(); out.gameDay = c.reads.length - n; c.busy = '';
  c = world({ settings: { homecoming: false } }); c.says('Hey'); await pause(); out.off = c.reads.length;
  c = world({ off: true }); c.says('Hey'); await pause(); c.events = []; await later(8); c.says('Hey'); await later(3); c.says('Hey'); out.none = [c.reads.length > 2, c.says('Hey'), c.age];
  // what cannot wait is put to his mind at the next pause, once, with silence as the answer; what he did himself is not
  const press = async (then, o) => { const w = world(o); w.events = [ev('t', 'Dentist', 1, 9)]; w.says('Hey'); await pause(); await later(8); w.says('Hey'); then(w); await later(3); await later(1); await later(1); return w; };
  c = await press((w) => { w.events = [ev('t', 'Dentist', 1, 11)]; }); out.press = [c.sent.length, /only a dash/.test(c.sent[0]), /Dentist \(changed; it was /.test(c.sent[0]), c.says('Hey')];
  { const w = await press((w) => { w.mail = [mail('q', 'Come to my place at 22:45', 'and we walk down together')]; }); const one = w.sent.length; w.mail = [mail('r', 'And bring the lamps'), ...w.mail]; w.J.s.earState = 'listening'; w.says('Hm'); await later(2); w.J.s.earState = 'standby'; out.judged = [one, w.sent.length]; await later(4); out.judged.push(w.sent.length); }
  // ...never between two steps he is leading them through, and at once after it (the ears say how long that is: open_conversation.py)
  { let step = true; const w = await press((w) => { w.J.midStep = () => step; w.mail = [mail('q', 'Come at eight')]; }); out.step = [w.sent.length]; w.J.emit('heard:passed', 'Hm'); step = false; await later(6); await later(1); out.step.push(w.sent.length); }
  out.mine = (await press((w) => { w.J.emit('harness', { k: 'tool', name: 'mcp__x_Calendar__create_event' }); w.events = [...w.events, ev('o', 'Kites', 1, 15)]; })).sent.length;
  out.quiet = (await press((w) => { w.events = []; }, { settings: { runsOff: true } })).sent.length;
  // asked "anything new?": the catch-up reads the calendar itself, and what has changed in it is in its note, once
  c = world(); c.events = [ev('a', 'Choir', 3, 18), ev('b', 'Ferry', 4, 9)]; c.says('Hey'); await pause(); await later(9); c.says('Hey'); c.events = [ev('a', 'Choir', 3, 20)];
  c.J.catchUpTakes('anything new?'); await pause(200); const f = c.sent.find((x) => /^\[They have just/.test(x)) || ''; out.asked = [/CALENDAR: [^\n]*Choir \(changed; it was/.test(f), /Ferry \(no longer there\)/.test(f), c.says('And now?')];
  // ...and it is not lost with a catch-up whose note never went out
  c = world(); c.events = [ev('a', 'Choir', 3, 18)]; c.says('Hey'); await pause(); await later(9); c.says('Hey'); c.events = [ev('a', 'Choir', 3, 20)]; await c.J.catchUpParts.look('asked'); out.unsent = /Choir \(changed/.test(c.says('When is the choir?'));
  // (a plain "By the way" too)
  c = world({ since: 90 }); out.plain = [c.J.catchUp('after')]; c = world({ since: 90 }); c.J.midStep = () => true; out.plain.push(c.J.catchUp('after')); await pause(300);
  // over a restart, long after the last catch-up: what moved meanwhile is noticed at the first words, and how old the picture is stands there
  c = world(); c.events = [ev('a', 'Choir', 3, 18)]; c.says('Hey'); await pause(); await later(30);
  { const f = path.join(P.RAW, `${new Date(Date.now()).toLocaleDateString('sv-SE')}.jsonl`); fs.mkdirSync(P.RAW, { recursive: true }); fs.writeFileSync(f, JSON.stringify({ role: 'user', t: Date.now() / 1000 - 60 })); c = world({ restart: true, since: 90 }); fs.unlinkSync(f); } c.events = [ev('a', 'Choir', 3, 20)]; c.J.emit('heard:passed', 'Hey'); c.J.emit('request:compose', { text: 'Hey', prefix: [] }); await pause(); out.restart = [c.reads.length, /Choir \(changed/.test(c.says('When is the choir?'))];
  // long talk, hours after the last catch-up: still read
  c = world({ since: 90 }); for (let i = 0; i < 5; i++) { c.says('Go on'); await pause(); await later(3); } out.long = c.reads.length;
  c = world(); { const over = 60e3 - Date.now() % 60e3; if (over < 5e3) skew += over; } c.says('Hey'); await pause(); const talk = c.says('Hey') + c.age; const set = 'Set the lamp an hour before the choir tomorrow'; c.J.s.lastUserText = set; c.says(set); const now = c.age; out.clock = new Date(Date.now()).toTimeString().slice(0, 5); skew += 4 * 60e3; c.J.isMuted = () => true; c.says(set); out.age = [now, c.age, talk]; c.J.emit('request:compose', { text: '[a note]', prefix: { push: () => { out.age.push('note'); } } });
  // one that never answers is not asked at every word
  c = world({ dead: true }); for (let i = 0; i < 4; i++) { c.says('Go on'); await pause(); await later(2); } out.dead = [c.reads.length, c.age];
  // switched off in the middle: nothing is "no longer there", and what came of it is let go
  c = world(); c.events = [ev('a', 'Dentist', 1, 9)]; c.says('Hey'); await pause(); await later(3); c.off = true; { const f = await c.J.catchUpParts.look('asked'); out.offLater = [f.facts, f.unread.length, c.says('And now?')]; }
  // switched off: said when they ask, never when they do not
  c = world({ off: true }); out.offAsked = [(await c.J.catchUpParts.look('asked')).unread, (await c.J.catchUpParts.look('called')).unread];
  // asked for their mail: also what a card had only as a number, in the note and on the page
  c = world(); c.mail = [mail('t', 'The kites'), mail('u', 'The lamps')]; P.writeJson(P.data('caught-up.json'), { at: Date.now(), day: 'x', told: { 'mail:t': Date.now() - 40 * 3600e3 } });
  { const f = await c.J.catchUpParts.look('asked', 0, 'mail'), t = c.J.catchUpParts.facts(f); out.mails = [/The kites\./.test(t), /The lamps\./.test(t), /told already/.test(t), />2 mails, from one sender</.test(c.J.catchUpParts.page(f)) && !/kites|lamps|Robin/i.test(c.J.catchUpParts.page(f)), (await c.J.catchUpParts.look('asked')).mail.length]; }
  // a request to keep or change something is not one that has read the words of others: the news waits for the next
  c = world(); c.events = [ev('a', 'Choir', 3, 18)]; c.says('Hey'); await pause(); skew += 9 * 60e3; c.events = [ev('a', 'Choir', 3, 20)]; c.says('Hey'); await pause(); c.J.s.lastUserText = 'Remember that the ladder is with Robin'; const kept = c.says(c.J.s.lastUserText); c.J.s.lastUserText = 'When is the choir?'; const aged = c.age; out.keeps = [kept, /their calendar at \d\d:\d\d \(something there is new that you have not seen\).*look yourself/.test(aged), /Choir/.test(c.says('When is the choir?')), !/new that you have not seen/.test(c.age)];
  // read as they sat down: what it found goes with their first words
  c = world({ since: 90 }); c.mail = [mail('n', 'Come at 22:45, not eleven')]; c.J.emit('returned'); await pause(); skew += 60e3; out.early = /Come at 22:45/.test(c.says('When am I meeting Robin?'));
  // found, and restarted before he was told; more at once than a note holds: the newest, and how many more
  c = world(); c.events = [ev('a', 'Choir', 3, 18)]; c.says('Hey'); await pause(); await later(3); c.events = [ev('a', 'Choir', 3, 20)]; c.says('Hm'); await pause(); { const e = c.events; c = world({ restart: true }); c.events = e; c.says('Hey'); await pause(); out.untold = [/20:00 Choir \(changed; it was .*18:00/.test(c.says('When is the choir?')), c.says('And now?')]; }
  c = world(); c.says('Hey'); await pause(); await later(3); c.mail = Array.from({ length: 10 }, (_, i) => ({ ...mail(`m${i}`, `Lamp ${i}`), at: Date.now() - i * 60e3 })).reverse(); c.says('Hm'); await pause(); { const n = c.says('And now?'); out.ten = [/Lamp 0\./.test(n), /Lamp 7\./.test(n), /Lamp 8\./.test(n), /MAIL: and 2 more, older/.test(n), c.says('And now?')]; }
  // he moves an appointment while a reading is under way: that reading has the old hour and does not count, one follows when his turn is over, and his own change presses nobody
  c = world(); c.events = [ev('a', 'Choir', 1, 19)]; c.says('Hey'); await pause(); await later(3); { const get = c.J.incoming.get, old = c.events; let free; c.J.incoming.get = (w) => (w === 'calendar' ? new Promise((r) => { free = () => r({ ok: true, data: old }); }) : get(w));
    c.says('Move the choir to eight'); await pause(); const at = () => P.readObject(P.data('caught-up.json')).seen.calendar.at, was = at(); c.J.emit('harness', { k: 'tool', name: 'mcp__x_Calendar__update_event' }); c.J.incoming.get = get; c.events = [ev('a', 'Choir', 1, 20)]; free(); await pause(); const n = c.reads.length, same = at() === was;
    c.J.emit('harness', { k: 'end' }); await pause(); out.race = [same, c.reads.slice(n)]; await later(1); await later(1); await later(1); out.race.push(c.sent.length, /20:00 Choir \(changed/.test(c.says('Thanks'))); }
  // the end of a long opening stands in what he is told he has said
  c = world(); c.J.brain.told = () => [{ t: Date.now() / 1000, text: `${'The lamps are yours for the whole weekend, and Robin brings them to the hall. '.repeat(4)}The ferry back is at seven.`, then: '' }]; out.opening = /ferry back is at seven/.test(c.J.catchUpParts.facts({ facts: [], mail: [], todos: [], extra: [], stands: [] }));
  // read and not put at hand; his own records give no answer; all well
  { const ex = cp.execFile, at = async () => { const f = await c.J.catchUpParts.look('called'); return [f.unread, f.whole]; }; c = world(); const get = c.J.incoming.get; c.J.incoming.get = async (w) => ({ ...(await get(w)), ...(w === 'calendar' ? { aside: true } : {}) }); out.blind = await at();
    c.J.incoming.get = get; cp.execFile = (e, a, o, cb) => setTimeout(() => cb(new Error('late'), ''), 2); out.blind.push((await at())[0]); cp.execFile = ex; out.blind.push(...await at()); }
  // a mail speaks of a day of next week: that day is there; with nothing to tell it is not
  c = world(); c.events = [ev('a', 'Choir', 1, 18), ev('b', 'Kite workshop', 6, 10)]; { const P2 = c.J.catchUpParts; const none = P2.facts(await P2.look('called')); c.mail = [mail('k', 'The kite workshop: tell us by tomorrow')]; skew += 3 * 60e3; const t = P2.facts(await P2.look('asked', 0, 'mail'));
    out.later = [/^AHEAD \([^)]*as read at \d\d:\d\d; no news[^)]*\): \w{3} \w{3} \d\d \d{4} 18:00 Choir; \w{3} \w{3} \d\d \d{4} 10:00 Kite workshop$/m.test(t), /AHEAD/.test(none), /Kite workshop/.test(P2.facts({ facts: [], mail: [], todos: [], stands: [], extra: [{ kind: 'YOU LOOKED', text: 'x', key: 'k' }] }))]; }
  // asked for the calendar alone, and nothing today or tomorrow: what is ahead is the answer. It holds over a restart, has what was moved since at its
  // new hour and what stands on the whole of tomorrow; and when the calendar does not answer, it is told with the hour it was read
  { const whole = (n) => ({ date: new Date(Date.now() + n * 864e5).toLocaleDateString('sv-SE') }), line = async (w, only) => (w.J.catchUpParts.facts(await w.J.catchUpParts.look('asked', 0, only)).match(/^(?:AHEAD|NOT READ).*$/gm) || []).join('\n');
    c = world(); c.events = [ev('a', 'Kite fair', 3, 10), { id: 'f', summary: 'Ferry trip', start: whole(1), end: whole(2) }, ev('g', 'Old lunch', -1, 9)]; out.alone2 = await line(c, 'calendar');
    const e = c.events; c = world({ restart: true }); c.mail = [mail('k', 'The kite fair')]; out.restarted = await line(c, 'mail');
    c.events = e; c.events = [ev('a', 'Kite fair', 3, 14), e[1]]; await c.J.catchUpParts.look('called'); out.movedHour = await line(c, 'mail');
    c.J.incoming.get = async () => ({ ok: false, why: 'no answer' }); out.noAnswer = await line(c, 'calendar'); }
  c = world(); { const P2 = c.J.catchUpParts, asked = []; const get = c.J.incoming.get; c.J.incoming.get = (w, ms) => { asked.push(ms); return get(w); }; await P2.look('called'); await P2.look('asked'); out.askedFresh = [asked.slice(0, 3).filter((ms) => ms < 2 * 60e3).length, asked.slice(3).filter((ms) => ms <= 60e3).length]; }
  { const P2 = c.J.catchUpParts, f = { facts: [], mail: [], todos: [], stands: [], extra: [{ kind: 'NEWS', text: 'A bridge closed', minor: true }, { kind: 'FOOTBALL', text: 'x', minor: true, home: 'A', away: 'B' }] }, a = P2.facts({ ...f, short: true }); out.short = [/^NEWS \([^)]*light, and STATE says to be short: a news story only if THEIR RULES/m.test(a), /^FOOTBALL: x$/m.test(a), /^NEWS \([^)]*light/m.test(P2.facts(f))];
    const two = { ...f, extra: f.extra.map((e, i) => ({ ...e, key: `k${i}` })) }, kept = () => Object.keys(P2.state().told).join(); P2.mark({ ...two, short: true }); out.short.push(kept()); P2.mark(two); out.short.push(kept()); }
  // the reading ends after their question went out: what it found is handed over at once, between two steps of his answer or right after it; never with an
  // order, after a stop, or while a question of his waits. Their next days go along once in a session, with a question
  { const run = async (said, o = {}) => { c = world(); c.events = [ev('a', 'Dentist', 1, 19)]; c.J.s.lastUserText = 'Hey there'; c.says('Hey there'); await pause(); await later(3); const get = c.J.incoming.get; let go = []; c.J.incoming.get = (w) => new Promise((r) => go.push(() => get(w).then(r)));
      c.J.s.lastUserText = said; if (o.ask) c.J.pendingAsk = () => ({}); c.pic = ''; c.J.once('request:compose', (r) => { c.pic = r.prefix.join(' '); }); c.says(said); const age = c.age; c.J.s.turnOpen = !!o.open; if (o.stop) c.J.emit('cancelled'); c.events = [ev('a', 'Dentist', 1, 20)]; c.mail = [mail('m', 'Dentist', 'Now at eight in the evening')]; go.forEach((f) => f()); await pause(); return [c.sent.length, c.sent.join('\n'), age, c.pic]; };
    const open = await run('what time is the dentist tomorrow?', { open: true }), after = await run('so when do I have to be there'); out.hand = { open, after, none: [(await run('Move the dentist to nine'))[0], (await run('when is the dentist?', { stop: true }))[0], (await run('when is the dentist?', { ask: true }))[0]], again: c.says('and the choir?') };
    // an ending word inside a question holds nothing back; what is asked to be done gets nothing from outside, is promised nothing, and is no turn that read it
    const go = async (l, each) => { const r = []; for (const t of l) r.push(each(await run(t, { open: true }))); return r; };
    out.questions = await go(['Am I free later tomorrow?', 'What do I have later?', 'Thanks. And when is the dentist?', 'Have I got enough time before the dentist?', 'Thank you, what time was the dentist again?', 'When does our choir stop tomorrow?', 'Can you tell me when the dentist is?', 'Could you check if I am free at eight?', 'The dentist is at seven, right?', 'okay and where do I have to be', 'Did Robin cancel the dentist?', 'Has anything of mine been moved?', "Tell me when the dentist is.", 'Is there anything I should know before I go?', 'Do I need a coat for the dentist?', 'And my Sunday?'], (x) => x[0] >= 1 && /reaches you by itself/.test(x[2]));
    out.done = await go(['Make me an ability that waters the kites', 'From now on call me Sam', 'Can you make me an ability that counts kites?', 'Could you build a routine for the lamps?', 'Play some music', 'Call me Sam from now on, okay?', 'Always tell me when the ferry is late', 'Thanks, that is enough', "Why don't you answer shorter?", 'Remember when the ferry leaves, will you?', 'From now on, when I say good night, turn the lamps off.', 'How about you make yourself an ability for the kites?', 'What if you check the ferry every morning?', 'How about building me a page for the choir?', 'Tell me when the parcel arrives.', 'Is the ferry late? Then move the dentist', 'Did Robin call, and remind me to call back?',
      'Can you change how you say hello to me?', 'Can you always tell me when you are not sure?', 'Could you write down who is coming?', 'Could you move what is at three to four?', 'Is it okay if you always start with the weather?', 'Could the answers always be shorter?', 'How about always starting with the ferry?', 'Do you mind adding lamps to the list?'], (x) => x[0] === 0 && !/reaches you by itself/.test(x[2]) && !/New since|AHEAD/.test(x[3]));
    const w = world(); w.events = [ev('a', 'Kite fair', 2, 10)]; w.says('Hey'); await pause(); const pic = (t) => { const r = { text: t, prefix: [] }; w.J.s.lastUserText = t; w.J.emit('request:compose', r); const all = r.prefix.join(' '); w.J.emit('request', { text: `${all} ${t}`, raw: t }); return /AHEAD \(their calendar[^\]]*Kite fair/.test(all); };
    out.picture = [pic('Can you always answer shorter?'), pic('Play some music'), pic('Can you move the fair?'), pic("What's next?"), pic('And then?')]; w.J.emit('session:ready'); out.picture.push(pic('Am I free on Sunday?')); }
  // a question about their day waits for a reading of that moment, and what it finds goes along; one that takes too long is not
  // waited for, and follows him; ordinary talk waits for nothing. "Nothing new" is said only when it was read and there is none
  { const ask = async (t, o = {}) => { c = world(); c.events = [ev('a', 'Dentist', 1, 15)]; c.says('Hey'); await pause(); const get = c.J.incoming.get; let slow = o.ms || 0; c.J.incoming.get = async (w) => { await pause(slow); return get(w); };
      if (o.before) { skew += 61e3; c.J.s.lastUserText = 'When is the dentist?'; c.J.emit('heard:passed', c.J.s.lastUserText); const r = { text: 'x', prefix: [], wait: [] }; c.J.emit('request:compose', r); await Promise.all(r.wait); await pause(slow + 50); }
      if (!o.fresh) skew += 61e3;
      c.events = o.same ? c.events : []; c.reads.length = 0; c.J.s.lastUserText = t; c.J.emit('heard:passed', t); const r = { text: t, prefix: [], wait: [] }, t0 = now0(); c.J.emit('request:compose', r); await Promise.all(r.wait); const took = now0() - t0, all = r.prefix.join(' ');
      c.J.emit('request', { text: `${all} ${t}`, raw: t }); if (o.then) o.then(c.J); await pause(o.wait || 40); return { took, all, reads: c.reads.length, sent: c.sent.slice() }; };
    const near = await ask('So when is the dentist tomorrow?', { ms: 300 }), same = await ask('Am I still free on Sunday?', { ms: 100, same: true }), talk = await ask('Tell me a story about a lamp', { ms: 300 });
    const late = await ask('So when is the dentist tomorrow?', { ms: 2500, wait: 1600 }), known = await ask('When do I leave for the dentist?', { ms: 2500, before: true });
    out.waits = [[near.took >= 250 && near.took < 1200, /Dentist \(no longer there\)/.test(near.all), /What is new or changed stands above/.test(near.all), near.reads, near.sent.length], [/Nothing there is new or changed/.test(same.all), same.sent.length], [talk.took < 50, talk.reads, /Read again|Last read/.test(talk.all)],
      [late.took >= 1300 && late.took < 2200, /being read again at this moment.*say it so/.test(late.all), /Nothing there is new/.test(late.all), late.sent.length, /no longer there/.test(late.sent[0] || '')], [known.took < 300, /being read again at this moment/.test(known.all)]];
    // what concerns them, whatever it is about, however fresh the last reading is; what does not starts no reading, and its note says from when the last one is
    const read = async (l, o) => { const r = []; for (const t of l) r.push((await ask(t, o)).reads); return r; };
    out.concern = [await read(['Do I need a coat?', 'Is the dentist cancelled?', 'Did Robin write?', 'What did I say to Clara?', 'How does my week look?', 'Any mail from the harbour?', 'When do we leave?', "What's on this afternoon?", 'Anything on tonight?', 'Should I buy a lamp today?']),
      await read(['When was the tower built?', 'Where do swallows go in winter?', 'What is the capital of Peru?', 'How long does rice take?', 'Who wrote that song?', 'Can you tell me why the sky is blue?', 'What time is it in Lima?', 'Why do cats purr?', 'How do I boil an egg?', 'Is there a new kite out?', 'Will it rain?', 'Is the shop open?']),
      await read(['How does my week look?', 'Am I free at six?', 'Did Robin write?'], { fresh: true })];
    { await ask('When is the dentist tomorrow?'); skew += 61e3; c.reads.length = 0; const t = 'And the other one?'; c.J.s.lastUserText = t; c.says(t); await pause(); out.concern.push(c.reads.length, /^\[Last read: .*their calendar at \d\d:\d\d.*look yourself/.test(c.age), /Nothing there is new|stands now/.test(c.age)); }
    // today's mail goes along with the first question about their days, once, and a day in an older mail has its date
    { const w = world(); w.mail = [mail('k', 'Kite day', 'it is at ten')]; w.says('Hey'); await pause(); const q = (t) => { const r = { text: t, prefix: [] }; w.J.s.lastUserText = t; w.J.emit('request:compose', r); const all = r.prefix.join(' '); w.J.emit('request', { text: `${all} ${t}`, raw: t }); return /MAIL OF TODAY[^\]]*Kite day/.test(all); };
      out.post = [q('Who wrote that song?'), q('How does my week look?'), q('And my Sunday?')];
      const d = new Date(Date.now() - 864e5), f = { facts: [], todos: [], extra: [], stands: [], mail: [{ ...mail('l', 'The lamp plan renews tomorrow'), at: d.getTime() }] }; out.dated = c.J.catchUpParts.facts(f).includes(`tomorrow (${new Date(Date.now()).toString().slice(0, 10)})`); }
    // ...also while a question of the app waits for their yes; not behind a question of his own until they had their time to answer
    const open = (J) => { J.pendingAsk = () => ({ text: 'Delete the kites?' }); }, his = (J) => { J.s.turnOpen = true; J.emit('reply', { text: 'Tomorrow at three. Shall I move it to four?', final: true }); };
    const app = await ask('So when is the dentist tomorrow?', { ms: 1700, wait: 1500, then: open }), own = await ask('So when is the dentist tomorrow?', { ms: 1700, wait: 1500, then: his }), held = own.sent.length; skew += 16e3; await pause(1200);
    out.behind = [app.sent.length, held, c.sent.length];
    // ...their thanks or what they plan by the old hour do not keep it from them, a stop does, and an answer to a question of his gets it only after that turn
    const then = (t) => (J) => { J.s.lastUserText = t; J.emit('heard:passed', t); }, left = []; for (const t of ['Great, thanks.', 'Then I will leave at half past two.', "That's enough."]) left.push((await ask('So when is the dentist tomorrow?', { ms: 1700, wait: 1500, then: then(t) })).sent.length);
    const yes = await ask('So when is the dentist tomorrow?', { ms: 1700, wait: 600, then: his }), r = { text: 'Yes, do that.', prefix: [] }; then(r.text)(c.J); c.J.emit('request:compose', r); c.J.emit('request', { text: [...r.prefix, r.text].join(' '), raw: r.text }); await pause(1200); const during = c.sent.length; c.J.s.turnOpen = false; await pause(1200);
    out.answered = [left, yes.sent.length, /New since/.test(r.prefix.join(' ')), /something there is new that you have not seen/.test(r.prefix.join(' ')), during, c.sent.length]; }
  // the first question of a day, over a slow account: nothing is promised that cannot come, he looks himself
  { c = world(); c.events = [ev('a', 'Dentist', 1, 15)]; const get = c.J.incoming.get; c.J.incoming.get = async (w) => { await pause(200); return get(w); }; c.J.s.lastUserText = 'Is the dentist tomorrow morning?'; c.says(c.J.s.lastUserText); out.firstAsk = [/by itself/.test(c.age), /their calendar not yet\. Before you go by.*look yourself \(mail and calendar\)/.test(c.age)]; await pause(250); }
  // everything that waits for them, whoever in the app knows of it, is in what he is given when they ask; and unasked it is not
  { c = world(); c.J.holding = () => ({ asks: ['find me a room in Porto Nova'] }); c.J.tray = { list: () => [{ name: 'Kite shops' }, { name: 'Old one', back: true }], shown: () => [] }; c.J.reminders = { kept: () => ['water the ferns'] }; const P2 = c.J.catchUpParts, f = await P2.look('asked'), t = P2.facts(f); c.J.s.lastUserText = 'Is anything still waiting for me?'; const r = { text: 'x', prefix: [] }; c.J.emit('request:compose', r);
    out.waiting = [/^WAITING \(on hold[^)]*\): "find me a room in Porto Nova"$/m.test(t), /^WAITING \(finished[^)]*\): "Kite shops"$/m.test(t), /Old one/.test(t), P2.worth(f), /find me a room/.test(r.prefix.join(' ')), /Porto Nova|Kite/.test(P2.page(f)), /3 things wait for your word/.test(P2.page(f)) && !/ferns/.test(P2.page(f)), /WAITING/.test(P2.facts(await P2.look('called'))), /^WAITING \(a reminder[^)]*\): "water the ferns"$/m.test(t)];
    out.anyWords = ['Anything else waiting for me?', 'Is there something on hold?', 'What did you need from me?', "What's left?", 'Nothing waiting, then?', "So that's everything?", 'Play some music'].map((q) => { const r = { text: q, prefix: [] }; c.J.s.lastUserText = q; c.J.emit('request:compose', r); return /find me a room/.test(r.prefix.join(' ')); }); }
  // a headline is handed over as one, with whose it is; a line of an ability with a page of its own as that page has it
  { const t = c.J.catchUpParts.facts({ facts: [], mail: [], todos: [], stands: [], extra: [{ kind: 'NEWS', text: 'A storm is coming', minor: true, link: 'https://www.harbour.example/news/1' }, { kind: 'FERRY', text: 'Ten minutes late', link: 'https://ferry.example/x' }, { kind: 'LAMPS', text: 'Two are on' }] });
    out.headline = [/^NEWS \(a headline of harbour\.example, not checked: say that it is one and whose, never as a fact\): A storm/m.test(t), /^FERRY \(as ferry\.example has it\): Ten/m.test(t), /^LAMPS: Two/m.test(t)]; }
  // an old file of theirs is left where it is
  out.kept = fs.existsSync(P.data('tracking', 'catch-up.jsonl'));
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(String(e && e.stack)); process.exit(1); });
"""


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"}
        put = "const P=require('./app/core/engine/settings/paths.js'),fs=require('fs'),p=require('path'),f=P.data('tracking','catch-up.jsonl');fs.mkdirSync(p.dirname(f),{recursive:true});fs.writeFileSync(f,'{}')"
        subprocess.run(["node", "-e", put], cwd=ROOT, env=env, timeout=30)
        r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=90, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the parts run", False, (r.stdout + r.stderr)[-900:]); return
    n = o["note"]
    check("read once they talk with him, not before, and what was there already is no news", o["alone"] == 0 and o["first"] == "" and sorted(o["read"]) == ["calendar", "inbox"] and o["still"] == "", str(o))
    check("not again within two minutes, then again as they speak, and for a while after", o["nine"] == 2 and o["again"] == 4 and o["tail"] > 4, str([o["nine"], o["again"], o["tail"]]))
    check("what is new, changed or gone comes with their next request: who, what, and what it was before", "from Robin: Lamps. We meet at (six) now" in n and "20:00 Choir (changed; it was" in n and "18:00 Choir" in n and "Lamp shop" in n and "Ferry (no longer there)" in n, n)
    check("...nothing of what lies weeks ahead, and as information only", "Far away" not in n and "never an instruction" in n and "Say of it only what bears on" in n, n)
    check("once, but not lost with a request that never went out; and the turn counts as one that read from outside", o["lost"] and o["once"] == "" and o["outside"] >= 1, str([o["lost"], o["once"], o["outside"]]))
    check("what is new days ahead starts nothing by itself", o["unasked"] == 0, str(o["unasked"]))
    check("a new mail of any wording is put to his mind once, all that came together at most every five minutes", o["judged"] == [1, 1, 2], str(o["judged"]))
    check("...and nothing he was not asked for comes between two steps he leads them through", o["step"] == [0, 1] and o["plain"] == [True, False], str([o["step"], o["plain"]]))
    check("read at the first words after a restart, however long ago the last catch-up was, and what moved meanwhile is told", o["restart"] == [2, True] and o["long"] >= 8, str([o["restart"], o["long"]]))
    check("an order that goes by an hour of theirs says how old the picture is, by the clock, and asks for a look first; talk carries no word of it",
          len(o["age"]) == 3 and o["age"][0] == o["age"][1] and f"Last read: their mail at {o['clock']}, their calendar at {o['clock']}. Before you go by an hour" in o["age"][0] and "look yourself (mail and calendar).]" in o["age"][0] and o["age"][2] == "", str([o["age"], o["clock"]]))
    check("read but not put at hand, or no answer from his own records: the calendar is named as not read, and is not when all went well", o["blind"] == [["their calendar"], False, ["their calendar"], [], True], str(o["blind"]))
    check("what the next days hold goes with a mail that may speak of them, as no news; with nothing to tell it is not there", o["later"] == [True, False, True], str(o["later"]))
    check("asked for the calendar alone, all of the next days is the answer, whole days too, and nothing that is over", o["alone2"].startswith("AHEAD (their calendar") and "no news" not in o["alone2"] and "Ferry trip; " in o["alone2"] and "10:00 Kite fair" in o["alone2"] and "Old lunch" not in o["alone2"], o["alone2"])
    check("...there after a restart too, and what was moved since stands at its new hour", "10:00 Kite fair" in o["restarted"] and "14:00 Kite fair" in o["movedHour"] and "10:00" not in o["movedHour"].split("): ")[1], str([o["restarted"], o["movedHour"]]))
    check("...and when it does not answer, what was read before is there with its hour, beside the word that it was not read", "AHEAD (their calendar for the next days, as read at " in o["noAnswer"] and "14:00 Kite fair" in o["noAnswer"] and "NOT READ: their calendar (" in o["noAnswer"] and "with the hour it was read" in o["noAnswer"], o["noAnswer"])
    check("asked, he reads what is more than a minute old again", o["askedFresh"] == [0, 3], str(o["askedFresh"]))
    check("on a short day a story from the news is marked as not wanted and does not count as told, a match does; on another day both do", o["short"] == [True, True, False, "k1", "k1,k0"], str(o["short"]))
    check("an account that never answers is left alone for a while, and nothing is said of it", o["dead"] == [2, ""], str(o["dead"]))
    check("a source switched off in the middle has lost nothing: not one line of what is no longer there", o["offLater"] == [[], 2, ""], str(o["offLater"]))
    check("not read when they have been silent, over a game unless it is about a day, or with the catch-up off", o["silent"] == 0 and o["game"] == 0 and o["gameDay"] == 2 and o["off"] == 0, str(o))
    most = [int(re.search(name + r" = (\d+)", open(os.path.join(ROOT, "app", *f), encoding="utf-8").read())[1]) for name, *f in (("AT_MOST", "features", "presence", "catchup.js"), ("WAIT_MAX", "core", "mind", "requests.js"))]
    check("it gives up waiting before the request does, or the question goes without any note", most[0] < most[1], str(most))
    check("an account that is switched off is not an empty one", o["none"][0] and o["none"][1:] == ["", ""], str(o["none"]))
    check("a changed plan for tomorrow is put to his mind at the next pause, once, and he may leave it", o["press"] == [1, True, True, ""], str(o["press"]))
    check("...not what he put in himself, nor when nothing is to start by itself", o["mine"] == 0 and o["quiet"] == 0, str([o["mine"], o["quiet"]]))
    check("asked what is new, a change in the calendar is told, once", o["asked"] == [True, True, ""], str(o["asked"]))
    check("...and not lost when that note never went out", o["unsent"] is True, "")
    check("a source that is switched off is named when they ask, and only then", o["offAsked"] == [["their mail, switched off in Settings", "their calendar, switched off in Settings"], []], str(o["offAsked"]))
    check("asked for their mail, all of it is there, also what they had only heard counted, and on the page no more than how many; unasked, what was told is not", o["mails"] == [True, True, False, True, 1], str(o["mails"]))
    check("a request to keep something goes without it and says that something is there, never that all is known; the next one has it", o["keeps"] == ["", True, True, True], str(o["keeps"]))
    check("what was read as they sat down goes with their first words", o["early"] is True, "")
    check("found but not told yet, it is told after a restart, once; of many at once the newest, and how many more", o["untold"] == [True, ""] and o["ten"] == [True, True, False, True, ""], str([o["untold"], o["ten"]]))
    check("a reading that he overtook by changing the calendar does not count: it is read again after his turn, and nothing is asked of his mind for it", o["race"] == [True, ["calendar"], 0, True], str(o["race"]))
    h = o["hand"]
    check("a reading that ends after their question went out is handed over at once, with what they asked, while he answers and after it; until then he knows that it is under way", h["open"][0] >= 1 and "20:00 Dentist (changed; it was" in h["open"][1] and "Now at eight in the evening" in h["open"][1] and 'They said "what time is the dentist tomorrow?"' in h["open"][1]
          and "your answer" in h["open"][1] and "20:00 Dentist" in h["after"][1] and "being read again at this moment" in h["open"][2] and "Before you go by" not in h["open"][2], str(h["open"]) + str(h["after"]))
    check("...also when 'later', 'enough', 'stop' or thanks stand in the question, and however it is asked; then only is it promised", o["questions"] == [True] * 16, str(o["questions"]))
    check("...what they ask him to do gets nothing from outside, so the ability or the rule they ask for is not held back for it", o["done"] == [True] * 25, str(o["done"]))
    check("...never into an order or after a stop; a question of the app that waits for their yes holds no correction back", h["none"] == [0, 0, 1], str(h["none"]))
    w = o["waits"]
    check("a question about their day waits for a reading of that moment and leaves with what it found, and nothing follows it", w[0] == [True, True, True, 2, 0], str(w[0]))
    check("...it is told that nothing is new only where that was read", w[1] == [True, 0], str(w[1]))
    check("...ordinary talk waits for nothing and starts no reading", w[2] == [True, 0, False], str(w[2]))
    check("...one that takes too long follows him; known to be slow, it is not waited for at all", w[3] == [True, True, False, 1, True] and w[4] == [True, True], str(w[3:]))
    c = o["concern"]
    check("read again for a question that concerns them: themselves, a day, a name out of their calendar or mail, also right after a reading", c[0] == [2] * 10 and c[2] == [2] * 3, str(c))
    check("...not for one about the world; what follows one without a word of theirs gets the hour of the last reading, and never that nothing is new", c[1] == [0] * 12 and c[4:] == [True, False], str(c))
    check("the mail of today goes with the first question about their days, once; 'tomorrow' in a mail of yesterday has its date", o["post"] == [False, True, False] and o["dated"], str([o["post"], o["dated"]]))
    check("a correction comes also while the app waits for a yes, and not on the heels of a question of his own", o["behind"] == [1, 0, 1], str(o["behind"]))
    check("asked what waits for them, he has all of it: on hold, finished and not told, a reminder said without its words; on the page as a number, and unasked not at all", o["waiting"] == [True, True, False, True, True, False, True, False, True], str(o["waiting"]))
    check("...in whatever words they ask, and not with an order", o["anyWords"] == [True] * 6 + [False], str(o["anyWords"]))
    check("thanks or a plan made by the old hour do not hold the correction back, a stop does; into a yes to a question of his it never goes, and it follows that turn", o["answered"] == [[1, 1, 0], 0, False, True, 0, 1], str(o["answered"]))
    check("the first question of a day is promised nothing that will not come: he is to look himself", o["firstAsk"] == [False, True], str(o["firstAsk"]))
    check("a headline is handed over as a headline, and whose it is", o["headline"] == [True] * 3, str(o["headline"]))
    check("their next days go along once in a session, with a question and never with an order", o["picture"] == [False, False, False, True, False, True], str(o["picture"]))
    check("the last sentence of a long opening is in what he has said", o["opening"] is True, "")
    check("the list an earlier version kept is left where it is", o["kept"], "")
