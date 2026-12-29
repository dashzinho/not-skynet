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
  [/^(?:Edit|Write|MultiEdit|NotebookEdit)$/, ['Still making the changes.', 'Still editing.', 'Still writing it.']],
  [/^(?:Agent|Task)$/, ['Still working through it.', 'Still on it, it is a big one.']],
  [/^(?:Bash|PowerShell)$/, ['Still running that.', 'Still at it.', 'Still working on it.']],
  [/computer|screen|browser|navigate|click/i, ['Still clicking through it.', 'Still working the screen.']],
];
const slowLines = (toolName) => { const hit = TOOL_SLOW.find(([re]) => re.test(named(toolName))); return hit ? hit[1] : null; };
const allSlowLines = () => TOOL_SLOW.flatMap(([, l]) => l);

// The line said when a request takes a moment and the first word (mind/front.js) had none: what he is in fact doing,
// from the tool at work. (20 Dec 2026: it was drawn at random from a list, "Coming up.", "Good one, let me look.",
// for 84 of 129 spoken requests that needed a tool: "most of the time they aren't really related".) A fixed set, so
// each is made ready by the voice like any stock line; null when the tool says nothing about itself.
const START = [
  [/^(?:WebSearch|web_search)$/i, 'Searching the web.'],
  [/^(?:WebFetch|web_fetch)$/i, 'Reading that page.'],
  [/gmail|^mail:|mail/i, 'Checking your email.'],
  [/calendar/i, 'Checking your calendar.'],
  [/spotify|^music:/i, 'Sorting the music.'],
  [/^account:/i, 'Checking your account.'],
  [/tradingview|^chart:|market|stock/i, 'Pulling the market data.'],
  [/drive|docs|sheets|^files:/i, 'Looking in your files.'],
  [/^(?:Read|Grep|Glob|LS)$/, 'Looking through the files.'],
  [/^(?:Edit|MultiEdit|NotebookEdit)$/, 'Making the changes.'],
  [/^(?:Agent|Task)$/, 'Starting on that.'],
  [/computer|screen|browser|navigate|click/i, 'Working the screen.'],
];
const SCRIPT_START = () => Object.values(TOOL_SCRIPTS).map((x) => `${x}.`);
function startLine(name, input) {
  const n = named(name), i = input || {};
  if (!n) return null;
  if (/^(?:Bash|PowerShell)$/.test(n)) { const m = SCRIPT.exec(String(i.command || '')); return m && TOOL_SCRIPTS[m[1]] ? `${TOOL_SCRIPTS[m[1]]}.` : null; }
  if (n === 'Write') return /[\\/]display[\\/][^\\/]+\.html?$/i.test(i.file_path || '') ? 'Putting that on screen.' : 'Writing that down.';
  const hit = START.find(([re]) => re.test(n));
  return hit ? hit[1] : null;
}
const allStartLines = () => [...new Set([...START.map(([, l]) => l), 'Putting that on screen.', 'Writing that down.', ...SCRIPT_START()])];

// One short line for what he is doing right now, shown under the orb and in the window ("Searching the web for ...").
// Scripts are known by file name, wherever their ability lives.
const TOOL_SCRIPTS = { lookup: 'Searching the web', quotes: 'Getting market prices', remind: 'Setting a reminder', screen: 'Looking at your screen',
  context: 'Checking what you are on', pcctl: 'Working the PC', spotify: 'Sorting the music', background: 'Starting a background job', bg: 'Starting a background job',
  nudge: 'Noting that down', review: 'Reviewing the week', matches: 'Getting the fixtures', football: 'Getting the fixtures', fpl: 'Checking FPL',
  budget: 'Reading your budget', ambient: 'Putting the day together', routines: 'Looking at your routines', news: 'Checking the news',
  weather: 'Checking the weather', cartwatch: 'Comparing prices', selfreport: 'Checking how I am doing', pages: 'Working the display' };
const SCRIPT = /[\\/](\w+)\.(?:py|ps1)\b/;
function statusOf(name, input) {
  name = named(name);
  const i = input || {}, base = (p) => String(p || '').split(/[\\/]/).pop();
  const q = (s, n = 42) => { s = String(s || '').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
  if (/^(?:WebSearch|web_search)$/i.test(name)) return i.query ? `Searching the web for “${q(i.query)}”` : 'Searching the web';
  if (/^(?:WebFetch|web_fetch)$/i.test(name)) { try { return `Reading ${new URL(i.url).hostname.replace(/^www\./, '')}`; } catch { return 'Reading a page'; } }
  if (/^(?:Bash|PowerShell)$/.test(name)) {
    const c = String(i.command || '');
    const m = SCRIPT.exec(c);
    if (m && TOOL_SCRIPTS[m[1]]) { const qq = /"([^"]{2,60})"/.exec(c); return m[1] === 'lookup' && qq ? `Searching the web for “${q(qq[1])}”` : TOOL_SCRIPTS[m[1]]; }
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

module.exports = { statusOf, toolKind, slowLines, allSlowLines, personal, startLine, allStartLines };
