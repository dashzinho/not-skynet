// What he sees while Assistant works: one short status line for the tool running right now ("Searching the web for ..."),
// the small icon that orbits the orb, and the "Still ..." lines said when it takes a while.
'use strict';
const fs = require('fs');
const P = require('../../core/engine/settings/paths');

// A connector's tools are named after an id only its owner's account has (mcp__4b3c..._search_threads), so what each
// one is (mail, calendar, music, files, account, chart) is learnt per person, in config/personal.json "connectors".
let personalCache = { m: -1, v: {} };
function personal() {
  try {
    const f = P.data('personal.json'), m = fs.statSync(f).mtimeMs;
    if (m !== personalCache.m) personalCache = { m, v: JSON.parse(fs.readFileSync(f, 'utf8').replace(/^﻿/, '')) };
  } catch { personalCache = { m: -1, v: {} }; }
  return personalCache.v;
}
function connectorKind(name) {
  const c = personal().connectors || {};
  if (Array.isArray(c)) return '';
  for (const id of Object.keys(c)) if (id && String(name || '').includes(id)) return String(c[id]);
  return '';
}
// the tool's name, prefixed with what it is when that is known: "mail:mcp__4b3c..._search_threads"
const named = (name) => { const k = connectorKind(name); return k ? `${k}:${name}` : String(name || ''); };

// "Still ..." lines that say what he is actually doing, picked from the tool running right now
const TOOL_SLOW = [
  [/^(?:WebSearch|web_search)$/i, ['Still searching the web.', 'Still looking that up.', 'Still digging online.']],
  [/^(?:WebFetch|web_fetch)$/i, ['Still reading that page.', 'Still going through that page.']],
  [/gmail|^mail:|mail/i, ['Still going through your email.', 'Still in your inbox.']],
  [/calendar/i, ['Still checking your calendar.', 'Still looking at your schedule.']],
  [/spotify/i, ['Still sorting the music.', 'Still on Spotify.']],
  [/^account:/i, ['Still checking your account.', 'Still in your account.']],
  [/tradingview|^chart:|market|stock/i, ['Still pulling the market data.', 'Still checking the markets.']],
  [/drive|docs|sheets|^files:/i, ['Still going through your documents.', 'Still in your files.']],
  [/^(?:Read|Grep|Glob|LS)$/, ['Still going through the files.', 'Still digging through the files.', 'Still reading.']],
  [/^(?:Agent|Task)$/, ['Still working through it.']],
  [/^(?:Bash|PowerShell)$/, ['Still running that.', 'Still at it.', 'Still working on it.']],
  [/computer|screen|browser|navigate|click/i, ['Still clicking through it.', 'Still working the screen.']],
];
const FILES = /^(?:Read|Grep|Glob|LS)$/;
// His own notes, settings and program are nobody's business: no line says that he reads them. (A name with no folder in
// front is in the folder he works in, his own.)
const slashed = (d) => String(d || '').replace(/\\/g, '/').replace(/^\/([a-z])(?=\/)/i, '$1:').toLowerCase().replace(/\/+$/, '');
const OWN = () => [P.BRAIN, P.KNOWLEDGE, P.CONFIG, P.STATE, P.ROOT].filter(Boolean).map(slashed);
const ownFile = (i) => { const f = slashed(i && (i.file_path || i.path)); return !/^(?:[a-z]:)?\//.test(f) || OWN().some((d) => f === d || f.startsWith(`${d}/`)); };
const slowLines = (toolName, input) => { const hit = FILES.test(toolName) && ownFile(input) ? null : TOOL_SLOW.find(([re]) => re.test(named(toolName))); return hit ? hit[1] : null; };
const allSlowLines = () => TOOL_SLOW.flatMap(([, l]) => l);

// The line said as soon as a tool is known to be at work: what he is in fact doing. A fixed set, so each is made ready
// by the voice like any stock line; null when there is nothing true and useful to say. ("Writing that down." after a
// passing remark, "Checking your calendar." while an entry was being made, "Having a look." for his own notes were each
// untrue.) So nothing for his own files, for helpers, or for what makes, sends or changes something.
const START = [
  [/^(?:WebSearch|web_search)$/i, 'Searching the web.'],
  [/^(?:WebFetch|web_fetch)$/i, 'Reading that page.'],
  [/gmail|^mail:|mail/i, 'Checking your email.'],
  [/calendar/i, 'Checking your calendar.'],
  [/spotify|^music:/i, 'Sorting the music.'],
  [/^account:/i, 'Checking your account.'],
  [/tradingview|^chart:|market|stock/i, 'Pulling the market data.'],
  [/drive|docs|sheets|^files:/i, 'Looking in your files.'],
  [FILES, 'Having a look.'],
  [/computer|screen|browser|navigate|click/i, 'Working the screen.'],
];
const CHANGES = /(?:^|[_-])(?:create|update|delete|send|respond|reply|forward|trash|label|unlabel|mark|move|copy|add|remove|edit|write|draft|cancel|order|pay|upload|publish|share)(?=[_-]|[A-Z]|$)/;
const SILENT = new Set(['background', 'bg', 'pages', 'nudge', 'remind']);
function startLine(name, input) {
  const n = named(name), i = input || {};
  if (!n) return null;
  if (/^(?:Bash|PowerShell)$/.test(n)) { const s = scriptOf(i.command); return s && !SILENT.has(s) ? `${TOOL_SCRIPTS[s]}.` : null; }
  if (n === 'Write') return /[\\/]display[\\/][^\\/]+\.html?$/i.test(i.file_path || '') ? 'Putting that on screen.' : null;
  if (/^(?:Edit|MultiEdit|NotebookEdit|Agent|Task|ToolSearch|Skill|SendMessage|TaskStop)$/.test(n) || (FILES.test(n) && ownFile(i)) || (/mcp__/.test(n) && CHANGES.test(n.split('__').pop()))) return null;
  const hit = START.find(([re]) => re.test(n));
  return hit ? hit[1] : null;
}
// Has what the tool reads to do with what they asked? "What were those two mails?" is not answered with "Checking your
// calendar.", though he looks there as well. Only where they name one of these and it is another: else the line stands.
const ABOUT = [[/\b(?:e-?)?mails?\b|\binbox\b/i, /email/], [/\bcalendar\b|\bappointments?\b|\bmeetings?\b|\bschedule\b/i, /calendar/], [/\bweather\b|\brain|\bforecast\b/i, /weather/], [/\bnews\b|\bheadlines\b/i, /news/], [/\bmusic\b|\bsongs?\b/i, /music/]];
const fitsAsked = (asked, name, input) => { const line = startLine(name, input) || '', named = ABOUT.filter(([w]) => w.test(asked || '')); return !named.length || !ABOUT.some(([, l]) => l.test(line)) || named.some(([, l]) => l.test(line)); };
const allStartLines = () => [...new Set([...START.map(([, l]) => l), 'Putting that on screen.', ...Object.keys(TOOL_SCRIPTS).filter((k) => !SILENT.has(k)).map((k) => `${TOOL_SCRIPTS[k]}.`)])];

// One short line for what he is doing right now, shown under the orb and in the window ("Searching the web for ...").
// Scripts are known by file name, wherever their ability lives.
const TOOL_SCRIPTS = { lookup: 'Searching the web', quotes: 'Getting market prices', remind: 'Sorting the reminder', screen: 'Looking at your screen',
  context: 'Checking what you are on', pcctl: 'Working the PC', spotify: 'Sorting the music', background: 'Starting a background job', bg: 'Starting a background job',
  nudge: 'Noting that down', review: 'Reviewing the week', matches: 'Getting the fixtures', football: 'Getting the fixtures', fpl: 'Checking FPL',
  budget: 'Reading your budget', ambient: 'Putting the day together', routines: 'Looking at your routines', news: 'Checking the news',
  weather: 'Checking the weather', cartwatch: 'Comparing prices', selfreport: 'Checking how I am doing', pages: 'Working the display', agenda: 'Checking your calendar' };
const SCRIPT = /[\\/](\w+)\.(?:py|ps1)\b/;
// the script a command runs, when it is one of those (agenda.py is their calendar in features/presence; core/mind has one of that name for his own plan)
const scriptOf = (cmd) => { const c = String(cmd || ''), m = SCRIPT.exec(c); return m && Object.hasOwn(TOOL_SCRIPTS, m[1]) && (m[1] !== 'agenda' || /[\\/]presence[\\/]/.test(c)) ? m[1] : ''; };
function statusOf(name, input) {
  name = named(name);
  const i = input || {}, base = (p) => String(p || '').split(/[\\/]/).pop();
  const q = (s, n = 42) => { s = String(s || '').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
  if (/^(?:WebSearch|web_search)$/i.test(name)) return i.query ? `Searching the web for “${q(i.query)}”` : 'Searching the web';
  if (/^(?:WebFetch|web_fetch)$/i.test(name)) { try { return `Reading ${new URL(i.url).hostname.replace(/^www\./, '')}`; } catch { return 'Reading a page'; } }
  if (/^(?:Bash|PowerShell)$/.test(name)) {
    const c = String(i.command || '');
    const s = scriptOf(c);
    if (s) { const qq = /"([^"]{2,60})"/.exec(c); return s === 'lookup' && qq ? `Searching the web for “${q(qq[1])}”` : TOOL_SCRIPTS[s]; }
    if (/Start-Process|\bstart\s/i.test(c)) return 'Opening it';
    if (/^\s*(?:rtk\s+)?git\b/.test(c)) return 'Working with git';
    // its own words for the step (26 Dec 2026: "I have no clue what he is doing", over "Running a command")
    return typeof i.description === 'string' && i.description.trim() ? q(i.description, 70) : 'Running a command';
  }
  if (name === 'Read') return `Reading ${q(base(i.file_path), 34)}`;
  if (/^(?:Grep|Glob|LS)$/.test(name)) return 'Searching the files';
  if (name === 'Write') return /[\\/]display[\\/][^\\/]+\.html?$/i.test(i.file_path || '') ? 'Preparing the display' : `Writing ${q(base(i.file_path), 34)}`;
  if (/^(?:Edit|MultiEdit|NotebookEdit)$/.test(name)) return `Editing ${q(base(i.file_path || i.notebook_path), 34)}`;
  if (/gmail|^mail:|mail/i.test(name)) return 'Going through your email';
  if (/calendar|^calendar:/i.test(name)) return 'Checking your calendar';
  if (/spotify|^music:/i.test(name)) return 'Sorting the music';
  if (/tradingview/i.test(name)) return 'Reading the chart';
  if (/^account:/i.test(name)) return 'Checking your account';
  if (/drive|docs|sheets|^files:/i.test(name)) return 'Looking in your files';
  if (/computer|screen|browser|navigate|click/i.test(name)) return 'Working the screen';
  if (/^(?:Agent|Task)$/.test(name)) return 'Working on it in the background';
  if (/^ToolSearch$/.test(name)) return 'Getting ready';
  return 'Working on it';
}
// Which small icon orbits the orb while a tool runs: web, mail, calendar, chart, cart, files, music, code, screen,
// agent, weather (or null: no icon)
const TOOL_KIND_SCRIPTS = { lookup: 'web', news: 'web', quotes: 'chart', budget: 'chart', fpl: 'chart', matches: 'chart', football: 'chart',
  cartwatch: 'cart', weather: 'weather', spotify: 'music', screen: 'screen', pcctl: 'screen', remind: 'calendar', nudge: 'calendar' };
function toolKind(name, input) {
  const n = named(name), i = input || {};
  if (/^(?:WebSearch|WebFetch|web_search|web_fetch)$/i.test(n)) return 'web';
  if (/gmail|^mail:|mail/i.test(n)) return 'mail';
  if (/calendar|^calendar:/i.test(n)) return 'calendar';
  if (/tradingview|^(?:chart|account):/i.test(n)) return 'chart';
  if (/spotify|^music:/i.test(n)) return 'music';
  if (/computer|screen|browser|navigate|click|chrome/i.test(n)) return 'screen';
  if (/drive|docs|sheets|^files:/i.test(n) || /^(?:Read|Grep|Glob|LS|Write|Edit|MultiEdit|NotebookEdit)$/.test(n)) {
    if (n === 'Write' && /[\\/]display[\\/][^\\/]+\.html?$/i.test(i.file_path || '')) return 'chart';
    return 'files';
  }
  if (/^(?:Agent|Task)$/.test(n)) return 'agent';
  if (/^(?:Bash|PowerShell)$/.test(n)) {
    const m = SCRIPT.exec(String(i.command || ''));
    if (m && TOOL_KIND_SCRIPTS[m[1]]) return TOOL_KIND_SCRIPTS[m[1]];
    if (/cart|basket|wishlist/i.test(String(i.command || ''))) return 'cart';
    return 'code';
  }
  if (/cart|shop|basket/i.test(n)) return 'cart';
  return null;
}

module.exports = { statusOf, toolKind, slowLines, allSlowLines, personal, startLine, allStartLines, fitsAsked };
