// Connectors (the MCP servers on the person's Claude account: mail, calendar, a broker, a design tool...). Every one
// that is switched on rides along on every call: its tools are listed in the session's context whether they are ever
// used or not (23 Nov 2026: 230 tools from 15 connectors, five of them ever used). So the session carries only the
// ones he uses: a connector not used for a month is left out of the next session (a new one gets two weeks first), and
// comes back the moment he asks for it ("connectors.py on canva", or keep it for good in settings).
//
//   state/marks/connectors.json   { seen: {server: first seen ms}, used: {server: last used ms},
//                             tools: {tool: [times used, last used ms]} }                       (derived: can be deleted)
// The tools he uses again and again are named to the session (usual()), to be loaded in its first tool load: a tool
// loaded late makes the whole conversation be sent again (24 Nov 2026: 17 such loads wrote 468k tokens in two days,
// one of them 84k at once, 110k tokens into a conversation).
//   settings  claude-code.connectors = { keep: [always on], off: [always off], all: true (never trim) }
//             an entry is a connector's exact name (what the tools write: "claude_ai_Gmail") or a name as people say
//             it ("Gmail"); two connectors can share a spoken name ("gmail" and "claude_ai_Gmail"), an exact one never
'use strict';
const fs = require('fs');
const FILES = require('../../../core/engine/settings/paths');   // (readObject, writeJson: one way to read and write a JSON file)
const path = require('path');

const UNUSED_MS = 30 * 86400e3;       // not used this long: left out
const GRACE_MS = 14 * 86400e3;        // a connector he just added is kept this long before it is judged
const ALWAYS = new Set(['claude-in-chrome']);          // the browser is part of how Assistant works

// 14 Dec 2026: "CONNECTORS LEFT OUT" named 36, ten of them bare ids and ten called ccd_something, none of them ever in
// a Assistant session. The folder of session logs is the one of the person's home, and the Claude desktop app writes its
// sessions there too: it names the account's connectors by id and brings servers of its own (ccd_session, ccd_view...).
// So two things are told apart. A name: an id alone or one starting with ccd_ is no connector of his. And a log: each
// line says what started the session ("entrypoint"), and Assistant starts his as "cli" (the terminal) or "sdk-cli" (the
// streamed one), never under another program's name (index.js takes CLAUDE_CODE_ENTRYPOINT out of the environment).
// Measured that day on 253 logs: 126 cli, 116 sdk-cli, 11 claude-desktop, and the ids and ccd_* only in those 11.
// A log that does not say (an older Claude Code) is read as before.
const NOT_HIS = [/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i, /^ccd_/];
const own = (server) => !!server && !NOT_HIS.some((re) => re.test(String(server)));
const OWN_ENTRY = new Set(['cli', 'sdk-cli']);
const ownLog = (text) => { const m = /"entrypoint":"([^"]*)"/.exec(text); return !m || OWN_ENTRY.has(m[1]); };

const serverOf = (tool) => { const m = /^mcp__(.+?)__/.exec(String(tool || '')); return m ? m[1] : null; };
const label = (s) => String(s).replace(/^claude_ai_/, '').replace(/_/g, ' ').trim() || String(s);
const key = (s) => label(s).toLowerCase().replace(/[^a-z0-9]+/g, '');
// the earlier of two times; a connector already known keeps its time, also when that is 0 ("on the account before Assistant looked")
const first = (had, m) => (had === undefined || had === null ? m : Math.min(had, m));
const times = (o) => Object.fromEntries(Object.entries(o && typeof o === 'object' && !Array.isArray(o) ? o : {}).filter(([k, v]) => k && typeof v === 'number' && isFinite(v)));
const list = (v) => (Array.isArray(v) ? v.filter((x) => typeof x === 'string' && x.trim()) : []);
// his setting, whatever shape it was left in by hand
const sane = (cfg) => ({ keep: list(cfg && cfg.keep), off: list(cfg && cfg.off), ...(cfg && cfg.all === true ? { all: true } : {}) });

function load(file) {
  // (names written down before 14 Dec 2026 that were never his, see own(), are dropped here)
  const his = (o, of = (k) => k) => Object.fromEntries(Object.entries(o).filter(([k]) => own(of(k))));
  try { const s = JSON.parse(fs.readFileSync(file, 'utf8')); return { seen: his(times(s.seen)), used: his(times(s.used)), tools: his(tally(s.tools), serverOf) }; } catch { return { seen: {}, used: {}, tools: {} }; }
}
const tally = (o) => Object.fromEntries(Object.entries(o && typeof o === 'object' && !Array.isArray(o) ? o : {})
  .filter(([k, v]) => /^mcp__/.test(k) && Array.isArray(v) && v.length === 2 && v.every((x) => typeof x === 'number' && isFinite(x))));
// one more use of a connector tool
function count(st, tool, now = Date.now()) {
  if (!/^mcp__.+__/.test(String(tool || ''))) return;
  st.tools = st.tools || {};
  const was = st.tools[tool] || [0, 0];
  st.tools[tool] = [was[0] + 1, Math.max(was[1], now)];
}
const USUAL_DAYS = 14, USUAL_MIN = 3, USUAL_MAX = 14;
// The connector tools he uses regularly (three times or more, the last within two weeks), most used first, from
// connectors that are in the session: the ones worth loading in a session's first tool load
function usual(st, off = [], now = Date.now()) {
  const gone = new Set(off);
  return Object.entries((st && st.tools) || {})
    .filter(([t, [n, last]]) => n >= USUAL_MIN && now - last < USUAL_DAYS * 86400e3 && !gone.has(serverOf(t)))
    .sort((a, b) => b[1][0] - a[1][0] || (a[0] < b[0] ? -1 : 1)).slice(0, USUAL_MAX).map(([t]) => t);
}
function save(file, st) {
  FILES.writeJson(file, st);
}

// What the session logs in `dir` say: which connectors the account has (each session lists its tools at its start)
// and when each was last used. `limit` newest logs of his own sessions (ownLog: another program's are passed over,
// at most three for each of his, so a folder full of them costs a start little); the listing is near the top of each.
function scan(dir, st, { limit = 3, uses = false, tools = false } = {}) {
  let files = [];
  try {
    files = fs.readdirSync(dir).filter((f) => f.endsWith('.jsonl')).map((f) => { const p = path.join(dir, f); try { return { p, m: fs.statSync(p).mtimeMs }; } catch { return null; } })
      .filter(Boolean).sort((a, b) => b.m - a.m).slice(0, limit * 4);
  } catch { return st; }
  let read = 0;
  for (const { p, m } of files) {
    if (read >= limit) break;
    let text = '';
    try {
      const fd = fs.openSync(p, 'r'), size = fs.fstatSync(fd).size, buf = Buffer.alloc(Math.min(size, 400000)); fs.readSync(fd, buf, 0, buf.length, 0); fs.closeSync(fd); text = buf.toString('utf8');
      if (!ownLog(text)) continue;
      if (uses && size > buf.length) text = fs.readFileSync(p, 'utf8');
    } catch { continue; }
    read++;
    for (const line of text.split('\n')) {
      if (line.includes('"deferred_tools_delta"')) {
        let o; try { o = JSON.parse(line); } catch { continue; }
        for (const n of ((o.attachment || {}).addedNames || [])) { const s = serverOf(n); if (own(s)) st.seen[s] = first(st.seen[s], m); }
      } else if (uses && line.includes('"tool_use"') && line.includes('mcp__')) {
        for (const mm of line.matchAll(/"type":"tool_use"[^{}]*?"name":"(mcp__[^"]+)"/g)) { const s = serverOf(mm[1]); if (own(s)) { st.used[s] = Math.max(st.used[s] || 0, m); st.seen[s] = first(st.seen[s], m); if (tools) count(st, mm[1], m); } }
      }
    }
  }
  return st;
}

// does a keep/off entry mean this connector? An exact connector name means only that one; a spoken name means every
// connector that is called so
const means = (entry, server, st) => (Object.prototype.hasOwnProperty.call(st.seen, entry) ? entry === server : key(entry) === key(server));

// Which connectors the next session leaves out, and which it keeps
function plan(st, cfg = {}, now = Date.now()) {
  const c = sane(cfg), off = [], on = [];
  for (const s of Object.keys(st.seen).sort()) {
    let out;
    if (ALWAYS.has(s) || c.keep.some((e) => means(e, s, st))) out = false;
    else if (c.off.some((e) => means(e, s, st))) out = true;
    else if (c.all) out = false;
    else out = now - (st.used[s] || 0) > UNUSED_MS && now - st.seen[s] > GRACE_MS;
    (out ? off : on).push(s);
  }
  return { off, on };
}

// Only what they switched off themselves, not what is left out for want of use: the brain goes by this one (engine/run/instance.js,
// keepBrain). A mailbox only the brain reads is not used in a talk for months, and is read all the same
function ownerOff(st, cfg = {}) {
  const c = sane(cfg), names = [...new Set([...Object.keys(st.seen), ...c.off.filter((e) => /^claude_ai_/.test(e))])];
  return names.filter((s) => !ALWAYS.has(s) && !c.keep.some((e) => means(e, s, st)) && c.off.some((e) => means(e, s, st))).sort();
}

// The connectors as the person is shown them (engine/settings/settingsdesk.js): each by its exact name and as people say it, on
// or left out of the next session ("idle": for want of use alone), and "fixed" for the one that is never left out
function shown(st, cfg = {}, now = Date.now()) {
  const off = new Set(plan(st, cfg, now).off), theirs = new Set(ownerOff(st, cfg));
  // (as a person reads it: the one it cannot do without is "The browser", the others begin with a capital and have no dash)
  const called = (s) => { const l = label(s).replace(/-/g, ' '); return ALWAYS.has(s) ? 'The browser' : l.charAt(0).toUpperCase() + l.slice(1); };
  return Object.keys(st.seen).sort().map((s) => ({ name: s, label: called(s), on: !off.has(s), fixed: ALWAYS.has(s), ...(off.has(s) && !theirs.has(s) ? { idle: true } : {}) }));
}

// A connector by the name he said ("canva", "google drive", "the booking one"):
//   { server } when one is meant, { ambiguous: [servers] } when several could be, null when none.
// prefer(server) breaks a tie between connectors with the same spoken name (the one that is off, when switching on).
function find(st, name, prefer = () => false) {
  const all = Object.keys(st.seen);
  if (all.includes(String(name).trim())) return { server: String(name).trim() };
  const k = String(name || '').toLowerCase().replace(/\b(?:the|connector|my|app)\b/g, ' ').replace(/[^a-z0-9]+/g, '');
  if (!k) return null;
  let hits = all.filter((s) => key(s) === k);
  if (!hits.length && k.length >= 4) hits = all.filter((s) => key(s).length >= 3 && key(s).includes(k));   // "drive", "calendar", "brokers"
  if (hits.length > 1) { const p = hits.filter(prefer); if (p.length === 1) hits = p; }
  return !hits.length ? null : hits.length === 1 ? { server: hits[0] } : { ambiguous: hits };
}

// keep/off lists after "on" / "off" for one connector, stored by its exact name. An older entry by spoken name that
// also meant other connectors is rewritten as those others' exact names, so they keep what was chosen for them.
function choose(cfg, server, on, st = { seen: {} }) {
  const c = sane(cfg);
  const without = (l) => l.flatMap((e) => (e === server ? [] : means(e, server, st) ? Object.keys(st.seen).filter((s) => s !== server && means(e, s, st)) : [e]));
  const out = { ...c, keep: without(c.keep), off: without(c.off) };
  (on ? out.keep : out.off).push(server);
  return out;
}

module.exports = { load, save, scan, plan, ownerOff, shown, find, choose, sane, serverOf, own, label, key, count, usual, ALWAYS };
