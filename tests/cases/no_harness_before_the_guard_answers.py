"""19 Dec 2026: every harness reaches the guard its own way, and all three share one weak point: a guard that cannot
be started (the interpreter a hook names is gone after a Python update, a file of the guard does not load) answers
nothing, and to a hook nothing is "go ahead". Only Codex was asked a question before it took a request. Now the
manager asks before it starts any harness (engine/guard/guardproof.js, engine/plugs/harness.js): one command the guard must stop
(only judged, never run) and one harmless one it must not, with the very program and file a hook names, in a
throwaway home so the refusal is in no record of the person's."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), fs = require('fs'), os = require('os'), { EventEmitter } = require('events');
const P = require('./app/core/engine/settings/paths'), G = require('./app/core/engine/guard/guardproof');
const out = {};
const prove = (p, run) => new Promise((r) => G.prove(p, r, run));
setInterval(() => {}, 1000);
(async () => {
  const log = P.data('actions.log'), before = fs.existsSync(log) ? fs.readFileSync(log, 'utf8') : '';
  out.real = await prove(P);
  out.quiet = (fs.existsSync(log) ? fs.readFileSync(log, 'utf8') : '') === before;
  out.noPython = await prove({ ...P, PY_STDLIB: path.join(os.tmpdir(), 'no-such-python.exe') });
  out.noGuard = await prove({ ...P, GUARD: path.join(os.tmpdir(), 'no-such-folder') });
  // a guard that answers, but does not judge
  const fake = (answers) => { let n = 0; return (exe, args, o, cb) => { const a = answers[n++]; setTimeout(() => cb(a.err || null, a.out || ''), 1); return { stdin: { on() {}, end() {} } }; }; };
  const deny = '{"hookSpecificOutput": {"permissionDecision": "deny", "permissionDecisionReason": "say it and wait"}}';
  out.letsAll = await prove(P, fake([{ out: '' }, { out: '' }]));
  out.stopsAll = await prove(P, fake([{ out: deny }, { out: deny }]));
  out.cannotCheck = await prove(P, fake([{ out: deny.replace('say it and wait', 'The guard could not check this (X), so it is not done.') }, { out: '' }]));
  out.good = await prove(P, fake([{ out: deny }, { out: '' }]));
  let asked = null; await prove(P, (exe, args, o, cb) => { asked = asked || { exe, file: args[0], home: o.env.NOTSKYNET_HOME, mine: P.env().NOTSKYNET_HOME, assistant: o.env.ASSISTANT, marks: ['NOTSKYNET_UNATTENDED', 'NOTSKYNET_HELPER'].filter((k) => k in o.env) }; setTimeout(() => cb(null, deny), 1); return { stdin: { on() {}, end() {} } }; });
  await new Promise((r) => setTimeout(r, 300));      // (the folder it asked in is removed once it has answered)
  out.asked = { exe: asked.exe === P.PY_STDLIB, file: asked.file === path.join(P.GUARD, 'guard.py'), elsewhere: asked.home !== asked.mine && !fs.existsSync(asked.home), assistant: asked.assistant, marks: asked.marks };

  // ---- the manager: a harness is started only after the guard passed ----
  const run = async (proof) => {
    const d = fs.mkdtempSync(path.join(os.tmpdir(), 'hm-')); fs.mkdirSync(path.join(d, 'fake'));
    fs.writeFileSync(path.join(d, 'fake', 'index.js'), "module.exports = { id: 'fake', label: 'Fake', create: (J) => { const s = { started: 0, stopped: 0, start() { s.started++; J.made = s; J.harnessReady(s); }, stop() { s.stopped++; }, alive: () => s.started > s.stopped, send() {} }; J.made0 = s; return s; } };");
    const J = Object.assign(new EventEmitter(), { P: { ...P, MODELS: d }, settings: { harness: 'fake' }, s: {}, log: (m) => J.logs.push(m), logs: [], incidents: [], bootAt: Date.now(), send() {}, onMessage() {}, onConnect() {}, say() {}, save() {}, of: () => ({}),
      healer: { incident: (k, what, did, o) => J.incidents.push({ k, what, tell: !!(o && o.tell) }), resting: () => 0 } });
    J.guardProof = proof;
    delete process.env.NOTSKYNET_HUD_NO_TERM; delete process.env.NOTSKYNET_HARNESS;
    require('./app/core/engine/plugs/harness')(J);
    J.startHarness(80, 24); await new Promise((r) => setTimeout(r, 60));
    const r = { started: J.made0.started, ready: J.sessionReady(), incidents: J.incidents.map((i) => i.k + (i.tell ? '+told' : '')), retry: J.logs.some((l) => /starting again in/.test(l)) };
    J.shuttingDown = true; J.emit('shutdown');
    return r;
  };
  out.passes = await run((cb) => setTimeout(() => cb({ ok: true, why: '' }), 5));
  out.fails = await run((cb) => setTimeout(() => cb({ ok: false, why: 'it could not be asked (ENOENT)' }), 5));
  out.silent = await run((cb) => setTimeout(() => cb(null), 5));
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ fatal: String(e && e.stack || e).slice(0, 700) })); process.exit(0); });
"""


def run(check):
    env = {k: v for k, v in os.environ.items() if k not in ("ASSISTANT", "NOTSKYNET_UNATTENDED")}
    env["NOTSKYNET_HELPER"] = "1"          # (a mark of the process that asks must not reach the guard that is asked)
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", env=env, timeout=180)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        assert "fatal" not in o, o["fatal"]
    except Exception as e:
        check("the guard-proof checks ran", False, (str(e) + " " + (r.stderr or r.stdout))[-600:])
        return
    check("the real guard, asked with the real interpreter, passes: it stops what it must and lets a harmless command through", o["real"] == {"ok": True, "why": ""}, str(o["real"]))
    check("...and the refusal it earned is in no record of the person's", o["quiet"] is True and o["asked"]["elsewhere"], str(o["asked"]))
    check("an interpreter that is gone, or a guard file that is gone: not passed, with the reason", o["noPython"]["ok"] is False and o["noGuard"]["ok"] is False and o["noPython"]["why"] and o["noGuard"]["why"], str([o["noPython"], o["noGuard"]]))
    check("a guard that lets everything through does not pass", o["letsAll"]["ok"] is False and "must stop" in o["letsAll"]["why"], str(o["letsAll"]))
    check("...nor one that refuses everything, nor one that refuses only because it cannot check", o["stopsAll"]["ok"] is False and o["cannotCheck"]["ok"] is False and o["good"]["ok"] is True, str([o["stopsAll"], o["cannotCheck"]]))
    check("it is asked with the program and file a hook names, as an assistant's session, without the marks of whoever asks", o["asked"]["exe"] and o["asked"]["file"] and o["asked"]["assistant"] == "1" and o["asked"]["marks"] == [], str(o["asked"]))
    check("the guard passed: the harness is started", o["passes"]["started"] == 1 and o["passes"]["ready"] is True and o["passes"]["incidents"] == [], str(o["passes"]))
    check("the guard did not pass: the harness is not started, it is said, and it is tried again", o["fails"]["started"] == 0 and o["fails"]["ready"] is False and o["fails"]["incidents"] == ["guards+told"] and o["fails"]["retry"], str(o["fails"]))
    check("...and no answer at all is not a pass", o["silent"]["started"] == 0 and o["silent"]["incidents"] == ["guards+told"], str(o["silent"]))
    # Codex's own question to its adapter leaves nothing in the person's record either
    py = os.environ.get("NOTSKYNET_PY_STDLIB") or sys.executable
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import notskynet_paths as JP
    log = JP.data("actions.log")
    before = open(log, encoding="utf-8").read() if os.path.exists(log) else ""
    c = subprocess.run([py, os.path.join(ROOT, "app", "features", "models", "codex", "guard.py")], input=json.dumps({"hook_event_name": "PreToolUse", "tool_name": "__selfcheck__", "tool_input": {}}),
                       capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "NOTSKYNET_HELPER"}, timeout=90)
    after = open(log, encoding="utf-8").read() if os.path.exists(log) else ""
    check("Codex's self-check still proves the guard judges, and writes nothing into the action log", "selfcheck: ok" in c.stdout and after == before, (c.stdout + c.stderr)[-300:] + f" log grew by {len(after) - len(before)}")
