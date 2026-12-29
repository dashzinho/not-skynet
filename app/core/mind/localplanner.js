// The screen pilot's planner on this PC: a model that the program Ollama already holds on the disk, asked over its
// local address and nowhere else. (16 Dec 2026. A local planner is the
// one free way it has to a first word in a fifth of a second. Measured here with the pilot's own prompt and a list of
// twelve things, qwen3:14b on the graphics card: first word after 0.12 to 0.19 s and the whole answer after 0.3 to
// 0.6 s, where the model over the network takes 2 to 5 s.)
//
// What it costs is memory on the graphics card, about ten gigabytes while it is loaded, and half a minute to load. So:
//   - it is asked only while Ollama says it is loaded; a request that finds it not loaded goes to the other planner as
//     before, and starts the loading for the ones after it;
//   - Ollama lets it go again by itself when no screen request came for `keep` minutes;
//   - what it does not answer in time, or answers with nothing, the other planner is asked instead, that same turn.
// It is given the list of a window and what was asked, as the other is. No picture: a window that has to be looked at
// goes to the pilot's eyes. Nothing it writes is run as it stands: every line goes through the pilot's parser and the
// guard, whoever wrote it.
'use strict';
const http = require('http');

const HOST = '127.0.0.1', PORT = 11434;
const FIRST_MS = 2500;            // no first word by then: the other planner is asked (it was 0.2 s when loaded)
const PS_MS = 400, STALE_MS = 20e3;

function post(path, body, ms, port) {
  return new Promise((res) => {
    const rq = http.request({ host: HOST, port: port || PORT, path, method: body === null ? 'GET' : 'POST', headers: { 'content-type': 'application/json' }, timeout: ms }, (r) => {
      let buf = ''; r.setEncoding('utf8'); r.on('data', (d) => { if (buf.length < 4e6) buf += d; }); r.on('end', () => { try { res(JSON.parse(buf)); } catch { res(null); } });
    });
    rq.on('timeout', () => { rq.destroy(); res(null); }); rq.on('error', () => res(null));
    rq.end(body === null ? undefined : JSON.stringify(body));
  });
}

// "local", "local:qwen3:14b", "ollama:qwen3:14b" -> the model's name, or '' when the setting names no local model
function named(setting) {
  const m = /^(?:local|ollama)(?::\s*([\w.:\/-]{1,80}))?$/i.exec(String(setting || '').trim());
  return m ? m[1] || 'qwen3:14b' : '';
}

class Local {
  // h: { model, system, log(msg), keep (minutes), port?, firstMs? }
  constructor(h) {
    this.h = h; this.model = h.model; this.keep = `${Math.max(1, Math.min(240, Math.round(h.keep || 20)))}m`;
    this.msgs = []; this.rq = null; this.loaded = false; this.checked = 0; this.loading = 0; this.turns = 0; this.s = { busy: false };
  }
  // Is it in memory now? Asked of Ollama, and remembered for twenty seconds. Never loads anything.
  async look() {
    const r = await post('/api/ps', null, PS_MS, this.h.port);
    this.checked = Date.now();
    this.loaded = !!(r && Array.isArray(r.models) && r.models.some((m) => m && (m.name === this.model || m.model === this.model)));
    if (this.loaded) this.loading = 0;
    return this.loaded;
  }
  ready() { if (Date.now() - this.checked > STALE_MS) this.look(); return this.loaded; }
  // Loaded for the requests after this one (half a minute; nothing is asked of it). At most one loading at a time.
  warm() {
    if (this.loaded || Date.now() - this.loading < 120e3) return;
    this.loading = Date.now();
    this.h.log(`pilot: loading the local planner ${this.model}`);
    post('/api/generate', { model: this.model, keep_alive: this.keep, options: { num_ctx: 8192 } }, 110e3, this.h.port).then((r) => { this.loading = 0; if (r && !r.error) { this.loaded = true; this.checked = Date.now(); } else this.h.log('pilot: the local planner could not be loaded'); });
  }
  // One answer, its words passed on as they are written. { text, why }: why is '' when it answered, as the other's.
  ask(prompt, onDelta, ms) {
    const user = typeof prompt === 'string' ? prompt : prompt.text;
    return new Promise((resolve) => {
      let text = '', over = false, first = null;
      const end = (why) => {
        if (over) return; over = true; clearTimeout(first); clearTimeout(whole); this.s.busy = false; this.rq = null;
        if (text && !why) { this.msgs.push({ role: 'user', content: user }, { role: 'assistant', content: text }); this.turns++; }
        resolve({ text, why: text ? '' : why || 'empty' });
      };
      this.s.busy = true;
      const rq = this.rq = http.request({ host: HOST, port: this.h.port || PORT, path: '/api/chat', method: 'POST', headers: { 'content-type': 'application/json' } }, (r) => {
        let buf = ''; r.setEncoding('utf8');
        r.on('data', (d) => {
          buf += d; let i;
          while ((i = buf.indexOf('\n')) >= 0) {
            let j = null; try { j = JSON.parse(buf.slice(0, i)); } catch {} buf = buf.slice(i + 1);
            if (!j) continue;
            if (j.error) { end('off'); return; }
            const piece = j.message && j.message.content;
            if (piece) { clearTimeout(first); text += piece; if (!over && onDelta) onDelta(piece); }
            if (j.done) { end(''); return; }
          }
        });
        r.on('end', () => end(text ? '' : 'off')); r.on('error', () => end('off'));
      });
      rq.on('error', () => { if (!over && !text) this.checked = 0; end(text ? '' : 'off'); });
      first = setTimeout(() => { this.checked = 0; rq.destroy(); end('late'); }, this.h.firstMs || FIRST_MS);
      const whole = setTimeout(() => { rq.destroy(); end(text ? '' : 'late'); }, ms || 12e3);
      rq.end(JSON.stringify({ model: this.model, think: false, stream: true, keep_alive: this.keep, options: { temperature: 0, num_predict: 400, num_ctx: 8192 },
        messages: [{ role: 'system', content: this.h.system }, ...this.msgs.slice(-6), { role: 'user', content: user }] }));
    });
  }
  // (what it had written by then stands: the pilot interrupts when it has read enough)
  interrupt() { const rq = this.rq; if (rq) rq.destroy(); }
  renew() { this.msgs = []; this.turns = 0; }
  alive() { return this.loaded; }
  start() {} stop() { this.interrupt(); }
}

// The planner a task is given: the local one while it answers, the other one for a turn it does not answer and for
// every picture. One of the two is asked at a time; interrupt reaches the one that is being asked.
function either(local, other, log) {
  let now = null;
  return {
    local: true,
    async ask(prompt, onDelta, ms) {
      // (asked of Ollama afresh when the last word of it is more than three seconds old: a few thousandths of a second)
      if (typeof prompt === 'string' && Date.now() - local.checked > 3000) await local.look();
      if (typeof prompt === 'string' && !local.loaded) local.warm();
      if (typeof prompt === 'string' && local.loaded) {
        let wrote = false;
        now = local;
        const r = await local.ask(prompt, (d) => { wrote = true; onDelta(d); }, ms);
        if (r.text || wrote) return r;
        log(`pilot: the local planner did not answer (${r.why}): the other one is asked`);
      }
      now = other;
      return other.ask(prompt, onDelta, ms);
    },
    interrupt() { if (now) now.interrupt(); },
  };
}

module.exports = { Local, either, named };
