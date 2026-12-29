"""15 Dec 2026: the meter was blind in three places. What a step read at full price, what it read from the prompt
cache (a tenth of that) and what it wrote into the cache (more than full price) were added into one number, and what
he wrote was not counted: whether a session reads from its cache could not be seen in his own record. The two small
sessions that answer on every request (the first word, the second lane) were on no meter. And a worker's cost was
no part of the day's budget for unasked work, so a briefing he started by himself and gave to a worker cost it nothing.

Now a row has input, cache_read, cache_write and output apart (and `tokens` as it was, for every reader), the small
sessions write rows of their own ("front", "lane": numbers only), and a worker counts in the budget unless they
asked for the job. The budget's threshold and its words are as they were."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os'), { EventEmitter } = require('events');
const root = process.argv[1];
const ST = require(path.join(root, 'app/features/models/claude-code/stream.js'));
const CC = require(path.join(root, 'app/features/models/claude-code/index.js'));
const M = require(path.join(root, 'app/core/engine/run/meter.js'));
const { MiniSession } = require(path.join(root, 'app/features/models/claude-code/minisession.js'));
const out = {};
const U = { input_tokens: 12, cache_read_input_tokens: 30000, cache_creation_input_tokens: 800, output_tokens: 3 };
const step = (id, text, usage = U) => [
  { type: 'stream_event', event: { type: 'message_start', message: { id } } },
  { type: 'assistant', message: { id, content: [{ type: 'text', text }], usage } },
  { type: 'stream_event', event: { type: 'message_delta', delta: { stop_reason: 'end_turn' }, usage: { output_tokens: 140 } } }];
const turn = (id, usd) => [...step(id, 'Done.'), { type: 'result', subtype: 'success', is_error: false, result: 'Done.', total_cost_usd: usd }];
const map = new ST.StreamMapper();
const evs = turn('msg_1', 0.05).flatMap((l) => map.feed(l));
out.usage = evs.find((e) => e.k === 'usage');
out.cost = evs.find((e) => e.k === 'cost');
// a run beside the conversation: the same parts, and what it wrote from its last line
const side = CC.sideResult([
  { type: 'assistant', message: { id: 'a', content: [{ type: 'text', text: 'x' }], usage: U } },
  { type: 'assistant', message: { id: 'a', content: [{ type: 'tool_use', id: 't', name: 'Read', input: {} }], usage: U } },
  { type: 'assistant', message: { id: 'b', content: [{ type: 'text', text: 'y' }], usage: { input_tokens: 5, cache_read_input_tokens: 31000, cache_creation_input_tokens: 0, output_tokens: 2 } } },
  { type: 'result', subtype: 'success', is_error: false, result: 'Nothing new.', total_cost_usd: 0.02, usage: { output_tokens: 410 } }].map((l) => JSON.stringify(l)).join('\n'), 0);
out.side = { calls: side.calls, tokens: side.tokens, parts: side.parts };

// ---- the meter itself ----
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-meter-'));
const h = {};
const J = { P: { data: (...p) => path.join(dir, ...p) }, settings: {}, log: () => {}, on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).slice().forEach((f) => f(a)); } };
M(J);
const rows = () => { try { return fs.readFileSync(path.join(dir, 'meter.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l)); } catch { return []; } };
J.emit('request', { text: 'what is on today', raw: 'what is on today' });
out.sourceAsked = J.meter.source();
const m2 = new ST.StreamMapper();
for (const l of [...step('msg_a', 'Let me look.'), ...turn('msg_b', 0.05)]) for (const e of m2.feed(l)) J.emit('harness', e);
J.emit('turn:end');
out.row = rows()[0];
J.emit('request', { text: '[Scheduled task "Inbox watch", not asked just now.] look', quiet: true });
out.sourceScheduled = J.meter.source();
// an old harness, or one that says only how much: the row is as it always was
for (const e of [{ k: 'usage', tokens: 500 }, { k: 'end' }]) J.emit('harness', e);
J.emit('turn:end');
out.plain = rows()[1];

// ---- the budget: a worker counts, unless they asked for it ----
const t = Math.round(Date.now() / 1000), day = M.dayOf(t);
const R = [{ t, src: 'scheduled', usd: 1 }, { t, src: 'auto', usd: 0.5 }, { t, src: 'worker', usd: 2 }, { t, src: 'worker', for: 'auto', usd: 0.25 }, { t, src: 'worker', for: 'scheduled', usd: 0.25 },
  { t, src: 'worker', for: 'asked', usd: 4 }, { t, src: 'asked', usd: 8 }, { t, src: 'front', usd: 0.1 }, { t, src: 'lane', usd: 0.1 }, { t, src: 'worker' }];
out.unasked = M.unaskedByDay(R)[day];
out.budget = [M.budgetOf(undefined, { a: 1, b: 2, c: 3, d: 4, [day]: 99 }, day), M.budgetOf(3, {}, day), M.budgetOf(undefined, { a: 1 }, day)];

// ---- a small session (the first word, the second lane): what it uses is handed to its user, in numbers ----
const fake = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.stdin = { write: () => true, end: () => {}, writable: true }; p.pid = 0; return p; };
let proc = null; const metered = [];
const s = new MiniSession({ name: 'front', model: 'haiku', system: 'x', renewAfter: 2, restRetryMs: 1e6, exe: 'none', log: () => {}, spawn: () => (proc = fake()), meter: (row) => metered.push(row) });
s.start();
const say = (lines) => proc.stdout.emit('data', lines.map((l) => JSON.stringify(l)).join('\n') + '\n');
(async () => {
  const a = s.asked('one', 5000); say(turn('m1', 0.001)); await a;
  out.miniHeld = metered.length;                                  // (not a row per turn)
  const b = s.asked('two', 5000); say(turn('m2', 0.003)); await b;   // (its second turn: it is started afresh, and what it used is handed over)
  out.mini = metered.slice();
  const c = s.asked('three', 5000); say(turn('m3', 0.002)); await c;
  s.stop();
  out.miniStop = metered.slice(1);
  out.miniNoWords = !/one|two|three|Done/.test(JSON.stringify(metered));
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 600) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-meter-home-")
    env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=120, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the meter was read", False, (r.stderr or r.stdout)[-500:]); return
    if o.get("error"):
        check("the meter was read", False, o["error"]); return
    u = o["usage"]
    check("a step of the session says what it read in its parts, and `tokens` is what it was (the three that are read, added up)",
          u == {"k": "usage", "tokens": 30812, "input": 12, "cache_read": 30000, "cache_write": 800, "output": 3}, str(u))
    check("what a turn wrote is taken from the end of each step, not from its first moment", o["cost"] == {"k": "cost", "usd": 0.05, "total": True, "output": 140}, str(o["cost"]))
    check("a run beside the conversation is counted the same way: each step once, in its parts, and what it wrote from its last line",
          o["side"] == {"calls": 2, "tokens": 30812 + 31005, "parts": {"input": 17, "cache_read": 61000, "cache_write": 800, "output": 410}}, str(o["side"]))
    row = o["row"]
    check("a row of the meter has them apart, and the fields it had", row.get("src") == "asked" and row.get("calls") == 2 and row.get("tokens") == 61624
          and [row.get(k) for k in ("input", "cache_read", "cache_write", "output")] == [24, 60000, 1600, 280] and row.get("usd") == 0.05 and "total_ms" in row, str(row))
    p = o["plain"]
    check("a harness that says only how much is written down as it always was", p.get("src") == "scheduled" and p.get("name") == "Inbox watch" and p.get("tokens") == 500 and "input" not in p and "output" not in p, str(p))
    check("the meter knows what kind of request is being answered (for the work it sets going)", o["sourceAsked"] == "asked" and o["sourceScheduled"] == "scheduled", "")
    check("a worker's cost counts in the day's unasked work, unless they asked for the job; the small sessions and their own requests never do",
          abs(o["unasked"] - 4.0) < 1e-9, str(o["unasked"]))
    check("the budget itself is as it was (the setting, or one and a half times the middle of the last days, four needed)", o["budget"] == [4.5, 3, 0], str(o["budget"]))
    m = o["mini"]
    check("a small session's use is metered: one row for a stretch of turns, handed over when it is started afresh, not one per turn",
          o["miniHeld"] == 0 and len(m) == 1 and m[0].get("turns") == 2 and m[0].get("calls") == 2 and m[0].get("tokens") == 61624 and m[0].get("cache_read") == 60000
          and m[0].get("output") == 280 and abs(m[0].get("usd") - 0.003) < 1e-9, str(m))
    ms = o["miniStop"]
    check("...and when it is stopped; a new session's running total starts at nothing; never a word of what was asked or written",
          len(ms) == 1 and ms[0].get("turns") == 1 and abs(ms[0].get("usd") - 0.002) < 1e-9 and o["miniNoWords"], str(ms))
    src = lambda *q: open(os.path.join(ROOT, *q), encoding="utf-8").read()
    check("the first word and the second lane write theirs as \"front\" and \"lane\"",
          "J.meter.record({ ...row, src: 'front' })" in src("app", "core", "mind", "front.js") and "J.meter.record({ ...row, src: 'lane' })" in src("app", "core", "mind", "lane.js"), "")
    w = src("app", "core", "mind", "workers.js")
    check("a worker's row says what kind of request set it going, and has its parts", "job.for = f" in w and "src: 'worker', ...(job.for ? { for: job.for } : {})" in w and "...(r.parts || {})" in w
          and "...(r.parts || {})" in src("app", "core", "mind", "side.js"), "")
    # the report reads the same rows the same way
    where = subprocess.run([sys.executable, "-c", "import notskynet_paths as P; print(P.data('meter.jsonl'))"], capture_output=True, text=True, env=env, encoding="utf-8").stdout.strip()
    if not where:
        check("the cost report ran", False, "no place for meter.jsonl"); return
    os.makedirs(os.path.dirname(where), exist_ok=True)
    t = int(time.time()) - 60
    rows = [{"t": t, "src": "asked", "tokens": 1000, "usd": 1.0}, {"t": t, "src": "front", "turns": 9, "tokens": 900, "usd": 0.05}, {"t": t, "src": "worker", "for": "asked", "name": "Flights", "tokens": 5000, "usd": 2.0},
            {"t": t, "src": "worker", "for": "auto", "name": "Briefing", "tokens": 5000, "usd": 0.75}, {"t": t, "src": "scheduled", "name": "Inbox watch", "tokens": 100, "usd": 0.25}]
    with open(where, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(x) for x in rows) + "\n")
    q = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "run", "meter.py"), "json", "2"], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120)
    try:
        c = json.loads(q.stdout.strip().splitlines()[-1])
    except Exception:
        check("the cost report ran", False, (q.stderr or q.stdout)[-400:]); return
    asked = c["cost"].get("What you asked", {})
    check("the cost report counts them as the app does: a worker they asked for and the small sessions with what they asked, another worker with the unasked work",
          abs(asked.get("usd", 0) - 3.05) < 1e-9 and asked.get("n") == 2 and abs(sum(c["unasked_by_day"].values()) - 1.0) < 1e-9 and abs(c["cost"]["Started by himself"]["usd"] - 0.75) < 1e-9, str(c)[:400])
