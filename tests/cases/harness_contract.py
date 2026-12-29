"""21 Nov 2026: every agent harness lives in its own folder (harnesses/<name>) and gives the app the same interface
(harnesses/README.md), so harnesses can be swapped and added. This checks each one found there."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const fs = require('fs'), path = require('path');
const P = require('./app/core/engine/settings/paths');
const MEMBERS = ['start', 'stop', 'alive', 'send', 'interrupt', 'handleError', 'errorLine', 'promptAddendum', 'options', 'checks', 'watch', 'status', 'followsLog'];
const J = { P, log: () => {}, settings: {}, save: () => {}, of: (n) => (J.settings[n] = J.settings[n] || {}), on: () => {}, emit: () => {}, s: {},
  require: (n) => require(path.join(P.APP, 'node_modules', n)), composePrompt: () => '', writePrompt: () => '', healer: { incident: () => {} } };
const out = {};
for (const name of fs.readdirSync(P.MODELS)) {
  const f = path.join(P.MODELS, name, 'index.js');
  if (!fs.existsSync(f)) continue;
  const H = require(f);
  const inst = H.create(J);
  out[name] = { id: H.id, label: !!H.label, describe: Array.isArray(H.describe(J)), missing: MEMBERS.filter((m) => !(m in inst)) };
  try { inst.stop(); } catch {}
}
console.log(JSON.stringify(out));
process.exit(0);
"""

# 22 Dec 2026, code review: the README called most of the contract optional, and the app called it without a look
BARE = r"""
const path = require('path'), fs = require('fs'), os = require('os'), { EventEmitter } = require('events');
const P = require('./app/core/engine/settings/paths');
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'bare-')); fs.mkdirSync(path.join(d, 'bare'));
fs.writeFileSync(path.join(d, 'bare', 'index.js'), "module.exports = { id: 'bare', label: 'Bare', create: (J) => { let up = false; const s = { start() { up = true; J.harnessReady(s); }, stop() { up = false; }, alive: () => up, send() {}, status: () => ({ own: 1 }) }; return s; } };");
const J = Object.assign(new EventEmitter(), { P: { ...P, MODELS: d }, settings: { harness: 'bare' }, s: {}, log() {}, bootAt: Date.now(), send() {}, onMessage() {}, onConnect() {}, say() {}, save() {}, of: () => ({}), healer: { incident() {}, resting: () => 0 }, guardProof: (cb) => cb({ ok: true }) });
delete process.env.NOTSKYNET_HUD_NO_TERM; delete process.env.NOTSKYNET_HARNESS;
require('./app/core/engine/plugs/harness')(J); J.startHarness(80, 24);
const h = J.harness; h.interrupt();
console.log(JSON.stringify({ ready: J.sessionReady(), handled: h.handleError('x', 'auth', {}), line: h.errorLine('x'), log: h.followsLog(), add: h.promptAddendum(), checks: h.checks(), own: h.status(), said: J.harnessDescribe() }));
fs.rmSync(d, { recursive: true, force: true }); process.exit(0);
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-300:])
        return
    check("both harnesses are found", {"claude-code", "opencode"} <= set(o), str(list(o)))
    for name, h in o.items():
        check(f"{name}: id matches its folder", h["id"] == name, h["id"])
        check(f"{name}: has a label and lists its options", h["label"] and h["describe"], str(h))
        check(f"{name}: offers the whole contract", not h["missing"], ", ".join(h["missing"]))
    r = subprocess.run(["node", "-e", BARE], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        b = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("a harness with only what is needed runs", False, (r.stderr or r.stdout)[-300:])
        return
    check("a harness with only what is needed runs, and what it left out is harmless",
          b["ready"] and b["handled"] is False and "can't reach" in b["line"] and b["log"] is True and b["add"] == "" and b["checks"] == [] and b["said"] == "Bare", str(b))
    check("...while what it does bring is its own", b["own"] == {"own": 1}, str(b["own"]))
