"""23 Dec 2026: in a terminal session the prompt just sent is found in the session's log by its first 60 characters. One
that began like the one before it (two parts of a long day, handed to the nightly tidy) and was slow to reach the log
was taken for that earlier one: its answer was read a second time, and the turn counted as over before it had begun."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const fs = require('fs'), path = require('path');
const { TranscriptWatcher } = require('./app/features/models/claude-code/transcript');
const dir = process.argv[1], log = path.join(dir, 's.jsonl');
const seen = [], w = new TranscriptWatcher({ dir, log: () => {}, onEvent: (e) => { if (e.k !== 'usage') seen.push(e.k === 'user' ? e.text.slice(-6) : e.text || e.k); } });
const START = 'The nightly tidy hands over a long day, and each part of it begins with these very words: ';
const add = (o) => fs.appendFileSync(log, JSON.stringify(o) + '\n');
const user = (t) => add({ type: 'user', message: { content: t } });
const answer = (t, id) => add({ type: 'assistant', uuid: id, message: { id, stop_reason: 'end_turn', content: [{ type: 'text', text: t }] } });
const late = () => Date.now() - 1000;                       // (sent a second ago, so the logs are searched for it)
w.expect(START + 'part 1', late()); user(START + 'part 1'); w.poll(); answer('one', 'a'); w.poll();
const first = seen.splice(0);
w.expect(START + 'part 2', late()); w.poll(); w.poll();
const before = seen.splice(0);
user(START + 'part 2'); answer('two', 'b'); w.poll();
console.log(JSON.stringify({ first, before, after: seen, live: w.live() }));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, tempfile.mkdtemp(prefix="assistant-samewords-")], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = {"error": r.stderr[-400:]}
    check("the answer to the first is read once", o.get("first") == ["one", "end"], str(o))
    check("nothing is over while a second that begins the same is not in the log yet", o.get("before") == [], str(o))
    check("...and its own answer is read when it is", o.get("after") == ["part 2", "two", "end"] and o.get("live"), str(o))
