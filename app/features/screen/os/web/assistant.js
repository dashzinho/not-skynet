// The assistant on this screen: the brain listens, thinks and talks for it; what it says stands under it, what it shows is
// a window. Its app sends what it has for its screen (screen/display.js and others), so all it can do arrives here.
import { $, clamp, el, keep, say as line_, ui } from './base.js';
import * as light from './light.js';
import * as terms from './terms.js';
import * as wind from './wind.js';
import * as win from './windows.js';

const { tell } = terms, COLOR = '#ffc27a', api = () => window.pywebview?.api;
let desk = null, kit = null, downAt = 0;

// ---------- what he is doing: the brain, his words, his work ----------
const DOWN = { voice: 'My voice is down. The Windows voice stands in for me.', ears: 'I can’t hear you right now. You can write to me.', nomic: 'There is no microphone. You can write to me.', mind: 'I can’t answer right now. My AI is not answering, or not signed in.' };
let mutedNow = false, downNow, saidNow = '', youNow = null, workNow = '', fxNow = null, wasNow = '', fading = 0;
function state(d) {
  mutedNow = !!d.muted; const talking = !!d.speaking, listening = d.ear === 'listening', thinking = (d.thinking || d.ear === 'transcribing') && !talking, c = d.cap || {};
  const name = talking ? 'speaking' : listening ? 'listening' : thinking ? 'thinking' : d.down && d.down !== 'start' ? 'down' : d.muted ? 'muted' : 'idle';
  light.state(name, talking ? clamp((d.vlev || 0) * 1.6, 0, 1) : listening ? clamp((d.level || 0) * 3, 0, 1) : null);
  if (d.fx && (!fxNow || fxNow.k !== d.fx.k || d.fx.age < fxNow.age)) (d.fx.k === 'heard' ? light.heard : d.fx.k === 'miss' ? light.miss : light.pulse)(); fxNow = d.fx;
  if (name === 'speaking' && wasNow === 'thinking') light.answer(); wasNow = name; light.mind(d);
  light.loaded(d.ready ?? (!d.down || d.down === 'voice'), !!d.sleeps, !!d.wakes || d.down === 'start', d.back || 0, !!d.full); const down = d.down || d.nomic && 'nomic'; if (down !== downNow) { downNow = down; line_($('nohim'), DOWN[down] || ''); }
  asked(c.ask?.text ? c.ask.at : 0); light.doing((c.bg || []).filter((x) => x.state === 'working').length + (c.steps?.length ? 1 : 0), !!c.ask?.text);
  said(c.said); you(c.you); work(c);
}
function said(text) {
  const e = $('said'); text = String(text || '').trim();
  if (!text) { if (saidNow && !e.classList.contains('old')) { e.classList.add('old'); fading = setTimeout(() => { wind.go(e, { ms: 1500 }); e.classList.add('gone'); fading = setTimeout(() => { e.replaceChildren(); e.classList.remove('gone'); saidNow = ''; ui.words = false; light.wake(); }, 900); }, 6000); } return; }
  clearTimeout(fading); e.classList.remove('old', 'gone'); if (text === saidNow) return; const on = saidNow && text.startsWith(`${saidNow} `) && e.children.length ? saidNow.split(/\s+/).length : 0; saidNow = text; ui.words = true;          // (he goes on: what stands there stays)
  e.classList.toggle('long', text.length > 150);
  if (!on && e.children.length) wind.go(e, { ms: 1100 });
  if (!on) e.replaceChildren(); const later = (i) => Math.min(i * 55, 2400), words = text.split(/\s+/).slice(on).map((w, i) => { const s = el('span', {}, w); s.style.animationDelay = `${later(i)}ms`; return s; }); e.append(...words.flatMap((s) => [s, ' ']));
  const made = wind.blows() && wind.shape(...words); if (made) { wind.move(null, made, { ms: later(words.length) + 1000, read: true }); words.forEach((s, i) => s.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 380, delay: 300 + later(i), fill: 'backwards' })); }          // (each word is there as he comes to it)
}
function you(text) { text = String(text || '').trim(); if (text === youNow) return; youNow = text; line_($('you'), text ? `“${text}”` : ''); }
const ago = (mins) => (mins ? `${mins} min` : 'now'), part = (x) => (x.done + x.left ? `, ${x.done} of ${x.done + x.left} done` : '');
// The Yes and No of the card. A click on them here does nothing by itself: any program can make one. The window sees the
// press of a real mouse and asks what is under it (screen/press.py), once the card has stood there long enough to be read.
let askAt = 0, askSince = 0, unsure = 0, workWas = {};
const answers = (ask) => (!ask.at ? [el('p', {}, 'Say yes or no')] : [el('p', { className: 'yn' }, ...['yes', 'no'].map((a) => el('button', { tabIndex: -1, data: { answer: a }, onclick: () => doubt(ask.at) }, a === 'yes' ? 'Yes' : 'No'))), el('p', {}, unsure === ask.at ? 'I could not tell that press from a program’s. Say yes or no.' : 'Press, or say it')]);
const doubt = (at) => setTimeout(() => { if (askAt === at) { unsure = at; workNow = ''; work(workWas); } }, 2500);
window.answerAt = (x, y) => { const e = document.elementFromPoint(x / devicePixelRatio, y / devicePixelRatio)?.closest?.('#doing [data-answer]'); return e && askAt && performance.now() - askSince > 700 ? { at: askAt, yes: e.dataset.answer === 'yes' } : null; };
// where the Yes is, for the window to know that nothing covers it (stage.pyw, look)
window.answerSpot = () => { const r = askAt && document.querySelector('#doing [data-answer=yes]')?.getBoundingClientRect(); return r && r.width ? [(r.left + r.width / 2) * devicePixelRatio, (r.top + r.height / 2) * devicePixelRatio] : null; };
function asked(at) { at = at || 0; if (at === askAt) return; askAt = at; askSince = performance.now(); api()?.asking?.(!!at); }
function work({ steps, bg, ask, ready }) {          // (at rest only what needs their yes stands there, and for a moment what has just become ready)
  const key = JSON.stringify([steps, bg, ask, ready]); if (key === workNow) return; workNow = key; workWas = { steps, bg, ask, ready };
  const card = (kind, head, time, ...rest) => el('div', { className: `job ${kind}`, data: { key: `${kind.split(' ')[0] === 'done' || kind.includes('behind') ? 'behind' : kind.split(' ')[0]} ${head}` } }, el('b', {}, el('i'), el('span', {}, head), ...(time ? [el('time', {}, time)] : [])), ...rest), line = (t, on) => el('p', { className: on ? 'now' : '' }, t);
  keep($('doing'), [
    ...(ask?.text ? [card('ask', 'Needs your yes', ago(ask.mins), line(ask.text, true), ...(ask.more ? [line(ask.more)] : []), ...answers(ask))] : []),
    ...(ready || []).map((x) => card(`ready${!x.parked && !x.part && x.mins < 1 ? ' new' : ''}`, x.name, ago(x.mins), line(x.parked ? `Put aside${part(x)}: say “back to” and its name` : x.part ? `Part heard${part(x)}: say “back to” and its name` : 'Ready when you are: say its name'))),
    ...(steps?.length ? [card('working', 'On it', '', ...steps.map((s) => line(s.t, s.now)))] : []),
    ...(bg || []).map((x) => card(`${x.state === 'done' ? 'done' : x.state === 'working' ? 'working' : 'quiet'} behind`, x.what, ago(x.mins), ...(x.step || x.state !== 'working' ? [line(x.step || { done: 'Done', quiet: 'Quiet for a while' }[x.state] || 'Stopped')] : [])))]);
}

// ---------- what is worth a glance, on the right ----------
let homeNow = '', homeAt = 0;
// By itself only what waits for them (no loose end of a talk), and what is about to be: for a moment, and the same thing again after a few hours.
const AGAIN = 3 * 3600e3, showed = new Map(), fresh = new Set();
function propose(title, list) {
  const now = Date.now(), news = list.filter((x) => !(now - showed.get(x.text) < AGAIN)); if (!news.length || ui.shown || ui.asked) return;
  for (const x of news) showed.set(x.text, now); fresh.add(title); win.hint('home', () => fresh.clear());
}
function home(h) {
  propose('Needs you', (h.needs || []).filter((n) => !n.loose)); propose('Coming up', [...(h.ahead || []), ...(h.reminders || [])].filter((r) => r.soon));
  const key = JSON.stringify([h, ...fresh]); if (key === homeNow) return; homeNow = key; const out = [], up = (x) => (/^-\$?\d/.test(x) ? 'down' : /^\+\$?\d/.test(x) ? 'up' : '');
  const add = (title, ...rows) => out.push(el('section', { className: fresh.has(title) ? 'fresh' : '', data: { key: title } }, el('h2', {}, title), ...rows)), row = (a, b = '', c = '') => el('p', {}, el('b', {}, a), ...(b ? [' ', el('span', {}, b)] : []), ...(c ? [' ', el('em', { className: up(c) }, c)] : []));
  if (h.muted) add('Muted', row('I answer here, in writing.'));
  if (h.needs?.length) add('Needs you', ...h.needs.map((n) => { const p = row(n.text, n.tag); if (n.loose) p.className = 'loose'; return p; }));
  if (h.doing?.length) add('Working on', ...h.doing.map((d) => row(d.text, d.note)));
  if (h.ahead?.length || h.reminders?.length) add('Coming up', ...[...(h.ahead || []), ...(h.reminders || [])].map((r) => row(r.when, r.text)));
  if (h.playing) add('Playing', row(h.playing.song, h.playing.artist));
  if (h.watching?.items?.length || h.watching?.checks) add('Keeping an eye on', ...(h.watching.items || []).map((w) => row(w.text, w.note)), ...(h.watching.checks ? [row(`${h.watching.checks} checks`, 'running by themselves')] : []));
  for (const c of h.cards || []) {
    if (c.cols?.length > 1 && c.rows.every((r) => r.length < 2)) continue;         // a table that only says there is nothing in it
    const n = Math.max(c.cols?.length || 0, ...c.rows.map((r) => r.length)), cells = (r, tag) => Array.from({ length: n }, (_, i) => el(tag, { className: i ? up(r[i] || '') : '' }, r[i] || '')), t = el('div', { className: 'tbl' }, ...(c.cols ? cells(c.cols, 'small') : []), ...c.rows.flatMap((r) => cells(r, 'span')));
    t.style.gridTemplateColumns = `repeat(${n},auto)`; add(c.title, t);
  }
  // the weather and the markets are a line each, across from the clock
  $('air').replaceChildren(...(h.weather ? [row(`${h.weather.now} ${h.weather.sky}`.trim(), [h.weather.where, h.weather.today].filter(Boolean).join(', '))] : []), ...(h.markets?.length ? [el('p', {}, ...h.markets.flatMap((m) => [el('span', {}, m.name), ' ', el('em', { className: up(m.change || ''), title: m.value }, m.change || m.value)]))] : []));
  keep($('home'), out); room();
}
// What does not fit is left out whole, the least pressing first; the days are only there when there is nothing else.
function room() {
  const box = $('home'), all = [...box.children].filter((s) => !s.leaving); for (const s of all) s.hidden = false;
  while (box.offsetHeight > ui.H - 260) { const last = all.findLast((s) => !s.hidden); if (!last) break; last.hidden = true; }
  $('days').hidden = all.length > 0;
}
function askHome() {
  const soon = /"(?:needs|doing)":\[\{/.test(homeNow) ? 10000 : 60000;
  if (kit && !ui.shown && Date.now() - homeAt >= soon) { homeAt = Date.now(); tell({ t: 'home' }); }
}

// ---------- what he shows: one window, with a page, an overview, or an overview and a topic beside it ----------
const PANES = {}, NAMES = ['full', 'over', 'detail']; let shown = null;
const INERT = '<!--assistant-inert-->', inert = (h) => String(h || '').includes(INERT);
const post = (name, m) => PANES[name].frame?.contentWindow?.postMessage(m, '*');
for (const n of NAMES) PANES[n] = { open: false, html: '', frame: null };

// Where the lines, lights and pictures of a page are, told by the page itself: it can be read by nobody else (wind.js makes it of grains).
const SHAPE = `addEventListener('message', (m) => { if (m.source !== parent || m.data?.t !== 'shape') return; const tell = (left) => { const out = [], put = (x, y, w, h, ink, word, font) => { if (w > .5 && h > .5 && y + h > 0 && y < innerHeight && x + w > 0 && x < innerWidth && out.length < 2500) out.push([x, y, w, h, ink, word, font]); };
  const walk = document.createTreeWalker(document.body, 5), r = document.createRange();
  for (let n = walk.nextNode(); n && out.length < 2500; n = walk.nextNode()) {
    if (n.nodeType === 3) { if (!n.data.trim() || !n.parentElement.checkVisibility?.()) continue; const ink = getComputedStyle(n.parentElement); for (const w of n.data.matchAll(/\\S+/g)) { r.setStart(n, w.index); r.setEnd(n, w.index + w[0].length); const b = r.getBoundingClientRect(); put(b.x, b.y, b.width, b.height, n.parentElement.ownerSVGElement ? ink.fill : ink.color, w[0].slice(0, 60), ink.fontStyle + ' ' + ink.fontWeight + ' ' + ink.fontSize + ' ' + ink.fontFamily); } continue; }
    const b = n.getBoundingClientRect(); if (n.tagName === 'IMG') put(b.x, b.y, b.width, b.height, 'rgb(190,205,240)');
    else if (n.tagName === 'CANVAS' && b.width) { try { const c = document.createElement('canvas'), w = c.width = 90, h = c.height = Math.max(1, Math.round(90 * b.height / b.width)), g = c.getContext('2d'); g.drawImage(n, 0, 0, w, h); const d = g.getImageData(0, 0, w, h).data; for (let i = 0; i < w * h; i++) if (d[i * 4 + 3] > 40) put(b.x + i % w * b.width / w, b.y + Math.floor(i / w) * b.height / h, b.width / w, b.height / h, 'rgb(' + d.slice(i * 4, i * 4 + 3) + ')'); } catch {} }
    else if (n.tagName === 'rect' && getComputedStyle(n).fill !== 'none') put(b.x, b.y, b.width, b.height, getComputedStyle(n).fill);
    else if (n.getTotalLength && n.checkVisibility?.()) { try { const s = getComputedStyle(n), ink = s.stroke !== 'none' ? s.stroke : s.fill, m = n.getScreenCTM(), all = n.getTotalLength(), many = Math.min(120, Math.ceil(all / 5)); if (ink !== 'none' && !ink.startsWith('url')) for (let i = 0; i < many; i++) { const p = n.getPointAtLength(all * i / many).matrixTransform(m); put(p.x - 1.5, p.y - 1.5, 3, 3, ink); } } catch {} }
  } if (!out.length && left) return setTimeout(tell, 60, left - 1); parent.postMessage({ t: 'shape', lines: out }, '*'); }; setTimeout(tell, 40, 10); });`;          // (its charts are drawn a moment after its words)
// A page a worker wrote is shown and never run: only the kit's own script runs in it, by a number made for this painting.
function whole(html, narrow, still) {
  const n = inert(html) ? [...crypto.getRandomValues(new Uint8Array(12))].map((b) => b.toString(16).padStart(2, '0')).join('') : '';
  const rule = n && `<base target="_blank"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'nonce-${n}'; style-src 'unsafe-inline'; img-src data: https:; base-uri 'none'; form-action 'none'">`;
  return `<!doctype html><html><head><meta charset="utf-8">${rule}<style>${kit.css}\n${kit.scss}\nhtml{background:transparent;color-scheme:dark}html:not(.k-overflows),html:not(.k-overflows) body{overflow:hidden!important}html.k-overflows{overflow-y:auto!important;overflow-x:hidden!important;scrollbar-width:thin;scrollbar-color:rgba(255,255,255,.25) transparent}</style></head><body class="k-stage k-build${narrow ? ' k-narrow' : ''}${still ? ' k-still' : ''}">${html}<script${n ? ` nonce="${n}"` : ''}>${kit.js.replace(/<\/script/gi, '<\\/script')}\n${SHAPE}</` + 'script></body></html>';
}
function paint(name) {
  const p = PANES[name], f = p.frame, turn = ++p.turn, was = p.ready; clearTimeout(p.gone); clearTimeout(p.late); p.ready = false; if (was) wind.go(p.box, { ms: 1100 }); p.box.classList.add('turning'); p.late = setTimeout(() => p.box.classList.remove('turning'), 2500);          // (the last one sinks back before the new one comes)
  if (was && f.animate) setTimeout(() => { if (p.turn === turn && p.frame === f) f.src = `/frame?${turn}`; }, 240); else f.src = `/frame?${turn}`; for (const ms of [700, 1600, 3000]) setTimeout(() => post(name, { t: 'measure' }), ms);        // charts draw a moment later
}
function painted(name, kept) { const p = PANES[name]; clearTimeout(p.late); p.box?.classList.remove('turning'); if (p.open) tell({ t: 'stagepainted', pane: name, id: String(p.id || '').slice(0, 120), v: p.v, ms: kept ? 0 : Math.max(0, Math.round(performance.now() - p.got)), kept: !!kept }); }
const titled = (html) => new DOMParser().parseFromString(html, 'text/html').querySelector('h1,h2,title')?.textContent.trim().slice(0, 70) || '';

function openWindow() {
  const w = shown = win.open(terms.called, COLOR), panes = el('div', { className: 'panes' }); w.his = true; w.el.classList.add('his'); w.in.replaceWith(panes); w.in = panes;
  for (const n of NAMES) { const f = el('iframe', { title: n === 'over' ? 'Overview' : n === 'detail' ? 'Topic' : 'Page' }); f.setAttribute('sandbox', 'allow-scripts'); const box = el('div', { className: 'pane' }, f); box.dataset.p = n; panes.append(box); Object.assign(PANES[n], { frame: f, box, turn: 0, filled: -1 }); }
  w.fit = () => { clearTimeout(w.sizing); w.sizing = setTimeout(() => { for (const n of NAMES) if (PANES[n].open) { post(n, { t: 'measure' }); if (wind.blows()) post(n, { t: 'shape' }); } }, 900); };         // once it has arrived at its place
  w.onclose = () => { clearTimeout(w.sizing); shown = null; ui.wide = false; const was = NAMES.some((n) => PANES[n].open); for (const n of NAMES) Object.assign(PANES[n], { open: false, html: '', ready: false, frame: null }); if (was) tell({ t: 'stageclose' }); };
}
function layout() {
  const { full, over, detail } = PANES, open = NAMES.filter((n) => PANES[n].open);
  if (!open.length) { if (shown) win.shut(shown); return; }
  ui.wide = open.some((n) => /data-stage\s*=\s*["']wide/i.test(PANES[n].html)); shown.in.dataset.mode = full.open ? 'full' : over.open && detail.open ? 'split' : over.open ? 'over' : 'detail';
  shown.name = titled((full.open ? full : detail.open ? detail : over).html) || terms.called; win.dress(shown, shown.name, COLOR);
  const narrow = shown.in.dataset.mode === 'split'; if (over.open && over.narrow !== narrow) { over.narrow = narrow; if (over.ready) post('over', { t: 'bodyclass', name: 'k-narrow', on: narrow }); }
}
// something new while the last is at the back: that one stays there as it is, and the new one has a window of its own
function letGo() {
  const w = shown, frames = NAMES.filter((n) => PANES[n].open).map((n) => PANES[n].frame); clearTimeout(w.sizing); w.kept = true; shown = null;
  w.onclose = () => clearTimeout(w.sizing); w.fit = () => { clearTimeout(w.sizing); w.sizing = setTimeout(() => { for (const f of frames) f.contentWindow?.postMessage({ t: 'measure' }, '*'); }, 900); };
  for (const n of NAMES) Object.assign(PANES[n], { open: false, html: '', id: '', ready: false, frame: null });
}
function page(m) {
  if (m.open && shown?.far && !m.resend && !NAMES.some((n) => PANES[n].open && PANES[n].id === m.id)) letGo();
  const p = PANES[m.pane]; if (!p) return; const same = p.open && m.open && p.id === m.id, as = same && !m.again && p.html === m.html, sealed = inert(m.html) || inert(p.html);
  const inPlace = same && !m.again && !as && p.ready && !sealed, still = same && !m.again && !as && p.ready && sealed, fresh = m.open && !shown;
  if (fresh) openWindow();
  if (p.open && !m.open) { const f = p.frame; p.gone = setTimeout(() => { if (!p.open) f.src = 'about:blank'; }, 900); }          // let go once it has faded, with its charts and timers
  Object.assign(p, { open: !!m.open, id: m.id, html: m.html || '', v: +m.v || 0, still, spot: same ? p.spot : '' }); if (m.open && !as) p.got = performance.now();
  layout(); if (!m.open) { if (shown) win.arrange(); return; }
  if (inPlace) post(m.pane, { t: 'update', html: p.html }); else if (!as) paint(m.pane); else if (p.ready) painted(m.pane, true);
  if (m.refresh) return; if (!fresh && !m.resend) { ui.aside = false; if (!m.again) shown.far = 0; if (ui.full && ui.full !== shown) ui.full = null; } if (!m.resend) desk.ask(''); win.arrange(); if (!m.resend && !m.again) api()?.front?.();       // he is showing something new
}
addEventListener('message', (e) => {
  const name = NAMES.find((n) => PANES[n].frame && PANES[n].frame.contentWindow === e.source), m = e.data; if (!name || !m || typeof m !== 'object') return; const p = PANES[name];
  // the empty frame is there and asks for its page: only the last one asked for is filled
  if (m.t === 'frame' && m.n === String(p.turn)) { p.filled = p.turn; post(name, { t: 'page', n: m.n, html: whole(p.html, name === 'over' && p.narrow, p.still || wind.blows()) }); }
  if (m.t === 'ready' && p.filled === p.turn) { p.ready = true; if (wind.blows()) { p.coming = true; wind.settle(p.box, 2400, .5); for (const ms of [240, 2500]) setTimeout(() => { if (p.ready) post(name, { t: 'shape' }); }, ms); } /* (once it has been made to fit) */ painted(name); if (name === 'over') post(name, { t: 'bodyclass', name: 'k-narrow', on: !!p.narrow }); if (p.spot) post(name, { t: 'spot', text: p.spot }); }
  if (m.t === 'shape' && Array.isArray(m.lines)) { p.frame.lines = m.lines.filter((l) => Array.isArray(l) && l.slice(0, 4).every(Number.isFinite)).slice(0, 2500).map(([x, y, w, h, ink, word, font]) => [x, y, w, h, String(ink), word && String(word), String(font)]); p.frame.wide = p.frame.clientWidth; if (p.coming) { p.coming = false; for (const a of [p.box.blown]) a?.cancel(); wind.come(p.box, { ms: 1300 }); } }
  if (m.t === 'over') win.over(shown, !!m.on);
  if (m.t === 'updated' && p.ready) painted(name);
  if (m.t === 'updatefailed' && p.open) { tell({ t: 'stageerror', kind: 'updatefailed', pane: name }); p.still = false; paint(name); }
  if (m.t === 'height' && m.h > 0) post(name, { t: 'fit', h: Math.floor(p.frame.clientHeight), up: name === 'detail' ? 1.5 : 1.7 });
  if (m.t === 'misfit' && !ui.docked && (ui.full === shown || ui.near.length === 1)) tell({ t: 'stagemisfit', pane: name, id: p.id || '', tall: +m.tall || 0, wide: +m.wide || 0, zoom: +m.zoom || 0 });
  if (m.t === 'open' && m.key) tell({ t: 'explore', key: String(m.key).slice(0, 40) });
  if (m.t === 'clicked' && m.text) tell({ t: 'stageclick', pane: name, text: String(m.text).slice(0, 200), kind: String(m.kind || ''), id: String(m.id || '') });
  if (m.t === 'ask' && m.text && !inert(p.html)) tell({ t: 'stageask', pane: name, text: String(m.text).slice(0, 300) });       // (a worker's page asks nothing in his name)
});
const inHand = () => (PANES.detail.open ? 'detail' : PANES.full.open ? 'full' : 'over');
function spot(text) { const n = inHand(); PANES[n].spot = text; if (PANES[n].ready) post(n, { t: 'spot', text }); }

// ---------- said to the screen itself ----------
const flat = (s) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ''), programs = () => ui.wins.filter((w) => w.term && !w.over);
const front = () => (ui.wins.includes(ui.hand) && !ui.hand.over ? ui.hand : programs().at(-1));
const folder = (name) => { const s = flat(name), of = (f) => [flat(f.name), flat(light.byId.get(f.page)?.name || '')]; return terms.folders.find((f) => of(f).includes(s)) || (s.length > 2 ? terms.folders.find((f) => of(f).some((x) => x && (x.includes(s) || x.length > 3 && s.includes(x)))) : null); };
let refused = [], refusedAt = 0; const NAMED = { claude: 'Claude', codex: 'Codex', opencode: 'OpenCode', powershell: 'PowerShell', bash: 'Bash', cmd: 'Command prompt' };
// its own hand in the brain: it turns to a page, a group or a way between two, and lights them; nothing opens
let dark = 0;
async function light_({ name = '', to, off }) {
  clearTimeout(dark); if (off) { Object.assign(ui, { glow: null, focus: null, zoom: 1 }); light.level(); win.arrange(); return {}; }
  const named = async (q) => { const g = !to && desk.group(q); if (g) return g;            // (a way starts at one page, never at a whole group)
    const p = await desk.best(q), n = p && light.byId.get(p.id); return n ? { name: p.title, nodes: [n] } : null; };
  const asked = to ? [name, to] : name.split('|').map((x) => x.trim()).filter(Boolean).slice(0, 12), found = await Promise.all(asked.map(named)), lost = asked.filter((_, i) => !found[i]);
  if (!asked.length || lost.length) return { ok: false, miss: true, say: `I can't find ${lost[0] || 'that'} in the brain.` };
  desk.ask(''); if (!ui.docked) win.aside(); api()?.front?.(); let say, nodes = [...new Set(found.flatMap((f) => f.nodes))];
  if (to) {
    nodes = light.way(found[0].nodes[0], found[1].nodes[0]); if (!nodes.length) return { ok: false, say: `Nothing ties ${found[0].name} to ${found[1].name} yet.` };
    const between = nodes.slice(1, -1).map((n) => n.name); say = between.length ? `${nodes[0].name} leads to ${nodes.at(-1).name} by way of ${between.join(', then ')}.` : `${nodes[0].name} and ${nodes.at(-1).name} are tied directly.`;
  } else say = nodes.length > 1 ? `There: ${found.length > 1 ? found.map((f) => f.name).join(', ') : `${found[0].name}, ${nodes.length} pages`}.` : `There it is: ${nodes[0].name}${nodes[0].near.size ? `, tied to ${nodes[0].near.size} other${nodes[0].near.size > 1 ? 's' : ''}` : ''}.`;
  const one = nodes.length === 1; Object.assign(ui, { focus: one ? nodes[0] : null, glow: one ? null : new Set(nodes), hover: null, zoom: one ? 1.45 : 1.15 });
  light.face(one ? nodes[0].home : nodes.reduce((s, n) => s.map((v, k) => v + n.home[k]), [0, 0, 0])); win.arrange(); for (const n of one ? nodes : []) light.use(n); if (to) light.run(nodes); light.wake();
  const { focus, glow } = ui; dark = setTimeout(() => { if (ui.focus === focus && ui.glow === glow && !ui.wins.some((w) => w.node && w.node === focus)) light_({ off: true }); }, 60000);        // (unless they went on from there)
  return { say };
}
// a window by what it is called: its name first, else what begins like it, else what has it in it
const called = (w) => [w.name, w.title].map((x) => flat(x || '')), lost = (name) => ({ ok: false, miss: true, say: `Nothing called ${name || 'that'} is open.` });
function window_(name) { const s = flat(name); if (!s) return null; for (const fits of [(x) => x === s, (x) => s.length > 2 && x.startsWith(s), (x) => s.length > 2 && x.includes(s)]) { const w = ui.wins.findLast((x) => !x.over && called(x).some((c) => c && fits(c))); if (w) return w; } return null; }
// all that is on it, as he is told it with every request: he never has to guess what they are looking at
function view() {
  const name = (w) => w.name || w.title || 'a window', open = ui.wins.filter((x) => !x.over), away = ui.aside || !!ui.full;
  return { front: open.filter((w) => !w.far && !(away && w !== (ui.aside ? null : ui.full))).map(name), away: open.filter((w) => !w.far && away && w !== (ui.aside ? null : ui.full)).map(name), back: open.filter((w) => w.far).map(name),
    full: !ui.aside && ui.full ? name(ui.full) : '', lit: ui.asked ? '' : ui.glow ? `${ui.glow.size} pages` : ui.focus?.name || '', bare: ui.bare, around: ui.glance, typing: !!ui.asked };
}
const TURN = { left: [.9, 0], right: [-.9, 0], up: [0, .5], down: [0, -.5], around: [Math.PI, 0] };
const DO = {
  light: light_,
  turn({ way = 'around' }) { if (way === 'in' || way === 'out') { ui.zoom = clamp(ui.zoom * (way === 'in' ? 1.45 : .69), 1, 3.7); win.arrange(); light.wake(); } else light.turn(...TURN[way] || TURN.around); return {}; },
  // what it opens while it thinks lights up by itself
  async used({ name = '' }) { const p = desk.known(name), n = p && light.byId.get(p.id); if (n) light.use(n, 9000); return { ok: !!n }; },
  brain({ off, flip }) {
    const hide = flip ? !ui.bare : !!off; light.bare(hide); if (!hide) desk.clear();
    return { say: hide ? 'Only the core now.' : flip ? 'There it is again.' : '' };
  },
  glance({ off }) { if (!off && ui.shown) desk.clear(); win.glance(!off); api()?.front?.(); return {}; },
  async page({ name = '' }) { const p = await desk.best(name); if (!p) return { ok: false }; desk.openPage(p.id); return { say: `Here's ${p.title}.` }; },
  know() { desk.openKnow(); api()?.front?.(); return { say: 'Pick what I may read. The yes is yours, in the small window that opens then.' }; },
  pageoff() { const n = ui.wins.filter((x) => desk.paper(x) || x.know || x.week).length; desk.shutPages(); return { ok: n > 0 }; },
  async open({ kind = 'claude', where }) {
    await terms.ask().catch(() => {}); if (terms.trouble) return { ok: false, say: terms.trouble };
    const f = where ? folder(where) : terms.folders[0]; if (!f) return { ok: false, miss: !!where, say: where ? `I can't see a project called ${where}.` : 'I have no folder to open it in.' };
    if (!terms.openIn(f.path, kind)) return { ok: false, say: 'The terminals are not there yet. Try again in a moment.' };
    api()?.front?.(); const what = kind === 'powershell' ? 'The terminal' : NAMED[kind]; return { say: where ? `${what} is up in ${f.name}.` : `${what} is up.` };
  },
  close({ all, where, kind, which, anyway }) {
    const only = !all && !where && !kind && !which, held = Date.now() - refusedAt < 60000 ? refused.filter((w) => ui.wins.includes(w)) : []; refused = [];
    if (anyway && only) { if (!held.length) return { ok: false }; held.forEach((w, i) => win.shut(w, i < held.length - 1)); return { say: held.length > 1 ? 'Terminals closed.' : 'Terminal closed.' }; }         // (about something else)
    const fits = (kind || where ? programs() : []).filter((w) => (!kind || w.kind === kind) && (!where || [w.cwd, w.name].some((x) => flat(x).includes(flat(where)))));
    let to = all ? (kind || where ? fits : programs()) : where ? fits : kind ? [fits.includes(front()) ? front() : fits.at(-1)].filter(Boolean) : [front()].filter(Boolean);
    const pool = kind || where ? fits : programs();
    if (which === 'last') to = [...pool].sort((a, b) => a.born - b.born).slice(-1);
    if (which === 'other') { to = pool.filter((w) => w !== front()); if (to.length > 1 && !all) return { ok: false, say: `Which one? There's ${to.map((w) => w.where).join(', and ')}.` }; if (!to.length) return { ok: false, say: "There's no other terminal open." }; }
    if (!to.length) return { ok: false, miss: !!where, say: where ? `There's no terminal open for ${where}.` : kind ? `There's no ${NAMED[kind]} terminal open.` : "There's no terminal open." };
    const busy = to.filter((w) => w.busy); if (busy.length && !anyway) { refused = to; refusedAt = Date.now(); return { ok: false, say: `Claude is still working in ${busy[0].where}. Say close it anyway to end it.` }; }
    to.forEach((w, i) => win.shut(w, i < to.length - 1)); return { say: to.length > 1 ? 'Terminals closed.' : 'Terminal closed.' };
  },
  away() { if (!programs().length) return { ok: false, say: "There's no terminal open." }; win.aside(); return {}; },
  back({ kind }) { const w = front(); if (!w) return DO.open({ kind }); win.show(w); api()?.front?.(); return {}; },
  size({ big, what, name }) {
    const w = name ? window_(name) : what === 'terminal' ? front() : ui.near.findLast((x) => !x.term); if (!w) return name ? lost(name) : { ok: false }; if (name) win.show(w);
    const hid = ui.aside; if (hid) win.show(w); if (big !== (ui.full === w)) win.fill(w); else if (!hid) return { say: big ? 'It fills the screen already.' : "That's its normal size already." };
    return {};
  },
  // any window by its name: gone, or its place among the others
  shut({ name = '', all }) {
    const to = all ? ui.wins.filter((w) => !w.term) : [window_(name)].filter(Boolean); if (!to.length) return all ? { say: 'There is nothing open.' } : lost(name);
    if (to[0].term && to[0].busy) return { ok: false, say: `Claude is still working in ${to[0].where}. Say close it anyway to end it.` };
    to.forEach((w, i) => win.shut(w, i < to.length - 1)); return {};
  },
  move({ name = '', way }) {
    const w = window_(name); if (!w) return lost(name); if (w.far || ui.aside || ui.full) win.show(w); if (ui.full) win.fill(ui.full);
    const near = ui.near, i = near.indexOf(w), j = way === 'right' ? near.length - 1 : 0; if (near.length < 2) return { ok: false, say: 'It is the only one open, so it has its place already.' };
    near.splice(j, 0, ...near.splice(i, 1)); ui.wins = [...near, ...ui.wins.filter((x) => x.far)]; win.arrange(); return {};
  },
  // (asked for out loud: the keyboard comes along, so that the next key is a word to him)
  write() { desk.openWriting(); api()?.front?.(); api()?.keyboard?.('focus'); return {}; },
  week() { desk.openWeek(); api()?.front?.(); return {}; },
  // what a person sees on it now (asked after a command, so that nobody says "closed" of something that is still there)
  look() { const w = ui.wins.filter((x) => !x.over), seen = ui.aside ? [] : ui.full && w.includes(ui.full) ? [ui.full] : w.filter((x) => !x.far), name = (x) => `${x.term ? 'terminal ' : ''}"${x.name || x.title || 'a window'}"`; return { on: seen.map(name), behind: w.filter((x) => !seen.includes(x)).map(name) }; },
  type({ text = '', enter }) { const w = front(); return w && terms.type(w, String(text), !!enter) ? {} : { ok: false, say: "There's no terminal open." }; },
  docked({ names, back }) {
    const was = ui.docked, place = () => { const [x0, y0, x1, y1] = win.free(), { W, H, U } = ui; return wind.plain([[x0 * W * U, y0 * H * U, (x1 - x0) * W * U, (y1 - y0) * H * U]]); }, had = was ? place() : null; ui.docked = names?.length || 0; win.apps(back || [], (id) => tell({ t: 'front', id })); if (!was !== !ui.docked) wind.move(had, was ? null : place(), { ms: 1500 }); return {};          // (an app of theirs lies before all this: around it one sees it come and go)
  },
  // sent to the back of the room, or brought to the front: a page, a terminal, what he shows (their apps: dock.py)
  depth({ name = '', back, all }) {
    const from = ui.wins.filter((w) => !!w.far !== !!back), s = flat(name), last = (l) => l.reduce((a, b) => (b.far >= a.far ? b : a));
    if (!from.length) return { ok: false };
    const which = all ? from : !s ? [back ? ui.full || from.find((w) => w.el.classList.contains('facing')) || from.at(-1) : last(from)] : from.filter((w) => called(w).some((x) => x && (x === s || s.length > 2 && x.includes(s)))).slice(0, 1);
    if (!which.length) return { ok: false, miss: true }; for (const w of which) (back ? win.send : win.near)(w); if (!back) api()?.front?.(); return {};
  },
  settings({ raised, at }) { desk.openSettings(at || '', raised); return {}; },        // (asked for by voice, from the tray, or by a second start)
};
async function command(m) {
  let r; try { r = Object.hasOwn(DO, m.do) ? await DO[m.do](m) : { ok: false }; } catch { r = { ok: false }; }
  if (m.n) tell({ t: 'screendone', n: m.n, ok: r.ok !== false, say: r.say || '', miss: !!r.miss, ...(r.on ? { on: r.on, behind: r.behind } : {}) });
}
let told = '', handed;
function report() {
  const w = front(), id = w?.term.id; if (id !== handed && terms.hand(w)) handed = id;
  const now = { t: 'screenstate', pages: ui.wins.filter(desk.paper).map((x) => x.name), terminals: programs().map((x) => ({ name: x.name, working: !!x.busy })), front: w?.name || '', view: view(), free: win.free().map((v) => +v.toFixed(4)) }, key = JSON.stringify(now);
  if (kit && key !== told && tell(now)) told = key;
}

// ---------- his app ----------
const on = {
  up({ kit: k }) { kit = k; downAt = 0; told = ''; handed = undefined; homeAt = 0; line_($('nohim'), ''); if (!ui.there) { ui.there = true; win.arrange(); } desk.settings({ t: 'up' }); desk.writing({ t: 'up' }); on.named(); },
  down() { kit = null; downAt ||= Date.now(); state({ down: 'gone' }); desk.settings({ t: 'down' }); desk.writing({ t: 'down' }); },
  named: () => terms.ask().catch(() => {}), state: (m) => state(m.d || {}), stage: page, spot: (m) => spot(String(m.text || '')), home: (m) => home(m.h || {}), screen: command, settings: (m) => desk.settings(m), talk: (m) => desk.writing(m),
  popupcmd: (m) => { if (m.cmd === 'scroll') post(inHand(), { t: 'scroll', dir: m.dir }); },
  stagewin: (m) => api()?.show?.(!!m.show), stagequit: () => { if (api()?.quit) api().quit(); else addEventListener('pywebviewready', () => api().quit(), { once: true }); },
};
// words typed to him: the last line of the search (app.js). While he only writes, his answer stays where it can be read
export const typed = (text) => (kit ? { go: () => { tell({ t: 'typed', text }); if (mutedNow) desk.openWriting(); }, name: `Ask ${terms.called || 'him'}`, text, label: 'Ctrl+Enter', color: COLOR } : null);
export function start(d) {
  desk = d; downAt = Date.now(); state({ down: 'gone' }); terms.his.heard = (m) => { if (Object.hasOwn(on, m.t)) on[m.t](m); };
  setInterval(report, 500); setInterval(askHome, 1000); setInterval(() => { if (downAt && Date.now() - downAt > 8000) line_($('nohim'), `${terms.called || 'The assistant'} is not running.`); }, 2000);
  setInterval(() => tell({ t: 'stagevitals', mins: Math.round(performance.now() / 60000), rest: !light.drawing(), heap: performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1e5) / 10 : null, nodes: document.getElementsByTagName('*').length }), 60000);
  // His window never takes the keyboard by itself, only when it is clicked, and gives it back when something else is.
  addEventListener('pointerdown', () => api()?.keyboard?.('focus'), true); addEventListener('blur', () => setTimeout(() => { if (!document.hasFocus()) { api()?.keyboard?.(false); desk.ask(''); } }, 50));        // (a search left half typed would hide what he says)
  addEventListener('wheel', (e) => { if (e.ctrlKey) e.preventDefault(); }, { passive: false });
  let faults = 0; setInterval(() => { faults = 0; }, 60000);
  const fault = (kind, msg, e = {}) => { if (faults++ < 5) tell({ t: 'stageerror', kind, msg: String(msg || '').slice(0, 80), len: String(msg || '').length, file: String(e.filename || '').replace(/^.*\//, '').slice(0, 40), line: e.lineno || 0 }); };
  addEventListener('error', (e) => fault('error', e.message, e)); addEventListener('unhandledrejection', (e) => fault('rejection', e.reason?.message || e.reason));
}
