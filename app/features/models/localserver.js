// The program a model on this PC runs in: Ollama, or another one the person names in settings.json ("local": "url" and
// "start"). Nobody has to keep it running: it is started when a session needs it, and what was started here is stopped
// with that session. One that was running already is left running.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const https = require('https');
const { spawn, execFile, execFileSync } = require('child_process');

const WAIT_MS = 30e3;                // how long a server may take to answer after it was started
const mine = new Map();              // what was started here: address -> process
let stopping = Promise.resolve();

// Is this address on this PC? (not merely on the same network)
const here = (url) => { try { return /^(?:localhost|127(?:\.\d+){3}|\[::1\])$/i.test(new URL(url).hostname); } catch { return false; } };

// where the person's own OpenCode settings say Ollama is, if they do
function inOpencode(env) {
  const d = path.join(env.XDG_CONFIG_HOME || path.join(os.homedir(), '.config'), 'opencode');
  for (const f of ['opencode.json', 'opencode.jsonc']) {
    try {
      const c = JSON.parse(fs.readFileSync(path.join(d, f), 'utf8').replace(/("(?:\\.|[^"\\])*")|\/\/[^\n]*|\/\*[\s\S]*?\*\//g, '$1').replace(/,(\s*[}\]])/g, '$1')), o = (c.providers || c.provider || {}).ollama || {};
      const u = (o.settings || o.options || {}).baseURL;
      if (u && new URL(u)) return String(u).replace(/\/+$/, '').replace(/\/v1$/, '');
    } catch {}
  }
  return '';
}
// where Ollama listens: what they told OpenCode, else OLLAMA_HOST as Ollama reads it (a server open to the network is
// asked on this PC)
function ollamaAt(env = process.env) {
  const own = inOpencode(env); if (own) return own;
  const v = String(env.OLLAMA_HOST || '').trim() || '127.0.0.1';
  try {
    const u = new URL(v.includes('://') ? v : `http://${v}`);
    const host = { '0.0.0.0': '127.0.0.1', '[::]': '[::1]' }[u.hostname] || u.hostname;
    return `${u.protocol}//${host}:${u.port || (v.includes('://') ? (u.protocol === 'https:' ? 443 : 80) : 11434)}`;
  } catch { return 'http://127.0.0.1:11434'; }
}

// one request -> { status, json } or null when nothing answered
function ask(url, body, timeout = 5000) {
  return new Promise((resolve) => {
    const data = body ? JSON.stringify(body) : '';
    const r = (url.startsWith('https:') ? https : http).request(url, { method: body ? 'POST' : 'GET', timeout, headers: body ? { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) } : {} }, (res) => {
      let b = ''; res.setEncoding('utf8'); res.on('data', (d) => (b += d));
      res.on('error', () => resolve(null));
      res.on('end', () => { let json = null; try { json = JSON.parse(b); } catch {} resolve({ status: res.statusCode, json }); });
    });
    r.on('error', () => resolve(null)); r.on('timeout', () => r.destroy());
    r.end(data);
  });
}

function findOllama() {
  try { const f = execFileSync('where', ['ollama.exe'], { encoding: 'utf8', windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'] }).split(/\r?\n/)[0].trim(); if (f) return f; } catch {}
  const f = path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Ollama', 'ollama.exe');       // (installed after this app was started: not on its PATH yet)
  return fs.existsSync(f) ? f : null;
}

// Is it answering, if need be after starting it? to: { url, start } of a server of the person's own; without a url,
// Ollama. wanted(): still needed? (a session can be ended while it waits.) -> '' or why not, in words to say.
async function ensure(to = {}, log = () => {}, wanted = () => true) {
  await stopping;
  const url = to.url || ollamaAt(), name = to.url ? 'The local model server' : 'Ollama';
  if (await ask(url, null, 2000)) return '';
  if (!wanted()) return 'It is not needed any more.';
  if (!here(url)) return `${name} does not answer.`;            // (on another machine: not ours to start)
  let cmd = Array.isArray(to.start) ? to.start.map(String) : to.start ? [String(to.start)] : null;
  if (!cmd && !to.url) {
    const exe = findOllama();
    if (!exe) return 'Ollama was not found on this PC.';       // ("is not installed" would be read as the harness missing: harness.js, exited)
    cmd = [exe, 'serve'];
  }
  if (!cmd) return `${name} is not running.`;
  const ours = !mine.has(url);
  if (ours) {
    log(`local model: starting ${path.basename(cmd[0])}`);
    let p; try { p = spawn(cmd[0], cmd.slice(1), { stdio: 'ignore', windowsHide: true }); } catch (e) { return `${name} did not start: ${e.code || e.message}.`; }
    mine.set(url, p);
    const gone = (why) => { if (mine.get(url) === p) { mine.delete(url); log(`local model: ${path.basename(cmd[0])} ended (${why})`); } };
    p.on('error', (e) => gone(e.code || e.message)); p.on('exit', (c) => gone(c));
  }
  for (const end = Date.now() + WAIT_MS; Date.now() < end; await new Promise((r) => setTimeout(r, 300))) {
    if (await ask(url, null, 2000)) return '';
    if (!wanted()) return 'It is not needed any more.';
    if (!mine.has(url)) return `${name} did not start.`;
  }
  if (ours) stop(url);
  return `${name} did not start in time.`;
}

// Ends what ensure() started, with its children: at this address, or all. Anything else is not touched. -> was there one?
function stop(url) {
  const ps = [...mine].filter(([at]) => !url || at === url);
  for (const [at, p] of ps) {
    mine.delete(at);
    const before = stopping;
    if (p.pid) stopping = new Promise((r) => execFile('taskkill', ['/F', '/T', '/PID', String(p.pid)], { windowsHide: true, timeout: 10e3 }, () => before.then(r)));
  }
  return ps.length > 0;
}

const ollama = async (p, body) => { const r = await ask(ollamaAt() + p, body); return r && r.status === 200 ? r.json || {} : null; };
// a model as Ollama holds it: { context (`PARAMETER num_ctx`, 0 when it sets none), away (it runs on Ollama's own
// servers, a "cloud" model) }, or null when it has no such model
async function model(id) {
  const o = await ollama('/api/show', { model: id });
  if (!o) return null;
  const m = /^num_ctx\s+(\d+)/m.exec(String(o.parameters || ''));
  return { context: m ? Number(m[1]) : 0, away: !!(o.remote_host || o.remote_model) || /[:-]cloud$/i.test(id) };
}
const unload = (id) => ollama('/api/generate', { model: id, keep_alive: 0 });

module.exports = { here, ensure, stop, model, unload, ollamaAt, started: (url) => (url ? mine.has(url) : mine.size > 0) };
