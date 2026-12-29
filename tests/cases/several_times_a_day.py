"""An inbox is worth a look more than once a day, and one entry had one time. A schedule
entry can be due several times a day: "at" as a list of times is one entry per time, each run once."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const S = require('./app/core/engine/run/schedule.js');
const [list, err] = S.read(process.argv[1]);
const now = new Date(2026, 11, 2, 13, 0);
console.log(JSON.stringify({ err, n: list.length, at: list.map((e) => e.at), keys: list.flatMap((e) => S.occurrences(e, now, 0).map((o) => o.key)),
  due: list.map((e) => { const d = S.dueToday(e, now); return d ? d.due : null; }) }));"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-sched-")
    f = os.path.join(d, "schedule.json")
    json.dump([{"name": "Inbox watch", "at": ["09:30", "12:30", "18:30"], "days": "daily", "prompt": "look"},
               {"name": "Cart check", "at": "18:40", "days": "daily", "prompt": "carts"}], open(f, "w", encoding="utf-8"))
    r = subprocess.run(["node", "-e", JS, f], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the schedule reads a list of times", False, r.stderr[-300:]); return
    check("\"at\": [times] is one entry per time, each with its own run of the day; a single time is unchanged",
          o["err"] == "" and o["n"] == 4 and o["at"] == ["09:30", "12:30", "18:30", "18:40"] and len(set(o["keys"])) == 4
          and o["due"] == [570, 750, 1110, 1120], str(o))
