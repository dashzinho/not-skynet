// The model providers Claude Code can run on. The harness (session, skills, hooks, MCP servers, claude.ai connectors)
// stays the same; only the model endpoint changes, so the connectors keep working (they come from his Claude login).
//
//   claude   his Claude plan, through the Headroom proxy (port 8787) when it runs
//   ...      any Anthropic-compatible provider, added in data/providers.json:
//            { "kimi": { "label": "Kimi", "base": "https://api.moonshot.ai/anthropic", "key": "...", "models": { "sonnet": "kimi-k2" } } }
//
// A usage limit on the provider in use is recognised (isLimit) with its reset time (resetAt).
'use strict';
const fs = require('fs');

const readJson = (f) => { try { return JSON.parse(fs.readFileSync(f, 'utf8').replace(/^﻿/, '')); } catch { return null; } };

// All providers: { id, label, aliases, base, key, models, webSearch, isClaude, available, why }
function list(J) {
  const out = [{ id: 'claude', label: 'Claude', aliases: ['claude code', 'anthropic'], isClaude: true, webSearch: true }];
  const extra = readJson(J.P.data('providers.json')) || {};
  for (const [id, p] of Object.entries(extra)) {
    if (!p || id === 'claude') continue;
    out.push({ id, label: p.label || id, aliases: p.aliases || [], base: p.base, key: String(p.key || '').trim(), models: p.models || {}, webSearch: !!p.webSearch,
      why: `I need the ${p.label || id} key first, in the providers file in my data folder.` });
  }
  // (a program on this PC asks for no key; Claude Code wants a word there all the same)
  const here = (base) => { try { return /^(?:localhost|127(?:\.\d+){3}|\[::1\])$/i.test(new URL(base).hostname); } catch { return false; } };
  for (const p of out) {
    if (here(p.base)) p.key = p.key || 'none';
    p.available = p.isClaude || here(p.base) || (!!p.base && p.key.length > 10);
  }
  return out;
}
const get = (J, id) => list(J).find((p) => p.id === id) || null;

// Environment for a Claude Code process on this provider (Claude itself needs none: the proxy or his login)
function env(p) {
  if (!p || p.isClaude) return {};
  const m = p.models || {};
  const e = { ANTHROPIC_BASE_URL: p.base, ANTHROPIC_AUTH_TOKEN: p.key, API_TIMEOUT_MS: '3000000', CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: '1', NOTSKYNET_PROVIDER: p.id };
  if (m.sonnet) e.ANTHROPIC_DEFAULT_SONNET_MODEL = m.sonnet;
  if (m.opus) e.ANTHROPIC_DEFAULT_OPUS_MODEL = m.opus;
  if (m.haiku) e.ANTHROPIC_DEFAULT_HAIKU_MODEL = m.haiku;
  return e;
}

// "Usage limit reached ... reset at 2026-11-20 23:00:00", "You've hit your limit · resets 11:40pm", "monthly spend limit"
const LIMIT = /usage limit|limit reached|hit your (?:usage |session |weekly )?limit|spend(?:ing)? limit|out of (?:extra )?usage|insufficient balance|quota (?:exceeded|exhausted)|credits? (?:exhausted|used up)/i;
const isLimit = (text) => { const t = String(text || ''); return t.length < 600 && LIMIT.test(t); };
// When the limit resets, from the message; null when it does not say (a monthly spend limit: features/models/usage.js)
function resetAt(text, now = Date.now()) {
  const t = String(text || '');
  let m = /(\d{4}-\d{2}-\d{2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?/.exec(t);
  if (m) { const d = new Date(`${m[1]}T${m[2].padStart(2, '0')}:${m[3]}:${m[4] || '00'}`); if (d.getTime() > now) return d.getTime(); }
  m = /resets?\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?/i.exec(t);
  if (m) {
    let h = Number(m[1]) % 24; const min = Number(m[2] || 0), ap = (m[3] || '').toLowerCase();
    if (ap === 'pm' && h < 12) h += 12; if (ap === 'am' && h === 12) h = 0;
    const d = new Date(now); d.setHours(h, min, 0, 0);
    if (d.getTime() <= now) d.setDate(d.getDate() + 1);
    return d.getTime();
  }
  return null;
}

module.exports = { list, get, env, isLimit, resetAt };
