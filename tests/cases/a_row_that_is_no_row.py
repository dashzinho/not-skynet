"""15 Dec 2026: what he is told on his return is read from the ledger of what ran by itself (state/logs/
unattended.jsonl, one JSON object a line, written by the app). A line cut short was passed over, as in every reader of
that file; a line that is whole but whose "t" is not a number was not: "t": null ended the homecoming with a TypeError,
and he was told nothing at all. Such a row is passed over like any other that cannot be read, and the file is read
from its end only (the app keeps it under 300 KB; a file grown past that by anything else does not hold his return up)."""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOME = os.path.join(ROOT, "app", "features", "presence", "homecoming.py")


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-ledger-")
    logs = os.path.join(home, "state", "logs")
    os.makedirs(logs, exist_ok=True)
    now = dt.datetime(2026, 12, 15, 14, 0)
    t = int(now.timestamp()) - 1800
    good = json.dumps({"t": t, "name": "Inbox watch", "text": "A letter from the landlord arrived.", "told": "kept"})

    def back(body):
        with open(os.path.join(logs, "unattended.jsonl"), "wb") as f:
            f.write(body.encode("utf-8"))
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, HOME, "back", "--away", "60", "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_NOW=now.isoformat()), cwd=ROOT, timeout=60)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1]), time.monotonic() - t0
        except Exception:
            return {"error": (r.stderr or r.stdout)[-300:]}, 0

    found = lambda o: "FOUND (Inbox watch, not told yet): A letter from the landlord arrived." in str(o.get("text"))
    o, _ = back(good + "\n")
    check("a whole ledger: what a routine found is told on his return", found(o) and o.get("found") == 1, str(o))
    o, _ = back(good + "\n" + '{"t": ' + str(t) + ', "name": "Parcel tra')
    check("a last line cut short is passed over (as before)", found(o) and o.get("found") == 1, str(o))
    bad = ['{"t": null, "name": "Broken", "text": "x", "told": "kept"}', '{"t": "soon", "name": "Broken", "text": "x", "told": "kept"}', '{"t": true, "name": "Broken", "text": "x", "told": "kept"}',
           "5", "[1, 2]", '"words"', json.dumps({"t": t, "name": 7, "text": ["a"], "told": "kept"}), json.dumps({"t": t, "name": ["x"], "text": "x", "told": "kept"})]
    for ln in bad:
        o, _ = back(ln + "\n" + good + "\n")
        check(f"a line that is whole and not a row of the ledger is passed over, and the rest is told: {ln[:44]}", found(o) and o.get("found") == 1 and "Broken" not in str(o), str(o)[:300])
    # a file grown far past what the app keeps: only its end is read, and what is recent is there
    old = json.dumps({"t": t - 40 * 86400, "name": "Old routine", "text": "x" * 300, "told": "quiet"}) + "\n"
    o, took = back(old * 40000 + good + "\n")
    check("a ledger of 14 MB: its end is read, and what was found while he was out is told", found(o) and o.get("found") == 1, str(o)[:300])
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "presence"))
    import homecoming as H
    f = os.path.join(logs, "unattended.jsonl")
    rows = H.jsonl(f, 0, tail=H.LEDGER_TAIL)
    check("...no more than its last 600 KB, and never a row cut in two", 0 < len(rows) < 2500 and rows[-1].get("name") == "Inbox watch" and all(r.get("name") in ("Old routine", "Inbox watch") for r in rows), str(len(rows)))
    check("...while a reader that asks for all of it still gets all of it", len(H.jsonl(f)) == 40001, "")
