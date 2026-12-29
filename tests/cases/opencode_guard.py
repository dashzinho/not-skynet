"""21 Nov 2026: the OpenCode guard plugin still pointed at the old layout (three folders up, harnesses/guard.py): with
OpenCode, every risky command would have run unchecked. The plugin is loaded here as OpenCode loads it, and must block
a risky command and let a harmless one through."""
import os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
import { pathToFileURL } from 'node:url';
import path from 'node:path';
process.env.ASSISTANT = '1';
const mod = await import(pathToFileURL(path.join(process.argv[2], 'app', 'features', 'models', 'opencode', 'guard', 'guard.js')).href);
let hook = null;
await mod.default.setup({ tool: { hook: (name, fn) => { hook = fn; } } });
const out = {};
for (const [k, cmd] of [['push', 'git push origin main'], ['echo', 'echo hi']]) {
  try { await hook({ tool: 'bash', input: { command: cmd } }); out[k] = 'allowed'; } catch (e) { out[k] = 'blocked'; }
}
console.log(JSON.stringify(out));
"""


def run(check):
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "t.mjs")
        open(f, "w", encoding="utf-8").write(JS)
        env = dict(os.environ, NOTSKYNET_HOME=os.path.join(d, "instance"))   # a scratch instance: his action log stays his
        env.pop("NOTSKYNET_ROOT", None)                        # it must find the product by itself
        r = subprocess.run(["node", f, ROOT], capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
        out = r.stdout.strip()
        check("the OpenCode guard blocks a risky command", '"push":"blocked"' in out, out + r.stderr[-200:])
        check("...and lets a harmless one through", '"echo":"allowed"' in out, out + r.stderr[-200:])
