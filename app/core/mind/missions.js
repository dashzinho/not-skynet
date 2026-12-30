// Missions (mind/mission.py): bigger jobs handed to Assistant, with a plan, progress and a result on his screen.
// This module keeps the mind and him in step with them:
//   - the mind is told which missions are open with the first request after a pause (and whenever one is waiting);
//   - a mission that starts waiting for him says its question once (aloud, shown or on his phone);
//   - a mission that was running when Assistant restarted, with nobody working on it any more, is handed back to the
//     mind to carry on from its next step;
//   - a finished one is said once.
// (1 Dec 2026: "push it truly to the next level": work that outlives one answer needs a place to live.)
'use strict';
const fs = require('fs');
const path = require('path');

module.exports = function missions(J) {
  const DIR = J.P.data('missions');
  const TOOL = path.join(J.P.MIND, 'mission.py');
  const seen = new Map();                                    // id -> { status, question, updated }
  let first = true, lastNote = 0;
  function read() {
    const out = [];
    try {
      for (const f of fs.readdirSync(DIR)) {
        if (!f.endsWith('.json')) continue;
        try { out.push(JSON.parse(fs.readFileSync(path.join(DIR, f), 'utf8'))); } catch {}
      }
    } catch {}
    return out.sort((a, b) => (a.started || 0) - (b.started || 0));
  }
  const open = () => read().filter((m) => m.status === 'running' || m.status === 'waiting');
  const where = (m) => {
    const done = m.steps.filter((s) => s.state === 'done' || s.state === 'skipped').length;
    const cur = m.steps.findIndex((s) => s.state === 'doing'), next = m.steps.findIndex((s) => s.state === 'todo');
    const at = cur >= 0 ? `on step ${cur + 1} ("${m.steps[cur].text}")` : next >= 0 ? `next is step ${next + 1} ("${m.steps[next].text}")` : 'all steps done';
    return `"${m.goal}" (id ${m.id}): ${done} of ${m.steps.length} steps done, ${m.status === 'waiting' ? `WAITING for their answer to: "${m.question || ''}"` : at}`;
  };
  setInterval(() => {
    const all = read();
    for (const m of all) {
      const was = seen.get(m.id);
      seen.set(m.id, { status: m.status, question: m.question || '', updated: m.updated || 0 });
      if (first) continue;                                   // what was already so at the start is not news
      if (m.status === 'waiting' && (!was || was.status !== 'waiting' || was.question !== (m.question || ''))) {
        J.log(`mission ${m.id} is waiting for him: ${m.question}`);
        if (J.announce) J.announce(`${m.goal.replace(/\.$/, '')} needs you: ${m.question}`, 'mission', { phone: true });
      }
      if (m.status === 'done' && was && was.status !== 'done') J.log(`mission ${m.id} done: ${String(m.result || '').slice(0, 160)}`);
    }
    first = false;
  }, 5000);

  // a mission left running by a restart, with no helper on it: the mind carries it on (once per start, after two
  // quiet minutes so that a helper that is still alive shows itself first)
  // (looked at several times: a mission touched a few minutes before the restart is not "left" yet at the first look)
  let resumed = false, looks = 0;
  const bootAt = Date.now() / 1000;
  const lookTimer = setInterval(() => {
    if (resumed || J.settings.missions === false || ++looks > 6) { clearInterval(lookTimer); return; }
    const stale = open().filter((m) => m.status === 'running' && (m.updated || 0) < bootAt && Date.now() / 1000 - (m.updated || 0) > 10 * 60);
    if (!open().some((m) => m.status === 'running' && (m.updated || 0) < bootAt)) { clearInterval(lookTimer); return; }
    if (!stale.length || (J.helpers && typeof J.helpers.active === 'function' && J.helpers.active().length) || J.s.thinking) return;
    resumed = true; clearInterval(lookTimer);
    J.log(`missions: ${stale.length} left unfinished by a restart, handed back to the mind`);
    J.sendRequest(`[Scheduled task "carry on missions", not asked just now. Nothing you write is spoken, except an answer that begins with TELL:. These missions were running when you were restarted and nobody is working on them: `
      + `${stale.map(where).join('; ')}. Carry each on from where it stands, in a background helper as your instructions say (PY ${TOOL} show ID gives the plan and what was found). If one cannot be carried on, PY ${TOOL} stop ID "why" and say so with TELL:.]`, { quiet: true });
  }, 150e3);
  if (lookTimer.unref) lookTimer.unref();

  J.on('request:compose', (req) => {
    if (req.quiet || String(req.text || '').startsWith('[')) return;
    const o = open();
    if (!o.length) return;
    const waiting = o.some((m) => m.status === 'waiting');
    if (!waiting && Date.now() - lastNote < 15 * 60e3 && !/\bmission|\bhow(?:'s| is) (?:it|that) going|\bprogress\b|\bstatus\b/i.test(String(req.text || ''))) return;
    lastNote = Date.now();
    req.prefix.push(`[Missions open: ${o.map(where).join('; ')}. Their page is mission-ID.html (PY ${TOOL} show ID). If what they say now answers a waiting question: PY ${TOOL} answer ID "what they said", then carry the mission on.]`);
  });
  // His own plan (mind/agenda.py): what he said he would do "unless you say no" is in front of the mind whenever they
  // speak, so that a no is taken as one (and the thing is cancelled), and so that he does not announce it twice.
  const AGENDA = path.join(J.P.MIND, 'agenda.py');
  const plan = () => { try { return JSON.parse(fs.readFileSync(J.P.data('tracking', 'agenda.json'), 'utf8')).filter((e) => e.status === 'planned' || e.status === 'intended'); } catch { return []; } };
  let planNote = 0;
  J.on('request:compose', (req) => {
    if (req.quiet || String(req.text || '').startsWith('[')) return;
    const will = plan().filter((e) => e.status === 'intended' && e.at * 1000 > Date.now()).sort((a, b) => a.at - b.at);
    const soon = will.filter((e) => e.at * 1000 - Date.now() < 36 * 3600e3);
    const asksPlan = /\b(?:plan|unless|don'?t|do not|cancel|no\b|stop|leave it|not that|instead)\b/i.test(String(req.text || ''));
    if (!soon.length || (!asksPlan && Date.now() - planNote < 30 * 60e3)) return;
    planNote = Date.now();
    const at = (t) => new Date(t * 1000).toLocaleString('en-GB', { weekday: 'short', hour: '2-digit', minute: '2-digit' });
    req.prefix.push(`[Your plan: you told them you will do these unless they say no: ${soon.map((e) => `"${e.what}" ${at(e.at)} (id ${e.id})`).join('; ')}. `
      + `If what they say now is a no to one, or changes it: PY ${AGENDA} cancel ID "why" (and plan it anew if they want it differently). Do not announce them again.]`);
  });
  J.missions = { open, where, plan };
};
