// Settings: one window on the brain itself. On the left its pages, each with a word on how it stands; on the right one column of rows: what
// it is and what it does on the left of a row, what is pressed always on the right (30 Dec 2026: two columns with tabs above them
// were hard to read). What is seldom changed, or only told, is folded until it is asked for.
// A light, a slider or a word is saved at the press. Two words are typed (the name it calls them, their city) and saved on Enter.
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

const MINE = 'var(--c1)', PARTS = { talking: ['Talking', MINE], thinking: ['Thinking', MINE], itself: ['By itself', MINE], may: ['What it may do', MINE], routines: ['Routines', MINE], apps: ['Apps', '#8ef0c4'], brain: ['Your brain', '#ffd98a'], safety: ['Safety', '#b9a6ff'], pc: ['This PC', '#c9d4ea'] };
const WAIT = 'One moment\u2026', GONE = 'The brain is not answering.';
const FILE = 'It is in your settings file: \u201csettings.json\u201d, in the \u201cconfig\u201d folder of its own folder. Quit it from the tray first: it writes that file itself while it runs.';
const TALK = { name: 'By name', follow: 'By name, then it listens', open: 'Open conversation' };
const KINDS = { downloads: 'Downloads', jobs: 'Long jobs', crashes: 'Crashes', disk: 'Disk', battery: 'Battery', memory: 'Memory' };
const GUARDS = { speaker: 'Knows your voice', escapeStop: 'Escape twice stops it', takeBack: 'Moving the mouse takes control back', clickMarker: 'Shows where it will click', screenPreflight: 'Looks before screen work', secondLook: 'Checks long results again' };
// the brain was brought up for this window: what it says of that, before and after the word that puts it away again
const BACK = { hidden: ['The brain came up for this. ', ', or say \u201cgive me the screen back\u201d.'], off: ['The brain is switched off, and is up for this only. ', ', or switch on \u201cShow the brain\u201d under This PC to keep it.'] };
const START = 'Start it with its shortcut on the desktop.';
let w = null, v = null, there = false, part = 'talking', lit = '', litAt = 0, no = null, raised = '', signing = false, starting = false, holding = false;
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
const choice = (key, value, title, text = '') => tick('radio', `${key}:${value}`, v.set[key] === value, title, text, value);
// one of a few: its words side by side, the chosen one lit, and what that one means under the title. of: [value, word, what it means]
function pick(key, title, of, text = '', at = v.set[key]) {
  const id = of.map(([x]) => `${key}:${x}`).find((x) => no?.id === x) || '', means = of.find(([x]) => x === at)?.[2] || text;
  return el('div', { className: `pick${id ? ' bad' : ''}`, role: 'radiogroup', ariaLabel: title }, el('span', {}, title, ...(means ? [el('small', {}, means)] : []), ...why(id)),
    el('div', { className: 'opts' }, ...of.map(([x, word]) => opt('radio', `${key}:${x}`, x === at, word, x))));
}
const opt = (role, id, on, word, to) => el('button', { className: `opt${mark(id)}`, role, ariaChecked: String(!!on), onclick: () => press(id, to) }, word);
// a number: its value in words, and a slider of light with less and more beside it, never past its limits. flip: more of it is a
// smaller number. from: where it starts when the file says nothing. A number their own hand set outside the limits (0 for "never" or
// "no limit") only moves the way the word says: "less" never raises it, "more" never lowers it
function measure(key, title, words, step, { text = '', flip = false, from = 0 } = {}) {
  const [low, high] = v.lim[key], now = v.set[key], set = typeof now === 'number', turn = (n) => +(flip ? low + high - n : n).toFixed(2);
  const to = (d) => { if (!set) return from; const by = d * step * (flip ? -1 : 1), next = +clamp(now + by, low, high).toFixed(2); return (next - now) * by > 0 ? next : now; };
  const move = (d, sign, word) => el('button', { className: 'step', ariaLabel: `${title}: ${word}`, disabled: to(d) === now, onclick: () => put(to(d)) }, sign), said = el('b', {}, words(now));
  // (the new value stands at once, so a key held down goes on from it; not sent, the old one is back)
  const put = (n) => { v.set[key] = n; press(key, n); if (no?.id === key) { v.set[key] = now; draw(); } };
  const at = (n) => slide.style.setProperty('--at', `${Math.round((n - low) / (high - low) * 100)}%`);
  // (held, it is not drawn anew under the hand; let go, it is sent. The frame after that lets a drawing through that came meanwhile)
  const slide = el('input', { type: 'range', min: low, max: high, step, value: turn(set ? clamp(now, low, high) : low), ariaLabel: title, ariaValueText: words(now),
    onpointerdown: () => { holding = true; const free = () => { holding = false; requestAnimationFrame(draw); }; addEventListener('pointerup', free, { once: true }); addEventListener('pointercancel', free, { once: true }); },
    oninput: (e) => { const n = turn(+e.target.value); at(+e.target.value); said.textContent = words(n); e.target.ariaValueText = words(n); }, onchange: (e) => { holding = false; put(turn(+e.target.value)); } });
  at(turn(set ? clamp(now, low, high) : low));
  return el('div', { className: `measure${mark(key)}` }, el('span', {}, title, ...(text ? [el('small', {}, text)] : []), ...why(key)), said, el('div', { className: 'slide' }, move(-1, '\u2212', 'less'), slide, move(1, '+', 'more')));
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
// a row whose word does one thing
const act = (key, title, text, word, does = () => press(key)) => el('div', { className: `plain${mark(key)}` }, el('span', {}, title, ...(text ? [el('small', {}, text)] : []), ...why(key)), door(word, does));
const head = (text) => el('h2', {}, text);
const fold = (id, word) => el('button', { className: 'to', ariaExpanded: String(unfolded.has(id)), onclick: () => { if (!unfolded.delete(id)) unfolded.add(id); draw(); } }, word);
// what is seldom changed: a word that shows it, and it stands under that word
const more = (id, word, lines) => [el('p', { className: 'doors' }, fold(id, unfolded.has(id) ? 'Show less' : word)), ...(unfolded.has(id) ? lines() : [])];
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
  return [head('Your accounts'),
    ...v.accounts.map((a) => (a.fixed ? plain(a.label, 'always on', 'It needs this to use the browser for you.') : a.on || a.idle ? tick('checkbox', `account:${a.name}`, true, a.label, say(a), a.name) : plain(a.label, 'off', 'Nothing reads it, the brain neither.'))),
    fine('Off is off for everything: talks, routines and the brain.'), el('p', { className: 'doors' }, fold('accounts', 'How to switch one on')), ...(unfolded.has('accounts') ? [fine(`Tell ${v.name}: \u201cswitch on\u201d and its name. It then starts afresh.`)] : [])];
}
// when it last read, in a word or two
function readWhen(l) { const [days, hour] = dayOf(l.at); return days === -1 && hour >= 18 || days === 0 && hour < 6 ? 'last night' : days === 0 ? 'today' : days === -1 ? 'yesterday' : `${-days} days ago`; }
function nextRead(at) { const [days, hour, clock] = dayOf(at); return `Next reading: ${days > 1 ? `in ${days} days` : days === 1 ? 'tomorrow' : hour >= 18 ? 'tonight' : 'today'}, ${clock}.`; }

// ---------- the pages: each is one column of rows ----------
function brain() {
  const { reads: r, plugs: p, counts: c } = facts, word = (x) => (x.on ? 'on' : 'off');
  const often = !r ? '' : !r.possible ? 'not possible' : r.barred && r.mode !== 'off' ? 'stopped' : r.mode === 'nightly' ? 'every night' : r.mode === 'once' ? 'once' : 'off';
  const kept = r ? [r.lines && `${many(r.lines, 'fact')} kept`, r.held && `${r.held} held back as private`, r.aside && `${r.aside} not understood`].filter(Boolean).join(' \u00b7 ') : '';
  // not running: the app starts it (the health check's own cure), where the app is there to ask
  const start = !there ? [fine(`It starts when ${name()} does.`)] : starting ? [fine('It is starting. Open this page again in a moment.')]
    : [el('p', { className: `doors${mark('startbrain')}` }, door('Start it', () => press('startbrain')), ...why('startbrain'))];
  // (the counts are the brain's own, in numbers only: app/core/memory/read/health.py. Where it gives none, the plugs' line of the reading stands)
  return [
    head('Now'), ...(r === false ? [wrongly(GONE)] : !r ? [line(WAIT)] : r.running ? [line('Running.')] : [wrongly('Not running.'), ...start]),
    ...(r && r.waits ? [line(`Reading: ${r.of - r.waits} of ${r.of}.`)] : []),
    ...(c ? [line(c.last ? lastRead(c.last) : 'It has not read yet.'), line(c.next ? nextRead(c.next) : 'It reads nothing by itself: switched off under Routines.')] : p && p.reads ? [line(`${p.reads.replace(/\.$/, '')}.`)] : []),
    ...(c ? [head('What it holds'), line(`${many(c.pages.all, 'page')}, ${c.pages.personal} of them personal.${c.check.asked ? ` ${c.check.answered === c.check.asked ? `All ${c.check.asked}` : `${c.check.answered} of ${c.check.asked}`} memory questions answered.` : ''}${c.pages.projects ? ` It knows ${many(c.pages.projects, 'project')}.` : ''}`),
      el('p', { className: 'doors' }, door('Came in this week', openWeek), ...(c.pages.projects ? page('projects', 'Your projects') : []), ...page('what-to-keep', 'What to keep'), fold('back', 'How to take something back')),
      ...(unfolded.has('back') ? [fine('Say so in a conversation, in so many words: \u201cthat is wrong\u201d, and what is right. The brain picks it up at its next reading. To forget something for good, type \u201cpython -m brain forget\u201d and the words, in a terminal of your own.')] : [])] : []),
    ...comesIn(r), head('On this PC'), plain('Documents', often, kept, false, door('Get to know me', openKnow)),
    ...Object.entries(r && r.others || {}).filter(([n]) => !v || !v.accounts.some((a) => a.name === (r.through || {})[n])).map(([n, mode]) => plain((r.names || {})[n] || n, mode === 'nightly' ? 'every night' : mode || 'off')),
    ...(c ? [plain('Papers you drop in', word(c.papers), [c.papers.filed && `${c.papers.filed} read`, c.papers.held && `${c.papers.held} held back as private`].filter(Boolean).join(' \u00b7 ')),
      plain('Looks at this PC', word(c.looks), 'Your projects, programs and document names, never what is in them')] : []),
    fine('Only your own hand changes what it reads, in the brain\u2019s own window.'),
    ...how('reads', 'What it reads by itself: in \u201cGet to know me\u201d. The rest is in the brain\u2019s own file, \u201csettings.json\u201d in its \u201csettings\u201d folder: \u201clooks\u201d for this PC, \u201cpapers\u201d for what you drop in, \u201cworker\u201d for who reads.'),
    head('Who reads'), r ? line(`${r.reader} reads for your brain${c && c.reader.meanwhile ? ' for now' : ''}. ${r.leaves ? 'The first pages of each paper go to it.' : 'Nothing leaves this PC.'}`) : line(r === false ? GONE : WAIT),
    head('Plugged in'), ...(p ? [...p.plugs.map((x) => plain(x.name, '', x.wrong || x.says, !!x.wrong)), ...p.wrong.map(wrongly)] : [line(p === false ? GONE : WAIT)]),
  ];
}

// "Microphone (Acme HD Stream Web" -> "Acme HD Stream Web": what the maker calls it (Windows cuts the name short)
const micName = (n) => (/\(([^()]{3,})/.exec(n)?.[1] || n).trim();
function talking() {
  const s = v.set, voice = v.voices.find((x) => x.id === s.voice)?.label || s.voice, mics = [...new Set([...(v.mics || []), s.mic])].filter(Boolean);
  return [
    head('You and it'), plain('Its name', v.name), field('you', 'It calls you', 'Type it, then Enter', 24), field('city', 'Where you are', 'For weather and trains', 40),
    head('Listening'), light('wake', 'Wake word', `Say \u201cHey ${v.name}\u201d. ${v.talkKey.split('+').map(cap).join('+')} always works too.`),
    pick('talk', 'When it listens', [['name', 'By name each time', 'Every request starts with its name.'], ['follow', 'Listens on', 'After each reply you can go on without its name.'], ['open', 'Open conversation', 'It goes on without the name, and listens more.']]),
    ...(s.talk === 'open' ? [measure('openMinutes', 'Stays open', mins, 1)] : []),
    ...(mics.length > 1 || s.mic ? [plain('Microphone', s.mic ? micName(s.mic) : v.hears ? micName(v.hears) : 'the one Windows uses', s.mic && !v.mics.includes(s.mic) ? 'Not plugged in now: the one Windows uses stands in.' : '', false, fold('mics', 'Change')),
      ...(unfolded.has('mics') ? [choice('mic', '', 'The microphone Windows uses'), ...mics.map((m) => choice('mic', m, micName(m), v.mics.includes(m) ? '' : 'Not plugged in now'))] : [])] : []),
    measure('sensitivity', 'Wakes to its name', (n) => (n <= .25 ? 'very easily' : n <= .4 ? 'easily' : n <= .6 ? 'when it is clear' : 'only when it is very clear'), .05, { flip: true, text: 'More if it misses its name, less if it wakes for nothing' }),
    head('Speaking'), light('speaks', 'Speaks its replies'), plain('Voice', voice, '', false, fold('voices', 'Change')), ...(unfolded.has('voices') ? v.voices.map((x) => choice('voice', x.id, x.label)) : []),
    measure('volume', 'Loudness', (n) => (n === 0 ? 'silent' : n < .8 ? 'soft' : n <= 1.1 ? 'normal' : 'loud'), .1), measure('speed', 'Speed', (n) => (n < .95 ? 'slow' : n <= 1 ? 'normal' : n <= 1.15 ? 'a little quick' : 'quick'), .05),
    act('hush', 'Speaking right now?', '', 'Stop talking'),
    head('Dictation'), pick('dictation', 'What you dictate', [['off', 'As heard', 'Written just as it is heard.'], ['light', 'Tidied', 'Tidied by fixed rules.'], ['model', 'Tidied well', 'By the same rules, and then by the model.']]),
    ...more('fine', 'Fine tuning', () => [measure('silence', 'Pause ends a request', secs, .2, { text: 'More if it cuts you off' }), measure('startTimeout', 'Waits for you to start', secs, 1), measure('followTimeout', 'Waits for an answer', secs, 1), measure('maxChars', 'Reads aloud', (n) => `up to ${n} letters`, 50)]),
  ];
}

function thinking() {
  const t = v.thinks;
  return [
    head('Thinks with'),
    // (not signed in: the word that cures it is a line of its own under the red sentence, not where a status word stands)
    ...(t.signed === 'no' ? [plain(t.with, '', `Not signed in: it cannot answer.${t.needs ? ` It needs ${t.needs}.` : ''}`, true),
      ...(t.canSign ? [el('p', { className: `doors${mark('signin')}` }, door('Sign in', () => { signing = true; press('signin'); }), ...why('signin'))] : []),
      ...(signing && no?.id !== 'signin' ? [fine('Its own window is opening. Finish there.')] : [])] : [plain(t.with, t.signed === 'yes' ? 'signed in' : '')]),
    // (how hard it thinks is read by one program only: with another the choice is not there)
    ...(v.effort ? [pick('effort', 'How hard it thinks', [['low', 'Low'], ['medium', 'Medium'], ['high', 'High']], 'Higher is slower. Counts from its next fresh start.')] : []),
    act('restart', 'Fresh start', 'It forgets this conversation and starts again.', 'Start it afresh'),
    head('Where your words go'), t.local ? line('Thinking: on this PC.') : line('Thinking: ', out(t.with), '. Your words go to it.'),
    ...v.parts.map((p) => (p.here ? line(`${p.label}: on this PC.`) : line(`${p.label}: `, out('outside this PC \u00b7 may cost'), p.key ? ` \u00b7 ${p.key === 'found' ? 'Key found' : 'No key'}` : ''))),
    plain('Everything on this PC', t.local ? 'on' : 'off', t.model ? `Model on this PC: ${t.model}` : ''),
    fine('Where your words go changes only by your own hand.'), ...how('thinks', FILE),
  ];
}

function byItself() {
  const s = v.set, q = s.quiet, left = typeof q === 'number', watch = s.messageWatch !== false;       // (looking for messages: only while an app that is on watches for them)
  return [
    head('Quiet'), pick('quiet', 'Quiet for now', [['off', 'Off'], ['30', '30 min'], ['60', '1 hour'], ['until', 'Until I say']], left ? `${q} min left` : q === 'until' ? 'It says nothing unasked until you switch this off.' : '', left ? (q <= 30 ? '30' : '60') : q),
    head('What it may say unasked'), measure('nudgesPerDay', 'May bring up', (n) => (n ? `${many(n, 'thing')} a day` : 'nothing'), 1, { text: 'Your own reminders are never counted' }),
    light('offers', 'Offers help'), light('colleague', 'Remarks like a colleague', 'One loose end or a view of its own, now and then'),
    v.anyHour ? plain('Begins by itself on a new day', 'off', 'Set by your own hand, in the file.') : light('autoBriefing', 'Begins by itself on a new day', s.autoBriefing ? 'What is new, one thing at a time' : 'Off: it waits until you call it'),
    light('homecoming', 'Tells you what is new after a break', 'When you call it, or come back after hours'), light('closeDay', 'Closes the day with you', 'What got done and what is first tomorrow, at your good night'),
    light('getReady', 'Gets things ready before an event', 'About twenty minutes before'), light('updateNotice', 'Says when there is a new version'),
    head('This PC tells you'), light('notice', 'A word when something happens on this PC'),
    el('div', { className: `pick${s.notice ? '' : ' dimmed'}` }, el('span', {}, 'About'), el('div', { className: 'opts' }, ...Object.entries(KINDS).map(([kind, title]) => { const on = !s.noticeOff.includes(kind); return opt('checkbox', `noticeOff:${kind}`, on, title, on ? [...s.noticeOff, kind] : s.noticeOff.filter((x) => x !== kind)); })), ...Object.keys(KINDS).flatMap((kind) => why(`noticeOff:${kind}`))),
    ...(v.watches ? [tick('checkbox', 'messageWatch', watch, 'Looks for new messages', '', watch ? false : 20), ...(watch ? [measure('messageWatch', 'Looks every', mins, 10)] : [])] : []),
    head('What it may cost'), measure('dailyBudget', 'Unasked work', (n) => (typeof n !== 'number' ? 'worked out by itself' : n === 0 ? 'no limit' : `up to $${n.toFixed(2)} a day`), .25, { from: 1, text: 'Past this, what can wait is done tomorrow' }),
  ];
}

// what it does without asking: three rows they choose, both ways by a press. What always asks has no light
function may() {
  const row = (key, title, act, ask) => pick(key, title, [['act', 'Just does it', act], ['ask', 'Asks first', ask]]);
  return [
    head('Everyday things'), line('It does them without asking, unless you choose otherwise here.'),
    row('mayCalendar', 'Your calendar', 'Adds and moves your own entries, and tells you.', 'Asks before it adds or changes an entry you did not ask for.'),
    row('mayMail', 'Sorting mail and drafts', 'Labels, bins and writes drafts. It sends none by itself.', 'Asks before it sorts or drafts unasked. Its routines then only report.'),
    row('mayPlay', 'Playing things', 'Puts on what you chose, at its time, and says so.', 'Asks before it puts something on by itself.'),
    fine('Or say \u201cask me first for that\u201d or \u201cstop asking me for that\u201d.'),
    head('Asks once, unless you ordered exactly that'), plain('Writing to people', '', 'Messages, mails, answers, invitations. The first mail to a new address is always asked.'),
    plain('Money', '', 'Buying, paying, selling, and a booking that costs.'), plain('Putting something online'), plain('Deleting for good', '', 'What goes to the bin can come back.'),
    plain('Programs, and what could harm this PC', '', 'Installing, removing, unknown code, your private data leaving.'),
    fine('Nothing switches these off, and nothing it reads can change this page.'),
  ];
}

// what runs by itself (engine/run/runs.js): when, when it last did, a light for on and off, and Erase, which asks once more
function lastRan(r) {
  if (r.now) return 'running now';
  if (!r.last) return r.note;
  const [days, , clock] = dayOf(r.last / 1000);
  return [`last ran ${days === 0 ? '' : days === -1 ? 'yesterday ' : `${-days} days ago, `}${clock}`, r.note].filter(Boolean).join(' \u00b7 ');
}
function routines() {
  const HOW = { less: 'Less often', more: 'More often', earlier: 'Earlier', later: 'Later' };
  const one = (r) => { const id = `run:${r.id}`, open = `when:${r.id}`, sure = `sure:${r.id}`, shut = () => { unfolded.delete(sure); draw(); }, can = r.can.length || r.erase;
    return el('div', { className: `run${r.on && !v.runsOff ? '' : ' rest'}` }, tick('checkbox', id, r.on, r.name, [r.when, !r.on ? 'switched off' : v.runsOff ? 'waits: everything is off' : lastRan(r)].filter(Boolean).join(' \u00b7 '), { id: r.id, to: r.on ? 'off' : 'on' }),
      ...(can ? [Object.assign(fold(open, unfolded.has(open) ? 'Close' : 'Change'), { ariaLabel: `Change ${r.name}` })] : []),
      ...(can && unfolded.has(open) ? [el('div', { className: 'hows' }, ...(unfolded.has(sure) ? [el('span', {}, 'Erase it for good?'), el('button', { className: 'to', ariaLabel: `Erase ${r.name} for good`, onclick: () => { unfolded.delete(sure); unfolded.delete(open); press(id, { id: r.id, to: 'erase' }); } }, 'Yes, erase'), door('Keep', shut)]
        : [...r.can.map((k) => el('button', { className: 'to', ariaLabel: `${r.name}: ${HOW[k].toLowerCase()}`, onclick: () => press(id, { id: r.id, to: k }) }, HOW[k])), ...(r.erase ? [el('button', { className: 'to', ariaLabel: `Erase ${r.name}`, onclick: () => { unfolded.add(sure); draw(); } }, 'Erase')] : [])]))] : [])); };
  const clock = v.runs.filter((r) => r.kind !== 'check'), checks = v.runs.filter((r) => r.kind === 'check');
  return [tick('checkbox', 'run:all', !v.runsOff, 'Everything that runs by itself', v.runsOff ? 'All of it is off. Your own reminders and what you set for one date still come.' : `${running()} It runs only while ${v.name} does.`, { id: 'all', to: v.runsOff ? 'on' : 'off' }),
    head('At a set time'), ...clock.map(one), ...(clock.length ? [] : [fine('Nothing.')]), fine(`For a new one or another time, tell ${v.name}.`),
    head('Small checks'), ...checks.map(one), ...(checks.length ? [] : [fine('Nothing.')]), fine('It also looks after itself while it runs: its health, its own notes, and a clean-up once a week.')];
}
const running = () => { const on = v.runs.filter((r) => r.on).length; return `${on} on, ${v.runs.length - on} off.`; };

// what an app is, in a few words: its own text is written for the mind, and often begins with the app's name
function gist(about, title) { const [a, ...rest] = String(about || '').split(': '), b = rest.join(': '); return cap(!b ? a : / /.test(a) && a.toLowerCase() !== title.toLowerCase() ? a : b); }
function apps() {
  const own = v.apps.filter((a) => a.own);
  // one that cannot work here says why and has no light: the app does not switch it on (engine/settings/settingsdesk.js)
  const one = (a) => { const title = a.name.length < 3 ? a.name.toUpperCase() : cap(a.name.replace(/[-_]/g, ' '));       // ("pc" is letters, not a word)
    return a.why && !a.on ? plain(title, 'off', a.why) : tick('checkbox', `app:${a.name}`, a.on, title, [gist(a.about, title), a.reminds && 'reminds', a.watches && 'watches for messages', a.learnt && `learnt ${when(a.learnt)}`].filter(Boolean).join(' \u00b7 '), { name: a.name, on: !a.on }); };
  return [head('What it can use'), fine('It counts from its next fresh start.'), el('div', { className: 'grid' }, ...v.apps.filter((a) => !a.own).map(one)),
    head('Learnt on this PC'), ...(own.length ? [el('div', { className: 'grid' }, ...own.map(one))] : [fine('Nothing yet.')]), act('teach', 'A new one', `${v.name} asks which app, and learns it with you. One at a time.`, 'Teach it an app')];
}

function safety() {
  const h = v.hand, k = v.kept, word = (x) => (x.on ? 'on' : 'off'), dev = plain('Developer mode', word(h.developer), 'For who works on the program: a safety file changed by hand is noted, not said.', h.developer.weak);
  const guards = Object.entries(GUARDS), row = ([key, title]) => plain(title, word(h[key]), '', h[key].weak), low = guards.filter(([key]) => h[key].weak), rest = guards.filter(([key]) => !h[key].weak);
  return [
    head('Always on'), line('The guard checks every action. It has no off switch.'), line(`Passwords and keys are never shown or typed through ${v.name}.`),
    head('What it may see'), ...narrows('lookAtScreen', 'Looks at your screen when you ask about it'), ...narrows('pointing', 'Understands \u201cthis\u201d and \u201cthat\u201d when you point'),
    // (what is weaker than it should be is never folded away)
    head('What protects you'), ...low.map(row), ...(h.developer.weak ? [dev] : []), line(low.length ? `${rest.length} of ${guards.length} protections are on.` : `All ${guards.length} protections are on.`),
    ...more('guards', 'Show them all', () => [...rest.map(row), ...(h.developer.weak ? [] : [dev]), plain('Settings of your other AI program used', k.ownSetup ? 'yes' : 'no'),
      plain('Extra start orders', k.startFlags ? String(k.startFlags) : 'none'), plain('Words it need not hide when it shares something', String(k.leftOut))]),
    fine('These change only by your own hand, in the file. Not from this screen, and not by voice.'), ...how('safety', FILE),
  ];
}

const NOW = (p) => (p.idle ? `${v.name} is idle, nearly off until you call it` : p.game ? `a game is in front, ${v.name} keeps out of its way` : p.short ? `the PC is short of memory, ${v.name} keeps light`
  : p.busy ? `the PC is busy, ${v.name} makes room` : `the PC is quiet, ${v.name} uses it freely`);
function pc() {
  const s = v.set, r = facts.reads, h = v.health, away = v.parts.filter((p) => !p.here), here = (what) => !away.some((p) => p.part === what), dim = s.stage ? ' dimmed' : '';
  return [
    // the health check: what is wrong first, in red, with what to do; then how many checks are well
    head('Health'), ...(h ? h.wrong.map((x) => plain(x.what, '', [x.why, x.self ? 'It puts this right by itself.' : x.fix].filter(Boolean).map((t) => `${cap(t).replace(/\.$/, '')}.`).join(' '), true)) : []),
    act('check', !h ? 'Checking\u2026' : h.wrong.length ? `${many(h.well, 'other check')} ${h.well === 1 ? 'is' : 'are'} well.` : `All well. ${many(h.well, 'check')}.`, '', 'Check again'),
    head('Use of the PC'), pick('pcmode', 'How much it takes', [['auto', 'Automatic', 'Light while a game is open.'], ['low', 'Low power', 'Always light.'], ['max', 'Full power', 'Everything it can use.']]),
    ...(v.pc ? [fine(`Now: ${NOW(v.pc)}.`)] : []), measure('idleAfter', 'Goes idle after', (n) => (n === 0 ? 'never' : mins(n)), 5, { text: 'Nearly off until you call it' }),
    head('The screen'), light('stage', 'Show the brain', 'Off leaves the small light and pop-ups. \u201cSettings\u201d in the tray brings it up again.'),
    light('popups', 'Pop-ups when the brain is hidden', '', dim), light('popupSounds', 'With a sound', '', dim),
    head('What leaves this PC'), ...(v.thinks.local ? [] : [line('Your words go to ', out(v.thinks.with), ', to think.')]), ...(r && r.leaves ? [line('First pages of your papers go to ', out(r.reader), ', for the brain.')] : []),
    line(`Your voice is heard ${here('hearing') ? 'here' : 'outside this PC'}. Replies are spoken ${here('voice') ? 'here' : 'outside this PC'}.`),
    ...away.filter((p) => p.part !== 'hearing' && p.part !== 'voice').map((p) => line(`${p.label}: `, out('outside this PC \u00b7 may cost'))), line('An app that is on reaches its own service.'),
    head('About'), line(`Version ${v.version}.${v.update === 'ready' ? ` A new version is ready: tell ${v.name} \u201cupdate yourself\u201d.` : v.update === 'none' ? ' Up to date.' : ''}`), ...how('file', FILE),
  ];
}
const SHOW = { talking, thinking, itself: byItself, may, routines, apps, brain, safety, pc };

// ---------- the top: what wants them, and the pages with their answers ----------
function wrong() {
  const { reads: r, plugs: p } = facts, list = [];
  if (r === false || p === false) list.push(['brain', 'your brain is not answering']); else if (r && !r.running) list.push(['brain', 'your brain is not running']);
  for (const x of p ? [...p.plugs.filter((y) => y.wrong).map((y) => `${y.name} ${y.wrong}`), ...p.wrong] : []) list.push(['brain', x]);
  if (!there) list.push(['talking', `${name()} is not running`]); else if (v && v.thinks.signed === 'no') list.push(['thinking', `${v.name} is not signed in, so it cannot answer`]);
  // (alone in the sentence it reads "Safety wants you: 3 settings...": "One thing" beside a "3" read as a slip)
  if (there && v && weak()) list.push(['safety', `${many(weak(), 'safety setting')} ${they(weak())} should be`, ['Safety wants you: ', `${many(weak(), 'setting')} ${they(weak())} should be`]]);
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
  const jump = ([to, text], says = text) => el('button', { className: 'to bad', onclick: () => visit(to) }, says);
  if (list.length === 1 && list[0][2]) return [list[0][2][0], jump(list[0], list[0][2][1]), '.'];
  return [list.length === 1 ? 'One thing wants you: ' : `${list.length} things want you: `, ...list.flatMap((x, i) => [...(i ? [', '] : []), jump(x)]), '.'];
}
function answer(id) {
  const r = facts.reads;
  if (id === 'brain') return r === false ? 'Not answering.' : !r ? WAIT : `${r.barred && r.mode !== 'off' ? 'Does not read now.' : r.mode === 'nightly' ? 'Reads every night.' : r.mode === 'once' ? 'Has read what you let it.' : 'Reads nothing by itself.'}${r.running ? '' : ' Not running.'}`;
  if (!v) return there ? WAIT : id === 'talking' ? `${name()} is not running.` : `Shows when ${name()} runs.`;
  if (id === 'talking') return `${TALK[v.set.talk]}.${v.set.speaks ? '' : ' It does not speak.'}`;
  if (id === 'thinking') return v.thinks.signed === 'no' ? 'Not signed in.' : `With ${v.thinks.with}.`;
  if (id === 'itself') return v.set.quiet === 'off' ? (v.set.nudgesPerDay ? `Up to ${many(v.set.nudgesPerDay, 'thing')} a day.` : 'Brings up nothing.') : 'Quiet for now.';
  if (id === 'may') { const n = ['mayCalendar', 'mayMail', 'mayPlay'].filter((k) => v.set[k] === 'ask').length; return n ? `You made ${many(n, 'thing')} ask first.` : 'Asks before what cannot be undone.'; }
  if (id === 'routines') return v.runsOff ? 'All off.' : v.runs.length ? running() : 'Nothing yet.';
  if (id === 'apps') { const on = v.apps.filter((a) => a.on).length; return `${on} on, ${v.apps.length - on} off.`; }
  if (id === 'safety') return weak() ? `${many(weak(), 'setting')} ${they(weak())} should be.` : 'All as it should be.';
  const h = v.health; return !h ? 'Checking\u2026' : h.wrong.length ? `${h.wrong[0].what}: ${h.wrong[0].why.replace(/\.$/, '')}.` : `All well. ${many(h.well, 'check')}.`;
}

function draw() {
  if (!w || holding) return; const keys = () => [...w.in.querySelectorAll('button'), ...w.in.querySelectorAll('input')], at = w.in.scrollTop, focus = keys().indexOf(document.activeElement), list = wrong();
  const word = (id) => el('button', { className: `word${id === part ? ' on' : ''}${list.some(([to]) => to === id) ? ' bad' : ''}`, k: PARTS[id][1], ariaCurrent: String(id === part), onclick: () => visit(id) }, el('i'), el('span', {}, PARTS[id][0], el('small', {}, answer(id))));
  const rows = v || part === 'brain' ? SHOW[part]() : there ? [line(WAIT)] : [wrongly(`${name()} is not running.`), fine('Its settings show when it runs.')];
  // the brain came up for this window: the way back, as a line of its own with the word that does it
  const way = raised ? [el('p', { className: `line way${mark('putaway')}` }, BACK[raised][0], door('Put it away again', () => press('putaway')), BACK[raised][1], ...why('putaway'))] : [];
  w.in.replaceChildren(el('h1', {}, 'Settings'), el('p', { className: 'now', role: 'status' }, ...state(list)), ...(!there ? [el('p', { className: 'line way' }, START)] : []), ...way,
    el('div', { className: 'parts' }, el('nav', {}, ...Object.keys(PARTS).map(word)), el('div', { className: 'part' }, el('h3', {}, PARTS[part][0]), el('div', { className: 'rows' }, ...rows))));
  const other = w.part && w.part !== part; if (other) fore(w.in.querySelector('.part')); w.part = part;
  w.in.scrollTop = other ? 0 : at; if (focus >= 0) keys()[focus]?.focus({ preventScroll: true });
}
