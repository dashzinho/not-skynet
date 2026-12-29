// Small things the rest is made of, and what is on the screen right now.
import { blows, come, fade, go, move, seen, settle, shape } from './wind.js';
export const $ = (id) => document.getElementById(id);
export const TAU = Math.PI * 2;
export const clamp = (v, low, high) => Math.max(low, Math.min(high, v));

export const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const len = (a) => Math.hypot(...a) || 1;
export const scale = (a, k) => a.map((v) => v * k);
export const unit = (a) => scale(a, 1 / len(a));
export const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);

// The same text always gives the same row of numbers: a page looks the same every day.
export function chance(text) {
  let s = 7; for (const c of text) s = (s * 31 + c.codePointAt(0)) % 2147483647;
  s = s || 1; return () => ((s = (s * 16807) % 2147483647) - 1) / 2147483646;
}

// Words from the brain only ever become text, never markup.
export function el(tag, { k, data, ...rest } = {}, ...inside) {
  const e = Object.assign(document.createElement(tag), rest);
  if (k) e.style.setProperty('--k', k);
  Object.assign(e.dataset, data); e.append(...inside); return e;
}

// Nothing on this screen comes or goes in one picture, and nothing stays that is over (27 Dec 2026): what comes does so out of the
// depth of the room, what goes sinks back into it, and what stays does not come again because something beside it changed.
const seen_ = (e) => blows() && seen(e);
const EASE = 'cubic-bezier(.2,.8,.2,1)', deep = (z) => `perspective(1400px) translateZ(${z}px)`;
export const fore = (e, ms = 700) => e && come(e, { ms: 1100 }) || e?.animate?.([{ opacity: 0, transform: deep(-300) }, { opacity: 1, transform: deep(0) }], { duration: ms, easing: EASE });
export function leave(e, ms = 480) {
  if (e.leaving) return; const high = e.offsetHeight; if (!e.animate || !high) return e.remove();
  e.leaving = true; e.inert = true; if (seen_(e) && go(e, { ms: 1100 })) fade(e, 220); e.animate([{ opacity: 1, height: `${high}px`, transform: deep(0) }, { opacity: 0, height: `${high}px`, transform: deep(-300), offset: .6 }, { opacity: 0, height: 0, transform: deep(-300) }], { duration: ms, easing: 'ease', fill: 'forwards' }); setTimeout(() => e.remove(), ms - 20);
}
// a list as it is now: a row is known by data.key, else by its words
export function keep(box, rows) {
  const key = (e) => e.dataset?.key || e.textContent, old = [...box.children]; if (!old[0]?.animate) return box.replaceChildren(...rows);
  const had = new Set(old.filter((e) => !e.leaving).map(key)), now = new Set(rows.map(key)), all = [...rows], over = old.filter((e) => e.leaving || !now.has(key(e)));
  for (const e of rows) if (had.has(key(e))) e.classList.add('here');
  for (const e of over) all.splice(Math.min(old.indexOf(e), all.length), 0, e);
  box.replaceChildren(...all); over.forEach((e) => leave(e)); if (blows()) for (const e of rows) if (!had.has(key(e))) come(e, { ms: 1100 });
}
// one line that says something, or nothing
export function say(e, text) {
  if (e.says === text) return; const was = e.says; e.says = text; clearTimeout(e.late);
  if (blows()) {
    const a = seen(e) && was ? shape(e) : null; e.blown?.cancel(); if (!text) { if (a) { go(e, { was: a, ms: 1000 }); fade(e, 200); e.late = setTimeout(() => { e.textContent = ''; for (const x of e.getAnimations()) x.cancel(); }, 400); } else e.textContent = ''; return; }
    for (const x of e.getAnimations()) x.cancel(); e.textContent = text; const b = shape(e); move(a, b, { ms: 1000 }); if (b) settle(e, 1000); return;
  }
  if (text || !was || !e.animate) { e.textContent = text; if (text) fore(e); return; }
  e.animate([{ opacity: 1, transform: deep(0) }, { opacity: 0, transform: deep(-300) }], { duration: 420, easing: 'ease', fill: 'none' }); e.late = setTimeout(() => { e.textContent = ''; }, 400);
}

export const KINDS = {
  me: { label: 'You', color: '#ffd98a' },
  person: { label: 'People', color: '#ff9f8a' },
  topic: { label: 'Topics', color: '#b9a6ff' },
  organisation: { label: 'Companies', color: '#5fe3d6' },
  system: { label: 'Systems', color: '#6fdcff' },
  project: { label: 'Projects', color: '#7aa7ff' },
  document: { label: 'Papers', color: '#c9d4ea' },
  log: { label: 'Days', color: '#9fb4d8' },
};
// what the groups the brain makes for itself are given, one after the other
export const COLORS = ['#8be38a', '#ff8fc7', '#ffb35c', '#5fb0ff', '#d7f06a', '#e58cff', '#4fe0a8', '#ff7f7f', '#9a8cff', '#5fe6f2'];

// a name without the day it ends with: "Boats (2026-05-02)", "Boats (2 May 2026)"
export const plain = (name) => name.replace(/\s*\((?:\d{4}-\d\d-\d\d|\d{1,2} \p{L}{3,9} \d{4})\)$/u, '') || name;

const day = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
export function when(iso) {
  const d = new Date(`${iso}T00:00`); if (isNaN(d)) return '';
  const ago = Math.round((day(new Date()) - d) / 864e5);
  if (ago === 0) return 'Today'; if (ago === 1) return 'Yesterday';
  if (ago > 1 && ago < 7) return d.toLocaleDateString('en-GB', { weekday: 'long' });
  return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', ...(d.getFullYear() === new Date().getFullYear() ? {} : { year: 'numeric' }) });
}

// The screen is 1920 units wide whatever its size. `aside`: windows are put away and the brain has the middle.
export const ui = {
  W: 1920, H: 1080, U: 1, wins: [], full: null, aside: false,
  focus: null, glow: null, hover: null, heart: false, asked: '', drag: null, zoom: 1,
  bare: (() => { try { return localStorage.getItem('brain-hidden') === '1'; } catch { return false; } })(),          // only the heart: they hid the pages
  glance: false, words: false, there: false, wide: false, docked: 0,                   // what stands around the brain is asked for; he is saying something; he is here; he wants the whole width; his apps on the screen
  get near() { return this.wins.filter((w) => !w.far); },               // (the others float at the back: windows.js)
  get shown() { return this.aside ? 0 : this.near.length; },
  get small() { return this.docked > 0 || !this.aside && (!!this.full || this.near.length > 2 || this.near.some((w) => w.his)); },
  get column() { return this.there && !this.wide ? 400 : 236; },        // beside a small brain: what he says needs room
};
