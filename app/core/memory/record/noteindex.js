// The index of the brain: one line per note (what it is called, what it holds, when it last changed), written to
// <brain>/index.md from the notes themselves and carried into every session.
//
// 6 Dec 2026: a session was told only the file names of its fifteen most recent notes, so what else he knew was found
// only when a search happened to hit it. With the index he sees everything he keeps before deciding to look it up.
// It is derived: never edited by hand, rebuilt whenever a note changes. A note says what it holds with a `summary:`
// line in its front matter; without one, its first line of content is used.
'use strict';
const fs = require('fs');
const path = require('path');
const { SHARED } = require('../../engine/settings/paths');

const FILE = 'index.md';
const SUMMARY_MAX = 150;

function parse(text) {
  text = String(text || '').replace(/^﻿/, '');
  let fm = '', body = text;
  if (text.startsWith('---')) {
    const end = text.indexOf('\n---', 3);
    if (end > 0) { fm = text.slice(3, end); body = text.slice(end + 4); }
  }
  const field = (k) => { const m = fm.match(new RegExp(`^${k}:\\s*(.+)$`, 'm')); return m ? m[1].trim().replace(/^["']|["']$/g, '') : ''; };
  const lines = body.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const head = lines.find((l) => /^#\s+\S/.test(l));
  const plain = (l) => l.replace(/^(?:[-*+]|\d+\.)\s+/, '').replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (m, a, b) => b || a).replace(/[*_`]/g, '').trim();
  const first = lines.find((l) => !/^(?:#|---|\||```|<)/.test(l) && plain(l).length > 12);
  let summary = field('summary') || (first ? plain(first) : '');
  if (summary.length > SUMMARY_MAX) summary = summary.slice(0, SUMMARY_MAX).replace(/\s+\S*$/, '') + '...';
  const links = [...new Set([...body.matchAll(/\[\[([^\]|#]+)/g)].map((m) => m[1].trim()))];
  return { title: head ? head.replace(/^#\s+/, '').trim() : '', summary, updated: field('updated'), links, personal: SHARED && field('personal') === 'true' };
}

// notes: [{ rel, m }] as memory/record/index.js lists them (index.md itself is never one of them)
function entries(brain, notes) {
  return notes.filter((n) => n.rel !== FILE).map((n) => {
    let p = { title: '', summary: '', updated: '', links: [] };
    try { p = parse(fs.readFileSync(path.join(brain, n.rel), 'utf8')); } catch {}
    const name = n.rel.replace(/\.md$/, '');
    return { rel: n.rel, name, group: n.rel.includes('/') ? n.rel.split('/')[0] : 'notes', title: p.title || path.basename(name), summary: p.summary,
      updated: /^\d{4}-\d\d-\d\d/.test(p.updated) ? p.updated.slice(0, 10) : new Date(n.m).toISOString().slice(0, 10), links: p.links, personal: p.personal };
  });
}

function line(e, withLink) {
  const what = e.summary && e.summary.toLowerCase() !== e.title.toLowerCase() ? `: ${e.summary}` : '';
  return withLink ? `- [[${e.name}]] ${e.title}${what} (${e.updated})` : `- ${e.personal ? '(personal) ' : ''}${e.rel} | ${e.title}${what} (${e.updated})`;
}

function journalLine(brain) {
  try {
    const days = fs.readdirSync(path.join(brain, 'journal')).filter((f) => /^\d{4}-\d\d-\d\d\.md$/.test(f)).sort();
    if (days.length) return `${days.length} day${days.length > 1 ? 's' : ''}, ${days[0].slice(0, 10)} to ${days[days.length - 1].slice(0, 10)}: one page a day, what was talked about, decided, left open.`;
  } catch {}
  return '';
}

// the file: every note, by folder, by name
function markdown(brain, notes) {
  const all = entries(brain, notes);
  const groups = {};
  for (const e of all) (groups[e.group] = groups[e.group] || []).push(e);
  let s = '# Index\n\nWritten by the app from the notes themselves, whenever one changes. Do not edit it: change the note, or give it a `summary:` line in its front matter.\n';
  for (const g of Object.keys(groups).sort((a, b) => (a === 'notes') - (b === 'notes') || a.localeCompare(b))) {
    s += `\n## ${g}\n` + groups[g].sort((a, b) => a.name.localeCompare(b.name)).map((e) => line(e, true)).join('\n') + '\n';
  }
  const j = journalLine(brain);
  if (j) s += `\n## journal\n${j}\n`;
  return s;
}

// written only when it changed (the brain's history is not filled with the same file)
function write(brain, notes) {
  const f = path.join(brain, FILE), text = markdown(brain, notes);
  try { if (fs.readFileSync(f, 'utf8') === text) return false; } catch {}
  try { fs.writeFileSync(f, text); return true; } catch { return false; }
}

// What a session carries, within a budget: the most recently changed notes in full (what each holds), then older
// ones by name, and what is left over is counted and handed back (`rest`), so a request that fits one can name it
// (fit, below).
// 20 Dec 2026: every line was a full one, so the budget held about 29 notes and a brain reached that in six weeks.
// Past it a note was simply gone from the list, and the first to go were the ones that had not changed lately: a
// person, a standing preference. In the same space, a name costs a quarter of a full line.
// "Recent" is the note's own `updated`, then the file's time: a tidy, a checkout or a move of the folder gives every
// file the same new time, and the order meant nothing after it.
const FULL_SHARE = 0.7;
function forPrompt(brain, notes, maxChars = 6000) {
  const m = new Map(notes.map((n) => [n.rel, n.m || 0]));
  const all = entries(brain, notes).sort((a, b) => b.updated.localeCompare(a.updated) || (m.get(b.rel) - m.get(a.rel)) || a.rel.localeCompare(b.rel));
  const whole = all.map((e) => line(e, false));
  const fits = whole.reduce((n, l) => n + l.length + 1, 0) <= maxChars;
  const out = [], rest = [];
  let used = 0, full = 0;
  for (let i = 0; i < all.length; i++) {
    const e = all[i];
    if (fits || (!rest.length && full === i && used + whole[i].length + 1 <= maxChars * FULL_SHARE)) { out.push(whole[i]); used += whole[i].length + 1; full++; continue; }
    const short = `- ${e.personal ? '(personal) ' : ''}${e.rel} | ${e.title} (${e.updated})`;
    if (!rest.length && used + short.length + 1 <= maxChars) { out.push(short); used += short.length + 1; continue; }
    rest.push(e);
  }
  return { lines: out, total: all.length, full, left: rest.length, rest };
}

// The notes, of those a session does not see, that a request is about: at most two, by the words it shares with
// their name and title (two points each) and with what they hold (one), and never on one loose word.
const STOP = new Set('about after again also been before being could does doing done from have here into just know like make more much need next only other over said some such than that their them then there these they this those very want what when where which while will with would your yours when'.split(' '));
const words = (s) => new Set(String(s || '').toLowerCase().replace(/[^a-z0-9à-ÿ]+/g, ' ').split(' ').map((w) => w.replace(/(?:'s|s)$/, '')).filter((w) => w.length > 3 && !STOP.has(w)));
function fit(text, rest, k = 2) {
  const asked = words(text);
  if (!asked.size || !rest || !rest.length) return [];
  const scored = [];
  for (const e of rest) {
    const name = words(`${path.basename(e.name)} ${e.title}`), held = words(e.summary);
    let score = 0;
    for (const w of asked) score += name.has(w) ? 2 : held.has(w) ? 1 : 0;
    if (score >= 2) scored.push({ e, score });
  }
  return scored.sort((a, b) => b.score - a.score || b.e.updated.localeCompare(a.e.updated)).slice(0, k).map((x) => x.e);
}

module.exports = { FILE, parse, entries, markdown, write, forPrompt, fit };
