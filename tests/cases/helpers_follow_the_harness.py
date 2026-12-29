"""19 Dec 2026: the first word, the second lane and the screen pilot were Claude models unless a setting named a
service, so someone who thinks with OpenCode or Codex had none of the three until they edited a file. With nothing
set a helper now runs on the harness in use: each harness says what a small session of its own is ("mini",
features/models/README.md), and mind/helpermodel.js fill() decides. Tried against a real OpenCode the same day: a helper agent
answers there, a permission list did not take its tools away, and the guard plug-in is told which agent is calling;
so a helper's tools are refused by the guard (OpenCode: any agent named helper-*; Codex: a mark in the environment).
And a helper on something too slow for it rests instead of asking in vain on every request."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), os = require('os'), fs = require('fs'), { EventEmitter } = require('events');
const H = require('./app/core/mind/helpermodel'), { MiniSession, LATES } = require('./app/features/models/claude-code/minisession');
const OCH = require('./app/features/models/opencode'), OC = require('./app/features/models/opencode/server'), CX = require('./app/features/models/codex');
const P = require('./app/core/engine/settings/paths');
const out = {};
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
setInterval(() => {}, 1000);      // (a small session's own timers do not hold the process open: this does, until the end)
(async () => {
  // ---- what fills a part ----
  const mk = (chosen, settings) => ({ settings, of: (n) => (settings[n] = settings[n] || {}), harnessChosen: () => chosen, log: () => {},
    harnesses: new Map([['claude-code', { mini: (J, o) => ({ id: 'claude:' + (o.model || (o.weight === 'full' ? 'sonnet' : 'haiku')), model: o.model || (o.weight === 'full' ? 'sonnet' : 'haiku'), exe: 'c' }) }],
      ['opencode', OCH], ['codex', { mini: (J, o) => (o.sees ? null : { id: 'codex:' + (o.model || 'its model'), model: o.model || 'codex', make: () => null }) }], ['bare', {}]]) });
  const f = (chosen, settings, part, v) => { const r = H.fill(mk(chosen, settings), part, v); return r && { id: r.id, via: r.via || '', exe: r.exe || '', make: typeof r.make }; };
  out.fill = {
    claude: [f('claude-code', {}, 'front'), f('claude-code', {}, 'lane')],
    opencode: [f('opencode', {}, 'front'), f('opencode', { opencode: { helperModel: 'opencode/small' } }, 'lane'), f('opencode', {}, 'eyes')],
    codex: [f('codex', {}, 'pilot'), f('codex', {}, 'eyes')],
    named: [f('opencode', { frontModel: 'haiku' }, 'front'), f('opencode', { frontModel: 'claude:sonnet' }, 'front'), f('claude-code', { laneModel: 'codex:gpt-small' }, 'lane'), f('claude-code', { laneModel: 'openai:gpt-4o-mini' }, 'lane'), f('claude-code', {}, 'pilot', 'opencode:a/b')],
    none: [f('bare', {}, 'front'), f('nobody', {}, 'front')],
  };
  // ---- what a helper says it is, and letting go when what fills it changes ----
  { const J = Object.assign(new EventEmitter(), mk('claude-code', {})); let s = { fillId: 'claude:haiku' }, dropped = 0;
    H.declare(J, 'front', 'BE BRIEF'); H.follow(J, 'front', () => s, () => { dropped++; s = null; });
    J.emit('session:start'); const same = dropped; J.harnessChosen = () => 'opencode'; J.emit('session:start');
    out.follow = { declared: J.helperParts.front.system, same, after: dropped }; }
  // ---- a small session on a transport its harness makes; and the rest when it is never in time ----
  class T { constructor(h) { this.h = h; this.up = false; this.busy = false; } start() { this.up = true; } alive() { return this.up; } stop() { this.up = false; } interrupt() {}
    send(t) { if (T.mute) return true; setTimeout(() => { this.h.onEvent({ k: 'text', text: 'heard ' + t, final: true }); this.h.onEvent({ k: 'end' }); }, 5); return true; } }
  { const logs = []; let made = null;
    const m = new MiniSession({ name: 'x', model: 'whatever', system: 'SYS', renewAfter: 99, restRetryMs: 9e6, log: (l) => logs.push(l), make: (h) => (made = h, new T(h)) });
    m.start(); const a = await m.ask('one', 500);
    T.mute = true; const lates = []; for (let i = 0; i < LATES; i++) lates.push((await m.asked('q', 5)).why);
    out.mini = { a, system: made && made.system, lates, off: m.off, rested: logs.some((l) => /too late/.test(l)), after: (await m.asked('q', 5)).why }; m.stop(); clearTimeout(m.retry); T.mute = false; }
  // ---- OpenCode: the agents it is started with, and a helper's session on the conversation's server ----
  { const d = fs.mkdtempSync(path.join(os.tmpdir(), 'ocm-')), cf = path.join(d, 'oc.json');
    await new OC.OpenCodeServer({ noProxy: true, configPath: cf, system: () => 'MAIN', model: () => '', helpers: () => ({ front: 'FRONT SYS', lane: 'LANE SYS' }) }).configFile();
    const cfg = JSON.parse(fs.readFileSync(cf, 'utf8'));
    out.agents = { names: Object.keys(cfg.agents).sort(), front: cfg.agents['helper-front'].system, main: cfg.agents.assistant.system, first: cfg.default_agent }; }
  { const calls = []; let feed = null, up = true;
    const S = { sid: 'main', alive: () => up, current: () => 'opencode/big', chosen: () => 'opencode/big', listen: (fn) => { feed = fn; return () => { feed = null; }; },
      server: { request: (m, p, b) => { calls.push([m, p, b]); return p === '/session' ? Promise.resolve({ id: 'h1' }) : S.fail ? Promise.reject(new Error('503')) : Promise.resolve({}); } } };
    const evs = [], exits = [];
    const got = OCH.mini({ of: () => ({}), harness: { id: 'opencode', session: () => S } }, { part: 'front', model: '' });
    const t = got.make({ system: 'x', log: () => {}, onEvent: (e) => evs.push(e), onExit: (w) => exits.push(w) });
    t.start(); await wait(20);
    const sent = t.send('hello'), again = t.send('second while busy'), pic = t.send({ text: 'x', images: [{ type: 'image/png', data: 'AA' }] });
    feed({ type: 'session.text.ended', data: { sessionID: 'other', ordinal: 0, text: 'not mine' } });
    feed({ type: 'session.tool.called', data: { sessionID: 'h1', id: 't1', name: 'shell', input: {} } });
    feed({ type: 'session.text.started', data: { sessionID: 'h1', ordinal: 0 } });
    feed({ type: 'session.text.ended', data: { sessionID: 'h1', ordinal: 0, text: 'On it.' } });
    feed({ type: 'session.step.ended', data: { sessionID: 'h1', finish: 'stop' } });
    feed({ type: 'session.execution.succeeded', data: { sessionID: 'h1' } });
    const first = evs.splice(0);
    t.send('again'); feed({ type: 'session.execution.failed', data: { sessionID: 'h1', error: { message: 'Free usage limit reached' } } });
    const failed = evs.splice(0);
    S.fail = true; t.send('third'); await wait(20); const refused = evs.splice(0); S.fail = false;
    up = false; await wait(3300);
    out.ocmini = { open: calls[0], sent, again, pic, prompt: calls[1], first, failed, refused, exits, alive: t.alive() }; }
  // ---- OpenCode's guard plug-in: a helper's agent has no tool ----
  { const g = (await import('file:///' + path.resolve('app/features/models/opencode/guard/guard.js').replace(/\\/g, '/'))).default; let hook = null;
    await g.setup({ tool: { hook: (n, fn) => { hook = fn; } } });
    const tryIt = (ev, env) => { const old = process.env.ASSISTANT; if (env) process.env.ASSISTANT = env; else delete process.env.ASSISTANT; try { hook(ev); return ''; } catch (e) { return e.message; } finally { if (old === undefined) delete process.env.ASSISTANT; else process.env.ASSISTANT = old; } };
    out.guard = { helper: tryIt({ agent: 'helper-front', tool: 'shell', input: { command: 'echo ok' } }, '1'), outside: tryIt({ agent: 'helper-front', tool: 'shell', input: { command: 'echo ok' } }, ''),
      main: tryIt({ agent: 'assistant', tool: 'bash', input: { command: 'echo ok' } }, '1') }; }
  // ---- Codex: a helper is a `codex exec` that only reads, marked so the guard refuses every tool, and not before the guard has proved itself ----
  { const J = { P, of: () => ({ helperModel: '' }), log: () => {} }; const spawned = [];
    const spawn = (exe, args, o) => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stdout.setEncoding = () => {}; p.stderr = new EventEmitter(); p.stderr.setEncoding = () => {}; p.pid = 0;
      p.stdin = { end: (t) => { spawned.push({ args, env: o.env, cwd: o.cwd, text: t });
        setTimeout(() => { for (const j of [{ type: 'thread.started', thread_id: 'th1' }, { type: 'item.started', item: { type: 'command_execution', id: 'c', command: 'echo x' } }, { type: 'item.completed', item: { type: 'agent_message', text: 'Checking.' } }, { type: 'turn.completed', usage: { input_tokens: 5, output_tokens: 2 } }]) p.stdout.emit('data', JSON.stringify(j) + '\n'); p.emit('exit', 0); }, 5); } };
      return p; };
    const run = async (proof) => { const evs = [], exits = []; const t = new CX.CodexMini({ J, part: 'front', model: '', system: 'FRONT SYS', log: () => {}, onEvent: (e) => evs.push(e), onExit: (w) => exits.push(w), spawn, bin: { exe: 'codex', pre: [] }, proof });
      t.start(); await wait(10); const sent = t.send('hello'); await wait(40); const r = { sent, evs: evs.map((e) => e.k + (e.final ? '!' : '') + (e.text ? ':' + e.text : '')), exits, alive: t.alive() }; t.stop(); return r; };
    const ok = await run((py, guard, cb) => cb(true)), n = spawned.length, no = await run((py, guard, cb) => cb(false));
    const a = spawned[0] || { args: [], env: {} };
    out.codex = { ok, no, spawnedAfterNo: spawned.length - n, readonly: a.args[a.args.indexOf('-s') + 1], marked: a.env.NOTSKYNET_HELPER, assistant: a.env.ASSISTANT, key: 'NOTSKYNET_KEY' in a.env, cwd: a.cwd === os.tmpdir(),
      instructions: fs.readFileSync(P.data('codex-helper-front.md'), 'utf8'), hooked: a.args.some((x) => /hooks\.PreToolUse/.test(x)) }; }
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ fatal: String(e && e.stack || e).slice(0, 600) })); process.exit(0); });
"""


def run(check):
    env = dict(os.environ, NOTSKYNET_KEY="secret-for-the-test")
    env.pop("ASSISTANT", None)
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", env=env, timeout=120)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        assert "fatal" not in o, o["fatal"]
    except Exception as e:
        check("the helper checks ran", False, (str(e) + " " + (r.stderr or r.stdout))[-500:])
        return
    f = o["fill"]
    check("nothing set, on Claude Code: Claude's small model for a light part, the larger for a full one", [x["id"] for x in f["claude"]] == ["claude:haiku", "claude:sonnet"] and f["claude"][0]["exe"] == "c", str(f["claude"]))
    check("nothing set, on OpenCode: a session of OpenCode's own, on the model it runs on or the helper model set for it", [x and x["id"] for x in f["opencode"][:2]] == ["opencode:its model", "opencode:opencode/small"] and f["opencode"][0]["make"] == "function" and f["opencode"][0]["via"] == "opencode", str(f["opencode"]))
    check("nothing set, on Codex: a session of Codex's own", f["codex"][0] and f["codex"][0]["id"] == "codex:its model", str(f["codex"]))
    check("what is shown a picture is not filled by a harness that cannot show one", f["opencode"][2] is None and f["codex"][1] is None, str(f))
    check("a bare name is still a Claude model, whatever the harness; claude:, codex: and opencode: name a harness's model; a service is asked over HTTP",
          [x and x["id"] for x in f["named"]] == ["claude:haiku", "claude:sonnet", "codex:gpt-small", "openai:gpt-4o-mini", "opencode:a/b"] and f["named"][3]["make"] == "undefined", str(f["named"]))
    check("a harness with no small session of its own, or one that does not exist, fills nothing", f["none"] == [None, None], str(f["none"]))
    check("a helper declares its instructions, and lets go of its session only when what fills it has changed", o["follow"] == {"declared": "BE BRIEF", "same": 0, "after": 1}, str(o["follow"]))
    m = o["mini"]
    check("a small session runs on the transport its harness made, handed the helper's instructions", m["a"] == "heard one" and m["system"] == "SYS", str(m))
    check("nothing in time six times running: it rests, says why once, and is not asked again", m["lates"] == ["late"] * 6 and m["off"] is True and m["rested"] and m["after"] == "off", str(m))
    a = o["agents"]
    check("OpenCode is started with an agent for every helper, each with its own instructions, and his own agent first", a == {"names": ["assistant", "helper-front", "helper-lane"], "front": "FRONT SYS", "main": "MAIN", "first": "assistant"}, str(a))
    c = o["ocmini"]
    check("a helper on OpenCode is a session of its own, as its agent, on the model the conversation is on", c["open"][:2] == ["POST", "/session"] and c["open"][2]["agent"] == "helper-front" and c["open"][2]["model"] == {"providerID": "opencode", "id": "big"}, str(c["open"]))
    check("...one request at a time, never a picture", c["sent"] is True and c["again"] is False and c["pic"] is False and c["prompt"][1] == "/session/h1/prompt" and c["prompt"][2] == {"text": "hello"}, str(c))
    check("...what it wrote comes back as its answer (another session's words and its own tool calls do not)", [(e["k"], e.get("text"), e.get("final")) for e in c["first"]] == [("text", "On it.", True), ("end", None, None)], str(c["first"]))
    check("...a request that failed, at the model or on the way to it, is marked as no answer", [e.get("err") for e in c["failed"] if e["k"] == "text"] == ["request"] and [e.get("err") for e in c["refused"] if e["k"] == "text"] == ["request"], str(c["failed"]) + str(c["refused"]))
    check("...and when the server it was on stops, the session says it is gone", len(c["exits"]) == 1 and c["alive"] is False, str(c["exits"]))
    g = o["guard"]
    check("OpenCode's guard refuses every tool call of a helper's agent, lets his own harmless one through, and does nothing outside an assistant's session",
          "no tools" in g["helper"] and g["outside"] == "" and g["main"] == "", str(g))
    x = o["codex"]
    check("a helper on Codex: only reads, marked for the guard, none of the app's keys, in a folder that is nobody's, its own instructions, the guard's hook",
          x["readonly"] == "read-only" and x["marked"] == "1" and x["assistant"] == "1" and x["key"] is False and x["cwd"] and x["instructions"] == "FRONT SYS" and x["hooked"], str({k: v for k, v in x.items() if k not in ("ok", "no")}))
    check("...its answer is what it wrote; what it tried to run is not passed on", x["ok"]["sent"] is True and "text!:Checking." in x["ok"]["evs"] and "end" in x["ok"]["evs"] and not any(e.startswith("tool") for e in x["ok"]["evs"]), str(x["ok"]))
    check("...and it is not started when the guard has not proved itself through Codex's hook", x["no"]["sent"] is False and len(x["no"]["exits"]) == 1 and x["spawnedAfterNo"] == 0, str(x["no"]))
    # the guard, asked the way Codex asks, for a helper
    py = os.environ.get("NOTSKYNET_PY_STDLIB") or sys.executable
    call = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "echo ok"}})
    h = subprocess.run([py, os.path.join(ROOT, "app", "features", "models", "codex", "guard.py")], input=call, capture_output=True, text=True, env=dict(os.environ, NOTSKYNET_HELPER="1"), timeout=60)
    n = subprocess.run([py, os.path.join(ROOT, "app", "features", "models", "codex", "guard.py")], input=call, capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "NOTSKYNET_HELPER"}, timeout=60)
    check("Codex's guard refuses even a harmless command from a helper, and still lets the conversation's through", '"deny"' in h.stdout and "no tools" in h.stdout and '"deny"' not in n.stdout and n.returncode == 0, (h.stdout + " | " + n.stdout + n.stderr)[-300:])
