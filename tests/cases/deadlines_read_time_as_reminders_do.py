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
    check("the ways the mind writes a time are taken by nudge.py as by remind.py: 20min, 3h, 2d, 5pm, a day and a time", all(c == 0 and out.startswith("added: ") for c, out, _ in ok) and ok[3][1].splitlines()[0].endswith("17:00"), str(ok))
    f = None
    for d, _, files in os.walk(home):
        if "deadlines.json" in files:
            f = os.path.join(d, "deadlines.json")
    rows = json.load(open(f, encoding="utf-8")) if f else []
    check("what it writes is what the app reads: text, due, lead, fired", len(rows) == 5 and all(set(r) == {"text", "due", "lead", "fired"} and isinstance(r["due"], float) for r in rows)
          and rows[3]["lead"][0] == 30 and rows[0]["lead"] == [60, 10], str(rows)[:300])
    tool("nudge.py", "add", "k", "--in", "8m"); tool("nudge.py", "add", "l", "--in", "3m"); soon = {x["text"]: (x["lead"], x["fired"]) for x in json.load(open(f, encoding="utf-8"))}
    check("a warning whose time is past when it is set is not said back to them, and he is told; with none left there is one halfway", soon["a"] == ([60, 10], [60]) and soon["k"][0][:2] == [60, 10] and soon["k"][0][2] in (3, 4) and soon["k"][1] == [60, 10] and soon["l"][1] == [60, 10]
          and soon["b"][1] == [] and "Too late for the warning 60 minutes before; it comes 10 minutes before." in ok[0][1], str(soon) + ok[0][1])
    tool("nudge.py", "move", "k", "--by", "2d"); k = next(x for x in json.load(open(f, encoding="utf-8")) if x["text"] == "k")
    check("...and that one was for this time only: moved to another day, it is warned of as ever", k["lead"] == [60, 10] and k["fired"] == [] and "half" not in k, str(k))
    for x in ("k", "l"): tool("nudge.py", "remove", x)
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
    file = lambda name: os.path.join(os.path.dirname(f), name)
    rows = lambda name="deadlines.json": [x for x in json.load(open(file(name), encoding="utf-8")) if isinstance(x, dict)]
    at = lambda text, name="deadlines.json": [x["due"] for x in rows(name) if x.get("text") == text]
    tool("nudge.py", "add", "Choir with Clara", "--at", day + "20:00", "--lead", "15")
    marked = rows(); next(x for x in marked if x.get("text") == "Choir with Clara")["fired"] = [15]; json.dump(marked, open(f, "w", encoding="utf-8"))
    was = at("Choir with Clara")[0]
    moved = [tool("nudge.py", "move", "choir", "--by", "30m"), tool("nudge.py", "move", "choir", "--by", "1d"), tool("nudge.py", "move", "choir", "--by", "-10m")]
    row = next(x for x in rows() if x.get("text") == "Choir with Clara")
    check("a plan is moved by a length, later or sooner, and is announced anew", all(c == 0 and "is now" in out for c, out, _ in moved) and row["due"] - was == 86400 + 1200 and row["fired"] == [] and row["lead"] == [15], str((moved, row)))
    n = len(rows())
    two, theirs, near, past = tool("nudge.py", "move", "hand in the form", "--by", "5m"), tool("nudge.py", "remove", "nothing like it"), tool("nudge.py", "remove", "choi"), tool("nudge.py", "move", "choir", "--by", "-90d")
    check("two of one name: neither is touched, and he asks which; one that only comes near is named; never into the past",
          two[0] == 1 and "2 plans have" in two[1] and near[0] == 1 and "Near it" in near[1] and theirs[0] == 1 and past[0] == 2 and len(rows()) == n and at("Hand in the form")[0] == dt.datetime.fromisoformat(day + "18:00").timestamp(), str((two, near, theirs, past)))
    gone = tool("nudge.py", "remove", "hand in the form", "--at", "19:00")
    check("...and with its time the right one goes", gone[0] == 0 and gone[1].startswith("removed: ") and [dt.datetime.fromtimestamp(x).hour for x in at("Hand in the form")] == [18], str(gone))
    json.dump([*rows(), {"text": "Regatta", "due": day2.timestamp(), "lead": [15], "src": "agenda", "fired": []}], open(f, "w", encoding="utf-8"))
    cal = [tool("nudge.py", "move", "regatta", "--by", "5m")]
    check("what stands in their calendar is not moved here: he is told where to change it", all(c == 1 and "in their calendar" in out for c, out, _ in cal) and at("Regatta") == [day2.timestamp()], str(cal))
    off = tool("nudge.py", "remove", "regatta")
    check("...taken off, its warning is silent and he is told that the entry still stands", off[0] == 0 and "still stands in their calendar" in off[1] and [x["fired"] for x in rows() if x.get("text") == "Regatta"] == [[15]], str((off, rows())))
    skill = open(os.path.join(ROOT, "starter", "brain", "skills", "daily-round", "SKILL.md"), encoding="utf-8").read()
    check("...and the daily round looks at the list itself, not at a file that is not there", "`nudge.py list` first" in skill and "deadlines.json" not in skill, "")
    c, out, _ = tool("remind.py", "add", "r", "--in", "20min")
    check("remind.py answers as before", c == 0 and out.startswith("set for "), out)
    src = lambda n: open(os.path.join(ROOT, "app", "features", "reminders", n), encoding="utf-8").read()
    check("one reader of a time and one keeper of the list for both", all("timedlist" in src(n) and "def when_at" not in src(n) and "os.replace" not in src(n) for n in ("remind.py", "nudge.py")), "")
