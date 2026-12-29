"""23 Nov 2026, the improvements round: (1) the memory search no longer freezes Assistant (it ran synchronously before
each request); (2) what is on screen goes with a request only when it changed, the time always; (3) a click on the
stage is told once; (4) a day the computer was off at night is still tidied into the notes later; (5) the stage home
reads only the end of the activity log; (6) his own voice misheard, or a Whisper outro ("I'll see you next time."),
no longer cuts him off."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")


def node(js, *args):
    r = subprocess.run(["node", "-e", js, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except Exception:
        return None, (r.stderr or r.stdout)[-300:]


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()

    # (1) the memory search runs beside the event loop, and the request waits for it (briefly)
    app = tempfile.mkdtemp(prefix="assistant-recall-")
    os.makedirs(os.path.join(app, "memory"))
    open(os.path.join(app, "memory", "recall.py"), "w").write(
        "setTimeout(() => console.log('Found:\\n--- notes/research/robot-vacuums.md (score 0.9)\\nWe decided on the Roborock Q7 robot vacuum.'), 150);")       # (150 ms, from 300: the request waits 400 ms at most since 14 Dec 2026)
    # (17 Dec 2026: up to three tries. The request waits 400 ms for its memory and the search here is a program that
    # has to start first: on GitHub's machine that start alone once took longer, and nothing came with the request.)
    for _ in range(3):
        o, err = node(r"""const h = {}; const J = { P: { RECORD: process.argv[1] + '/memory', PY: process.execPath }, on: (e, f) => { h[e] = f; }, log: () => {} };
require('./app/core/memory/record/autorecall.js')(J);
const req = { text: 'What did we decide about the robot vacuum?', prefix: [], wait: [] };
let ticks = 0; const iv = setInterval(() => ticks++, 20);
const t0 = Date.now(); h['request:compose'](req); const blocked = Date.now() - t0;
Promise.all(req.wait).then(() => { clearInterval(iv); console.log(JSON.stringify({ blocked, ticks, waits: req.wait.length, prefix: req.prefix })); });""", app)
        if o is None or o["prefix"]:
            break
    if o is None:
        check("the memory search runs", False, err)
    else:
        check("the memory search does not block (the event loop keeps going)", o["blocked"] < 100 and o["ticks"] >= 5, str(o))
        check("what it found still comes with the request", o["waits"] == 1 and any("Roborock Q7" in p for p in o["prefix"]), str(o["prefix"]))
    rq = src("app", "core", "mind", "requests.js")
    check("the request waits for such notes, at most briefly, and a cancel drops it",
          "Promise.race([Promise.allSettled(req.wait)" in rq and "WAIT_MAX" in rq and "setThinking(false); sendGen++" in rq)

    # (2) + (3) the screen line only when it changed; a stage click once
    ds = src("app", "features", "screen", "display.js")
    check("the screen goes with a request only when it changed (the time always)",
          "key === ctxSent.key" in ds and "as in your last request" in ds and "'session:start'" in ds)
    check("a click on the stage is told once", "lastClick.told = true" in ds)

    # (4) days missed by the nightly tidy are caught up
    raw = tempfile.mkdtemp(prefix="assistant-raw-")
    for d in ("2026-11-20", "2026-11-22"):
        open(os.path.join(raw, d + ".jsonl"), "w").write("x" * 300)
    open(os.path.join(raw, "2026-11-21.jsonl"), "w").write("")
    ix = src("app", "core", "memory", "record", "index.js")
    a = ix.index("function dueDay"); b = ix.index("J.brainDueDay")
    o, err = node(r"""const fs = require('fs'), path = require('path');
const raw = { DIR: process.argv[1], day: (d) => d.toISOString().slice(0, 10) };
eval(process.argv[2]);
const now = new Date('2026-11-23T12:00:00Z');
console.log(JSON.stringify([dueDay('2026-11-19', now), dueDay('2026-11-20', now), dueDay('2026-11-22', now), dueDay('', now)]));""", raw, ix[a:b])
    check("missed days are tidied later, oldest first, empty ones skipped",
          o == ["2026-11-20", "2026-11-22", None, "2026-11-22"], str(o) + err)

    # (5) the stage home reads the end of a long activity log
    d = tempfile.mkdtemp(prefix="assistant-home2-")
    now = time.time()
    with open(os.path.join(d, "activity.jsonl"), "w") as f:
        for i in range(3000):
            f.write(json.dumps({"t": now - 4000 + i, "app": "Code", "title": "x" * 40}) + "\n")
        f.write(json.dumps({"t": now - 20, "app": "Spotify", "title": "The Example Band - Paper Boats, Pt. 2"}) + "\n")
    o, err = node(r"""const path = require('path'), D = process.argv[1];
const J = { P: { data: (f) => path.join(D, f) }, prefetch: { read: () => null }, route: () => {} };
require('./app/features/screen/home.js')(J); console.log(JSON.stringify(J.home.state().playing));""", d)
    check("what is playing, from the end of a long activity log", (o or {}).get("song") == "Paper Boats, Pt. 2", str(o) + err)
    check("only the end of the log is read", "fs.readSync(fd, b, 0, n, size - n)" in src("app", "features", "screen", "home.js"))

    # (6) the cut-in check
    code = r"""
import sys, json
sys.path.insert(0, 'app/core/engine/settings'); sys.path.insert(0, 'app/features/ears')
import listener as L
b = L.BargeWatcher()
b.saying("The Nordic sweater is forty percent off. The Merino cardigan is thirty percent off at twenty-five euros, but it is sold out in green.")
print(json.dumps({
  "outros": [b.verdict(t)[0] for t in ["I'll see you next time.", "We'll see you next time.", "I'll see you in the next video.", "Thanks for watching!"]],
  "real": b.verdict("Wait, which one did you mean?")[0],
  "echo": b.mostly_his("I'll show you she is Marino Kardigan and..."),
  "his": [b.mostly_his(t) for t in ["Assistant, go ahead, go ahead, sorry.", "No, the other one, the sweater.", "He's now awake again."]],
}))"""
    home = tempfile.mkdtemp(prefix="assistant-barge-")
    r = subprocess.run([PY if os.path.exists(PY) else sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT,
                       encoding="utf-8", env={**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"}, timeout=120)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the cut-in check runs", False, (r.stderr or r.stdout)[-300:]); return
    check("a Whisper outro never cuts him off", o["outros"] == [None] * 4, str(o))
    check("a real interruption still does", o["real"] in ("barge", "barge!"), str(o))
    check("his own words misheard are his echo", o["echo"] is True, str(o))
    check("someone calling him or saying something new is not", o["his"] == [False, False, False], str(o))
    li = src("app", "features", "ears", "listener.py")
    check("the echo rule only applies below a firm voice match", "LAST_SPEAKER_SCORE < BargeWatcher.VOICE_FIRM and barge.mostly_his(text)" in li
          and "global SPEAKING, LAST_SPEAKER_SCORE" in li)
