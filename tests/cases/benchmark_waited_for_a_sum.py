"""15 Dec 2026: the live benchmark (tests/live/bench.js) asks "What is seventeen times twenty-three?". Since sums are
answered by the app itself (mind/local-actions.js) that request never reaches the session and leaves no line in
logs/turns.jsonl: the benchmark waited out its whole 180 s for it and counted it as failed. Muted (the only way the
benchmark runs) the app tells its windows nothing of such an answer, so it is known by what did not happen: no line,
the orb never told to think, no tool shown, eight seconds after it was asked. Reported as "local", with no time.
Nothing is sent here: the benchmark's own parts, asked directly."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path');
const printed = []; const log = console.log; console.log = (...a) => printed.push(a.join(' '));
const B = require(path.join(process.argv[1], 'tests', 'live', 'bench.js'));
const out = { loaded: printed.length, has: Object.keys(B || {}).sort() };
const st = () => ({ thinking: false, worked: false });
// a sum: the app says nothing to its windows, for eight seconds and more
let s = st();
out.early = B.isLocal(3000, s); out.local = B.isLocal(B.LOCAL_MS, s);
// a request the session takes: the orb is told to think at once
s = st(); B.heard(s, { t: 'think', on: true });
out.thinking = B.isLocal(60000, s);
B.heard(s, { t: 'think', on: false });                    // (it stopped thinking: it is speaking, or between two steps)
out.thought = B.isLocal(60000, s);
// a tool shown and nothing else: at work
s = st(); B.heard(s, { t: 'tools', tools: [{ name: 'Bash' }] });
out.tool = B.isLocal(60000, s);
// what windows are told all day is no sign of work
s = st(); for (const m of [{ t: 'tools', tools: [] }, { t: 'voice', speaking: false, muted: true, said: '' }, { t: 'sys', cpu: 3 }, { t: 'orb' }, { t: 'cap', you: '', status: '' }, null, 'x']) B.heard(s, m);
out.noise = B.isLocal(9000, s);
// the table: a local answer is named, has no time, and is not in the medians
const line = { speech_ms: 900, speech_kind: 'answer', first_word: false, answer_ms: 900, end_ms: 1500, steps: 1, tools: 0, tokens: 100 };
B.table([{ n: 1, text: 'What is the capital of Australia?', line }, { n: 2, text: 'What is seventeen times twenty-three?', line: null, local: true, note: 'no line in time' },
  { n: 3, text: 'How long has this PC been running?', line: null, local: false, note: 'no line in time (taken for an addition, or still at work)' }]);
out.table = printed.slice(out.loaded);
log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-bench-")
    r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the benchmark's parts can be asked without running it", False, (r.stderr or r.stdout)[-600:])
        return
    check("asked for its parts, the benchmark runs nothing and prints nothing", o["loaded"] == 0 and "isLocal" in o["has"], str(o["has"]))
    check("no line and nothing at work for eight seconds: answered by the app itself", o["local"] is True and o["early"] is False, str(o))
    check("the session took it (the orb was told to think): never local, however long it takes", o["thinking"] is False and o["thought"] is False, str(o))
    check("a tool shown is work too", o["tool"] is False, str(o))
    check("what the windows are told all day is no sign of work", o["noise"] is True, str(o))
    t = o["table"]
    row = [l for l in t if "seventeen" in l]
    check("the table names it local, with no time made up", len(row) == 1 and row[0].lstrip().startswith("2  local") and not any(ch.isdigit() for ch in row[0].split("local", 1)[1].split("What is")[0]), str(row))
    check("one that simply never answered is still told apart", any("no line in time" in l and "How long" in l for l in t), str(t))
    check("the medians are of the session's turns only, and the local ones are counted beside them",
          any("medians of 1 of 3" in l for l in t) and any("without the session: 1 of 3" in l for l in t), str(t[-4:]))
    src = open(os.path.join(ROOT, "tests", "live", "bench.js"), encoding="utf-8").read()
    check("a local answer does not fail the run, and it stops waiting for it", "!r.line && !r.local" in src and "while (!line && !local &&" in src, "")
    check("still only while muted, and the token is never printed", "if (!hello || !fs.existsSync(MUTED))" in src and src.count("fs.existsSync(MUTED)") == 3
          and not any("ok.token" in l or "ep.token" in l for l in src.splitlines() if "console." in l or "die(" in l), "")
