"""14 Dec 2026, from a week of use: a request that referred to the past waited for the memory search, and the search's
own limit did not bound the wait (answers arrived 2.4 to 6 s after a 1400 ms limit: the venv's python.exe is a launcher,
and killing it left the real one holding the pipe). A search that ran out of time, or failed, was logged as "nothing".
Now the request waits 400 ms at most whatever the search does, and the log says which it was."""
import json, os, subprocess, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const h = {}, logs = []; const J = { P: { RECORD: process.argv[1] + '/memory', PY: process.argv[2] === 'missing' ? 'C:/no/such/python.exe' : process.execPath }, on: (e, f) => { h[e] = f; }, log: (l) => logs.push(l) };
require('./app/core/memory/record/autorecall.js')(J);
const req = { text: 'What did we decide about the robot vacuum?', prefix: [], wait: [] };
const t0 = Date.now(); h['request:compose'](req);
Promise.all(req.wait).then(() => { console.log(JSON.stringify({ ms: Date.now() - t0, waits: req.wait.length, prefix: req.prefix, logs })); },
  (e) => { console.log(JSON.stringify({ rejected: String(e) })); });"""


def node(app, mode="", timeout=30):
    t0 = time.time()
    r = subprocess.run(["node", "-e", JS, app, mode], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), time.time() - t0, ""
    except Exception:
        return None, time.time() - t0, (r.stderr or r.stdout)[-300:]


def fake(body):
    app = tempfile.mkdtemp(prefix="assistant-recall-")
    os.makedirs(os.path.join(app, "memory"))
    open(os.path.join(app, "memory", "recall.py"), "w").write(body)      # (run by node, standing in for python)
    return app


def run(check):
    # a search that takes three seconds
    o, took, err = node(fake("setTimeout(() => console.log('1 passages about: x\\n\\n--- note | 2026-12-01 | a.md (score 3)\\nWe decided on the Q7 robot vacuum.'), 3000);"))
    if o is None:
        check("the memory search runs", False, err); return
    check("a search that takes three seconds holds the request for about half a second, not three (measured with the test's own start-up: 524 ms on a slow machine, 19 Dec 2026)", not o.get("rejected") and o["waits"] == 1 and o["ms"] < 1200, str(o))
    check("...and what arrives too late is not added to the request", o.get("prefix") == [], str(o.get("prefix")))
    check("...the log says it ran out of time, not that it found nothing", any("-> timeout" in l for l in o.get("logs", [])) and not any("nothing" in l for l in o.get("logs", [])), str(o.get("logs")))
    check("...and the search itself is stopped, not left running", took < 2.5, f"{took:.1f} s")

    # a search that cannot run at all
    o, _, err = node(fake(""), "missing")
    check("a search that fails is logged as an error, and the request goes on", o is not None and not o.get("rejected") and o["ms"] < 500 and o["prefix"] == []
          and any("-> error" in l for l in o["logs"]) and not any("nothing" in l for l in o["logs"]), err or str(o))

    # a search that finds nothing, and one that finds something: as before
    o, _, err = node(fake("console.log('Nothing in the brain about: robot vacuum');"))
    check("a search that finds nothing still says nothing", o is not None and o["prefix"] == [] and any("-> nothing" in l for l in o["logs"]), err or str(o))
    o, _, err = node(fake("console.log('1 passages about: x\\n\\n--- note | 2026-12-01 | a.md (score 3)\\nWe decided on the Q7 robot vacuum. ARGS ' + process.argv.slice(4).join(' ') + ' END');"))
    ok = o is not None and any("Q7 robot vacuum" in p for p in o["prefix"])
    check("what a quick search found still comes with the request", ok, err or str(o))
    # it asks for what is older than this stretch of conversation, and only for what really matches
    args = o["prefix"][0].split("ARGS ")[-1].split(" END")[0].split() if ok else []
    cut = float(args[args.index("--before") + 1]) if "--before" in args else 0
    check("the search leaves out the last half hour (it is in the session already) and asks for real matches only",
          abs(time.time() - 1800 - cut) < 120 and "--floor" in args, str(args))
