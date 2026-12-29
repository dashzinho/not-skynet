// Facts at hand (14 Dec 2026): what the app itself knows at the moment of a request goes with it as a note, so the
// mind answers in one step instead of asking for a tool. Measured on the live benchmark that day: an answer with no
// tool is spoken 0.9 to 1.4 s after the request; a look-up on the PC takes 2.5 to 3.1 s (a step of the model to ask,
// the hooks, PowerShell, a second step to answer).
//
//   [PC now: C: 212 GB free of 931 GB; D: ...]     when the request asks about the space on the disks, in any of
//       his five languages (voice/phrases.json: en, fr, pt, es, it). Read by Node itself as the request is composed
//       (fs.statfsSync, a fraction of a millisecond): nothing is started for it, and the request does not wait.
//       A request that does not ask gets no note. A note given for nothing costs about thirty tokens.
//   [Answered locally just before: "..." -> ...]   a sum the app worked out itself (mind/intents.js) never reached
//       the session: the next request says what was asked and answered, once, so "and half of that?" can be followed.
//
//   [He said this in French: answer in French.]   15 Dec 2026, a week of logs: 9 of 14 requests made in French were
//       answered in English; only the stock lines and the voice followed his language, and nothing asked the mind
//       to. Only for his own words (never a routine's or a note of the app's), in a language that is one of his
//       (profile.json; a film in another one is not him), and only when the words leave no doubt
//       (engine/settings/languages.js, sure): a wrong note is worse than none. Never for English.
//
// NOT the battery: Node has no way to read it without starting a program (PowerShell or WMI), and nothing is
// started on the way of a request. "How much battery is left" stays a look-up of the mind's.
'use strict';
const fs = require('fs');
const LANG = require('../engine/settings/languages');

// lower case, accents off: "espaço", "espace" and "Espacio" are matched as written without them
const plain = (t) => String(t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
// a disk, and something about its room, both in what was said (en | fr | pt | es | it)
const DISK = /\b(?:dis[ck]s?|drives?|ssd|storage|disques?|stockage|discos?|armazenamento|almacenamiento|dischi|archiviazione)\b/;
const ROOM = /\b(?:space|free|left|full|room|capacity|espace|place|libre|pleine?s?|reste|restant|espaco|livre|cheio|resta|sobra|espacio|lleno|queda|spazio|libero|pieno|rimane|rimasto)\b/;
const asksDisk = (text) => { const t = plain(text); return DISK.test(t) && ROOM.test(t); };

// as Windows shows it: "GB" of 1024 MB; one decimal under ten
const gb = (bytes) => { const v = bytes / 2 ** 30; return v >= 9.95 ? String(Math.round(v)) : String(Math.round(v * 10) / 10); };
const root = (d) => (d === '/' ? '/' : `${d}:\\`);

// What the disks hold now: [{ name, free, total }] in bytes, for the drives given. free is what the person can use
// (bavail), not what the file system keeps for itself. A drive that cannot be read is left out, and named in `gone`.
function disks(drives, statfs) {
  const out = [], gone = [];
  if (typeof statfs !== 'function') return { out, gone };
  for (const d of drives) {
    try {
      const s = statfs(root(d));
      const total = Number(s.blocks) * Number(s.bsize), free = Number(s.bavail) * Number(s.bsize);
      if (total > 0 && free >= 0 && free <= total) out.push({ name: d === '/' ? 'disk' : `${d}:`, free, total }); else gone.push(d);
    } catch { gone.push(d); }
  }
  return { out, gone };
}
const diskNote = (list) => (list.length
  ? `[PC now: ${list.map((x) => `${x.name} ${gb(x.free)} GB free of ${gb(x.total)} GB`).join('; ')} (measured by the app as this was asked: answer from it, no tool needed).]` : '');

// The note for a request made in another language of his, or ''. own: the codes of his languages.
function langNote(text, own, W = { He: 'He' }) {
  const t = String(text || '');
  if (!t.trim() || t.trim().startsWith('[')) return '';
  const l = LANG.sure(t);
  if (!l || l === 'en' || !LANG.name(l) || !(own || []).includes(l)) return '';
  return `[${W.He} said this in ${LANG.name(l)}: answer in ${LANG.name(l)}.]`;
}

// deps (tests): { statfs, drives }
module.exports = function facts(J, deps = {}) {
  const statfs = 'statfs' in deps ? deps.statfs : fs.statfsSync;          // (Node 18.15 and later; without it, no note)
  const win = process.platform === 'win32';
  const sys = win ? String(process.env.SystemDrive || 'C:')[0].toUpperCase() : '/';
  // The drives: the system's always. The others are looked for beside the event loop (never on the way of a
  // request), a while after the start and again after a request that asked: a letter counts when it is a disk of
  // this PC that answers at once. A network drive is left out (its real path is not its letter): one that has gone
  // away answers after seconds, and the request would wait for it.
  let extra = [], probing = false, probedAt = 0;
  async function probe() {
    if (!win || probing || deps.drives) return;
    probing = true; probedAt = Date.now();
    const found = [];
    for (const l of 'DEFGHIJKLMNOPQRSTUVWXYZC') {
      if (l === sys) continue;
      try {
        const real = await fs.promises.realpath(`${l}:\\`);
        if (String(real).slice(0, 2).toUpperCase() !== `${l}:`) continue;
        const t0 = Date.now(), s = await fs.promises.statfs(`${l}:\\`);
        if (Number(s.blocks) > 0 && Date.now() - t0 < 50) found.push(l);
      } catch {}
    }
    extra = found; probing = false;
  }
  if (!deps.drives && typeof fs.promises.statfs === 'function') { const t = setTimeout(() => probe().catch(() => { probing = false; }), 20000); if (t.unref) t.unref(); }

  J.on('request:compose', (req) => {
    if (req.quiet) return;                                   // a routine's own request: it has its tools, and nobody waits
    // ---- the language he spoke ----
    try {
      const P = J.P || {}, prof = typeof P.profile === 'function' ? P.profile() || {} : {};
      const own = [].concat(prof.languages || [], (J.settings && J.settings.languages) || []).map((n) => LANG.code(n)).filter(Boolean);
      const note = own.length ? langNote(req.text, own, typeof P.person === 'function' ? P.person() : undefined) : '';
      if (note) { req.prefix.push(note); J.log(`facts: asked for the answer in his language (${LANG.sure(req.text)}, ${String(req.text).trim().split(/\s+/).length} words)`); }
    } catch (e) { J.log(`facts: ${e.message}`); }
    // ---- the sums answered without the mind since its last request ----
    try {
      const done = J.L && typeof J.L.takeLocal === 'function' ? J.L.takeLocal() : [];
      if (done.length) req.prefix.push(`[Answered locally just before, by the app and not by you (worked out exactly): ${done.map((x) => `"${x.q}" → ${x.approx ? 'about ' : ''}${x.a}`).join('; ')}.]`);
    } catch (e) { J.log(`facts: ${e.message}`); }
    // ---- the disks ----
    try {
      if (!asksDisk(req.text)) return;
      const t0 = process.hrtime.bigint();
      const { out, gone } = disks(deps.drives || [sys, ...extra], statfs);
      const ms = Number(process.hrtime.bigint() - t0) / 1e6;
      // (a drive that failed, or any slowness: only the system's until the drives are looked for again)
      if (gone.length || ms > 20) extra = [];
      const note = diskNote(out);
      if (note) { req.prefix.push(note); J.log(`facts: disk space given with the request (${out.length} drive${out.length === 1 ? '' : 's'}, ${ms.toFixed(1)} ms)`); }
      if (Date.now() - probedAt > 10 * 60e3) probe().catch(() => { probing = false; });
    } catch (e) { J.log(`facts: ${e.message}`); }
  });
};
Object.assign(module.exports, { asksDisk, disks, diskNote, gb, langNote });
