// What he writes and does not say, as a page on his screen (30 Dec 2026, a week of replies counted: of 247 answers of thirty
// words or more, 57 had a page, although his instructions ask for one beyond two sentences). It is no longer left to the mind:
// the voice has the first lines, and the whole answer is put up by code. A small part of Markdown (headings, lists, tables,
// bold, code, links) and nothing else: every character of the text is escaped, so it can bring no tag, script or picture of its own.
'use strict';
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// code first, so that nothing inside it is read as anything else
function inline(s) {
  return String(s).split(/(`[^`\n]+`)/).map((p) => (/^`[^`]+`$/.test(p) ? `<code>${esc(p.slice(1, -1))}</code>` : esc(p)
    .replace(/\[([^\]\n]{1,200})\]\((https:\/\/[^\s()]{1,600})\)/g, '<a href="$2">$1</a>')
    .replace(/\*\*(?=\S)([^\n]*?\S)\*\*/g, '<b>$1</b>'))).join('');
}
const plain = (s) => String(s || '').replace(/\[([^\]\n]+)\]\([^)\s]*\)/g, '$1').replace(/[*`#]+/g, '').replace(/\s+/g, ' ').trim();

const HEAD = /^\s{0,3}(#{1,4})\s+(.+?)\s*#*\s*$/, ITEM = /^\s*(?:[-*+•]|(\d+)[.)])\s+(.*)$/, ROW = /^\s*\|.*\|\s*$/, RULE = /^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$/;
const cells = (l) => l.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
const NUMBER = /^[-+]?(?:[A-Z]{3}|[$€£])?\s?[-+]?\d[\d.,' ]*\s?(?:%|[A-Za-z€$£]{1,4})?$/;

function blocks(text) {
  const lines = String(text || '').replace(/\r/g, '').split('\n'), out = [];
  for (let i = 0; i < lines.length;) {
    const l = lines[i];
    if (!l.trim() || /^\s*(?:-{3,}|\*{3,}|_{3,})\s*$/.test(l)) { i++; continue; }
    if (/^\s*```/.test(l)) {
      const code = []; i++;
      while (i < lines.length && !/^\s*```/.test(lines[i])) code.push(lines[i++]);
      i++; out.push(`<pre>${esc(code.join('\n'))}</pre>`); continue;
    }
    const h = HEAD.exec(l);
    if (h) { out.push(`<h2>${inline(h[2])}</h2>`); i++; continue; }
    if (ROW.test(l)) {
      const rows = [], num = []; while (i < lines.length && ROW.test(lines[i])) rows.push(lines[i++]);
      const head = rows.length > 1 && RULE.test(rows[1]), body = rows.filter((r) => !RULE.test(r)).map(cells);
      for (const r of body.slice(head ? 1 : 0)) r.forEach((c, k) => { num[k] = num[k] !== false && NUMBER.test(c); });
      out.push('<table>' + body.map((r, n) => `<tr>${r.map((c, k) => (head && !n ? `<th${num[k] ? ' class="num"' : ''}>${inline(c)}</th>` : `<td${num[k] ? ' class="num"' : ''}>${inline(c)}</td>`)).join('')}</tr>`).join('') + '</table>');
      continue;
    }
    const it = ITEM.exec(l);
    if (it) {
      const items = [], tag = it[1] ? 'ol' : 'ul';
      while (i < lines.length) {
        const m = ITEM.exec(lines[i]);
        if (m) items.push(m[2]);
        else if (!lines[i].trim() && /^\s{2,}\S/.test(lines[i + 1] || '')) { /* its second paragraph */ }
        else if (lines[i].trim() && /^\s{2,}/.test(lines[i]) && items.length) items[items.length - 1] += ` ${lines[i].trim()}`;
        else if (!lines[i].trim() && ITEM.test(lines[i + 1] || '')) { /* an empty line between two items */ } else break;
        i++;
      }
      out.push(`<${tag}>${items.map((x) => `<li>${inline(x)}</li>`).join('')}</${tag}>`); continue;
    }
    const para = [];
    while (i < lines.length && lines[i].trim() && !HEAD.test(lines[i]) && !ITEM.test(lines[i]) && !ROW.test(lines[i]) && !/^\s*```/.test(lines[i])) para.push(lines[i++].trim());
    if (!para.length) para.push(lines[i++].trim());
    out.push(`<p>${inline(para.join(' '))}</p>`);
  }
  return out;
}

// Where what is said ends: at an empty line, or where a list, a heading, a table or code begins
const LEAD = /\r?\n(?:\s*\r?\n|(?=\s{0,3}(?:#{1,4}\s|[-*+•]\s|\d+[.)]\s|\||```)))/;
const rich = (t) => /(?:^|\n)\s{0,3}(?:[-*+•]\s|\d+[.)]\s|\|.*\||```)/.test(String(t || ''));
// What is said of an answer whose rest goes on the screen: its first lines and its closing question. null: it is said as it
// stands (short, and nothing in it to look at). spoken(x): the words of a part of it as they are said
const FEW = 40, QUESTION = 30, n = (s) => s.split(/\s+/).filter(Boolean).length;
function lead(text, spoken) {
  // (code is never said: a mark stands in its place, which counts as something to look at)
  const parts = String(text || '').trim().replace(/```[\s\S]*?(?:```|$)/g, '\n\n```\n\n').trim().split(LEAD), k = parts.findIndex((p) => /[\p{L}\d]/u.test(p.replace(/\[[^\]]*\]/g, '')) && !HEAD.test(p) && !ITEM.test(p) && spoken(p));
  if (k < 0) return null;
  const first = spoken(parts[k]), rest = parts.slice(k + 1).join('\n\n');
  if (!rest.trim() || (!rich(rest) && n(spoken(text)) <= FEW)) return null;
  const last = spoken(parts[parts.length - 1]).split(/(?<=[.!?]["')\]]?)\s+/).pop() || '';
  // (what hands the turn back is always said, also a plain "unless you say otherwise")
  const asks = !ITEM.test(parts[parts.length - 1]) && n(last) <= QUESTION && (/\?["')\]]?$/.test(last) || /\bunless you (?:say|tell|want)\b/i.test(last));
  const out = asks && !first.endsWith(last) ? `${first} ${last}` : first;
  return !rich(rest) && out === spoken(text) ? null : out;
}

// text: the whole answer; asked: what they asked (the title when the answer has no heading of its own)
function page(text, asked) {
  let t = String(text || '').trim(), title = '';
  // (a heading at its very top names it; one further down belongs to its part)
  const top = HEAD.exec(t.split('\n')[0]);
  if (top) { title = plain(top[2]); t = t.split('\n').slice(1).join('\n').trim(); }
  if (!title) { const q = plain(asked).replace(/^\[[^\]]*\]\s*/, ''); title = q && q.length <= 70 ? q.charAt(0).toUpperCase() + q.slice(1) : 'In short'; }
  const b = blocks(t);
  // (its first line is what was said: large, the rest under it)
  if (b.length && b[0].startsWith('<p>')) b[0] = b[0].replace('<p>', '<p class="big">');
  return `<h1${n(t) <= 350 ? ' data-view="small"' : ''}>${esc(title.slice(0, 80))}</h1>\n${b.join('\n')}`;
}
// (the headings an answer opens with name its page and are not said; a sound of his on a line of its own belongs to the first words)
const bare = (t) => String(t || '').replace(/^\s*(\[[a-z ]{2,30}\])[ \t]*\r?\n\s*/i, '$1 ').replace(/^(?:\s{0,3}#{1,4}\s[^\n]*(?:\n\s*)+)+/, '');
// (a table and code are never said)
const mute = (t) => /(?:^|\n)\s{0,3}(?:\|.*\||```)/.test(String(t || ''));
module.exports = { page, lead, rich, bare, mute, LEAD, esc };
