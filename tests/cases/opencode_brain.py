"""19 Nov 2026: Assistant can run on OpenCode instead of Claude Code (settings.agent). OpenCode 2's event stream must become
the same events the Claude Code session log gives, so speaking, statuses and the orb work unchanged. The events below
are the real shapes from OpenCode 2.3.2 (one request with a shell command, then an answer)."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const fs = require('fs'), os = require('os'), path = require('path');
const ROOT = process.cwd();
const OC = require('./app/features/models/opencode/server'), L = require('./app/core/engine/run/local');
const out = []; const m = new OC.EventMapper((ev) => out.push(ev));
const S = 'ses_1', ev = (type, data) => m.feed({ type, data: { sessionID: S, ...data } }, S);
ev('session.inbox.enqueued', { inboxID: 'm1' });
ev('session.text.started', { ordinal: 0 });
ev('session.text.delta', { ordinal: 0, delta: 'Running it ' });
ev('session.text.delta', { ordinal: 0, delta: 'now.' });
ev('session.tool.input.started', { id: 'c1', name: 'shell' });
ev('session.tool.called', { id: 'c1', input: { command: 'echo hello' } });
ev('session.step.ended', { finish: 'tool-calls' });
ev('session.text.started', { ordinal: 0 });
ev('session.text.delta', { ordinal: 0, delta: 'It printed hello.' });
ev('session.step.ended', { finish: 'stop' });
ev('session.execution.succeeded', {});
m.feed({ type: 'session.text.delta', data: { sessionID: 'other', ordinal: 1, delta: 'not ours' } }, S);
const r = { events: out.map((e) => e.k + (e.k === 'text' ? (e.final ? ':final:' : ':narration:') + e.text : e.k === 'tool' ? ':' + e.name + ':' + e.input.command : '')) };
r.tool = OC.claudeTool('write', { filePath: 'C:/x/data/display/a.html' });
r.kind = L.toolKind(r.tool.name, r.tool.input);
r.model = [OC.modelOf('openrouter/anthropic/claude-sonnet-4.5'), OC.modelOf(''), OC.modelOf('nonsense')];
const exe = OC.findOpencode();
r.exe = exe && fs.existsSync(exe) ? path.basename(exe) : null;
(async () => {
  const f = path.join(os.tmpdir(), 'assistant-oc-test-config.json');
  const s = new OC.OpenCodeServer({ assistant: ROOT, cwd: ROOT, log: () => {}, system: () => 'VOICE PROMPT',
    model: () => 'opencode/big-pickle', noProxy: true, configPath: f });
  await s.configFile();
  const cfg = JSON.parse(fs.readFileSync(f, 'utf8'));
  r.cfg = {
    plugins: (cfg.plugins || []).some((p) => /opencode\/guard/.test(p)),
    agent: cfg.default_agent === 'assistant' && /VOICE PROMPT/.test(cfg.agents.assistant.system),
    auto: cfg.agents.assistant.permissions.some((p) => p.action === '*' && p.effect === 'allow') &&
          cfg.agents.assistant.permissions.some((p) => p.action === 'question' && p.effect === 'deny'),
    quick: !cfg.agents['assistant-quick'],
    compaction: !!(cfg.compaction && cfg.compaction.auto),
    model: cfg.model === 'opencode/big-pickle',
    noProxy: !cfg.providers,
  };
  console.log(JSON.stringify(r));
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-300:])
        return
    want = ["user", "text:narration:Running it now.", "tool:Bash:echo hello", "text:final:It printed hello.", "end"]
    check("OpenCode events become Assistant events", o["events"] == want, str(o["events"]))
    check("tool names and inputs as Claude Code's", o["tool"] == {"name": "Write", "input": {"filePath": "C:/x/data/display/a.html", "file_path": "C:/x/data/display/a.html"}} and o["kind"] == "chart", str(o["tool"]) + " " + str(o["kind"]))
    check("model setting", o["model"][0] == {"providerID": "openrouter", "id": "anthropic/claude-sonnet-4.5"} and o["model"][1] is None and o["model"][2] is None, str(o["model"]))
    import shutil
    # (on a PC without OpenCode there is nothing to find: that is not a failure)
    check("OpenCode 2 binary found", o["exe"] == "opencode.exe" or (o["exe"] is None and not shutil.which("opencode")), str(o["exe"]))
    check("Assistant config: plugin, agents, auto, compaction, models", all(o["cfg"].values()), str(o["cfg"]))
    src = open(os.path.join(ROOT, "app", "features", "models", "opencode", "guard", "guard.js"), encoding="utf-8").read()
    check("the guard plugin checks where the command runs", "cwd: process.cwd()" in src and "ASSISTANT !== '1'" in src and "ctx.tool.hook('execute.before'" in src, "")
    for t, want_agent in [("switch to opencode", "opencode"), ("use claude code again", "claude code"), ("switch to chrome", None)]:
        r2 = subprocess.run(["node", "-e", f"const L=require('./app/core/engine/run/local');const r=L.localIntent({json.dumps(t)});console.log(JSON.stringify(r&&r.switchTo||null))"],
                            capture_output=True, text=True, cwd=ROOT)
        check(f"voice: {t}", json.loads(r2.stdout or "null") == want_agent, r2.stdout + r2.stderr)
