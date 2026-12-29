"""20-21 Nov 2026: Claude Code can run on any Anthropic-compatible provider (his Claude plan, or any entry in
data/providers.json). The harness, skills and claude.ai connectors stay; only the
model endpoint changes. A usage limit is said with its reset time; he never switches provider by himself (GLM
and the automatic switching were dropped on 21 Nov 2026). The
harness and its options are switched by name, by voice or from the settings."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const os = require('os'), fs = require('fs'), path = require('path');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'jcc-')); fs.mkdirSync(path.join(tmp, 'data'));
process.env.NOTSKYNET_HOME = tmp;
const PR = require('./app/features/models/claude-code/providers'), L = require('./app/core/engine/run/local');
const J = { P: { data: (...p) => path.join(tmp, 'data', ...p) } };
const r = {};
r.only = PR.list(J).map((p) => p.id);
fs.writeFileSync(J.P.data('providers.json'), JSON.stringify({ kimi: { label: 'Kimi', base: 'https://example.invalid/anthropic', key: '' } }));
r.noKey = PR.get(J, 'kimi').available;
fs.writeFileSync(J.P.data('providers.json'), JSON.stringify({ kimi: { label: 'Kimi', base: 'https://example.invalid/anthropic', key: 'test-key-0123456789', models: { sonnet: 'kimi-x' } } }));
r.key = PR.get(J, 'kimi').available;
const e = PR.env(PR.get(J, 'kimi')); r.env = [e.ANTHROPIC_BASE_URL, e.ANTHROPIC_AUTH_TOKEN === 'test-key-0123456789', e.ANTHROPIC_DEFAULT_SONNET_MODEL, 'ANTHROPIC_DEFAULT_HAIKU_MODEL' in e];
r.claudeEnv = Object.keys(PR.env(PR.get(J, 'claude'))).length;
fs.writeFileSync(J.P.data('providers.json'), JSON.stringify({ kimi: { label: 'Kimi', base: 'https://example.invalid/anthropic', key: 'k-0123456789abc' } }));
r.extra = PR.list(J).map((p) => p.id + ':' + p.available);
const now = new Date('2026-11-20T21:00:00').getTime();
r.limit = [PR.isLimit('API Error: 429 Usage limit reached for 5 hour. Your limit will reset at 2026-11-20 23:30:00'), PR.isLimit("You've hit your limit · resets 11:40pm"), PR.isLimit('Done, opened Spotify.')];
r.reset = [new Date(PR.resetAt('Your limit will reset at 2026-11-20 23:30:00', now)).getHours(), new Date(PR.resetAt('resets 11:40pm', now)).getMinutes(), PR.resetAt('limit reached', now)];
r.voice = ['switch to claude', 'use open code', 'switch to kimi'].map((t) => (L.localIntent(t) || {}).switchTo || null);
console.log(JSON.stringify(r));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-300:])
        return
    check("only his Claude plan unless another provider is added", o["only"] == ["claude"], str(o["only"]))
    check("no key, not available", o["noKey"] is False, "")
    check("with a key it is available", o["key"], "")
    check("the session gets the provider's endpoint, key and models", o["env"] == ["https://example.invalid/anthropic", True, "kimi-x", False], str(o["env"]))
    check("Claude itself needs no endpoint change", o["claudeEnv"] == 0, str(o["claudeEnv"]))
    check("another provider is one entry in providers.json", o["extra"] == ["claude:true", "kimi:true"], str(o["extra"]))
    check("usage limits are recognised, ordinary replies are not", o["limit"] == [True, True, False], str(o["limit"]))
    check("the reset time is read from the message, and none is made up", o["reset"][0] == 23 and o["reset"][1] == 40 and o["reset"][2] is None, str(o["reset"]))
    check("switching by voice names the harness or the provider", o["voice"] == ["claude", "open code", "kimi"], str(o["voice"]))
    src = __import__("source").app_source()
    check("a usage limit never switches provider by himself", "has hit its usage limit until about" in src and "o.swap" not in src and "retryLastRequest()" not in src.split("function handleError")[1].split("function errorLine")[0], "")
    check("hooks are given to Assistant's session only, not his global settings", "'--settings', writeSettings(J)" in src, "")
    check("Assistant's skills reach Claude Code as a plugin", "'--plugin-dir', writeSkillsPlugin(J)" in src, "")
    check("the harness manager finds every harness folder", "fs.readdirSync(J.P.MODELS)" in src and "h.id && h.create" in src, "")
