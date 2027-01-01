// The brain as light: a globe of pages round a heart. It is also who listens, thinks and talks: see state().
import { grain, lay } from './grains.js';
import * as wind from './wind.js';
import { $, COLORS, KINDS, TAU, chance, clamp, cross, dot, len, mix, scale, ui, unit, plain } from './base.js';

export const nodes = [], byId = new Map();
export const cam = { x: 960, y: 500, r: 274, yaw: 0, pitch: 0, tx: 960, ty: 500, tr: 274, tyaw: 0, tpitch: 0, spin: true };
const GLOW = 760, REST = 14000, CALMLY = 1000 / 24, SMALL = 1000 / 10;      // this long after the last touch it turns on with 24 pictures a second (small, 10) instead of all the screen can show; asleep too, and as sharp (27 Dec 2026: a quarter of the dots, 8 times a second, was "pixelised and very slow")
let order = [], links = [], dust = [], beams = [], fires = [];

// ---------- the pages, each in a place of its own, near what it is linked to ----------
const middle = {}, PLACES = 'skynet places 6';       // middle: where each group ended up on the globe
let groups = {};                                     // the brain's own, by name: { label, color, dir }
// How a page looks: in the colour of its group. One that has none is pale and on its own, only called what it is; the page
// on the person is the heart itself, as all of it is about them: see onHeart().
export const dress = (p) => p && (groups[p.group] || KINDS[p.type] && { ...KINDS[p.type], color: p.id === 'about' ? KINDS.me.color : p.type === 'log' ? KINDS.log.color : ALONE });
const ALONE = '#c9d4ea';
// How far out: how much it matters. The heart is the person; a page with many links, most of all to smaller ones that branch off
// it, lies deep, though never in the heart, and moves inwards as it grows; the small ones are the surface; what nothing ties to
// the rest drifts outside. Where it gets crowded the less important make room outwards, never past the edge; where that is not
// enough the whole globe grows, evenly, so that a brain that fills up stays a ball (26 Dec 2026: each crowd bulged on its own).
// How big it is follows from how much is in it: the smallest globe in which every page has its room (APART), from YOUNG up (27 Dec
// 2026: every brain began at the size of a full one, and a small one hung in a wide empty shell). CLOSE: so many may lie close in any brain, or one tight group of a young one blows it up.
const CORE = .42, SURFACE = 1.12, EDGE = 1.23, YOUNG = .9, LIMIT = 3.2, SQUEEZED = .03, CLOSE = 4, APART = .2, FEW = 8;          // (FEW: a young brain, where nothing has more than this, has no page near the core yet)
let globe = 1.23;            // how far out the outermost lies
export const size = () => globe;
// near: all it is linked to; tied: without what only a list the program keeps leads to (`listed` in reader.py). Such a link is
// there to be seen and pressed, and says nothing about what matters or belongs together: only `tied` weighs and pulls.
// A page lies under the wider page it is tied to, so a topic, what is in it and the details of that are layers, each further out
// than the one before (30 Dec 2026: counted by its own links alone, a part with many details lay as deep and was as big as the
// topic it is part of). Wider: a page on the person's life that leads to several before any other, and a day's notes last; then a main
// page (mains.py) over its parts, and the first page of a group that holds the other's; then the one with more links. Of several, the one in its own group, else the one most of its group is tied to.
const UNDER = .14, FULL = 40;          // UNDER: so much further out at least; FULL: in a brain where nothing weighs more than this, nothing has the full size yet
const rank = (n) => (n.page.type === 'log' ? 0 : n.page.type === 'me' && n.tied.size > 2 ? 2 : 1), holds = (a, b) => a.page.parts?.includes(b.id) || b.page.parent === a.id || a.first && a.of !== b.of && [b.page.within, ...b.page.around || []].includes(a.page.group);
const wider = (a, b) => rank(a) - rank(b) || holds(a, b) - holds(b, a) || a.tied.size - b.tied.size;
function weigh() {
  const of = {}; for (const n of nodes) { n.under = null; (of[n.of] ||= []).push(n); }
  for (const n of nodes) n.first = groups[n.of] && !of[n.of].some((m) => rank(m) - rank(n) > 0 || rank(m) === rank(n) && m.tied.size > n.tied.size);
  const kin = (m, n) => (groups[n.of] ? m.of === n.of ? Infinity : of[n.of].filter((x) => x.tied.has(m)).length : 0), below = (m, n) => { for (let x = m; x; x = x.under) if (x === n) return true; return false; };
  for (const n of [...nodes].sort((a, b) => wider(b, a) || (a.id < b.id ? -1 : 1))) if (!n.page.list) {
    n.under = [...n.tied].filter((m) => !m.page.list && wider(m, n) > 0 && !below(m, n)).map((m) => [m, kin(m, n)])
      .sort(([a, x], [b, y]) => (x === y ? 0 : y - x) || wider(b, a) || (a.id < b.id ? -1 : 1))[0]?.[0] || null;
  }
  const parts = new Map(nodes.map((n) => [n, []])), w = new Map(); for (const n of nodes) if (n.under) parts.get(n.under).push(n);
  const all = (n) => { if (!w.has(n)) w.set(n, n.tied.size + parts.get(n).reduce((s, m) => s + all(m), 0)); return w.get(n); };          // its links and all that lies under it: always more than any part of it
  nodes.forEach(all); return w;
}
function layer() {
  const w = weigh(), most = Math.max(FEW, ...w.values()), full = Math.log2(1 + Math.max(FULL, most));
  for (const n of nodes) n.r = n.page.list ? 14 : 2 + 24 * (Math.log2(1 + w.get(n)) / full) ** 1.6;         // the more it is linked to and holds, the bigger, to be seen at a glance
  for (const n of nodes) if (n.page.list) w.set(n, most);          // (the lists the program keeps lead to much: deep, one above the heart, one below)
  const order = [...nodes].sort((a, b) => w.get(b) - w.get(a) || (a.id < b.id ? -1 : 1));
  for (globe = YOUNG; ; globe = Math.min(LIMIT, globe + .03)) {
    const there = [], by = globe / EDGE, deep = CORE * Math.max(1, by), top = SURFACE * by; let tightly = 0;
    for (const n of order) {
      let out = (n.tied.size || n.page.group || n.page.list ? top - (top - deep) * (Math.log2(1 + w.get(n)) / Math.log2(1 + most)) ** 1.6 : 1.2 * by) + (chance(`${n.id} `)() - .5) * .06;
      if (n.under) out = Math.max(out, len(n.under.home) + UNDER * by);          // (it was placed before: it weighs more)
      const near = there.filter((m) => dot(m.d, n.d) > .8), tight = () => near.some((m) => Math.hypot(...m.home.map((v, k) => v - n.d[k] * out)) < APART);
      while (tight()) { if (out >= globe) { tightly++; break; } out = Math.min(globe, out + .03); }
      n.home = scale(n.d, Math.min(globe, out)); there.push(n);
    }
    if (tightly <= Math.max(CLOSE, order.length * SQUEEZED) || globe >= LIMIT) break;
  }
}
const kept = (given) => { if (given?.pages && given.groups) return given; try { return JSON.parse(localStorage.getItem(PLACES)) || { pages: {}, groups: {} }; } catch { return { pages: {}, groups: {} }; } };
const jitter = (d, by, rnd) => unit(d.map((v) => v + (rnd() + rnd() - 1) * by));

// A new group gets a gap on the globe, near the groups it is linked to, and the colour that is used least; one that follows another (it was named
// anew, or joined) takes over the place and the colour, so that the eye finds it again. One within a wider group lies beside the
// middle of that one, in its colour; one whose pages lie together already is where they are, and they stay; or, while the brain has room for it (`regions` in reader.py), as one of its own next to
// those it belongs with. -> { renamed: who took over from whom, again: the groups that have another place now, stays: those that are where their pages were }
function gather(pages, places) {
  const before = { ...places.groups, ...groups }, wide = new Map(pages.filter((p) => p.group && p.within !== p.group).map((p) => [p.group, p.within]));
  const names = [...new Set(pages.flatMap((p) => [p.within, p.group]).filter(Boolean))].sort((a, b) => wide.has(a) - wide.has(b) || (a < b ? -1 : 1));
  const taken = new Set(names), renamed = new Map(), again = new Set(), stays = new Set(), of = new Map(pages.map((p) => [p.id, p.group]));
  const apart = (a, b) => Math.hypot(...a.map((v, i) => v - b[i])), most = (count, first = () => 0) => Object.keys(count).sort((a, b) => first(b) - first(a) || count[b] - count[a])[0];
  const free = () => { const used = Object.values(groups).map((x) => x.color), times = (c) => used.filter((x) => x === c).length; return [...COLORS].sort((a, b) => times(a) - times(b))[0]; };
  const lie = (name, own) => {
    const at = own.map((p) => byId.get(p.id)?.d ?? places.pages[p.id]?.slice(0, 3)).filter(Boolean), sum = at.reduce((s, d) => s.map((v, k) => v + d[k]), [0, 0, 0]);
    if (at.length * 2 <= own.length || Math.hypot(...sum) < at.length * TOGETHER) return null; stays.add(name); return unit(sum);
  };
  const kin = new Map(pages.filter((p) => p.within).map((p) => [p.within, [p.within, ...p.around || []]])), akin = (a, b) => kin.get(a)?.some((x) => kin.get(b)?.includes(x));
  groups = Object.fromEntries(names.filter((n) => before[n] && before[n].in === wide.get(n)).map((n) => [n, before[n]]));
  for (const name of names.filter((n) => !groups[n])) {
    const count = {}, tied = {}, w = wide.get(name), own = pages.filter((p) => p.group === name || p.within === name);
    for (const p of own) { const was = byId.get(p.id)?.of ?? places.pages[p.id]?.[3]; if (before[was] && (!taken.has(was) || wide.get(was) === name)) count[was] = (count[was] || 0) + 1; }
    const from = before[name] ? name : most(count, (n) => !taken.has(n)), follows = from && !taken.has(from) && before[from].in === w;
    if (follows) { taken.add(from); renamed.set(from, name); }
    if (w) {
      const d = groups[w].dir, u = unit(cross(Math.abs(d[1]) < .9 ? [0, 1, 0] : [1, 0, 0], d)), v = cross(d, u), beside = names.filter((n) => groups[n] && wide.get(n) === w).map((n) => groups[n].dir);
      const ring = Array.from({ length: 12 }, (_, i) => { const a = (chance(w)() + i / 12) * TAU; return unit(d.map((x, k) => x + (u[k] * Math.cos(a) + v[k] * Math.sin(a)) * .75)); }), room = (x) => Math.min(.9, ...beside.map((y) => apart(x, y)));
      groups[name] = { label: name, in: w, color: groups[w].color, dir: follows || before[name] ? before[from].dir : lie(name, own) || ring.reduce((best, x) => (room(x) > room(best) + .001 ? x : best)) };
      if (!follows && !before[name] && !stays.has(name)) again.add(name);       // (one that was there drifts to its new neighbours)
      continue;
    }
    for (const p of own) for (const id of p.near) if (groups[of.get(id)]) tied[of.get(id)] = (tied[of.get(id)] || 0) + 1;
    for (const n in groups) if (!wide.has(n) && akin(n, name)) tied[n] = (tied[n] || 0) + own.length * 3;
    const all = Object.values(tied).reduce((s, v) => s + v, 0), room = (d) => Math.min(1.1, ...Object.values(groups).map((x) => apart(d, x.dir))) - (all ? Object.entries(tied).reduce((s, [g, v]) => s + v / all * apart(d, groups[g].dir), 0) * .3 : 0);
    groups[name] = { label: name, color: from && !before[from].in ? before[from].color : free(), dir: from ? before[from].dir : lie(name, own) || SPOTS.reduce((best, d) => (room(d) > room(best) ? d : best)) };
  }
  return { renamed, again, stays };
}
const SPOTS = Array.from({ length: 80 }, (_, i) => { const y = 1 - (i + .5) / 40, a = i * 2.4; return [Math.cos(a) * Math.sqrt(1 - y * y), y, Math.sin(a) * Math.sqrt(1 - y * y)]; });

const TOGETHER = .7;         // from this on the pages of a new group lie in one place (1: all in one spot)
// given: where the pages lay when the screen was last shown, wherever that was (server.py keeps it)
export function setPages(pages, changed, given) {
  const first = !nodes.length, now = performance.now(), here = new Set(pages.map((p) => p.id)), places = kept(first && given);
  const { renamed, again, stays } = gather(pages, places);
  for (const n of nodes.filter((n) => !here.has(n.id))) { nodes.splice(nodes.indexOf(n), 1); byId.delete(n.id); }
  const fresh = new Set();
  for (const p of pages) {
    let n = byId.get(p.id); const of = groups[p.group] ? p.group : `:${p.type}`, kept = places.pages[p.id];
    if (!n) { n = { id: p.id, alpha: 0, lit: 0, grow: 0, use: 0, rnd: chance(p.id) }; if (kept) Object.assign(n, { d: kept.slice(0, 3), of: kept[3], lies: kept[4] }); nodes.push(n); byId.set(p.id, n); }
    if (!n.d || again.has(of) || n.of !== of && renamed.get(n.of) !== of && !stays.has(of)) { n.d = groups[p.group] ? jitter(dress(p).dir, .5, n.rnd) : unit([n.rnd() - .5, n.rnd() - .5, n.rnd() - .5]); fresh.add(n); }        // (new, or in another group now, or that has moved)
    Object.assign(n, { page: p, name: p.title, of, look: dress(p), color: dress(p).color });
    if (changed.has(p.id)) { n.use = now + 9000; beams.push({ to: n, at: now + 300 }); }
  }
  links = [];
  for (const n of nodes) n.near = new Set(n.page.near.map((id) => byId.get(id)).filter(Boolean));
  for (const n of nodes) n.tied = new Set([...n.near].filter((m) => !n.page.listed?.includes(m.id)));
  for (const a of nodes) for (const b of a.near) if (a.id < b.id) { const rnd = chance(a.id + b.id); links.push({ a, b, faint: !a.tied.has(b), run: Array.from({ length: 2 }, () => [rnd(), (.05 + rnd() * .09) * (rnd() < .5 ? -1 : 1), 10 + rnd() * 7]) }); }
  for (const n of nodes) n.want = chance(`${n.of} ${n.page.within} ${n.page.around} ${[...n.tied].map((m) => m.id).sort()}`)();
  settle(fresh, nodes.every((n) => fresh.has(n)) || first && !places.ball);          // (places from before 26 Dec 2026 lie as in a box: once, all find theirs from where they are)
  layer();
  // the order they grow in: the deepest first, each out of the one it is linked to that was there before it, or out of the heart
  order = [...nodes].sort((a, b) => len(a.home) - len(b.home)); order.forEach((n, i) => { n.turn = .12 + .88 * i / order.length; n.from = order.find((m) => m.turn < n.turn && n.tied.has(m) && order.indexOf(m) < i) || null; n.tone ??= 0; n.there ??= 0; });
  for (const n of nodes) {
    const rnd = chance(n.id);
    n.at = n.at || (first ? n.home.slice() : [0, 0, 0]);          // a new thought comes out of the heart
    n.specks = Array.from({ length: Math.min(12, n.page.points) }, () => [rnd() * TAU, 2.5 + rnd() * 2.6, .5 + rnd() * .8]);
  }
  for (const n of nodes) if (groups[n.of]) middle[n.of] = null;
  for (const k of Object.keys(middle)) { const own = nodes.filter((n) => n.of === k); if (own.length) middle[k] = { at: unit(own.reduce((s, n) => s.map((v, i) => v + n.d[i]), [0, 0, 0])), color: own[0].color }; else delete middle[k]; }
  for (const k in groups) { const own = middle[k] ? null : nodes.filter((n) => n.page.within === k); if (middle[k] || own.length) groups[k].dir = middle[k]?.at || unit(own.reduce((s, n) => s.map((v, i) => v + n.d[i]), [0, 0, 0])); }
  const now_ = JSON.stringify({ ball: 1, groups, pages: Object.fromEntries(nodes.map((n) => [n.id, [...n.d.map((v) => +v.toFixed(4)), n.of, n.lies ?? 0]])) });
  try { localStorage.setItem(PLACES, now_); } catch { /* it works without, places are only not kept */ }
  if (nodes.length && now_ !== told) { told = now_; fetch('/api/places', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: now_ }).catch(() => { told = ''; }); }
  scatter(); place(); wake();
}

// Linked is related, so it lies near, in whatever group: links pull, a group holds its pages loosely, and all keep apart, so
// that the globe is filled. What moves a page is held back as a whole: held back along each axis by itself it drew them all into a box.
// It goes on until nothing moves any more. Once laid out only the pages that are new or linked
// otherwise, and those tied to them, look for their place anew, a little each time the brain changes, and the others only make
// way: groups that are linked more and more drift together, nothing jumps, and all else lies about where it was. The lists the program keeps have a
// place of their own, right above and right below the heart.
let told = '';              // the places as they were last given to be kept
const AT_REST = .002, HOLD = .03, PULL = .025, DAY = .3, STEP = .05, ASIDE = .01;       // (DAY: a day's notes are faint and lie in the gaps, so they push the pages one sees less)
function settle(fresh, all) {
  const count = nodes.length, push = .2 / count, was = new Map(nodes.map((n) => [n, n.d])), lists = nodes.filter((n) => n.page.list && !n.page.group).sort((a, b) => (a.id < b.id ? -1 : 1));
  const other = nodes.filter((n) => all || fresh.has(n) || n.lies !== n.want), free = new Set(other.flatMap((n) => [n, ...n.tied])), all_ = nodes.filter((n) => !lists.includes(n));
  lists.forEach((n, i) => { n.d = [0, i % 2 ? 1 : -1, 0]; n.lies = n.want; }); if (!free.size) return;
  const rounds = Math.round(clamp(4e6 / count ** 2, 15, 1200)), names = (n) => (groups[n.of] ? [n.of, n.page.within, ...n.page.around || []].filter((g, i, x) => g && x.indexOf(g) === i) : []);
  for (let i = 0; i < rounds; i++) {
    const heart = {}, calm = Math.min(1, 2 - 2 * i / rounds); let most = 0;
    for (const n of nodes) for (const g of names(n)) heart[g] = (heart[g] || [0, 0, 0]).map((v, k) => v + n.d[k]);
    for (const g in heart) heart[g] = unit(heart[g]);
    for (const a of all_) {
      const [x, y, z] = a.d, f = [0, 0, 0], pull = PULL / Math.sqrt(a.tied.size || 1);
      for (const g of names(a)) for (let k = 0; k < 3; k++) f[k] += (heart[g][k] - a.d[k]) * HOLD;
      for (const b of a.tied) for (let k = 0; k < 3; k++) f[k] += (b.d[k] - a.d[k]) * pull;
      for (const b of nodes) if (a !== b) { const u = x - b.d[0], v = y - b.d[1], w = z - b.d[2], q = push * (b.page.type === 'log' ? DAY : 1) / (u * u + v * v + w * w + .002); f[0] += u * q; f[1] += v * q; f[2] += w * q; }
      const by = Math.min(1, .05 / (Math.hypot(...f) || 1)) * calm; a.d = unit(a.d.map((v, k) => v + f[k] * by)); most = Math.max(most, Math.hypot(a.d[0] - x, a.d[1] - y, a.d[2] - z));
    }
    if (most < AT_REST) break;
  }
  let there = true;         // (not all the way: on with it next time)
  if (!all) for (const n of all_) if (!fresh.has(n)) { const far = Math.hypot(...n.d.map((v, k) => v - was.get(n)[k])), most = free.has(n) ? STEP : ASIDE; if (far > most) { n.d = unit(mix(was.get(n), n.d, most / far)); there &&= !free.has(n); } }
  if (there) for (const n of other) n.lies = n.want;
}

// Every grain has a way of its own: most drift about their group, the loose ones go round the whole brain.
function scatter() {
  const rnd = chance('dust');
  dust = Array.from({ length: nodes.length ? 1900 : 0 }, (_, i) => {
    const n = nodes[i % nodes.length], loose = i % 5 === 0;
    const p = loose ? scale(unit([rnd() - .5, rnd() - .5, rnd() - .5]), globe * (.77 + rnd() * .17)) : scale(jitter(n.d, .42, rnd), globe * (.57 + rnd() * .33));
    return { p, round: loose && scale(unit(cross(p, [rnd() - .5, rnd() - .5, rnd() - .5])), len(p)), v: loose ? .05 + rnd() * .12 : .3 + rnd() * .7, far: .05 + rnd() * .15, by: rnd() * TAU, c: loose ? LOOSE : n.color, s: .45 + rnd() * rnd() * 1.7, a: .15 + rnd() * .5 };
  });
}

// (names that differ by a letter begin with nearly the same number: the first few are thrown away)
const shaken = (text) => { const r = chance(text); for (let i = 0; i < 4; i++) r(); return r; };
// The page in hand turns to face you and its links gather round it as the arms of a nerve cell do: about where they were, some near and
// some far, never in a ring (26 Dec 2026: evenly round on straight spokes it looked like any mind map); everything else stays where it was.
export function place() {
  for (const n of nodes) n.to = n.home;
  const f0 = ui.focus; if (!f0 || !f0.home) return;
  const f = unit(f0.home), u = unit(cross([0, 1, 0], f)), v = cross(f, u), angle = (n) => Math.atan2(dot(n.home, v), dot(n.home, u));
  const near = [...f0.near].sort((a, b) => angle(a) - angle(b)), slot = TAU / near.length;
  near.forEach((n, i) => {
    const rnd = shaken(`${f0.id}>${n.id}`), a = i * slot + .3 + (rnd() - .5) * slot * .55, d = near.length > 5 && i % 2 ? .4 + rnd() * .16 : .66 + rnd() * .22, deep = .9 + rnd() * .26;
    n.to = f.map((x, k) => (x * Math.cos(d) + (u[k] * Math.cos(a) + v[k] * Math.sin(a)) * Math.sin(d)) * deep);
  });
  f0.to = scale(f, 1.02);
}

export function face(d) {
  const yaw = Math.atan2(d[0], -d[2]); cam.tyaw = cam.yaw + Math.atan2(Math.sin(yaw - cam.yaw), Math.cos(yaw - cam.yaw));
  cam.tpitch = Math.atan2(-d[1], Math.hypot(d[0], d[2])); cam.spin = false;
}
// Your head, as far as a screen knows of it: the brain is seen a little from where the pointer is, so that it stands in the room.
let leans = [0, 0], leant = [0, 0];
export function lean(x, y) { if (x === leans[0] && y === leans[1]) return; leans = [x, y]; wake(); }
export const level = () => { cam.spin = true; cam.tpitch = 0; };        // upright again, turning slowly
export const beam = (n) => beams.push({ to: n, at: performance.now() });

// ---------- light, made once ----------
const rgb = (hex) => { const n = parseInt(hex.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
function stamp(size, stops) {
  const c = document.createElement('canvas'), x = c.getContext('2d'), h = size / 2; c.width = c.height = size;
  const r = x.createRadialGradient(h, h, 0, h, h, h); stops.forEach(([at, color]) => r.addColorStop(at, color));
  x.fillStyle = r; x.fillRect(0, 0, size, size); return c;
}
const LOOSE = '#9fb4d8', MOOD = { idle: '#4fb4ff', muted: '#ff4351', down: '#8c95a5', listening: '#5ff0bb', thinking: '#9468ff', speaking: '#ffb060', asks: '#ff9c2a' }, SPOKEN = '#ffc27a', GREY = '#8c95a6', L = {};
for (const c of new Set([...Object.values(KINDS).map((k) => k.color), ...COLORS, ALONE, SPOKEN, LOOSE, GREY])) {
  const q = rgb(c);
  L[c] = {
    q, core: stamp(128, [[0, '#fff'], [.13, '#fff'], [.2, `rgba(${q},.95)`], [.3, `rgba(${q},.4)`], [.55, `rgba(${q},.1)`], [1, `rgba(${q},0)`]]),
    halo: stamp(256, [[0, `rgba(${q},.5)`], [.3, `rgba(${q},.16)`], [1, `rgba(${q},0)`]]),
    fog: stamp(512, [[0, `rgba(${q},.34)`], [.4, `rgba(${q},.13)`], [1, `rgba(${q},0)`]]),
  };
}
for (const c of Object.values(MOOD)) {
  const q = rgb(c);
  L[c] = { spark: stamp(64, [[0, '#fff'], [.18, `rgba(${q},1)`], [.45, `rgba(${q},.3)`], [1, `rgba(${q},0)`]]), fog: stamp(512, [[0, `rgba(${q},.55)`], [.25, `rgba(${q},.24)`], [1, `rgba(${q},0)`]]) };
}

// ---------- the voice: it draws in to listen, fires along its links to think; to speak only its heart moves,
// and among the pages small lights run on from one to the next, as in nerves ----------
// At rest its heart says how it is: a blue cloud, ready; a closed red shell, muted; colourless and adrift, something is down.
const S = { state: 'idle', amp: 0, pull: 0, loud: null, kick: 0, shut: 0, lost: 0, talk: 0, wakes: false, sleeps: false, back: 0, form: 0, tint: 0, core: 0, ready: false, veil: 0, jobs: 0, busy: 0, left: 1, sag: 0, tired: 0, power: 1, might: 1, near: 1, asks: false, ask: 0, bare: ui.bare ? 1 : 0 }, CALM = new Set(['idle', 'muted', 'down']), A1 = unit([.5, .8, -.3]), A2 = unit([-.7, .2, .6]);
let mood = rgb(MOOD.idle), fireAt = 0;
// loud: 0 to 1, or left to it. Told the same again (a clock elsewhere went on a minute), it rests on: awake it draws all the pictures the screen can show.
export function state(name, loud = null) { if (name === S.state && !loud && !S.loud && running) return; S.state = name; S.loud = loud; document.body.dataset.state = name; wake(); }
export function bare(yes) {              // the pages and all between them go, or come back; the heart stays
  if (yes !== ui.bare) {          // each page is so many grains of its colour, and they are his again
    const all = wind.plain(order.filter((n) => n.x != null).map((n) => { const s = Math.max(6, cam.r * .05) * ui.U; return [n.x * ui.U - s / 2, n.y * ui.U - s / 2, s, s, 3, n.q || rgb(L[n.color] ? n.color : ALONE)]; })), core = { ms: 1700, home: () => ({ x: cam.x * ui.U, y: cam.y * ui.U, r: cam.r * .2 * ui.U, ink: mood }) };
    if (all) wind.move(yes ? all : null, yes ? null : all, core);
  }
  ui.bare = yes; try { localStorage.setItem('brain-hidden', yes ? '1' : ''); } catch { /* until the next start, then */ }
  ui.bared?.(); wake();
}
export function use(n, ms = 6000) { n.use = Math.max(n.use || 0, performance.now() + ms); beam(n); wake(); }          // it is looked at now
export function turn(yaw, pitch = 0) { cam.tyaw += yaw; cam.tpitch = clamp(cam.tpitch + pitch, -1.2, 1.2); cam.spin = false; wake(); }
// the shortest way from one page to another along what links them, both included; [] when nothing does
export function way(a, b) {
  const from = new Map([[a, null]]), next = [a];
  for (const n of next) { if (n === b) break; for (const m of n.near) if (!from.has(m)) { from.set(m, n); next.push(m); } }
  const out = []; if (from.has(b)) for (let n = b; n; n = from.get(n)) out.unshift(n); return out;
}
export function run(steps) { steps.slice(1).forEach((b, i) => { const l = links.find((x) => (x.a === steps[i] && x.b === b) || (x.b === steps[i] && x.a === b)); if (l) fires.push({ l, at: performance.now() + 700 + i * 650, flip: l.a !== steps[i], ms: 650 }); }); wake(); }
export function pulse() { S.kick = 1; wake(); }              // it heard its name
// Which way things run is what they mean (27 Dec 2026, "take it to a next level"): what they said goes out from the heart into the pages (heard);
// an answer, or a piece of work that is done, comes home from the pages to the heart (answer); nothing came of it: the heart sinks for a moment (miss).
const some = (n) => Array.from({ length: n }, () => order[Math.floor(Math.random() * order.length)]).filter(Boolean);
export function heard() { S.kick = 1; if (!ui.bare) for (const l of links.filter((x) => x.a.from === x.b || x.b.from === x.a).sort((x, y) => rootward(x) - rootward(y)).slice(0, 36).filter((x, i) => i % 3 === 0)) fires.push({ l, at: performance.now() + Math.random() * 160, flip: l.a.from === l.b, ms: 420, on: 0, out: 3 }); wake(); }
export function answer(n = 16) { S.kick = Math.max(S.kick, .8); const now = performance.now(); if (!ui.bare) for (const x of some(n)) { const f = inward(x, now + Math.random() * 260); if (f) fires.push({ ...f, back: true }); } wake(); }
export function miss() { S.sag = 1; wake(); }
const rootward = (l) => Math.min(len(l.a.at), len(l.b.at));
// left: of the time he waits for their words, 1 to 0: his drawing in lets go as it runs out. tired: how near he is to falling idle by himself,
// 0 to 1: the outermost pages pale first. power: low, usual or full (the mode they chose): a small ember, or a fuller heart.
export function mind({ left = 1, tired = 0, mode = 'auto' }) {
  const power = { low: .62, max: 1.22 }[mode] || 1; if (left === S.left && tired === S.tired && power === S.power) return;
  wind.few(mode === 'low'); S.left = left; if (tired === S.tired && power === S.power) return; S.tired = tired; S.power = power; const rested = wakeAt; wake(); if (tired) wakeAt = Math.min(wakeAt, rested);
}
const rndHeart = chance('heart');
const heart = Array.from({ length: 3200 }, () => ({ d: unit([rndHeart() - .5, rndHeart() - .5, rndHeart() - .5]), r: .02 + rndHeart() ** 1.9 * .52, v: .3 + rndHeart() * .9, s: .45 + rndHeart() ** 3 * 1.5 }));
const ripple = (d, t) => Math.sin(5 * dot(d, A1) - t * 7) * .6 + Math.sin(8 * dot(d, A2) + t * 9.5) * .4;
const alive = (p) => (S.pull < .01 ? p : scale(p, 1 - S.pull * .13));
const own = (t) => ({ speaking: .3 + .7 * Math.abs(Math.sin(t * 7.1) * Math.sin(t * 2.3)), listening: .14 + .2 * Math.abs(Math.sin(t * 5)), thinking: .1 }[S.state] || 0);

// ---------- drawing ----------
const cv = $('brain'), g = cv.getContext('2d');
let rot = [1, 0, 1, 0], wakeAt = 0, running = false, last = 0, turning = 0, flow = 0;          // flow: the time of what drifts, which stands still while nothing is drawn
const D = 2;          // drawn with twice the dots each way, so that nothing looks pixelated
export const wake = () => { wakeAt = performance.now(); if (!running) { running = true; last = 0; flows(true); requestAnimationFrame(frame); } };
const flows = (yes) => document.body.classList.toggle('alive', yes);             // the dust of the room drifts with it (look.css)
// What of him is there, and nothing else. It is built from the inside out: called (wakes), the core gathers first, and then the pages grow
// round it, the deepest first, each out of the one it hangs on, as far as the load is (back, 0 to 1: desktop.js). The last of them come only
// when he can hear and answer: whole is ready, and not whole is not ready yet. Idle or his voice let go (sleeps) it goes the other way, the
// outermost crumble first and the core goes out last. It is one picture all the while, and it never stands still.
export function loaded(ready, sleeps, wakes, back = 0, quietly = false) {
  if (ready && !S.ready && !quietly && !(performance.now() - gone < SLEPT)) dawn(); else if (!ready && S.ready) gone = performance.now();
  S.back = back; if (ready === S.ready && sleeps === S.sleeps && wakes === S.wakes) return;
  if (ready && !S.ready) S.kick = 1; S.ready = ready; S.sleeps = sleeps; S.wakes = wakes; wake();
}
const HEART = .22, inner = () => .85 * clamp(S.back / HEART, 0, 1), outer = () => (S.core > .8 ? .8 * clamp((S.back - HEART) / (1 - HEART), 0, 1) : 0);          // (the first part of the load builds the core)
export const there = () => [S.form, S.tint, S.core];
// He is awake, all of him, and that is to be seen from across the room. For a breath
// the last pages take shape and the loose grains are drawn into the heart, down to a point; whole, it bursts, and they fly out through
// the globe. The pages and links never move for it: drawn in with the rest, every link
// was seen to shrink. Nothing is drawn round it. Only after a real rest, and not over a game or a film (quietly).
let dawnAt = 0, breathes = 1, gone = -1e9; const DAWN = 6.2, BREATH = 1.05, WHOLE = 1.8, SLEPT = 10 * 60e3, NIGHT = { on: false, draw: 0, burst: 0, blast: 0, swell: 0, front: -1, u: -1 }; let sky = NIGHT;
export function dawn() { dawnAt = performance.now(); breathes = Math.max(BREATH, (1 - S.tint) * WHOLE); cam.tyaw += .9; wake(); }
function dawning(now) {
  const b = dawnAt ? (now - dawnAt) / 1000 : -1; if (b < 0 || b - breathes > DAWN) { dawnAt = 0; return NIGHT; }
  const u = b - breathes; if (u < 0) { const v = clamp((u + BREATH) / BREATH, 0, 1); return { on: true, draw: v * v * (3 - 2 * v), burst: 0, blast: 0, swell: 0, front: -1, u }; }
  return { on: true, draw: Math.exp(-u * 7), burst: Math.exp(-u * 1.05), blast: (1 - Math.exp(-u * 4)) * Math.exp(-u * .55), swell: .95 * u * Math.exp(-1.45 * u), front: u * .95 * globe, u };
}
const crest = (r) => (sky.front < 0 ? 0 : Math.exp(-(((sky.front - r) / .24) ** 2)));          // is the front of light there now
const colour = () => (S.wakes ? (S.ready ? 1 : Math.max(Math.min(S.tint, .8), outer())) : S.sleeps ? 0 : 1 - .6 * S.tired);          // how much of their colour the pages are to have
const settled = () => S.form === 1 && S.tint === colour() && S.core === +S.ready;
const LATE = .22, come = (v, n) => { const u = clamp((v * (1 + LATE) - n.turn) / LATE, 0, 1); return u * u * (3 - 2 * u); };          // how far a page is there, or in colour
// What goes on beside the talk: sparks along the links of the brain, the more the more is being worked on, and a gold heart while something waits for their yes.
export function doing(jobs, asks) { if (jobs === S.jobs && asks === S.asks) return; if (jobs < S.jobs) answer(5); S.jobs = jobs; S.asks = asks; wake(); }
const resting = (now) => !S.wakes && (settled() || S.sleeps || S.tired) && now - wakeAt > REST && CALM.has(S.state) && !beams.length && fires.every((f) => f.calm) && !ui.drag;
export const drawing = () => running && !resting(performance.now()), standing = () => !running;
let area = [0, 0];
export function resize() { area = [0, 0]; }
// Small, it stands in its corner and its light goes GLOW far: only there is anything drawn (25 Dec 2026: the whole screen
// thirty times a second took a third of a processor core, all day, for a brain in the corner).
function fit() {
  const inCorner = ui.small && !ui.asked && cam.r < 130, to = inCorner ? [Math.min(ui.W, cam.tx + GLOW), Math.min(ui.H, cam.ty + GLOW)].map(Math.ceil) : [ui.W, ui.H];
  if (to[0] === area[0] && to[1] === area[1] || inCorner && Math.abs(cam.x - cam.tx) + Math.abs(cam.y - cam.ty) + Math.abs(cam.r - cam.tr) > .5) return;
  area = to; const [w, h] = to.map((v) => v * ui.U); cv.style.width = `${w}px`; cv.style.height = `${h}px`; cv.width = Math.round(w * D); cv.height = Math.round(h * D);
}
export function snap() { for (const k of ['x', 'y', 'r']) cam[k] = cam['t' + k]; }

// where the wind blows from: out of the whole brain, or out of one page of it
export const homeOf = (n) => (n?.x != null && !ui.bare ? { x: n.x * ui.U, y: n.y * ui.U, r: Math.max(16, cam.r * .16) * ui.U, ink: n.q || mood } : { x: cam.x * ui.U, y: cam.y * ui.U, r: cam.r * .6 * ui.U, ink: mood });
function drift(d) {
  const a = flow * d.v; if (d.round) { const c = Math.cos(a), s = Math.sin(a); return d.p.map((x, k) => x * c + d.round[k] * s); }
  return [d.p[0] + d.far * Math.sin(a + d.by), d.p[1] + d.far * Math.sin(a * .8 + d.by * 2), d.p[2] + d.far * Math.sin(a * 1.2 + d.by * 3)];
}
function project(p) {
  const [cy, sy, cp, sp] = rot, x = p[0] * cy + p[2] * sy, z0 = p[2] * cy - p[0] * sy, y = p[1] * cp - z0 * sp, z = z0 * cp + p[1] * sp, k = 3.4 / (3.4 + z);
  const r = cam.r * k * S.near; return [cam.x + x * r, cam.y + y * r, z, k];
}
let behind = null;          // where the brain was a moment ago: when it moves, its dust comes after it, some of it later
const front = (z) => clamp(.62 - z * .52, .1, 1);          // the far side is dimmer
const sprite = (img, x, y, size) => g.drawImage(img, x - size / 2, y - size / 2, size, size);

function frame(now) {
  const dt = Math.min(.12, last ? (now - last) / 1000 : .016), t = now / 1000; last = now;
  const F = { now, t, slow: 1 - Math.exp(-dt * 4.2), quick: 1 - Math.exp(-dt * 7), centre: ui.hover || ui.focus, tiny: cam.r < 130, q: clamp(cam.r / 380, .3, 1.5), hue: MOOD[S.asks && S.state === 'idle' ? 'asks' : S.state] };
  const moving = step(F, dt) + pages(F); fit();
  g.setTransform(D * ui.U, 0, 0, D * ui.U, 0, 0); g.clearRect(0, 0, ui.W, ui.H); g.globalCompositeOperation = 'lighter';
  room(F); core(F); strands(F); threads(F); thoughts(F); lights(F); lay(g, D * ui.U);
  g.globalCompositeOperation = 'source-over'; if (!F.tiny && (F.centre || ui.glow || ui.heart)) names(F);
  g.globalAlpha = 1;
  if (moving > .015 || tying || beams.length || fires.length || now - wakeAt < 3500) { const rest = resting(now); flows(!rest); if (rest) setTimeout(() => requestAnimationFrame(frame), (ui.small ? SMALL : CALMLY) - 8); else requestAnimationFrame(frame); } else { running = false; flows(false); }
}

function step(F, dt) {
  behind = behind ? behind.map((v, i) => v + (cam[i ? 'y' : 'x'] - v) * (1 - Math.exp(-dt * 1.7))) : [cam.x, cam.y];
  let moving = 0; const { slow } = F; flow += dt;
  const turn = cam.spin && !ui.drag && !ui.hover && !ui.asked ? 1 : 0;
  turning += (turn - turning) * (1 - Math.exp(-dt * 1.2)); cam.tyaw += turning * dt * .07; moving += turning;
  for (const k of ['x', 'y', 'r', 'yaw', 'pitch']) { const d = cam['t' + k] - cam[k]; cam[k] += d * slow; moving += Math.abs(d) / (k.length === 1 ? 300 : 1); }
  leant = leant.map((v, i) => { const d = leans[i] - v; moving += Math.abs(d); return v + d * slow; });
  { const yaw = cam.yaw + leant[0] * .11, pitch = cam.pitch - leant[1] * .07; rot = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch)]; }
  const goal = rgb(F.hue); mood = mix(mood, goal, 1 - Math.exp(-dt * 2.6)); moving += Math.abs(mood[0] - goal[0]) / 60;
  S.kick *= Math.exp(-dt * 3.2); S.amp += (Math.max(S.loud ?? own(F.t), S.kick, ui.heart ? .16 : 0) - S.amp) * Math.min(1, dt * 14); S.pull += ((S.state === 'listening' ? .25 + .75 * Math.min(1, S.left * 2) : 0) - S.pull) * slow; S.sag *= Math.exp(-dt * 2.2);
  // he comes nearer to listen and to speak, and leans back to think
  { const to = { listening: 1.05, speaking: 1.035, thinking: .975 }[S.state] || 1, d = to - S.near, e = S.power - S.might; S.near += d * (1 - Math.exp(-dt * 1.6)); S.might += e * (1 - Math.exp(-dt * 1.4)); moving += Math.abs(d) * 4 + Math.abs(e) + S.sag; }
  for (const [k, name] of [['shut', 'muted'], ['lost', 'down'], ['talk', 'speaking']]) { const d = (S.state === name ? 1 : 0) - S[k]; S[k] += d * (1 - Math.exp(-dt * 2)); moving += Math.abs(d); }
  S.form = Math.min(1, S.form + dt / 2.6);
  { const to = colour(); S.tint = S.tint > to ? Math.max(to, S.tint - dt / 12) : Math.min(to, S.tint + dt / (S.ready ? WHOLE : 5)); }
  if (!settled()) moving += 1;
  sky = dawning(F.now); if (sky.on) { moving += 1; wakeAt = F.now; if (sky.u >= 0 && !S.lit) { S.lit = true; S.kick = 1; } } else S.lit = false;
  if (S.ready) S.core = Math.min(1, S.core + dt / .9); else if (S.wakes) { if (S.core < inner()) S.core = Math.min(inner(), S.core + dt / 1.4); else if (S.core > .85) S.core = Math.max(.85, S.core - dt / 3); } else if (!S.sleeps || S.tint < .12) S.core = Math.max(0, S.core - dt / 3);
  for (const [k, to] of [['busy', Math.min(S.jobs, 6)], ['ask', +S.asks]]) { const d = to - S[k]; S[k] += d * slow; moving += Math.abs(d); }
  { const d = (ui.glow || ui.focus ? 1 : ui.hover ? .3 : 0) - S.veil; S.veil += d * (1 - Math.exp(-dt * 3)); moving += Math.abs(d); }
  { const d = +ui.bare - S.bare; S.bare += d * slow; moving += Math.abs(d); }
  moving += CALM.has(S.state) ? S.amp + S.pull : 1;
  const calm = CALM.has(S.state);         // (work beside the talk: few, and at the pace of rest; over a game the picture stands still all the same)
  fireAt += (S.state === 'thinking' ? 5 : S.state === 'speaking' ? 5 + 9 * S.amp : calm && !S.sleeps ? S.busy * 3 : 0) * dt;
  callAt += (S.wakes && !S.ready && S.core < .8 ? 34 : 0) * dt;
  for (; callAt > 1; callAt--) { const n = order[Math.floor(Math.random() * order.length)], f = inward(n, F.now); if (f && !ui.bare) fires.push(f); }
  for (; fireAt > 1; fireAt--) if (links.length && !ui.bare) fires.push({ l: links[Math.floor(Math.random() * links.length)], at: F.now, flip: Math.random() < .5, ...(S.state === 'thinking' ? { ms: 460, on: 5, wide: true } : { ms: calm ? 1100 : 700, on: 3, calm }) });
  return moving;
}

// Pointed at, a page and its links come forward and the rest steps back a little, all of it gliding: it stays the same picture (27 Dec
// 2026: links jumped to another curve and all else went dark at once, "like changing from one page to another"). Only opening one clears the room.
function wanted(n, centre) {
  if (ui.bare) return ui.glow?.has(n) || n === ui.focus ? 1 : 0;             // (what they look for or have open is there all the same)
  if (ui.glow) return ui.glow.has(n) ? 1 : .13;
  if (ui.asked) return .3;
  if (centre) return [centre, ui.focus].some((c) => c && (n === c || c.near.has(n))) ? 1 : ui.focus ? .24 : .28;
  return .8 - .42 * S.tint;          // at rest all of it is see-through, so that the core and what fires stand out (27 Dec 2026); in grey it is faint already
}
const breath = (tone) => 1 + (1 - tone) * .014 * Math.sin(flow * .7);          // asleep it breathes, and is as large as awake
const smooth = (v) => v * v * (3 - 2 * v);
// Everything here is made of grains. A page that loses its colour crumbles into them and they are blown off; it comes back out of
// them, gathered from all round. A link is there as far as the page at each end is, and is loose grains along its way until then.
// (by chance, and the same each time: with a rule in it they lie in curls and strings)
const CHANCE = (() => { const rnd = shaken('grains'); return Float32Array.from({ length: 1024 }, () => rnd()); })(), at = (i) => CHANCE[i & 1023];
// A page awake: a small ball of grains, denser to its middle, that turns; as the heart of it all is one.
function ball(n, al, r, q) {
  const k = n.seed ??= Math.floor(shaken(n.id)() * 1024), turn = flow * (.25 + .3 * at(k)), c = Math.cos(turn), w = Math.sin(turn), many = Math.round(clamp(r * 3.4, 10, 90)), a = Math.min(1, al * 1.3) * n.tone * n.tone;
  for (let i = 0; i < many; i++) {
    const o = heart[(k * 3 + i) % heart.length].d, d = at(k + i + 50) ** 1.4, R = r * 1.75 * d, z = o[2] * c - o[0] * w;
    grain(n.x + (o[0] * c + o[2] * w) * R, n.y + o[1] * R, (2.6 + 3 * at(k + i + 130)) * Math.max(q, .6) * (1.25 - .5 * d), n.q, a * (1 - .55 * d) * (.75 - .25 * z));
  }
}
function crumbs(n, al, r, q, tiny) {
  const v = n.tone, off = 1 - v, size = Math.max(q, .6), k = n.seed ??= Math.floor(shaken(n.id)() * 1024); if (v > .996) return;
  // (asleep it is a small heap of grey grains, stirring)
  for (let i = 0, many = tiny ? 3 : 12; i < many; i++) { const a = at(k + i) * 6.283 + flow * (.06 + .16 * at(k + i + 40)), out = r * (.2 + 1.9 * Math.sqrt(at(k + i + 80))) * (1 + .12 * Math.sin(flow * .8 + i)); grain(n.x + Math.cos(a) * out, n.y + Math.sin(a) * out, (3 + 2.6 * at(k + i + 120)) * size, L[GREY].q, Math.min(1, al * off * 1.3)); }
  if (v < .004) return;
  const seen = Math.min(1, 6 * v * off) * Math.min(1, n.alpha * 1.6) * front(n.z);
  for (let i = 0, many = tiny ? 5 : 64; i < many; i++) {
    const own = at(k + i + 200), go = clamp(off * 1.35 - at(k + i + 300) * .35, 0, 1), a = at(k + i + 400) * 6.283 + (n.up ? 1.3 : .5) * go, out = r * (.4 + 1.2 * own) + cam.r * (n.up ? .42 : .2) * (.1 + own ** 1.5) * go ** 1.3;          // (each goes, and comes, in its own time)
    let x = n.x + Math.cos(a) * out, y = n.y + Math.sin(a) * out; if (!n.up) { const w = go ** 1.6 * cam.r * .42 * (.25 + at(k + i + 500)); x += w * .9; y -= w * (.5 + .14 * Math.sin(own * 30 + flow * 1.4)); }
    grain(x, y, (2.8 + 4.4 * at(k + i + 600) ** 2) * size, L[n.color].q, seen * (.35 + .65 * at(k + i + 700)));
  }
}
const between = [0, 0, 0];          // (one ink for them all: a new one for each grain is what a picture spends its time on)
function loose(l, al, sa, sb, q, tiny) {
  const { a, b } = l, many = tiny ? 3 : Math.round(clamp(4500 / links.length, 6, 30) * (l.faint ? .4 : 1)), p = a.q, o = b.q, dim = Math.min(1, al * 2.2); l.seed ??= Math.floor(shaken(`${b.id}~${a.id}`)() * 1024);
  for (let i = 0; i < many; i++) {
    const own = at(l.seed + i), u = clamp((i + .5 + 1.6 * (at(l.seed + i + 90) - .5) + .35 * Math.sin(flow * .16 + own * 20)) / many, 0, 1), w = 1 - u, s = sa * w + sb * u, off = 1 - s, up = 4 * s * off;
    between[0] = p[0] * w + o[0] * u; between[1] = p[1] * w + o[1] * u; between[2] = p[2] * w + o[2] * u;
    const far = cam.r * ((.01 + .1 * own) * off + .004), way = at(l.seed + i + 180) * 6.283 + flow * (.1 + .16 * own);
    grain(w * w * a.x + 2 * w * u * l.mx + u * u * b.x + Math.cos(way) * far, w * w * a.y + 2 * w * u * l.my + u * u * b.y + Math.sin(way) * far, (2.4 + 3 * at(l.seed + i + 270) ** 2) * Math.max(q, .6), between, Math.min(1, al * .85 * s + dim * (.5 * off + .6 * up)) * (.4 + .6 * Math.sin(flow * .9 + own * 30) ** 2));
  }
}
function pages({ now, slow, quick, centre }) {
  let moving = 0;
  for (const n of order) {
    const want = wanted(n, centre), lit = ui.glow?.has(n) || n === centre || n.use > now ? 1 : 0;
    n.alpha += (want - n.alpha) * slow; n.lit += (lit - n.lit) * slow; n.spark = (n.spark || 0) * (1 - quick * .45); n.grow += (1 - n.grow) * slow;
    moving += n.at.reduce((s, v, k) => s + Math.abs(n.to[k] - v), 0) + Math.abs(want - n.alpha) * .3 + (1 - n.grow) * .2 + Math.abs(lit - n.lit) * .2 + (n.use > now ? 1 : 0);
    n.at = mix(n.at, n.to, slow); n.there = come(S.form, n); const tone = come(S.tint, n); if (sky.u >= 0) { const c = crest(len(n.at)) * tone; n.spark = Math.max(n.spark, c * .7); n.alpha = Math.max(n.alpha, Math.min(1, .45 + c + sky.burst * .7) * tone); moving += 1; }
    if (tone > n.tone && tone > .4 && n.tone <= .4 && !n.fired) { n.fired = n.spark = 1; if (n.from) { const l = links.find((x) => x.a === n && x.b === n.from || x.b === n && x.a === n.from); if (l) fires.push({ l, at: now, flip: l.a === n.from ? false : true, ms: 600, on: 0, calm: true }); } } else if (tone < .1) n.fired = 0;
    if (Math.abs(tone - n.tone) > 1e-5) n.up = tone > n.tone;
    n.tone = tone; n.q = mix(L[GREY].q, L[n.color].q, tone).map(Math.round); n.now = mix(n.from ? n.from.now : [0, 0, 0], scale(n.at, (.25 + .75 * n.grow) * breath(tone)), n.there); [n.x, n.y, n.z, n.k] = project(alive(n.now));
  }
  return moving;
}

// the room is lit from the heart, in the colour of what it is doing; each group has a glow of its own
function room({ tiny, q }) {
  const { W, H } = ui, m = mix(mood, rgb(MOOD.idle), S.talk).map(Math.round), R = Math.max(cam.r * 3.1, GLOW), wash = g.createRadialGradient(cam.x, cam.y, 0, cam.x, cam.y, R);
  wash.addColorStop(0, `rgba(${m},${.05 + .18 * S.core})`); wash.addColorStop(.32, `rgba(${m},${.03 + .055 * S.core})`); wash.addColorStop(1, `rgba(${m},0)`);
  g.globalAlpha = 1; g.fillStyle = wash; g.fillRect(0, 0, W, H);
  if (sky.u >= 0) {          // the whole room is lit by it for a moment
    const far = Math.max(W, H) * .8, w = mix(mood, [255, 255, 255], .55).map(Math.round), b = sky.burst ** 2, flash = g.createRadialGradient(cam.x, cam.y, 0, cam.x, cam.y, far);
    flash.addColorStop(0, `rgba(${w},${.3 * b})`); flash.addColorStop(.16, `rgba(${w},${.15 * b})`); flash.addColorStop(.5, `rgba(${m},${.08 * b})`); flash.addColorStop(1, `rgba(${m},0)`); g.fillStyle = flash; g.fillRect(0, 0, W, H);
  }
  for (const own of Object.values(middle)) {
    const [x, y, z, p] = project(scale(own.at, .65 * globe * breath(S.tint)));
    g.globalAlpha = .62 * front(z) * (1 - S.veil * .6) * (1 - S.bare) * (.08 + .92 * S.tint); sprite(L[own.color].fog, x, y, cam.r * 1.75 * p);
  }
  if (S.bare < .99) for (let i = 0; i < dust.length; i += tiny ? 3 : 1) {
    const d = dust[i]; let [x, y, z, p] = project(alive(scale(drift(d), (1 - .6 * sky.draw + sky.swell) * breath(S.tint)))); { const late = Math.abs(d.by * 7.3) % 1; x += (behind[0] - cam.x) * late; y += (behind[1] - cam.y) * late; } if (x < 0 || y < 0 || x > W || y > H) continue;
    grain(x, y, d.s * p * 5 * Math.max(.6, q), S.tint === 1 ? L[d.c].q : mix(L[GREY].q, L[d.c].q, S.tint), d.a * (1 + 1.6 * sky.burst + 2.5 * sky.draw * (sky.u < 0)) * (.35 + .65 * S.tint) * (.7 + .3 * Math.sin(flow * 1.3 + d.by * 5)) * front(z) * (tiny ? .5 : 1) * (1 - S.veil * .4) * (1 - S.bare));
  }
}

// Each thing he does moves in a way of its own, to be told apart from across the room or beside a game (27 Dec 2026: only the
// colour of a small cloud said it), and it is the heart's own grains and the brain's own links that move: nothing is drawn round
// them (rings and circling lights were tried the same day: too much). It draws in and trembles with their voice, swells with his
// own, gathers from far out as he comes back (loaded), and beats, gold, while something waits for a yes. To think it
// is the pages that fire, from one to the next (step), and what he works on beside the talk runs along the links too, slowly.
function core({ t, q, hue }) {
  // (while he comes back it gathers from far out, closer and brighter the more of it is there)
  const { shut, lost, might } = S, lit = Math.max(sky.on ? (sky.u < 0 ? .55 + .45 * sky.draw : 1) : 0, S.core * (1 - S.sag * .55)); if (lit < .005) return; const beat = S.ask * Math.max(0, Math.sin(t * 4.2)) ** 6 * .5, amp = S.amp + beat, gone = 1 - lit, far = gone * gone;
  for (const [c, a] of [[hue, lit]]) {
    if (sky.on) { const v = sky.u < 0 ? sky.draw * .5 : sky.burst, w = cam.r * (.35 + 2.6 * v); g.globalAlpha = Math.min(1, .25 + v) * .55; sprite(L[c].spark, cam.x, cam.y, w * .7); sprite(L[c].fog, cam.x, cam.y, w * 1.8); }
    g.globalAlpha = a * (.62 + amp * .38 + shut * .3) * (1 - lost * .6) * (1 - far * .6); sprite(L[c].fog, cam.x, cam.y, cam.r * (1.25 - S.talk * .65 + amp * .15 - S.pull * .3) * might);
    g.globalAlpha = a * (.28 + amp * .1) * (1 - Math.max(shut * .35, lost, far * .8)); sprite(L[c].spark, cam.x, cam.y, cam.r * (.5 + amp * .25 - S.pull * .12) * might);
  }
  for (let i = 0, n = heart.length * clamp(cam.r / 380, .12, 1) * Math.min(1, .82 * might); i < n; i++) {      // the smaller, the fewer: they would run together
    const o = heart[i], a = t * o.v * .35 + far * 2.4 * o.v, c = Math.cos(a), w = Math.sin(a), free = o.r * (1 + amp * (.5 + S.talk * .35) * (1 + ripple(o.d, t) * (.5 + S.pull * .9)) - S.pull * .45) * (1 - S.sag * .3) * might;
    const r = (free + (.36 + (o.v - .75) * .05 - free) * shut) * (1 + lost * (1.5 + .5 * Math.sin(t * .5 * o.v + o.s * 9))) + far * (.15 + o.v * .6);
    if (sky.on) {          // drawn to a point, and then flung through the whole globe, each with a trail
      const fling = sky.blast * (.2 + o.v ** 1.4 * 2.3) * globe, ink = mix(mood, [255, 255, 255], .5 * sky.burst), at = r * (1 - .86 * sky.draw);
      for (let k = 0; k < (sky.blast > .12 ? 4 : 1); k++) { const [x, y, z, p] = project(scale(o.d, at + fling * (1 - k * .055))); grain(x, y, o.s * p * (5 + 4 * sky.blast) * Math.max(.5, q) * (1 - k * .16), ink, (.22 + .5 * Math.max(sky.burst, sky.draw)) * (1 - k * .24) * front(z)); }
      continue;
    }
    const [x, y, z, p] = project([(o.d[0] * c + o.d[2] * w) * r, o.d[1] * r, (o.d[2] * c - o.d[0] * w) * r]);
    grain(x, y, o.s * p * 5 * Math.max(.5, q), mood, (.2 + .3 * (1 - o.r / .54) * (1 - shut) + shut * .5 + amp * .08) * lit * front(z));
  }
}

// Where a link is drawn towards: round the globe and never through its middle. Between opposite sides it goes over the top
// or under, which stays at the edge however the globe turns.
export function bow(a, b) {
  const mid = mix(a, b, .5), way = unit(b.map((v, k) => v - a[k])), up = Math.abs(way[1]) < .9 ? [0, 1, 0] : [1, 0, 0], over = unit(up.map((v, k) => v - way[k] * dot(up, way)));
  const open = Math.max(0, 1 - Math.hypot(...mid) / .7) * (dot(mid, over) < 0 ? -1 : 1), out = unit(mid.map((v, k) => v + over[k] * open)); return scale(out, (len(a) + len(b)) * 1.06 - dot(mid, out));
}
function strands({ now, slow, centre, tiny, q, hue }) {
  for (const l of links) {
    const { a, b } = l, on = centre && (a === centre || b === centre) || ui.glow?.has(a) && ui.glow.has(b), z = (a.z + b.z) / 2, open = ui.focus && (a === ui.focus || b === ui.focus);
    l.on = (l.on || 0) + (+!!on - (l.on || 0)) * slow; l.arm = (l.arm || 0) + (+!!open - (l.arm || 0)) * slow; if (l.on < .004) l.on = 0;
    const al = Math.min(a.alpha, b.alpha) * Math.min(a.grow * a.there, b.grow * b.there) * (.5 + .25 * (a.tone + b.tone)) * front(z) * (l.faint ? .3 + .7 * l.on : 1) * (sky.u < 0 ? 1 : 1 + .9 * sky.burst + 2.2 * crest((len(a.at) + len(b.at)) / 2)), thin = tiny ? 1 : l.faint ? 1 - l.on : 0, sa = Math.max(smooth(a.tone), l.on), sb = Math.max(smooth(b.tone), l.on), whole = Math.min(sa, sb);
    [l.mx, l.my] = project(bow(a.now, b.now));
    if (al < .03) continue;
    if (!tiny || whole < .995) loose(l, al, sa, sb, q, tiny);
    if (sa + sb < .02) continue;
    if (thin < .99) fibres(l, al * (1 - thin) * (.5 + .5 * l.on), q, sa, sb);          // (pointed at, it is a line; else it is mostly its grains)
    if (thin > .01) {
    // (small, one colour: a link is a dot wide there, and a gradient for each, ten times a second for as long as a page is up, filled the memory)
    let ink = tiny && `rgba(${mix(a.q, b.q, .5).map(Math.round)},${whole})`; if (!tiny) { ink = g.createLinearGradient(a.x, a.y, b.x, b.y); ink.addColorStop(0, `rgba(${a.q},${sa})`); ink.addColorStop(1, `rgba(${b.q},${sb})`); }
    g.strokeStyle = ink; g.beginPath(); g.moveTo(a.x, a.y); g.quadraticCurveTo(l.mx, l.my, b.x, b.y);
    if (l.on) { g.globalAlpha = .12 * al * thin * l.on; g.lineWidth = 7 * q; g.stroke(); }
    g.globalAlpha = (.4 + .35 * l.on) * al * thin; g.lineWidth = Math.max(.5, 1.1 * q) * (1 + .4 * l.on); g.stroke(); }
    if (thin < .99) for (const [from, v, s] of l.run) {          // what they have to do with each other is always on its way
      const u = (((from + flow * v) % 1) + 1) % 1, w = 1 - u; grain(w * w * a.x + 2 * w * u * l.mx + u * u * b.x, w * w * a.y + 2 * w * u * l.my + u * u * b.y, s * Math.max(q, .6), mix(a.q, b.q, u), Math.sin(Math.PI * u) * al * (1 - thin) * whole);
    }
  }
  // (a nerve's light goes on from the page it came to, along another of its links, a few times)
  fires = fires.flatMap((f) => { if (now < f.at + f.ms) return [f]; const at = f.flip ? f.l.a : f.l.b; if (f.wide) at.spark = 1; const ways = f.on ? links.filter((l) => l !== f.l && (l.a === at || l.b === at)) : [], l = ways[Math.floor(Math.random() * ways.length)];
    const next = (x) => ({ ...f, l: x, at: now, flip: x.b === at, on: f.on - 1 });          // (a thought spreads: on to two of its neighbours, as long as there are not too many)
    if (f.out) { const on = links.filter((l) => l !== f.l && (l.a === at && l.b.from === at || l.b === at && l.a.from === at)).slice(0, 2); at.spark = 1; return f.out > 1 ? on.map((x) => ({ ...f, l: x, at: now, flip: x.b === at, out: f.out - 1 })) : []; }
    if (f.home) { const on = inward(at, now); return on ? [{ ...on, back: f.back }] : []; }
    if (f.wide && l && fires.length < 60) { const other = ways.filter((x) => x !== l); return [l, other[Math.floor(Math.random() * other.length)]].filter(Boolean).map(next); }
    return l ? [next(l)] : []; });
  for (const { l, at, ms, flip, on, wide, home, out, back } of fires) {
    if (l.mx == null) continue; const u0 = (now - at) / ms;
    const ink = on == null || wide || home || out ? rgb(wide ? MOOD.thinking : out ? MOOD.listening : back ? MOOD.speaking : home ? MOOD.idle : hue) : L[(flip ? l.b : l.a).color].q, size = (on == null ? 22 : home || out ? 34 : wide ? 26 : 15) * Math.max(q, .4);
    swarm(ink, l.a, l, l.b, (i) => { const u = clamp(u0 - i * .2, 0, 1); return flip ? 1 - u : u; }, size, Math.sin(Math.PI * clamp(u0, 0, 1)) * front((l.a.z + l.b.z) / 2), ui.small ? 8 : 22);
  }
}
// A link: a few fine fibres that part on the way and meet again at the other end, bright at both, in a soft glow. An arm of the page in hand leaves in
// a curve of its own; the others keep their way round the globe.
const FIBRES = [[0, 9, .07], [0, 1.25, .8], [.05, .7, .42], [-.045, .7, .36], [.1, .55, .2]];
function fibres(l, al, q, sa, sb) {
  const c = l.a, n = l.b, dx = n.x - c.x, dy = n.y - c.y; l.bend ??= (shaken(`${c.id}~${n.id}`)() - .5) * .5;
  if (l.arm > .004) { const bend = l.bend + Math.sign(l.bend || 1) * .1; l.mx += ((c.x + n.x) / 2 - dy * bend - l.mx) * l.arm; l.my += ((c.y + n.y) / 2 + dx * bend - l.my) * l.arm; }
  const ink = g.createLinearGradient(c.x, c.y, n.x, n.y), put = (at, x, a) => ink.addColorStop(at, `rgba(${x.q},${a})`); put(0, c, .92 * sa); put(.3, c, .45 * sa * (.4 + .6 * Math.min(sa, sb))); put(.7, n, .45 * sb * (.4 + .6 * Math.min(sa, sb))); put(1, n, .92 * sb);
  g.strokeStyle = ink;
  for (const [off, w, a] of FIBRES) {
    const s = off * (1 + .25 * Math.sin(flow * .6 + l.bend * 20)); g.globalAlpha = Math.min(1, a * al * (1 + .25 * l.on)); g.lineWidth = w * Math.max(q, .6) * (1 + .35 * l.on); g.beginPath(); g.moveTo(c.x, c.y);
    g.bezierCurveTo(c.x + (l.mx - c.x) * .67 - dy * s, c.y + (l.my - c.y) * .67 + dx * s, n.x + (l.mx - n.x) * .67 - dy * s * .6, n.y + (l.my - n.y) * .67 + dx * s * .6, n.x, n.y); g.stroke();
  }
}
// What runs along a link is a swarm of grains, close together in front and thinning out behind. where: how far each is, from how late it is (0 to 1).
function swarm(ink, a, l, b, where, size, al, many) {
  for (let i = 0; i < many; i++) {
    const late = (i / many) ** 1.3, u = where(late), v = 1 - u, way = at(i * 7 + 3) * 6.283 + flow * 2, off = size * .3 * at(i * 5 + 11) * (.25 + late);
    grain(v * v * a.x + 2 * v * u * l.mx + u * u * b.x + Math.cos(way) * off, v * v * a.y + 2 * v * u * l.my + u * u * b.y + Math.sin(way) * off, size * (.5 - .3 * late), ink, al * (1 - late) * .8);
  }
}

// each window hangs on a thread from its light: bright where it leaves and where it arrives, faint between. It arrives at the light of
// its title, or, when the brain lies on the other side (.across, set in arrange), at the far end of its title line, which look.css lights on to there
// where a point of its title line is seen: a window is turned round the edge beside the brain, and its title stands 70 before it (windows.js, look.css)
function seen({ box: [x, y, w, h], turn, side, eye, el, back }, px, py) {
  if (['facing', 'flat', 'held'].some((c) => el.classList.contains(c))) { const o = side < 0 ? w : 0; return [x + o + (px - o) * back, y + h / 2 + (py - h / 2) * back]; }
  const a = turn, ox = side < 0 ? w : 0, dx = px - ox, s = eye / (eye + dx * Math.sin(a) - 70 * Math.cos(a));
  return [x + ox + (dx * Math.cos(a) + 70 * Math.sin(a)) * s, y + h / 2 + (py - h / 2) * s];
}
const ties = new Set(); let tying = false;          // those there are, and those still going out
function threads({ slow }) {
  tying = false; const none = ui.aside || !!ui.asked || ui.small && !ui.full, near = ui.near; for (const w of near) ties.add(w);          // (small, with several windows: they would only cross them)
  for (const w of ties) {
    const want = +(!none && near.includes(w) && (!ui.full || ui.full === w)); w.tie = (w.tie || 0) + (want - (w.tie || 0)) * slow; if (Math.abs(want - w.tie) > .01) tying = true; else if (!want) { ties.delete(w); w.tie = 0; continue; }
    const n = w.id === 'about' ? { x: cam.x, y: cam.y, color: KINDS.me.color } : w.node; if (!n || n.x == null || !w.box ) continue;
    const [light, , , fill] = w.bar.children, across = w.el.classList.contains('across'), [ex, ey] = seen(w, w.bar.offsetLeft + (across ? fill.offsetLeft - 15 : light.offsetLeft + 15), 27);
    const lit = g.createLinearGradient(n.x, n.y, ex, ey), ends = Math.min(.5, 80 / Math.hypot(ex - n.x, ey - n.y)); for (const [at, a] of [[0, .7], [ends, .18], [1 - ends, .18], [1, .7]]) lit.addColorStop(at, `rgba(${L[n.color].q},${a})`);
    g.globalAlpha = w.tie * .3; g.strokeStyle = lit; g.lineWidth = 1; g.beginPath(); g.moveTo(n.x, n.y); g.bezierCurveTo(n.x, (n.y + ey) / 2, across ? ex + 14 : (n.x + ex) / 2, ey, ex, ey); g.stroke();
    { const cx = across ? ex + 14 : (n.x + ex) / 2, cy = (n.y + ey) / 2, many = 150; for (let i = 0; i < many; i++) {          // it is a stream of grains on its way to the window
      const own = (i * .618034) % 1, u = (own + flow * (.035 + .04 * ((i * .7548) % 1))) % 1, v = 1 - u, off = Math.sin(i * 12.9 + flow * .8) * 5 * Math.sin(Math.PI * u); grain(v * v * v * n.x + 3 * v * v * u * n.x + 3 * v * u * u * cx + u * u * u * ex, v * v * v * n.y + 3 * v * v * u * cy + 3 * v * u * u * ey + u * u * u * ey + off, 3.2 + 2.4 * ((i * .4142) % 1), L[n.color].q, w.tie * (.35 + .5 * Math.abs(u * 2 - 1))); } }
  }
}

// a nerve's light on its way in, from a page to the one nearer the core, and on from there
let callAt = 0;
function inward(n, now) { const l = n.from && links.find((x) => x.a === n && x.b === n.from || x.b === n && x.a === n.from); return l ? { l, at: now, flip: l.b === n, ms: 340, on: 0, home: true } : null; }

// from the heart out to a page that is opened, or that has just changed
function thoughts({ now, q }) {
  beams = beams.filter((b) => now < b.at + 1000);
  for (const { to, at } of beams) {
    const u0 = (now - at) / 1000; if (u0 < 0 || to.x == null) continue;
    const l = { mx: (cam.x + to.x) / 2 + (to.y - cam.y) * .2, my: (cam.y + to.y) / 2 - (to.x - cam.x) * .2 };
    swarm(L[SPOKEN].q, cam, l, to, (late) => clamp(u0 * 1.2 - late * .22, 0, 1), 34 * Math.max(q, .45), Math.min(1, (1 - u0) * 5), 44);
  }
}

function lights({ tiny, q, quick }) {
  const { focus } = ui;
  for (const n of [...nodes].sort((a, b) => b.z - a.z)) {
    const al = n.alpha * n.grow * Math.min(1, n.there * 2) * front(n.z); if (al < .02) continue;
    const want = n.r * (n === focus ? 1.15 : focus?.near.has(n) ? 1.15 : 1); n.R = (n.R || n.r) + (want - (n.R || n.r)) * quick;
    const r = n.R * n.k * q * 1.12;
    if (n.tone > .01) { g.globalAlpha = al * n.tone * (tiny ? 1 : .8); sprite(tiny ? L[n.color].core : L[n.color].halo, n.x, n.y, r * 7.4); if (!tiny) ball(n, al, r, q); }
    if (tiny && n.tone < .99) { g.globalAlpha = al * (1 - n.tone) * .25; sprite(L[GREY].core, n.x, n.y, r * 7.4); }
    crumbs(n, al, r, q, tiny);
    if (n.spark > .02) { g.globalAlpha = al * n.spark * .75; sprite(L[n.color].halo, n.x, n.y, Math.min(r * 11, 90 * q) + 46 * q); }          // (it fired)
    if (n.lit > .02) { g.globalAlpha = n.lit * (n === focus ? .5 : .7); sprite(L[n.color].halo, n.x, n.y, r * 15); }
    if (n === focus && !tiny) for (let i = 0; i < 420; i++) {            // open, it is alive inside, as the heart of the brain is
      const o = heart[i], a = flow * o.v * .5, c = Math.cos(a), w = Math.sin(a), R = cam.r * .3 * n.lit * (.12 + o.r * 1.7), z = o.d[2] * c - o.d[0] * w;
      grain(n.x + (o.d[0] * c + o.d[2] * w) * R, n.y + o.d[1] * R, o.s * 5 * Math.max(.6, q) * (1 - z * .3), n.q, al * (.55 - z * .35) * (1 - o.r));
    }
    if (tiny || n.z > .3) continue;
    for (const [a0, out, s] of n.specks) { const a = a0 + flow * .3 / s; grain(n.x + Math.cos(a) * r * out, n.y + Math.sin(a) * r * out * .8, s * 5, n.q, al * .7 * (.4 + .6 * n.tone)); }
  }
}

// At rest it is only light, and pointed at too: a page and its links light up. Who stays on it is told its name, and then those
// of its links, from near to far: the farther off, the later, the smaller and the fainter.
// Open or searched for, a page is named with what it is linked to, each in its own colour.
const STAY = 600, RISE = 900, LAG = 700;
export const nearness = (n, c, reach) => clamp(1 - Math.hypot(n.x - c.x, n.y - c.y) / reach, 0, 1);
export const faded = (near) => ({ size: 13 + 6 * near, alpha: .16 + .5 * near, later: LAG * (1 - near) });
export const short = (name, most) => name.length <= most ? name : name.slice(0, most - 1).replace(/[\s,:;(–-]+\S*$/, '').replace(/\([^)]*$/, '').replace(/[\s,:;(–-]+$/, '') + '…';
// A name stands on the side of its light where the fewest links leave and nothing is written, and stays on it while the brain turns.
const SIDES = [[1, 0], [-1, 0], [0, 1], [0, -1]]; let sided = null, since = 0, sides = new Map(), nears = new Map();
export function side(n, others, taken, w, h, gap, must) {
  const at = ([a, b]) => [n.x + a * (gap + w), n.y + b * (gap + h)];
  const cost = (s) => { const [x, y] = at(s), hit = ([u, v, uw, uh]) => Math.abs(u - x) < uw + w && Math.abs(v - y) < uh + h;
    return taken.filter(hit).length * 9 + others.reduce((sum, o) => { const d = [o.x - n.x, o.y - n.y], l = Math.hypot(...d) || 1; return sum + Math.max(0, (d[0] * s[0] + d[1] * s[1]) / l) + (hit([o.x, o.y, 12, 12]) ? 3 : 0); }, 0); };
  if (!sides.has(n)) { const best = SIDES.reduce((a, b) => cost(b) < cost(a) ? b : a); sides.set(n, must || cost(best) < 9 ? best : null); }
  const s = sides.get(n); return s && at(s);
}
function names({ centre, now }) {
  const { W, glow, asked, shown } = ui, used = [], low = asked ? 800 : shown === 2 ? 680 : 20, high = shown === 2 ? W - 680 : shown === 1 ? W * .43 - 10 : W - 20;
  const pointed = centre && centre === ui.hover, told = new Set(centre?.near), on = centre || ui.heart; if (sided !== on) { sided = on; since = now; sides = new Map(); nears = new Map(pointed ? [...told].map((n) => [n, nearness(n, centre, cam.r * 1.5)]) : []); }
  const rise = (later) => clamp((now - since - STAY - later) / RISE, 0, 1), slowly = rise(0) * .85;
  const put = (text, x, y, size, weight, alpha, must, ink = '#f4f7ff') => {
    g.font = `${weight} ${size}px "Segoe UI Variable Display","Segoe UI",sans-serif`;
    const w = g.measureText(text).width / 2 + 7, h = size * .66; if (must) x = clamp(x, low + w, high - w);
    if (used.some((u) => Math.abs(u[0] - x) < u[2] + w && Math.abs(u[1] - y) < u[3] + h) && !must) return;
    used.push([x, y, w, h]); g.globalAlpha = alpha; g.shadowColor = 'rgba(4,5,9,.95)'; g.shadowBlur = 9; g.fillStyle = ink; g.fillText(text, x, y); g.shadowBlur = 0;
  };
  g.textAlign = 'center'; g.textBaseline = 'middle'; if (ui.heart) put(ui.heart, cam.x, cam.y + cam.r * .2 + 24, 22, 300, slowly, true); if (centre && centre.z < .4) used.push([centre.x, centre.y, pointed ? 14 : 30, pointed ? 14 : 30]);
  for (const n of [...nodes].sort((a, b) => (b === centre) - (a === centre) || (nears.get(b) || 0) - (nears.get(a) || 0) || b.lit - a.lit || b.near.size - a.near.size)) {
    const c = n === centre, close = told.has(n), chosen = glow?.has(n);
    if (n.grow < .7 || n.z > .5 || !(c || close || chosen)) continue;
    const far = nears.has(n) && faded(nears.get(n)), size = far ? far.size : c && pointed ? 22 : c ? 30 : chosen ? 19 : 20, off = (n.R || n.r) * n.k * 2.6 + size, below = c || !used.some((u) => Math.abs(u[0] - n.x) < u[2] + 60 && Math.abs(u[1] - n.y - off) < u[3] + size * .66);
    if (c && !pointed && shown) continue;                  // (its page says its name)
    const text = short(plain(n.name), c ? 64 : 30); let [x, y] = [n.x, n.y + (below ? off : -off)];
    if (close && centre && !pointed && shown) {            // the names of an open page's links stand outside, away from its arms
      g.font = `400 16px "Segoe UI Variable Text","Segoe UI",sans-serif`; const half = g.measureText(text).width / 2 + 7, out = n.x < centre.x ? -1 : 1, gap = (n.R || n.r) * n.k * 2 + 9, edge = n.x + out * (gap + 2 * half);
      const beside = Math.abs(n.x - centre.x) > Math.abs(n.y - centre.y) * .45 && edge > low && edge < high; [x, y] = beside ? [n.x + out * (gap + half), n.y] : [clamp(n.x, low + half, high - half), n.y + (n.y < centre.y ? -1 : 1) * (gap + 11)];
      put(text, x, y, 16, 400, n.alpha * .88, false, '#dbe3f3'); continue;
    }
    if (far || pointed && c) {
      g.font = `300 ${size}px "Segoe UI Variable Display","Segoe UI",sans-serif`;
      const to = side(n, [...n.near], used, g.measureText(text).width / 2 + 7, size * .66, (n.R || n.r) * n.k * 1.5 + 6, c); if (!to) continue; [x, y] = to;
    }
    put(text, x, y, size, c || far ? 300 : 400, far ? far.alpha * rise(far.later) : pointed && c ? slowly : n.alpha * .96, c || far, close && !far ? n.color : undefined);
  }
}

// ---------- what is under the hand ----------
// the heart is the page on the person: it stirs under the hand, and opens
export const onHeart = (x, y) => !ui.small && Math.hypot(x - cam.x, y - cam.y) < cam.r * .2;
export function under(x, y) {
  if (ui.small) return null; let best = null, d = 24;
  for (const n of nodes) { const q = Math.hypot(n.x - x, n.y - y); if (n.alpha > .1 && n.z < .35 && q < d) { d = q; best = n; } } return best;
}
wind.begin(() => homeOf());
