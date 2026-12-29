// Follows the Claude Code session log (the .jsonl transcript Claude Code writes for every session) and reports
// what the assistant says and which tools it uses, message by message, as soon as each one is written.
// This replaces reading replies off the terminal screen: the terminal stays for typing and watching, but the
// voice no longer depends on how the screen happens to be drawn.
//
// The transcript is found by matching: when the server sends a prompt it calls expect(text), and the watcher looks
// for the session log that contains that prompt. Only a log that contains a prompt Assistant itself sent is ever
// followed, so another Claude window in the same folder can never be read aloud by mistake.
const fs = require('fs');
const os = require('os');
const path = require('path');

// Claude Code keeps a folder per working directory, named after the path with every non-alphanumeric char as '-'
function projectDir(cwd, home = os.homedir()) {
  return path.join(home, '.claude', 'projects', String(cwd).replace(/[^A-Za-z0-9]/g, '-'));
}

// Text of a user entry when it is a real prompt (not a tool result), else ''
function promptText(o) {
  if (!o || o.type !== 'user' || o.isSidechain || o.isMeta) return '';
  const c = o.message && o.message.content;
  if (typeof c === 'string') return c;
  if (Array.isArray(c) && !c.some((b) => b && b.type === 'tool_result')) return c.filter((b) => b && b.type === 'text').map((b) => b.text).join(' ');
  return '';
}

// One transcript line -> list of events: {k:'text', text, final, id} | {k:'tool', name, input, id} | {k:'user', text} | {k:'usage', tokens}
function eventsOf(o) {
  if (!o || o.isSidechain) return [];
  if (o.type === 'user') { const t = promptText(o); return t ? [{ k: 'user', text: t }] : []; }
  if (o.type !== 'assistant' || !o.message || !Array.isArray(o.message.content)) return [];
  const m = o.message, out = [];
  const hasTool = m.content.some((b) => b && b.type === 'tool_use');
  m.content.forEach((b, i) => {
    if (!b) return;
    const id = `${o.uuid || m.id}:${i}`;
    if (b.type === 'text' && b.text && b.text.trim()) out.push({ k: 'text', text: b.text, final: m.stop_reason === 'end_turn' && !hasTool, id });
    else if (b.type === 'tool_use') out.push({ k: 'tool', name: b.name || '', input: b.input || {}, id });
  });
  // how big the session's context is now (what the brain watches to keep it small)
  const u = m.usage;
  // (and its parts, for the meter: as a streaming session gives them, stream.js usageParts)
  if (u) out.unshift({ k: 'usage', tokens: (u.input_tokens || 0) + (u.cache_read_input_tokens || 0) + (u.cache_creation_input_tokens || 0),
    input: u.input_tokens || 0, cache_read: u.cache_read_input_tokens || 0, cache_write: u.cache_creation_input_tokens || 0, output: u.output_tokens || 0 });
  if (m.stop_reason === 'end_turn') out.push({ k: 'end' });
  return out;
}

const norm = (s) => String(s || '').replace(/\s+/g, ' ').trim();

class TranscriptWatcher {
  // h: { dir, log(msg), onEvent(ev) }
  constructor(h) { this.h = h; this.reset(); }
  reset() { this.prefer = null; this.file = null; this.offset = 0; this.partial = ''; this.seen = new Set(); this.expecting = null; this.confirmedAt = 0; }
  // Called right before a prompt is sent to the session
  expect(text, now = Date.now()) { this.expecting = { text: norm(text).slice(0, 60), since: now }; }
  // True while the voice can rely on this watcher (it has seen the latest prompt Assistant sent)
  live() { return !!this.file && !this.expecting; }

  _scan() {
    const { text, since } = this.expecting;
    let files = [];
    try {
      files = fs.readdirSync(this.h.dir).filter((f) => f.endsWith('.jsonl')).map((f) => {
        const p = path.join(this.h.dir, f);
        try { return { p, m: fs.statSync(p).mtimeMs }; } catch { return null; }
      }).filter((x) => x && x.m >= since - 2000).sort((a, b) => b.m - a.m).slice(0, 6);
    } catch { return false; }
    // the session was started with an id of Assistant's choosing, so its log's name is known: looked at first
    if (this.prefer && fs.existsSync(this.prefer)) files = [{ p: this.prefer }, ...files.filter((x) => x.p !== this.prefer)];
    for (const { p } of files) {
      let buf;
      try {
        const fd = fs.openSync(p, 'r'), size = fs.fstatSync(fd).size, n = Math.min(size, 400000);
        buf = Buffer.alloc(n); fs.readSync(fd, buf, 0, n, size - n); fs.closeSync(fd);
        const lines = buf.toString('utf8').split('\n');
        // the last line that is our prompt: follow the file from just after it
        let at = -1, consumed = size - n;
        const starts = []; let pos = consumed; for (const l of lines) { starts.push(pos); pos += Buffer.byteLength(l, 'utf8') + 1; }
        for (let i = lines.length - 1; i >= 0; i--) {
          if (!lines[i].includes('"user"')) continue;
          let o; try { o = JSON.parse(lines[i]); } catch { continue; }
          if (norm(promptText(o)).includes(text)) { at = i; break; }
        }
        // (in the file we follow, one already read is an earlier prompt that began with the same words)
        if (at < 0 || (p === this.file && starts[at] < this.offset - Buffer.byteLength(this.partial, 'utf8'))) continue;
        if (this.file !== p) this.h.log(`transcript: following ${path.basename(p)}`);
        this.file = p; this.offset = starts[at] + Buffer.byteLength(lines[at], 'utf8') + 1; this.partial = '';
        this.expecting = null; this.confirmedAt = Date.now();
        return true;
      } catch { continue; }
    }
    return false;
  }

  poll() {
    if (this.expecting) {
      // usually the prompt shows up in the file we already follow; rescan only if it does not
      if (this.file) this._read(true);
      if (this.expecting && Date.now() - this.expecting.since > 600) this._scan();
      if (this.expecting && Date.now() - this.expecting.since > 30000) { this.h.log('transcript: prompt never appeared in a session log'); this.expecting = null; this.file = null; }
      if (this.expecting) return;
    }
    if (this.file) this._read(false);
  }

  _read(lookingForPrompt) {
    let size;
    try { size = fs.statSync(this.file).size; } catch { this.file = null; return; }
    if (size < this.offset) { this.offset = 0; this.partial = ''; }       // rewritten from scratch
    if (size === this.offset) return;
    let chunk;
    try {
      const fd = fs.openSync(this.file, 'r'), n = Math.min(size - this.offset, 4000000);
      chunk = Buffer.alloc(n); fs.readSync(fd, chunk, 0, n, this.offset); fs.closeSync(fd);
      this.offset += n;
    } catch { return; }
    const lines = (this.partial + chunk.toString('utf8')).split('\n');
    this.partial = lines.pop();
    for (const l of lines) {
      if (!l.trim()) continue;
      let o; try { o = JSON.parse(l); } catch { continue; }
      for (const ev of eventsOf(o)) {
        if (ev.k === 'user') {
          if (this.expecting && norm(ev.text).includes(this.expecting.text)) { this.expecting = null; this.confirmedAt = Date.now(); }
          this.h.onEvent(ev);
          continue;
        }
        if (lookingForPrompt && this.expecting) continue;             // replies to the previous prompt, already handled
        if (ev.id) { if (this.seen.has(ev.id)) continue; this.seen.add(ev.id); if (this.seen.size > 500) this.seen = new Set([...this.seen].slice(-200)); }
        this.h.onEvent(ev);
      }
    }
  }
}

// one rule for what is spoken, shared with the harness replies
const { spokenPart } = require('../../../core/engine/settings/text');

module.exports = { TranscriptWatcher, projectDir, spokenPart };
