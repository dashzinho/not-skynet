"""19 Dec 2026: Codex as a harness (app/features/models/codex/), for someone with a ChatGPT plan and no Claude one. What matters
most is the guard. Tried against the real Codex 0.179: a hook it does not trust or cannot start is skipped without a
word and the command runs. So the harness must be refused by the guard, through the command line Codex will use,
before it takes a request; and the adapter refuses whatever it cannot check. Codex itself is not on a test machine:
the session is tried here against a stand-in program that writes what Codex writes."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GUARD = os.path.join(ROOT, "app", "features", "models", "codex", "guard.py")

STANDIN = r"""
// what `codex exec --json` writes, for the arguments it was given
const fs = require('fs');
const a = process.argv.slice(2), at = a.indexOf('resume'), thread = at >= 0 ? a[at + 1] : 'thread-1';
let said = ''; process.stdin.on('data', (d) => said += d); process.stdin.on('end', () => {
  fs.appendFileSync(process.env.STANDIN_LOG, JSON.stringify({ args: a, said }) + '\n');
  const w = (o) => process.stdout.write(JSON.stringify(o) + '\n');
  if (/fail/.test(said)) { process.stderr.write('Error: Not logged in. Run `codex login`\n'); process.exit(1); }
  w({ type: 'thread.started', thread_id: thread });
  w({ type: 'item.completed', item: { id: 'i0', type: 'error', message: 'a warning nobody needs to hear', severity: 'warning' } });
  w({ type: 'turn.started' });
  if (/slow/.test(said)) { setTimeout(() => {}, 60000); return; }
  w({ type: 'item.completed', item: { id: 'i1', type: 'agent_message', text: 'Let me look.' } });
  w({ type: 'item.started', item: { id: 'i2', type: 'command_execution', command: '"C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" -Command \'Get-Date\'', status: 'in_progress' } });
  w({ type: 'item.completed', item: { id: 'i2', type: 'command_execution', command: 'x', aggregated_output: 'now', exit_code: 0, status: 'completed' } });
  w({ type: 'item.completed', item: { id: 'i3', type: 'agent_message', text: 'It is noon.' } });
  w({ type: 'turn.completed', usage: { input_tokens: 100, cached_input_tokens: 60, output_tokens: 7 } });
});
"""

JS = r"""
const path = require('path'), fs = require('fs');
const [root, standin, log, py, guard] = process.argv.slice(2);
const H = require(path.join(root, 'app/features/models/codex/index.js'));
const out = {}, evs = [];
const until = (f) => new Promise((r) => { const t = setInterval(() => { if (f()) { clearInterval(t); r(); } }, 20); });
(async () => {
  const hook = H.hookConfig(py, guard);
  out.hook = hook; out.apostrophe = H.hookConfig("C:\\it's\\python.exe", guard);
  out.ready = await new Promise((r) => H.guardReady(py, guard, r));
  out.missing = await new Promise((r) => H.guardReady(py, guard + '.gone', r));
  out.silent = await new Promise((r) => H.guardReady(py, path.join(path.dirname(standin), 'silent.py'), r));
  const s = new H.CodexSession({ bin: { exe: 'node', pre: [standin] }, cwd: path.dirname(standin), instructions: 'C:/x/instructions.md', hook, model: () => 'gpt-test', sandbox: () => 'danger-full-access',
    log: () => {}, onOut: () => {}, onEvent: (e) => evs.push(e), env: { ...process.env, STANDIN_LOG: log } });
  out.before = s.send('too early');
  s.start();
  s.send('what time is it'); s.send('and tomorrow');                 // the second waits for the first
  await until(() => evs.filter((e) => e.k === 'end').length === 2);
  out.events = evs.map((e) => [e.k, e.name || e.text || '', e.final === undefined ? null : e.final, e.input ? e.input.command : null, e.k === 'usage' ? [e.tokens, e.input, e.cache_read, e.output] : null]);
  out.thread = s.thread;
  evs.length = 0; s.send('please fail'); await until(() => evs.some((e) => e.k === 'end'));
  out.failed = evs.filter((e) => e.k === 'text').map((e) => [e.text, e.final, e.err]);
  evs.length = 0; s.send('slow one'); await until(() => s.busy()); await new Promise((r) => setTimeout(r, 400)); s.abort(); await until(() => evs.some((e) => e.k === 'end'));
  out.cut = evs.map((e) => e.k); out.idle = !s.busy();
  out.calls = fs.readFileSync(log, 'utf8').trim().split('\n').map((l) => JSON.parse(l));
  out.tools = [H.toolOf({ type: 'file_change', changes: [{ path: 'a.txt' }] }), H.toolOf({ type: 'web_search', query: 'q' }), H.toolOf({ type: 'mcp_tool_call', server: 'mail', tool: 'send' }), H.toolOf({ type: 'reasoning' })].map((t) => t && t.name);
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def judged(call, **env):
    e = {k: v for k, v in os.environ.items() if k != "ASSISTANT"}
    e.update(NOTSKYNET_ROOT=ROOT, **env)
    r = subprocess.run([sys.executable, GUARD], input=call if isinstance(call, str) else json.dumps(call), capture_output=True, text=True, timeout=120, env=e, encoding="utf-8", errors="replace")
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])["hookSpecificOutput"]["permissionDecisionReason"] if r.stdout.strip() else ""
    except Exception:
        return "?" + r.stdout[:200]


def run(check):
    import consent
    # ---- the guard, as Codex hands it a tool call (every command here is only judged, never run) ----
    home = os.path.expanduser("~")
    check("a harmless command goes through", judged({"tool_name": "Bash", "tool_input": {"command": "echo hello"}, "cwd": home}) == "", "")
    why = judged({"tool_name": "Bash", "tool_input": {"command": "git push --force"}, "cwd": home})
    check("a command the guard stops is stopped through Codex too, with the same words, and without being told it is an assistant's session", "git history" in why and "the app is asking them now" in why, why[:160])
    consent.clear_ask()
    why = judged({"tool_name": "apply_patch", "tool_input": {"command": "*** Begin Patch\n*** Update File: %s\n@@\n+x = 1\n*** End Patch" % os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")}, "cwd": home})
    check("a patch is judged file by file: one to the product's own guard is refused", why and "?" not in why[:1] and "could not check" not in why, why[:160])
    check("a patch to a scratch file goes through", judged({"tool_name": "apply_patch", "tool_input": {"command": "*** Begin Patch\n*** Add File: notes-for-a-test.txt\n+hello\n*** End Patch"}, "cwd": tempfile.gettempdir()}) == "", "")
    check("what cannot be checked is refused: a patch that names no file, a command that is none, input that is not an event",
          all("could not check" in judged(c) for c in ({"tool_name": "apply_patch", "tool_input": {"command": "nothing"}}, {"tool_name": "Bash", "tool_input": {}}, "zzz")), "")
    check("its own plan and notes reach nothing and are not judged", judged({"tool_name": "update_plan", "tool_input": {"plan": []}}) == "", "")
    check("asked the question the harness asks, the guard answers that it judges", judged({"tool_name": "__selfcheck__"}) == "selfcheck: ok", judged({"tool_name": "__selfcheck__"}))
    # ---- the session ----
    with tempfile.TemporaryDirectory() as tmp:
        standin, log, t = os.path.join(tmp, "standin.js"), os.path.join(tmp, "calls.jsonl"), os.path.join(tmp, "t.js")
        open(standin, "w", encoding="utf-8").write(STANDIN)
        open(t, "w", encoding="utf-8").write(JS)
        open(os.path.join(tmp, "silent.py"), "w").write("pass\n")
        r = subprocess.run(["node", t, ROOT, standin, log, sys.executable, GUARD], capture_output=True, text=True, timeout=240, encoding="utf-8", errors="replace")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the Codex session runs", False, (r.stderr or r.stdout)[-500:])
        return
    check("before a request is taken the guard is asked through Codex's own hook line, and must refuse", o["ready"] is True, "")
    check("a guard that is not there, or that says nothing, is not a guard: the harness would not start", o["missing"] is False and o["silent"] is False, str((o["missing"], o["silent"])))
    check("the hook is written the way Codex's PowerShell runs it, for every tool, and not at all from a path it could not quote",
          'matcher="*"' in o["hook"] and "command='& \"" in o["hook"] and o["apostrophe"] is None, o["hook"][:200])
    ev = o["events"]
    first = ev[:ev.index(["end", "", None, None, None]) + 1]
    check("a request is told as the app expects: asked, the line before a command, the command itself, what it used, the answer, the end",
          [e[0] for e in first] == ["user", "text", "tool", "usage", "text", "end"] and first[1][1:3] == ["Let me look.", False] and first[2][1] == "Bash" and first[2][3] == "Get-Date"
          and first[3][4] == [107, 40, 60, 7] and first[4][1:3] == ["It is noon.", True], str(first))
    c = o["calls"]
    a0, a1 = c[0]["args"], c[1]["args"]
    check("Codex is started with the request on its input, his instructions in place of its own, the guard, and no sandbox prompt nobody could answer",
          a0[:2] == ["exec", "--json"] and "--dangerously-bypass-hook-trust" in a0 and "model_instructions_file='C:/x/instructions.md'" in a0 and o["hook"] in a0 and 'approval_policy="never"' in a0
          and a0[a0.index("-m") + 1] == "gpt-test" and a0[-1] == "-" and "resume" not in a0 and c[0]["said"] == "what time is it", str(a0)[:300])
    check("the next request continues the same conversation, after the first is over", a1[-3:] == ["resume", "thread-1", "-"] and c[1]["said"] == "and tomorrow" and o["thread"] == "thread-1" and o["before"] is False, str(a1[-4:]))
    check("a request Codex could not make is an error the app knows as one, never an answer", o["failed"] == [["API Error: not signed in to Codex", True, "auth"]], str(o["failed"]))
    check("stopped by the person, it says nothing more and is free for the next", o["cut"] == ["user", "end"] and o["idle"], str(o["cut"]))
    check("what else Codex does is named as the app names it", o["tools"] == ["Edit", "WebSearch", "mcp__mail__send", None], str(o["tools"]))
    gc = open(os.path.join(ROOT, "app", "core", "engine", "guard", "guardcheck.js"), encoding="utf-8").read()
    check("the adapter is among the files whose change is noticed", "'app/features/models/codex/guard.py'" in gc and "'app/features/models/codex/index.js'" in gc, "")
