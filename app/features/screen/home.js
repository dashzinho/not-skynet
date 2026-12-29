// What stands beside the brain when they ask for it (25 Dec 2026: at rest there is only the brain), when nothing is
// being shown: the weather, the next reminders, what is playing, the markets. All from what Assistant already has (the
// prefetch cache, the reminders file, the window he is in), no model call. The stage asks /stagehome once a minute
// while its canvas is empty.
'use strict';
const fs = require('fs');
const SOON = 1800;                      // seconds: what comes up within them is shown without being asked for

module.exports = function home(J) {
  const read = (f) => { try { return JSON.parse(fs.readFileSync(J.P.data(f), 'utf8')); } catch { return null; } };
  const hm = (d) => d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });

  function weather() {
    const c = J.prefetch && J.prefetch.read ? J.prefetch.read('weather') : null;
    if (!c || Date.now() - c.at > 4 * 3600e3) return null;
    const first = String(c.out || '').split(/\r?\n/)[0];
    const m = /^(-?\d+)°\s*and\s*([^,.]+?)(?:\s+in\s+([^,.]+))?[,.]/i.exec(first);
    const today = (/Today:\s*([^;]+)/.exec(c.out || '') || [])[1] || '';
    return m ? { now: `${m[1]}°`, sky: m[2], where: m[3] || '', today: today.replace(/\.$/, '') } : { now: '', sky: first.slice(0, 60), where: '', today: '' };
  }
  function reminders() {
    const list = read('reminders.json') || [], now = Date.now() / 1000;
    return list.filter((r) => r && r.due > now && r.due - now < 36 * 3600).sort((a, b) => a.due - b.due).slice(0, 3)
      .map((r) => { const d = new Date(r.due * 1000); const same = d.toDateString() === new Date().toDateString(); return { when: `${same ? '' : d.toLocaleDateString('en-GB', { weekday: 'short' }) + ' '}${hm(d)}`, text: String(r.text).slice(0, 70), soon: r.due - now < SOON }; });
  }
  function playing() {
    // the music app's window title is "Artist - Song" while it plays (from the activity log, the last few minutes)
    try {
      // only the end of the log (it grows all day: reading all of it each minute cost more and more)
      const fd = fs.openSync(J.P.data('activity.jsonl'), 'r'), size = fs.fstatSync(fd).size, n = Math.min(size, 32768);
      const b = Buffer.alloc(n); fs.readSync(fd, b, 0, n, size - n); fs.closeSync(fd);
      const lines = b.toString('utf8').trim().split('\n').slice(n < size ? 1 : 0).slice(-120).reverse();   // the first may be cut
      for (const l of lines) {
        const a = JSON.parse(l);
        if (Date.now() / 1000 - a.t > 900) break;
        if (/^spotify$/i.test(a.app || '') && / - /.test(a.title || '') && !/^spotify/i.test(a.title)) { const [artist, ...song] = a.title.split(' - '); return { artist: artist.slice(0, 40), song: song.join(' - ').slice(0, 60) }; }
      }
    } catch {}
    return null;
  }
  function markets() {
    const c = J.prefetch && J.prefetch.read ? J.prefetch.read('markets') : null;
    if (!c || Date.now() - c.at > 20 * 3600e3) return null;
    // (up to four: a watchlist may add crypto, e.g. "Bitcoin USD $43,909 (-1.2%)")
    return String(c.say || '').split(/;\s*/).slice(0, 4).map((s) => { const m = /^(.+?)\s+(\$?[\d,.]+)\s+\(([-+]?[\d.]+%)\)/.exec(s.trim()); return m ? { name: m[1].replace('Composite', '').replace(/\s+USD$/, '').trim(), value: m[2], change: m[3] } : null; }).filter(Boolean);
  }
  // Cards of their own (5 Dec 2026): a prefetch job with "home": "<title>" (and optional "cols": [...]) is shown as a
  // card, one row per output line, cells split by " | ". So an ability can put its own box on the home screen.
  function cards() {
    const jobs = J.prefetch && J.prefetch.jobs ? J.prefetch.jobs() : [];
    return jobs.filter((j) => typeof j.home === 'string' && j.home).map((j) => {
      const c = J.prefetch.read(j.key);
      if (!c || Date.now() - c.at > Math.max(3 * (j.every || 30), 60) * 60e3) return null;
      const rows = String(c.out || '').split(/\r?\n/).map((l) => l.trim()).filter((l) => l && !/^Display page written/i.test(l)).slice(0, 6)
        .map((l) => l.split(/\s+\|\s+/).slice(0, 8).map((x) => x.slice(0, 40)));
      const cols = Array.isArray(j.cols) ? j.cols.slice(0, 8).map((x) => String(x).slice(0, 20)) : null;
      return rows.length ? { title: j.home.slice(0, 40), cols, rows } : null;
    }).filter(Boolean).slice(0, 3);
  }
  // ---- the living part (1 Dec 2026: "a status board instead of just the orb"): what needs them, what he is doing,
  // what he keeps an eye on, what comes next. All from his own files and state, no model call. ----
  const readAt = (p) => { try { return JSON.parse(fs.readFileSync(p, 'utf8').replace(/^\uFEFF/, '')); } catch { return null; } };
  function needsYou() {
    const out = [];
    const ask = J.pendingAsk && J.pendingAsk();
    if (ask && (ask.text || ask.what)) out.push({ text: String(ask.text || ask.what).replace(/^(.{109}).{2,}$/s, '$1…'), tag: 'your yes' });
    for (const m of (J.missions ? J.missions.open() : [])) if (m.status === 'waiting' && m.question) out.push({ text: String(m.question).slice(0, 110), tag: 'mission' });
    const th = (readAt(J.P.data('tracking', 'threads.json')) || []).filter((e) => e && !e.closed);
    for (const e of th.filter((x) => x.kind === 'asked').slice(0, 2)) out.push({ text: String(e.text).slice(0, 110), tag: 'I asked', loose: true });
    for (const e of th.filter((x) => x.kind === 'theirs').slice(0, 2)) out.push({ text: String(e.text).slice(0, 110), tag: 'you said', loose: true });
    return out.slice(0, 4);
  }
  function doing() {
    const out = [];
    for (const m of (J.missions ? J.missions.open() : [])) {
      if (m.status !== 'running') continue;
      const done = m.steps.filter((s) => s.state === 'done' || s.state === 'skipped').length;
      const cur = m.steps.find((s) => s.state === 'doing') || m.steps.find((s) => s.state === 'todo');
      out.push({ text: String(m.goal).slice(0, 70), note: `${done} of ${m.steps.length}${cur ? `: ${String(cur.text).slice(0, 60)}` : ''}` });
    }
    for (const h of (J.helpers ? J.helpers.active() : [])) out.push({ text: String(h.what || 'Background work').slice(0, 70), note: String(h.step || (h.state === 'quiet' ? 'quiet for a while' : 'working')).slice(0, 70) });
    if (J.s.thinking && !out.length) out.push({ text: 'Your request', note: 'working on it' });
    // his own plan for them (mind/agenda.py): what he is on, and what he will do unless told no
    for (const e of (J.missions && J.missions.plan ? J.missions.plan() : [])) {
      if (e.status === 'intended') { const t = new Date(e.at * 1000); out.push({ text: String(e.what).slice(0, 70), note: `unless you say no, ${t.toDateString() === new Date().toDateString() ? 'today' : t.toLocaleDateString('en-GB', { weekday: 'short' })} at ${hm(t)}` }); }
      else out.push({ text: String(e.what).slice(0, 70), note: e.why ? `for: ${String(e.why).slice(0, 50)}` : 'on my list' });
    }
    return out.slice(0, 5);
  }
  function watching() {
    const out = [];
    for (const w of (read('watches.json') || [])) if (w && w.name) out.push({ text: String(w.name).slice(0, 60), note: 'until it happens' });
    // the next things on his own schedule today
    try {
      const S = require('../../core/engine/run/schedule');
      const [list] = S.read(J.P.data('schedule.json')), now = new Date(), mins = now.getHours() * 60 + now.getMinutes();
      const due = list.map((e) => ({ e, d: S.dueToday(e, now) })).filter((x) => x.d && x.d.due > mins && !/^WhatsApp msg-/.test(x.e.name)).sort((a, b) => a.d.due - b.d.due).slice(0, 3);
      for (const x of due) out.push({ text: String(x.e.name).slice(0, 60), note: `at ${x.e.at}` });
    } catch {}
    const checks = J.abilities.nudges ? J.abilities.nudges().length : 0;
    return { items: out.slice(0, 5), checks };
  }
  function ahead() {
    const now = Date.now() / 1000;
    const dl = (read('deadlines.json') || []).filter((d) => d && d.due > now && d.due - now < 36 * 3600).sort((a, b) => a.due - b.due).slice(0, 3)
      .map((d) => { const t = new Date(d.due * 1000), same = t.toDateString() === new Date().toDateString(); return { when: `${same ? '' : t.toLocaleDateString('en-GB', { weekday: 'short' }) + ' '}${hm(t)}`, text: String(d.text || '').slice(0, 70), soon: d.due - now < SOON }; });
    return dl;
  }
  function homeState() {
    const safe = (fn, d) => { try { return fn(); } catch { return d; } };       // (one part that cannot be read never empties the board)
    const out = { needs: safe(needsYou, []), doing: safe(doing, []), watching: safe(watching, { items: [], checks: 0 }), ahead: safe(ahead, []),
      weather: weather(), reminders: reminders(), playing: playing(), markets: markets(), cards: safe(cards, []), muted: safe(() => !!(J.isMuted && J.isMuted()), false) };
    return out;
  }
  J.route('/stagehome', (req, res) => res.writeHead(200, { 'Content-Type': 'application/json' }).end(JSON.stringify(homeState())));
  J.home = { state: homeState };
};
