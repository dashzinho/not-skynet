// The natural voice, by itself. On a PC that can run it the installer leaves a note (state/voice-engines/auto.json);
// some minutes after a start, the app installs it in the background (voice/engines/setup_chatterbox.py: its own
// Python, about 11 GB, ten minutes or more), and when it speaks, it becomes his voice and he says so. Until then,
// and whenever it is not ready later, he speaks with Kokoro (the voice program falls back by itself).
// One that cannot be installed leaves the reason in the note and is not tried again by itself; one that was started
// three times and never finished (the PC was switched off each time) is given up.
//
// Why (20 Dec 2026): it was there for the asking, or for a command typed in a terminal, and nobody who had just
// installed knew to do either. A voice the person chose themselves is never replaced.
'use strict';
const fs = require('fs'), path = require('path');
const { execFile } = require('child_process');

const AFTER_MS = 3 * 60 * 1000;                // after the start: his hearing and first voice load first
const LIMIT_MS = 90 * 60 * 1000;
const TRIES = 3;

module.exports = function autovoice(J) {
  const dir = path.join(J.P.STATE, 'voice-engines'), MARK = path.join(dir, 'auto.json');
  const read = () => { try { return JSON.parse(fs.readFileSync(MARK, 'utf8')); } catch { return null; } };
  const write = (m) => { try { fs.mkdirSync(dir, { recursive: true }); fs.writeFileSync(MARK, JSON.stringify(m) + '\n'); } catch {} };
  const install = () => new Promise((res) => {
    const setup = path.join(__dirname, 'engines', 'setup_chatterbox.py');
    execFile(J.P.PY, [setup, 'install'], { windowsHide: true, encoding: 'utf8', timeout: LIMIT_MS, maxBuffer: 4 * 1024 * 1024 }, (err, out) => {
      try { res(JSON.parse(String(out || '').trim().split(/\r?\n/).pop())); } catch { res({ ok: false, why: err ? String(err.message || err).slice(0, 200) : 'it gave no answer' }); }
    });
  });
  let busy = false;
  // -> 'nothing' | 'ready' | 'failed' | 'gave up'
  async function step(run = install) {
    const m = read();
    if (busy || !m || !m.wanted || m.failed) return 'nothing';
    if ((m.tries || 0) >= TRIES) { write({ wanted: false, failed: `it was started ${TRIES} times and never finished`, at: new Date().toISOString() }); J.log('voice: the natural voice was given up (never finished installing)'); return 'gave up'; }
    write({ ...m, tries: (m.tries || 0) + 1 });
    busy = true;
    J.log('voice: installing the natural voice in the background');
    let r;
    try { r = await run(); } catch (e) { r = { ok: false, why: String(e && e.message || e).slice(0, 200) }; }
    busy = false;
    if (!r || !r.ok) {
      const why = String(r && r.why || 'no reason given').slice(0, 300);
      write({ wanted: false, failed: why, at: new Date().toISOString() });
      J.log(`voice: the natural voice could not be installed (${why}); Kokoro stays`);
      return 'failed';
    }
    try { fs.unlinkSync(MARK); } catch {}
    const own = J.settings.voiceEngine && J.settings.voiceEngine !== 'kokoro';
    J.log(`voice: the natural voice is installed${own ? ' (the voice the person chose is kept)' : ' and is his voice now'}`);
    if (!own) {
      J.settings.voiceEngine = 'chatterbox';
      try { J.save(); } catch {}
      if (J.announce) J.announce('My natural voice is ready. This is how I sound from now on.', 'voice', { phone: false });
    }
    return 'ready';
  }
  J.autovoice = { step, MARK };
  const t = setTimeout(() => { step().catch(() => {}); }, AFTER_MS);
  if (t.unref) t.unref();
};
