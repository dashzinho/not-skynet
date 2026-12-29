// The desktop: windows find their places round the brain. When they need the room, it goes small to the top left.
import { $, clamp, el, keep, ui } from './base.js';
import { cam, face, homeOf, lean, level, place, size, wake } from './light.js';
import { blows, come, fade, go, move, plain, settle, shape, stir } from './wind.js';

const EDGE = 40, TOP = 76, GAP = 20, OURS = .44;       // (OURS: of the room beside a docked app; many are never narrower than 800)

// beside a small brain: the room there is, and what windows leave of it to an app that is docked
const room = () => [ui.column, 28, ui.W - ui.column - 28, ui.H - 56];
function ours() { const [x, y, w, h] = room(); return ui.docked ? [x, y, w * OURS, h] : [x, y, w, h]; }
export function free() { const [x, y, w, h] = room(), from = ui.shown ? x + w * OURS + GAP : x; return [from / ui.W, y / ui.H, (x + w) / ui.W, (y + h) / ui.H]; }

function slots() {
  const { W, H, full, near: wins, small } = ui, n = wins.length;
  if (small) {
    const [x, y, w, h] = ours();
    if (full) return wins.map(() => [x, y, w, h]);
    const rows = n < 4 ? 1 : 2, cols = Math.ceil(n / rows), cw = (w - (cols - 1) * GAP) / cols, ch = (h - (rows - 1) * GAP) / rows;
    return wins.map((_, i) => [x + (i % cols) * (cw + GAP), y + Math.floor(i / cols) * (ch + GAP), cw, ch]);
  }
  if (n === 2) return [[EDGE, TOP, 630, H - TOP - EDGE], [W - EDGE - 630, TOP, 630, H - TOP - EDGE]];
  return wins.map((w) => (w.wide ? [W * .3, TOP, W * .7 - EDGE, H - TOP - EDGE] : [W * .43, TOP, W * .57 - EDGE, H - TOP - EDGE]));       // (wide: Settings, alone, has its words and two columns beside them)
}
const put = (e, [x, y, w, h]) => Object.assign(e.style, { left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px` });

function brainAt() {
  const { W, H, small, shown, asked, zoom } = ui, fit = (x, y, r) => [x, y, Math.min(r, (Math.min(x, y, H - y) - 20) / size())];         // (a brain that has grown is seen from farther off, never cut)
  if (asked) return fit(W * .68, H * .49, 420);
  if (small) return ui.column > 300 ? [ui.column / 2, 176, 124 * 1.23 / Math.max(1.23, size())] : [ui.column / 2, 124, 80 * 1.23 / Math.max(1.23, size())];
  if (shown === 2) return fit(W / 2, H * .45, 218);
  if (shown === 1) return ui.near[0].wide ? [W * .155, H * .47, 262 * 1.23 / Math.max(1.23, size())] : fit(W * .215, H * .47, 310);       // (beside a wide window it stands clear of it)
  const [x, y, r] = fit(W / 2, H * .465, Math.min(274, H * .255)); return [x, y, r * zoom];
}

// At rest there is only the brain. What stands around it comes when it is asked for, and goes again by itself;
let resting = 0;
export function stay() { clearTimeout(resting); resting = setTimeout(() => glance(false), 60000); }
export function glance(yes = !ui.glance) { ui.glance = yes; clearTimeout(resting); if (yes) stay(); arrange(); }
// or a part of it for a moment, when there is something in it they should know.
export function hint(part, over) { const e = $(part), now = (yes) => stir([e], () => e.classList.toggle('fresh', yes)); if (!e.classList.contains('fresh')) now(true); clearTimeout(e.leaves); e.leaves = setTimeout(() => { now(false); over?.(); }, 40000); }

// A window stands in the room of the brain: the edge beside it stays where it is, the far one comes toward you, like a screen
// curved round it. It is made that much smaller, so that turned it fills its place and no more. A terminal stands straight
// (what is pointed at in it is worked out from where its letters would lie), and so does what fills the screen.
const EYE = 2200, TURN = 9, LIFT = 70;           // (LIFT: how far its title stands before it, look.css)
function stand(w, [x, y, bw, bh]) {
  const straight = w.term || ui.full === w, a = (straight ? 0 : ui.small ? TURN * .45 : TURN) * Math.PI / 180, side = x + bw / 2 < cam.tx ? -1 : 1;
  const sin = Math.sin(a), cos = Math.cos(a), wide = straight ? bw : (bw * (EYE - LIFT * cos) - LIFT * sin * EYE) / (cos * EYE + bw * sin), high = straight ? bh : bh * (1 - (wide * sin + LIFT * cos) / EYE), s = w.el.style;
  w.back = Math.min(bw / wide, bh / high); s.setProperty('--back', w.back.toFixed(4)); w.el.classList.toggle('flat', straight);
  s.setProperty('--side', side); s.setProperty('--turn', `${-side * a * 180 / Math.PI}deg`); w.el.classList.toggle('west', side < 0);
  w.turn = -side * a; w.side = side; w.eye = EYE;
  return [side < 0 ? x + bw - wide : x, y + (bh - high) / 2, wide, high];
}
// where it comes from and goes back to: its own cell, else the heart
function home(w) { const [x, y, bw, bh] = w.box, n = w.node?.x != null ? w.node : cam, s = w.el.style; s.setProperty('--fx', `${n.x - (w.side < 0 ? x + bw : x)}px`); s.setProperty('--fy', `${n.y - y - bh / 2}px`); }
// the one you point at turns to face you; the others follow the pointer a little
// Everything on it hangs somewhere in the room: the nearer, the more it moves with the pointer (look.css).
const LAYERS = ['far', 'near', 'corner', 'air', 'home', 'left', 'days', 'words', 'ask', 'lost'];
let at = null, asked = 0;
function look() {
  asked = 0; const held = ui.wins.some((w) => w.el.classList.contains('held'));
  for (const w of ui.wins) { const [x, y, bw, bh] = w.slot || [0, 0, 0, 0]; w.el.classList.toggle('facing', !!at && !w.far && !held && at[0] > x && at[0] < x + bw && at[1] > y - EDGE && at[1] < y + bh); }          // (its title line stands a little above its place on a tall screen)
  const px = at ? (at[0] / ui.W * 2 - 1).toFixed(3) : 0, py = at ? (at[1] / ui.H * 2 - 1).toFixed(3) : 0;      // (told to what moves by it, not to the whole screen)
  lean(+px, +py); for (const e of [...LAYERS.map($), ...ui.wins.map((w) => w.el)]) { e.style.setProperty('--px', px); e.style.setProperty('--py', py); }
}
// the room goes on behind the words (small, far, many) and before them (large, out of focus, few)
function dust(where, many, least, most, dim) {
  for (let i = 1; i <= many; i++) {
    const r = (k) => Math.abs(Math.sin(i * k + many) * 43758.5453) % 1, d = least + r(12.9898) ** 3 * (most - least);
    $(where).append(el('i', { style: `left:${(r(78.233) * 104 - 2).toFixed(1)}%;top:${(r(37.719) * 104 - 2).toFixed(1)}%;width:${d.toFixed(1)}px;height:${d.toFixed(1)}px;opacity:${(dim * (.35 + .65 * r(4.137))).toFixed(2)}` }));
  }
}
dust('far', 110, 2.5, 9, .8); dust('near', 12, 16, 48, .22);
export function point(x, y) { at = x == null ? null : [x / ui.U, y / ui.U]; asked ||= requestAnimationFrame(look); }

// (a page he shows is a frame of its own, where the pointer is not seen from here: the page says when it is in it)
export function over(w, yes) { const [x, y, bw, bh] = w?.slot || []; if (yes && bw) point((x + bw / 2) * ui.U, (y + bh / 2) * ui.U); else point(); }

// ---------- the back of the room ----------
// What is sent back floats far off, small and dim, still what it was; a press on it, or a word, brings it forward again. An app of
// theirs that is docked is there as a still picture of itself (a window of Windows cannot be tilted or pushed away: dock.py back).
const stills = new Map(), shelved = new WeakSet(), DEEP = 190, HIGH = 124;
function shelf(i, n) {
  const { W, H, small, shown } = ui, row = (per) => Math.floor(i / per);
  if (small) { const per = ui.column > 300 ? 2 : 1; return [ui.column / 2 + (per > 1 ? (i % 2 ? 92 : -92) : 0), H - 290 - row(per) * 168, 158, 104]; }
  if (shown === 2) return [W / 2 + (i % 2 ? 125 : -125), 120 + row(2) * 180, 200, 124];
  if (shown === 1) return ui.near[0].wide ? [110 + (i % 2) * 210, 170 + row(2) * 180, 180, 116] : [330 + (i % 3) * 215, 130 + row(3) * 180, DEEP, HIGH];
  const k = Math.floor(i / 2); return [W / 2 + (i % 2 ? 1 : -1) * (600 + (k % 2) * 190), H * .3 + k * 190 + (i % 2) * 40, 250, 160];       // (nothing before them: round the brain, on both sides)
}
function away(e, [x, y, bw, bh], [cx, cy, sw, sh], pivot) {          // from its place to the shelf, through the depth between
  const k = Math.min(sw / bw, sh / bh), tx = cx - (x + bw / 2) - (pivot ? pivot * bw / 2 * (1 - k) : 0), ty = cy - (y + bh / 2), s = e.style;
  s.setProperty('--zx', `${(tx / k).toFixed(1)}px`); s.setProperty('--zy', `${(ty / k).toFixed(1)}px`); s.setProperty('--zz', `${(-EYE * (1 / k - 1)).toFixed(1)}px`); s.setProperty('--zt', `${cx < cam.tx ? 16 : -16}deg`);
  return [cx - bw * k / 2, cy - bh * k / 2, bw * k, bh * k];
}
function depths() {
  const far = [...ui.wins.filter((w) => w.far && w.box), ...stills.values()].sort((a, b) => a.far - b.far);
  $('back').replaceChildren(...far.map((w, i) => {
    const at = away(w.el, w.box, shelf(i, far.length), w.still ? 0 : -w.side), b = el('button', { className: shelved.has(w) ? 'here' : '', ariaLabel: `Bring ${w.name || w.title} forward`, k: w.color, onclick: () => (w.still ? w.front() : near(w)) }, el('span', {}, el('i'), w.name || w.title)); put(b, at); shelved.add(w); return b;
  }));
}
export function send(w) { if (w.far) return; w.far = Date.now(); if (ui.full === w) ui.full = null; if (ui.focus && w.node === ui.focus) { ui.focus = null; level(); } arrange(); }
export function near(w) { show(w); }
// their docked apps that are at the back: [{ id, name, from: its place as parts of this window, pic }]
export function apps(list, front) {
  for (const [id, s] of stills) if (!list.some((a) => a.id === id)) { stills.delete(id); move(shape(s.el), plain([s.box.map((v) => v * ui.U)]), { ms: 1200 }); s.el.classList.remove('far'); s.el.classList.add('came'); setTimeout(() => s.el.remove(), 900); }
  for (const a of list) {
    if (stills.has(a.id)) continue;
    const [x0, y0, x1, y1] = a.from?.length === 4 ? a.from : [.35, .2, .8, .8], s = { still: true, far: Date.now(), name: a.name, color: '#9fb4d8', front: () => front(a.id), box: [x0 * ui.W, y0 * ui.H, Math.max(80, (x1 - x0) * ui.W), Math.max(60, (y1 - y0) * ui.H)] };
    s.el = el('div', { className: 'still' }, ...(a.pic ? [el('img', { src: a.pic, alt: '' })] : [el('b', {}, a.name)])); put(s.el, s.box); $('stills').append(s.el); stills.set(a.id, s);
    const off = () => { if (stills.get(a.id) === s) stir([s.el], () => s.el.classList.add('far')); };
    if (blows() && a.pic) s.el.firstChild.decode().catch(() => {}).then(off); else requestAnimationFrame(() => requestAnimationFrame(off));
  }
  arrange();
}

// Whatever changes its place is carried there by the wind, and what comes or goes does so out of the brain and into it (wind.js).
const AROUND = ['time', 'air', 'home', 'left', 'days', 'open', 'doing', 'ask', 'words']; let stood = '', sized = false;
export function arrange() {
  const s = slots(), born = new Set(), far = [...ui.wins, ...stills.values()].filter((w) => w.far && w.box).sort((a, b) => a.far - b.far), moved = [];
  for (const w of [...ui.wins, ...stills.values()]) {
    const i = ui.near.indexOf(w), to = ui.asked ? '' : w.far ? `far ${shelf(far.includes(w) ? far.indexOf(w) : far.length, far.length).map(Math.round)}` : ui.aside || ui.full && ui.full !== w ? '' : (s[i] || []).map(Math.round).join();
    if (w.still && !w.el.classList.contains('far') || w.at === to) continue; w.at = to; if (!w.box) born.add(w.el); w.el.home = () => homeOf(w.node); moved.push(w.el);
  }
  const now = [ui.shown || ui.small, ui.small && !ui.asked, ui.column, !!ui.asked, !!ui.glow, ui.glance].join(), around = now !== stood; stood = now;
  if (sized || !moved.length && !around) return put_(); stir([...moved, ...(around ? AROUND.map($) : [])], put_, { born });
}
function put_() {
  const s = slots(), { near: wins, full, aside, shown, small } = ui;
  [cam.tx, cam.ty, cam.tr] = brainAt();
  wins.forEach((w, i) => {
    const away = aside || !!full && full !== w; w.el.classList.toggle('behind', away); w.el.inert = away;
    if (away && w.box) return;                     // out of sight it keeps its size: a program in it is not told of another
    w.slot = s[i]; const born = !w.box; put(w.el, w.box = stand(w, s[i])); if (born) home(w); w.fit?.();
  });
  for (const w of ui.wins) { w.el.classList.toggle('far', !!w.far); if (w.far) { w.el.inert = true; w.el.classList.remove('behind', 'facing'); } }
  depths();
  for (const w of wins) w.el.classList.toggle('across', !!(w.node || w.id === 'about') && w.box[0] < cam.tx);      // its thread comes in at the far end of its title line
  const on = (name, yes) => document.body.classList.toggle(name, !!yes);
  on('work', shown || small); on('small', small && !ui.asked); on('column', ui.column > 300); on('asking', ui.asked); on('near', ui.glow); on('glance', ui.glance);
  // whatever is open but out of sight can be brought back from the corner
  keep($('open'), (aside || full ? wins.map((w) => (w.tab = el('button', { k: w.color, onclick: () => show(w), data: { key: `${w.born}` }, className: `${w === full && !aside ? 'on' : ''}${w.busy ? ' busy' : ''}` }, el('i'), el('span', {}, w.name || w.title)))) : []));
  // what he says stands under the brain, wherever that is
  const [x, width] = small ? (ui.column > 300 ? [32, ui.column - 60] : [ui.W * .28, ui.W * .5]) : shown === 2 ? [690, 540] : shown === 1 ? (wins[0].wide ? [40, ui.W * .3 - 60] : [70, ui.W * .43 - 110]) : [ui.W / 2 - 440, 880];
  $('words').style.left = `${x}px`; $('words').style.width = `${width}px`;
  place(); wake();
}

export function open(title, color) {
  const button = (name, label, d, act) => { const b = el('button', { ariaLabel: label, title: label, onclick: act }); b.innerHTML = `<svg viewBox="0 0 12 12"><path d="${d}"/></svg>`; b.dataset.b = name; return b; };
  const w = { box: null, node: null, born: performance.now() }, bar = el('div', { className: 'bar' }, el('i'), el('b'), el('em', {}, 'Press again to end it'), button('full', 'Fill the screen', 'M7 1.5h3.5V5M5 10.5H1.5V7', () => fill(w)), button('close', 'Close', 'M2 2l8 8M10 2l-8 8', () => leave(w)));
  w.in = el('div', { className: 'in', tabIndex: -1 }); w.el = el('section', { className: 'win' }, el('div', { className: 'glass' }), bar, w.in); w.bar = bar; dress(w, title, color);
  bar.addEventListener('mousedown', (e) => { if (w.focus && !e.target.closest('button')) { e.preventDefault(); w.focus(); } });      // the keyboard stays in a terminal
  bar.addEventListener('dblclick', (e) => { if (!e.target.closest('button')) fill(w); });
  bar.addEventListener('pointerdown', (e) => { if (!e.target.closest('button') && !ui.full && ui.near.length > 1) carry(w, e); });
  if (blows()) { let soon = 0, till = 0; const first = new MutationObserver(() => {          // (what it says is often there a moment after it, and once more a moment later: it settles as what it is then)
    if (!w.in.textContent.trim()) return; const now = performance.now(); till ||= now + 700; if (now > till) return first.disconnect(); settle(w.in, 1700, .6); clearTimeout(soon); soon = setTimeout(() => { if (w.box && !w.far && w.in.isConnected) come(w.in); }, 90); });
    first.observe(w.in, { childList: true, subtree: true }); setTimeout(() => first.disconnect(), 8000); }
  $('wins').append(w.el); ui.wins.push(w); ui.full = null; ui.aside = false; ui.zoom = 1; return w;
}
export function dress(w, title, color) { w.title = title; w.color = color; w.el.style.setProperty('--k', color); w.bar.querySelector('b').textContent = title; }

export function show(w) { w.far = 0; shelved.delete(w); if (w.term) ui.hand = w; ui.aside = false; ui.glow = null; if (ui.full && ui.full !== w) ui.full = w; hold(w); arrange(); w.focus?.(); }
export function fill(w) { w.far = 0; shelved.delete(w); if (w.term) ui.hand = w; ui.full = ui.full === w ? null : w; hold(w); arrange(); w.focus?.(); }
export function aside() { ui.aside = true; ui.focus = null; ui.zoom = 1; level(); arrange(); }
export function hold(w) { ui.focus = w?.node || null; if (ui.focus) face(ui.focus.home); else level(); }

// A program ends with its window, so the first press only asks.
function leave(w) {
  if (!w.term || w.over || w.el.classList.contains('sure')) return shut(w);
  w.el.classList.add('sure'); w.focus?.(); setTimeout(() => w.el.classList.remove('sure'), 4000);
}
export function shut(w, more) {          // (more: others go with it, and what stays is arranged once)
  if (!ui.wins.includes(w)) return; w.onclose?.();
  ui.wins = ui.wins.filter((x) => x !== w); if (ui.full === w) ui.full = null; if (!ui.near.length) ui.aside = false;
  if (w.node === ui.focus) hold(ui.aside ? null : ui.near.findLast((x) => x.node));
  if (w.box) home(w); if (go(w.el, { home: () => homeOf(w.node) })) fade(w.el); w.el.inert = true; w.el.classList.add('gone'); setTimeout(() => w.el.remove(), 820); if (!more) arrange();
}

// drag a window by its bar: it changes places with the one it is dropped on
function carry(w, e) {
  const [left, top] = w.box, s = slots(), stop = new AbortController(); let to = ui.near.indexOf(w), moved = false;
  const move = (m) => {
    const dx = (m.clientX - e.clientX) / ui.U, dy = (m.clientY - e.clientY) / ui.U; if (!moved && Math.hypot(dx, dy) < 6) return;
    moved = true; w.el.classList.add('held'); $('ghost').classList.add('on'); w.box = [left + dx, top + dy, w.box[2], w.box[3]]; put(w.el, w.box);      // (its thread comes along)
    const off = ([x, y, bw, bh]) => Math.hypot(x + bw / 2 - m.clientX / ui.U, y + bh / 2 - m.clientY / ui.U); to = s.reduce((best, b, i) => (off(b) < off(s[best]) ? i : best), 0); put($('ghost'), s[to]);
  };
  const drop = () => { stop.abort(); w.el.classList.remove('held'); $('ghost').classList.remove('on'); const i = ui.wins.indexOf(w), j = ui.wins.indexOf(ui.near[to]); if (moved && i >= 0 && j >= 0) { [ui.wins[i], ui.wins[j]] = [ui.wins[j], ui.wins[i]]; requestAnimationFrame(arrange); } };
  addEventListener('pointermove', move, stop); addEventListener('pointerup', drop, stop); addEventListener('pointercancel', drop, stop);
}

export function resize() { ui.U = innerWidth / ui.W; ui.H = innerHeight / ui.U; Object.assign($('ui').style, { width: `${ui.W}px`, height: `${ui.H}px`, transform: `scale(${ui.U})` }); sized = true; arrange(); sized = false; }
export const inside = (x, low, high) => clamp(x, low, Math.max(low, high));
