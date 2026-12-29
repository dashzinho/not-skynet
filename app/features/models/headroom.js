// Headroom, the context-compressing proxy in front of a model provider (fewer tokens per request). Claude Code uses
// one on 8787 for Anthropic; OpenCode one on 8791 for its free provider. This starts one if none answers on the port,
// and reports its health and savings.
'use strict';
const fs = require('fs');
const path = require('path');
const http = require('http');
const { spawn, execFileSync } = require('child_process');

function find() {
  if (process.env.NOTSKYNET_HEADROOM && fs.existsSync(process.env.NOTSKYNET_HEADROOM)) return process.env.NOTSKYNET_HEADROOM;
  const found = [];
  try { for (const l of execFileSync('where', ['headroom'], { encoding: 'utf8', windowsHide: true }).split(/\r?\n/)) if (l.trim()) found.push(l.trim()); } catch {}
  const progs = path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Python');
  try { for (const d of fs.readdirSync(progs)) found.push(path.join(progs, d, 'Scripts', 'headroom.exe')); } catch {}
  return found.find((p) => p && fs.existsSync(p)) || null;
}

function getJson(port, p, timeout = 2500) {
  return new Promise((resolve) => {
    const req = http.get({ host: '127.0.0.1', port, path: p, timeout, agent: false }, (res) => {   // no keep-alive: the proxy drops idle sockets, so every other reused one failed
      let body = ''; res.on('data', (c) => (body += c));
      res.on('end', () => { try { resolve({ status: res.statusCode, json: JSON.parse(body) }); } catch { resolve({ status: res.statusCode, json: null }); } });
    });
    req.on('error', () => resolve(null));
    req.on('timeout', () => { req.destroy(); resolve(null); });
  });
}
const healthy = async (port) => { const r = await getJson(port, '/health', 1500); return !!(r && r.status < 500); };

// Starts a proxy on the port unless one answers. args: extra command-line arguments, env: extra environment.
async function ensure({ port, args = [], env = {}, log = () => {} }) {
  if (await healthy(port)) return `http://127.0.0.1:${port}`;
  const exe = find();
  if (!exe) { log('Headroom not found: talking to the provider directly'); return null; }
  try {
    const p = spawn(exe, ['proxy', '--port', String(port), '--host', '127.0.0.1', ...args], { cwd: process.env.USERPROFILE || process.cwd(),
      env: { ...process.env, ...env }, detached: true, stdio: 'ignore', windowsHide: true });
    p.unref();
    for (let i = 0; i < 40; i++) { await new Promise((r) => setTimeout(r, 500)); if (await healthy(port)) { log(`Headroom proxy ready (port ${port})`); return `http://127.0.0.1:${port}`; } }
    log(`Headroom proxy on ${port} did not start: talking to the provider directly`);
  } catch (e) { log(`Headroom proxy failed: ${e.message}`); }
  return null;
}

// {up, version, uptime, requests, model, tokensSaved, savedUsd, cacheUsd}
async function stats(port) {
  const h = await getJson(port, '/health');
  if (!h || !h.json) return { up: false, why: h ? `health answered ${h.status} without JSON` : 'no answer on /health' };
  if (h.json.status !== 'healthy') return { up: false, why: `health says ${h.json.status}` };
  const s = ((await getJson(port, '/stats')) || {}).json || {};
  const sum = s.summary || {};
  return { up: h.json.status === 'healthy', version: h.json.version, uptime: Math.round(h.json.uptime_seconds || 0), requests: sum.api_requests, model: sum.primary_model,
    tokensSaved: sum.compression && sum.compression.total_tokens_removed, savedUsd: sum.cost && sum.cost.total_saved_usd,
    cacheUsd: sum.cost && sum.cost.breakdown && sum.cost.breakdown.cache_savings_usd };
}

// What to do about a proxy that is down: restart the session with it, talk to the provider directly, or go back
function action({ up, downFor, upFor, triedRestartAgo, direct, idle }) {
  if (!idle) return '';
  if (direct) return up && upFor > 120e3 ? 'back' : '';
  if (up || downFor < 30e3) return '';
  if (triedRestartAgo == null || triedRestartAgo > 15 * 60e3) return 'restart';
  if (triedRestartAgo > 150e3) return 'direct';      // a fresh proxy can take a minute to answer
  return '';
}

module.exports = { find, ensure, stats, healthy, action };
