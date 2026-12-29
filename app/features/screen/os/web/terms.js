// The Claude terminals as windows. The programs run in terminals.js; here they are drawn and typed into.
import { byId, beam, wake } from './light.js';
import { $, el, ui } from './base.js';
import { measure } from './widths.mjs';
import * as win from './windows.js';

export const COLOR = '#8ef0c4';
export let folders = [], trouble = '', called = '';           // (what the assistant is called)
const wins = new Map(), waiting = new Map(), SIZE = 15, AGAIN = 2000;       // by id; opened but not answered yet, by ref
const THEME = {
  background: '#0000', foreground: '#e6ecf8', cursor: '#8ef0c4', cursorAccent: '#06070b', selectionBackground: '#6fdcff4d',
  black: '#1b2130', red: '#ff7a86', green: '#8ef0c4', yellow: '#ffcf87', blue: '#7aa7ff', magenta: '#b9a6ff', cyan: '#6fdcff', white: '#d6deee',
  brightBlack: '#8791a8', brightRed: '#ff9aa3', brightGreen: '#b0f7d8', brightYellow: '#ffe0ae', brightBlue: '#a3c2ff', brightMagenta: '#d0c4ff', brightCyan: '#a0e8ff', brightWhite: '#ffffff',
};
let Terminal, Fit, socket = null, taken = false, refs = 0, coming = 0, build = 0, later = null, token = '';
const send = (m) => { if (socket?.readyState !== 1 || !token) return false; socket.send(JSON.stringify(m)); return true; };

export const tell = (m) => send({ t: 'assistant', m });         // to the assistant, if it is there
export const his = { heard: null };                          // who listens to it (assistant.js); set, this page asks for it

export async function ask() {
  const r = await fetch('/api/terminals'); if (!r.ok) throw new Error(String(r.status));
  const found = await r.json(); folders = found.folders; called = found.assistant; trouble = found.error || ''; return found;
}

export async function start() {
  try { ({ Terminal } = await import('./xterm.mjs')); ({ FitAddon: Fit } = await import('./addon-fit.mjs')); } catch { trouble = 'The terminals are not installed.'; if (his.heard) setTimeout(() => location.reload(), 15000); return; }        // (the assistant comes this way too)
  join();
}
async function join() {
  let at; try { at = await ask(); } catch { return setTimeout(join, AGAIN); }
  if (at.error) return setTimeout(join, 10000); build = at.build;
  const ws = socket = new WebSocket(at.url); token = '';
  ws.onopen = () => { token = at.token; send({ t: 'hello', token, assistant: !!his.heard }); };
  ws.onmessage = (e) => { const m = JSON.parse(e.data); heard[m.t]?.(m); };
  ws.onclose = () => { if (socket !== ws) return; socket = null; his.heard?.({ t: 'down' }); for (const w of wins.values()) w.el.classList.add('lost'); if (!taken) setTimeout(join, AGAIN); };
}

const heard = {
  all({ ids }) { coming = ids.length; for (const [id, w] of [...wins]) if (!ids.includes(id)) gone(w); for (const w of [...waiting.values()]) gone(w); if (later) { const l = later; later = null; openIn(...l); } },
  term({ id, cwd, kind, title, cols, rows, screen }) {
    const w = wins.get(id) || windowFor(cwd, kind); keep(w, id); w.el.classList.remove('lost');
    w.term.reset(); w.term.resize(cols, rows); w.term.write(screen); name(w, title); w.sent = `${cols} ${rows}`; if (--coming < 1) win.arrange();       // once, when all are there: each size they pass through would be drawn
  },
  opened({ ref, id }) { const w = waiting.get(ref); if (!w) return send({ t: 'close', id }); waiting.delete(ref); keep(w, id); w.fit(); },
  failed({ ref, text }) { const w = waiting.get(ref); waiting.delete(ref); if (w) { w.over = true; w.term.write(text); } },
  out({ id, d }) { const w = wins.get(id); w?.term.write(d); },
  ended({ id, soon }) { const w = wins.get(id); if (!w) return; if (soon) { w.over = true; w.term.write('\r\nIt ended right away.'); } else gone(w); },
  taken({ his: held }) { taken = true; if (held && later) { later = null; $('nohim').textContent = `The terminals are on ${called}’s screen.`; setTimeout(() => { $('nohim').textContent = ''; }, 6000); } },
  assistant({ m }) { his.heard?.(m); },
};
const keep = (w, id) => { w.term.id = id; w.id = null; wins.set(id, w); };
function gone(w) { w.over = true; win.shut(w); }

// Claude turns a sign at the head of its title while it works, and puts a star there when it is your turn.
const AT_WORK = /^[\u25d0-\u25d7\u2800-\u28ff]/;
function working(w, yes) {
  if (yes === w.busy) return; w.busy = yes; w.el.classList.toggle('busy', yes); w.tab?.classList.toggle('busy', yes); if (yes && w.node) { beam(w.node); wake(); }
}

const place = (cwd) => folders.find((f) => f.path.toLowerCase() === cwd.toLowerCase());
const short = (cwd) => cwd.split(/[\\/]/).filter(Boolean).at(-1) || cwd;
// Claude names its conversation in the title: kept beside the folder, in plain words
function name(w, title) {
  working(w, AT_WORK.test(title));
  const words = title.replace(/^[^\p{L}\p{N}]+/u, '').trim(), own = words && !/^(claude( code)?|.*powershell.*|[a-z]:\\.*)$/i.test(words) ? words : '';
  w.name = own ? `${w.where}: ${own}` : w.where; win.dress(w, w.name, COLOR); if (w.tab) w.tab.lastChild.textContent = w.name;
}

const CALLED = { powershell: 'PowerShell', bash: 'Bash', cmd: 'Command prompt' };
function windowFor(cwd, kind) {
  const w = win.open('Claude', COLOR), host = el('div', { className: 'host' }), term = new Terminal({ fontFamily: '"Cascadia Mono",Consolas,monospace', lineHeight: 1.2, scrollback: 5000, allowTransparency: true, allowProposedApi: true, windowsPty: { backend: 'conpty', buildNumber: build }, theme: THEME }), fit = new Fit();
  Object.assign(w, { term, cwd, kind, where: `${CALLED[kind] ? `${CALLED[kind]} in ` : ''}${place(cwd)?.name || short(cwd)}`, busy: false }); w.page = place(cwd)?.page; w.node = byId.get(w.page) || null; name(w, '');
  w.el.classList.add('term'); w.in.replaceWith(host); w.in = host; term.loadAddon(fit); measure(term); term.open(host); term.textarea.addEventListener('focus', () => { ui.hand = w; });
  // The desk is scaled to the screen and a terminal must not be: its mouse would point beside the letters. So it is as large as it looks, in a layer that undoes the scale.
  w.fit = () => {
    const [, , bw, bh] = w.box, pad = 22, k = ui.U; term.options.fontSize = Math.max(8, SIZE * k);
    Object.assign(host.style, { width: `${(bw - 2 * pad) * k}px`, height: `${(bh - 54 - pad) * k}px`, transform: `scale(${1 / k})`, marginLeft: `${pad}px` });
    const d = fit.proposeDimensions(); if (!d || !(d.cols > 1)) return; const cols = Math.max(20, d.cols), rows = Math.max(5, d.rows), now = `${cols} ${rows}`; clearTimeout(w.sizing);
    if (term.cols !== cols || term.rows !== rows) term.resize(cols, rows);
    if (term.id && w.sent !== now) w.sizing = setTimeout(() => { if (send({ t: 'size', id: term.id, cols, rows })) w.sent = now; }, 80);
  };
  w.onclose = () => { clearTimeout(w.sizing); wins.delete(term.id); for (const [ref, x] of waiting) if (x === w) waiting.delete(ref); if (!w.over && term.id) send({ t: 'close', id: term.id }); setTimeout(() => term.dispose(), 700); };
  w.focus = () => term.focus();
  const type = (d) => { if (taken) { taken = false; join(); return; } if (term.id) send({ t: 'in', id: term.id, d }); };
  term.onData(type); term.onTitleChange((title) => name(w, title));
  term.attachCustomKeyEventHandler((e) => {
    const k = e.key.toLowerCase(); if (k === 'f11') return false;            // the whole screen, not for Claude
    if (e.shiftKey && k === 'enter') { if (e.type === 'keydown') type('\x1b\r'); e.preventDefault(); return false; }       // a new line, not sent yet
    if (e.type !== 'keydown' || !e.ctrlKey || e.altKey) return true;
    if (k === 'v') return false;                                          // the browser pastes
    if (k === 'c' && e.shiftKey) e.preventDefault();                      // copying too, not the browser's own tools
    if (k === 'c' && term.hasSelection()) { navigator.clipboard.writeText(term.getSelection()); term.clearSelection(); return false; }
    return !(k === 'c' && e.shiftKey);
  });
  host.addEventListener('paste', (e) => {
    const text = e.clipboardData.getData('text');
    // Signs that cannot be seen are left out: with them, copied text could end the paste and press Enter by itself.
    if (text) { e.preventDefault(); e.stopPropagation(); return term.paste(text.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]/g, '')); }
    if ([...e.clipboardData.items].some((i) => i.type.startsWith('image/'))) type('\x1bv');       // Claude takes the picture itself
  }, true);
  return w;
}

export function openIn(path, kind = 'claude') {
  if (trouble || !Terminal) return false;
  if (taken) { taken = false; later = [path, kind]; join(); return true; }        // another page had them: back here first
  const w = windowFor(path, kind), ref = ++refs; win.show(w); waiting.set(ref, w);
  if (!send({ t: 'open', ref, kind, cwd: path, cols: w.term.cols, rows: w.term.rows })) { waiting.delete(ref); w.over = true; w.term.write('The terminals are not answering. Close this and try again.'); }
  return true;
}
export const hand = (w) => send({ t: 'front', id: w?.term.id });                    // the one the assistant is told about
export const type = (w, text, enter) => !!w.term.id && send({ t: 'type', id: w.term.id, text, enter });
export const any = () => wins.size > 0;
