"""23 Nov 2026: memory at hand. A request that refers to the past ("what did we decide", "like last time", "you said")
is searched in the brain before it goes out, and what was found comes with it as a [Memory: ...] line; other
requests are left alone.
23 Dec 2026: of 123 requests of a month that were searched, 39 were searched for "I said" ("I said yes", "I said go
ahead"), and 16 for a single word ("yeah", "ahead", his own name): none of those spoke of an earlier day."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    js = r"""const h = {}; const J = { P: { APP: 'none', PY: 'none' }, on: (e, f) => { h[e] = f; }, log: () => {} };
require('./app/core/memory/record/autorecall.js')(J);
const A = J.autorecall;
// what would be searched for: the words handed to the search, or null when none is made
const h2 = {}, asked = [], cp = require('child_process'), real = cp.execFile;
cp.execFile = (exe, args, o, cb) => { if (args && args[0].endsWith('recall.py')) asked.push(args[1]); setImmediate(() => cb && cb(null, 'Nothing in the brain about: x', '')); return { on() {} }; };
delete require.cache[require.resolve('./app/core/memory/record/autorecall.js')];
require('./app/core/memory/record/autorecall.js')({ P: { APP: 'none', PY: 'none', assistant: () => 'Nova', product: () => ({ assistant: 'Friday' }) }, on: (e, f) => { h2[e] = f; }, log: () => {} });
const search = (text) => { asked.length = 0; h2['request:compose']({ text, prefix: [], wait: [] }); return asked.length ? asked[0] : null; };
console.log(JSON.stringify({
  dropped: ['I said yes', 'I said go ahead', 'Yeah, I said that', 'No, I said Nova', 'What did you say?', 'Sure, what did you pick?', 'Nova, did you fix it?', 'Friday, what did you find?'].map(search),
  kept: ['What did we decide about the robot vacuum?', 'Did you book the hotel in Bergen?', 'You said the garage was too expensive', 'I told you about my knee surgery', 'Like last time, order the blue filter', 'What did we do yesterday?'].map(search),
  past: ['What did we decide about the robot vacuum?', 'Like last time, order it', 'You said the Q7 was weak', 'What was that file I edited yesterday?'].map((t) => A.PAST_RX.test(t)),
  now: ['Play some music', 'What is the weather tomorrow?', 'Open Spotify'].map((t) => A.PAST_RX.test(t)),
  q: A.query('What did we decide about the robot vacuum, Assistant?'),
}));"""
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("auto recall loads", False, r.stderr[-300:]); return
    check("talk about the past is recognised", all(o["past"]), str(o["past"]))
    check("ordinary requests are left alone", not any(o["now"]), str(o["now"]))
    check("what only repeats the last answer is not searched for", o["dropped"] == [None] * 8, str(o["dropped"]))
    check("what may speak of an earlier day is", all(o["kept"]) and o["kept"][0] == "robot vacuum", str(o["kept"]))
    check("the search words are the request's own (no filler)", o["q"] == "robot vacuum", o["q"])
    main = open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8").read()
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("it runs for every request, and he knows the [Memory: ...] line", "'../../memory/record/autorecall'" in main and "[Memory: ...]" in ins)
