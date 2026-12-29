"""14 Dec 2026: the conversation stays free while long work runs. Two things held it in the week before:
- what he said while a turn was still open was handed to the mind with "answer every one of them in this answer, the
  earlier first": his new question waited for the whole of the running work (the next word came 16 s later at the
  median, 49 s for one in ten). The note now asks for the new request first, briefly, before the next step, and for
  the earlier work to go on after it, unless his words change or cancel it;
- 7 of 29 helpers were started in the foreground, and the conversation was held until each returned. A hook of the
  conversation's own session (features/models/claude-code/foreground.py) sends such a call back to be made in the background.
  It only ever refuses that one call, and a fault in it refuses nothing: a broken hook must not stop every helper."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOOK = os.path.join(ROOT, "app", "features", "models", "claude-code", "foreground.py")

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const CC = require(path.join(root, 'app/features/models/claude-code/index.js'));
const out = {};
// ---- the settings of the conversation's session, streaming or in a terminal ----
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-case-'));
const pre = (o) => JSON.parse(fs.readFileSync(CC.writeSettings({ of: () => o, P: Object.assign({}, P, { RUN: tmp }) }), 'utf8')).hooks.PreToolUse
  .filter((h) => JSON.stringify(h.hooks).includes('foreground.py')).map((h) => h.matcher);
out.settings = [pre({ stream: true }), pre({})];
fs.rmSync(tmp, { recursive: true, force: true });
// ---- said while a turn is open ----
const hs = {}, sent = [];
const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
  log: () => {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
  say: () => true, isSpeaking: () => false, isMuted: () => false, speechEndedAt: () => 0, lastSayAt: () => 0, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {},
  walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), harness: { interrupt: () => {}, handleError: () => false, errorLine: () => '' }, hush: () => {}, tellEar: () => {},
  sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
  brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, helpers: { scan: () => {}, list: () => [], active: () => [] } };
require(path.join(root, 'app/core/mind/replies.js'))(J);
require(path.join(root, 'app/core/mind/requests.js'))(J);
J.submit('go through the whole of last year and build me the overview page');
J.s.thinking = true;
J.submit('what time does the pharmacy close today');
setTimeout(() => {
  const n = sent[1] || '';
  out.note = [sent.length, /build me the overview page/.test(n), /answer it now/.test(n) && /before your next step/.test(n), /carry on with what you were doing/.test(n),
    /changes or cancels/.test(n), /the earlier first/.test(n), /what time does the pharmacy close today\]$/.test(n)];
  console.log(JSON.stringify(out)); process.exit(0);
}, 2100);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-free-")
    env = dict(os.environ, NOTSKYNET_HOME=home, ASSISTANT="1", PYTHONUTF8="1")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the answered-while-he-works test ran", False, (r.stdout + r.stderr)[-600:])
        return
    check("what he says while a turn is open reaches the mind with the earlier request named",
          o["note"][:2] == [2, True] and o["note"][6] is True, str(o["note"]))
    check("...and is to be answered now, before the next step, with the earlier work carried on after it",
          o["note"][2:4] == [True, True], str(o["note"]))
    check("...unless his words change or cancel what he asked before", o["note"][4] is True, str(o["note"]))
    check("...and no longer after the whole of the earlier answer", o["note"][5] is False, str(o["note"]))

    def hook(event, raw=None, e=None):
        if not os.path.exists(HOOK):
            return "missing", ""
        r = subprocess.run([sys.executable, HOOK], input=(raw if raw is not None else json.dumps(event)).encode("utf-8"),
                           capture_output=True, env=e or env, cwd=ROOT, timeout=60)
        out = r.stdout.decode("utf-8", "replace").strip()
        if not out:
            return ("pass" if r.returncode == 0 else f"error {r.returncode}"), ""
        try:
            h = json.loads(out)["hookSpecificOutput"]
            return h["permissionDecision"], h.get("permissionDecisionReason", "") + ("" if h.get("hookEventName") == "PreToolUse" else " (no event name)")
        except Exception:
            return "garbled", out[:200]

    brief = {"description": "last year's overview", "prompt": "Build the page.", "subagent_type": "general-purpose"}
    ev = lambda inp, tool="Agent", **more: {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": inp, **more}
    d, why = hook(ev(brief))
    check("a helper the conversation starts in the foreground is sent back, with the way to start it",
          d == "deny" and "run_in_background: true" in why and "one short sentence" in why and "no event name" not in why, f"{d}: {why}")
    check("...under the tool's older name too, and when it says foreground outright",
          hook(ev(brief, "Task"))[0] == "deny" and hook(ev(dict(brief, run_in_background=False)))[0] == "deny", "")
    check("started in the background, it goes through with nothing said", hook(ev(dict(brief, run_in_background=True))) == ("pass", ""), "")
    check("a helper's own helper is not this hook's business", hook(ev(brief, agent_id="a1")) == ("pass", ""), "")
    check("no other tool is touched", [hook(ev({"command": "dir"}, t))[0] for t in ("Bash", "TaskStop", "AgentOutput")] == ["pass"] * 3, "")
    odd = [hook(None, raw=x)[0] for x in ("", "not json {", "[1, 2]", '"Agent"', '{"tool_name": "Agent", "tool_input": "x"}', '{"tool_name": 7, "tool_input": null}')]
    check("an event that cannot be read stops no helper (the hook only ever adds a refusal)", odd == ["pass"] * 6, str(odd))
    check("outside Assistant's own session it does nothing", hook(ev(brief), e={k: v for k, v in env.items() if k != "ASSISTANT"})[0] == "pass", "")
    check("the conversation's session is given the hook for the tool that starts helpers, streaming or not",
          o["settings"] == [["Agent|Task|Bash|PowerShell|Read|Grep|Glob|WebFetch|WebSearch|mcp__.*"]] * 2, str(o["settings"]))
    ix = open(os.path.join(ROOT, "app", "features", "models", "claude-code", "index.js"), encoding="utf-8").read()
    side = ix.split("function writeSideSettings(")[1].split("\nfunction ")[0] if "function writeSideSettings(" in ix else "foreground.py"
    check("a run beside the conversation is not given it (nobody waits for its words)", "foreground.py" not in side, "")
