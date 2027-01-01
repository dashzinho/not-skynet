// The meter: how fast he answers and what each piece of work costs, one line per request (state/logs/meter.jsonl), so
// that both can be shown, budgeted and cut (engine/run/meter.py reads it; the nightly review too).
//
//   speed   from the moment their words are understood to his first word (the mind's own, not a "working on it"
//           said meanwhile): "asked" (the mind answered) or
//           "instant" (answered by the app itself, no model). For what the mind answered, the wait is kept in its
//           three parts, so that the slow one can be seen and cut: wait_ms (their words understood -> the request
//           leaves, with what was gathered for it), mind_ms (-> the mind's first words), voice_ms (-> his voice
//           is heard; until 23 Dec 2026, -> the line was handed to it). said_ms is all of it: what they really waited.
//   cost    what the turn read (tokens, every call re-reads the conversation) and, where the harness says so, what
//           it cost in dollars at list price, helpers included. By source: asked, scheduled (with its name), auto
//           (a homecoming, a briefing started by itself), worker (a job in a session of its own, mind/workers.js,
//           with `for`: the kind of request that set it going), lane (the small session of mind/lane.js:
//           one row for a stretch of its turns, `turns` of them; front in rows of before 31 Dec 2026 was another).
//           15 Dec 2026: `tokens` was one number, what was read at full price, what was read from the cache at a
//           tenth of it and what was written into the cache at more than full price all added up, and what he
//           wrote not counted at all. A row now also has them apart, where the harness says: input, cache_read,
//           cache_write, output. `tokens` stays what it was (the three that are read, added up), for every reader.
//
// The budget is for what he does unasked, never for what they ask: "dailyBudget" in the settings (dollars at list
// price a day for scheduled and automatic work; 0 = no limit). Left out, it is one and a half times the median of
// the last seven days, once four days are known. When today's unasked work has passed it, scheduled requests that
// are not marked "essential": true wait for tomorrow, and they are told once.
// Offers J.meter: { over(), today(), budget() }.
'use strict';
const fs = require('fs');

function dayOf(t) { const d = new Date(t * 1000 - 5 * 3600e3); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; }
// rows of the file -> { day: dollars of unasked work }
// (15 Dec 2026: a worker's row was no part of it, so a briefing started by itself and done by a worker cost the
// budget nothing. It counts, unless the worker was set going by a request of theirs (for: "asked"): the budget is
// for what he does unasked, never for what they ask. A row that does not say counts, as one started by himself.)
const unaskedRow = (r) => !!r && (r.src === 'scheduled' || r.src === 'auto' || (r.src === 'worker' && r.for !== 'asked'));
function unaskedByDay(rows) {
  const by = {};
  for (const r of rows) if (unaskedRow(r) && Number.isFinite(r.usd)) by[dayOf(r.t)] = (by[dayOf(r.t)] || 0) + r.usd;
  return by;
}
const PARTS = ['input', 'cache_read', 'cache_write', 'output'];
// the day's limit: the setting, or 1.5 x the median of the last seven other days (four needed), or none (0)
function budgetOf(setting, by, today) {
  const v = Number(setting);
  if (setting !== undefined && setting !== null && setting !== '' && Number.isFinite(v)) return Math.max(0, v);
  const days = Object.keys(by).filter((d) => d !== today).sort().slice(-7).map((d) => by[d]).sort((a, b) => a - b);
  if (days.length < 4) return 0;
  return Math.max(0.5, 1.5 * days[Math.floor(days.length / 2)]);
}

module.exports = function meter(J) {
  const FILE = J.P.data('meter.jsonl');
  let heardAt = 0, cur = null, held = null, lastTotal = 0, loose = 0, last = { src: 'auto', name: '' }, cache = { at: 0, rows: [] };
  function write(row) {
    try {
      try { if (fs.statSync(FILE).size > 600e3) { const all = fs.readFileSync(FILE, 'utf8'); fs.writeFileSync(FILE, all.slice(all.indexOf('\n', all.length - 400e3) + 1)); } } catch {}
      fs.appendFileSync(FILE, JSON.stringify(row) + '\n');
      cache.at = 0;
    } catch {}
  }
  function rows() {
    if (Date.now() - cache.at < 60e3) return cache.rows;
    let out = [];
    try { out = fs.readFileSync(FILE, 'utf8').split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l); } catch { return null; } }).filter(Boolean); } catch {}
    cache = { at: Date.now(), rows: out };
    return out;
  }
  J.on('heard', () => { heardAt = Date.now(); });
  J.on('session:start', () => { lastTotal = 0; });
  J.on('request', (r) => {
    const text = String((r && r.text) || ''), raw = String(r && r.raw !== undefined ? r.raw : text);
    const sched = /\[Scheduled task "([^"]+)"/.exec(text);
    // theirs when the request itself is their words (spoken, typed or tapped); his own start with a bracketed note
    const asked = !sched && !(r && r.quiet) && !/^\s*\[/.test(raw);
    const spoken = asked && heardAt && Date.now() - heardAt < 20e3;
    flush();
    cur = { t: Math.round(Date.now() / 1000), src: sched || (r && r.quiet) ? 'scheduled' : asked ? 'asked' : 'auto', name: sched ? sched[1] : '', from: spoken ? heardAt : Date.now(), sent: Date.now(), timed: !!spoken, first: 0, said: 0, calls: 0, tokens: 0, usd: null, parts: null };
    heardAt = 0;
  });
  // his first word is the mind's own (a "working on it" said by the app while they wait is not an answer)
  J.on('reply', () => { if (cur && !cur.first) cur.first = Date.now(); });
  J.on('speech:sound', () => {
    // his voice starts on the mind's own words: the end of the wait (also for an answer whose turn has just ended)
    if (cur && cur.first && !cur.said) { cur.said = Date.now(); return; }
    if (held && held.c.first && !held.c.said) { held.c.said = Date.now(); flush(); return; }
    if (cur) return;
    // no request went to the mind: the app answered by itself
    if (heardAt && Date.now() - heardAt < 10e3) { write({ t: Math.round(Date.now() / 1000), src: 'instant', first_ms: Date.now() - heardAt }); heardAt = 0; }
  });
  J.on('harness', (ev) => {
    if (!ev) return;
    if (ev.k === 'usage' && cur) {
      cur.calls++; cur.tokens += ev.tokens || 0;
      if (PARTS.some((k) => Number.isFinite(ev[k]))) { cur.parts = cur.parts || { input: 0, cache_read: 0, cache_write: 0, output: 0 }; for (const k of PARTS) cur.parts[k] += ev[k] || 0; }
    }
    // (what the turn wrote, as its steps' ends say it: a step is reported with the count of its first moment)
    if (ev.k === 'cost' && cur && Number.isFinite(ev.output)) cur.wrote = ev.output;
    // the harness's own figure for the turn, helpers included (a running total per session, or the turn's own)
    if (ev.k === 'cost' && Number.isFinite(ev.usd)) {
      const turn = ev.total ? (ev.usd >= lastTotal ? ev.usd - lastTotal : ev.usd) : ev.usd;
      if (ev.total) lastTotal = ev.usd;
      if (cur) cur.usd = (cur.usd || 0) + turn;
      else loose += turn;                                        // a turn nobody started (a helper reporting back): billed to what ran last
    }
  });
  J.on('turn:end', () => {
    if (!cur) {
      if (loose > 0.0005) write({ t: Math.round(Date.now() / 1000), src: last.src, ...(last.name ? { name: last.name } : {}), total_ms: 0, calls: 0, tokens: 0, usd: Math.round(loose * 1e4) / 1e4, late: true });
      loose = 0;
      return;
    }
    const c = cur; cur = null;
    last = { src: c.src, name: c.name };
    if (loose > 0) { c.usd = (c.usd || 0) + loose; loose = 0; }
    c.total = Date.now() - c.from;
    // a short answer ends its turn before his voice has started: the row waits a few seconds for that moment
    held = { c, timer: setTimeout(flush, 12000) };
    if (held.timer.unref) held.timer.unref();
    if (!(c.first && c.src === 'asked' && c.timed) || c.said) flush();
  });
  function flush() {
    if (!held) return;
    const c = held.c; clearTimeout(held.timer); held = null;
    const row = { t: c.t, src: c.src, total_ms: c.total, calls: c.calls, tokens: c.tokens };
    if (c.parts) { for (const k of PARTS) row[k] = c.parts[k]; if (c.wrote > row.output) row.output = c.wrote; }
    if (c.name) row.name = c.name;
    if (c.first && c.src === 'asked' && c.timed) {                // (only what was spoken has a moment their words ended)
      row.first_ms = c.first - c.from;
      row.wait_ms = Math.max(0, c.sent - c.from); row.mind_ms = Math.max(0, c.first - c.sent);
      if (c.said) { row.voice_ms = Math.max(0, c.said - c.first); row.said_ms = c.said - c.from; }
    }
    if (c.usd !== null) row.usd = Math.round(c.usd * 1e4) / 1e4;
    if (c.calls || c.usd !== null) write(row);
  }

  function today() { const by = unaskedByDay(rows()); return by[dayOf(Date.now() / 1000)] || 0; }
  function budget() { return budgetOf(J.settings.dailyBudget, unaskedByDay(rows()), dayOf(Date.now() / 1000)); }
  let toldDay = '';
  // is today's unasked work over its budget (told once a day, by whoever asks first)
  function over() {
    const b = budget();
    if (!b) return false;
    const spent = today();
    if (spent < b) return false;
    const d = dayOf(Date.now() / 1000);
    if (toldDay !== d) { toldDay = d; J.log(`meter: today's unasked work is at $${spent.toFixed(2)}, over its budget of $${b.toFixed(2)}: what is not essential waits for tomorrow`); }
    return true;
  }
  // what kind of request is being answered now, or was last: asked | scheduled | auto (for work it sets going)
  const source = () => (cur ? cur.src : held ? held.c.src : last.src);
  J.meter = { over, today, budget, rows, source, record: (row) => { if (row && row.t && row.src) write(row); } };
};
Object.assign(module.exports, { unaskedByDay, unaskedRow, budgetOf, dayOf });
