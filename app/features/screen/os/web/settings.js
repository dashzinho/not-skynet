// Settings: one window on the brain itself, made of three kinds of line. A light is pressed here and is saved at the press.
// Two words are typed (the name it calls them, their city) and saved on Enter.
// A fact is a sentence. What only their own hand changes (what the brain reads, who reads for it, what it thinks with, every
// safety setting) has no light: a word says how it stands, and a tinted word is the door to where it is changed.
// The page decides nothing. A press is one key of the app's fixed list (engine/settings/settingsdesk.js), sent as it is, and a light
// shows what the app answered. The brain is only looked at (/api/reads, /api/plugs, and /api/counts: numbers, nothing of
// what is on a page): when the window opens and when its part is opened, never by a clock.
import { byId } from './light.js';
import { clamp, el, fore, ui, when } from './base.js';
import * as terms from './terms.js';
import * as win from './windows.js';
import { openKnow } from './know.js';
import { openWeek } from './week.js';

const PARTS = { brain: ['Your brain', '#ffd98a'], assistant: ['Your assistant', 'var(--c1)'], apps: ['Apps', '#8ef0c4'], safety: ['Safety', '#b9a6ff'], pc: ['This PC', '#c9d4ea'] };
const SUBS = ['Talking', 'Thinking', 'By itself', 'Routines'], WAIT = 'One moment\u2026', GONE = 'The brain is not answering.';
const FILE = 'It is in your settings file: \u201csettings.json\u201d, in the \u201cconfig\u201d folder of its own folder. Quit it from the tray first: it writes that file itself while it runs.';
const TALK = { name: 'By name', follow: 'By name, then it listens', open: 'Open conversation' };
const KINDS = { downloads: 'Downloads', jobs: 'Long jobs', crashes: 'Crashes', disk: 'Disk', battery: 'Battery', memory: 'Memory' };
const GUARDS = { speaker: 'Knows your voice', escapeStop: 'Escape twice stops it', takeBack: 'Moving the mouse takes control back', clickMarker: 'Shows where it will click', screenPreflight: 'Looks before screen work', secondLook: 'Checks long results again' };
// the brain was brought up for this window: what it says of that, before and after the word that puts it away again
const BACK = { hidden: ['The brain came up for this. ', ', or say \u201cgive me the screen back\u201d.'], off: ['The brain is switched off, and is up for this only. ', ', or switch on \u201cShow the brain\u201d under This PC to keep it.'] };
const START = 'Start it with its shortcut on the desktop.';
let w = null, v = null, there = false, part = 'brain', sub = SUBS[0], lit = '', litAt = 0, no = null, raised = '', signing = false, starting = false;
const facts = { reads: null, plugs: null, counts: null }, unfolded = new Set(), pending = new Map(), typed = new Map();       // (a fact: null is asked and not answered yet, false is a brain that does not answer; pending: the line each key was last pressed on; typed: a word not taken yet)
const name = () => v?.name || terms.called || 'The assistant', many = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`, cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const weak = () => Object.values(v.hand).filter((h) => h.weak).length, they = (n) => (n === 1 ? 'is weaker than it' : 'are weaker than they');

// at: the part to open on. up: the assistant brought the brain up for it ("hidden": it was put away, "off": it was switched off)
export function openSettings(at, up = '') {
  if (!(w && ui.wins.includes(w))) {
    w = win.open('Settings', PARTS[part][1]); Object.assign(w, { set: true, wide: true, name: 'Settings' }); w.in.classList.add('set'); w.onclose = () => { w = null; };
    v = null; no = null; raised = ''; signing = false; starting = false; unfolded.clear(); typed.clear(); terms.tell({ t: 'settingsopen' }); look();
  }
  if (BACK[up]) raised = up;
  if (at === 'routines') { sub = 'Routines'; at = 'assistant'; }
  go(PARTS[at] ? at : part);
}
function look() { for (const what of ['reads', 'plugs', 'counts']) fetch(`/api/${what}`).then((r) => (r.ok ? r.json() : false), () => false).then((x) => { facts[what] = x; draw(); }); }
// a part is opened: the window takes its colour, and for the brain the globe turns to its own pages
function go(to) { part = to; win.dress(w, 'Settings', PARTS[to][1]); w.node = to === 'brain' && byId.get('from-your-documents') || null; draw(); win.show(w); }
function visit(to) { if (to === 'brain' && part !== to) look(); go(to); }

// From the assistant's app: it is there or gone, or how the settings stand (after a press: which key, and why not).
export function heard(m) {
  if (m.t !== 'settings') { there = m.t === 'up'; if (!there) v = null; else if (w) terms.tell({ t: 'settingsopen' }); return draw(); }
  if (!w) return; v = m.v;
  if (m.key) { const id = pending.get(m.key) || m.key; no = m.ok ? null : { id, why: String(m.why || 'It could not be changed.') }; lit = m.ok ? id : ''; litAt = performance.now(); if (m.ok) typed.delete(m.key); if (m.key === 'startbrain') starting = m.ok; }
  draw();
}
// a line is named by its key, and by its value too where one key has several lines ("talk:open", "app:weather")
function press(id, value) { const key = id.split(':')[0]; pending.set(key, id); no = terms.tell({ t: 'setting', key, value }) ? null : { id, why: `${name()} is not running.` }; draw(); }

// ---------- the lines ----------
const mark = (id) => (no?.id === id ? ' bad' : lit === id && performance.now() - litAt < 1500 ? ' lit' : '');       // refused: red, and why; changed: it glows a moment
const why = (id) => (no?.id === id ? [el('small', { className: 'why', role: 'alert' }, no.why)] : []);
// a light: off is a ring, on is lit. to: what a press sends
function tick(role, id, on, title, text, to, more = '') {
  return el('button', { className: `tick${more}${mark(id)}`, role, ariaChecked: String(!!on), onclick: () => press(id, to) }, el('i'), el('span', {}, title, ...(text ? [el('small', {}, text)] : []), ...why(id)));
}
const light = (key, title, text = '', more = '') => tick('checkbox', key, v.set[key], title, text, !v.set[key], more);
const choice = (key, value, title, text = '', more = '') => tick('radio', `${key}:${value}`, v.set[key] === value, title, text, value, more);
// a number: its value in words, a thread of light with one bright point, and less or more of it, never past its limits. flip: more
// of it is a smaller number. from: where it starts when the file says nothing. A number their own hand set outside the
// limits (0 for "never" or "no limit") only moves the way the word says: "less" never raises it, "more" never lowers it
function measure(key, title, words, step, flip = false, from = 0) {
  const [low, high] = v.lim[key], now = v.set[key], set = typeof now === 'number', at = set ? clamp((now - low) / (high - low), 0, 1) : 0;
  const to = (d) => { if (!set) return from; const by = d * step * (flip ? -1 : 1), next = +clamp(now + by, low, high).toFixed(2); return (next - now) * by > 0 ? next : now; };
  const move = (d, word) => el('button', { className: 'to', ariaLabel: `${title}: ${word}`, disabled: to(d) === now, onclick: () => press(key, to(d)) }, word), thread = el('u', {}, el('i'));
  thread.style.setProperty('--at', `${Math.round((flip ? 1 - at : at) * 100)}%`);
  return el('div', { className: `measure${mark(key)}` }, el('span', {}, title, ...why(key)), el('b', {}, words(now)), move(-1, 'less'), thread, move(1, 'more'));
}
// a word they type: a lit underline, sent on Enter when it is another word. What is typed stays through a redraw until the app has taken it
function field(key, title, text, max) {
  const send = (e) => { if (e.key !== 'Enter') return; const to = e.target.value.trim(); typed.set(key, to); if (to === v[key]) { typed.delete(key); draw(); } else press(key, to); };
  return el('label', { className: `field${mark(key)}` }, el('span', {}, title, ...(text ? [el('small', {}, text)] : []), ...why(key)),
    el('input', { type: 'text', value: typed.has(key) ? typed.get(key) : v[key], maxLength: max, spellcheck: false, autocomplete: 'off', oninput: (e) => typed.set(key, e.target.value), onkeydown: send }));
}
// no light: what only their own hand changes, or a thing and how it stands. A tinted word beside it is a door.
const plain = (title, word = '', text = '', bad = false, ...doors) => el('div', { className: `plain${bad ? ' bad' : ''}` }, el('span', {}, title, ...(text ? [el('small', {}, text)] : [])), ...(word ? [el('b', {}, word)] : []), ...doors);
const line = (...text) => el('p', { className: 'line' }, ...text), wrongly = (text) => el('p', { className: 'line bad' }, text), fine = (text) => el('p', { className: 'fine' }, text);
const out = (text) => el('span', { className: 'out' }, text), door = (word, act) => el('button', { className: 'to', onclick: act }, word);
// a tinted word that opens a page of the brain, where there is such a page (app.js opens what "to" names)
const page = (id, word) => (byId.get(id) ? [el('button', { className: 'to', data: { to: id } }, word)] : []);
const fold = (id, word) => el('button', { className: 'to', ariaExpanded: String(unfolded.has(id)), onclick: () => { if (!unfolded.delete(id)) unfolded.add(id); draw(); } }, word);
// "How to change": the one file or place for their own hand, unfolded where it is asked
const how = (id, text) => [el('p', { className: 'doors' }, fold(id, 'How to change')), ...(unfolded.has(id) ? [fine(text)] : [])];
const secs = (n) => `${n} s`, mins = (n) => `${n} min`;
// the words under a light that goes off here and never on: off, it is a plain line with the way for their own hand
const narrows = (key, title) => (v.set[key] ? [light(key, title, 'Press to switch off')] : [plain(title, 'off', 'Switching it on is for your own hand.'), ...how(key, FILE)]);
// a moment the brain names (seconds): how many days from today it is, and its hour
const dayOf = (at) => { const d = new Date(at * 1000), day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()); return [Math.round((day(d) - day(new Date())) / 864e5), d.getHours(), d.toTimeString().slice(0, 5)]; };
function lastRead(l) {
  const [days, hour] = dayOf(l.at), night = days === -1 && hour >= 18 || days === 0 && hour < 6, did = [`read ${many(l.read, 'conversation')}`, `wrote on ${many(l.pages, 'page')}`, ...(l.tidied ? [`tidied ${l.tidied}`] : [])];
  return `${night ? 'Last night' : 'Last time'} it ${did.slice(0, -1).join(', ')} and ${did.at(-1)}.`;
}
// What comes in from their accounts: one switch each, for the talks, the routines and the brain alike. What the brain reads of
// one is its own yes, given in its own window
function comesIn(r) {
  if (!v || !v.accounts.length) return [];
  const read = (a) => { const n = Object.entries(r && r.through || {}).find(([, s]) => s === a.name)?.[0], mode = n && r.others[n]; return mode === 'nightly' ? 'the brain reads it every night' : mode === 'once' ? 'the brain read it once' : n ? 'the brain does not read it' : ''; };
  const say = (a) => cap([a.idle ? 'not used for a month: it waits until you ask for it' : 'for talks and routines', read(a)].filter(Boolean).join(' \u00b7 '));
  return [el('h2', {}, 'Your accounts'),
    ...v.accounts.map((a) => (a.fixed ? plain(a.label, 'always on', 'It needs this to use the browser for you.') : a.on || a.idle ? tick('checkbox', `account:${a.name}`, true, a.label, say(a), a.name) : plain(a.label, 'off', 'Nothing reads it, the brain neither.'))),
    fine('Off is off for everything: talks, routines and the brain.'), el('p', { className: 'doors' }, fold('accounts', 'How to switch one on')), ...(unfolded.has('accounts') ? [fine(`Tell ${v.name}: \u201cswitch on\u201d and its name. It then starts afresh.`)] : [])];
}
// when it last read, in a word or two
function readWhen(l) { const [days, hour] = dayOf(l.at); return days === -1 && hour >= 18 || days === 0 && hour < 6 ? 'last night' : days === 0 ? 'today' : days === -1 ? 'yesterday' : `${-days} days ago`; }
function nextRead(at) { const [days, hour, clock] = dayOf(at); return `Next reading: ${days > 1 ? `in ${days} days` : days === 1 ? 'tomorrow' : hour >= 18 ? 'tonight' : 'today'}, ${clock}.`; }

// ---------- the parts: each is two columns of lines ----------
function brain() {
  const { reads: r, plugs: p, counts: c } = facts, word = (x) => (x.on ? 'on' : 'off');
  const often = !r ? '' : !r.possible ? 'not possible' : r.barred && r.mode !== 'off' ? 'stopped' : r.mode === 'nightly' ? 'every night' : r.mode === 'once' ? 'once' : 'off';
  const kept = r ? [r.lines && `${many(r.lines, 'fact')} kept`, r.held && `${r.held} held back as private`, r.aside && `${r.aside} not understood`].filter(Boolean).join(' \u00b7 ') : '';
  // not running: the app starts it (the health check's own cure), where the app is there to ask
  const start = !there ? [fine(`It starts when ${name()} does.`)] : starting ? [fine('It is starting. Open this part again in a moment.')]
    : [el('p', { className: `doors${mark('startbrain')}` }, door('Start it', () => press('startbrain')), ...why('startbrain'))];
  // (the counts are the brain's own, in numbers only: app/core/memory/read/health.py. Where it gives none, the plugs' line of the reading stands)
  return [[
    el('h2', {}, 'Now'), ...(r === false ? [wrongly(GONE)] : !r ? [line(WAIT)] : r.running ? [line('Running.')] : [wrongly('Not running.'), ...start]),
    ...(r && r.waits ? [line(`Reading: ${r.of - r.waits} of ${r.of}.`)] : []),
    ...(c ? [line(c.last ? lastRead(c.last) : 'It has not read yet.'), line(c.next ? nextRead(c.next) : 'It reads nothing by itself: switched off under Routines.')] : p && p.reads ? [line(`${p.reads.replace(/\.$/, '')}.`)] : []),
    ...comesIn(r), el('h2', {}, 'On this PC'), plain('Documents', often, '', false, door('Get to know me', openKnow)), ...(kept ? [fine(kept)] : []),
    ...Object.entries(r && r.others || {}).filter(([n]) => !v || !v.accounts.some((a) => a.name === (r.through || {})[n])).map(([n, mode]) => plain((r.names || {})[n] || n, mode === 'nightly' ? 'every night' : mode || 'off')),
    ...(c ? [plain('Papers you drop in', word(c.papers), [c.papers.filed && `${c.papers.filed} read`, c.papers.held && `${c.papers.held} held back as private`].filter(Boolean).join(' \u00b7 ')),
      plain('Looks at this PC', word(c.looks), 'Your projects, programs and document names, never what is in them')] : []),
    fine('Only your own hand changes what it reads, in the brain\u2019s own window.'),
    ...how('reads', 'What it reads by itself: in \u201cGet to know me\u201d. The rest is in the brain\u2019s own file, \u201csettings.json\u201d in its \u201csettings\u201d folder: \u201clooks\u201d for this PC, \u201cpapers\u201d for what you drop in, \u201cworker\u201d for who reads.'),
  ], [
    el('h2', {}, 'Who reads'), r ? line(`${r.reader} reads for your brain${c && c.reader.meanwhile ? ' for now' : ''}. ${r.leaves ? 'The first pages of each paper go to it.' : 'Nothing leaves this PC.'}`) : line(r === false ? GONE : WAIT),
    el('h2', {}, 'Plugged in'), ...(p ? [...p.plugs.map((x) => plain(x.name, '', x.wrong || x.says, !!x.wrong)), ...p.wrong.map(wrongly)] : [line(p === false ? GONE : WAIT)]),
    ...(c && c.pages.projects ? [el('h2', {}, 'Your projects'), line(`It knows ${many(c.pages.projects, 'project')}.`), ...(byId.get('projects') ? [el('p', { className: 'doors' }, ...page('projects', 'Open the projects page'))] : [])] : []),
    ...(c ? [el('h2', {}, 'What it holds'), line(`${many(c.pages.all, 'page')}, ${c.pages.personal} of them personal.${c.check.asked ? ` ${c.check.answered === c.check.asked ? `All ${c.check.asked}` : `${c.check.answered} of ${c.check.asked}`} memory questions answered.` : ''}`),
      el('p', { className: 'doors' }, door('Came in this week', openWeek), ...page('what-to-keep', 'What to keep'), fold('back', 'How to take something back')),
      ...(unfolded.has('back') ? [fine('Say so in a conversation, in so many words: \u201cthat is wrong\u201d, and what is right. The brain picks it up at its next reading. To forget something for good, type \u201cpython -m brain forget\u201d and the words, in a terminal of your own.')] : [])] : []),
  ]];
}

// "Microphone (Acme HD Stream Web" -> "Acme HD Stream Web": what the maker calls it (Windows cuts the name short)
const micName = (n) => (/\(([^()]{3,})/.exec(n)?.[1] || n).trim();
function talking() {
  const s = v.set, voice = v.voices.find((x) => x.id === s.voice)?.label || s.voice;
  return [[
    el('h2', {}, 'You and it'), plain('Its name', v.name, `You wake it with \u201cHey ${v.name}\u201d or ${v.talkKey.split('+').map(cap).join('+')}`), field('you', 'It calls you', 'Type it, then Enter', 24), field('city', 'Where you are', 'For weather and trains', 40),
    el('h2', {}, 'How you talk to it'), light('wake', 'Wake word'),
    ...((v.mics || []).length > 1 || s.mic ? [fine('It hears you through:'), choice('mic', '', 'The microphone Windows uses', !s.mic && v.hears ? micName(v.hears) : '', ' also'), ...[...new Set([...v.mics, s.mic])].filter(Boolean).map((m) => choice('mic', m, micName(m), v.mics.includes(m) ? '' : 'Not plugged in now: the one Windows uses stands in.', ' also'))] : []),
    fine('After its name:'), choice('talk', 'name', 'By name each time', '', ' also'), choice('talk', 'follow', 'By name, and it listens after every reply', '', ' also'),
    choice('talk', 'open', 'Open conversation', 'It goes on without the name. It listens more in this mode.', ' also'), ...(s.talk === 'open' ? [measure('openMinutes', 'Stays open', mins, 1)] : []),
    measure('sensitivity', 'Wakes', (n) => (n <= .25 ? 'very easily' : n <= .4 ? 'easily' : n <= .6 ? 'when it is clear' : 'only when it is very clear'), .05, true),
    measure('silence', 'Pause ends a request', secs, .2), measure('startTimeout', 'Waits for you to start', secs, 1), measure('followTimeout', 'Waits for an answer', secs, 1),
  ], [
    el('h2', {}, 'Speaking'), light('speaks', 'Speaks its replies'), plain('Voice', voice, 'On this PC'),
    el('p', { className: `doors${mark('hush')}` }, fold('voices', 'Other voices'), door('Stop talking', () => press('hush')), ...why('hush')), ...(unfolded.has('voices') ? v.voices.map((x) => choice('voice', x.id, x.label)) : []),
    measure('volume', 'Loudness', (n) => (n === 0 ? 'silent' : n < .8 ? 'soft' : n <= 1.1 ? 'normal' : 'loud'), .1), measure('speed', 'Speed', (n) => (n < .95 ? 'slow' : n <= 1 ? 'normal' : n <= 1.15 ? 'a little quick' : 'quick'), .05),
    measure('maxChars', 'Reads aloud', (n) => `up to ${n} letters`, 50),
    el('h2', {}, 'Dictation'), choice('dictation', 'off', 'As heard'), choice('dictation', 'light', 'Tidied by rule'), choice('dictation', 'model', 'By rule, then the model'),
  ]];
}

function thinking() {
  const t = v.thinks;
  return [[
    el('h2', {}, 'Where your words go'), t.local ? line('Thinking: on this PC.') : line('Thinking: ', out(t.with), '. Your words go to it.'),
    ...v.parts.map((p) => (p.here ? line(`${p.label}: on this PC.`) : line(`${p.label}: `, out('outside this PC \u00b7 may cost'), p.key ? ` \u00b7 ${p.key === 'found' ? 'Key found' : 'No key'}` : ''))),
    el('h2', {}, 'Thinks with'),
    // (not signed in: the word that cures it is a line of its own under the red sentence, not where a status word stands)
    ...(t.signed === 'no' ? [plain(t.with, '', `Not signed in: it cannot answer.${t.needs ? ` It needs ${t.needs}.` : ''}`, true),
      ...(t.canSign ? [el('p', { className: `doors${mark('signin')}` }, door('Sign in', () => { signing = true; press('signin'); }), ...why('signin'))] : []),
      ...(signing && no?.id !== 'signin' ? [fine('Its own window is opening. Finish there.')] : [])] : [plain(t.with, t.signed === 'yes' ? 'signed in' : '')]),
    plain('Everything on this PC', t.local ? 'on' : 'off', t.model ? `Model on this PC: ${t.model}` : ''),
    fine('Where your words go changes only by your own hand.'), ...how('thinks', FILE),
  ], [
    // (how hard it thinks is read by one program only: with another the choice is not there)
    ...(v.effort ? [el('h2', {}, 'How hard it thinks'), choice('effort', 'low', 'Low'), choice('effort', 'medium', 'Medium'), choice('effort', 'high', 'High'), fine('Counts from its next fresh start.')] : []),
    el('h2', {}, 'Fresh start'), el('p', { className: `doors${mark('restart')}` }, door('Start it afresh', () => press('restart')), ...why('restart')), fine('It forgets this conversation and starts again.'),
  ]];
}

function byItself() {
  const s = v.set, q = s.quiet, left = typeof q === 'number', watch = s.messageWatch !== false;       // (looking for messages: only while an app that is on watches for them)
  const rest = (value, on, title) => tick('radio', `quiet:${value}`, on, title, on && left ? `${q} min left` : '', value);
  return [[
    el('h2', {}, 'What it may say unasked'), measure('nudgesPerDay', 'May bring up', (n) => (n ? `${many(n, 'thing')} a day` : 'nothing'), 1), fine('Your own reminders are never counted.'),
    light('offers', 'Offers help'), light('colleague', 'Remarks like a colleague'), v.anyHour ? plain('Briefing by itself when you arrive', 'at any hour', 'It offers one whenever you arrive. Set by your own hand, in the file.') : light('autoBriefing', 'Briefing by itself when you arrive', s.autoBriefing ? '' : 'Off: it offers one'),
    light('homecoming', 'Welcome back after a long break'), light('closeDay', 'Closes the day with you'), light('getReady', 'Gets things ready before an event'), light('updateNotice', 'Says when there is a new version'),
    el('h2', {}, 'Quiet for now'), el('div', { className: 'row' }, rest('off', q === 'off', 'Off'), rest('30', left && q <= 30, '30 min'), rest('60', left && q > 30, '1 hour'), rest('until', q === 'until', 'Until I say')),
  ], [
    el('h2', {}, 'This PC tells you'), light('notice', 'A word when something happens on this PC'),
    el('div', { className: 'kinds' }, ...Object.entries(KINDS).map(([kind, title]) => { const on = !s.noticeOff.includes(kind); return tick('checkbox', `noticeOff:${kind}`, on, title, '', on ? [...s.noticeOff, kind] : s.noticeOff.filter((x) => x !== kind), ' sm'); })),
    measure('idleAfter', 'Goes idle after', (n) => (n === 0 ? 'never' : mins(n)), 5),
    measure('dailyBudget', 'Unasked work', (n) => (typeof n !== 'number' ? 'worked out by itself' : n === 0 ? 'no limit' : `up to $${n.toFixed(2)} a day`), .25, false, 1),
    ...(v.watches ? [tick('checkbox', 'messageWatch', watch, 'Looks for new messages', '', watch ? false : 20), ...(watch ? [measure('messageWatch', 'Looks every', mins, 10)] : [])] : []),
  ]];
}

// what runs by itself (engine/run/runs.js): when, when it last did, a light for on and off, and Erase, which asks once more
function lastRan(r) {
  if (r.now) return 'running now';
  if (!r.last) return r.note;
  const [days, , clock] = dayOf(r.last / 1000);
  return [`last ran ${days === 0 ? '' : days === -1 ? 'yesterday ' : `${-days} days ago, `}${clock}`, r.note].filter(Boolean).join(' \u00b7 ');
}
function routines() {
  const HOW = { less: 'Less often', more: 'More often', earlier: 'Earlier', later: 'Later' }, open = (id) => () => { if (!unfolded.delete(id)) unfolded.add(id); draw(); };
  const one = (r) => { const id = `run:${r.id}`, when = `when:${r.id}`, sure = unfolded.has(id), fold1 = () => { if (!unfolded.delete(id)) unfolded.add(id); draw(); };
    return el('div', { className: `run${r.on && !v.runsOff ? '' : ' rest'}` }, tick('checkbox', id, r.on, r.name, [r.when, !r.on ? 'switched off' : v.runsOff ? 'waits: everything is off' : lastRan(r)].filter(Boolean).join(' \u00b7 '), { id: r.id, to: r.on ? 'off' : 'on' }),
      ...(sure || !r.can.length ? [] : [el('button', { className: 'to', ariaLabel: `Change when ${r.name} runs`, ariaExpanded: String(unfolded.has(when)), onclick: open(when) }, 'When')]), ...(!r.erase ? [] : sure ? [el('span', { className: 'sure' }, el('button', { className: 'to', ariaLabel: `Erase ${r.name} for good`, onclick: () => { unfolded.delete(id); press(id, { id: r.id, to: 'erase' }); } }, 'Yes, erase'), door('Keep', fold1))]
        : [el('button', { className: 'to', ariaLabel: `Erase ${r.name}`, onclick: fold1 }, 'Erase')]),
      ...(unfolded.has(when) && r.can.length ? [el('span', { className: 'hows' }, ...r.can.map((k) => el('button', { className: 'to', ariaLabel: `${r.name}: ${HOW[k].toLowerCase()}`, onclick: () => press(id, { id: r.id, to: k }) }, HOW[k])))] : [])); };
  const clock = v.runs.filter((r) => r.kind !== 'check'), checks = v.runs.filter((r) => r.kind === 'check'), on = v.runs.filter((r) => r.on).length;
  return [[tick('checkbox', 'run:all', !v.runsOff, 'Everything that runs by itself', v.runsOff ? 'All of it is off. Your own reminders and what you set for one date still come.' : `${on} on, ${v.runs.length - on} off. It runs only while ${v.name} does.`, { id: 'all', to: v.runsOff ? 'on' : 'off' }), el('h2', {}, 'At a set time'), ...clock.map(one), ...(clock.length ? [] : [fine('Nothing.')]), fine(`For a new one or another time, tell ${v.name}.`)],
    [el('h2', {}, 'Small checks'), ...checks.map(one), ...(checks.length ? [] : [fine('Nothing.')]), fine('It also looks after itself while it runs: its health, its own notes, and a clean-up once a week.')]];
}

function apps() {
  const own = v.apps.filter((a) => a.own);
  // one that cannot work here says why and has no light: the app does not switch it on (engine/settings/settingsdesk.js)
  const one = (a) => { const title = a.name.length < 3 ? a.name.toUpperCase() : cap(a.name.replace(/[-_]/g, ' '));       // ("pc" is letters, not a word)
    return a.why && !a.on ? plain(title, 'off', a.why) : tick('checkbox', `app:${a.name}`, a.on, title, [a.about, a.reminds && 'reminds', a.watches && 'watches for messages', a.learnt && `learnt ${when(a.learnt)}`].filter(Boolean).join(' \u00b7 '), { name: a.name, on: !a.on }); };
  return [[el('h2', {}, 'What it can use'), ...v.apps.filter((a) => !a.own).map(one), fine('Press a light to switch an app on or off. It counts from its next fresh start.')],
    [el('h2', {}, 'Learnt on this PC'), ...(own.length ? own.map(one) : [fine('Nothing yet.')]),
      el('p', { className: `doors${mark('teach')}` }, door('Teach it an app', () => press('teach')), ...why('teach')), fine(`${v.name} asks which app, and learns it with you. One at a time.`)]];
}

function safety() {
  const h = v.hand, k = v.kept, word = (x) => (x.on ? 'on' : 'off');
  return [[
    el('h2', {}, 'How it asks'), line('Everyday things never ask. Risky things ask once.'), line('The guard checks every action. It has no off switch.'), line(`Passwords and keys are never shown or typed through ${v.name}.`),
    el('h2', {}, 'What protects you'), ...Object.entries(GUARDS).map(([key, title]) => plain(title, word(h[key]), '', h[key].weak)),
  ], [
    el('h2', {}, 'Kept closed'), plain('Developer mode', word(h.developer), 'Lets it change its own program.', h.developer.weak), plain('Settings of your other AI program used', k.ownSetup ? 'yes' : 'no'),
    plain('Extra start orders', k.startFlags ? String(k.startFlags) : 'none'), plain('Words it need not hide when it shares something', String(k.leftOut)),
    fine('These change only by your own hand, in the file. Not from this screen, and not by voice.'), ...how('safety', FILE),
    el('h2', {}, 'What it may see'), ...narrows('lookAtScreen', 'Looks at your screen when you ask about it'), ...narrows('pointing', 'Understands \u201cthis\u201d and \u201cthat\u201d when you point'),
  ]];
}

const NOW = (p) => (p.idle ? `${v.name} is idle, nearly off until you call it` : p.game ? `a game is in front, ${v.name} keeps out of its way` : p.short ? `the PC is short of memory, ${v.name} keeps light`
  : p.busy ? `the PC is busy, ${v.name} makes room` : `the PC is quiet, ${v.name} uses it freely`);
function pc() {
  const s = v.set, r = facts.reads, h = v.health, away = v.parts.filter((p) => !p.here), here = (what) => !away.some((p) => p.part === what), dim = s.stage ? ' dimmed' : '';
  return [[
    // the health check: what is wrong first, in red, with what to do; then how many checks are well
    el('h2', {}, 'Health'), ...(h ? [...h.wrong.map((x) => plain(x.what, '', [x.why, x.self ? 'It puts this right by itself.' : x.fix].filter(Boolean).map((t) => `${cap(t).replace(/\.$/, '')}.`).join(' '), true)),
      line(h.wrong.length ? `${many(h.well, 'other check')} ${h.well === 1 ? 'is' : 'are'} well.` : `All well. ${many(h.well, 'check')}.`)] : [line('Checking\u2026')]),
    el('p', { className: `doors${mark('check')}` }, door('Check again', () => press('check')), ...why('check')),
    el('h2', {}, 'The screen'), light('stage', 'Show the brain', 'Off leaves the small light and pop-ups. \u201cSettings\u201d in the tray brings it up again.'),
    light('popups', 'Pop-ups when the brain is hidden', '', dim), light('popupSounds', 'With a sound', '', dim), ...(dim ? [fine('Used only while the brain is hidden.')] : []),
    el('h2', {}, 'Use of the PC'), el('div', { className: 'row' }, choice('pcmode', 'auto', 'Automatic'), choice('pcmode', 'low', 'Low power'), choice('pcmode', 'max', 'Full power')),
    ...(v.pc ? [fine(`Now: ${NOW(v.pc)}. Automatic stays light while a game is open.`)] : []),
  ], [
    el('h2', {}, 'What leaves this PC'), ...(v.thinks.local ? [] : [line('Your words go to ', out(v.thinks.with), ', to think.')]), ...(r && r.leaves ? [line('First pages of your papers go to ', out(r.reader), ', for the brain.')] : []),
    line(`Your voice is heard ${here('hearing') ? 'here' : 'outside this PC'}. Replies are spoken ${here('voice') ? 'here' : 'outside this PC'}.`),
    ...away.filter((p) => p.part !== 'hearing' && p.part !== 'voice').map((p) => line(`${p.label}: `, out('outside this PC \u00b7 may cost'))), line('An app that is on reaches its own service.'),
    el('h2', {}, 'About'), line(`Version ${v.version}.${v.update === 'ready' ? ` A new version is ready: tell ${v.name} \u201cupdate yourself\u201d.` : v.update === 'none' ? ' Up to date.' : ''}`), ...how('file', FILE),
  ]];
}
const SHOW = { brain, assistant: () => ({ Talking: talking, Thinking: thinking, 'By itself': byItself, Routines: routines })[sub](), apps, safety, pc };

// ---------- the top: what wants them, and the five words with their answers ----------
function wrong() {
  const { reads: r, plugs: p } = facts, list = [];
  if (r === false || p === false) list.push(['brain', 'your brain is not answering']); else if (r && !r.running) list.push(['brain', 'your brain is not running']);
  for (const x of p ? [...p.plugs.filter((y) => y.wrong).map((y) => `${y.name} ${y.wrong}`), ...p.wrong] : []) list.push(['brain', x]);
  if (!there) list.push(['assistant', `${name()} is not running`]); else if (v && v.thinks.signed === 'no') list.push(['assistant', `${v.name} is not signed in, so it cannot answer`, 'Thinking']);
  // (alone in the sentence it reads "Safety wants you: 3 settings...": "One thing" beside a "3" read as a slip)
  if (there && v && weak()) list.push(['safety', `${many(weak(), 'safety setting')} ${they(weak())} should be`, '', ['Safety wants you: ', `${many(weak(), 'setting')} ${they(weak())} should be`]]);
  if (there && v && v.health && v.health.wrong.length) list.push(['pc', `the health check found ${many(v.health.wrong.length, 'problem')}`]);
  return list;
}
// all is well: who hears them, and when the brain last read (its own counts; without them, the line of the reading as it is)
function well() {
  const { plugs: p, counts: c } = facts, hears = there && v ? `${v.name} ${v.set.wake ? 'hears you' : 'waits for its key'}` : '';
  const read = c && c.last ? `your brain read ${readWhen(c.last)}` : p && p.reads ? `your brain ${p.reads.replace(/\.$/, '').replace(/^L/, 'l')}` : '';
  const said = [hears, read].filter(Boolean).join(', and ');
  return `All is well.${said ? ` ${cap(said)}.` : ''}`;
}
function state(list) {
  if (!list.length) return [well()];
  const jump = ([to, text, at], says = text) => el('button', { className: 'to bad', onclick: () => { if (at) sub = at; visit(to); } }, says);
  if (list.length === 1 && list[0][3]) return [list[0][3][0], jump(list[0], list[0][3][1]), '.'];
  return [list.length === 1 ? 'One thing wants you: ' : `${list.length} things want you: `, ...list.flatMap((x, i) => [...(i ? [', '] : []), jump(x)]), '.'];
}
function answer(id) {
  const r = facts.reads;
  if (id === 'brain') return r === false ? 'Not answering.' : !r ? WAIT : `${r.barred && r.mode !== 'off' ? 'Does not read now.' : r.mode === 'nightly' ? 'Reads your documents every night.' : r.mode === 'once' ? 'Has read the documents you let it.' : 'Reads nothing by itself.'}${r.running ? '' : ' Not running.'}`;
  if (!v) return there ? WAIT : id === 'assistant' ? `${name()} is not running.` : `Shows when ${name()} runs.`;
  if (id === 'assistant') return `${v.name}. ${TALK[v.set.talk]}. Thinks with ${v.thinks.with}.${v.thinks.signed === 'no' ? ' Not signed in.' : ''}`;
  if (id === 'apps') { const on = v.apps.filter((a) => a.on).length; return `${on} on, ${v.apps.length - on} off.`; }
  if (id === 'safety') return weak() ? `${many(weak(), 'setting')} ${they(weak())} should be.` : 'All as it should be.';
  const h = v.health; return !h ? 'Checking\u2026' : h.wrong.length ? `${h.wrong[0].what}: ${h.wrong[0].why.replace(/\.$/, '')}.` : `All well. ${many(h.well, 'check')}.`;
}

function draw() {
  if (!w) return; const keys = () => [...w.in.querySelectorAll('button'), ...w.in.querySelectorAll('input')], at = w.in.scrollTop, focus = keys().indexOf(document.activeElement), list = wrong();
  const word = (id) => el('button', { className: `word${id === part ? ' on' : ''}${list.some(([to]) => to === id) ? ' bad' : ''}`, k: PARTS[id][1], ariaCurrent: String(id === part), onclick: () => visit(id) }, el('i'), el('span', {}, PARTS[id][0], el('small', {}, answer(id))));
  const cols = v || part === 'brain' ? SHOW[part]() : [there ? [line(WAIT)] : [wrongly(`${name()} is not running.`), fine('Its settings show when it runs.')]];
  // the brain came up for this window: the way back, as a line of its own with the word that does it
  const way = raised ? [el('p', { className: `line way${mark('putaway')}` }, BACK[raised][0], door('Put it away again', () => press('putaway')), BACK[raised][1], ...why('putaway'))] : [];
  const subs = part === 'assistant' && v ? [el('p', { className: 'subs', role: 'tablist' }, ...SUBS.map((s) => el('button', { className: s === sub ? 'at' : '', role: 'tab', ariaSelected: String(s === sub), onclick: () => { sub = s; draw(); } }, s)))] : [];
  w.in.replaceChildren(el('h1', {}, 'Settings'), el('p', { className: 'now', role: 'status' }, ...state(list)), ...(!there ? [el('p', { className: 'line way' }, START)] : []), ...way,
    el('div', { className: 'parts' }, el('nav', {}, ...Object.keys(PARTS).map(word)), el('div', { className: 'part' }, el('h3', {}, PARTS[part][0]), ...subs, el('div', { className: 'two' }, ...cols.map((c) => el('div', {}, ...c))))));
  if (w.part && w.part !== part + sub) fore(w.in.querySelector('.part')); w.part = part + sub;
  w.in.scrollTop = at; if (focus >= 0) keys()[focus]?.focus({ preventScroll: true });
}
