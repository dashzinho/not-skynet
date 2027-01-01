"""14 Dec 2026: on the live benchmark a look-up with one PowerShell call took 2.5 to 3.1 s, up to 140 ms of it in the
hooks before the call. One of them, progress.py, starts a Python for every tool call to do two things: say the line
written before the call, which the app throws away while it follows a streaming session's own words (voice/speech.js,
/say from a hook), and write the call into the action log, which it does not do for commands and file tools (the
guard writes those). So for those tools, in a streaming session, it ran for nothing. It is now asked only for the
tools it writes down. The terminal session keeps it for every tool (there it is what speaks). The guards are as they were."""
import json, os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const root = process.argv[1];
const CC = require(path.join(root, 'app/features/models/claude-code/index.js')), P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-case-'));
const pre = (o, ran) => { const J = { of: () => o, P: Object.assign({}, P, { RUN: tmp }), _ccRun: ran }; const s = JSON.parse(fs.readFileSync(CC.writeSettings(J), 'utf8'));
  return { pre: s.hooks.PreToolUse.map((h) => [h.matcher === undefined ? null : h.matcher, path.basename(h.hooks[0].args[0]), h.hooks.length]), post: s.hooks.PostToolUse.map((h) => [h.matcher, h.hooks[0].args.map((a) => path.basename(a)).join(' ')]) }; };
const out = { stream: pre({ stream: true }), term: pre({}), back: pre({ stream: true }, { noStream: true }) };
// each guard as the session is given it: what is run, with which file of the product, and that the file is there
{ const s = JSON.parse(fs.readFileSync(CC.writeSettings({ of: () => ({ stream: true }), P: Object.assign({}, P, { RUN: tmp }) }), 'utf8'));
  const rel = (f) => path.relative(root, f).split(path.sep).join('/');
  const hook = (h) => [h.type, h.command === P.PY_STDLIB, h.args.map((a) => (path.isAbsolute(a) ? rel(a) : a)), fs.existsSync(h.args[0])];
  out.guards = s.hooks.PreToolUse.slice(0, 3).map((h) => [h.matcher, ...hook(h.hooks[0])]);
  out.gate = s.hooks.PostToolUse.map((h) => [h.matcher, h.hooks.length, ...hook(h.hooks[0])]); }
// (a matcher that is not a plain list of names is a regular expression to Claude Code: JavaScript's, as here)
const m = (out.stream.pre.find((h) => h[1] === 'progress.py') || [])[0];
out.js = typeof m === 'string' && m ? Object.fromEntries(process.argv[2].split(',').map((t) => [t, new RegExp(m).test(t)])) : null;
fs.rmSync(tmp, { recursive: true, force: true });
console.log(JSON.stringify(out)); process.exit(0);
"""
GUARDS = [["Bash|PowerShell|Monitor|Write|Edit|MultiEdit|NotebookEdit|WebFetch|WebSearch", "guard.py", 1], ["mcp__.*", "guard_send.py", 1], ["Agent|Task|Bash|PowerShell|Read|Grep|Glob|WebFetch|WebSearch|mcp__.*", "foreground.py", 1]]
POST = [["Write|Edit|MultiEdit|NotebookEdit", "changegate.py post"], ["WebFetch", "refused.py"]]
LOGGED = ["WebFetch", "WebSearch", "Agent", "Task", "Skill", "Monitor", "MultiEdit", "mcp__claude-in-chrome__navigate", "mcp__0a1b2c3d-0000-1111-2222-333344445555__send",
          "BashOutput", "ReadMcpResource", "Editor", "Something"]


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    prog = src("app", "features", "models", "claude-code", "progress.py")
    # the tools progress.py itself leaves out of the action log
    unlogged = re.findall(r'"(\w+)"', prog.split("_tool not in (")[1].split(")")[0])
    r = subprocess.run(["node", "-e", JS, ROOT, ",".join(unlogged + LOGGED)], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the session's settings are written", False, (r.stderr or r.stdout)[-400:])
        return
    s = o["stream"]["pre"]
    p = [h for h in s if h[1] == "progress.py"]
    m = p[0][0] if p else None
    hit = o["js"] or {}
    check("a streaming session: the progress hook is asked for some tools, not for every call", len(p) == 1 and isinstance(m, str) and len(m) > 0 and bool(hit), str(p))
    check("...not for PowerShell, Bash or the file tools: nothing it does for them is kept",
          bool(hit) and not any(hit[t] for t in ("PowerShell", "Bash", "Read", "Write", "Edit", "Grep", "Glob")), str(m))
    check("...for exactly the tools it leaves out of the action log, no other", bool(hit) and len(unlogged) >= 8 and not any(hit[t] for t in unlogged), f"{m} | {unlogged}")
    check("...and still for everything it writes down (the browser, connectors, the web, helpers, skills, a tool not yet invented)", bool(hit) and all(hit[t] for t in LOGGED), str(hit))
    check("what it says is thrown away there (so only the log is left to do)",
          "if (m.source === 'hook' && J.harness && J.harness.followsLog()) { res.writeHead(200).end('ok'); return; }" in src("app", "features", "voice", "speech.js")
          and "followsLog: () => (stream ? true : watcher.live())" in src("app", "features", "models", "claude-code", "index.js") and "P.say(text, hook=True)" in prog, "")
    check("the guards of a streaming session are as they were, in their order", s[:3] == GUARDS and len(s) == 4 and o["stream"]["post"] == POST, str(o["stream"]))
    t = o["term"]
    check("the terminal session keeps it for every tool, and its guards", t["pre"] == GUARDS + [[None, "progress.py", 1]] and t["post"] == POST, str(t))
    check("...and so does a session fallen back from streaming", o["back"]["pre"] == t["pre"] and o["back"]["post"] == t["post"], str(o["back"]))
    # (15 Dec 2026: this compared four lines of index.js letter for letter, their indentation included, so a guard
    # line wrapped or re-indented failed here and one pointed at another file with the same name did not. It reads
    # what the session is given: each guard is the product's own file, run by the plain Python, and the file exists.)
    cmd = lambda f, *more: ["command", True, [f, *more], True]
    check("the guards the session is given are as they were: the same tools, the product's own files, the same Python",
          o["guards"] == [["Bash|PowerShell|Monitor|Write|Edit|MultiEdit|NotebookEdit|WebFetch|WebSearch", *cmd("app/core/engine/guard/guard.py")], ["mcp__.*", *cmd("app/core/engine/guard/guard_send.py")],
                          ["Agent|Task|Bash|PowerShell|Read|Grep|Glob|WebFetch|WebSearch|mcp__.*", *cmd("app/features/models/claude-code/foreground.py")]]
          and o["gate"] == [["Write|Edit|MultiEdit|NotebookEdit", 1, *cmd("app/core/engine/guard/changegate.py", "post")], ["WebFetch", 1, *cmd("app/features/models/claude-code/refused.py")]], f'{o["guards"]} {o["gate"]}')
