// The catch-up (30 Dec 2026, their words: "when I awake him he should run some checks", "he must know what he checked already",
// "nothing new, no need to say something about him doing checks", "I dont want him to bombard me: like a convo updating me").
// Called by his name or told to wake up after a rest, or when they come back to the PC: he says hello at once, the app looks
// at what came in (new mail, the calendar with its to-dos, his own records, what the abilities have: matches, news), by code
// and in some five seconds, and only what was not told before goes on: all of it on one page, and to his mind as one note, to
// be told one thing at a time. Nothing new: the hello is all. What was told is on disk, so it holds over a restart; it is
// written down only when the note has really gone out. A request of theirs always goes first.
// Offers J.catchUp(how, awayMin, firstToday) -> true when the greeting is his. how: 'called' | 'back' | 'after' (their first words were a request).
'use strict';
const fs = require('fs'), path = require('path');
const { inert } = require('../../core/mind/side');
const { esc } = require('../screen/answerpage');
const noted = require('../../core/engine/guard/outside');

const REST = 60 * 60e3, LOOK = 10e3, TRY = 1000, TRIES = 180, KEEP = 45 * 864e5, MOST = 800;
const MIN = 60e3, SHORT = 10 * MIN;
// lines of homecoming.py that say how things stand: never news by themselves
const STANDS = /^(?:AWAY|STATE|EVENING|RAN AND FOUND NOTHING|NOTHING|ALSO)\b/;
const clean = (t, n) => inert(String(t || '').replace(/[\p{Cf}\p{Cc}<>{}]+/gu, ' '), n);
const today = (d = new Date()) => new Date(d.getTime() - 5 * 3600e3).toLocaleDateString('sv-SE');       // (a night past midnight belongs to the day before)
// What tells one line from another. A new price or a moved appointment is news, so its figures count; "in 3 days", "1 decision" and
// "tomorrow" for what was "Thu" the day before are the same thing seen a day later
const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
const WEEK = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];
function keyOf(line, now = new Date()) {
  const s = String(line).toLowerCase().replace(/^((?:still )?waiting) \([^)]*on their desk[^)]*\)+/, '$1').replace(/\b(?:in |for )?\d+ (?:minutes?|hours?|days?|weeks?)(?: ago| late| left)?\b/g, '')
    .replace(/^((?:coming|due|overdue): .*?)(?:\bon )?\b(?:(yesterday|today|tomorrow)|(sun|mon|tue|wed|thu|fri|sat)(?:[a-z]*day)?|(\d{1,2}) (january|february|march|april|may|june|july|august|september|october|november|december)(?: (\d{4}))?)\b/, (_, before, near, wd, d, month, y) => {
      const on = (days) => new Date(now.getFullYear(), now.getMonth(), now.getDate() + days, 12).toLocaleDateString('sv-SE');
      if (near) return before + on({ yesterday: -1, today: 0, tomorrow: 1 }[near]);
      if (wd) return before + on((WEEK.indexOf(wd) - now.getDay() + 7) % 7);
      const when = new Date(Number(y) || now.getFullYear(), MONTHS.indexOf(month.slice(0, 3)), Number(d), 12);
      if (!y && now - when > 180 * 864e5) when.setFullYear(when.getFullYear() + 1);
      return before + when.toLocaleDateString('sv-SE');
    });
  return s.replace(/\s+/g, ' ').trim().slice(0, 200);
}

// the to-dos of their calendar that are open and theirs alone: { id, text, day, later }. later: its day is still to come, so it is no news,
// but a mail or a word of theirs may settle it ("the lamp is here": its to-do stands on its last day)
function todos(events, now = new Date()) {
  const end = today(new Date(now.getTime() + 5 * 3600e3)), from = today(new Date(now.getTime() + 5 * 3600e3 - 14 * 864e5)), ahead = today(new Date(now.getTime() + 5 * 3600e3 + 21 * 864e5));
  return (events || []).filter((e) => e && e.id && e.status !== 'cancelled' && /^\s*TODO:/i.test(e.summary || '') && !(e.attendees || []).length)
    .map((e) => ({ id: String(e.id).replace(/[^\w@.-]/g, ''), text: clean(String(e.summary).replace(/^\s*TODO:\s*/i, ''), 120), day: String((e.start || {}).date || (e.start || {}).dateTime || '').slice(0, 10) }))
    .filter((e) => e.text && e.day && e.day <= ahead && e.day >= from).sort((a, b) => (a.day < b.day ? -1 : 1))
    .filter((e, i, all) => e.day <= end || all.findIndex((x) => x.text === e.text) === i).slice(0, 25).map((e) => ({ ...e, later: e.day > end }));      // (of one that repeats, the nearest)
}

module.exports = function catchup(J) {
  const L = J.L, FILE = J.P.data('caught-up.json'), HC = path.join(J.P.PRESENCE, 'homecoming.py');
  const state = () => { const v = J.P.readObject(FILE); return v && typeof v === 'object' ? v : {}; };
  // spokeAt: their last words; before: the ones before those ("wake up" is itself a word of theirs, and no reason to think they were there)
  let how0 = '', going = false, spokeAt = lastWords(), before = 0, sent = null, out = null, answered = false, stopped = false, wants = 0, owed = 0, small = '', smallAt = 0, halted = 0, live = null, ready = '', up = null;
  // (over a restart: from the record of what was said)
  function lastWords() {
    for (const d of [0, 1]) {
      try {
        const f = path.join(J.P.RAW, `${new Date(Date.now() - d * 864e5).toLocaleDateString('sv-SE')}.jsonl`);
        const l = fs.readFileSync(f, 'utf8').trim().split('\n').reverse().find((x) => /"role":\s*"user"/.test(x));
        if (l) return Number(JSON.parse(l).t) * 1000 || 0;
      } catch {}
    }
    return 0;
  }
  const rested = () => { const now = Date.now(), sub = J.s.lastSubmit || 0; return now - Math.max(now - spokeAt < 3000 ? before : spokeAt, now - sub < 3000 ? 0 : sub); };
  const greeted = () => Date.now() - (J.s.helloAt || 0) < 10 * MIN;
  // Their first words after a rest: a request is answered, and what came in is told after it. Only a request that went to his
  // mind brings it: not "stop", "good night" or thanks, and not a thing done at once (then it comes after the next one)
  function theirs() {
    const now = Date.now();
    if (now - spokeAt > 3000) before = spokeAt;
    spokeAt = now;
    if (going || !due('after') || rested() < (state().day === today() ? REST : SHORT)) return;
    wants = now;
  }
  const NO_REQUEST = /^\W*(?:(?:ok|okay|alright|right|no|yes|cool|great|perfect|thanks|thank you|never ?mind|not now|later|stop|wait|enough|be quiet)\b[\s,.!]*)+(?:(?:that'?s|that is|it'?s) (?:all|it|fine|ok|okay|enough)\W*)?$/i;
  const { GOODBYE } = require('../ears/ear');
  // ---- it goes on by itself ----
  // (He told one thing, they had nothing to say to it, and that was all they ever heard.)
  // live: he is going through it with them. After a line that asked nothing and that they left standing, the next one comes.
  const GO = '[They said nothing to that, and are still there: the catch-up goes on. The next thing worth hearing from the facts you were given, in passing, THEIR RULES about it first, in at most two short sentences and nothing under them; the one news story most worth knowing comes last. If the last thing they said was a request for something else, or nothing is left: write only a dash.]';
  const GO_Q = '[They said nothing to that: your question is left open. Change nothing for it and do not ask it again; the catch-up goes on with the next thing worth hearing from the facts you were given, THEIR RULES about it first, in at most two short sentences and nothing under them. Nothing left: write only a dash.]';
  const MOST_TURNS = 6, ENDS = /\b(?:thanks|thank you|that(?:'?s| is| will be|'ll be) (?:all|it|enough)(?! right)|enough|stop|not now|later|shut up|be quiet)\b/i;
  // What he told and what they did with it, for his nightly review (the self-improve skill): it learns from it what they want to hear
  const LEARNT = J.P.data('tracking', 'catch-up.jsonl');
  function learnt(then) {
    if (!live || !live.told) return;
    const line = JSON.stringify({ at: new Date().toISOString(), told: live.told.slice(0, 200), then: then.slice(0, 120) }); live.told = '';
    try {
      let was = []; try { was = fs.readFileSync(LEARNT, 'utf8').trim().split('\n').filter(Boolean); } catch {}
      fs.mkdirSync(path.dirname(LEARNT), { recursive: true }); fs.writeFileSync(LEARNT, [...was.slice(-299), line].join('\n') + '\n');
    } catch (e) { J.log(`catch-up: what they made of it could not be kept (${e.code || e.message})`); }
  }
  const pause = setInterval(() => {
    if (live && !live.line && !J.s.turnOpen && !J.s.thinking && Date.now() - live.at > 3 * MIN) live = null;       // (answered by the app itself: over, not waiting for hours)
    if (!live || !live.line) return;
    if (Date.now() - live.at > 3 * MIN || busy() || (J.present && !J.present())) { learnt('(nothing)'); live = null; return; }
    const asked = /\?["')\]]*\s*$/.test(live.line);
    if (spokeAt > live.at || live.n >= MOST_TURNS || !free()) return;
    if (Date.now() - Math.max(live.at, J.speechEndedAt ? J.speechEndedAt() : 0) < (asked ? 15e3 : 3500) || !noted(J.P, 'the catch-up: mail and news')) return;
    learnt('(nothing)'); live.n++; live.line = ''; live.at = Date.now(); live.mine = true;
    J.log(`catch-up: it goes on (${live.n})`);
    J.s.lastSubmit = Date.now();
    J.sendRequest(asked ? GO_Q : GO, { noWait: true });
  }, TRY);
  if (pause.unref) pause.unref();
  // Their own words, as they said them (a cut-in reaches his mind wrapped in a note of the app's, and a bare "thanks" not at all).
  // An answer to what he told keeps it going; thanks, or an order for something else, ends it: the page has the rest
  const ORDER = /^\W*(?:(?:hey|ok|okay|yeah|yes|no|and|so|now|please|by the way)\b\W*)*(?:(?:can|could|would|will) you|i want you to|let'?s|play|open|show|put|turn|set|start|search|look|find|call|send|write|text|remind|dock|launch|switch|mute|pause|book|buy|order|read)\b/i;
  const ITS = /\b(?:remove|tick|delete|cancel|mark|clear|keep|leave|tell|read|show|open|send|book|order)\b.{0,12}\b(?:it|that|them|those|both|this|more)\b/i;
  const dropSmall = () => { if (small) { small = ''; if (J.send) J.send({ t: 'think', on: false }); } };
  function words(said) {
    const t = String(said || '');
    // (while he still looks: "enough" or "good night" calls it off, and any other word takes the place of the "how are you" he holds)
    if (going && t && !SMALL.test(t)) { dropSmall(); if (ENDS.test(t) || GOODBYE.test(t)) halted = Date.now(); }
    if (!live || !t) return;
    learnt(t);
    if (ENDS.test(t) || GOODBYE.test(t) || (ORDER.test(t) && !ITS.test(t))) { live = null; return; }
    Object.assign(live, { mine: true, hushed: false, line: '', last: '', heard: false });
  }
  J.on('heard:passed', words);
  J.on('request', (r) => { const t = String((r && r.raw) || ''); if (r && !r.quiet && t && !/^\s*\[/.test(t)) { words(t); small = ''; } });
  J.on('cancelled', () => { learnt('(stopped him)'); live = null; dropSmall(); halted = Date.now(); });
  // (it was only a noise: he takes his sentence up again, and the catch-up with it)
  J.on('barge:false', () => { if (live && live.hushed) { live.hushed = false; live.line = live.told || ''; } });
  // ("enough", "wait": only his voice is stopped, and no request follows; then nothing more comes by itself)
  J.on('voice:hushed', () => { if (live) { live.line = ''; live.hushed = true; } });
  // "How are you?" in the same breath as his name: the answer is what he has to tell, not small talk now and the news later
  const SMALL = /^\W*(?:(?:hey|hi|hello|good (?:morning|afternoon|evening)|yo)\b[\s,.!]*)?(?:(?:how are you|how(?:'s| is) it going|what'?s (?:up|new|going on)|how(?:'s| is) everything|(?:is there |do you have )?(?:anything|something) new|any(?:thing| news)|what did i miss|did i miss (?:anything|something)|i'?m (?:back|home|here))(?: (?:doing|today|for me|then))*)?\W*$/i;
  J.catchUpTakes = (text) => {
    if (!(going && how0 === 'called') || !SMALL.test(text)) return false;
    if (small) return true;                                       // (asked again while he looks: one answer)
    small = String(text).slice(0, 120); smallAt = Date.now(); if (J.send) J.send({ t: 'think', on: true }); J.log('catch-up: their first words are answered with it'); return true;
  };
  J.catchUpLive = () => !!live && Date.now() - live.at < 3 * MIN;
  // how long he listens after his voice when he asked nothing: short, while there is more to tell
  J.listenFor = () => (going || J.catchUpLive() ? 4 : 0);
  J.on('request', (r) => {
    const t = String((r && r.raw) || '');
    if (!r || r.quiet || /^\s*\[/.test(t) || !wants) return;
    if (Date.now() - wants > 30 * MIN || NO_REQUEST.test(t) || GOODBYE.test(t) || (J.homecoming.isClose && J.homecoming.isClose(t))) { wants = 0; return; }
    const now = owed = Date.now(); wants = 0;
    const h = setTimeout(() => { if (owed === now) catchUp('after'); }, 15e3); if (h.unref) h.unref();
  });
  J.on('cancelled', () => { wants = owed = 0; stopped = true; });
  J.on('addressed', () => { stopped = true; });
  J.on('heard:passed', theirs); J.on('typed', theirs);

  const name = () => (J.P.firstName ? J.P.firstName() : '');
  const asking = () => !!(J.pendingAsk && J.pendingAsk());
  // (also a film in a browser, which busyNow lets pass)
  const busy = () => { const a = L.recentActivity ? L.recentActivity(1)[0] : null; return !!(L.busyNow() || (a && a.fs && !/^explorer$/i.test(a.app || '') && Date.now() / 1000 - a.t < 900)) || L.isQuiet() || J.isMuted(); };
  // how 'back', on a new day: only where they want him to begin by himself ("autoBriefing"); else he waits until he is called
  function due(how, awayMin = 0) {
    if (J.settings.homecoming === false || !name()) return false;                  // (nobody known yet: he introduces himself first)
    const s = state(), now = Date.now();
    if (how === 'back' && J.settings.runsOff === true) return false;                // (nothing is to start by itself)
    if (now - (s.tried || 0) < REST) return false;                                  // (something did not answer a moment ago)
    // (somebody still talking with him when the new day begins is not greeted in the middle of it)
    if (s.day !== today()) return how === 'back' ? J.settings.autoBriefing === true : how === 'after' || rested() >= SHORT;
    if (how === 'back') return awayMin >= J.homecoming.after() && now - (s.at || 0) >= REST;
    return now - (s.at || 0) >= REST && (how === 'after' || rested() >= REST);
  }

  // ---- what there is ----
  const within = (p, or) => Promise.race([Promise.resolve(p).catch(() => or), new Promise((res) => { const t = setTimeout(() => res(or), LOOK); if (t.unref) t.unref(); })]);
  const run = (args) => new Promise((res) => {
    require('child_process').execFile(J.P.PY, args, { timeout: LOOK, windowsHide: true, maxBuffer: 4e6, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } }, (err, out) => res(err ? '' : String(out || '')));
  });
  const read = (what, ms) => (J.incoming ? J.incoming.get(what, ms).then((r) => (r && r.ok ? r.data : /switched off/.test((r && r.why) || '') ? [] : null)) : Promise.resolve([]));
  // what an ability has: a line each, or a line of JSON { id, kind, text, more, link, image, minor, home, away, time }
  async function abilities() {
    const tools = J.abilities && J.abilities.catchup ? J.abilities.catchup() : [];
    const all = await Promise.all(tools.map((c) => within(run(c.run), '').then((out) => out.split(/\r?\n/).filter((l) => l.trim()).slice(0, 8).map((l) => {
      let o = null; try { o = JSON.parse(l); } catch {}
      if (!o || typeof o !== 'object') o = { text: l };
      const text = clean(o.text, 160), https = (u) => (/^https:\/\/[^\s"'<>]+$/.test(String(u || '')) ? String(u) : '');
      return text && { kind: clean(o.kind || c.ability, 20).toUpperCase().replace(/[^A-Z ]/g, ''), text, more: clean(o.more, 240), link: https(o.link), image: https(o.image), minor: o.minor === true,
        home: clean(o.home, 40), away: clean(o.away, 40), time: clean(o.time, 12), league: clean(o.league, 40), key: `${c.ability}:${clean(o.id || keyOf(text), 200)}` };
    }).filter(Boolean))));
    return all.flat();
  }
  const early = () => { if (due('called')) { read('inbox', 2 * MIN).catch(() => {}); read('calendar', 10 * MIN).catch(() => {}); } };
  J.on('addressed', early);                                          // (his name is heard: the mail is on its way while they say the rest)

  const todoKey = (t) => `todo:${t.id}:${today()}`;
  async function look(how, awayMin = 0) {
    const s = state(), first = s.day !== today(), told = s.told || {};
    // (back at the PC: what was said since they left, they did not hear. Called: they may have sat there all along)
    const since = Math.min(3 * 1440, Math.max(40, Math.round(how === 'back' ? awayMin : (Date.now() - (s.at || Date.now() - 864e5)) / MIN)));
    // (his own records are read after the calendar, whose days ahead it puts at hand for them)
    const cal = within(read('calendar', 10 * MIN), null);
    const [mail, events, own, extra] = await Promise.all([within(read('inbox', 2 * MIN), null), cal,
      cal.then(() => within(run([HC, 'back', '--away', String(since), '--json']), '')), within(abilities(), [])]);
    let home = null; try { home = JSON.parse(own.trim().split(/\r?\n/).pop()); } catch {}
    const lines = String((home && home.text) || '').split('\n').filter(Boolean)
      .filter((l) => how === 'back' || !/^FOUND \([^)]*said aloud to an empty room/.test(l))
      .flatMap((l) => (l.startsWith('COMING: ') ? l.slice(8).split('; ').map((x) => `COMING: ${x}`) : [l])), stands = lines.filter((l) => STANDS.test(l) && !/^(?:AWAY|NOTHING)/.test(l));
    // (what he found, or could not do, comes from what happened since: in the same words again it is a new event)
    const fresh = (k) => !told[k] || (/^(?:found|could not)\b/.test(k) && Date.now() - told[k] > 20 * 3600e3);
    return {
      first, health: home && home.health, stands,
      facts: lines.filter((l) => !STANDS.test(l) && fresh(keyOf(l))),
      mail: (mail || []).filter((m) => m && fresh(`mail:${m.id}`)).map((m) => ({ ...m, from: clean(m.from, 60), subject: clean(m.subject, 120), snippet: clean(m.snippet, 160) })),
      // (one that was told stays in the note, so that a mail can still settle it, and is off the page)
      todos: todos(events).map((t) => ({ ...t, told: !fresh(todoKey(t)) })), whole: mail !== null && events !== null && !!home, extra: extra.filter((e) => fresh(e.key)),
    };
  }
  // is there anything to say? The news of the world is told with the first of the day, or beside something else. (Whether a mail was
  // read says nothing: a routine of theirs marks it so. All 14 of three days stood as read.)
  const worth = (f) => !!(f.facts.length || f.mail.length || f.extra.some((e) => !e.minor || f.first) || (f.first && f.todos.some((t) => !t.told && !t.later)));

  // ---- the page: everything, once; he talks about one thing of it ----
  function page(f) {
    const out = [], day = (at) => { const d = new Date(at), t = d.toTimeString().slice(0, 5); return d.toDateString() === new Date().toDateString() ? t : `${d.toLocaleDateString('en-GB', { weekday: 'short' })} ${t}`; };
    const box = (title, body) => { if (body) out.push(`<div class="card"><h2>${esc(title)}</h2>${body}</div>`); };
    const said = f.facts.filter((l) => !/^(?:BRAIN|HEALTH)\b/.test(l)).map((l) => l.replace(/^\s*[A-Z][A-Z ]+(?:\s*\([^)]*\))?:\s*/, ''));
    box('For you', said.length ? `<ul>${said.map((l) => `<li>${esc(l)}</li>`).join('')}</ul>` : '');
    box('New mail', f.mail.length ? `<table>${f.mail.map((m) => `<tr><td><b>${esc(m.from)}</b><br>${esc(m.subject || 'A private one')}</td><td class="num muted">${esc(day(m.at))}</td></tr>`).join('')}</table>` : '');
    const open = f.todos.filter((t) => !t.told && !t.later);
    box('To do', open.length ? `<ul>${open.map((t) => `<li>${esc(t.text)}</li>`).join('')}</ul>` : '');
    const games = f.extra.filter((e) => e.home && e.away), news = f.extra.filter((e) => e.minor && !games.includes(e)), rest = f.extra.filter((e) => !games.includes(e) && !news.includes(e));
    box('Today', rest.length ? `<ul>${rest.map((e) => `<li>${esc(e.text)}</li>`).join('')}</ul>` : '');
    const cards = out.length ? `<div class="cards">${out.join('')}</div>` : '';
    const matches = games.length ? `<h2>Matches today</h2><div class="matches">${games.map((g) => `<div class="match" data-league="${esc(g.league)}" data-home="${esc(g.home)}" data-away="${esc(g.away)}" data-state="pre" data-time="${esc(g.time)}"></div>`).join('')}</div>` : '';
    const seen = news.length ? `<h2>In the news</h2><div class="cards">${news.map((n) => `<div class="card">${n.image ? `<img src="${esc(n.image)}" alt="" style="width:100%;height:150px;object-fit:cover;border-radius:8px">` : ''}<p><b>${esc(n.text)}</b></p>${n.more ? `<p class="muted">${esc(n.more)}</p>` : ''}</div>`).join('')}</div>` : '';
    // (the mark: mail and news are the words of others, and nothing on the page may be taken for theirs)
    return `<!--assistant-inert--><h1 data-view="big">${f.first ? 'Your day so far' : 'Since you were last here'}</h1>\n${cards || matches || seen ? `${cards}\n${matches}\n${seen}` : '<p class="muted">Nothing left here.</p>'}`;
  }
  function facts(f) {
    const out = [...f.facts];
    for (const m of f.mail.slice(0, 8)) out.push(`MAIL (${new Date(m.at).toString().slice(0, 21)}) from ${m.from}: ${m.subject ? `${m.subject}. ${m.snippet}` : 'a private one, say only that it is there'}`);
    if (f.mail.length > 8) out.push(`MAIL: and ${f.mail.length - 8} more.`);
    for (const t of f.todos) out.push(`OPEN TO-DO (${t.later ? 'for later, here only in case a mail or their words settle it; ' : t.told ? 'told already, here only in case a mail or their words settle it; ' : ''}event ${t.id}, ${t.day}): ${t.text}`);
    for (const e of f.extra.slice(0, 10)) out.push(`${e.kind || 'ALSO TODAY'}: ${e.text}`);
    return [...out, ...f.stands].join('\n');
  }

  // ---- telling it ----
  // the moment is free: nothing is being said, asked or done, and their own words are answered
  const free = () => J.sessionUp() && (!J.sessionReady || J.sessionReady()) && !J.s.thinking && !J.s.turnOpen && !J.isSpeaking() && J.s.earState === 'standby' && !asking() && !busy() && !(J.idleMode && J.idleMode.told && J.idleMode.told());
  const wait = (tries = TRIES) => new Promise((res) => {
    const look = (n) => {
      if (halted >= going) { res(false); return; }
      if (free() && (small || Date.now() - spokeAt > 5e3)) { res(true); return; }
      if (n <= 0 || (small && Date.now() - smallAt > 20e3)) { res(false); return; }
      const t = setTimeout(() => look(n - 1), TRY); if (t.unref) t.unref();
    };
    look(tries);
  });
  const mark = (f) => {
    const s = state(), now = Date.now(), told = Object.fromEntries(Object.entries(s.told || {}).filter(([, t]) => now - t < KEEP));
    if (f) for (const k of [...f.facts.map((l) => keyOf(l)), ...f.mail.map((m) => `mail:${m.id}`), ...f.extra.map((e) => e.key), ...f.todos.map(todoKey)]) told[k] = now;
    J.P.writeJson(FILE, { at: now, day: today(), told: Object.fromEntries(Object.entries(told).sort((a, b) => b[1] - a[1]).slice(0, MOST)) });
  };
  // (told is what his mind has really worked through: a note that was dropped, or that it failed on, is told the next time)
  // (one they stopped or talked over before its first word reached nobody either)
  J.on('request', (r) => {
    if (sent && r && r.raw === sent.note) { out = sent.f; sent = null; answered = stopped = false; live = { n: 0, at: Date.now(), last: '', line: '', heard: false, mine: true }; } else if (out && !answered && r && !r.quiet) { out = null; ready = ''; }
  });
  const failed = () => { sent = out = live = null; ready = ''; };
  J.on('harness', (ev) => {
    if (ev.k === 'text' && ev.final && (ev.err || /^\s*API Error/i.test(String(ev.text || '')))) failed();
    // a to-do he has closed goes from the page too
    if (ev.k === 'tool' && up && /update_event$/.test(ev.name || '') && Date.now() - up.at < 15 * MIN) {
      const said = JSON.stringify(ev.input || {}), left = up.f.todos.filter((t) => t.told || t.later || !(/DONE:/.test(said) && said.includes(t.id)));
      if (left.length < up.f.todos.length) { up.f = { ...up.f, todos: left }; J.showNow('catch-up.html', page(up.f)); }
    }
  });
  J.on('session:lost', failed);

  // the page comes up as he begins to speak; when he finds nothing worth a word, neither comes
  // (a moment later: when the reply is the app's own line that his mind failed, ready is gone by then)
  J.on('reply', (r) => { if (live && live.mine && r) { live.heard = true; live.last = `${live.last || ''} ${r.text || ''}`.slice(-400); } if (out) answered = true; if (ready) setImmediate(() => { if (ready) { show(ready); ready = ''; } }); });
  J.on('turn:end', () => {
    // (a turn with nothing said had nothing left)
    // (another turn in between, a helper's report or a routine's, leaves it where it was)
    if (live && !live.mine) live.at = Date.now();
    else if (live && live.heard) { const line = live.last.trim(); Object.assign(live, { line: live.hushed ? '' : line, told: line, last: '', heard: false, mine: false, at: Date.now() }); } else live = null;
    if (out && !answered && stopped) { out = null; J.log('catch-up: stopped before a word of it, it waits for the next time'); }
    if (out) { const f = out; out = null; mark(f); if (J.keptTold) J.keptTold(f.facts.join('\n')); }
    setImmediate(() => { ready = ''; });
  });
  const seen = () => !!(J.showNow && J.screenSeen && J.screenSeen());
  const show = (f) => { up = { f, at: Date.now() }; J.showNow('catch-up.html', page(f)); };

  function hello(first) {
    const h = new Date().getHours(), part = h < 5 ? 'Hi' : h < 12 ? 'Morning' : h < 18 ? 'Hi' : 'Evening', n = name();
    return first ? `${part} ${n}.` : L.pickFresh([`Hi ${n}, glad you're back.`, `Hey ${n}, good to have you back.`, `There you are, ${n}.`]);
  }
  function catchUp(how, awayMin = 0, firstToday = false) {
    if (going) return how === 'back';                              // (he is at it: called again, he answers as ever)
    if (!due(how, awayMin) || asking() || busy()) return false;     // (a game, a film, a call: it stays due, for the next time)
    going = Date.now(); owed = wants = 0; how0 = how; live = null;
    const from = Date.now(), first = state().day !== today();
    if (how === 'called') { J.say(greeted() ? L.pickFresh(['Yes?', "I'm here."]) : hello(first), { now: true, part: true }); J.s.helloAt = from; }
    if (J.nudger) J.nudger.lastNudge = from;
    (async () => {
      const f = await look(how, awayMin);
      // (his mind cannot work: that is what they need to hear, and the app says it. Asked every time, told once)
      if (f.health && f.health.line && await wait(30) && J.homecoming.sayHealth(f.health)) return;
      if (!worth(f)) { if (f.whole) mark(null); else J.P.writeJson(FILE, { ...state(), tried: Date.now() }); J.log(`catch-up (${how}): nothing new${f.whole ? '' : ' (not everything answered)'}`); if (how === 'back' && J.nudger && !(spokeAt > from) && !greeted()) { J.s.helloAt = Date.now(); J.nudger.greet(awayMin, firstToday); } return; }
      const count = f.facts.length + f.mail.length + f.extra.length;
      J.log(`catch-up (${how}): ${f.facts.length} of my own, ${f.mail.length} mail, ${f.todos.length} to-dos, ${f.extra.length} from abilities, looked at in ${Math.round((Date.now() - from) / 1000)} s`);
      if (J.usage && J.usage.out()) {                                // (at the limit of its use: the page, and one line of the app's own)
        if (seen() && J.say(`${count === 1 ? 'One new thing' : `${count} new things`} since last time. ${count === 1 ? "It's" : "They're"} on your screen.`, { interrupt: false }) !== false) { show(f); mark(f); }
        return;
      }
      if (!await wait()) { J.log('catch-up: no free moment, it waits for the next time'); return; }
      if (!noted(J.P, 'the catch-up: mail and news')) { J.log('catch-up: it could not be marked as read from outside, so it was not sent'); return; }
      const said = how === 'called' ? 'said' : spokeAt > from || how === 'after' ? 'late' : '';
      const note = J.homecoming.note(awayMin, facts(f), said, seen(), small);
      small = '';
      sent = { note, f }; ready = seen() ? f : '';
      if (!said) J.s.helloAt = Date.now();
      if (J.nudger) J.nudger.lastNudge = Date.now();
      // (the desk is in what he is about to say: it is not offered again today)
      if (/^(?:STILL )?WAITING \([^(]*on their desk|^ALSO: desk /m.test(note)) require('child_process').execFile(J.P.PY, [path.join(J.P.MIND, 'desk.py'), 'later'], { windowsHide: true, timeout: 10000 }, () => {});
      if (how !== 'back') J.s.lastSubmit = Date.now();              // (they talk with him: he listens on for their answer)
      J.sendRequest(note, { noWait: true });
    })().catch((e) => J.log(`catch-up: ${String(e && e.message).slice(0, 160)}`)).finally(() => {
      going = false;
      if (small) {
        const t = small, fresh = Date.now() - smallAt < 25e3 && !busy() && !(J.idleMode && J.idleMode.told && J.idleMode.told()); small = '';
        if (fresh) J.sendRequest(t); else if (J.send) J.send({ t: 'think', on: false });
      }          // (nothing new, or no moment for it: their words still get their answer)
    });
    return true;
  }
  J.catchUp = catchUp;
  J.catchUpParts = { due, look, worth, page, facts, mark, state, todos, hello };
};
Object.assign(module.exports, { todos, keyOf, clean });
