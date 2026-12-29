// Glance cards: the compact version of a display page, shown next to the orb (core/orb.pyw draws it).
// A short page is only shown as a card; a long one opens the Assistant window. Works on the simple HTML Assistant writes
// (h1, p.muted, .stat tiles, .chart, .match, h2 + .big, lists, tables), no DOM needed.
'use strict';

const decode = (s) => String(s)
  .replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>')
  .replace(/&quot;/g, '"').replace(/&#x27;|&#39;|&apos;/g, "'").replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n));
const text = (h) => decode(String(h).replace(/<(script|style)[\s\S]*?<\/\1>/gi, ' ').replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();
const clip = (s, n) => (s.length > n ? s.slice(0, n - 1).trimEnd() + '…' : s);
function attrs(tag) {
  const out = {};
  for (const m of tag.matchAll(/([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g)) out[m[1].toLowerCase()] = decode(m[2] ?? m[3]);
  return out;
}
const TONES = new Set(['good', 'bad', 'warn', 'accent', 'muted']);
const toneIn = (cls) => (String(cls || '').split(/\s+/).find((c) => TONES.has(c)) || '');

const num = (s) => { if (s == null) return null; const v = parseFloat(String(s).replace(/[−–]/g, '-').replace(/[^0-9.\-eE]/g, '')); return Number.isFinite(v) ? v : null; };

// Which numbers changed between two versions of a live card: { label: 'up' | 'down' } (data-good="down" flips it)
function flashes(before, after) {
  const out = {};
  const old = new Map(((before && before.stats) || []).map((s) => [s.label, s.value]));
  for (const s of (after && after.stats) || []) {
    const a = num(old.get(s.label)), b = num(s.value);
    if (a == null || b == null || a === b) continue;
    out[s.label] = (b > a) !== (s.good === 'down') ? 'up' : 'down';
  }
  return out;
}

function extract(html) {
  html = String(html || '');
  const card = { title: '', sub: '', stats: [], rows: [], spark: null, ring: null, focus: 0, view: '' };
  const h1 = /<h1([^>]*)>([\s\S]*?)<\/h1>/i.exec(html);
  if (h1) { card.title = clip(text(h1[2]), 60); card.view = (attrs(h1[1])['data-view'] || '').toLowerCase(); }
  const sub = /<\/h1>\s*<p[^>]*class=["'][^"']*\bmuted\b[^"']*["'][^>]*>([\s\S]*?)<\/p>/i.exec(html);
  if (sub) card.sub = clip(text(sub[1]), 90);

  // stat tiles
  for (const m of html.matchAll(/<(?:div|span)\b([^>]*\bclass=["'][^"']*\bstat\b[^"']*["'][^>]*)>/gi)) {
    const a = attrs(m[1]);
    if (!a['data-value']) continue;
    if (/\sdata-focus\b/i.test(m[1])) card.focus = card.stats.length;     // the card's headline number
    const ringOf = a['data-ring'] != null ? num(a['data-ring']) : (a['data-max'] != null && num(a['data-max']) ? (num(a['data-value']) || 0) / num(a['data-max']) : null);
    card.stats.push({ label: clip(a['data-label'] || '', 22), value: clip(a['data-value'], 24), delta: clip(a['data-delta'] || '', 12),
      tone: TONES.has(a['data-tone']) ? a['data-tone'] : '', good: a['data-good'] || '',
      ...(ringOf != null && Number.isFinite(ringOf) ? { ring: Math.max(0, Math.min(1, ringOf > 1 && a['data-ring'] != null ? ringOf / 100 : ringOf)) } : {}) });
    if (card.stats.length >= 4) break;
  }
  // older style: a heading (or card) followed by a big number
  if (!card.stats.length) {
    for (const m of html.matchAll(/<h[23][^>]*>([\s\S]*?)<\/h[23]>\s*<p([^>]*\bclass=["'][^"']*\bbig\b[^"']*["'][^>]*)>([\s\S]*?)<\/p>/gi)) {
      card.stats.push({ label: clip(text(m[1]), 22), value: clip(text(m[3]), 18), delta: '', tone: toneIn(attrs(m[2]).class) });
      if (card.stats.length >= 4) break;
    }
  }
  // first chart: a sparkline
  const ch = /<div\b([^>]*\bclass=["'][^"']*\bchart\b[^"']*["'][^>]*)>/i.exec(html);
  if (ch) {
    const a = attrs(ch[1]);
    let vals = [];
    if (a['data-series']) { try { vals = (JSON.parse(a['data-series'])[0] || {}).values || []; } catch {} }
    if (!vals.length && a['data-values']) vals = a['data-values'].split(/[,;|]/);
    vals = vals.map((v) => parseFloat(String(v).replace(/[^0-9.\-eE]/g, ''))).filter((v) => Number.isFinite(v));
    const type = (a['data-type'] || 'line').toLowerCase();
    if (/^(?:ring|gauge)$/.test(type)) {
      const v = vals.length ? vals[vals.length - 1] : num(a['data-value']), max = num(a['data-max']) || 100;
      if (v != null) card.ring = { value: v, max, f: Math.max(0, Math.min(1, v / max)), label: clip(a['data-title'] || '', 40), centre: clip(a['data-centre'] || a['data-center'] || '', 20), unit: a['data-unit'] || '' };
    } else if (type === 'radial' && vals.length) {
      const labels = (a['data-labels'] || '').split(/[,;|]/), tot = vals.reduce((x, y) => x + Math.max(0, y), 0) || 1;
      card.ring = { parts: vals.map((v, i) => ({ l: clip((labels[i] || '').trim(), 20), f: Math.max(0, v) / tot })).sort((x, y) => y.f - x.f).slice(0, 4), label: clip(a['data-title'] || '', 40) };
    } else if (vals.length >= 3 && /line|area|bar/.test(type)) card.spark = { values: vals.slice(-60), label: clip(a['data-title'] || '', 40), bars: type === 'bar' };
    else if (vals.length && type === 'hbar' && !card.rows.length) {
      const labels = (a['data-labels'] || '').split(/[,;|]/);
      vals.slice(0, 5).forEach((v, i) => card.rows.push({ l: clip((labels[i] || '').trim(), 34), r: (a['data-unit'] && /^[$€£]/.test(a['data-unit']) ? a['data-unit'] : '') + v + (a['data-unit'] && !/^[$€£]/.test(a['data-unit']) ? ' ' + a['data-unit'] : ''), tone: '' }));
    }
  }
  // rows: match cards, else list items, else table rows
  if (!card.rows.length) {
    for (const m of html.matchAll(/<div\b([^>]*\bclass=["'][^"']*\bmatch\b[^"']*["'][^>]*)>/gi)) {
      const a = attrs(m[1]);
      const st = (a['data-state'] || '').toLowerCase();
      const score = st === 'pre' || a['data-hs'] == null || a['data-hs'] === '' ? (a['data-time'] || 'vs') : `${a['data-hs']}–${a['data-as']}`;
      card.rows.push({ l: clip(`${a['data-home'] || ''} ${score} ${a['data-away'] || ''}`, 40), r: st === 'live' ? (a['data-status'] || 'live') : st === 'pre' ? '' : (a['data-status'] || 'FT'), tone: st === 'live' ? 'good' : '' });
      if (card.rows.length >= 5) break;
    }
  }
  if (!card.rows.length && card.stats.length < 2) {
    const lis = [...html.matchAll(/<li\b([^>]*)>([\s\S]*?)<\/li>/gi)];
    for (const m of lis.slice(0, 5)) {
      const a = attrs(m[1]); const t = text(m[2]);
      if (t) card.rows.push({ l: clip((a['data-time'] ? a['data-time'] + '  ' : '') + t, 48), r: '', tone: toneIn(a.class) });
    }
  }
  if (!card.rows.length && card.stats.length < 2) {
    for (const m of html.matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr>/gi)) {
      const cells = [...m[1].matchAll(/<td\b([^>]*)>([\s\S]*?)<\/td>/gi)];
      if (cells.length < 1) continue;
      const first = text(cells[0][2]), last = cells.length > 1 ? text(cells[cells.length - 1][2]) : '';
      card.rows.push({ l: clip(first, 34), r: clip(last, 22), tone: toneIn(attrs(cells[cells.length - 1][1]).class) });
      if (card.rows.length >= 5) break;
    }
  }
  if (!card.stats.length && !card.rows.length && !card.spark) {
    const p = /<p\b(?![^>]*\bmuted\b)[^>]*>([\s\S]*?)<\/p>/i.exec(html.replace(/<h1[\s\S]*?<\/h1>/i, ''));
    if (p) card.note = clip(text(p[1]), 180);
  }
  return card;
}

// Long pages open the window; short ones are a card next to the orb. Assistant can force either with data-view.
function isLong(html, card) {
  if (card.view === 'window') return true;
  if (card.view === 'card') return false;
  const t = text(html).length;
  const rows = (html.match(/<tr\b/gi) || []).length, items = (html.match(/<li\b/gi) || []).length;
  const blocks = (html.match(/class=["'][^"']*\b(chart|match|card|stat|progress)\b/gi) || []).length;
  return t > 650 || rows > 7 || items > 7 || blocks > 6 || /class=["'][^"']*\bchart\b/i.test(html) && blocks > 2;
}

// Too much for the floater (the panel in the corner): several charts, a wide or very long table, a long report.
// Only these open the big pop-up in the middle of the screen on their own; everything else floats.
function isHeavy(html, card) {
  if (card.view === 'popup' || card.view === 'big' || card.view === 'window') return true;
  if (card.view === 'card' || card.view === 'small') return false;
  const t = text(html).length, rows = (html.match(/<tr\b/gi) || []).length;
  const charts = (html.match(/class=["'][^"']*\bchart\b/gi) || []).length + (html.match(/<svg\b/gi) || []).length;
  const cols = Math.max(0, ...[...html.matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr>/gi)].map((m) => (m[1].match(/<t[dh]\b/gi) || []).length));
  return charts >= 2 || cols >= 6 || rows > 25 || t > 2500;
}


// ---- walkthroughs: a page in steps (<section data-step data-say="...">), shown one at a time ----
const wordsOf = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9'\s]/g, ' ').split(/\s+/).filter(Boolean);
function stepsOf(html) {
  return [...String(html || '').matchAll(/<(section|article)\b([^>]*\bdata-step\b[^>]*)>([\s\S]*?)<\/\1>/gi)].map((m) => {
    const sm = /\bdata-say\s*=\s*(?:"([^"]*)"|'([^']*)')/i.exec(m[2]);
    return { say: sm ? text(sm[1] != null ? sm[1] : sm[2]) : '', text: text(m[3]), html: m[0] };
  });
}
// The step a sentence he is starting belongs to (its data-say, else its text), from the current one on, or -1
function stepFor(steps, text, from) {
  const w = wordsOf(text).filter((x) => x.length > 2);
  if (w.length < 2) return -1;
  let best = -1, bestSc = 0;
  steps.forEach((st, i) => {
    if (i < from) return;
    const src = new Set(wordsOf(st.say || st.text));
    const sc = w.filter((x) => src.has(x)).length / w.length * (st.say ? 1 : 0.75);
    if (sc > bestSc + 0.01) { bestSc = sc; best = i; }
  });
  return bestSc >= 0.5 ? best : -1;
}

module.exports = { extract, isLong, isHeavy, text, flashes, stepsOf, stepFor };
