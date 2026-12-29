// Prefetch: the things he asks about most (the weather, the markets) are fetched in the background at sensible times,
// so "what's the weather?" is answered from the cache in about a second, with its card, and no Claude round trip.
// Configurable in data/prefetch.json: [{"key": "weather", "tool": "weather.py", "args": [], "every": 30, "hours": [6, 23]}]
// ("every" in minutes; "days": "weekdays" to skip weekends). The markets default to profile.json "watchlist" if set;
// the weather is fetched only with a "city" there.
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');

const SAFE = /^[A-Za-z0-9.^=:%\-_]{1,32}$/;
function defaults(assistant) {
  const me = require('../engine/settings/paths').profile();
  let watch = [];
  try { watch = (me.watchlist || []).filter((s) => SAFE.test(s)).slice(0, 6); } catch {}
  return [
    ...(String(me.city || '').trim() ? [{ key: 'weather', tool: 'weather.py', args: [], every: 30, hours: [6, 23], ttl: 45 }] : []),
    { key: 'markets', tool: 'quotes.py', args: [...(watch.length ? watch : ['^GSPC', '^IXIC']), '1d'], every: 10, hours: [8, 23], days: 'weekdays', ttl: 15 },
  ];
}
// What to say from a tool's output: the weather's first line plus today's part, otherwise the first line
function spokenFrom(key, out) {
  const lines = String(out || '').split(/\r?\n/).map((l) => l.trim()).filter((l) => l && !/^Display page written/i.test(l));
  if (!lines.length) return '';
  if (key === 'weather' && lines[1]) return `${lines[0]} ${lines[1].split(';')[0].replace(/\.$/, '')}.`;
  return lines[0];
}
const pageOf = (out) => { const m = /Display page written:\s*([\w.-]+\.html)/i.exec(String(out || '')); return m ? m[1] : null; };

class Prefetch {
  // h: { assistant, py, log, now() }
  constructor(h) {
    this.h = h; this.now = h.now || (() => Date.now());
    this.data = h.data || require('../engine/settings/paths').data;
    this.tool = h.tool || require('../engine/plugs/abilities').tool;   // a tool's full path, by file name (enabled abilities)
    this.dir = this.data('cache'); this.pages = path.join(this.dir, 'pages');
    this.running = new Set();
  }
  jobs() {
    let list = null;
    try { list = JSON.parse(fs.readFileSync(this.data('prefetch.json'), 'utf8')); } catch {}
    return (Array.isArray(list) ? list : defaults(this.h.assistant)).filter((j) => j && /^[\w-]+$/.test(j.key || '') && /^[\w-]+\.py$/.test(j.tool || '')
      && (j.args || []).every((a) => SAFE.test(a)) && this.tool(j.tool));
  }
  job(key) { return this.jobs().find((j) => j.key === key) || null; }
  due(j, d = new Date(this.now())) {
    const [h0, h1] = j.hours || [0, 24], hr = d.getHours();
    if (hr < h0 || hr >= h1) return false;
    if (j.days === 'weekdays' && (d.getDay() === 0 || d.getDay() === 6)) return false;
    const c = this.read(j.key);
    return !c || this.now() - c.at >= (j.every || 30) * 60e3;
  }
  read(key) { try { return JSON.parse(fs.readFileSync(path.join(this.dir, key + '.json'), 'utf8')); } catch { return null; } }
  // Fresh enough to answer from (its ttl, in minutes), else null
  fresh(key) { const j = this.job(key), c = this.read(key); return j && c && this.now() - c.at < (j.ttl || 30) * 60e3 ? c : null; }
  run(j, cb = () => {}) {
    if (this.running.has(j.key)) return cb(new Error('already running'));
    this.running.add(j.key);
    fs.mkdirSync(this.pages, { recursive: true });
    execFile(this.h.py, [this.tool(j.tool), ...(j.args || [])], { timeout: 30000, windowsHide: true, env: { ...process.env, NOTSKYNET_DISPLAY_DIR: this.pages } }, (err, out) => {
      this.running.delete(j.key);
      if (err) { this.h.log(`prefetch ${j.key} failed: ${String(err.message).slice(0, 120)}`); return cb(err); }
      const e = { at: this.now(), out: String(out), say: spokenFrom(j.key, out), page: pageOf(out) };
      try { fs.writeFileSync(path.join(this.dir, j.key + '.json'), JSON.stringify(e)); } catch {}
      cb(null, e);
    });
  }
  tick() { for (const j of this.jobs()) if (this.due(j)) this.run(j); }
  // Show the cached page as if it was just made (the card appears next to the orb)
  show(e, displayDir) {
    if (!e || !e.page) return false;
    try { fs.copyFileSync(path.join(this.pages, e.page), path.join(displayDir, e.page)); return true; } catch { return false; }
  }
}

module.exports = { Prefetch, spokenFrom, pageOf, defaults };
