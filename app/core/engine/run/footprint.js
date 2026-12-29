// His footprint: what each part of Assistant takes from the PC, sampled every few minutes (engine/run/parts.py) into
// state/logs/parts.jsonl, which the nightly review reads ("while idle: 7.5 GB and 49% of a core, the stage 42%").
// And a budget per part while nobody is using him: a part that answers but has grown heavy is as broken as one that
// stopped (23 Nov 2026: the stage sat at 2 GB and 40% of a core for hours, and every check called it healthy). Over
// its memory on two samples in a row while idle, a window is restarted and the repair recorded; processor use is only
// reported, once a day (what it draws by design comes back with it: 23 restarts in a week cured nothing, 26 Dec 2026),
// like the parts that hold his models (voice, hearing) and his mind, which are managed by resources.py.
// Offers J.footprint: { last(), sample(cb) }.
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');

// while idle: memory (MB) and processor (% of one core) a part may use; restart: how to bring it back
const BUDGET = {
  stage: { mb: 1000, cpu: 20, restart: 'startStage' },      // about 650 MB at rest since it is told its state (24 Nov 2026); it was 1200 while it leaked. The brain in slow motion, 15 pictures a second, is under 10%
  orb: { mb: 350, cpu: 10, restart: 'startOrb' },
  popup: { mb: 700, cpu: 10, restart: 'startPopup' },
  tray: { mb: 200, cpu: 5 },
  activity: { mb: 150, cpu: 5 },
  app: { mb: 700, cpu: 15 },
};
const EVERY = 5 * 60e3, IDLE_FOR = 4 * 60e3;

// Which parts are over their budget in a sample: [{ part, why }]
function over(parts, budget = BUDGET) {
  const out = [];
  for (const [name, b] of Object.entries(budget)) {
    const p = parts[name]; if (!p) continue;
    const why = [];
    if (p.mb > b.mb) why.push(`${Math.round(p.mb)} MB of memory (budget ${b.mb})`);
    if (p.cpu > b.cpu) why.push(`${Math.round(p.cpu)}% of a processor core (budget ${b.cpu}%)`);
    if (why.length) out.push({ part: name, why: why.join(' and '), heavy: p.mb > b.mb });
  }
  return out;
}

module.exports = function footprint(J) {
  const FILE = J.P.data('logs', 'parts.jsonl');
  // when each part was last restarted or reported for its budget: in a file, the app starts several times a day
  const TOLD = J.P.data('footprint-told.json');
  let last = null, streak = {}, told = { reported: {}, restarted: {} };
  try { const v = JSON.parse(fs.readFileSync(TOLD, 'utf8')); told = { reported: v.reported || {}, restarted: v.restarted || {} }; } catch {}
  const { reported, restarted } = told, keep = () => { try { fs.mkdirSync(path.dirname(TOLD), { recursive: true }); fs.writeFileSync(TOLD, JSON.stringify(told)); } catch {} };
  const idleNow = () => Date.now() - J.s.lastSubmit > IDLE_FOR && !J.s.thinking && !J.s.turnOpen && !J.isSpeaking()
    && J.s.earState !== 'listening' && J.s.earState !== 'transcribing' && Date.now() - (J.speechEndedAt ? J.speechEndedAt() : 0) > IDLE_FOR
    && !(J.terminal && Date.now() - J.terminal.activeAt() < IDLE_FOR);      // (a terminal of theirs on the stage redraws while they work)

  function sample(cb = () => {}) {
    const idleBefore = idleNow();
    execFile(J.P.PY, [path.join(J.P.RUNS, 'parts.py'), '--pid', String(process.pid), '--seconds', '3'], { timeout: 20000, windowsHide: true }, (err, out) => {
      let r = null; try { r = JSON.parse(String(out).trim().split('\n').pop()); } catch {}
      if (!r || !r.parts || !Object.keys(r.parts).length) return cb(null);
      const idle = idleBefore && idleNow();              // idle for the whole sample
      const ov = idle ? over(r.parts) : [];
      const row = { t: Math.round(Date.now() / 1000), idle, parts: Object.fromEntries(Object.entries(r.parts).map(([k, v]) => [k, { mb: v.mb, private_mb: v.private_mb, cpu: v.cpu }])), commit_gb: r.commit_gb, commit_limit_gb: r.commit_limit_gb };
      if (ov.length) row.over = ov.map((o) => o.part);
      try {
        if (fs.existsSync(FILE) && fs.statSync(FILE).size > 1e6) fs.renameSync(FILE, FILE.replace(/\.jsonl$/, '.old.jsonl'));
        fs.appendFileSync(FILE, JSON.stringify(row) + '\n');
      } catch {}
      last = { ...row, pids: Object.fromEntries(Object.entries(r.parts).map(([k, v]) => [k, v.pids || []])) };
      if (idle) judge(ov, last.pids);
      else streak = {};
      cb(last);
    });
  }

  // twice in a row over budget while idle: a window is restarted; anything else is reported once a day
  function judge(ov, pids) {
    const names = new Set(ov.map((o) => o.part));
    for (const k of Object.keys(streak)) if (!names.has(k)) delete streak[k];
    for (const o of ov) {
      streak[o.part] = (streak[o.part] || 0) + 1;
      if (streak[o.part] < 2) continue;
      streak[o.part] = 0;
      const b = BUDGET[o.part];
      // restarted for this within the last day and over again: restarting is not the cure. Said once, left alone
      // (the swarm, 23 Nov 2026: a stage just over its budget was restarted every ten minutes for ever)
      const again = Date.now() - (restarted[o.part] || 0) < 86400e3;
      if (o.heavy && b.restart && typeof J[b.restart] === 'function' && !again) {
        if (J.healer.resting(o.part)) continue;
        restarted[o.part] = Date.now(); keep();
        J.healer.incident(o.part, `it used ${o.why} while nobody was using me`, 'restarted it', { detail: 'over its idle budget (engine/run/footprint.js)' });
        for (const pid of pids[o.part] || []) execFile('taskkill', ['/F', '/T', '/PID', String(pid)], () => {});
        setTimeout(() => { try { J[b.restart](); } catch (e) { J.log(`footprint: ${b.restart} failed: ${e.message}`); } }, 2500);
      } else if (Date.now() - (reported[o.part] || 0) > 86400e3) {
        reported[o.part] = Date.now(); keep();
        J.healer.incident(o.part, `it used ${o.why} while nobody was using me`, 'reported for the nightly review', { repair: false });
      }
    }
  }

  if (!process.env.NOTSKYNET_HUD_NO_FOOTPRINT) {
    setTimeout(() => sample(), 3 * 60e3);
    setInterval(() => sample(), EVERY);
  }
  J.footprint = { last: () => last, sample, over, BUDGET };
};
module.exports.over = over;
module.exports.BUDGET = BUDGET;
