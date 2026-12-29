"""14 Dec 2026, from a week of use: what the memory search added to a request was mostly the conversation it came from.
His turn is in the record before the search runs: in 59 requests the request itself was among the three passages in 50,
and 96 of 177 passages were from the half hour before. Three passages always came back, however little they matched;
and 68 of the 168 requests searched were searched only for the word "again" ("play that again").
Now the search made for a request leaves out the last half hour (the session has it), returns only what holds the
words asked for, and "again" alone is not talk about the past."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = sys.executable


def brain(d, days):
    """days: {seconds ago: [(role, text), ...]}"""
    raw = os.path.join(d, "brain", "raw")
    os.makedirs(raw, exist_ok=True)
    now, n = time.time(), 0
    for ago, turns in days.items():
        t = now - ago
        day = time.strftime("%Y-%m-%d", time.localtime(t))
        with open(os.path.join(raw, day + ".jsonl"), "a", encoding="utf-8") as f:
            for i, (r, x) in enumerate(turns):
                n += 1
                f.write(json.dumps({"id": f"r-{day.replace('-', '')}-{n:06d}", "t": t + i * 20, "kind": "turn", "role": r, "text": x}) + "\n")
    return dict(os.environ, NOTSKYNET_HOME=d, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))


def recall(env, *args):
    r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "recall.py"), *args], capture_output=True, text=True, env=env, encoding="utf-8")
    return r.stdout + r.stderr[-300:]


def run(check):
    ask = "What did we decide about the robot vacuum?"
    cut = ["--before", str(int(time.time()) - 1800), "--floor", "2"]
    with tempfile.TemporaryDirectory() as d:
        env = brain(d, {5: [("user", ask)]})
        out = recall(env, "robot vacuum", "--k", "3", *cut)
        check("a record that holds only the request itself gives the request nothing", out.startswith("Nothing in the brain"), out[:300])
        check("...while a search he makes himself still sees everything", "robot vacuum" in recall(env, "robot vacuum", "--k", "3").split("---", 1)[-1], "")
    with tempfile.TemporaryDirectory() as d:
        env = brain(d, {3 * 86400: [("user", "Which robot vacuum should I get, the Q7 or the S8?"), ("assistant", "The Q7: the S8 costs twice as much for the same suction.")],
                        2 * 86400: [("user", "The lawn robot got stuck under the hedge"), ("assistant", "I have noted it for the weekend.")],
                        1200: [("user", "Is the robot vacuum still charging?"), ("assistant", "It is, at sixty percent.")],
                        5: [("user", ask)]})
        out = recall(env, "robot vacuum", "--k", "3", *cut)
        check("what was decided days ago is still found", "The Q7: the S8 costs twice" in out, out[:400])
        check("...without the last half hour of conversation", "still charging" not in out and "What did we decide" not in out, out[:600])
        check("...and without a passage that holds only one of the words asked for", "lawn robot" not in out, out[:600])
        plain = recall(env, "robot vacuum", "--k", "5")
        check("a search he makes himself is as wide as before", "lawn robot" in plain and "still charging" in plain, plain[:600])
        one = recall(env, "hedge", "--k", "3", *cut)
        check("one word asked for is enough when it is the only one", "under the hedge" in one, one[:300])

    js = r"""const J = { P: { APP: 'none', PY: 'none' }, on: () => {}, log: () => {} };
require('./app/core/memory/record/autorecall.js')(J);
const rx = J.autorecall.PAST_RX;
console.log(JSON.stringify({
  now: ['Play that again', 'Say that again', 'Again, please', 'Try again with the other file', 'Open Spotify again'].map((t) => rx.test(t)),
  past: ['What did we decide last week?', 'Do it like we did again last time', 'What was that place again?', 'You said the Q7 was weak', 'Remember the paints we picked'].map((t) => rx.test(t)),
}));"""
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("auto recall loads", False, r.stderr[-300:]); return
    check('"again" alone is not talk about the past ("play that again", "say that again")', not any(o["now"]), str(o["now"]))
    check("what does point back is still searched", all(o["past"]), str(o["past"]))
