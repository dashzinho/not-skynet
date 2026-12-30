"""16 Dec 2026, the clean-up: reminders (remind.py) and deadlines (nudge.py) are two lists for two jobs (once at a
time; warnings ahead of an event), but each read a time its own way. The 15 Dec fix reached only one: nudge.py still
ended in a stack trace on "--in 20min" and took no "--at 5pm". Both now stand on features/presence/timedlist.py."""
import datetime as dt, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-nudge-")
    env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")

    def tool(name, *a):
        p = subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "reminders", name), *a], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", timeout=60)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    wrong = [tool("nudge.py", "add", "x", "--in", "soon"), tool("nudge.py", "add", "x", "--at", "25:00"), tool("nudge.py", "add", "x", "--at"), tool("nudge.py", "add", "x"),
             tool("nudge.py", "add", "x", "--at", "17:00", "--lead", "soon")]
    check("a value nudge.py cannot read is answered with one line saying what it takes, not a stack trace, and nothing is set",
          all(c != 0 and len(out.splitlines()) == 1 and "Use:" in out and "Traceback" not in err for c, out, err in wrong) and tool("nudge.py", "list")[1] == "nothing scheduled", str(wrong)[:700])
    ok = [tool("nudge.py", "add", "a", "--in", "20min"), tool("nudge.py", "add", "b", "--in", "3h"), tool("nudge.py", "add", "c", "--in", "2d"), tool("nudge.py", "add", "d", "--at", "5pm", "--lead", "30"),
          tool("nudge.py", "add", "e", "--at", (dt.datetime.now() + dt.timedelta(days=2)).strftime("%Y-%m-%d 09:00"))]
    check("the ways the mind writes a time are taken by nudge.py as by remind.py: 20min, 3h, 2d, 5pm, a day and a time", all(c == 0 and out.startswith("added: ") for c, out, _ in ok) and ok[3][1].endswith("17:00"), str(ok))
    f = None
    for d, _, files in os.walk(home):
        if "deadlines.json" in files:
            f = os.path.join(d, "deadlines.json")
    rows = json.load(open(f, encoding="utf-8")) if f else []
    check("what it writes is what the app reads: text, due, lead, fired", len(rows) == 5 and all(set(r) == {"text", "due", "lead", "fired"} and isinstance(r["due"], float) for r in rows)
          and rows[3]["lead"] == [30] and rows[0]["lead"] == [60, 10], str(rows)[:300])
    day = (dt.datetime.now() + dt.timedelta(days=3)).strftime("%Y-%m-%d ")
    twice = [tool("nudge.py", "add", "Hand in the form", "--at", day + "18:00")[1], tool("nudge.py", "add", "hand in the Form", "--at", day + "18:00")[1],
             tool("nudge.py", "add", "Hand in the form", "--at", day + "18:00", "--lead", "30")[1], tool("nudge.py", "add", "Hand in the form", "--at", day + "19:00")[1]]
    mine = [x["lead"] for x in json.load(open(f, encoding="utf-8")) if "form" in x["text"].lower()]
    check("the same deadline armed twice is there once, with the minutes asked last; at another time it is another one",
          [x.split(":")[0] for x in twice] == ["added", "already set", "already set", "added"] and mine == [[30], [60, 10]], str((twice, mine)))
    day2 = (dt.datetime.now() + dt.timedelta(days=4)).replace(hour=18, minute=0, second=0, microsecond=0)
    kept = json.load(open(f, encoding="utf-8")) + [{"text": "Dentist", "due": day2.timestamp(), "lead": [15], "src": "agenda", "fired": []}, {"due": 4000000000}]
    json.dump(kept, open(f, "w", encoding="utf-8"))
    own = tool("nudge.py", "add", "Dentist", "--at", day2.strftime("%Y-%m-%d 18:00"), "--lead", "120")[1]
    leads = sorted(x["lead"] for x in json.load(open(f, encoding="utf-8")) if x.get("text") == "Dentist")
    check("...what the calendar put there is not theirs: their own minutes stand beside it", own.startswith("added") and leads == [[15], [120]], str((own, leads)))
    skill = open(os.path.join(ROOT, "starter", "brain", "skills", "daily-round", "SKILL.md"), encoding="utf-8").read()
    check("...and the daily round looks at the list itself, not at a file that is not there", "`nudge.py list` first" in skill and "deadlines.json" not in skill, "")
    c, out, _ = tool("remind.py", "add", "r", "--in", "20min")
    check("remind.py answers as before", c == 0 and out.startswith("set for "), out)
    src = lambda n: open(os.path.join(ROOT, "app", "features", "reminders", n), encoding="utf-8").read()
    check("one reader of a time and one keeper of the list for both", all("timedlist" in src(n) and "def when_at" not in src(n) and "os.replace" not in src(n) for n in ("remind.py", "nudge.py")), "")
