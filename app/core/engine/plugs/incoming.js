// What comes in from their accounts, read in one place (29 Dec 2026: the wiki listed the calendar at night, the daily
// round listed it again in the morning and in the evening, and each had a way of its own to it). The core reads, by code and
// not as an AI tells it, and keeps what it read here for a while, in memory only:
//   - the wiki's program asks for it (app/core/memory/learn/worker.py, shared) and takes out what is private before an AI sees any of it;
//   - the calendar is put at hand for "what's on today?", the routines and the reminders before an event (features/presence/agenda.py).
// What they switched off (Settings) is read for nobody. Three things and no more: the main calendar, the conversations they
// wrote in themselves, and what came in lately (inbox: for the catch-up alone, features/presence/catchup.js; the wiki's
// program does not get it); whoever asks cannot name another tool or other words for it.
// Offers J.incoming = { get(what, within), key }. Routes: /calendar (reads it if need be, says only that it is there) and
// /incoming (what was read; for the wiki's program, with the key it finds in its settings).
'use strict';
const path = require('path'), crypto = require('crypto');
const { spawn } = require('child_process');

const HOUR = 3600e3, KEEP = 4 * HOUR, BEHIND = 14, AHEAD = 8;
const WHAT = { calendar: 'claude_ai_Google_Calendar', mail: 'claude_ai_Gmail', inbox: 'claude_ai_Gmail', others: '' };        // (others: what they connected themselves, the ability connect: no connector's)

// the events that stand on one of those days, with a start (a cancelled one has none)
function near(events, now = new Date()) {
  const day = (n) => new Date(now.getFullYear(), now.getMonth(), now.getDate() + n), at = (t) => (!t ? NaN : t.dateTime ? Date.parse(t.dateTime) : t.date ? new Date(`${t.date}T00:00:00`).getTime() : NaN);
  const first = day(-BEHIND), last = day(AHEAD + 1);
  return { first, last: day(AHEAD), events: (events || []).filter((e) => e && e.status !== 'cancelled' && at(e.start) < last && !((at(e.end) || at(e.start)) < first)) };
}
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

module.exports = function incoming(J) {
  const key = crypto.randomBytes(24).toString('hex'), kept = {}, going = {};
  let changed = 0;                                             // his own changes to the calendar: a reading one of them overtook is not kept
  function run(args, input, ms) {
    return new Promise((res) => {
      let out = '', p;
      const env = { ...process.env, PYTHONUTF8: '1', BRAIN_DIRECT: '1', ...(J.P.KNOWLEDGE && J.P.SHARED ? { BRAIN_HOME: J.P.KNOWLEDGE } : {}) };
      try { p = spawn(J.P.PY, args, { cwd: J.P.ROOT, windowsHide: true, env, stdio: ['pipe', 'pipe', 'ignore'] }); } catch { res(''); return; }
      const late = setTimeout(() => p.kill(), ms);
      p.stdout.setEncoding('utf8'); p.stdout.on('data', (d) => { out += d; }); p.stdin.on('error', () => {});
      p.on('error', () => { clearTimeout(late); res(''); }); p.on('close', () => { clearTimeout(late); res(out); });
      p.stdin.end(input);
    });
  }
  const off = (what) => { try { return !!J.accountsOff && J.accountsOff().includes(WHAT[what]); } catch { return true; } };        // (not known: not read)
  async function read(what) {
    const t0 = Date.now(), n = changed; let r = null;
    try { r = JSON.parse(await run([path.join(J.P.PLUGS, 'incoming.py')], JSON.stringify({ what }), what === 'mail' ? 15 * 60e3 : what === 'inbox' || what === 'others' ? 65e3 : 4 * 60e3)); } catch {}
    if (!r || !r.ok) { J.log(`incoming: ${what} could not be read (${(r && r.why) || 'no answer'})`); return { ok: false, why: (r && r.why) || 'no answer' }; }
    if (off(what)) return { ok: false, why: 'it is switched off' };         // (switched off meanwhile)
    if (what === 'calendar' && n !== changed) return read(what);
    kept[what] = { at: Date.now(), data: r.data };
    J.log(`incoming: ${what} read, ${r.data.length || (r.data.threads || []).length} things, ${Math.round((Date.now() - t0) / 1000)} s`);
    if (what === 'calendar') {
      const n = near(r.data), said = await run([path.join(J.P.PRESENCE, 'agenda.py'), 'set', '--from', iso(n.first), '--through', iso(n.last)], JSON.stringify(n.events), 30e3);
      if (!/^kept:/m.test(said)) { J.log(`incoming: the days ahead were not put at hand: ${said.trim().slice(0, 160)}`); kept[what].aside = true; }
    }
    return { ok: true, ...kept[what] };
  }
  // within: how old it may be, in ms. Asked for twice at once, it is read once.
  async function get(what, within = KEEP) {
    if (!(what in WHAT)) return { ok: false, why: 'there is no such thing to read' };
    if (off(what)) { delete kept[what]; return { ok: false, why: 'it is switched off' }; }
    const k = kept[what];
    if (k && Date.now() - k.at < within && new Date(k.at).getDate() === new Date().getDate()) return { ok: true, ...k };
    if (!going[what]) going[what] = read(what).finally(() => { delete going[what]; });
    return going[what];
  }
  setInterval(() => { for (const w of Object.keys(kept)) if (Date.now() - kept[w].at > KEEP) delete kept[w]; }, 10 * 60e3).unref?.();
  // he changed something there himself: what was read is not true any more
  J.on('harness', (ev) => { if (/calendar.*__(?:create|update|delete|respond|move|quick)/i.test(String(ev.name || ''))) { changed++; delete kept.calendar; } });
  const answer = (res, o) => { if (!res.writableEnded) res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' }).end(JSON.stringify(o)); };
  J.route('/calendar', async (req, res, url) => {
    const within = Number(url && url.searchParams.get('within')), r = await get('calendar', within >= 0 && within <= 14400 ? within * 1000 : KEEP);
    answer(res, r.ok ? { ok: !r.aside, at: r.at / 1000, ...(r.aside ? { why: 'it could not be put at hand' } : {}) } : r);
  });
  J.route('/incoming', (req, res) => {
    const said = Buffer.from(String(req.headers['x-brain-key'] || '')), mine = Buffer.from(key);
    if (req.method !== 'POST' || said.length !== mine.length || !crypto.timingSafeEqual(said, mine)) { res.writeHead(403).end('Forbidden'); return; }
    J.readBody(req, async (m) => { const r = m && /^(?:inbox|others)$/.test(m.what) ? { ok: false, why: 'there is no such thing to read' } : await get(m && m.what); answer(res, r.ok ? { ok: true, data: r.data } : r); });
  });
  J.incoming = { get, key };
};
Object.assign(module.exports, { near, iso, WHAT });
