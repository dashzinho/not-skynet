// What the brain may read by itself: they pick the folders and how often. It only looks and asks; the brain's own window,
// which only a hand can answer, decides (server.py do_POST, app/core/memory/learn/ask.py).
import { byId } from './light.js';
import { $, el, fore, ui } from './base.js';
import * as win from './windows.js';

const COLOR = '#ffd98a', many = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
let source = 'documents', names = {}, others = {}, going = null, w = null, now = null, tree = null, more = [], picked = new Set(), how = '', old = false, open = new Set(), busy = false, saved = '', words = '', said = '', timer = 0, trouble = '', lost = false;
const get = async (path) => { const r = await fetch(path); if (!r.ok) throw new Error(String(r.status)); return r.json(); };
const under = (f, top) => f !== top && f.toLowerCase().startsWith(`${top.toLowerCase().replace(/[\\/]+$/, '')}\\`) || f !== top && f.startsWith(`${top}/`);
const name = (path) => path.split(/[\\/]/).filter(Boolean).pop() || path;

export function openKnow() {
  if (w && ui.wins.includes(w)) return win.show(w);
  w = win.open('What it may read', COLOR); w.know = true; w.name = 'What it may read'; w.node = byId.get('from-your-documents') || null;
  w.onclose = () => { clearInterval(timer); w = null; };
  source = 'documents'; now = tree = null; more = []; how = said = trouble = ''; lost = false; old = false; draw(); stand(true); papers();
  timer = setInterval(() => { if (!busy && !ui.aside) stand(); }, 5000); win.show(w);
}

async function stand(first) {
  const of = source; try { const s = await get(of === 'documents' ? '/api/reads' : `/api/reads?source=${of}`); if (!w || of !== source) return; const same = JSON.stringify(s) === JSON.stringify(now); now = s; names = s.names || {}; others = s.others || {}; going = s.going ? { ...s.going, running: s.running } : null; if (of === 'documents') words = s.mode || ''; if (first) how = ['once', 'nightly'].includes(s.mode) ? s.mode : ''; const back = trouble; trouble = ''; if (first || !same || back) draw(); if (lost) papers(); } catch { if (w && !trouble) { trouble = 'The brain is not answering.'; draw(); } }
}
async function papers() {
  lost = false; try {
    const t = await get(`/api/papers?${more.map((f) => `folder=${encodeURIComponent(f)}`).join('&')}`); if (!w) return;
    const first = !tree; tree = t.folders; const all = tree.flatMap((f) => [f, ...f.inside]);
    if (first) { picked = new Set(all.filter((f) => f.chosen).map((f) => f.path)); saved = same(); for (const f of tree) if (f.inside.some((x) => x.chosen)) open.add(f.path); }
    for (const f of more) { const at = all.find((x) => x.path.toLowerCase() === f.toLowerCase()); if (at) { picked.add(at.path); const top = tree.find((x) => x.inside.includes(at)); if (top) open.add(top.path); } } more = more.filter((f) => all.some((x) => x.path.toLowerCase() === f.toLowerCase()));
  } catch { lost = true; }
  if (w) draw();
}

async function ask(turn) {
  if (busy) return; busy = true; const kept = same(); said = turn === 'now' ? 'One moment\u2026' : turn === 'folder' ? 'Pick a folder in the window that opens.' : 'The brain asks you once more, in a small window of its own.'; draw();
  let r; try { r = await (await fetch('/api/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ turn, ...(source === 'documents' ? {} : { name: source }), old: old && turn === 'nightly', folders: source === 'documents' && ['once', 'nightly'].includes(turn) ? chosen() : [] }) })).json(); } catch { r = { say: 'The brain could not ask.' }; }
  busy = false; said = r.say || ''; if (!w) return; if (r.ok && source === 'documents' && ['once', 'nightly'].includes(turn)) { saved = kept; old = false; }
  if (turn === 'folder') { if (r.folder) { more.push(r.folder.replace(/\//g, r.folder[1] === ':' ? '\\' : '/')); draw(); return papers(); } } else { now = null; await stand(true); }
  draw();
}

const chosen = () => [...picked].filter((f) => ![...picked].some((top) => under(f, top)));
const same = () => chosen().map((f) => f.toLowerCase()).sort().join('|');
const readable = () => { const on = chosen(); return (tree || []).flatMap((f) => (on.includes(f.path) ? [f] : f.inside.filter((x) => on.includes(x.path)))).reduce((n, f) => n + f.free, 0); };

function status() {
  if (trouble) return trouble; if (!now) return 'One moment\u2026';
  if (!now.possible) return 'Codex cannot read for you: it cannot be without tools. With another AI for the brain it is possible.';
  if (now.off) return 'Switched off in Settings, under Your brain, so nothing reads it.';
  if (now.barred && now.mode && now.mode !== 'off') return `It does not read now: ${now.reader} reads for your brain now, and you have not agreed to that. Choose again to let it.`;
  const kept = now.lines ? ` ${many(now.lines, 'thing')} kept so far.` : '';
  if (now.waits) return `Reading: ${now.of - now.waits} of ${now.of}.${kept}${now.running ? '' : ' It goes on when the brain is running.'}`;
  if (source !== 'documents' && !now.ready && (!now.mode || now.mode === 'off')) return now.none + kept;
  return (now.mode === 'nightly' ? `Every night it reads what is new${now.running ? '.' : ', once the brain is running again.'}` : now.of ? 'It has read what you let it, and reads no more.' : 'It reads nothing by itself. You choose what it may get to know you from.') + kept;
}
function row(f, top) {
  const by = top && picked.has(top.path), on = by || picked.has(f.path), part = !on && !top && f.inside.some((x) => picked.has(x.path));
  const parts = [many(f.all, 'paper'), ...(f.private ? [`${f.private} held back as private`] : []), ...(f.away ? [`${f.away} only online`] : [])];
  const flip = () => { if (busy) return; said = ''; if (by) { picked.delete(top.path); for (const x of top.inside) if (x !== f) picked.add(x.path); said = `In ${name(top.path)} only the ticked folders are read now, not what lies beside them.`; } else if (on) picked.delete(f.path); else { picked.add(f.path); for (const x of f.inside || []) picked.delete(x.path); } draw(); };
  return el('div', { className: `pick${top ? ' sub' : ''}${by ? ' by' : ''}` },
    el('button', { className: 'tick', role: 'checkbox', ariaChecked: part ? 'mixed' : String(on), onclick: flip }, el('i'), el('span', {}, name(f.path), el('small', {}, top ? parts.join(' \u00b7 ') : `${f.path} \u00b7 ${parts.join(' \u00b7 ')}`))),
    ...(f.inside?.length ? [el('button', { className: 'more', ariaExpanded: String(open.has(f.path)), onclick: () => { if (!open.delete(f.path)) open.add(f.path); draw(); } }, open.has(f.path) ? 'Less' : 'Folders in it')] : []));
}
// the other sources have no folders: what is read is said as a whole, and the brain's own window says it again
function tabs() {
  const all = ['documents', ...Object.keys(others)]; if (all.length < 2) return [];
  return [el('p', { className: 'doors', role: 'group', ariaLabel: 'What it may read' }, ...all.map((n) => el('button', { className: 'more door', ariaPressed: String(n === source), disabled: busy || n === source, onclick: () => { source = n; now = null; how = said = trouble = ''; draw(); stand(true); } }, names[n] || n, el('small', {}, { nightly: 'every night', once: 'read once' }[n === 'documents' ? words : others[n]] || 'off'))))];
}
// whether it reads now, and else when it last did
function ran() {
  if (!going) return ''; if (!going.running) return 'The brain is not running, so nothing is read now.';
  if (going.stuck) return 'It could not go on just now, and tries again by itself.';
  const at = [...(going.talks ? ['your talks'] : []), ...Object.entries(going.queue).map(([n, [done, of]]) => `${names[n] || n} ${done} of ${of}`)];
  if (at.length) return `Reading now: ${at.join(', ')}.`; if (!going.last) return 'It has not read yet.';
  const d = new Date(going.last * 1000), day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()), ago = Math.round((day(new Date()) - day(d)) / 864e5);
  return `Done. Last read ${ago < 1 ? 'today' : ago === 1 ? 'yesterday' : `${ago} days ago`} at ${d.toTimeString().slice(0, 5)}.`;
}
// (above the sources, as it is for all of them: inside each it looked like that one's own)
function atOnce() {
  const on = ['documents', ...Object.keys(others)].filter((n) => (n === 'documents' ? words : others[n]) === 'nightly').map((n) => names[n] || n), all = ['your talks with your AIs', ...on], last = all.pop();
  return el('div', { className: 'know at-once' }, el('button', { className: 'go', disabled: busy, onclick: () => ask('now') }, 'Run now'),
    el('p', { className: 'fine' }, `Reads what is new in everything that is on, instead of tonight: ${all.length ? `${all.join(', ')} and ${last}` : last}.`, el('b', { role: 'status' }, ran())));
}
function whole(choice, stops) {
  const note = el('p', { className: 'wait', role: 'status' }, said), off = stops ? [el('button', { className: how ? 'more' : 'go', disabled: busy, onclick: () => ask('off') }, 'Stop reading')] : [];
  if (!now) return [note]; if (!now.possible) return [...off, note];
  return [el('div', { className: 'cols know' },
    el('div', {}, el('h2', {}, 'What it reads'), el('p', { className: 'fine' }, now.what), el('p', { className: 'fine' }, now.kept),
      el('h2', {}, 'What happens with it'), el('p', { className: 'fine' }, now.leaves ? `It goes to ${now.reader}, the AI that reads for your brain.` : `${now.reader}, reads it. Nothing leaves.`)),
    el('div', {}, ...(now.ready ? [el('h2', {}, 'How often'), choice('', 'Off', 'It reads nothing of it'), choice('once', 'Once', now.how.once), choice('nightly', 'Every night', now.how.nightly),
      ...off]
      : [...(now.connect ? [el('h2', {}, 'First'), el('p', { className: 'fine' }, 'You give its secret address yourself. In a terminal of your own, type:'), el('p', { className: 'fine' }, now.connect)] : []), ...off]), note))];
}
// a press on a choice is the choice: the brain's own window asks at once, and until its yes nothing has changed
function pick(id) {
  if (busy || !now) return; const was = ['once', 'nightly'].includes(now.mode) ? now.mode : ''; said = '';
  if (!id) { how = ''; return was || now.waits > 0 ? ask('off') : draw(); }
  how = id; if (source === 'documents' && !fit()) return draw();
  if (id === 'nightly' && was === id && !now.barred && (source !== 'documents' || same() === saved && !old)) { said = 'It is on already.'; return draw(); }
  return ask(id);
}
const fit = () => !!tree && picked.size > 0 && (readable() > 0 || how === 'nightly');
function draw() {
  if (!w) return; const at = w.in.scrollTop, focus = [...w.in.querySelectorAll('button')].indexOf(document.activeElement);
  const choice = (id, title, text) => el('button', { className: 'tick', role: 'radio', ariaChecked: String(how === id), onclick: () => pick(id) }, el('i'), el('span', {}, title, el('small', {}, text)));
  const stops = now?.mode === 'nightly' || now?.mode === 'once' || now?.waits > 0 || !!(now?.connect && now.ready), n = tree ? readable() : 0, ready = !busy && fit(), changed = !busy && how && (how !== now?.mode || old && how === 'nightly' || tree && same() !== saved);
  const note = busy || said ? said : how && tree && !picked.size ? 'Pick a folder first.' : how && tree ? n ? `${many(n, 'paper')} there may be read. What it has read already is not read again.` : 'There is no paper there that may be read.' : '';
  w.in.replaceChildren(el('h1', {}, 'Get to know me'), atOnce(), ...tabs(), el('p', { className: 'now' }, status()),
    ...(source !== 'documents' ? whole(choice, stops) : now?.possible ? [el('div', { className: 'cols know' },
      el('div', {}, el('h2', {}, 'From which folders'), ...(tree ? tree.flatMap((f) => [row(f), ...(open.has(f.path) ? f.inside.map((x) => row(x, f)) : [])]) : [el('p', { className: 'wait' }, lost ? 'The folders could not be looked at. Trying again\u2026' : 'Counting your PDF and Word files. Nothing is opened for that\u2026')]), ...(tree ? [el('button', { className: 'more other', onclick: () => ask('folder') }, 'Another folder\u2026')] : [])),
      el('div', {}, el('h2', {}, 'How often'), choice('', 'Off', 'It reads nothing by itself'), choice('once', 'Once', `The newest ${now.once}, now`), choice('nightly', 'Every night', `Only what is new, up to ${now.night} a night`),
        ...(how === 'nightly' ? [el('button', { className: 'tick also', role: 'checkbox', ariaChecked: String(old), onclick: () => { old = !old; draw(); } }, el('i'), el('span', {}, `Also the newest ${now.once} that are there now`))] : []),
        ...(changed ? [el('button', { className: 'go', disabled: !ready, onclick: () => ready && ask(how) }, how === 'once' ? 'Read these now' : 'Save this change')] : !how && stops ? [el('button', { className: 'go', disabled: busy, onclick: () => ask('off') }, 'Stop reading')] : []), el('p', { className: 'wait', role: 'status' }, note),
        el('h2', {}, 'What happens with it'), el('p', { className: 'fine' }, now.leaves ? `The first pages of each paper go to ${now.reader}, the AI that reads for your brain.` : `${now.reader}, reads them. Nothing leaves.`),
        el('p', { className: 'fine' }, 'Papers that look private (identity, pay, tax, bank, health) are held back. It can miss one, so leave out a folder where that must not happen.'),
        ))] : [el('p', { className: 'wait', role: 'status' }, note)]),
    ...(source === 'documents' && stops && !now.possible || now?.lines ? [el('div', { className: 'know back' }, ...(source === 'documents' && stops && !now.possible ? [el('button', { className: 'more', onclick: () => ask('off') }, 'Stop reading\u2026')] : []), ...(now?.lines ? [el('button', { className: 'more', onclick: () => ask('remove') }, 'Take it all back\u2026')] : []))] : []));
  if (w.part && w.part !== source) for (const e of [...w.in.children].slice(3)) fore(e); w.part = source;
  w.in.scrollTop = at; if (focus >= 0) w.in.querySelectorAll('button')[focus]?.focus({ preventScroll: true });
}
