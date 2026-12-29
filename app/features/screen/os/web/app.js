// The screen: your brain, and what is open in it. It looks; it does not change anything in the brain.
import { $, clamp, el, fore, keep, say, ui, when, plain } from './base.js';
import { go } from './wind.js';
import * as assistant from './assistant.js';
import * as light from './light.js';
import * as terms from './terms.js';
import * as win from './windows.js';
import { openKnow } from './know.js';
import * as week from './week.js';
import * as settings from './settings.js';
import * as writing from './writing.js';

const { byId } = light, all = new Map();           // every page by id, the days too
const LOOK = 4000;                                 // how often it asks whether something has changed
let version = '', built = '';

// ---------- the brain, as it is now ----------
async function get(path) {
  const r = await fetch(path), at = r.headers.get('X-Built'); built ||= at;
  if (at && at !== built && !ui.wins.length && !ui.asked && !ui.words) { location.reload(); return null; }      // this screen itself was changed
  if (r.status === 204) return null; if (!r.ok) throw new Error(`${path.split('?')[0]}: ${r.status}`); return r.json();
}
const same = (a, b) => a.title === b.title && a.summary === b.summary && a.updated === b.updated && a.latest === b.latest && a.points === b.points;        // (another group is nothing it learned)

async function look() {
  try {
    const now = await get(`/api/brain?have=${version}`); say($('nobrain'), ''); if (!now) return;
    const first = !version, changed = new Set(now.pages.filter((p) => !first && !(all.has(p.id) && same(all.get(p.id), p))).map((p) => p.id));
    all.clear(); for (const p of now.pages) all.set(p.id, p);
    const open = ui.focus?.d, size = light.size(); light.setPages(now.pages.filter((p) => p.type !== 'log' && p.id !== 'about'), changed, now.places); if (size !== light.size()) win.arrange();        // (that one is the heart)
    for (const w of [...ui.wins]) if (w.term) w.node = byId.get(w.page) || null; else if (w.his || w.know || w.set || w.week) continue; else if (!all.has(w.id)) win.shut(w); else { const K = light.dress(all.get(w.id)); win.dress(w, K.label, K.color); fillPage(w, true); }
    if (ui.focus && !ui.drag && !(Math.hypot(...ui.focus.d.map((v, i) => v - open?.[i])) < .1)) light.face(ui.focus.home);        // (its page has another place now)
    if (ui.hover && !byId.has(ui.hover.id)) ui.hover = null;
    const news = [...changed].map((id) => byId.get(id)).find(Boolean);       // it turns to what it has just learned, unless you are busy with it
    if (news && !ui.focus && !ui.asked && !ui.drag) { light.face(news.home); light.level(); }
    sides(); if (!first) week.changed(); version = now.version;
  } catch { say($('nobrain'), 'The brain is not answering. Start this screen again.'); }
}

const WEEK = 'What the brain took in, and where from';
function sides() {
  const pages = [...all.values()], row = (p, name, text) => el('button', { onclick: () => openPage(p.id) }, name, el('small', {}, text));
  const fresh = pages.filter((p) => p.type !== 'log' && !p.personal).sort((a, b) => b.updated.localeCompare(a.updated) || b.points - a.points).slice(0, 3);
  const days = pages.filter((p) => p.type === 'log').sort((a, b) => b.id.localeCompare(a.id)).slice(0, 3);
  $('new').replaceChildren(el('h2', {}, 'New in the brain'), ...fresh.map((p) => row(p, p.title, p.latest || p.summary)), el('button', { onclick: week.openWeek }, week.TITLE, el('small', {}, WEEK)));
  $('days').replaceChildren(...(days.length ? [el('h2', {}, 'Your last days')] : []), ...days.map((p) => row(p, when(p.id) || p.title, p.latest || p.summary)));
}

// what is plugged into the brain, and when it reads; under it the two windows that are not pages of the brain
const SETTINGS = 'How it talks, what it may do, how it stands';
let amiss = '';
const hider = el('button', { onclick: () => light.bare(!ui.bare) });
(ui.bared = () => hider.replaceChildren(ui.bare ? 'Show the brain' : 'Hide the brain', el('small', {}, ui.bare ? 'Only the core is there now' : 'Only the core stays')))();
async function plugs() {
  try {
    const now = await get('/api/plugs'), line = (text, name = '') => el('p', { className: name }, text); if (!now) return;
    $('plugs').replaceChildren(el('h2', {}, 'Plugged in'), ...now.plugs.map((p) => el('p', { className: p.wrong ? 'one bad' : 'one' }, el('b', {}, p.name), p.wrong || p.says)), ...(now.reads ? [line(now.reads)] : []), ...now.wrong.map((w) => line(w, 'bad')), hider, el('button', { onclick: openKnow }, 'Get to know me', el('small', {}, 'What the brain may read by itself')), el('button', { onclick: () => settings.openSettings() }, 'Settings', el('small', {}, SETTINGS)));
    const bad = $('plugs').textContent && JSON.stringify([now.wrong, now.plugs.filter((p) => p.wrong).map((p) => [p.name, p.wrong])]); if (bad !== amiss && bad !== '[[],[]]') win.hint('left'); amiss = bad;
  } catch { /* look() says so when it is gone */ }
}

// ---------- a page in a window ----------
function pieces(list) {
  // (a day in brackets is said as one says it, and quietly)
  const said = (t) => t.split(/\((\d{4}-\d\d-\d\d)\)/).map((x, i) => (i % 2 ? el('time', {}, when(x) || x) : x)).filter((x) => x !== '');
  return list.flatMap((p) => (typeof p === 'string' ? said(p) : p.b ? el('strong', {}, p.b) : el('a', { className: 'to', tabIndex: 0, role: 'link', k: light.dress(all.get(p.to))?.color, data: { to: p.to } }, p.text)));
}
function block(b) {
  if (b.kind === 'head') return el('h2', {}, ...pieces(b.text));
  if (b.kind === 'row') return el('div', { className: 'cells' }, ...b.cells.map((c) => el('span', {}, ...pieces(c))));
  if (b.kind === 'code') return el('pre', {}, ...b.text);
  return el('div', { className: `fact${b.depth ? ' under' : ''}` }, el('p', {}, ...pieces(b.text)), ...(b.when ? [el('small', {}, when(b.when))] : []));
}
async function fillPage(w, again) {
  const p = all.get(w.id), at = w.in.scrollTop; let page;
  try { page = await get(`/api/page?id=${encodeURIComponent(p.id)}`); } catch { w.turning?.cancel(); w.turning = null; return; }
  const turning = !again && w.turning; if (turning) await turning.finished.catch(() => {}); if (w.id !== p.id) return;                       // another page was opened in it meanwhile
  const folder = !terms.trouble && terms.folders.find((f) => f.page === p.id), near = p.near.map((id) => all.get(id)).filter(Boolean).sort((a, b) => (a.type === 'log') - (b.type === 'log') || b.near.length - a.near.length);
  const linked = near.map((x) => el('button', { className: 'lk', k: light.dress(x).color, data: { to: x.id } }, el('i'), el('span', {}, x.type === 'log' ? when(x.id) || x.title : plain(x.title), ...(p.drawn?.[x.id] ? [el('small', {}, p.drawn[x.id])] : []))));
  w.in.replaceChildren(el('h1', { className: p.title.length > 22 ? 'long' : '' }, p.type === 'log' ? when(p.id) || p.title : p.title), el('p', { className: 'now' }, p.summary), ...(p.groups?.length ? [el('p', { className: 'groups' }, ...p.groups.map((name) => el('button', { onclick: () => lightUp(name) }, name)))] : []), ...(folder ? [el('button', { className: 'act', onclick: () => terms.openIn(folder.path) }, 'Open Claude here')] : []),
    el('div', { className: 'cols' }, el('div', {}, ...page.blocks.map(block)), el('div', {}, ...(linked.length ? [el('h2', {}, 'Linked to'), ...linked] : []))));
  w.in.scrollTop = again ? at : 0; if (turning) { turning.cancel(); if (w.turning === turning) w.turning = null; fore(w.in); }
}
// a group lights up where its pages are, each in the place of its own subject
function lightUp(name) {
  const own = light.nodes.filter((n) => n.page.groups?.includes(name)), on = ui.glow && ui.glow.size === own.length && own.every((n) => ui.glow.has(n));
  ui.glow = on ? null : new Set(own); win.arrange(); light.wake();
}
// another page in the same window: the one that was read sinks back, the next one comes to where it stood
const sink = (e) => (go(e), e).animate([{ opacity: 1, transform: 'perspective(1400px) translateZ(0)' }, { opacity: 0, transform: 'perspective(1400px) translateZ(-300px)' }], { duration: 260, easing: 'ease-in', fill: 'forwards' });
const paper = (w) => !w.term && !w.his && !w.know && !w.set && !w.week;            // a page of the brain, not a program and not what the assistant shows
function openPage(id, beside) {
  const p = all.get(id); if (!p) return; const K = light.dress(p), pages = ui.wins.filter((x) => paper(x) && (!x.far || x.id === id)), before = pages.find((x) => x.node && x.node === ui.focus);
  let w = pages.find((x) => x.id === id); const there = !!w;
  if (!w && !beside) w = before || pages.at(-1);
  if (!w) w = win.open(K.label, K.color);
  w.id = id; w.name = p.type === 'log' ? when(p.id) || p.title : p.title; w.node = byId.get(id) || null; win.dress(w, K.label, K.color);
  if (w.node) light.beam(w.node);
  if (!there) { w.turning?.cancel(); w.turning = w.in.children.length && w.in.animate ? sink(w.in) : null; fillPage(w); }
  win.show(w);
}
$('wins').addEventListener('click', (e) => { const to = e.target.closest('[data-to]'); if (to) openPage(to.dataset.to, e.shiftKey || e.ctrlKey); });
$('wins').addEventListener('auxclick', (e) => { const to = e.button === 1 && e.target.closest('[data-to]'); if (to) openPage(to.dataset.to, true); });

// Terminals and what the assistant shows are only put away.
const shutPages = () => ui.wins.filter((x) => paper(x) || x.know || x.set || x.week || x.kept).forEach((w, i, all) => win.shut(w, i < all.length - 1));
function clear() { ask(''); shutPages(); Object.assign(ui, { focus: null, glow: null, hover: null, full: null, aside: ui.near.length > 0, glance: false, zoom: 1 }); light.level(); win.arrange(); }

// ---------- one line for everything: just type ----------
// the page that is meant by a few words: by its name, else what a search finds with every one of them in it
async function best(q) {
  const s = simple(q), cut = (t) => simple(t).split(/[^\p{L}\p{N}]+/u).filter(Boolean), flat = (t) => cut(t).join(''), words = cut(q).filter((w) => !SMALL.has(w)); if (!words.length) return null;
  const has = (t) => { const own = new Set(cut(t)); return words.every((w) => own.has(w)); }, one = words.join('');
  const named = [...all.values()].filter((p) => simple(p.title) === s || has(p.title) || one.length > 3 && flat(p.title).startsWith(one)).sort((a, b) => a.title.length - b.title.length)[0]; if (named) return named;
  const more = await get(`/api/search?q=${encodeURIComponent(q)}`).catch(() => []); const hit = more.find((m) => all.has(m.id) && has(`${all.get(m.id).title} ${all.get(m.id).summary} ${m.text}`)); return hit ? all.get(hit.id) : null;
}
// a group of pages by its name: { name, nodes }
function group(q) {
  const s = simple(q).replace(/^(?:the|my|your|all|all the|all my) /, '').replace(/ (?:group|pages|nodes|cells)$/, ''), name = [...new Set([...all.values()].flatMap((p) => [p.group, ...p.groups || []]).filter(Boolean))].find((g) => simple(g) === s);
  const nodes = name ? light.nodes.filter((n) => n.page.group === name || n.page.within === name || n.page.groups?.includes(name)) : []; return nodes.length > 1 ? { name, nodes } : null;
}
const SMALL = new Set('a an the my your our all any every some and or of for from about on in to with is are this that these those new latest last page pages note notes'.split(' '));
const simple = (s) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
let hits = [], pick = 0, asking = 0;
function ask(q) {
  const was = ui.asked; ui.asked = q; clearTimeout(asking); pick = 0;
  if (q && !was) terms.ask().catch(() => {});            // a folder made since
  if (!q) { if (was) { ui.glow = null; win.hold(ui.aside ? null : ui.full || ui.near.findLast((w) => w.node)); win.arrange(); } return; }
  $('q').textContent = q; const s = simple(q.trim()), score = (p) => { const t = simple(p.title); return t.startsWith(s) ? 3 : t.split(/[^\p{L}\p{N}]+/u).some((w) => w.startsWith(s)) ? 2 : t.includes(s) ? 1 : 0; };
  const named = s ? [...all.values()].filter(score).sort((a, b) => score(b) - score(a) || b.near.length - a.near.length).slice(0, 5).map((p) => ({ id: p.id, text: p.summary })) : [], claudes = claudeIn(s);
  if (claudes.first) return found([...claudes.list, ...named].slice(0, 8));
  if (s.length > 2 && ['get to know me', 'documents', 'what it may read', 'folders'].some((t) => t.startsWith(s))) named.unshift({ go: openKnow, name: 'Get to know me', text: 'What the brain may read by itself', label: 'Brain', color: '#ffd98a' });
  if (s.length > 2 && ['settings', 'preferences', 'options'].some((t) => t.startsWith(s))) named.unshift({ go: () => settings.openSettings(), name: 'Settings', text: SETTINGS, label: 'Brain and assistant', color: '#c9d4ea' });
  if (s.length > 2 && ['came in this week', 'this week', 'new this week', 'what came in', 'what is new'].some((t) => t.startsWith(s))) named.unshift({ go: week.openWeek, name: week.TITLE, text: WEEK, label: 'Brain', color: week.COLOR });
  if (s.length > 2 && ui.there && ['conversation', 'write to him', 'chat', 'type'].some((t) => t.startsWith(s))) named.unshift({ go: writing.openWriting, name: writing.TITLE, text: 'What was said, and a line to write in', label: 'Talk', color: writing.COLOR });
  named.push(...claudes.list);
  found(named, !named.length && s.length > 1 ? 'Looking…' : ''); if (s.length < 2) return;
  asking = setTimeout(async () => { try { const more = await get(`/api/search?q=${encodeURIComponent(q)}`); if (ui.asked === q) found([...named, ...more.filter((m) => !named.some((n) => n.id === m.id))].slice(0, 7), 'Nothing about that yet'); } catch { /* look() says so when it is gone */ } }, 140);
}
// "claude" opens one in the projects folder, "claude trading" in that project; a project's own name offers it too
function claudeIn(s) {
  if (terms.trouble || !terms.folders.length) return { list: [] };
  const [first, ...rest] = s.split(/\s+/), other = { codex: 'Codex', opencode: 'OpenCode' }[first], called = !!other || first.length > 2 && ['claude', 'terminal'].some((w) => w.startsWith(first)), words = (called ? rest : [s]).filter((w) => w && w !== 'in');
  const to = terms.folders.filter((f) => words.every((w) => simple(f.name).includes(w))), offer = (f, i) => ({ go: () => terms.openIn(f.path, other ? first : 'claude'), name: called && !words.length && !i ? `New ${other || 'Claude'} terminal` : `${other || 'Claude'} in ${f.name}`, text: f.path });
  return called ? { first: to.length > 0, list: to.slice(0, 8).map(offer) } : { list: s.length > 2 ? to.slice(0, 2).map(offer) : [] };
}
function found(list, none) {
  const him = ui.asked.trim().length > 1 && assistant.typed(ui.asked.trim()); hits = [...list.filter((h) => h.go || all.has(h.id)), ...(him ? [him] : [])]; ui.glow = new Set(hits.map((h) => byId.get(h.id)).filter(Boolean)); const top = [...ui.glow][0]; if (top) light.face(top.home); draw(none); win.arrange();
}
function draw(none = '') {
  pick = clamp(pick, 0, Math.max(0, hits.length - 1));
  keep($('hits'), [...hits.map((h, i) => { const p = all.get(h.id) || { title: h.name, type: '' }, K = light.dress(p) || { label: h.label || 'Terminal', color: h.color || terms.COLOR }; return el('button', { className: `hit${i === pick ? ' on' : ''}`, k: K.color, data: { key: h.id || h.name }, onclick: (e) => choose(i, e.shiftKey) }, el('i'), el('span', {}, p.type === 'log' ? when(p.id) || p.title : p.title, el('em', {}, h.text)), el('small', {}, K.label)); }), ...(hits.some((h) => h.label !== 'Ctrl+Enter') || !none ? [] : [el('div', { className: 'none' }, none)])]);
}
function choose(i, beside) { const h = hits[i]; if (!h) return; ask(''); if (h.go) h.go(); else openPage(h.id, beside); }

addEventListener('keydown', (e) => {
  if (e.target.closest?.('.host, input, textarea')) return;            // it is being typed into (a terminal, or a typed line of Settings)
  if (e.key === 'Escape') {
    if (ui.asked) ask(''); else if (ui.glance && !ui.shown) win.glance(false); else if (ui.aside) win.show(ui.full || ui.near.at(-1)); else if (ui.full) win.fill(ui.full); else if (ui.near.at(-1)?.term) win.aside(); else if (ui.near.length) win.shut(ui.near.at(-1)); return;
  }
  if (e.key === 'Enter' && e.target.closest?.('a[data-to]')) return e.target.click();          // (a word in a sentence that is a link; a button would break the line)
  if (ui.asked && e.ctrlKey && e.key === 'Enter') { const him = assistant.typed(ui.asked.trim()); if (him) { e.preventDefault(); ask(''); him.go(); } return; }
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (ui.asked) {
    if (e.key === 'Enter') { e.preventDefault(); return choose(pick, e.shiftKey); }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); pick += e.key === 'ArrowDown' ? 1 : -1; return draw(); }
    if (e.key === 'Backspace') return ask([...ui.asked].slice(0, -1).join(''));
  }
  if (e.key === ' ' && !ui.asked) { if (!e.target.closest?.('button')) { e.preventDefault(); win.glance(); } return; }
  if ([...e.key].length === 1) { e.preventDefault(); ask(ui.asked + e.key); }
});

// ---------- the hand: turn it, look, open ----------
const cv = $('brain'), at = (e) => [e.clientX / ui.U, e.clientY / ui.U], { cam } = light;
const onSmall = (x, y) => ui.small && Math.hypot(x - cam.x, y - cam.y) < cam.r * 1.35;
cv.addEventListener('pointerdown', (e) => { if (e.button) return; const [x, y] = at(e); ui.drag = { x, y, yaw: cam.yaw, pitch: cam.pitch }; cv.setPointerCapture(e.pointerId); });
addEventListener('pointermove', (e) => { if (ui.glance) win.stay(); win.point(e.clientX, e.clientY); });
addEventListener('pointerout', (e) => { if (!e.relatedTarget) win.point(); });            // (it left the screen)
cv.addEventListener('pointermove', (e) => {
  const [x, y] = at(e), d = ui.drag;
  if (d) {
    d.moved ||= Math.hypot(x - d.x, y - d.y) > 5; if (!d.moved) return;
    ui.hover = null; ui.heart = false; cv.classList.add('drag'); cam.tyaw = d.yaw - (x - d.x) / cam.r * .9; cam.tpitch = clamp(d.pitch + (y - d.y) / cam.r * .9, -1.3, 1.3); return light.wake();
  }
  const n = light.under(x, y), heart = !n && light.onHeart(x, y) && all.get('about')?.title || false; cv.classList.toggle('on', !!(n || heart || onSmall(x, y)));
  if (n !== ui.hover || heart !== ui.heart) { ui.hover = n; ui.heart = heart; light.wake(); }
});
cv.addEventListener('pointerup', (e) => {
  const d = ui.drag, [x, y] = at(e); ui.drag = null; cv.classList.remove('drag'); if (!d || d.moved) return light.wake();
  if (ui.asked) return ask(''); if (onSmall(x, y)) return win.aside();
  const n = light.under(x, y); ui.hover = null; const heart = ui.heart; ui.heart = false; if (n || heart) openPage(n ? n.id : 'about', e.shiftKey); else light.wake();
});
cv.addEventListener('pointercancel', () => { ui.drag = null; cv.classList.remove('drag'); });
cv.addEventListener('pointerleave', () => { if (ui.drag) return; ui.hover = null; ui.heart = false; light.wake(); });
cv.addEventListener('wheel', (e) => { e.preventDefault(); if (ui.shown || ui.asked) return; ui.zoom = clamp(ui.zoom * Math.exp(-e.deltaY * .001), 1, 3.7); win.arrange(); }, { passive: false });

// ---------- begin ----------
function tick() { const d = new Date(); $('time').firstElementChild.textContent = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }); $('time').lastElementChild.textContent = d.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' }); }
function resize() { light.resize(); win.resize(); light.snap(); }
addEventListener('resize', resize); resize(); tick(); setInterval(tick, 5000);
await look(); setInterval(look, LOOK); plugs(); setInterval(plugs, LOOK * 5);
if (new URLSearchParams(location.search).has('assistant')) assistant.start({ openKnow, openPage, clear, shutPages, paper, best, group, known: (id) => all.get(id), ask, openWeek: week.openWeek, settings: settings.heard, openSettings: settings.openSettings, writing: writing.heard, openWriting: writing.openWriting });
terms.start();
addEventListener('beforeunload', (e) => { if (terms.any() && !ui.there) e.preventDefault(); });       // Ctrl+W is a habit in a terminal
Object.assign(window, { screenOf: { ui, openPage, openWeek: week.openWeek, openWriting: writing.openWriting, clear, ask, terms, openSettings: settings.openSettings, ...win, state: light.state, drawing: light.drawing, standing: light.standing, there: light.there } });      // for whoever drives the screen
