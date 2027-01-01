// His helpers: the agents his session starts for long jobs ("I'll pull a year of weather history for all six cities,
// it'll take a few minutes"). 22 Nov 2026: he said he would do something, and nobody could tell whether he was actually
// doing it or had died. They ran out of sight, so now each one is followed from its own transcript (the harness writes one per
// helper next to the session's): what it is doing right now, for how long, and whether it finished, went quiet or died.
//   - the orb's job ring is on while one works (screen/desktop.js)
//   - "are you still working on it?", "is it done?", "what are you doing?": answered here, with a floater of what each one
//     is doing, live
//   - his prompt gets one bracket line while one is working, so he never pretends ("still on it, it's reading the news")
//   - state/live/helpers.json for status.py ("what's running?") and for helperctl.py, his own look inside one: its last
//     steps with what each returned (so that he can steer them and is not running blindly)
// A helper lives inside the session that started it. 24 Nov 2026: a session refresh a minute after a helper started
// killed it; for twenty minutes it was still called "working" and he was told "it's running tests now". So a helper
// whose session ended is stopped, said so with his next request, and no session is refreshed while one works
// (memory/record/index.js).
// Offers J.helpers: { list(), active(), say(), show() }.
'use strict';
const fs = require('fs');
const path = require('path');

const QUIET_MS = 4 * 60e3;          // no sign of life for this long: "gone quiet" (a long step, or stuck)
const DEAD_MS = 25 * 60e3;          // this long: taken as stopped
const KEEP_DONE_MS = 15 * 60e3;     // a finished one is still mentioned for a while ("it finished five minutes ago")

module.exports = function helpers(J) {
  const L = J.L;
  const known = new Map();          // id -> { id, what, started, lastAt, state, step, steps, summary, file }
  const file = J.P.data('helpers.json');
  const lost = [];                  // helpers that ended with their session, not yet told to the mind
  const CTL = J.P.fwd(path.join(J.P.ROOT, 'app', 'core', 'mind', 'helperctl.py'));

  function dir() {
    const t = J.harness && typeof J.harness.transcript === 'function' ? J.harness.transcript() : null;
    return t ? path.join(t.replace(/\.jsonl$/i, ''), 'subagents') : null;
  }
  // the end of a helper's transcript: its last step, or its final report
  function tail(f) {
    let fd = null;
    try {
      const st = fs.statSync(f), n = Math.min(st.size, 160 * 1024), buf = Buffer.alloc(n);
      fd = fs.openSync(f, 'r'); fs.readSync(fd, buf, 0, n, st.size - n);
      const lines = buf.toString('utf8').split('\n').filter(Boolean).reverse();
      let end = null;                // its last words; a report it handed over just before them is the report
      for (const l of lines) {
        let o; try { o = JSON.parse(l); } catch { continue; }
        const m = o.message || {};
        if (end && o.type === 'user' && !(Array.isArray(m.content) && m.content.some((x) => x.type === 'tool_result'))) return end;
        if (o.type !== 'assistant' || !Array.isArray(m.content)) continue;
        const tool = m.content.filter((x) => x.type === 'tool_use').pop();
        // (a harness can have a helper hand its report over with a tool: that is its end, too)
        if (tool && tool.name === 'SubagentHandback' && tool.input && tool.input.message) return { kind: 'done', text: String(tool.input.message), at: Date.parse(o.timestamp) || st.mtimeMs };
        if (end) { if (tool) return end; continue; }
        if (tool) return { kind: 'tool', name: tool.name, input: tool.input || {}, at: Date.parse(o.timestamp) || st.mtimeMs };
        const text = m.content.filter((x) => x.type === 'text').map((x) => x.text).join(' ').trim();
        // its last words only when its turn ended there: a line said between two steps ("Let me check the logs
        // first.") is not the end (25 Nov 2026 review: two in three such lines were followed by more work)
        if (text && m.stop_reason !== 'end_turn') return { kind: 'talk', text, at: Date.parse(o.timestamp) || st.mtimeMs };
        if (text) end = { kind: 'done', text, at: Date.parse(o.timestamp) || st.mtimeMs };
      }
      return end;
    } catch {} finally { if (fd !== null) try { fs.closeSync(fd); } catch {} }
    return null;
  }
  const firstSentence = (t) => String(t || '').replace(/[#*_`>|]/g, '').replace(/\s+/g, ' ').trim().split(/(?<=[.!?])\s/)[0].slice(0, 160);

  let lastDir = null;               // where the session's helpers write (kept while the session is being replaced)
  // written when something changed, and every half minute as a sign of life (it was rewritten every four seconds,
  // twenty thousand times a day with nothing running)
  let wroteKey = '', wroteAt = 0;
  const persist = (now) => {
    const l = list(), key = JSON.stringify(l.map((h) => [h.id, h.state, h.step, h.summary, h.what]));
    if (key === wroteKey && now - wroteAt < 30e3) return;
    wroteKey = key; wroteAt = now;
    try { fs.writeFileSync(file, JSON.stringify({ at: now / 1000, helpers: l })); } catch {}
  };
  // The app was restarted (or fell over) with helpers at work: they lived in the session that ended with it. Nobody
  // said so: the search was simply gone. They are told with his next request, like those lost to a session restart.
  try {
    const d = JSON.parse(fs.readFileSync(file, 'utf8'));
    if (Date.now() / 1000 - (d.at || 0) < 6 * 3600) for (const h of d.helpers || []) {
      if (h && (h.state === 'working' || h.state === 'quiet') && h.what) { lost.push({ what: String(h.what), started: h.started || 0, lastAt: h.lastAt || 0 }); J.log(`helper lost with the app's restart, unfinished: ${h.what}`); }
    }
  } catch {}
  // what changed by itself and the mind has not been told: one that stalled, one that was stopped
  const news = [];
  function scan() {
    const d = dir() || lastDir;
    const now = Date.now();
    let files = [];
    if (d) { lastDir = d; try { files = fs.readdirSync(d).filter((f) => /^agent-.*\.jsonl$/.test(f)); } catch {} }
    for (const f of files) {
      const id = f.replace(/^agent-|\.jsonl$/g, ''), p = path.join(d, f);
      let st; try { st = fs.statSync(p); } catch { continue; }
      if (now - st.mtimeMs > 6 * 3600e3 && !known.has(id)) continue;            // an old one from before
      let h = known.get(id);
      if (!h) {
        let meta = {}; try { meta = JSON.parse(fs.readFileSync(path.join(d, `agent-${id}.meta.json`), 'utf8')); } catch {}
        h = { id, what: String(meta.description || 'a background job'), background: meta.requestShape === 'background', started: st.birthtimeMs || st.mtimeMs, lastAt: 0, state: 'working', step: '', steps: [], summary: '', file: p };
        known.set(id, h);
        J.log(`helper started: ${h.what}`);
        J.emit('helper', { ...h, event: 'start' });
      }
      if (!h.named && now - h.started < 120e3) {             // (its description is written a moment after its first line)
        try { const meta = JSON.parse(fs.readFileSync(path.join(d, `agent-${id}.meta.json`), 'utf8')); h.named = true; if (meta.description) h.what = String(meta.description); h.background = meta.requestShape === 'background'; } catch {}
      }
      if (st.mtimeMs === h.lastAt && st.size === h.size) continue;               // nothing new written: its age is judged below
      h.lastAt = st.mtimeMs; h.size = st.size;             // (two lines within one tick of the clock have the same time)
      const t = tail(p);
      const was = h.state;
      if (t && t.kind === 'done') { h.state = 'done'; h.summary = firstSentence(t.text); h.step = ''; }
      else {
        if (t && t.kind === 'tool') {
          // its own words for the step when it gave them (a command's description: "Fetch a year of Oslo weather")
          const s = (typeof t.input.description === 'string' && t.input.description.length < 90 && t.name !== 'Agent' ? t.input.description : '') || L.statusOf(t.name, t.input) || t.name;
          if (s && s !== h.step && !/^getting ready$/i.test(s)) { h.step = s; h.steps = h.steps.concat({ t: s, at: t.at }).slice(-6); }
        }
        // its own progress line between two steps ("Fares for March are in, checking April."): that is the step,
        // in its words (every brief asks for one; they were thrown away and a raw tool label shown instead)
        else if (t && t.kind === 'talk' && t.text.length <= 140) {
          const s = firstSentence(t.text);
          if (s && s !== h.step) { h.step = s; h.steps = h.steps.concat({ t: s, at: t.at }).slice(-6); }
        }
        // it wrote something: it is alive (again). (Not the last lines of one he has just stopped: "I'm still on the hotel search", minutes after "stopped")
        if (h.ended !== 'session' && !(h.ended === 'by him' && now - (h.stoppedAt || 0) < 20e3)) { h.state = 'working'; if (h.ended === 'by him') h.ended = ''; }
      }
      // (sent back with a word, it can be done again before it was seen at work: a new report, and nothing else changed)
      if (t && t.kind === 'done' && was === 'done' && t.at !== h.doneAt) J.emit('helper', { ...h, event: 'again', text: t.text });
      if (t && t.kind === 'done') h.doneAt = t.at;
      if (h.state !== was) changedState(h, t && t.kind === 'done' ? t.text : '');      // (whole, for the record: helpers.json keeps a sentence)
    }
    // Age, for every helper still counted as alive, whether or not its file was seen this time. (A quiet one used
    // to be skipped here and stayed "quiet" for six hours, holding back the session refresh and the nightly upkeep.)
    for (const h of known.values()) {
      if (h.command || (h.state !== 'working' && h.state !== 'quiet')) continue;          // (a command's end is told, however long it is silent)
      const s = now - h.lastAt > DEAD_MS ? 'stopped' : now - h.lastAt > QUIET_MS ? 'quiet' : 'working';
      if (s !== h.state) {
        h.state = s; changedState(h);
        if (s === 'stopped' && !h.ended) { h.ended = 'stalled'; news.push(`"${h.what}" has written nothing for ${mins(now - h.lastAt)} and is taken as stopped, unfinished: say so when it fits, and offer to start it again`); }
      }
    }
    for (const [id, h] of known) if (h.state !== 'working' && now - h.lastAt > 6 * 3600e3) known.delete(id);
    persist(now);
  }
  function changedState(h, text = '') {
    J.log(`helper ${h.state}: ${h.what}${h.state === 'done' && h.summary ? ` (${h.summary.slice(0, 80)})` : ''}`);
    J.emit('helper', { ...h, event: h.state, text });
  }
  setInterval(scan, 4000);
  // (its own words for it when it gave them; the command itself is nobody's name for anything. 27 Dec 2026: "the cd C:/... is ready")
  const CODE = /[\\$;|&<>=]|[a-z]:\/|\/\w+\/|\.(?:py|js|ps1|sh|exe)\b/i;
  const worded = (w) => (w && !CODE.test(w) ? w : '');
  // a command that takes long, gone on in the background (claude-code/stream.js): one more of what is running
  J.on('harness', (ev) => {
    if (ev.k !== 'task') return;
    const now = Date.now(), h = known.get(ev.id) || { id: ev.id, what: worded(ev.what) || 'a long command', command: true, background: true, started: now, step: '', steps: [], summary: '', file: '' }, was = h.state;
    if (h.ended) return;                                       // (stopped by him, or gone with its session: said already)
    Object.assign(h, { state: ev.state, lastAt: now }, ev.state === 'stopped' ? { ended: 'failed' } : {});
    known.set(ev.id, h); persist(now);
    // (told like a helper's start and end: the report of one that a scheduled task began is held to that task's rule, mind/replies.js)
    if (h.state !== was) { J.log(`command in the background ${h.state}: ${ev.what || h.what}`); J.emit('helper', { ...h, event: ev.state === 'working' ? 'start' : h.state, text: '' }); }
  });
  // he stopped one himself (TaskStop with its id): it is stopped now, not "working" for another twenty-five minutes
  J.on('harness', (ev) => {
    if (ev.k !== 'tool' || !/^(?:TaskStop|KillShell|KillBash)$/.test(ev.name || '')) return;
    const inp = JSON.stringify(ev.input || {});
    for (const h of known.values()) {
      if ((h.state === 'working' || h.state === 'quiet') && inp.includes(h.id)) { h.state = 'stopped'; h.ended = 'by him'; h.lastAt = h.stoppedAt = Date.now(); changedState(h); persist(Date.now()); }
    }
  });
  // the session ended (a restart, a refresh, a crash): what it had started ended with it
  J.on('session:lost', () => {
    try { scan(); } catch {}
    for (const h of known.values()) {
      if (h.state !== 'working' && h.state !== 'quiet') continue;
      h.state = 'stopped'; h.ended = 'session';
      lost.push(h);
      J.log(`helper stopped with its session, unfinished: ${h.what}`);
      J.emit('helper', { ...h, event: 'stopped' });
    }
    persist(Date.now());
  });
  J.on('session:start', () => { lastDir = null; });          // the new session's helpers are its own

  const list = () => [...known.values()].filter((h) => h.state !== 'done' || Date.now() - h.lastAt < KEEP_DONE_MS).sort((a, b) => a.started - b.started);
  const active = () => list().filter((h) => h.state === 'working' || h.state === 'quiet');
  const mins = (ms) => { const m = Math.round(ms / 60e3); return m < 1 ? 'under a minute' : m === 1 ? 'a minute' : `${m} minutes`; };
  const lower = (s) => String(s || '').replace(/^./, (c) => c.toLowerCase());

  // said like a person: what it is, how long, what it is doing right now
  function say() {
    const hs = list();
    const now = Date.now();
    // a routine running beside the conversation (mind/side.js) is work in the background too
    const sd = J.side && typeof J.side.active === 'function' && J.side.active();
    const wk = J.workers && typeof J.workers.say === 'function' ? J.workers.say() : '';
    let beside = [sd ? `My ${lower(sd.name)} routine is running, ${mins(now - sd.since)} in.` : '', wk].filter(Boolean).join(' ');
    // what the answer in progress is at, in its own words (26 Dec 2026: asked for the status in the middle of a long
    // step he said "Noted", and then nothing)
    const at = J.turn && J.turn.currentTool && J.turn.currentTool(), st = at && L.statusOf(at.name, at.input);
    if (st) beside = `Right now: ${lower(st).replace(/[.!?]+$/, '')}, ${mins(now - at.at)} so far.${beside ? ` ${beside}` : ''}`;
    if (!hs.length) return beside || "Nothing's running in the background right now.";
    if (beside) return `${beside} ${sayOf(hs, now)}`;
    return sayOf(hs, now);
  }
  function sayOf(hs, now) {
    const asked = [];
    // (the two newest when there are many: "and three more", not a minute of status)
    const more = hs.length > 3 ? hs.length - 2 : 0;
    if (more) hs = hs.slice().sort((a, b) => (a.state === 'working' ? 0 : 1) - (b.state === 'working' ? 0 : 1) || b.lastAt - a.lastAt).slice(0, 2);
    // (what is finished and waiting is said last: its question follows it)
    hs = hs.slice().sort((a, b) => (a.state === 'done' ? 1 : 0) - (b.state === 'done' ? 1 : 0));
    const out = hs.map((h) => {
      const name = lower(h.what);
      if (h.state === 'done') {
        const q = J.tray && J.tray.of ? J.tray.of(h.id) : null;
        if (q) { asked.push(q.id); return `The ${name} is finished and waiting for you.`; }
        return `The ${name} finished ${mins(now - h.lastAt)} ago.`;
      }
      if (h.command && h.ended === 'failed') return `One command did not finish, ${mins(now - h.lastAt)} ago: ${name}.`;
      if (h.command && h.state === 'working') return `In the background: ${name}, ${mins(now - h.started)} so far.`;
      if (h.state === 'stopped' && h.ended === 'by him') return `I stopped the ${name} ${mins(now - h.lastAt)} ago.`;
      if (h.state === 'stopped' && h.ended === 'session') return `The ${name} was cut off ${mins(now - h.lastAt)} ago when my session restarted, so it is not finished. Want me to start it again?`;
      if (h.state === 'stopped') return `The ${name} seems to have stopped: nothing from it for ${mins(now - h.lastAt)}. Want me to restart it?`;
      if (h.state === 'quiet') return `I'm still on the ${name}, ${mins(now - h.started)} in, but it's been quiet for ${mins(now - h.lastAt)}${h.step ? `, on ${lower(h.step)}` : ''}. Probably a long step; I'll keep an eye on it.`;
      return `Yes, I'm on the ${name}, ${mins(now - h.started)} in${h.step ? `. Right now: ${lower(h.step).replace(/[.!?]+$/, '')}` : ''}.`;
    }).join(' ') + (more ? ` And ${more} more in the background.` : '');
    if (asked.length && J.tray && J.tray.offerNow) { const q = J.tray.offerNow(asked); if (q) return `${out} ${q}`; }
    return out;
  }

  // the floater: each helper with its live step, as the working floater shows the main answer's
  const esc = (s) => String(s || '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  function html() {
    const now = Date.now(), hs = list();
    const ago = (t) => { const s = Math.max(0, Math.round((now - t) / 1000)); return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m`; };
    const label = { working: 'working', quiet: 'quiet', stopped: 'stopped', done: 'done' };
    const tone = { working: '', quiet: ' data-tone="warn"', stopped: ' data-tone="bad"', done: ' data-tone="good"' };
    const blocks = hs.map((h) => `<div class="card"><h3>${esc(h.what)}</h3><p class="muted">${label[h.state]} · ${ago(h.started)} in${h.state !== 'working' ? ` · last sign of life ${ago(h.lastAt)} ago` : ''}</p>`
      + (h.state === 'done' ? `<p>${esc(h.summary)}</p>` : `<ol class="timeline">${h.steps.slice(-4).map((x, i, a) => `<li data-time="${ago(x.at)}" data-state="${i === a.length - 1 && h.state === 'working' ? 'now' : 'done'}">${esc(x.t)}</li>`).join('')}</ol>`)
      + `<div class="stat" data-label="State" data-value="${label[h.state]}"${tone[h.state]} hidden></div></div>`).join('');
    // (jobs in sessions of their own, mind/workers.js)
    const wk = J.workers && typeof J.workers.rows === 'function' ? J.workers.rows() : [];
    const wblocks = wk.map((w) => `<div class="card"><h3>${esc(w.what)}</h3><p class="muted">${w.state === 'working' ? `working · ${ago(w.started)} in` : 'waiting its turn'}</p>`
      + (w.step ? `<ol class="timeline"><li data-state="now">${esc(w.step)}</li></ol>` : '') + `<div class="stat" data-label="State" data-value="${w.state}" hidden></div></div>`).join('');
    return `<h1 data-view="small"${hs.some((h) => h.state === 'working') || wk.some((w) => w.state === 'working') ? ' class="k-working"' : ''}>In the background</h1>${wblocks + blocks || '<p class="muted">Nothing running.</p>'}`;
  }
  function show() { if (J.showFloater) J.showFloater('assistant-helpers.html', html, 30000); }

  // his prompt: what his helpers are doing, so he answers from facts
  J.on('request:compose', (req) => {
    // (not into a quiet request: its answer is not spoken, and these would be gone unheard)
    if (lost.length && !req.quiet) {
      req.prefix.push(`[Background: ${lost.splice(0).map((h) => `"${h.what}" was cut off ${mins(Math.max(0, h.lastAt - h.started))} in, when your session restarted`).join('; ')}. `
        + (active().length ? 'That work is NOT finished. If a helper below has taken it up again, that is all there is to say of it; if not, say so plainly now, and offer to start it again.]' : 'That work is NOT finished and nothing of it is running. Say so plainly now, and offer to start it again.]'));
    }
    if (news.length && !req.quiet) req.prefix.push(`[Background: ${news.splice(0).join('; ')}.]`);
    const a = active();
    if (!a.length) { if (noteKey) { noteKey = ''; if (!req.quiet) req.prefix.push('[Background: nothing is running now.]'); } return; }
    // Every request used to carry the whole line and its how-to, for as long as a helper worked: twenty exchanges,
    // fifteen hundred tokens of the same words. Now: when something changed, when they ask about it, every ten minutes.
    const key = a.map((h) => `${h.id}:${h.state}`).join(',');
    const txt = String(req.text || '').toLowerCase();
    const asks = /\b(?:going|progress|status|still|done|finished|ready|background|working on|running|how long|stuck|stop|cancel)\b/.test(txt)
      || a.some((h) => String(h.what).toLowerCase().split(/[^a-z0-9]+/).some((w) => w.length > 3 && txt.includes(w)));
    if (key === noteKey && !asks && Date.now() - noteAt < 10 * 60e3) return;
    if (req.quiet && key === noteKey) return;
    noteKey = key; noteAt = Date.now();
    const line = a.map((h) => `"${h.what}" (id ${h.id}) ${h.state === 'quiet' ? 'QUIET for ' + mins(Date.now() - h.lastAt) + ', maybe stuck' : 'working'}, ${mins(Date.now() - h.started)} in${h.step ? `, now: ${lower(h.step)}` : ''}`).join('; ');
    // (14 Dec 2026: this said only "another job waits", which sent work to wait that a worker could have taken at once)
    // (helpers only: a command that went on in the background takes nobody's place)
    const busy = a.filter((h) => !h.command).length;
    const many = busy >= 3 ? ` ${busy} helpers are running, the most at once: one more job that needs a helper waits for one to finish; any other goes to a worker (LONG WORK in your instructions).` : '';
    if (howTold) { req.prefix.push(`[Background: ${line}.${many}]`); return; }
    howTold = true;
    req.prefix.push(`[Background: ${line}.${many} `
      + `To see inside one (its last steps and what each returned): PY ${CTL} show. Asked how it is going, or one is quiet: look first, never guess. To stop one: TaskStop with its id, that one only.]`);
  });
  let noteKey = '', noteAt = 0, howTold = false;
  J.on('session:start', () => { noteKey = ''; noteAt = 0; howTold = false; });

  // ---- whose page is it? (screen/display.js, mind/tray.js) A page a background helper wrote belongs to that helper's
  // report, not to whatever answer happens to be open when the file appears. ----
  function isBackground(h) {
    if (h.background || h.metaSeen) return !!h.background;
    try { const m = JSON.parse(fs.readFileSync(path.join(path.dirname(h.file), `agent-${h.id}.meta.json`), 'utf8')); h.metaSeen = true; h.background = m.requestShape === 'background'; } catch {}
    return !!h.background;
  }
  // background helpers at work, or finished a moment ago (their last page may only now be seen)
  const around = (ms = 20e3) => [...known.values()].filter((h) => isBackground(h) && (h.state === 'working' || h.state === 'quiet' || (h.state === 'done' && Date.now() - h.lastAt < ms)));
  // the helper whose own steps name that file (a Write to it, a command with it), newest first; null when none does
  // { id, background }: a foreground helper's page belongs to the answer that is using it
  const READS = /^\s*(?:type|cat|more|head|tail|Get-Content|gc|ls|dir|start|Test-Path|findstr|grep|rg)\b/i;
  function wroteBy(name) {
    name = String(name || '');
    if (!name) return null;
    const exact = new RegExp(`(?:^|[^\\w.-])${String(name).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?:$|[^\\w.-])`);
    const near = [...known.values()].filter((h) => h.state === 'working' || h.state === 'quiet' || (h.state === 'done' && Date.now() - h.lastAt < 60e3));
    for (const h of near.sort((a, b) => b.lastAt - a.lastAt)) {
      let fd = null;
      try {
        const st = fs.statSync(h.file), n = Math.min(st.size, 400 * 1024), buf = Buffer.alloc(n);
        fd = fs.openSync(h.file, 'r'); fs.readSync(fd, buf, 0, n, st.size - n);
        for (const l of buf.toString('utf8').split('\n')) {
          if (!l.includes(name) || !l.includes('tool_use')) continue;
          let o; try { o = JSON.parse(l); } catch { continue; }
          const c = (o.message || {}).content;
          if (o.type === 'assistant' && Array.isArray(c) && c.some((x) => x && x.type === 'tool_use' && /^(?:Write|Edit|MultiEdit|Bash|PowerShell)$/.test(x.name) && exact.test(JSON.stringify(x.input || {})) && !(/^(?:Bash|PowerShell)$/.test(x.name) && READS.test(String((x.input || {}).command || ''))))) return { id: h.id, background: isBackground(h) };
        }
      } catch {} finally { if (fd !== null) try { fs.closeSync(fd); } catch {} }
    }
    return null;
  }
  const wrote = (name) => { const w = wroteBy(name); return w && w.background ? w.id : null; };

  J.helpers = { list, active, say, show, scan, around, wrote, wroteBy };
};
