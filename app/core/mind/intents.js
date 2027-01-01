// What needs no model round trip: quiet mode, his own instant commands (config/shortcuts.json), instant PC actions
// (volume, media, windows, open app, reminders), the display by voice, time and date.
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');
const P = require('../engine/settings/paths');
const A = require('../engine/plugs/abilities');
const { ack, timeWords, dateWords } = require('../../features/voice/phrasing');

const PY = P.PY;

// ---------------- quiet / focus mode ----------------
const QUIET_FILE = P.data('quiet'), ASLEEP = P.data('asleep');
// (told to sleep he is as quiet, engine/run/idle.js; set: only what was set as quiet)
function isQuiet(set) {
  if (!set) try { if (fs.readFileSync(ASLEEP, 'utf8') !== 'awake') return true; } catch {}
  try {
    const v = fs.readFileSync(QUIET_FILE, 'utf8').trim();
    if (v && Number(v) && Number(v) < Date.now() / 1000) { fs.unlinkSync(QUIET_FILE); return false; }
    return true;
  } catch { return false; }
}
function setQuiet(on, minutes) {
  try {
    if (on) fs.writeFileSync(QUIET_FILE, minutes ? String(Math.round(Date.now() / 1000 + minutes * 60)) : '');
    else if (fs.existsSync(QUIET_FILE)) fs.unlinkSync(QUIET_FILE);
  } catch {}
}
// his own voice, muted (a file that voice/speech.js keeps, so the orb's menu, a window and a restart agree on it)
const selfMuted = () => fs.existsSync(P.data('muted'));

// ---------------- instant local actions ----------------
const NUM = { a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, fifteen: 15, twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60 };
const num = (s) => (/^\d+$/.test(s) ? parseInt(s, 10) : NUM[String(s).toLowerCase()]);
function parseWhen(s) {
  s = s.trim();
  let m = /^in (half an|an|a|\d+|[a-z]+)\s+(second|sec|minute|min|hour|hr)s?$/i.exec(s);
  if (m) {
    const unit = /^h/i.test(m[2]) ? 'h' : /^m/i.test(m[2]) ? 'm' : 's';
    if (/^half an/i.test(m[1])) return unit === 'h' ? ['--in', '30m'] : null;
    const n = num(m[1]);
    return n ? ['--in', `${n}${unit}`] : null;
  }
  // Only a time that can be read one way (15 Dec 2026: "at 5" was set for five in the morning, without a word): with
  // am or pm, or on the 24-hour clock from 13. A bare "at 5" or "at 5:30" is left to the mind, which knows the day.
  m = /^at (\d{1,2})(?:[:.](\d\d))?\s*(am|pm|a\.m\.?|p\.m\.?)?$/i.exec(s);
  if (m) {
    let h = parseInt(m[1], 10); const mi = m[2] || '00'; const ap = (m[3] || '').toLowerCase();
    if (parseInt(mi, 10) > 59) return null;
    if (ap) {
      if (h < 1 || h > 12) return null;
      if (ap.startsWith('p') && h < 12) h += 12;
      if (ap.startsWith('a') && h === 12) h = 0;
    } else if (h < 13 || h > 23) return null;
    return ['--at', `${h}:${mi}`];
  }
  return null;
}
// A day, a part of the day or a repeat anywhere in a reminder ("tonight at 8", "tomorrow at 9", "every Monday at
// 17:30") is not for the local shortcut: it knows no day and no repeat, and set them for the wrong time (15 Dec 2026:
// "tonight at 8" became eight the next morning, "tomorrow at 9" fired the same day). The mind takes those.
const NOT_A_PLAIN_TIME = /\b(?:today|tonight|tomorrow|yesterday|morning|afternoon|evening|night|noon|midday|midnight|lunch(?:time)?|dinner(?:time)?|breakfast|bedtime|mon(?:day)?s?|tue(?:s|sday)?s?|wed(?:nesday)?s?|thu(?:rs|rsday)?s?|fri(?:day)?s?|sat(?:urday)?s?|sun(?:day)?s?|weekends?|weekdays?|weeks?|months?|years?|days?|next|every|each|daily|weekly|monthly|yearly|again|later|until|before|after|o'?clock)\b|\b\d{1,2}(?:st|nd|rd|th)\b|\b(?:january|february|march|april|june|july|august|september|october|november|december)\b/;
// endings of a site's address that are no file's ending (md, py, zip, app are both: left out)
const SITE_ENDS = new Set('com org net io co uk pt es fr de it nl be ch at eu us ca br au in jp ie se no dk fi pl gr tv me info ai gg dev edu gov xyz'.split(' '));
function norm(t) {
  return t.toLowerCase().replace(/[.,!?]+$/g, '').replace(/^(?!(?:hey|hi|ok|okay|hello|yo)\s*,)(.+?),\s*assistant$/, '$1').replace(/[.,!?]+$/g, '').replace(/^\s*(?:hey |ok |okay )?(?:assistant[, ]+)?(?:please |can you |could you |would you )?(?:please )?/, '').replace(/[\s,]+please$/, '').trim();
}
// ---------------- his own instant commands (config/shortcuts.json) ----------------
// Requests he makes again and again become instant: the nightly self-review adds them, he can too. Each runs one of
// Assistant's own tools (an enabled ability's, by file name) with plain arguments and speaks the first line it prints:
//   [{"name": "Markets", "phrases": ["how are the markets", "markets update"], "tool": "quotes.py", "args": ["^GSPC", "^IXIC", "1d"]},
//    {"name": "Stock", "pattern": "^how(?:'s| is) (\\w+) (?:stock )?doing$", "tool": "quotes.py", "args": ["$1"]}]
const watchNames = () => { try { return JSON.parse(fs.readFileSync(P.data('watches.json'), 'utf8')).map((w) => String(w.name || '').toLowerCase()).filter(Boolean); } catch { return []; } };
const SHORTCUTS_FILE = P.data('shortcuts.json');
const SAFE_ARG = /^[A-Za-z0-9.^=:%\-_]{1,32}$/;
let scCache = { m: -1, list: [] };
function shortcuts() {
  let m = 0; try { m = fs.statSync(SHORTCUTS_FILE).mtimeMs; } catch { return []; }
  if (m === scCache.m) return scCache.list;
  let raw = []; try { raw = JSON.parse(fs.readFileSync(SHORTCUTS_FILE, 'utf8').replace(/^﻿/, '')); } catch {}
  const list = (Array.isArray(raw) ? raw : []).filter((s) => s && /^[\w-]+\.py$/.test(s.tool || '') && A.tool(s.tool)
    && (Array.isArray(s.phrases) || typeof s.pattern === 'string') && (s.args || []).every((a) => typeof a === 'string' && (SAFE_ARG.test(a) || /^\$\d$/.test(a))));
  for (const s of list) { if (s.pattern) { try { s.re = new RegExp(s.pattern, 'i'); } catch { s.re = null; } } }
  scCache = { m, list };
  return list;
}
function shortcutIntent(t) {
  for (const s of shortcuts()) {
    let m = null;
    if (Array.isArray(s.phrases) && s.phrases.some((p) => norm(String(p)) === t)) m = [t];
    else if (s.re) m = s.re.exec(t);
    if (!m) continue;
    const args = (s.args || []).map((a) => (/^\$\d$/.test(a) ? String(m[+a[1]] || '') : a));
    if (!args.every((a) => SAFE_ARG.test(a))) continue;
    const f = A.tool(s.tool); if (!f) continue;
    return { run: [f, ...args], cat: 'done', speakOut: s.say !== 'ack', lines: s.lines || 1, shortcut: s.name || s.tool };
  }
  return null;
}
// The line to speak from a tool's output: its first line(s), without the "Display page written" notes
function spokenOutput(out, lines = 1) {
  return String(out || '').split(/\r?\n/).map((x) => x.trim()).filter((x) => x && !/^Display page written/i.test(x)).slice(0, lines).join(' ');
}

// "Okay, I've seen it, close the Assistant window you opened", "close the visualisations", "go back to the orb": get rid of
// the window (or the card). Not when another app is named ("close Chrome") or more is asked in the same breath
// ("close it and play something": the model does both, with app/features/screen/pages.py for the window).
const OTHER_APPS = /\b(?:chrome|spotify|edge|firefox|discord|steam|word|excel|outlook|teams|whatsapp|tradingview|stremio|explorer|browser tab|youtube|netflix|claude)\b/;
const CLOSE_TARGET = /\b(?:close|hide|dismiss|shut|clear|remove|get rid of|take away|put away)\b(?:\W+\w+){0,5}?\W+(?:it|that|this|these|those|them|window|app|application|tab|display|page|pages|screen|visuali[sz]ations?|charts?|graphs?|card|dashboard|assistant)\b/;
const OTHER_ACTION = /\b(?:add|mute|delete|open|play|search|check|send|tell me|find|start|look up|book|buy|order|remind|call|write|email|text|turn|set|pause|skip|show me)\b/;
function closeIntent(t) {
  t = String(t).toLowerCase();
  const w = t.split(/\s+/).length;
  if (w > 26 || OTHER_APPS.test(t) || OTHER_ACTION.test(t.replace(/\bthat you open(?:ed)?\b|\byou opened\b|\bopened\b/g, ''))) return false;
  if (docked().length && /\bdocked\b|\b(?:apps?|windows?|ones?) (?:on|from|off) (?:your|the) screen\b/.test(t)) return false;      // their app, not his page (dockIntent, or the mind)
  if (/\b(?:deal|account|door|gap|loop|position|trade|order|ticket|issue|bank)\b/.test(t)) return false;   // other kinds of "close"
  // Not a command to close now: a question ("assuming we remove the first and the last, how does the trend look?",
  // once taken for "hide the page" and never answered), something he cannot do ("I can't close it"),
  // a rule for later ("you need to close everything when you restart them"), or a yes to something else ("you have
  // my approval to force close Discord").
  if (/\b(?:how|what|why|when|where|which|who|whose|assuming|suppose|compare|versus|vs)\b/.test(t)) return false;
  if (/\b(?:can'?t|cannot|couldn'?t|don'?t|didn'?t|won'?t|wouldn'?t|never)\b/.test(t)) return false;
  if (/\b(?:you (?:need|have|ought) to|you should|should|always|every time|whenever|from now on|next time)\b/.test(t)) return false;
  if (/\b(?:approv\w*|permission|force close|force-close)\b/.test(t)) return false;
  // 16 Dec 2026, 19:35: "can you close the first tab that you open?" (two browser tabs had been opened for him) and
  // "close that out and do the brief" were taken for his own page and done in silence. A tab told apart as the first,
  // the last, the other, or by a site's name is a browser's; and closing "and do ..." asks for more than closing.
  if (/\b(?:first|second|third|last|other|previous|next|[a-z0-9-]+\.[a-z]{2,6}|amazon|google|gmail|wikipedia)\s+(?:\w+\s+)?tabs?\b/.test(t)) return false;
  // Out of a cart, a list, a calendar: something of theirs, not his page. ("Remove it from the screen" is the page.)
  if (/\b(?:remove|clear|take|get rid of)\b/.test(t) && /\b(?:from|out of)\b(?!\s+(?:(?:the|your|my|this|that)\s+)?(?:(?:\w+\s+)?(?:screens?|display|monitor|stage|view|window|way|sight)|left|right|here|there|before|earlier)\b)/.test(t)) return false;
  // An answer first, and then "remove it": the thing that was asked about. (An answer like that hid the page.)
  if (/\b(?:was|is|'s|were) (?:me|mine|done|fine|sorted|nothing)\b[^.!?;,]*[.!?;,]\W*.*\b(?:remove|clear|dismiss|get rid of|take away)\b/.test(t) && !/\b(?:screen|page|display|window|orb)\b/.test(t)) return false;
  if (/\band (?:then )?(?:do|give|read|go|start|continue|carry on|get|bring)\b/.test(t)) return false;
  return CLOSE_TARGET.test(t) || /^(?:close|hide)(?: (?:it|that|this))?(?: now| please| for me)*$/.test(t)
    || /\b(?:go|get|come) back to (?:the |just the |your )?orb\b|^back to (?:the )?orb\b/.test(t);
}

// "Open X" is done here only when X is something that can be opened: a name pcctl knows (its own list, his sites in
// config/personal.json) or a shortcut in the Start Menu. Anything else is a sentence for the model ("show me the
// current reminders", "run the L checkup" were taken for apps on 22 Nov 2026 and cost seconds before the model got
// them; a list of words that are never app names then blocked "Apple News" and "It Takes Two": 23 Nov). The list is
// asked from pcctl in the background and kept in state/cache; until it is there, a cautious rule decides.
const KNOWN_FILE = () => P.data('cache', 'apps-known.json');
let known = null, knownAt = 0, knownAsked = 0;
function refreshKnown(PC) {
  if (!PC || Date.now() - knownAsked < 60e3) return;
  knownAsked = Date.now();
  execFile(PY, [PC, 'apps'], { timeout: 20000, windowsHide: true, maxBuffer: 8e6 }, (err, out) => {
    try { const k = JSON.parse(String(out)); if (Array.isArray(k.names)) { fs.mkdirSync(path.dirname(KNOWN_FILE()), { recursive: true }); fs.writeFileSync(KNOWN_FILE(), JSON.stringify(k)); known = k; knownAt = Date.now(); } } catch {}
  });
}
function knownApps(PC) {
  if (!known) { try { known = JSON.parse(fs.readFileSync(KNOWN_FILE(), 'utf8')); knownAt = fs.statSync(KNOWN_FILE()).mtimeMs; } catch {} }
  if (!known || Date.now() - knownAt > 30 * 60e3) refreshKnown(PC);          // new installs show up within half an hour
  return known;
}
// true / false when the list can tell, null when there is no list yet. whole: only by its full name, not a part of one
function canOpen(name, PC, whole) {
  const k = knownApps(PC);
  if (!k) return null;
  const n = String(name).toLowerCase().trim();
  return k.names.includes(n) || (n.length >= 3 && (k.links || []).some((l) => (whole ? l === n : l.includes(n))));
}
const NOT_AN_APP = /\b(?:desk|decisions|current|currently|latest|newest|skills?|reminders?|briefing|brief|screen|display|page|list|your|his|her|their|week|today|tonight|tomorrow|yesterday|on|in|at|all|some|any|what|how|why|it|that|this|them|me|news|emails?|events?|everything|something|tests?)\b/;
// returns { run: [script, ...args], cat, quiet?, minutes?, fallback? } or null when the model must handle it
// "Are you awake?", "can you hear me?", a bare "hey Assistant": he checks that Assistant is there. Two in a hundred of his
// requests (22 to 24 Nov 2026), each a model round trip of one to four seconds for one line. Not "speak again" or
// "say something": that is him comparing voices, and wants a sentence worth hearing (the mind's).
const PRESENCE = /^(?:are you (?:fully |still |even )?(?:awake|there|here|listening|alive|up|with me|ready)(?: already| yet)?|awake|(?:can you )?do (?:stuff|things) (?:already|yet)|can i use you(?: already| yet)?|wake up|(?:can|do) you hear me(?: okay| ok| well)?|hear me(?: okay| ok| well)?|you there|(?:we'll )?see you there|hello(?: there)?|(?:(?:hey|hi|hello)[, ]+)?assistant)$/;
const HEARING = /hear me/;
const presenceOf = (t) => { if (!PRESENCE.test(t)) t = t.replace(/[, ]+assistant$/, '').replace(/ now$/, ''); return PRESENCE.test(t) ? (HEARING.test(t) ? 'hearing' : 'here') : ''; };
// "Restart", "go ahead and restart yourself": Assistant himself. Never an app that is named ("restart Discord"), never
// "restart it" (the thing just talked about), never "reboot" (as often the PC).
const RESTART = /^(?:(?:go ahead(?: and)?|just|well|uh|um|yeah|yes|ok|okay|so|then|now|you can) )*restart(?: (?:yourself|assistant|now|again|then))*$/;
// His calendar, from what Assistant last read of it today (features/presence/agenda.py): "what's on today?", "what's next?",
// "anything on tomorrow?". Not read today, or that day not read: the tool says so and the mind reads the calendar.
// "The schedule" is left to the mind: mid-conversation it is as often the fixtures or a timetable.
const CAL = "(?:my (?:calendar|agenda|schedule|diary)|(?:the )?calendar)";
const calDay = (d) => new RegExp(`^(?:what(?:'s| is) on(?: ${CAL})?(?: for)? ${d}|what(?:'s| is) (?:on|in) ${CAL} (?:for )?${d}|what(?:'s| is) ${CAL}(?: like| looking like)?(?: for)? ${d}`
  + `|what (?:do i have|have i got)(?: on)?(?: ${CAL})?(?: for)? ${d}|${CAL} (?:for )?${d}|(?:is there |do i have |have i got )?anything on(?: ${CAL})?(?: for)? ${d}`
  + `|do i have anything(?: planned)? ${d}|what am i doing ${d})$`);
const CAL_TODAY = calDay('today'), CAL_TOMORROW = calDay('tomorrow');
const CAL_BARE = new RegExp(`^what(?:'s| is) (?:on|in) ${CAL}$`);
const CAL_NEXT = new RegExp(`^(?:what(?:'s| is) next(?: on ${CAL})?(?: today)?|(?:what|when)(?:'s| is) my next (?:meeting|appointment|event|thing|call)|what(?:'s| is) coming up(?: next| today)?)$`);
const CAL_WEEK = new RegExp(`^(?:what(?:'s| is) on(?: ${CAL})? this week|what(?:'s| is) (?:my|the) week(?: looking)? like|what do i have(?: on)? this week|${CAL} (?:for )?this week|(?:show me )?my week)$`);
function calendarIntent(t) {
  const what = CAL_TODAY.test(t) || CAL_BARE.test(t) ? 'today' : CAL_TOMORROW.test(t) ? 'tomorrow' : CAL_NEXT.test(t) ? 'next' : CAL_WEEK.test(t) ? 'week' : '';
  return what ? { run: [path.join(P.PRESENCE, 'agenda.py'), what], cat: 'done', speakOut: true, page: 'agenda.html' } : null;
}
// Their apps on his stage (app/features/abilities/pc/dock.py): "dock Spotify", "put Chrome and WhatsApp on your screen", "take
// Spotify off your screen", "swap Chrome for Spotify", "undock it". The app's own window, placed beside the brain.
// Only names that are apps: one of the well-known ones, one that is docked, or the exact name of a Start Menu shortcut.
// (25 Nov 2026 review: with "part of a shortcut's name" as the test, "show nvidia on your screen" opened the NVIDIA app,
// "show the terminal on your screen" a Windows Terminal, and "give me back the keyboard" was an app to undock.)
// 25 Dec 2026: of 200 ways to say it 148 went to the mind, "dock Claude" opened a terminal, and "remove Claude from
// your screen" closed his own page. A sentence is now read clause by clause, and every word of it must be understood:
// whatever is left over makes it the mind's.
const DOCKABLE = new Set(['whatsapp', 'spotify', 'chrome', 'google chrome', 'edge', 'tradingview', 'trading view', 'discord', 'vs code', 'vscode',
  'visual studio code', 'explorer', 'file explorer', 'notepad', 'stremio', 'steam', 'teams', 'word', 'excel', 'outlook', 'firefox', 'telegram', 'slack', 'obsidian', 'claude', 'calculator']);
const NOT_DOCKABLE = /\b(?:terminal|console|shell|prompt|session|keyboard|mic|microphone|mouse|screen|page|chart|report|briefing|list|details|calendar|weather|news|code|it|that|this|them|these|those|everything|me|you)\b/;
// names that are everyday words too: "the word", "my teams", "the edge" are not the app, "the Word window" is
const EVERYDAY = /^(?:word|edge|teams|steam|slack|outlook)$/;
const SAME = { 'google chrome': 'chrome', 'trading view': 'tradingview', vscode: 'code', 'vs code': 'code', 'visual studio code': 'code', 'file explorer': 'explorer', msedge: 'edge', winword: 'word', 'claude desktop': 'claude' };
const keyOf = (x) => { const n = String(x || '').toLowerCase().trim(); return SAME[n] || n.replace(/ /g, ''); };
// what is docked: { name, keys, away (minimised), back (when it was sent to the back of the space), under (covered by another) }, in the order it was docked (the newest last)
function docked() {
  const d = P.readJson(P.data('docked.json'), []);
  return (Array.isArray(d) ? d : []).filter((e) => e && e.name).map((e) => ({ name: String(e.name).toLowerCase().trim(), keys: [keyOf(e.name), keyOf(String(e.proc || '').replace(/\.exe$/i, ''))], away: !!e.away, back: +e.back || 0, under: !!e.under }));
}
const isDocked = (x) => docked().some((e) => e.keys.includes(keyOf(x)));
const isWellKnown = (x) => DOCKABLE.has(x) || isDocked(x);        // (not only the name of a shortcut)
function dockable(x, PC) {
  if (DOCKABLE.has(x)) return true;                      // (before the words below: "vs code" is an app)
  if (isDocked(x)) return true;                          // (whatever is docked can be taken off by its name)
  if (!/^[\p{L}\p{N}][\p{L}\p{M}\p{N} .+-]{1,23}$/u.test(x) || NOT_DOCKABLE.test(x)) return false;
  const k = knownApps(PC);
  return !!(k && (k.links || []).some((l) => String(l).toLowerCase().replace(/\.lnk$/, '') === x));
}
// The app a few words name, as dock.py is told it; '' when they name none. said: right after "dock" or "undock",
// where "cloud" is Claude misheard and Windows' own settings are meant (elsewhere both are other things).
function appName(raw, PC = A.tool('pcctl.py'), said = false) {
  const lead = /^(?:(?:both|the|my|your|a|an|that|this) )+/, words = String(raw || '').toLowerCase().trim();
  const bare = words.replace(lead, '').replace(/^microsoft (?=edge$|word$|excel$|outlook$|teams$)/, '').replace(/(?: (?:please|again|for me|too|as well))+$/, ''), x = bare.replace(/ (?:app|application|window|browser|program)$/, '').replace(/['’]s$/, '');
  if (/^claude(?: ai)?(?: desktop)?$/.test(x) || (said && /^(?:cloud|claud|clod|clawed)(?: desktop)?$/.test(x))) return 'claude';
  if (/^v\.?s\.? ?con$/.test(x)) return 'vs code';        // (heard for it, 22 Dec 2026)
  if (EVERYDAY.test(x) && lead.test(words) && x === bare && !/microsoft/.test(words)) return '';
  if (said && x === 'settings') return x;
  // (25 Dec 2026: any shortcut's name can be a plain word: "the photos", "my mail" are not apps, "dock the photos" is)
  if (!said && x === bare && /^(?:(?:both|a|an|that|this) )*(?:the|my|your) /.test(words) && !isWellKnown(x)) return '';
  return dockable(bare, PC) ? bare : dockable(x, PC) ? x : '';
}
const { words, depth } = require('./screen-words');
const POLITE = /^(?:(?:thanks|thank you|you can|ok(?:ay)?|and|now|just(?! (?:keep|leave|want))|then|so|please|right|all ?right|well|actually|also|um+|uh+|yes|yeah|no|hey|assistant|quickly|(?:can|could|would|will) you|can we|let'?s|go ahead and|i(?:'d| would) like(?: you)? to|i (?:want|need)(?: you)? to)(?:[, ]+|$))+/;
const AFTERWARDS = /(?:[, ]+(?:please|now|right now|again|for me|here|there|as well|too|also|quickly|thanks|thank you|then|for now|for a (?:bit|while|moment|second|minute)|assistant|if you can|side by side|next to each other|together|(?:will|would|can|could) you|real quick))+$/;
const YOURS = "(?:(?:your|his|the assistant(?:'?s)?) (?:screen|monitor|stage|side|display|canvas|dock)|the (?:monitor|stage|display|canvas|dock)|(?:the )?screen)";
const ONTO = `(?:(?:up )?on|onto|in|into|to|over to) ${YOURS}`, NEAR = '(?:next to|beside|by) (?:you|yourself|(?:your|the) (?:orb|brain))';
const AWAY_FROM = "(?:(?:off(?: of)?|away from|out of|from) (?:(?:your|his|the assistant(?:'?s)?|the) )?(?:screen|monitor|stage|side|display|canvas|dock)|off there)";
const IT = '(?:it|that|this|(?:that|this|the)(?: docked)? (?:one|app|window)|the last (?:one|app))', ALL = '(?:everything|all|all of (?:it|them)|them all|it all|them)';
const DOCKED_ONE = `(?:the|that|this) (?:docked (?:app|window)|(?:app|window|one)(?: that(?:'s| is)| you have)? (?:docked|on ${YOURS}))`;
const ALL_THE = '(?:all )?(?:of )?(?:the |my |your |all )?', THEIR_APPS = `${ALL_THE}(?:docked )?(?:apps|windows)(?: (?:docked|on ${YOURS}))?`;
const NEXT_CLAUSE = /(?:,? and then|,? and|,? then|[,;.]) (?=(?:(?:also|please|just|then|instead) )*(?:(?:un[ -]?)?(?:dock|doc|dok)|embed|unembed|put|show|bring|take|get|open|start|launch|remove|give|send|push|move)\b)/;
const dx = (s) => new RegExp(`^(?:${s})$`);
// what must be said for a name that is only a shortcut's: "show me maps on the screen" wants a map
const PLAIN = dx(`(?:put|bring|open|move|place|keep|show(?! me)) .+ (?:(?:on|onto|in|into|to|over to) (?:your|his|the assistant) (?:screen|stage|side|display|canvas)|${NEAR})|.+ docked`);
// "swap them": the one at the front and the one at the back; "show me all the docked apps", also from the back
const CHANGE = /^(?:swap|switch|exchange) (?:them|the two|both|those|these|(?:the |my |your )?(?:two )?(?:docked )?(?:apps|windows))(?: around| over| round)?$/;
const SHOW_ALL = /^(?:show(?: me)?|bring (?:up|back|out)|let me see) all (?:of )?(?:(?:the|my|your) )?(?:docked )?apps$/;
const HIDE = /^(?:hide|minimi[sz]e|put away) /;            // (out of sight, not back over what they are doing)
const D = {
  undock: /^(?:undock|unembed)(?: (.+))?$/, dock: /^(?:dock|embed) (.+)$/,
  leave: / (?:from (?:where|there)|off|off there)$/, off: dx(`(?:take|get|remove|move|clear|pull) (.+?) ${AWAY_FROM}`),
  put: dx(`(?:put|show(?: me)?|bring(?: up)?|pull up|embed|open(?: up)?|start|launch|move|send|get|place|keep|stick|throw|pop|give me|get me|let me (?:see|have)|have|i(?:'d| would) like|i (?:want|need)|can i (?:have|see|get)) (.+?) (?:${ONTO}|${NEAR}|docked)`),
  only: dx(`(?:only|just) (?:keep|leave|have|dock|want|i want) (.+?)(?: (?:docked|${ONTO}))?|(?:keep|leave|dock|have) (?:only|just) (.+?)(?: (?:docked|${ONTO}))?|i (?:only|just) (?:want|need) (.+?)(?: (?:docked|${ONTO}))?|i (?:want|need) (?:only|just) (.+?) (?:docked|${ONTO})|(?:only|just) (.+?) (?:docked|${ONTO})|put (?:only|just) (.+?) ${ONTO}`),
  but: dx(`(?:undock|take off|take) (?:everything|all|all the apps|all (?:of )?(?:it|them))(?: ${AWAY_FROM}| off)? (?:but|except(?: for)?|apart from) (.+)`),
  instead: /^(?:dock|embed|put|show(?: me)?|open|i want|have) (.+?),? (?:instead of|in place of|rather than|not) (.+)$/, first: /^instead of (.+?),? (?:dock|put|show(?: me)?|open) (.+)$/,
  swap: /^(?:swap|switch|exchange|trade)(?: out)? (.+?) (for|with|and) (.+)$/, replace: /^replace (.+?) (?:with|by) (.+)$/,
  // ("clear the windows" is as often the desktop's: only docked ones, or those on his screen while something is docked)
  all: dx(`(?:clear|remove|take|put back|give me back) (?:${ALL_THE}(?:docked )?apps(?: (?:docked|on ${YOURS}))?|${ALL_THE}docked windows)(?: (?:off|back|${AWAY_FROM}))?`), windows: dx(`(?:clear|remove|take|get|move) ${ALL_THE}windows (?:on|off(?: of)?|from) your (?:screen|monitor|stage|display|dock)`), everything: dx(`(?:take|get|remove|move|clear) ${ALL} ${AWAY_FROM}`),
  back: /^(?:give me back|give back|put back) (.+)$/, backAfter: /^(?:give me|put|send) (.+?) back(?: where (?:it was|it belongs))?$/, mine: /^(?:move|send|put|bring|give)(?: me)? (.+?)( back)? (?:to|on|onto) my (?:own |main |other )?(?:screen|monitor|desktop)$/,
  offAfter: /^(?:take|get|pull) (.+?) (?:off|down)$|^take off (.+)$/, hide: /^(?:hide|minimi[sz]e|put away) (.+)$/, gone: dx(`(?:remove|clear|dismiss|hide|minimi[sz]e|put away|get rid of|take away) ${DOCKED_ONE}`), goneAll: /^(?:hide|minimi[sz]e|dismiss|put away|get rid of) (?:all )?(?:of )?(?:the |my )?docked (?:apps|windows)$/,
  close: dx(`(?:close(?: down)?|quit|exit|shut(?: down)?) (.+?)(?: down)?(?: on ${YOURS})?`), closeOne: dx(`(?:close(?: down)?|quit|exit|shut(?: down)?) (?:the|that|this) (?:docked (?:app|window)|(?:app|window|one)(?: that(?:'s| is)| you have)? docked|app on ${YOURS})`),
  up: /^(?:bring up|pull up|bring forward|show(?: me)?) (.+)$|^bring (.+?) (?:up|forward|to the front)$|^(?:open|go to) ((?:the |my )?claude(?: app| window| desktop)?)$/,
  list: dx(`(?:what|which)(?: (?:apps?|windows?|else))?(?:'s| is| are|'re)(?: (?:currently|still|now))? (?:docked|(?:in|on) (?:the|your) dock)(?: ${ONTO})?|(?:what|which)(?: (?:apps?|windows?|else))? (?:do you have|have you got|have you)(?: (?:currently|still))? docked|(?:is|are)(?: there)? (?:anything|something|any (?:apps?|windows?))(?: (?:still|currently))? docked`
    + `|(?:what|which) (?:apps|windows)(?: are|'re| do you have|(?: of mine)? are)(?: (?:still|currently))? on ${YOURS}|(?:list|show me|tell me) (?:the |your |my )?docked apps|(?:show|tell) me what(?:'s| is) docked`), isIt: dx(`is (.+?)(?: (?:still|currently))? (?:(docked)|${ONTO})`),
};
// a word heard for "dock" or "undock" (seen: "dog Claude", "dot Chrome"): believed only where apps follow, see dockIntent
const HEARD = [[/^(?:un[ -]do[ck]{1,2}|undo[ckg]|undoch|un[ -]?d[ou](?:g|ck)|on do(?:ck|c|g|k)|undo)[, ]+/, 'undock '], [/^(?:do[cgkt]|docks|docs|duck)[, ]+/, 'dock ']];
// One clause: { put, off, only, close: names; list, all }, or null. gone: the clause before it took something off, so
// "put Spotify on" says enough; prev: the apps named just before, which "it" is then.
function dockClause(raw, PC, gone, prev) {
  let c = raw.replace(POLITE, '').replace(AFTERWARDS, '').replace(/^(dock|undock|embed),? /, '$1 ').replace(/[, ]+$/, '').replace(/^(dock|put|show(?: me)?) (.+) where (.+) is$/, '$1 $2 instead of $3'), m;
  const have = docked(), some = (l, p) => (l.some(p) ? l.filter(p) : l), seen = some(have, (e) => !e.away);      // ("it" is one that can be seen)
  const last = (some(seen, (e) => !e.under).pop() || { name: '' }).name, it = (w) => (prev ? prev : !last || (/\bthis\b/.test(w) && seen.length > 1) ? null : [last]);
  const isIt = (s) => dx(IT).test(s), names = (s, said, beside) => {
    const list = String(s || '').split(beside ? /\s*(?:, and |, | and then | then | and | plus | & | as well as | next to | beside | alongside | (?:along |together )?with | by )\s*/ : /\s*(?:, and |, | and then | then | and | plus | & | as well as )\s*/).map((x) => appName(x, PC, said));
    return list.length && list.length <= 3 && list.every(Boolean) ? [...new Set(list)] : null;
  };
  const those = (s, said) => (isIt(s) ? it(s) : names(s, said));                             // names, or "it"
  const here = (s) => { const l = those(s); return l && l.every(isDocked) ? l : null; };     // the same, all of them docked
  const as = (k, l) => (l ? { [k]: l } : null);
  const change = (a, b) => (a && b && !a.some((x) => b.some((y) => keyOf(x) === keyOf(y))) ? { put: b, off: a } : null);
  const far = have.filter((e) => e.back).sort((a, b) => b.back - a.back), near = have.some((e) => !e.away), d = depth(c);
  if (CHANGE.test(c) && far.length && seen.length === 1 && near) return { front: [far[0].name], back: [last] };
  if (SHOW_ALL.test(c) && have.length) return far.length ? { front: ['all'] } : { list: true };
  if (d) {
    if (d.all && (d.back ? near : far.length)) return { [d.back ? 'back' : 'front']: ['all'], ...(/app/.test(d.what) ? {} : { also: { do: 'depth', back: d.back, all: true } }) };
    if (isIt(d.what)) return !prev && (d.back ? near : far.length && !(far[0].back * 1e3 < pageBack)) ? { [d.back ? 'back' : 'front']: [] } : null;
    const l = here(d.what); if (l) return d.back ? { back: l } : far.some((e) => l.some((x) => e.keys.includes(keyOf(x)))) ? { front: l } : { put: l };
  }
  if (D.list.test(c)) return { list: true };
  if ((m = D.isIt.exec(c))) return (m[2] ? names(m[1], true) : here(m[1])) && { list: true };
  if ((m = D.but.exec(c))) return as('only', names(m[1], true));
  if ((m = D.only.exec(c))) {                       // (no word of docking in it: only while something is, and not "just leave Chrome" or "I only want Chrome", an answer)
    const plain = !/^dock|\bdock |docked$/.test(c) && !new RegExp(`${ONTO}$`).test(c), l = names(m.slice(1).find(Boolean), /\bdock/.test(c));
    if (l && (!plain || (/^(?:only keep|(?:keep|leave) only) /.test(c) && l.some(isDocked)))) return { only: l };
    if (l) return null;
  }
  if ((m = D.undock.exec(c))) {
    const s = String(m[1] || '').replace(new RegExp(` ${AWAY_FROM}$`), '').replace(D.leave, '');
    if (!s || dx(`${ALL}|${THEIR_APPS}`).test(s)) return { all: true };
    if (/^(?:both(?: of them)?|them both)$/.test(s)) return seen.length === 2 ? { off: seen.map((e) => e.name) } : null;
    return isIt(s) ? as('off', it(s)) && { off: it(s), it: !prev } : as('off', names(s, true));
  }
  if ((m = D.first.exec(c))) return change(those(m[1], true), names(m[2].replace(new RegExp(` ${ONTO}$`), '')));
  if ((m = D.instead.exec(c))) {
    const dock = /^(?:dock|embed) /.test(c), at = new RegExp(` (?:${ONTO}|docked)$`), said = dock || at.test(m[1]) || at.test(m[2]);
    const a = isIt(m[2]) && seen.length > 1 ? null : those(m[2].replace(at, ''), dock), b = names(m[1].replace(at, ''), dock);
    return a && b && (said || a.some(isDocked)) ? change(a, b) : null;
  }
  if ((m = D.replace.exec(c) || D.swap.exec(c))) {
    let a = isIt(m[1]) && seen.length > 1 ? null : those(m[1]), b = names(m[m.length - 1]);
    if (!a || !b || (!a.some(isDocked) && !b.some(isDocked))) return null;
    if (/^(?:with|and)$/.test(m[2]) && a.every(isDocked) && b.every(isDocked)) return null;       // (which side each is on: not a thing it can do)
    if (!a.some(isDocked)) [a, b] = [b, a];                                                  // ("swap Spotify for Chrome" with Chrome there: said the other way round)
    return change(a, b);
  }
  if ((m = D.dock.exec(c))) {
    const s = m[1].replace(new RegExp(` (?:${ONTO}|${NEAR})$`), '').replace(/ (?:next to|beside|alongside|with) (?:it|that|the other(?: one| app)?)$/, '').replace(AFTERWARDS, '');
    if (/ instead$/.test(s)) { const l = names(s.replace(/ instead$/, ''), true); return gone || !have.length ? as('put', l) : seen.length === 1 ? change([last], l) : null; }
    return prev && isIt(s) || prev && s === 'them' ? { put: prev } : as('put', names(s, true, true));
  }
  if ((m = D.put.exec(c))) { const l = prev && dx(`${IT}|them`).test(m[1]) ? prev : names(m[1].replace(AFTERWARDS, '').replace(/ back$/, '')); if (l && (l.every(isWellKnown) || PLAIN.test(c))) return { put: l }; }
  if ((m = /^(?:put|show(?: me)?) (.+?) (?:next to|beside|alongside|with) (.+)$/.exec(c))) { const a = names(m[1]), b = names(m[2]); if (a && b && b.every(isDocked)) return { put: [...a, ...b.filter((x) => !a.includes(x))] }; }
  if (gone && (m = /^(?:put|show(?: me)?|bring|open) (.+?)(?: (?:on(?: it)?|up|in|here|there|instead|in its place))*$/.exec(c))) { const l = names(m[1]); if (l && l.every(isWellKnown)) return { put: l }; }
  // "take everything off your screen": their apps when some are there, otherwise his own pages (the display's "hide")
  if (D.goneAll.test(c)) return have.length ? { off: have.map((e) => e.name), asleep: true } : null;
  if (D.all.test(c) || (have.length && D.windows.test(c))) return { all: true };
  if (D.everything.test(c)) return have.length ? { all: true } : { hide: true };
  if (have.length && dx(`take ${ALL} off`).test(c)) return { all: true };
  if ((m = D.off.exec(c))) {
    if (isIt(m[1])) return /^(?:take|get|pull) | (?:app|window) /.test(c) ? as('off', it(m[1])) && { off: it(m[1]), it: !prev } : null;
    const l = names(m[1]);                                                                   // (Claude not docked: one of his terminals may be meant)
    return l && !(l.includes('claude') && !isDocked('claude')) ? { off: l } : null;
  }
  if (have.length && D.gone.test(c)) return as('off', it(c)) && { off: it(c), it: !prev, asleep: HIDE.test(c) };
  if ((m = D.back.exec(c))) return as('off', names(m[1]));
  // ("put that on my screen" is said of a picture, a file, the window in front: "it" is the app only when it goes back)
  if ((m = D.mine.exec(c))) return isIt(m[1]) && !m[2] && !prev && !/ docked /.test(m[1]) ? null : as('off', here(m[1]));
  if ((m = D.backAfter.exec(c)) && !isIt(m[1])) return as('off', here(m[1]));                  // ("put it back" is an undo)
  if ((m = D.offAfter.exec(c)) && !(isIt(m[1] || m[2]) && !/^(?:take|get) .* off$/.test(c))) {      // ("take that down" is a note, "pull it off" a saying)
    const l = here(m[1] || m[2]); return l && { off: l, it: isIt(m[1] || m[2]) && !prev };
  }
  if (D.closeOne.test(c)) return seen.length === 1 ? { close: [last] } : null;
  if ((m = D.close.exec(c))) { const l = isIt(m[1]) ? null : here(m[1]); return l && l.length === 1 ? { close: l } : null; }
  if ((m = D.hide.exec(c))) { const l = isIt(m[1]) ? null : here(m[1]); return l && { off: l, asleep: true }; }
  if ((m = D.up.exec(c))) { const s = m[1] || m[2] || m[3]; return isIt(s) ? null : as('put', here(s)); }       // (docked already: this brings it over the screen)
  return null;
}
let pageBack = 0;                                         // when a window of the screen itself was sent to the back: "bring it to the front" is the last one sent
function dockIntent(t, PC) {
  t = t.replace(/\b(claude|cloud|google|vs), (?=desktop\b|chrome\b|code\b)/g, '$1 ');        // (one name, said with a pause in it)
  const DOCK = A.tool('dock.py');
  if (!DOCK || t.length > 160) return null;
  const go = (...a) => ({ run: [DOCK, ...a], cat: 'done', speakOut: true });
  const clause = (s, gone, prev) => {
    const r = dockClause(s, PC, gone, prev);
    if (r) return r;
    const c = s.replace(POLITE, '');
    for (const [heard, verb] of HEARD) {
      if (!heard.test(c)) continue;
      const h = dockClause(c.replace(heard, verb), PC, gone, prev), l = h && (h.put || h.off || h.only);
      // (a hyphen or a space in it is only spelling; "undo Chrome" is that only while Chrome is docked)
      // (nor "dog photos", "doc Word": only apps that are docked, or known and no everyday word)
      if (/^un[ -]dock\b/.test(c) ? h : l && !h.it && l.every((x) => isDocked(x) || (!/^undo /.test(c) && DOCKABLE.has(x) && !EVERYDAY.test(x)))) return h;
    }
    return null;
  };
  let r = clause(t);
  if (!r) {                                               // "undock Chrome and dock Spotify", "open VS Code and dock it"
    const parts = t.split(NEXT_CLAUSE);
    if (parts.length < 2 || parts.length > 4) return null;
    let put = [], off = [], all = false, prev = null, opened = [], back = null, front = [], also = null;
    for (const s of parts) {
      const o = /^(?:open(?: up)?|start|launch) (.+)$/.exec(s.replace(POLITE, '').replace(AFTERWARDS, '')), c = clause(s, all || off.length > 0, prev), l = !c && o ? o[1].split(/, | and /).map((x) => appName(x, PC)) : [''];
      if (l.every(Boolean)) { prev = l; opened.push(...l); continue; }
      const w = !c && words(s);                           // ("put this in the background and dock Chrome", with a page in hand)
      if (w && w.skynet.do === 'depth') { also = w.skynet; pageBack = also.back ? Date.now() : 0; prev = null; continue; }
      if (c && (c.back || c.front)) { also = c.also || also; if (c.back) back = [...(back || []), ...c.back]; front.push(...(c.front || [])); prev = c.back || c.front; if (!prev.length) prev = null; continue; }
      if (!c || c.asleep || !(c.put || c.off || c.all)) return null;
      put.push(...(c.put || [])); off.push(...(c.off || [])); all = all || !!c.all; prev = c.put || c.off || null;
    }
    put = [...new Set(put)]; off = [...new Set(off)];
    if (opened.some((x) => !put.includes(x)) || put.length > 3 || put.some((x) => off.includes(x))) return null;
    if ((back || front.length || also) && (off.length || all || !(put.length || front.length))) return null;
    if (back || front.length || also) r = { back, also, ...(put.length ? { put: [...put, ...front] } : { front }) };
    else r = all ? (put.length ? { only: put } : { all }) : { ...(put.length ? { put } : {}), ...(off.length ? { off } : {}) };
  }
  if (r.back || r.front || r.also) {                      // (two sentences: what went to the back, and what came)
    const last = r.back ? (r.put || r.front ? ['--back', ...r.back] : r.back) : [];
    return { ...go(r.put ? 'put' : r.front ? 'front' : 'back', ...(r.put || r.front || []), ...last), lines: 2, ...(r.also ? { also: r.also } : {}) };
  }
  if (r.hide) return { display: 'hide' };
  if (r.list) return go('list');
  if (r.only) return go('only', ...r.only);
  if (r.close) return go('close', ...r.close);
  if (r.put) return go('put', ...r.put, ...(r.off ? ['--off', ...r.off] : []));
  if (r.asleep) return go('off', '--asleep', ...r.off);
  return r.all || (r.it && docked().length === 1) ? go('off') : go('off', ...r.off);
}
// Beyond clicks (1 Dec 2026), the phrases that need no model:
//   watches (features/presence/watch.py): "tell me when the download finishes", "what are you watching?", "stop watching the build"
//   workspaces (app/features/abilities/pc/workspace.py): "save this as my trading workspace", "set me up for trading", "my workspaces"
//   his day (features/presence/dayreport.py): "what did you do today?" ("anything waiting on me?" is his mind's: mail and people are in that too)
//   files (app/features/abilities/pc/files.py): "what did I just download?"
// Every other "tell me when ...", "find the file ..." is the mind's, which has the same tools.
let wsNames = null, wsAt = 0;
function workspaces() {
  if (!wsNames || Date.now() - wsAt > 15e3) {
    try { wsNames = Object.keys(JSON.parse(fs.readFileSync(path.join(P.CONFIG, 'workspaces.json'), 'utf8').replace(/^﻿/, ''))); } catch { wsNames = []; }
    wsAt = Date.now();
  }
  return wsNames;
}
function beyondIntent(t) {
  let m;
  const WATCH = path.join(P.PRESENCE, 'watch.py');
  const TELL = '(?:tell me|let me know|notify me|ping me|say so|give me a shout|shout)';
  if (new RegExp(`^(?:(?:can you |could you |please |assistant )?${TELL} (?:when|once|as soon as) (?:the|my|this|that) download(?:s)? (?:finishes|is finished|has finished|is done|are done|completes|is complete|ends|is ready|is over)`
    + `|watch (?:the|my|this) download(?: for me)?)(?: please)?$`).test(t)) return { run: [WATCH, 'add', 'the download', 'download'], cat: 'done', speakOut: true };
  if (/^(?:what are you (?:watching|waiting)(?: for| out for)?|what (?:watches|alerts) (?:do you have|are (?:set|running|there))|are you (?:still )?watching (?:for )?anything|(?:list|show me) (?:the |your |my )?watches)$/.test(t))
    return { run: [WATCH, 'list'], cat: 'done', speakOut: true };
  // ("stop watching the video" is about a video unless a watch is called that, or the word "watch" is the noun)
  if ((m = /^(?:stop watching|stop waiting for|cancel the watch on|cancel the watch for|forget the watch on|don'?t watch) (?:for )?(?:the |my )?([a-z0-9 .'-]{2,40})$/.exec(t))
    && (/^(?:cancel|forget) the watch/.test(t) || /^(?:everything|anything|all|all of (?:it|them)|them all)$/.test(m[1]) || watchNames().some((n) => n.includes(m[1].trim()) || m[1].trim().includes(n))))
    return { run: [WATCH, 'remove', /^(?:everything|anything|all|all of (?:it|them)|them all)$/.test(m[1]) ? 'all' : m[1].trim()], cat: 'done', speakOut: true };
  const WS = A.tool('workspace.py');
  if (WS) {
    if ((m = /^(?:(?:can you |please |assistant )?(?:save|remember|keep|store) (?:this|these windows|this layout|this setup|the layout|my windows|all this|everything)(?: layout| setup)? as (?:my |the |a )?([a-z0-9 ]{2,30}?)(?: workspace| layout| setup| mode)?)(?: please)?$/.exec(t))
      && !/\b(?:note|reminder|file|pdf|draft|page|chart)\b/.test(m[1])
      // ("remember this as important" is not a window layout: the windows are named, or the word workspace is)
      && /\b(?:windows|layout|setup|workspace|mode)\b/.test(t)) return { run: [WS, 'save', m[1].trim()], cat: 'done', speakOut: true };
    if (/^(?:what|which) workspaces (?:do i have|are there|have i got|did i save)$|^(?:list|show me) (?:my |the )?workspaces$|^my workspaces$/.test(t)) return { run: [WS, 'list'], cat: 'done', speakOut: true };
    // opening one: with the word "workspace", or a name that is one ("set me up for trading", "trading mode")
    if ((m = /^(?:(?:can you |please |assistant )?(?:set me up for|set up|open|load|switch to|start|bring up|go to|give me)(?: my| the)? ([a-z0-9 ]{2,30}?) (?:workspace|layout|setup))(?: please)?$/.exec(t)))
      return { run: [WS, 'open', m[1].trim()], cat: 'done', speakOut: true, lines: 2 };
    if ((m = /^(?:(?:can you |please |assistant )?(?:set me up for|get me set up for|get me ready for|i(?:'m| am) (?:going to|gonna) (?:do some |start )?|time for|let'?s do some|let'?s) ?(?:my |the |some )?([a-z0-9 ]{2,30}?)|([a-z0-9 ]{2,30}?) (?:mode|time))(?: please| now)?$/.exec(t))
      && workspaces().includes((m[1] || m[2] || '').trim())) return { run: [WS, 'open', (m[1] || m[2]).trim()], cat: 'done', speakOut: true, lines: 2 };
  }
  if ((m = /^(?:(?:so |and |assistant )?(?:what (?:did|have) you (?:do|done|been doing|been up to|got done)(?: for me)?|what have you been up to|what did i miss|(?:show me |how was )?(?:your|my) day(?: so far)?))( today| so far| yesterday| while i was (?:away|out|gone|asleep|sleeping))?$/.exec(t)))
    // ("what did you do?" on its own is about what he just did: it needs "today", "for me", "while I was out")
    if (!/^(?:so |and |assistant )?what (?:did|have) you (?:do|done)$/.test(t))
    return { run: [path.join(P.PRESENCE, 'dayreport.py'), /yesterday/.test(m[1] || '') ? 'yesterday' : 'today', '--or-mind'], cat: 'done', speakOut: true, lines: 2, page: 'my-day.html' };
  if (/^(?:what (?:are|do) you (?:keeping an eye on|keep an eye on|looking out for|look out for|tracking|track|monitoring|monitor|checking|check)(?: for me)?(?: by yourself| on your own| in the background)?|what(?:'s| is) on your (?:watch ?list|radar)|(?:show me |list )?(?:your|my) lookouts)$/.test(t))
    return { run: [path.join(P.PRESENCE, 'lookouts.py')], cat: 'done', speakOut: true, lines: 2, page: 'lookouts.html' };
  // his own plan for them (mind/agenda.py): "what's your plan?", "what are you planning?"
  if (/^(?:what(?:'s| is) your plan(?: for (?:me|today|the day|this week))?|what are you (?:planning|up to)(?: for me| today)?|what are you going to do (?:for me|today)|(?:show me |what(?:'s| is) on )?your (?:plan|agenda)(?: for me)?|what do you have planned(?: for me)?)$/.test(t))
    return { run: [path.join(P.MIND, 'agenda.py'), 'list'], cat: 'done', speakOut: true, page: 'my-plan.html' };
  // working together: the desk, the week, his standing, and his own score (time given back, speed, cost)
  if (/^(?:what(?:'s| is) on my desk|(?:show me |show )?my desk|what(?:'s| is) waiting for my decision|how many decisions (?:are waiting|do i have))$/.test(t))
    return { run: [path.join(P.MIND, 'desk.py'), 'list'], cat: 'done', speakOut: true, lines: 1, page: 'desk.html' };
  // answered from his own last look when it is recent (features/presence/lastlook.py: otherwise it exits 3 and the mind looks
  // now), and who wrote, from the chats themselves (features/presence/msgwatch.py: names and a count, nothing read out)
  if (/^(?:(?:are there |is there |do i have |did i get |have i got )?(?:any|anything)(?: new| important| urgent)* (?:e-?mails?|mails?|in my inbox|in the inbox)(?: today| for me)?(?: that needs? me| that needs? (?:my )?attention| i (?:need|have) to (?:answer|see|deal with))?|what(?:'s| is) new in my (?:inbox|e-?mail|mail)|anything in my (?:inbox|e-?mail|mail)(?: that needs me)?)$/.test(t))
    return { run: [path.join(P.PRESENCE, 'lastlook.py'), 'inbox'], cat: 'done', speakOut: true, lines: 1 };
  if (/^(?:(?:any|what(?:'s| is) the) (?:news|update|updates|word) on my (?:parcels?|packages?|deliver(?:y|ies)|orders?)|where (?:are|is) my (?:parcels?|packages?)|(?:what(?:'s| is) )?the status of my (?:parcels?|packages?|deliver(?:y|ies)))$/.test(t))
    return { run: [path.join(P.PRESENCE, 'lastlook.py'), 'parcels'], cat: 'done', speakOut: true, lines: 1 };
  if (/^(?:(?:do i have |are there |have i got )?any (?:new |unread )?(?:messages|whatsapps?|texts|chats)(?: for me)?|who (?:wrote|texted|messaged|has written)(?: to)?(?: me)?|did (?:anyone|anybody|someone) (?:write|text|message)(?: to)?(?: me)?|any(?:thing)? new on whatsapp)$/.test(t))
    return { run: [path.join(P.PRESENCE, 'msgwatch.py'), 'now'], cat: 'done', speakOut: true, lines: 1 };
  if (/^(?:what(?:'s| is) (?:my|the) plan for (?:the|this) week|(?:show me |show )?(?:my|the) week(?:'s)? plan|what(?:'s| is) my week plan|(?:show me |show )?(?:my|the) weekly plan|what did we plan(?: for (?:the|this) week)?)$/.test(t))
    return { run: [path.join(P.PRESENCE, 'weekplan.py'), 'show'], cat: 'done', speakOut: true, lines: 1, page: 'week.html' };
  if (/^(?:what do you do without asking(?: me)?|what are you allowed to do(?: on your own| without asking)?|(?:show me )?what you do without asking|what(?:'s| is) your standing(?: with me)?)$/.test(t))
    return { run: [path.join(P.GUARD, 'trust.py'), 'list'], cat: 'done', speakOut: true, lines: 1, page: 'trust.html' };
  if (/^(?:how much time (?:did|do|have) you (?:save|saved)(?: me)?(?: this week| today| so far)?|what (?:time )?did you save me(?: this week)?|where does my time go|(?:show me )?(?:the|my) time ledger|how much (?:free )?time (?:did|have) you (?:give|given) me(?: back)?(?: this week)?)$/.test(t))
    return { run: [path.join(P.PRESENCE, 'timeledger.py')], cat: 'done', speakOut: true, lines: 2, page: 'time.html' };
  if (/^(?:how fast (?:are you|do you answer|are your answers)|how (?:quick|quickly|slow) (?:are you|do you answer)|(?:what(?:'s| is) )?your (?:response|reaction|answer) time|how long do you take to answer)$/.test(t))
    return { run: [path.join(P.RUNS, 'meter.py'), 'speed'], cat: 'done', speakOut: true, lines: 2, page: 'speed.html' };
  if (/^(?:what do you cost(?: me)?|how much do you cost(?: me)?(?: a day| a month| today| this week)?|how much are you costing(?: me)?|what did you cost(?: me)?(?: today| this week)?|(?:show me )?your (?:costs?|budget)|what(?:'s| is) your budget|how much (?:have|did) you (?:use|used|spend|spent)(?: today| this week)?)$/.test(t))
    return { run: [path.join(P.RUNS, 'meter.py'), 'cost'], cat: 'done', speakOut: true, lines: 2, page: 'cost.html' };
  // what has to be paid, renewed or replaced (mind/admin.py)
  if (/^(?:(?:show me |show |list |what(?:'s| is| are) )?(?:my |the )?(?:paperwork|house admin|bills and renewals|renewals|bills)(?: coming up| due)?|what (?:bills|renewals|payments) (?:are|do i have) (?:due|coming(?: up)?)(?: soon| this (?:week|month)| next month)?|any bills (?:due|this week|this month|coming up)|what do i (?:have|need) to pay(?: soon| this month| next month)?|what(?:'s| is) (?:expiring|running out)(?: soon)?|(?:is|do i have) anything (?:to pay|to renew|expiring)(?: soon| this (?:week|month))?)$/.test(t))
    return { run: [path.join(P.MIND, 'admin.py'), 'list'], cat: 'done', speakOut: true, lines: 1, page: 'admin.html' };
  if (/^(?:(?:show me |show |review |check |go through )?my subscriptions|what do i pay (?:a|per|every|each) year|what do my subscriptions cost(?: me)?(?: a year)?)$/.test(t))
    return { run: [path.join(P.MIND, 'admin.py'), 'review'], cat: 'done', speakOut: true, lines: 1 };
  // their goals (mind/goals.py) and their week at the PC (features/presence/lifeweek.py)
  if (/^(?:what are my goals|(?:show|list)(?: me)? my goals|my goals|what am i working towards?|where are we (?:on|with) my goals)$/.test(t))
    return { run: [path.join(P.MIND, 'goals.py'), 'list'], cat: 'done', speakOut: true, page: 'goals.html' };
  if (/^(?:how (?:was|is|did) my week(?: go| going| look| been)?(?: at the pc)?|(?:show me )?my week at the pc|where did my (?:time|week) go|how much (?:time )?(?:did i spend|have i spent) (?:at|on) (?:the|my) (?:pc|computer)(?: this week)?)$/.test(t))
    return { run: [path.join(P.PRESENCE, 'lifeweek.py')], cat: 'done', speakOut: true, lines: 3, page: 'life-week.html' };
  // missions (mind/mission.py): "how is the mission going?", "show the mission", "stop the mission"
  { const MI = path.join(P.MIND, 'mission.py');
    if (/^(?:how(?:'s| is) the mission(?: going| doing| coming along)?|(?:what(?:'s| is) the )?mission status|(?:show|open)(?: me)? the missions?|where are we (?:on|with) the mission|what missions (?:are (?:open|running)|do you have))$/.test(t))
      return { run: [MI, 'show'], cat: 'done', speakOut: true, page: 'mission.html' };
    if (/^(?:stop|cancel|abort|call off|drop) the mission(?: please)?$/.test(t)) return { run: [MI, 'stop', 'last', 'they called it off'], cat: 'done', speakOut: true }; }
  const FILES = A.tool('files.py');
  if (FILES && /^(?:what did i (?:just |last )?download|what(?:'s| is| was) (?:my|the) (?:last|latest|newest) download|(?:show|list)(?: me)? (?:my |the )?(?:latest|recent|last|newest) downloads?)$/.test(t))
    return { run: [FILES, 'recent', '--in', 'downloads', '--limit', '5'], cat: 'done', speakOut: true };
  return null;
}
// ---------------- sums ----------------
// A sum said whole, worked out here (14 Dec 2026: the mind's fastest answer is 0.9 s after the request, the floor of
// one step of the model on the live benchmark, and "what is seventeen times twenty-three" needs none of it). The
// answer is certainly right or it is not given: ONLY when all of what was said is two numbers and one operation,
//   [what is | what's | how much is]  X  plus | minus | times | multiplied by | divided by | over  Y      X percent of Y
// (also 2 + 2, 17 x 23, 20% of 50; "-" and "/" only after "what is": said bare, "10 - 4" and "12/25" may be a
// score or a date). A number is digits (at most twelve, and six decimals, no comma: "1,5" is one and a half to half
// of Europe) or English words up to the thousands, said strictly ("one thousand two hundred and thirty-four", not
// "fifteen hundred", not "twenty twenty"). Anything else is the mind's: a third number, "of that", a unit, a
// currency, another language, a division by zero. Worked out in whole numbers (BigInt, scaled by the decimals), so
// 0.1 plus 0.2 is 0.3; a division that does not end is rounded to four decimals that count, and said with "about".
const UNITS = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, thirteen: 13, fourteen: 14,
  fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19 };
const TENS = { twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 };
const own = (o, k) => (Object.prototype.hasOwnProperty.call(o, k) ? o[k] : null);
function below100(w) {
  if (w.length === 1) return own(UNITS, w[0]) || own(TENS, w[0]);
  if (w.length === 2) { const t = own(TENS, w[0]), u = own(UNITS, w[1]); return t && u && u < 10 ? t + u : null; }
  return null;
}
function below1000(w) {
  if (w[1] !== 'hundred') return below100(w);
  const h = w[0] === 'a' ? 1 : own(UNITS, w[0]);
  if (!h || h > 9) return null;
  let rest = w.slice(2);
  if (!rest.length) return h * 100;
  if (rest[0] === 'and') rest = rest.slice(1);
  const r = below100(rest);
  return r ? h * 100 + r : null;
}
function wordNumber(text) {
  const w = text.split(/[ -]/);
  if (w.some((x) => !x)) return null;
  if (w.length === 1 && w[0] === 'zero') return 0;
  const i = w.indexOf('thousand');
  if (i < 0) return below1000(w);
  if (w.lastIndexOf('thousand') !== i) return null;
  const th = i === 1 && w[0] === 'a' ? 1 : below1000(w.slice(0, i));
  if (!th) return null;
  let rest = w.slice(i + 1);
  if (!rest.length) return th * 1000;
  if (rest[0] === 'and') rest = rest.slice(1);
  const r = below1000(rest);
  return r ? th * 1000 + r : null;
}
// a number as said -> { n, s }: n / 10^s, both exact; null when it is not one for certain
function sumNumber(text) {
  const d = /^(\d{1,12})(?:\.(\d{1,6}))?$/.exec(text);
  if (d) return { n: BigInt(d[1] + (d[2] || '')), s: (d[2] || '').length };
  const v = /^[a-z][a-z -]*$/.test(text) ? wordNumber(text) : null;
  return v === null || v === undefined ? null : { n: BigInt(v), s: 0 };
}
const TEN = BigInt(10);
function sumText(n, s) {                                   // n / 10^s as written: "-0.25", "391"
  const neg = n < 0, a = String(neg ? -n : n).padStart(s + 1, '0');
  const t = s ? `${a.slice(0, a.length - s)}.${a.slice(a.length - s)}`.replace(/0+$/, '').replace(/\.$/, '') : a;
  return (neg && /[1-9]/.test(t) ? '-' : '') + t;
}
const SUM_OPS = { plus: '+', '+': '+', minus: '-', '-': '-', times: '*', 'multiplied by': '*', x: '*', '×': '*', '*': '*', 'divided by': '/', over: '/', '/': '/', '÷': '/' };
function sumOf(t) {
  const m = /^(?:(what(?:['’]s| is)|how much is) )?(.+?)[,.!?]*$/.exec(t);          // ("..., please?" leaves its comma)
  if (!m) return null;
  const asked = !!m[1], body = m[2];
  let p, a, b, op;
  if ((p = /^(.+?) ?(?:%|percent|per cent) of (.+)$/.exec(body))) { a = sumNumber(p[1]); b = sumNumber(p[2]); op = '%'; }
  else if ((p = /^(.+?) (plus|minus|times|multiplied by|divided by|over) (.+)$/.exec(body))) { a = sumNumber(p[1]); b = sumNumber(p[3]); op = SUM_OPS[p[2]]; }
  else if ((p = /^(\d[\d.]*) ?([+x×*÷]) ?(\d[\d.]*)$/.exec(body)) || (asked && (p = /^(\d[\d.]*) ?([-/]) ?(\d[\d.]*)$/.exec(body)))) { a = sumNumber(p[1]); b = sumNumber(p[3]); op = SUM_OPS[p[2]]; }
  else return null;
  if (!a || !b || !op) return null;
  if (op === '%') return { a: sumText(a.n * b.n, a.s + b.s + 2) };
  if (op === '*') return { a: sumText(a.n * b.n, a.s + b.s) };
  if (op === '+' || op === '-') {
    const s = Math.max(a.s, b.s), x = a.n * TEN ** BigInt(s - a.s), y = b.n * TEN ** BigInt(s - b.s);
    return { a: sumText(op === '+' ? x + y : x - y, s) };
  }
  if (b.n === BigInt(0)) return null;                       // (nothing to say for certain: the mind's)
  const N = a.n * TEN ** BigInt(b.s), D = b.n * TEN ** BigInt(a.s);       // the answer is N / D
  let d = 4;                                                // four decimals; under one, four that count (0.00003333)
  if (N > BigInt(0) && N < D) { let z = 0; while (N * TEN ** BigInt(z + 1) < D) z++; d = z + 4; }
  if (d > 12) return null;
  for (let k = 0; k <= d; k++) { const up = N * TEN ** BigInt(k); if (up % D === BigInt(0)) return { a: sumText(up / D, k) }; }
  return { a: sumText((N * TEN ** BigInt(d) * BigInt(2) + D) / (D * BigInt(2)), d), approx: true };
}
// What was answered here without the mind (a sum), for its next request (mind/facts.js): the session never saw it,
// and "and half of that?" would stand on nothing. Taken once; not after ten minutes (it is no longer "just before").
let localDone = [];
function takeLocal() {
  const out = localDone.filter((x) => Date.now() - x.at < 10 * 60e3);
  localDone = [];
  return out;
}

// (26 Dec 2026: "take the screen" worked, "Computer, take the screen" and "No, I said take back the screen" did not)
// (27 Dec 2026: "Uh, go to sleep." was no command, for its "uh")
const UH = /^\s*(?:(?:u+h+|u+m+|e+r+m?|a+h+|h+m+)\b[\s,.…-]*)+(?=\w)|^\s*(?:ok|okay|so|well|now)\s*,\s*(?=(?:can|could|would|will) you\b|please\b)/i;
const LEAD = /^\s*(?:(?:no\W+)?(?:i|we) said\W+(?=\w+\W+\w))?(?:(?:hey |ok |okay )?(?:assistant|computer)\s*,\s*(?:you can )?)?/i;
// "Go to sleep", "mute yourself", or both in one breath. The sentence is cut into its parts; his name, a yes or a no and the small
// words round each part are taken off, and every part must itself be one of the two: with anything else asked for, it is the mind's.
// (A name in it, a no before it, a yes or an "and" once made such a sentence no command at all.)
const SLEEP = /^(?:you (?:can|may) )?(?:(?:go|get|switch|change|turn|enter|put yourself|set yourself)(?: back)?(?: to| in| into| on)? (?:the )?(?:idle|idol|idyll|sleep|standby)(?: mode)?|turn (?:on )?(?:idle|standby)(?: mode)?(?: on)?|(?:idle|standby|sleep) mode(?: on)?|sleep|have a rest|nap time)$/;
const HUSHED = /^(?:you (?:can|may) )?(?:(?:mute|meet|moot) (?:yourself|your self)|mute your(?: own)? voice|(?:turn|switch) your(?: own)? voice off|(?:be|stay|go) muted?)$/;      // ("meet yourself": how it was heard)
const ROUND = /^(?:yes|yeah|yep|sure|no|nope|ok|okay|alright|all right|right|well|so|now|then|just|please|and|also|uh+|um+|thanks|thank you|(?:can|could|would|will) you)(?: |$)/;
const TAIL = /(?:^| )(?:please|now|again|for now|for a (?:bit|while)|too|as well|thanks|thank you)$/;
function restAsked(said) {
  const own = String(P.assistant()).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const name = `(?<![\\p{L}\\p{N}])(?:hey |ok |okay )?(?:${own}|assistant)(?![\\p{L}\\p{N}'])`;
  const text = String(said || '').replace(/[\u2018\u2019]/g, "'").replace(new RegExp(`\\bmute ${name}`, 'iu'), 'mute yourself').replace(new RegExp(name, 'giu'), ',').toLowerCase();
  const all = text.split(/[.!?]+(?:\s+|$)/).filter((s) => /\w/.test(s)), got = {};
  for (const [i, sentence] of all.entries()) {
    if (i < all.length - 1 && /^\W*(?:no|nope|don'?t|do not|stop|never ?mind)\b/.test(sentence)) continue;      // (what they did not want, said first)
    for (let p of sentence.split(/[,;:\u2026]+|\s+(?:and|then)\s+/)) {
      p = p.replace(/\s+/g, ' ').trim();
      if ((got.pcmode || got.selfMute) && /^(?:no|nope)\b/.test(p)) return null;                                      // ("Go to sleep? No.": taken back)
      for (let was = null; was !== p;) { was = p; p = p.replace(ROUND, '').replace(TAIL, '').trim(); }
      p = p.replace(/^(.{4,40}?)(?: (?:please )?\1)+$/, '$1');
      if (!p || /^(?:don'?t|do not) wake up\b/.test(p)) continue;
      if (SLEEP.test(p)) got.pcmode = 'idle'; else if (HUSHED.test(p)) got.selfMute = true; else return null;
    }
  }
  return got.pcmode || got.selfMute ? got : null;
}
function localIntent(said) {
  const raw0 = String(said || '');
  const raw = P.asKnown(String(said || '')).replace(UH, '').replace(UH, '').replace(LEAD, '').replace(UH, ''), t = norm(raw);
  if (!t) return /^\W*(?:(?:hey|ok|okay|hi|hello)\W+)?assistant\W*$/i.test(String(raw)) ? { presence: 'here' } : null;
  { const r = restAsked(said) || restAsked(raw); if (r) return r; }
  // their apps on his screen: before the terminals ("hide Claude" is the app while that is docked) and before "close
  // what is shown". An instant command of their own with the same words still comes first.
  { const dk = dockIntent(t, A.tool('pcctl.py')); if (dk) return (dk.run && dk.run[1] !== 'off' && t.split(/\s+/).length <= 12 && shortcutIntent(t)) || dk; }
  { const w = words(t); if (w) { if (w.skynet.do === 'depth') pageBack = w.skynet.back ? Date.now() : 0; return w; } }      // said to the brain on the screen, and its terminals
  if (closeIntent(t)) return { display: 'hide' };          // checked first: he says it in many longer ways
  { const sum = sumOf(t);                                 // a sum said whole (before the length limit: a number in words is long)
    if (sum) {
      localDone.push({ q: String(raw).replace(/[\[\]"\s]+/g, ' ').trim().slice(0, 160), a: sum.a, approx: !!sum.approx, at: Date.now() });
      if (localDone.length > 3) localDone.shift();
      const say = `${sum.approx ? 'about ' : ''}${sum.a.replace(/^-/, 'minus ')}.`;
      return { speak: say[0].toUpperCase() + say.slice(1), cat: 'done', local: { q: String(raw).trim(), a: sum.a, approx: !!sum.approx } };
    } }
  if (t.split(/\s+/).length > 12) return null;
  const sc = shortcutIntent(t); if (sc) return sc;
  const PC = A.tool('pcctl.py');
  const pc = (...a) => (PC ? { run: [PC, ...a] } : null);
  const withPc = (o, ...a) => { const r = pc(...a); return r ? { ...r, ...o } : null; };
  let m;
  // a focus block (features/presence/focus.js): "focus on the report for 45 minutes", "focus for an hour", "start a block on Spanish"
  // Only with a length ("for 45 minutes", "for an hour and a half") or the word "block": "focus on this", "let's focus
  // on the budget" and "I want to focus on my health" are things to say to the mind, not forty-five minutes of silence.
  if ((m = /^(?:(?:ok(?:ay)? |assistant )?(?:let'?s |i (?:want|need) to |i'?m going to |time to |help me )?focus|((?:start|begin|give me) a (?:focus )?block))((?: (?:on|for) .+)?)$/.exec(t))) {
    const NUM = { a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, ten: 10, fifteen: 15, twenty: 20, 'twenty five': 25, thirty: 30, 'thirty five': 35, forty: 40, 'forty five': 45, fifty: 50, 'fifty five': 55,
      sixty: 60, ninety: 90, 'half a': 0.5, 'half an': 0.5 };
    const d = /\bfor (\d+(?:\.\d+)?|half an?|an?|[a-z]+(?:[ -](?:five))?) ?(minutes?|mins?|hours?|hrs?|h)( and a half)?\b/.exec(m[2]);
    const num = d ? (/^\d/.test(d[1]) ? parseFloat(d[1]) : NUM[d[1].replace('-', ' ')]) : null;
    const hours = d && /^h/.test(d[2]);
    const n = num ? num * (hours ? 60 : 1) + (d[3] ? (hours ? 30 : 0.5) : 0) : (m[1] && !d ? 45 : 0);
    const what = m[2].replace(d ? d[0] : '', ' ').replace(/^ *(?:on|for) /, ' ').replace(/\s+/g, ' ').trim();
    if (n >= 5 && n <= 240 && !/\b(?:window|screen|monitor|tab)\b/.test(what)) return { focus: { op: 'start', mins: Math.round(n), what: what.slice(0, 60) } };
  }
  if (/^(?:stop|end|cancel|finish|leave) (?:the |my |this )?(?:focus(?: block| session)?|block)$|^(?:stop focusing|i(?:'m| am) done (?:focusing|with the block))$/.test(t)) return { focus: { op: 'stop' } };
  if (/^how (?:long|much time)(?: is| do i have)? left(?: (?:in|on|of) (?:the|my|this) (?:focus|block|session))?$/.test(t)) return { focus: { op: 'left' } };
  // quiet / focus mode
  if ((m = /^(?:turn on |enable |start |go (?:in)?to |switch to |activate )?(?:quiet|focus|do not disturb|don'?t disturb) mode(?: on)?(?: for (\d+|an?|half an) (minute|min|hour|hr)s?)?$/.exec(t))) {
    let mins = 0;
    if (m[1]) { const n = /half/.test(m[1]) ? 0.5 : num(m[1]) || 1; mins = /^h/.test(m[2]) ? n * 60 : n; }
    return { quiet: true, minutes: mins, cat: 'quietOn' };
  }
  // ("be quiet for a while, I need to focus" muted him until they said the one word that lifts it: for a while is an hour)
  if ((m = /^(?:(?:please |just |can you |could you )*(?:be|keep|stay|go) quiet(?: please)?|(?:please )?(?:don'?t|do not) (?:disturb|interrupt|bother) me|(?:quiet|silence)(?: please)?|(?:give me|i need) (?:some |a bit of )?(?:quiet|peace(?: and quiet)?)),?(?: for (?:a while|a bit|now|the next (?=\S)|(?=\S))(?:(\d+|an?|half an|ten|fifteen|twenty|thirty|forty|sixty|two|three) (minute|min|hour|hr)s?)?)(?: please)?(?:[,.]? (?:i|because|while|so) .{1,60})?$/.exec(t))) {
    const n = !m[1] ? 60 : /half/.test(m[1]) ? 0.5 : num(m[1]) || 1;
    return { quiet: true, minutes: m[2] && /^h/.test(m[2]) ? n * 60 : n, cat: 'quietOn' };
  }
  if (/^(?:turn off |disable |end |stop |leave |exit |switch off )(?:quiet|focus|do not disturb|don'?t disturb) mode$|^(?:quiet|focus|do not disturb) mode off$/.test(t)) return { quiet: false, cat: 'quietOff' };
  // one app's volume: "spotify louder", "turn chrome down", "spotify volume 40", "mute discord"
  const APPV = { spotify: 'spotify', music: 'spotify', chrome: 'chrome', browser: 'chrome', edge: 'msedge', discord: 'discord', steam: 'steam', teams: 'teams', zoom: 'zoom', vlc: 'vlc', stremio: 'stremio', game: '' };
  const appOf = (w) => (w in APPV ? APPV[w] : null);
  if ((m = /^(?:make |turn |put )?(?:the )?(spotify|music|chrome|browser|edge|discord|steam|teams|zoom|vlc|stremio)(?: volume| sound)? (louder|up|higher|quieter|down|lower|softer)(?: a bit| a little)?$|^(?:turn|make) (?:the )?(spotify|music|chrome|browser|edge|discord|steam|teams|zoom|vlc|stremio)(?: volume| sound)? (up|down|louder|quieter)$/.exec(t)) && appOf(m[1] || m[3])) {
    const dir = /louder|up|higher/.test(m[2] || m[4]) ? 'up' : 'down';
    return withPc({ cat: 'volume' }, 'appvolume', appOf(m[1] || m[3]), dir);
  }
  if ((m = /^(?:set |put )?(?:the )?(spotify|music|chrome|browser|edge|discord|steam|teams|zoom|vlc|stremio)(?: volume| sound)?(?: to| at)? (\d{1,3})(?: ?%| percent)?$/.exec(t)) && appOf(m[1])) return withPc({ cat: 'volume' }, 'appvolume', appOf(m[1]), 'set', m[2]);
  if ((m = /^(?:can you )?(increase|raise|boost|bump up|lower|decrease|reduce)(?: the)? (spotify|music|chrome|browser|edge|discord|steam|teams|zoom|vlc|stremio)(?:'s)?(?: volume| sound)?(?: a bit| a little)?$/.exec(t)) && appOf(m[2]))
    return withPc({ cat: 'volume' }, 'appvolume', appOf(m[2]), /increase|raise|boost|bump/.test(m[1]) ? 'up' : 'down');
  if ((m = /^(mute|unmute|silence) (?:the )?(spotify|music|chrome|browser|edge|discord|steam|teams|zoom|vlc|stremio)$/.exec(t)) && appOf(m[2])) return withPc({ cat: 'volume' }, 'appvolume', appOf(m[2]), m[1] === 'unmute' ? 'unmute' : 'mute');
  // volume
  if ((m = /^(?:turn |set |put )?(?:the )?(?:volume|sound)(?: (?:up|down))?(?: to| at)? ?(\d{1,3})(?: ?%| percent)?$/.exec(t))) return withPc({ cat: 'volume' }, 'volume', 'set', m[1]);
  if (/^(?:turn |set |put )?(?:the )?(?:volume|sound) up$|^(?:turn it up|louder|volume up|a bit louder|raise the volume)$/.test(t)) return withPc({ cat: 'volume' }, 'volume', 'up');
  if (/^(?:turn |set |put )?(?:the )?(?:volume|sound) down$|^(?:turn it down|quieter|volume down|a bit quieter|lower the volume)$/.test(t)) return withPc({ cat: 'volume' }, 'volume', 'down');
  // his own voice: "mute yourself" mutes him, "unmute yourself" lifts it, and while he is muted a bare "unmute"
  // means him, not the PC's sound. (26 Dec 2026, a week of logs: muted, he told them in writing to say "unmute";
  // said, it went to the PC's volume, and nothing they could say brought his voice back.) Neither asks first. Not
  // "talk" or "speak" by themselves: nothing shows they are meant that way. While he is muted a whole sentence that
  // asks him to speak again means the same (that week it went to the mind, whose answer nobody heard); when he is
  // not, it is the mind's as ever. Done in mind/local-actions.js, and only for words that were said.
  if (/^(?:unmute yourself|unmute your(?: own)? voice|(?:turn|switch) your(?: own)? voice(?: back)? on)(?: please| now| again)*$/.test(t)
      || (selfMuted() && /^(?:unmute|(?:i (?:want|need) you to|i(?: would|'d|d) like you to|you can|you may) (?:talk|speak)(?: again| to me| out loud)*|(?:talk|speak)(?: again| to me| out loud)+|stop being quiet)(?: please| now| again)*$/.test(t))) return { selfMute: false };
  // (called by name first, "you can" is gone from it: "talk again")
  const later = /\b(?:when|once|after|until|till|as soon as|if|unless|not|don't|in (?:an?|\w+) (?:minutes?|hours?|while|bit))\b/i.test(raw0);      // ("once my call is over, you can talk")
  const mayTalk = !later && /^(?:.{0,24}|.{0,60}[,.!;] ?(?:so |and |now )*)\byou (?:can|may) (?:talk|speak)(?: again| now)*\W*$/i.test(raw0);
  if (selfMuted() && mayTalk) return { selfMute: false };
  // (what he was quiet for is over: "the meeting is done", "I'm off the phone")
  const isOver = !/\?\W*$/.test(raw0) && /^(?:(?:okay|ok|right|so|well),? )*(?:(?:my|the|our) (?:call|meeting|phone call|film|movie|class|lesson|interview)(?: is|'s|s| has)? (?:over|done|finished|ended)|(?:i am|i'm|im) (?:off|done with|out of) (?:my|the) (?:call|phone|meeting))(?: now)?$/.test(t);
  if (isQuiet(true) && (mayTalk || isOver || /^(?:(?:you can |you may )?(?:talk|speak)(?: again| to me| out loud)+|stop being quiet)(?: please| now| again)*$/.test(t))) return { quiet: false, cat: 'quietOff' };
  // (15 Dec 2026: both went to the one mute key, which only switches: "unmute" with the sound on muted the PC)
  if ((m = /^(un)?mute(?: (?:the )?(?:sound|volume|pc|computer|it))?$/.exec(t))) return withPc({ cat: 'volume' }, 'volume', 'mute', m[1] ? 'off' : 'on');
  // media
  if (/^(?:play|resume|pause|continue|unpause)(?: the)?(?: music| song| track| spotify| playback)?$|^(?:pause|play) (?:it|that)$/.test(t)) return withPc({ cat: 'media' }, 'media', 'playpause');
  if (/^(?:next|skip)(?: this)?(?: song| track)?$|^skip it$/.test(t)) return withPc({ cat: 'media' }, 'media', 'next');
  if (/^(?:previous|go back|last)(?: song| track)?$|^play (?:the )?previous(?: song| track)?$/.test(t)) return withPc({ cat: 'media' }, 'media', 'prev');
  // windows
  if ((m = /^(?:snap|move|put|dock)(?: this| the)?(?: window)?(?: to)?(?: the)? (left|right)(?: side)?(?: of the screen)?$|^window (left|right)$/.exec(t))) return withPc({ cat: 'window' }, 'window', m[1] || m[2]);
  if (/^(?:maximi[sz]e|full ?screen)(?: this| the)?(?: window)?$/.test(t)) return withPc({ cat: 'window' }, 'window', 'max');
  if (/^minimi[sz]e(?: this| the)?(?: window)?$/.test(t)) return withPc({ cat: 'window' }, 'window', 'min');
  if (/^(?:restore|unmaximi[sz]e)(?: this| the)?(?: window)?$/.test(t)) return withPc({ cat: 'window' }, 'window', 'restore');
  if (/^(?:show|go to)(?: the)? desktop$/.test(t)) return withPc({ cat: 'window' }, 'window', 'desktop');
  // reminders: "remind me to X in 20 minutes" / "remind me in 20 minutes to X"
  const REMIND = path.join(P.REMINDERS, 'remind.py');
  if (!NOT_A_PLAIN_TIME.test(t)) {
    if ((m = /^(?:set (?:a )?reminder|remind me)(?: to| about| that)? (.+?) ((?:in|at) .+)$/.exec(t)) && parseWhen(m[2]))
      return { run: [REMIND, 'add', m[1], ...parseWhen(m[2])], cat: 'remind' };
    if ((m = /^remind me ((?:in|at) .+?) (?:to|about|that) (.+)$/.exec(t)) && parseWhen(m[1]))
      return { run: [REMIND, 'add', m[2], ...parseWhen(m[1])], cat: 'remind' };
  }
  // the weather and the markets: answered from the prefetched cache (mind/prefetch.js), with their card
  if (/^(?:what(?:'s| is) the weather(?: like)?(?: today| now| outside| right now| at the moment)?|how(?:'s| is) the weather(?: today| now| outside| looking)?|(?:the )?weather(?: today| now| please)?|is it (?:going to|gonna) rain(?: today)?|will it rain(?: today)?|do i need an umbrella(?: today)?|how cold is it(?: outside)?|how warm is it(?: outside)?)$/.test(t)) return { cached: 'weather', cat: 'done' };
  if (/^(?:how are the markets(?: doing| looking)?(?: today)?|how(?:'s| is) the (?:market|stock market)(?: doing| looking)?(?: today)?|(?:the )?markets?(?: update| today)?|what are the markets doing(?: today)?)$/.test(t)) return { cached: 'markets', cat: 'done' };
  // switching harness or model: "switch to OpenCode", "go back to Claude" (the harness manager resolves the name)
  if ((m = /^(?:switch|change|go back|move) (?:yourself |your brain )?(?:over )?to ([a-z0-9][a-z0-9 .-]{1,30}?)(?: again| now| please)?$|^(?:use|run on|run with|back to) ([a-z0-9][a-z0-9 .-]{1,30}?)(?: again| now| from now on| please)?$/.exec(t)) &&
      /^(?:open ?code|claude(?: code)?|g\.? ?l\.? ?m\.?|z\.? ?ai|kimi|deep ?seek|qwen|gemini|gpt|nemotron|haiku|sonnet|opus)\b/.test(m[1] || m[2]))
    return { switchTo: (m[1] || m[2]).trim() };
  // everything on this PC, and back (features/models/fulllocal.js)
  // (a bare "local model" or "local only" is an answer to something he asked, not this)
  if (/^(?:(?:please |can you |could you )?(?:run|go|switch|change|move|start|use|turn on|enter)(?: yourself| over)? (?:to |into |in |on )?(?:the |my )?(?:(?:full(?:y)?|completely)[ -]?local(?:ly)?|local(?:ly)?(?: only| mode| model)?|everything local(?:ly)?)|full[ -]local|local mode)(?: mode)?(?: on)?(?: please| now)?$|^(?:run|work) offline(?: please| now)?$|^run (?:only )?on (?:my|this) (?:pc|computer|machine)(?: only)?(?: please| now)?$/.test(t)) return { fullLocal: 'on' };
  if (/^(?:(?:go|switch|move|come|get) )?back online(?: please| now| again)?$|^go online(?: again)?$|^(?:stop|leave|exit|end|turn off|quit|switch off)(?: running| the)? (?:full(?:y)? local(?:ly)?|local(?:ly)?)(?: mode)?(?: please| now)?$|^(?:full local|local)(?: mode)? off$/.test(t)) return { fullLocal: 'off' };
  if (/^are you (?:running |working )?(?:full(?:y)? |completely )?(?:local(?:ly)?|on (?:my|this) (?:pc|computer|machine))(?: only)?(?: right now| now)?$/.test(t)) return { fullLocal: 'which' };
  // which microphone he listens to (ears/ear.js setMic)
  { const m = /^(?:(?:can|could) you )?(?:please )?(?:use|switch to|change to|go to|listen (?:to me )?(?:through|with|on|to|from)|hear me (?:through|with|on)) (?:me )?(?:the |my )?(?:(web ?cam|camera|headset|headphones?|default|windows|normal)(?:'?s)? )(?:mic|mike|microphone)(?:,? (?:please|now|instead|again))*,?$/.exec(t);
    if (m) return { mic: /cam/.test(m[1]) ? 'webcam' : /^head/.test(m[1]) ? 'headset' : '' }; }
  // how he is spoken to: By name, or Open conversation (ears/openconv.py)
  if (/^(?:(?:go|switch|change|turn on|start|use|let'?s have|let'?s do|have) )?(?:to |into |in )?(?:an )?open conversation(?: mode)?(?: on| please| now)?$|^(?:keep the conversation open|you can keep listening|stop making me say your name)$/.test(t)) return { talk: 'open' };
  if (/^(?:(?:go|switch|change|go back|back|use) )?(?:to |back to )?by[ -]name(?: mode)?(?: please| now| again)?$|^(?:turn off |stop |end )(?:the )?open conversation(?: mode)?$|^open conversation(?: mode)? off$|^only (?:listen|answer|react) when i (?:say|use) your name$/.test(t)) return { talk: 'name' };
  // his PC and Assistant: the modes (engine/run/pcmode.js)
  if (/^(?:(?:go|switch|turn on|put (?:yourself )?in(?:to)?|enter|use) )?game ?mode(?: on| please| now)?$|^i(?:'m| am) (?:going to |gonna )?(?:play|playing|gaming)(?: now)?$/.test(t)) return { pcmode: 'game' };
  if (/^(?:(?:go|switch|turn on|use) )?(?:low ?power|minimal|light|eco)(?: mode)?(?: on| please| now)?$|^(?:(?:go|switch|change|get)(?: back)?(?: to| on| in| into)? |turn on |use )?low(?: ?power)? mode(?: on| again| please| now)*$/.test(t)) return { pcmode: 'low' };
  if (/^(?:(?:go(?: back)?(?: to| on)?|switch to|use) )?(?:full|max(?:imum)?) power(?: mode)?(?: please| now)?$|^(?:use )?your best voice$/.test(t)) return { pcmode: 'max' };
  if (/^(?:(?:go|switch|change|back|go back|switch back) )?(?:to |on |in |into )?(?:automatic|auto|normal)(?: mode)?(?: please| now| again)?$|^(?:game mode|low power(?: mode)?|full power(?: mode)?) off$|^(?:i'?m )?done (?:playing|gaming)$/.test(t)) return { pcmode: 'auto' };
  if (/^(?:(?:so |and )?(?:which|what) mode (?:are you (?:running |set |working )?in|are you running(?: on)?|are you on|are you|is (?:it|that|on)|you(?:'re| are) (?:running )?in)|in (?:which|what) mode are you(?: running| set| in)?|what(?:'s| is) your (?:current )?mode|what mode is (?:on|set)|are you in (?:game|low power|full power|automatic) mode)(?: right now| now| at the moment| currently)?(?: assistant)?$/.test(t)) return { pcmode: 'which' };
  // his voice, by name, at once: "switch to Emma", "use George's voice", "change your voice to Lily", "go back to your
  // own voice" (a name he does not have goes to the mind, which can say which ones there are)
  if ((m = /^(?:(?:can|could) you |please )?(?:(?:switch|change|swap|set) (?:your voice |over )?to|change your voice to|use|talk (?:like|as|in)|speak (?:like|as|in)|go back to|try) (.+?(?:'s)? voice|your (?:own|default|normal|usual|original) voice|(?:the )?default voice|[a-z]+)(?: please| now| instead| again)?$/.exec(t)) &&
      !/\b(?:mode|power|code|claude|harness|brain|model)\b/.test(m[1]))
    return { voice: m[1] };
  // a presentation he cut short (screen/display.js agenda): "carry on", "where were we?", "back to the briefing"
  if (/^(?:(?:ok(?:ay)?|right|cool|thanks|got it|great|perfect|nice|alright)[, ]+)?(?:carry on|go on|continue|keep going|go ahead|where were we|back to (?:it|that|the (?:briefing|presentation|rest|list|overview))|(?:let's |lets )?(?:get back|go back) to (?:it|the (?:briefing|presentation|rest))|what(?:'s| is| else is) (?:next|left)|what else|and then|next point|the rest(?: of it)?|finish (?:it|the briefing|the presentation))(?: please| then| assistant)?$/.test(t)) return { agenda: 'resume', alt: calendarIntent(t) };
  // his helpers (mind/helpers.js): "are you still working on it?", "is it done?", "did you die?"
  // (26 Dec 2026: "so what's the status of what you're doing?", asked twice of a mind in the middle of a long step)
  if (/^(?:(?:hey|so|ok(?:ay)?|and|but|wait|right|well|yo|assistant)[, ]+)*(?:what(?:'s|s| is) (?:the |your )?(?:status|progress)(?: (?:of|on|with) what you(?:'re|re| are) (?:doing|working on|up to))?|(?:what|wtf|what (?:the (?:hell|heck|fuck)|exactly)) (?:are you|you(?:'re|re)) (?:actually |even |currently |still )?(?:doing|working on|up to|busy with)(?: (?:exactly|there|right now|now|at the moment))*|where (?:are you|do we stand)(?: (?:at|now))?(?: with (?:it|that|this))?|how far (?:are you|along are you)(?: with (?:it|that|this))?|what(?:'s|s| is) taking (?:you )?so long)(?: assistant)?$/.test(t)) return { helpers: true };
  if (/^(?:(?:assistant[, ]+)?(?:are|r) you still (?:working|on it|doing it|there|going|alive|busy)(?: on (?:it|that|this|the .+))?|is it (?:done|ready|finished)(?: yet)?|(?:are you|is it) (?:done|finished)(?: yet)?|how(?:'s| is) it going(?: with (?:it|that|the .+))?|how(?:'s| is) (?:that|the) (?:job|work|deep dive|research|analysis) (?:going|coming along)|what are you (?:doing|working on)(?: right now| now| in the background)?|what(?:'s| is) (?:running )?in the background|did you (?:die|crash|stop|forget)|any (?:news|progress|update)(?: on (?:it|that|the .+))?|how long (?:will it|is it going to) take|(?:(?:what(?:'s|s| is) the )|give me (?:a|the) )?status(?: update| report)?(?: (?:of|on) (?:it|that|everything|(?:the |that |all the )?(?:stuff|things?|work|jobs?|tasks?) (?:that |which )?you(?:'re| are) (?:doing|working on|running|on)))?|any updates|is anything (?:still )?running|what jobs are (?:still )?running|are (?:the|your) (?:workers|jobs) (?:done|finished)|what(?:'s| is) (?:still )?running|what are you still (?:doing|working on|running)|how are (?:the|those|your) (?:jobs|tasks|things|workers) (?:going|doing|coming along))(?: (?:right )?now)?(?: assistant)?$/.test(t)) return { helpers: true };
  if (/^(?:what|which) (?:other )?voices (?:do you have|have you got|are there|can you do|can you use)$|^(?:list|show me) (?:your|the) voices$/.test(t)) return { voices: true };
  { const c = calendarIntent(t); if (c) return c; }
  { const b = beyondIntent(t); if (b) return b; }
  // what he learned about them lately, for them to look over (memory/record/learned.py)
  if (/^what (?:did|have) you (?:learn(?:ed|t)?|noted?|written down|picked up) about me(?: this week| lately| recently| so far)?$|^(?:show me )?what you(?:'ve| have)? (?:learn(?:ed|t)|noted) about me(?: this week| lately)?$/.test(t))
    return { run: [path.join(P.RECORD, 'learned.py')], cat: 'done', speakOut: true, page: 'learned.html' };
  // taking back what he just did (app/features/abilities/pc/undo.py): "undo that", "put it back", "take that back"
  if (/^(?:(?:please |can you |assistant )?(?:undo(?: (?:that|it|this|what you(?: just)? did))?|take (?:that|it) back|put (?:it|that|them|those) back(?: where (?:it|they) (?:was|were))?|revert (?:that|it)|change it back))(?: please| assistant)?$/.test(t)) return { undo: 'last' };
  if (/^(?:please |can you )?(?:(?:undo|take back|revert) (?:the |your |my |last night's |those |these )*(?:new )?groups(?: changes?)?|(?:undo|take back|revert) (?:the |your |those |last night's )*(?:changes (?:to|in) (?:the|your|my) groups|group changes)|put (?:the|your|my) groups back)(?: (?:from|of) last night| in (?:the|your|my) brain| (?:how|as|where|like|the way) they were)*(?: please)?$/.test(t)) return { undo: 'groups' };
  if (/^(?:yes[, ]+)?(?:undo it anyway|undo it|do undo it|yes undo(?: that| it)?|go ahead and undo(?: it| that)?)$/.test(t)) return { undo: 'force' };
  { const p = presenceOf(t); if (p) return { presence: p }; }
  if (RESTART.test(t.replace(/,/g, ''))) return { restart: true };
  // time, date and small talk: answered here, no model
  if (/^(?:what(?:'s| is)? the time(?: now| right now)?|what time is it(?: now| right now)?|(?:tell me )?the time|time please)$/.test(t)) return { speak: timeWords(new Date()), cat: 'done' };
  if (/^(?:what(?:'s| is)? (?:the |today'?s )?date(?: today)?|what day is it(?: today)?|what(?:'s| is) today|what is the date today|what day is today)$/.test(t)) return { speak: dateWords(new Date()), cat: 'done' };
  if (/^(?:thanks|thank you|cheers|thanks a lot|thank you very much)(?: assistant)?$/.test(t)) return { speak: ack('thanks'), cat: 'done' };
  // feedback on his last answer, kept for the nightly self-review: "that was too long", "perfect", "that's wrong"
  if ((m = /^(?:assistant[, ]+)?(?:that(?:'s| was| is)|this (?:was|is)|you were|your answer was)(?: way| a bit| too)? (too long|too short|too slow|wrong|not what i asked|useless|bad|perfect|great|good|helpful|spot on)(?: assistant)?$|^(?:good|great|nice|perfect) (?:job|answer|one)(?: assistant)?$|^(?:perfect|spot on|exactly)(?: thanks)?$/.exec(t)))
    return { feedback: (m[1] || 'good').replace(/^(great|perfect|helpful|spot on)$/, 'good'), cat: 'thanks' };
  // the display: "show me", "show that again", "close it", "next page", "scroll down", "show me the budget page"
  if (/^(?:show|open|put|bring)(?: me)? (?:it|that|this)(?: up)?(?: again)?(?: on (?:the )?(?:screen|display))?$|^show me(?: more| again| the (?:full |whole )?(?:page|thing|list|details|report)| everything)?$|^(?:the )?full details(?: please)?$|^(?:open|show|bring up) (?:the )?(?:display|page|window|full page)$|^(?:let me see|show it)$/.test(t)) return { display: 'show' };
  if (/^(?:make (?:it|that|this) )?(?:bigger|larger)$|^(?:enlarge|maximi[sz]e|blow up) (?:it|that|this)$|^(?:full ?size|full screen)(?: it| that)?$/.test(t)) return { display: 'big' };
  if (/^(?:make (?:it|that|this) )?(?:smaller|small)$|^(?:shrink|minimi[sz]e) (?:it|that|this)$|^(?:put it in the corner|move it to the corner)$/.test(t)) return { display: 'small' };
  if (/^(?:hide|close|dismiss|clear)(?: (?:it|that|this|the (?:card|display|page)))?$|^(?:put it|take it) away$/.test(t)) return { display: 'hide' };
  if (/^close (?:the |your )?(?:assistant )?window$/.test(t)) return { display: 'closewin' };
  if (/^(?:open|show(?: it| that| me)?(?: in)?|put it (?:in|on)) (?:the |your )?assistant (?:window|app|application)$|^open (?:the |your )?(?:assistant )?window$/.test(t)) return { settings: true };
  // his stage (screen/stage.pyw): "give me the screen back" hides it, "take the screen" brings it back
  if (/^(?:(?:can you |please |assistant )?(?:give me (?:back )?(?:the|my) (?:screen|monitor|display)(?: back)?|(?:give|hand)(?: me)? (?:back (?:the|my) (?:(?:full|whole|entire) )?(?:screen|monitor|display)|(?:the|my) (?:(?:full|whole|entire) )?(?:screen|monitor|display) back)(?: to me)?|(?:i want|i(?:'d| would) like|can i have|let me have) (?:the|my) (?:(?:full|whole|entire) )?(?:screen|monitor|display) back|i need (?:the|my) (?:screen|monitor|other screen)(?: back)?|(?:hide|close|minimi[sz]e) (?:the |your )?stage|step aside|get out of the way|(?:go|move) to the corner))(?: please| assistant)?$/.test(t)) return { stage: false };
  if (/^(?:(?:can you |please |assistant )?(?:take (?:back |over |up )?(?:(?:the|your|my) (?:(?:full|whole|entire) )?|full )(?:screen|monitor|display|stage)(?: back| over)?(?: again)?|(?:show|open|bring back) (?:the |your )?(?:stage|screen)|come back(?: on (?:the|my) screen)?|you can have the (?:(?:full|whole|entire) )?screen(?: back)?))(?: please| assistant)?$/.test(t)) return { stage: true };
  // the terminal on his stage (screen/skynet.js): "open the terminal", "open Claude terminal", "close the terminal"
  if ((m = /^(?:(?:can you |could you |please |assistant )?(open|show(?: me)?|bring up|pull up|start|launch|give me|close|hide|kill|exit|quit|shut|get rid of) )(?:up )?(?:the |a |an |my |your |another )?(?:new )?(claude(?: code)? )?(?:(?:power ?shell|git ?bash|bash|cmd|command) )?(?:terminal|shell|power ?shell|git ?bash|bash|command prompt|command line|cmd)(?: (?:with|for|and start|and open|and run) (claude(?: code)?))?(?: pane| window)?(?: please| assistant)?$/.exec(t))) {
    if (/^(?:close|hide|kill|exit|quit|shut|get rid of)/.test(m[1])) return { terminal: 'close' };
    // which shell, when they name one: "open a bash terminal", "open powershell", "give me a command prompt"
    const shell = /\bbash\b/.test(t) ? 'bash' : /\bcmd\b|\bcommand prompt\b/.test(t) ? 'cmd' : /power ?shell/.test(t) ? 'powershell' : '';
    return { terminal: m[2] || m[3] ? 'claude' : 'open', ...(shell ? { shell } : {}) };
  }
  // what runs by itself: the list of it in Settings (engine/run/runs.js), and one of it on or off by its name
  if (/^(?:(?:can you |please )?(?:open|show(?: me)?|list|what are) )?(?:the |your |my |all (?:the |your |my )?)?(?:routines|automations|scheduled (?:tasks|runs|things))(?: please)?$/.test(t)
    || /^(?:(?:can you |please )?(?:show|tell) me )?(?:what|everything that|what all)(?:'s| is| are)? ?(?:runs?|running|scheduled)(?: (?:by itself|by themselves|on its own|on their own|automatically|on a schedule))(?: right now| at the moment)?$/.test(t)) return { settings: true, at: 'routines' };
  if ((m = /^(?:can you |please )?(?:(?:turn|switch) (off|on)|(stop|pause)|resume|restart) (?:all (?:of )?(?:the |your |my )?|every(?:thing that runs by itself$| ))(?:routines?|automations?|scheduled (?:tasks?|runs?|things?))?(?: and checks?)?(?: back on)?(?: please)?$/.exec(t))
    && /routine|automation|scheduled|by itself/.test(t)) return { routine: { to: m[1] || (m[2] ? 'off' : 'on'), all: true } };
  if ((m = /^(?:can you |please )?(?:turn|switch) (?:all (?:of )?(?:the |your |my )?(?:routines|automations)|everything that runs by itself) (?:back )?(on|off)(?: please)?$/.exec(t))) return { routine: { to: m[1], all: true } };
  if ((m = /^(?:can you |please )?(?:run|do) (.{3,50}?) (more|less) often(?: please)?$/.exec(t))) return { routine: { to: m[2], name: m[1] } };
  if ((m = /^(?:can you |please )?(?:(?:turn|switch) (on|off)|(stop|pause)|resume) (.{3,50}?) (?:routine|check)(?: please)?$/.exec(t)
    || /^(?:can you |please )?(?:turn|switch) (?=(.{3,50}?) (?:routine|check) (on|off)(?: please)?$)/.exec(t))) return { routine: m.length > 3 ? { to: m[1] || (m[2] ? 'off' : 'on'), name: m[3] } : { to: m[2], name: m[1] } };
  // Settings, a window on the brain's screen (screen/desktop.js: openSettings)
  if (/^(?:(?:can you |please )?(?:open|show(?: me)?|bring up|pull up) )?(?:the |your |assistant(?:'s|s)? )?(?:settings|preferences|options)(?: window| page)?(?: please| assistant)?$/.test(t)) return { settings: true };
  if (/^(?:(?:go to |show )?(?:the )?next step|next one)$/.test(t)) return { display: 'next' };   // ("go on", "carry on", "continue" are taken above: the agenda, the music)
  if (/^(?:(?:go to |show )?(?:the )?previous step|go back (?:a step|one)|back a step)$/.test(t)) return { display: 'prev' };
  if (/^(?:(?:show |give me )?more|(?:show |the )?(?:more )?details|expand(?: it| that| the card)?|show (?:me )?the rest)$/.test(t)) return { display: 'more' };
  if ((m = /^(?:go to (?:the )?)?(next|previous|last) (?:page|tab)$/.exec(t))) return { display: m[1] === 'next' ? 'next' : 'prev' };
  if ((m = /^(?:scroll|page) (down|up)(?: a bit| more)?$|^(?:scroll|go) to the (top|bottom)$/.exec(t))) return { display: 'scroll', arg: m[1] || m[2] };
  // reopening a page by its name ("show me the budget page"): only a short name and nothing that asks for something new
  // ("show me the S&P 500 today on a small card" is a request for fresh data, for the model)
  if ((m = /^(?:show|open|bring up|pull up)(?: me)? (?:the |my )?([a-z0-9&'.-]+(?: [a-z0-9&'.-]+){0,3}) (?:page|card|display|tab|report)(?: again)?$/.exec(t)) &&
      !/\b(?:today|now|tonight|current|currently|latest|live|new|fresh|updated?|small|big|large|on|in|with|for|and)\b/.test(m[1])) return { display: 'find', arg: m[1] };
  // a Chrome window Assistant opened off screen for his own work: "show Chrome", "where is Chrome"
  const CHROME = A.tool('chrome.py');
  if (CHROME && /^(?:show|bring back|bring up|where(?:'s| is)) (?:me )?(?:the )?(?:hidden )?chrome(?: window)?(?: back)?$|^(?:show me|let me see) what you(?:'re| are) doing in chrome$/.test(t))
    return { run: [CHROME, '--show'], cat: 'done', speakOut: true };
  // search the web in the browser: "google X" / "search google for X"
  if ((m = /^(?:google|search google for|search the web for|web search) (.{2,60})$/.exec(t)) && !/\b(and|then)\b/.test(m[1]))
    return withPc({ cat: 'open' }, 'search', m[1].trim());
  // a site by its address ("open amazon.com"): at once, where it went to the model before (16 Dec 2026; the
  // checks: an ending that sites have, never one that files have, no path)
  if ((m = /^(?:open|launch|show me|go to)(?: up)?(?: the| my)? ((?:[a-z0-9](?:[a-z0-9-]{0,40}[a-z0-9])?\.){1,3}([a-z]{2,6}))(?: website| site| page)?$/.exec(t)) && SITE_ENDS.has(m[2]) && !/^(?:com|org|net|io)\./.test(m[1]))
    return withPc({ cat: 'open' }, 'open', `https://${m[1]}`);
  // open an app, a site or a folder: only one that exists (see canOpen above)
  if ((m = /^(open|launch|start|run|show me|go to)(?: up)?(?: the| my)? ([a-z0-9 ]{2,40}?)(?: app| application| website| site| folder| directory)?$/.exec(t)) && !/\b(and|then|about|for|with|from)\b/.test(m[2])) {
    // ("open my desk" is his decisions, features/presence/together.js, even where some program has "desk" in its name)
    // ("show me the X" is mostly something to look at: a program only by its full name, and none before there is a list)
    const look = m[1] === 'show me', name = m[2].trim(), can = /^(?:desk|decisions)$/.test(name) ? false : canOpen(name, PC, look);
    const ok = can === null ? !look && !NOT_AN_APP.test(name) && name.split(/\s+/).length <= (/^(?:open|launch|start)$/.test(m[1]) ? 3 : 2) : can;
    if (ok) return withPc({ cat: 'open', fallback: true }, 'open', name);
  }
  return null;
}
function runPy(args, cb) {
  execFile(PY, args, { timeout: 15000, windowsHide: true }, (err, out) => cb(err, String(out || '').trim()));
}

module.exports = { localIntent, appName, docked, isDocked, takeLocal, spokenOutput, isQuiet, setQuiet, runPy };
