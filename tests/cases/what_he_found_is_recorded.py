"""24 Dec 2026: "I want the brain to read everything that happen and to decide how to ingest it in the brain or not too."
Until then the brain only heard what was said aloud: the whole report of a helper or a worker, and what was done in an app,
were nowhere in the record. Now they are (memory/record/happened.js), and one that read a mail or a chat is only counted."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const fs = require('fs'), path = require('path'), ROOT = process.argv[1], HOME = process.argv[2], PY = process.argv[3];
const P = require(ROOT + '/app/core/engine/settings/paths.js'), hs = {}, rec = [], logs = [];
const J = { P: Object.assign(Object.create(P), { ROOT, PY, data: (...a) => path.join(HOME, ...a) }), L: require(ROOT + '/app/core/engine/run/local.js'), log: (m) => logs.push(m), harness: { transcript: () => path.join(HOME, 's.jsonl') },
  on: (e, f) => (hs[e] = hs[e] || []).push(f), emit: (e, a) => (hs[e] || []).forEach((f) => f(a)), brain: { record: (kind, o) => rec.push({ kind, ...o }) }, route: () => {}, sendTo: () => {}, send: () => {}, onMessage: () => {} };
const sub = path.join(HOME, 's', 'subagents'); fs.mkdirSync(sub, { recursive: true });
const LONG = 'The Porto flights are cheapest on a Tuesday. '.repeat(20).trim();
const use = (name, input) => JSON.stringify({ type: 'assistant', isSidechain: true, timestamp: new Date().toISOString(), message: { content: [{ type: 'tool_use', name, input }] } });
const say = (text) => JSON.stringify({ type: 'assistant', isSidechain: true, timestamp: new Date().toISOString(), message: { stop_reason: 'end_turn', content: [{ type: 'text', text }] } });
const helper = (id, ...lines) => { fs.writeFileSync(path.join(sub, `agent-${id}.meta.json`), JSON.stringify({ description: 'Flights ' + id, requestShape: 'background' })); fs.writeFileSync(path.join(sub, `agent-${id}.jsonl`), lines.join('\n') + '\n'); };
fs.writeFileSync(path.join(HOME, 'steam-done.jsonl'), JSON.stringify({ at: 1, what: 'before' }) + '\n');
require(ROOT + '/app/core/mind/helpers.js')(J);
require(ROOT + '/app/core/memory/record/happened.js')(J);
helper('web', use('WebSearch', { query: 'x' }), say(LONG));
helper('handed', use('WebSearch', { query: 'x' }), use('SubagentHandback', { message: LONG }));
helper('closed', use('WebSearch', { query: 'x' }), use('SubagentHandback', { message: LONG }), JSON.stringify({ type: 'user', message: { content: [{ type: 'tool_result', content: 'ok' }] } }), say('Handed over, all done.'));
helper('twice', use('WebSearch', { query: 'x' }), say(LONG));
helper('mail', use('mcp__gmail__get_thread', { id: 'x' }), say(LONG));
helper('short', say('Done.'));
J.helpers.scan();
// sent back with a word, and done again before anyone looked
const AGAIN = 'Now with bags: ' + LONG, later = new Date(Date.now() + 5000);
fs.appendFileSync(path.join(sub, 'agent-twice.jsonl'), JSON.stringify({ type: 'user', message: { content: 'and with bags?' } }) + '\n' + JSON.stringify({ ...JSON.parse(say(AGAIN)), timestamp: later.toISOString() }) + '\n');
fs.utimesSync(path.join(sub, 'agent-twice.jsonl'), later, later);
J.helpers.scan(); J.helpers.scan();
J.found({ id: 'w1', title: 'Boats', text: LONG, steps: [use('WebSearch', {})] });
J.found({ id: 'w2', title: 'Secret chat', text: LONG, steps: [use('Bash', { command: 'python whatsapp.py read Mia' })] });
J.found({ id: 'w3', title: 'Unseen', text: LONG, steps: null });
fs.appendFileSync(path.join(HOME, 'steam-done.jsonl'), JSON.stringify({ at: 2, approved_by: 'x', what: 'installed', game: 'Boat Race' }) + '\n');
fs.writeFileSync(path.join(HOME, 'spotify-done.jsonl'), JSON.stringify({ at: 3, do: 'play', name: 'Boat Song', uri: null }) + '\n');
fs.writeFileSync(path.join(HOME, 'whatsapp-done.jsonl'), JSON.stringify({ at: 4, do: 'send', to: 'Mia' }) + '\n');
J.emit('turn:end');
const end = Date.now() + 20000;
(function wait() { if (rec.length < 11 && Date.now() < end) return setTimeout(wait, 100); setTimeout(() => { console.log(JSON.stringify({ AGAIN, rec, logs, kept: fs.readFileSync(path.join(HOME, 'helpers.json'), 'utf8').includes(LONG), LONG })); process.exit(0); }, 300); })();
"""
ORDER = r"""
let n = 0; require('child_process').execFile = (a, b, c, done) => setTimeout(() => done(null, '[]'), n++ ? 10 : 400);          // the first check takes the longest
const hs = {}, rec = [], J = { P: { ROOT: process.argv[1], PY: 'x', data: () => 'nowhere' }, on: (e, f) => { hs[e] = f; }, log: (m) => rec.push(m), brain: { record: (k, o) => rec.push(o.of + o.text.trim()) } };
require(process.argv[1] + '/app/core/memory/record/happened.js')(J);
for (const [id, text] of [['a', 'first'], ['a', 'later'], ['b', 'other']]) hs.helper({ event: 'done', background: true, id, what: 'x', file: 'f', text: text + ' '.repeat(200) });
setTimeout(() => console.log(JSON.stringify(rec)), 800);
"""
RAW = r"""
const fs = require('fs'), path = require('path'), raw = require(process.argv[1] + '/app/core/memory/record/raw.js'), P = require(process.argv[1] + '/app/core/engine/settings/paths.js');
raw.append('turn', { role: 'user', text: 'one' });
const f = path.join(P.RAW, fs.readdirSync(P.RAW)[0]); fs.appendFileSync(f, '{"id":"r-cut');
delete require.cache[require.resolve(process.argv[1] + '/app/core/memory/record/raw.js')];
require(process.argv[1] + '/app/core/memory/record/raw.js').append('turn', { role: 'user', text: 'two' });
console.log(JSON.stringify(raw.recent(1).map((e) => e.text)));
"""


def run(check):
    import sys
    node = lambda js, *a, **env: subprocess.run(["node", "-e", js, ROOT, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=60, env={**os.environ, **env})
    home = tempfile.mkdtemp(prefix="assistant-found-")
    r = node(ORDER)
    check("what one of them says later is recorded later, however long the check of the first takes, and nobody else waits for it", r.stdout.strip() == '["bother","afirst","alater"]', (r.stdout + r.stderr)[-300:])
    r = node(JS, home, sys.executable, NOTSKYNET_HOME=home)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the record's test ran", False, (r.stdout + r.stderr)[-600:]); return
    got = {x.get("of"): x for x in o["rec"] if x.get("what") == "report"}
    check("a helper's report goes into the record whole, also one handed over with a tool", all(got.get(k, {}).get("text") == o["LONG"] and got[k]["title"] == f"Flights {k}" for k in ("web", "handed")), str(got)[:500])
    check("...also when it said a closing word after handing it over", got.get("closed", {}).get("text") == o["LONG"], str(got.get("closed"))[:300])
    check("one that was sent back and is done again is recorded again, once", [x["text"] for x in o["rec"] if x.get("of") == "twice"] == [o["LONG"], o["AGAIN"]], str(o["rec"])[:600])
    check("...and a worker's", got.get("w1", {}).get("text") == o["LONG"], str(got.get("w1"))[:300])
    check("one that read a mail or a chat is counted, with none of its words, and so is one whose steps are not known",
          all(got.get(k, {}).get("held") and not got[k]["text"] and not got[k]["title"] for k in ("mail", "w2", "w3")), str({k: got.get(k) for k in ("mail", "w2", "w3")})[:500])
    check("a word that it is done is no report", "short" not in got, str(list(got)))
    check("what was done in an app is recorded once, not what was there before, and nothing of a messenger", [x["text"] for x in o["rec"] if x.get("what") == "done"] == ["in steam: what installed, game Boat Race", "in spotify: do play, name Boat Song"], str(o["rec"])[-400:])
    check("the helpers' own file does not hold the reports", o["kept"] is False)
    home = tempfile.mkdtemp(prefix="assistant-raw-")
    r = node(RAW, NOTSKYNET_HOME=home)
    check("a line of the record that was cut off by a crash does not take the next one with it", r.stdout.strip().endswith('["one","two"]'), (r.stdout + r.stderr)[-400:])
