// Self-healing: every part of Assistant is checked every few seconds and only the part that stopped answering is
// restarted, never the whole assistant. Each repair is logged to data/heal.jsonl ("repair": true; what he only noticed
// and reported is there too, with "repair": false; the health report and the nightly
// self-review read it), with the last things that part said before it failed, so the review has a cause to fix and
// not only "exit code 1". A part that keeps failing is mentioned out loud once an hour, in plain words, with what he
// did about it, so Assistant never goes quiet without saying why; and after too many repairs in an hour it is left to
// rest, tried again only now and then: a part that cannot start is not restarted hundreds of times
// (19 Nov 2026: a harness that was not installed was started 556 times in one hour).
'use strict';
const fs = require('fs');

const PART_NAMES = { hearing: 'my hearing', voice: 'my voice', session: 'my session', proxy: 'the Headroom proxy',
  orb: 'the desktop orb', mic: 'the microphone', popup: 'the pop-up window', model: 'the model', stage: 'my screen' };
const STORM = 8;                 // repairs of one part within an hour: after that it rests
const REST_MS = 15 * 60e3;       // ...this long between further tries
const NOTE_MS = 90e3;            // what a part said this recently counts as the cause of its failure

class Healer {
  // h: { file, log(msg), say(text) -> bool, now() }
  constructor(h) {
    this.h = h; this.recent = []; this.spokenAt = new Map(); this.notes = new Map(); this.stormAt = new Map();
    this.now = h.now || (() => Date.now());
  }
  // What a part just printed on its error output (or reported as an error): the last few lines are kept, and go into
  // the next incident of that part as its detail
  note(part, text) {
    const t = this.now(), lines = String(text || '').split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    if (!lines.length) return;
    const have = (this.notes.get(part) || []).filter((n) => t - n.t < NOTE_MS);
    for (const l of lines) have.push({ t, l: l.slice(0, 240) });
    this.notes.set(part, have.slice(-8));
  }
  // part: hearing | voice | session | proxy | orb | mic. why: what was wrong. action: what was done about it.
  // opts: { tell: a line to say now, detail: the cause when the caller knows it, repair: false for a report }
  // A report (repair: false) is something he noticed and did nothing to himself about: a page that did not fit, an
  // entry of the schedule missed while the PC was off, a routine that did not finish. It is written down for the
  // nightly review like a repair, but it is not one: it does not count towards a part "failing" or resting, and not
  // in the health report's self-repairs (15 Dec 2026: those were most of the rows, and that rate is one a merged fix
  // is judged by and can be undone for: evolve/fixguard.py).
  incident(part, why, action, opts = {}) {
    const t = this.now(), repair = opts.repair !== false;
    this.recent = this.recent.filter((r) => t - r.t < 3600e3);
    if (repair) this.recent.push({ t, part });
    const said = (this.notes.get(part) || []).filter((n) => t - n.t < NOTE_MS).map((n) => n.l);
    const detail = String(opts.detail || said.join(' | ')).slice(0, 700);
    const e = { t: Math.round(t / 1000), part, why, action, repair };
    if (detail) e.detail = detail;
    this.notes.delete(part);
    const n = this.recent.filter((r) => r.part === part).length;
    if (repair && n >= STORM && !(t - (this.stormAt.get(part) || 0) < 3600e3)) {            // it starts resting: said and logged once
      this.stormAt.set(part, t);
      e.action = `${action}; ${n} repairs in an hour, so it rests ${Math.round(REST_MS / 60000)} minutes between tries`;
    }
    try { fs.appendFileSync(this.h.file, JSON.stringify(e) + '\n'); } catch {}
    this.h.log(`heal: ${part}: ${why} -> ${e.action}${detail ? ` [${detail.slice(0, 200)}]` : ''}`);
    // Tell him when it matters: a part that failed three times in an hour, or a change he would notice (opts.tell)
    const quietFor = t - (this.spokenAt.get(part) || 0);
    if ((opts.tell || (repair && n >= 3)) && quietFor > 3600e3) {
      const line = opts.tell || `${cap(PART_NAMES[part] || part)} keeps failing, ${n} times in the last hour. ${cap(action)}.`;
      if (this.h.say(line)) this.spokenAt.set(part, t);
    }
    return n;
  }
  count(part, withinMs = 3600e3) { const t = this.now(); return this.recent.filter((r) => r.part === part && t - r.t < withinMs).length; }
  // How long to leave a part alone before the next try (0: go ahead). After STORM repairs in an hour, one try per REST_MS.
  resting(part) {
    const t = this.now(), mine = this.recent.filter((r) => r.part === part && t - r.t < 3600e3);
    if (mine.length < STORM) return 0;
    return Math.max(0, mine[mine.length - 1].t + REST_MS - t);
  }
}
const cap = (s) => String(s).charAt(0).toUpperCase() + String(s).slice(1);

// (what to do about a proxy that is down is in harnesses/headroom.js)
module.exports = { Healer, STORM, REST_MS };
