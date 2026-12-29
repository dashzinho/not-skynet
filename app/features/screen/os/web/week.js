// What came into the brain in the last seven days, by where it is from (reader.py week). It only looks. Of a private page
// it is told how many lines came, never which: they are on the page, for who opens it.
import { byId } from './light.js';
import { el, fore, ui, when } from './base.js';
import * as win from './windows.js';

export const COLOR = '#8be38a', TITLE = 'Came in this week';
const MOST = 12, AGAIN = 10000, many = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
let w = null, now = null, at = '', most = MOST, trouble = '', later = 0;

export function openWeek() {
  if (w && ui.wins.includes(w)) return win.show(w);
  w = win.open(TITLE, COLOR); Object.assign(w, { week: true, wide: true, name: TITLE }); w.in.classList.add('set'); w.onclose = () => { clearTimeout(later); w = null; };
  now = null; at = trouble = ''; most = MOST; draw(); look(); win.show(w);
}
// a page changed: it is asked again, a moment later, as the history is written after the page
export function changed() { if (w) { clearTimeout(later); later = setTimeout(look, 3000); } }
async function look() {
  try { const r = await fetch('/api/week'); if (!r.ok) throw new Error(String(r.status)); now = await r.json(); trouble = ''; } catch { trouble = 'The brain is not answering.'; }
  if (!w) return;
  if (trouble || now.wrong) { clearTimeout(later); later = setTimeout(look, AGAIN); }      // (no page has to change for it to answer again)
  draw();
}

// ---------- the lines ----------
const door = (word, act) => el('button', { className: 'to', onclick: act }, word), to = (id, word) => el('button', { className: 'to', k: byId.get(id)?.color, data: { to: id } }, word);
const pieces = (list) => list.map((p) => (typeof p === 'string' ? p : p.b ? el('strong', {}, p.b) : to(p.to, p.text)));
const line = (text) => el('p', { className: 'line' }, text), fine = (text) => el('p', { className: 'fine' }, text);
function entry(x) {
  if (x.text) return el('div', { className: 'fact' }, el('p', {}, ...pieces(x.text)), el('small', {}, to(x.page, x.title), ...(x.said ? [` \u00b7 said ${when(x.said)}`] : [])));
  return el('div', { className: 'fact' }, el('p', { className: 'quiet' }, `${x.looked ? `Looked up: ${x.looked}, ` : ''}${many(x.lines, 'line')} on `, to(x.page, x.title)));
}
function part(f) {
  const days = []; for (const x of f.came.slice(0, most)) { const d = when(x.at.slice(0, 10)); if (days.at(-1)?.[0] !== d) days.push([d]); days.at(-1).push(entry(x)); }
  return [el('h3', {}, f.name), ...(f.says ? [fine(f.says)] : []), ...(f.came.some((x) => !x.text && !x.looked) ? [fine('Of what is private, only the number of lines is shown. Open the page to read them.')] : []), ...(f.count ? [] : [line('Nothing came from there this week.')]),
    ...days.flatMap(([d, ...own]) => [el('h2', {}, d), ...own]),
    ...(f.came.length > most ? [el('p', { className: 'doors' }, `${most} of ${f.came.length}`, door('Show more', () => { most += MOST * 2; draw(); }))] : []),
    ...(f.days ? [fine(`${f.came.length ? 'And ' : ''}${many(f.days, 'line')} in your days.`)] : [])];
}
function said() {
  if (trouble) return trouble; if (!now) return 'One moment\u2026'; if (now.wrong) return now.wrong;
  if (!now.total) return 'Nothing came in this week.';
  const places = now.from.filter((f) => f.count && f.known).length; return `${many(now.total, 'line')}${places ? `, from ${many(places, 'place')}` : ''}.`;
}
function draw() {
  const list = (!trouble && now && !now.wrong && now.from) || [], on = list.find((f) => f.name === at) || list[0], top = w.in.scrollTop, held = document.activeElement?.closest?.('.word')?.dataset.at;
  const word = (f) => el('button', { className: `word${f === on ? ' on' : ''}`, ariaPressed: String(f === on), data: { at: f.name }, onclick: () => { at = f.name; most = MOST; w.in.scrollTop = 0; draw(); } }, el('i'), el('span', {}, f.name, el('small', {}, f.count ? many(f.count, 'line') : 'nothing new')));
  w.in.replaceChildren(el('h1', {}, TITLE), el('p', { className: 'now' }, said()), ...(now?.cleared && !trouble ? [el('p', { className: 'fine note' }, 'Something was forgotten for good, and the history went with it: of what was here before that, only what you said this week is shown, and where it came from is known only for lines that have their receipt.')] : []),
    ...(on ? [el('div', { className: 'parts' }, el('nav', {}, ...list.map(word)), el('div', { className: 'part came' }, ...part(on)))] : []));
  if (w.part && on && w.part !== on.name) fore(w.in.querySelector('.part')); w.part = on?.name;
  w.in.scrollTop = top; if (held) [...w.in.querySelectorAll('.word')].find((b) => b.dataset.at === held)?.focus();
}
