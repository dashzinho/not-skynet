// The window where they write with him: what was said and typed, both ways, and a line to go on in (writing.js is his side).
import { el, ui } from './base.js';
import { tell, called } from './terms.js';
import * as win from './windows.js';

export const TITLE = 'Conversation', COLOR = '#ffc27a';
const MOST = 200;
let w = null, lines = [], now = { quiet: false, fixed: false, busy: false }, up = false, box, list, light, doing;
const name = () => called || 'Him', time = (at) => new Date(at * 1000).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });

export function openWriting() {
  if (!w || !ui.wins.includes(w)) {
    w = win.open(TITLE, COLOR); Object.assign(w, { talk: true, name: TITLE }); w.el.classList.add('talk');
    list = el('div', { className: 'lines', role: 'log' }); doing = el('p', { className: 'busy' });
    box = el('textarea', { rows: 1, maxLength: 4000, spellcheck: false, placeholder: `Write to ${called || 'him'}` }); box.addEventListener('input', grow); box.addEventListener('keydown', key);
    light = el('button', { className: 'tick', role: 'checkbox', onclick: () => tell({ t: 'talkquiet', on: !now.quiet }) });
    w.in.replaceChildren(list, doing, el('div', { className: 'write' }, box, light));
    w.onclose = () => { w = null; tell({ t: 'talkopen', on: false }); };
    lines = []; draw(true); tell({ t: 'talkopen', on: true });
  }
  win.show(w); setTimeout(() => box?.focus({ preventScroll: true }), 60);
}
function key(e) {
  if (e.isComposing) return;
  if (e.key === 'Escape') { e.preventDefault(); return win.shut(w); }
  if (e.key !== 'Enter' || e.shiftKey) return;
  e.preventDefault(); const text = box.value.trim(); if (!text || !up) return;
  tell({ t: 'typed', text }); box.value = ''; grow();
}
function grow() { box.style.height = 'auto'; box.style.height = `${Math.min(box.scrollHeight, 180)}px`; }
const row = (l) => el('div', { className: `turn ${l.who}` }, el('small', {}, `${l.who === 'you' ? 'You' : name()}, ${time(l.at)}`), ...String(l.text).split(/\n{2,}/).map((t) => el('p', {}, t)));
function draw(all) {
  if (!w) return;
  const low = all || list.scrollHeight - list.scrollTop - list.clientHeight < 80;
  if (all) list.replaceChildren(...lines.map(row));
  light.replaceChildren(el('i'), el('span', {}, 'Quiet', el('small', {}, now.fixed ? 'He has no voice here' : now.quiet ? 'He only writes' : 'He speaks too')));
  light.ariaChecked = String(now.quiet); light.disabled = now.fixed || !up;
  doing.textContent = !up ? `${name()} is not running.` : now.busy ? `${name()} is at it\u2026` : '';
  if (!list.children.length) list.append(el('p', { className: 'none' }, 'Nothing was said yet.'));
  if (low) list.scrollTop = list.scrollHeight;
}
// from him, through assistant.js
export function heard(m) {
  if (m.t === 'up') { up = true; if (w) { lines = []; tell({ t: 'talkopen', on: true }); } return draw(); }
  if (m.t === 'down') { up = false; now = { ...now, busy: false }; return draw(); }
  now = { quiet: !!m.quiet, fixed: !!m.fixed, busy: !!m.busy }; if (!w) return;
  const more = (Array.isArray(m.lines) ? m.lines : []).filter((l) => l && l.text);
  if (m.all) { lines = more; return draw(true); }
  if (more.length) { list.querySelector('.none')?.remove(); lines = [...lines, ...more].slice(-MOST); const low = list.scrollHeight - list.scrollTop - list.clientHeight < 80; list.append(...more.map(row)); while (list.children.length > MOST) list.firstChild.remove(); if (low) list.scrollTop = list.scrollHeight; }
  draw();
}
