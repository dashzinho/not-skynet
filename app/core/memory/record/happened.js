// What he found and did, into the record when it happens (kind "event"): the brain reads it from there (brain/sources/
// not_skynet.py). The report of a background helper or worker, whole; and what was done in an app after their yes.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFile } = require('child_process');

const SHORT = 200;               // characters: a shorter report is said aloud whole, and that is read

module.exports = function happened(J) {
  const wall = path.join(J.P.ROOT, 'app', 'core', 'engine', 'guard', 'guard_wall.py');
  // (one that read a mail, a chat or a calendar brings other people's words: counted, and never handed on. So is one that could not be checked)
  // What one of them says later is recorded later, however long the checks take: the last word counts.
  const last = new Map();           // whose -> its report before this one, when that is in the record
  const report = (of, title, text, file, gone = () => {}) => {
    const keep = (held) => J.brain.record('event', { what: 'report', of, title: held ? '' : title, text: held ? '' : text, ...(held ? { held } : {}) });
    const checked = !file ? 'could not be checked' : new Promise((ok) => execFile(J.P.PY, [wall, file], { timeout: 20e3, windowsHide: true },
      (err, out) => { gone(); ok(err ? 'could not be checked' : String(out).trim() !== '[]' ? "other people's words" : ''); }));
    const mine = Promise.all([checked, last.get(of)]).then(([held]) => keep(held)).catch((e) => J.log(`record: a report was not kept (${e.message})`)).then(() => { if (last.get(of) === mine) last.delete(of); });
    last.set(of, mine);
  };
  J.on('helper', (h) => { if ((h.event === 'done' || h.event === 'again') && h.background && h.text && h.text.length >= SHORT) report(h.id, h.what, h.text, h.file); });
  // a worker is no helper of the session: its steps are handed over as it printed them (null: not all of them were seen)
  J.found = ({ id, title, text, steps }) => {
    if (!text || text.length < SHORT) return;
    let f = null;
    if (steps) try { f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-steps-')), 'steps.jsonl'); fs.writeFileSync(f, steps.join('\n') + '\n'); } catch { f = null; }
    report(id, title, text, f, () => { try { fs.rmSync(path.dirname(f), { recursive: true, force: true }); } catch {} });
  };
  // (not whatsapp's: it names other people)
  const read = new Map();           // *-done.jsonl -> how far
  const deeds = (first) => {
    let names = []; try { names = ['steam', 'spotify', 'vscode'].map((n) => `${n}-done.jsonl`).filter((f) => fs.existsSync(J.P.data(f))); } catch {}
    for (const f of names) {
      try {
        const lines = fs.readFileSync(J.P.data(f), 'utf8').split('\n').slice(0, -1), from = first ? lines.length : read.get(f) || 0;
        read.set(f, lines.length);
        for (const l of lines.slice(from)) { const { at, approved_by, ...o } = JSON.parse(l); J.brain.record('event', { what: 'done', text: `in ${f.split('-')[0]}: ${Object.entries(o).filter(([k, v]) => v != null && !/uri$/.test(k)).map(([k, v]) => `${k} ${v}`).join(', ')}`.slice(0, 300) }); }
      } catch (e) { J.log(`record: ${f} could not be read (${e.message})`); }
    }
  };
  deeds(true);
  J.on('turn:end', () => deeds(false));
};
