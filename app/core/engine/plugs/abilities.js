// Abilities: optional, self-contained things Assistant can do (docs/ARCHITECTURE.md, contract 4). Each is a folder with an
// ability.json, found in <product>/abilities (shipped) and <instance>/brain/abilities (ones he wrote himself; a name
// there wins over the product's). Which are on: "abilities" in self/settings/settings.json, else the manifest's "default".
//
//   ability.json  { "name", "description", "tools": ["weather.py"], "usage": ["- Weather: PY {DIR}/weather.py ..."],
//                   "skill": "SKILL.md", "needs": [{ "app": "Spotify" }], "default": true,
//                   "nudges": [{ "run": ["fpl.py", "--nudge"], "every": 30, "hours": [8, 22] }] }
//
// needs: what must be there for it to be on by itself: { "app": a name in the Start menu or of a Store app } or
// { "country": "CH" } (profile.json "country", two letters). Not met: it is off, unless settings switch it on by name.
// "called" says it in words where the name matched is not one a person knows.
// notskynet_paths.py abilities() is the same list for the Python parts (tests/cases/abilities_on_and_off.py).
//
// {DIR} in usage lines is the ability's folder. Tools are found by file name (tool('quotes.py')), wherever they live.
'use strict';
const fs = require('fs');
const path = require('path');
const P = require('../settings/paths');

let cache = { sig: '', list: [], until: 0 };
function roots() { return [P.ABILITIES, P.data('abilities')]; }
function sigOf() {
  const parts = [];
  for (const r of roots()) {
    try { for (const d of fs.readdirSync(r)) { try { parts.push(d + fs.statSync(path.join(r, d, 'ability.json')).mtimeMs); } catch {} } } catch {}
  }
  for (const f of [P.SETTINGS, P.data('profile.json')]) { try { parts.push(fs.statSync(f).mtimeMs); } catch {} }
  return parts.join('|');
}
const settingsOn = () => P.settingsFile().abilities || {};

// the apps of this PC by name, small letters and no spaces: the Start menu's shortcuts and the Store apps' folders
function installedApps() {
  const plain = (x) => x.toLowerCase().replace(/[^a-z0-9]/g, ''), out = [];
  for (const base of [process.env.APPDATA, process.env.PROGRAMDATA]) {
    if (!base) continue;
    try { for (const f of fs.readdirSync(path.join(base, 'Microsoft', 'Windows', 'Start Menu', 'Programs'), { recursive: true })) if (/\.lnk$/i.test(f)) out.push(plain(path.basename(f).slice(0, -4))); } catch {}
  }
  try { out.push(...fs.readdirSync(path.join(process.env.LOCALAPPDATA || '', 'Packages')).map(plain)); } catch {}
  return out;
}
// what a manifest needs and this PC or profile has not, in words
function missing(needs, apps) {
  const out = [];
  for (const n of Array.isArray(needs) ? needs : []) {
    if (n && n.app && !apps().some((a) => a.includes(String(n.app).toLowerCase().replace(/[^a-z0-9]/g, '')))) out.push(`${n.called || n.app} is not on this PC`);
    if (n && n.country && String(P.profile().country || '').toUpperCase() !== n.country) out.push(`only for people in ${n.country} (country in self/settings/profile.json)`);
  }
  return out;
}

// every ability, product first, then his own (which win by name): [{ name, dir, own, on, missing, manifest }]
function list() {
  const sig = sigOf();
  if (sig === cache.sig && Date.now() < cache.until) return cache.list;
  const byName = new Map(), on = settingsOn();
  for (const [i, r] of roots().entries()) {
    let dirs = []; try { dirs = fs.readdirSync(r); } catch {}
    for (const d of dirs) {
      const dir = path.join(r, d);
      let m; try { m = JSON.parse(fs.readFileSync(path.join(dir, 'ability.json'), 'utf8').replace(/^﻿/, '')); } catch { continue; }
      const name = String(m.name || d);
      byName.set(name, { name, dir, own: i === 1, manifest: m });
    }
  }
  let apps = null;
  const out = [...byName.values()].map((a) => {
    const lacks = missing(a.manifest.needs, () => apps || (apps = installedApps()));
    return { ...a, missing: lacks, on: on[a.name] !== undefined ? !!on[a.name] : a.manifest.default !== false && !lacks.length };
  });
  out.sort((a, b) => a.name.localeCompare(b.name));
  cache = { sig, list: out, until: apps ? Date.now() + 60e3 : Infinity };      // (an app can be installed while he runs)
  return out;
}
const enabled = () => list().filter((a) => a.on);
const get = (name) => list().find((a) => a.name === name) || null;
const dir = (name) => { const a = get(name); return a ? a.dir : null; };

// the full path of one of the enabled abilities' tools, by file name ('quotes.py'), or null
function tool(file) {
  if (!/^[\w.-]+$/.test(String(file || ''))) return null;
  for (const a of enabled()) {
    const f = path.join(a.dir, file);
    if ((a.manifest.tools || []).includes(file) && fs.existsSync(f)) return f;
  }
  return null;
}

// the block of the instructions that says what he can run (enabled abilities only)
function promptBlock() {
  const fwd = P.fwd;
  const rows = [];
  for (const a of enabled()) {
    const usage = Array.isArray(a.manifest.usage) ? a.manifest.usage : [];
    for (const u of usage) rows.push(String(u).replace(/\{DIR\}/g, fwd(a.dir)));
  }
  if (!rows.length) return '';
  return '\n\nABILITIES (switched on for ' + P.person().him + '; each prints a summary: speak the headline)\n' + rows.join('\n');
}

// skills that come with enabled abilities: [{ name, dir }]
function skills() {
  return enabled().filter((a) => a.manifest.skill && fs.existsSync(path.join(a.dir, a.manifest.skill)))
    .map((a) => ({ name: a.manifest.skillName || a.name, dir: a.dir }));
}

// what enabled abilities ask to be run now and then, and whose first printed line may be spoken
function nudges() {
  const out = [];
  for (const a of enabled()) for (const n of a.manifest.nudges || []) {
    const run = (n.run || []).map(String);
    const f = run.length && tool(run[0]);
    if (f) out.push({ ability: a.name, name: String(n.name || a.name), run: [f, ...run.slice(1)], every: Math.max(5, +n.every || 60), hours: n.hours || [8, 22], repeat: +n.repeatHours || 20 });
  }
  return out;
}

// what enabled abilities have for the moment he brings them up to date (features/presence/catchup.js): "catchup": [{ "run":
// ["tool.py", "--catchup"] }]. The tool prints a line for each thing, or for each a line of JSON
function catchup() {
  return enabled().flatMap((a) => (a.manifest.catchup || []).map((c) => { const run = ((c || {}).run || []).map(String), f = run.length && tool(run[0]); return f && { ability: a.name, run: [f, ...run.slice(1)] }; }).filter(Boolean));
}

// a way to put a short note on his phone, offered by an enabled ability ("notify": ["tool.py", "arg"]): the tool's
// path and arguments, the text to follow. null when none offers one. (What the tool answers: features/presence/notify.js.)
function notifier() {
  for (const a of enabled()) {
    const run = (Array.isArray(a.manifest.notify) ? a.manifest.notify : []).map(String);
    const f = run.length && tool(run[0]);
    if (f) return [f, ...run.slice(1)];
  }
  return null;
}

// every skill the harness should know: his own (brain/skills/<name>/SKILL.md) and those of enabled abilities; his
// own win by name. [{ name, dir }] where dir holds the SKILL.md
function allSkills() {
  const out = new Map();
  for (const s of skills()) out.set(s.name, s);
  try {
    for (const name of fs.readdirSync(P.SKILLS)) {
      const d = path.join(P.SKILLS, name);
      if (fs.existsSync(path.join(d, 'SKILL.md'))) out.set(name, { name, dir: d });
    }
  } catch {}
  return [...out.values()].sort((a, b) => a.name.localeCompare(b.name));
}

module.exports = { list, enabled, get, dir, tool, promptBlock, skills, allSkills, nudges, catchup, notifier };
