"""14 Dec 2026: what every turn of the streaming session paid for and nobody used. Measured over the week before: the
two hooks of the terminal session (the answer read aloud at the end of a turn, the chime for a typed prompt) ran on
each of 384 turns, 1.33 s at the median and 3.6 s for one in ten, and the app threw away what they sent; the Workflow
tool was sent with every step (~1.7k tokens) and used in none of 737 tool calls; a step of the model was metered once
per piece of its answer, about 1.35 times too many calls and tokens; and the search of his memory before a request
waited 1.4 s when it found nothing in time (9 of 29), though 18 of 20 that found something were done in 380 ms."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const root = process.argv[1];
const CC = require(path.join(root, 'app/features/models/claude-code/index.js')), ST = require(path.join(root, 'app/features/models/claude-code/stream.js'));
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-case-'));
const hooks = (o, ran) => {
  const J = { of: () => o, P: Object.assign({}, P, { RUN: tmp }), _ccRun: ran };
  const s = JSON.parse(fs.readFileSync(CC.writeSettings(J), 'utf8'));
  return [Object.keys(s.hooks).sort().join(' '), s.hooks.PreToolUse.length, s.permissions.deny.length > 5, JSON.stringify(s.hooks).includes('speak.ps1'), JSON.stringify(s.hooks).includes('ack.py')];
};
const out = { stream: hooks({ stream: true }), term: hooks({}), back: hooks({ stream: true }, { noStream: true }) };
fs.rmSync(tmp, { recursive: true, force: true });
// one step of the model in three pieces (its words, two tool calls), then a second step, then the next turn
const m = new ST.StreamMapper(), u = { input_tokens: 10, cache_read_input_tokens: 990 };
const as = (id, c) => ({ type: 'assistant', message: { id, usage: u, content: [c] } });
const evs = [as('m1', { type: 'text', text: 'Let me look.' }), as('m1', { type: 'tool_use', id: 't1', name: 'Read', input: {} }), as('m1', { type: 'tool_use', id: 't2', name: 'Grep', input: {} }),
  as('m2', { type: 'text', text: 'Two files.' }), { type: 'result', subtype: 'success' }, as('m3', { type: 'text', text: 'Yes.' }), as('m3', { type: 'tool_use', id: 't3', name: 'Read', input: {} }),
  { type: 'assistant', message: { usage: u, content: [{ type: 'text', text: 'No id.' }] } }, { type: 'result', subtype: 'success' }].flatMap((x) => m.feed(x));
out.meter = [evs.filter((e) => e.k === 'usage').length, evs.filter((e) => e.k === 'usage').reduce((a, e) => a + e.tokens, 0), evs.filter((e) => e.k === 'tool').map((e) => e.name).join(' '),
  evs.filter((e) => e.k === 'text').map((e) => e.text).join('|'), evs.filter((e) => e.k === 'end').length];
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the session's settings are written", False, (r.stderr or r.stdout)[-400:])
        return
    # (four before a tool: the guard, the lock on what goes out, the helper sent to the background, the progress line)
    check("a streaming session is given no hook whose work is thrown away (the guards and the change gate stay)",
          o["stream"] == ["PostToolUse PreToolUse", 4, True, False, False], str(o["stream"]))
    check("the terminal session keeps them, and so does the one fallen back from streaming",
          o["term"] == ["PostToolUse PreToolUse Stop UserPromptSubmit", 4, True, True, True] and o["back"] == o["term"], str([o["term"], o["back"]]))
    check("a step of the model is metered once, however many pieces it came in; nothing else of it is lost",
          o["meter"] == [4, 4000, "Read Grep Read", "Let me look.|Two files.|Yes.|No id.", 2], str(o["meter"]))
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    ix = src("app", "features", "models", "claude-code", "index.js")
    unused = ix.split("const UNUSED_TOOLS = [")[1].split("]")[0]
    side = ix.split("const SIDE_TOOLS = [")[1].split("]")[0]
    check("the Workflow tool is not sent with every step", "'Workflow'" in unused and "'Workflow'" not in side, unused)
    # (later on 14 Dec 2026: 400 ms, and by the app's own timer: execFile's timeout did not bound the wait.
    # tests/cases/recall_holds_the_request.py measures it)
    check("the search of his memory waits 400 ms at most, less than a request waits for its notes",
          "const LIMIT = 400;" in src("app", "core", "memory", "record", "autorecall.js") and "setTimeout(() => { settle('timeout'); late(); }, LIMIT)" in src("app", "core", "memory", "record", "autorecall.js") and "const WAIT_MAX = 1500;" in src("app", "core", "mind", "requests.js"), "")
