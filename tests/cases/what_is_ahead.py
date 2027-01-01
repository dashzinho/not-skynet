"""What is ahead has one reader (features/presence/agenda.py, ahead): the calendar as read today, the plans they told him (nudge.py) and
the reminders. Asked in the evening, a time the next afternoon was not there; and what they had told him themselves was denied,
because only the calendar was looked at."""
import datetime as dt, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COMING = "import sys, json, datetime as dt, homecoming as H; n = dt.datetime.fromisoformat(sys.argv[1]); print(json.dumps([H.coming(n), H.coming(n, 2), [k for k, _ in H.waiting(n)], H.coming(n, whole=True)]))"


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-ahead-")
    today = dt.date.today(); tom = today + dt.timedelta(days=1)
    when = lambda d, h, m=0: dt.datetime.combine(d, dt.time(h, m))
    env = lambda h: {**os.environ, "NOTSKYNET_HOME": home, "NOTSKYNET_ROOT": ROOT, "PYTHONUTF8": "1", "NOTSKYNET_AGENDA_NOW": when(today, h).isoformat(),
                     "PYTHONPATH": os.pathsep.join(os.path.join(ROOT, *x) for x in (("app", "core", "engine", "settings"), ("app", "features", "presence"), ("app", "core", "mind")))}
    py = lambda *a, h=18, stdin=None: subprocess.run([sys.executable, *a], input=stdin, capture_output=True, text=True, encoding="utf-8", env=env(h), timeout=60)
    agenda = lambda *a, **k: py(os.path.join(ROOT, "app", "features", "presence", "agenda.py"), *a, **k)
    track = os.path.join(home, "brain", "tracking"); os.makedirs(track)
    put = lambda name, v: json.dump(v, open(os.path.join(track, name), "w", encoding="utf-8"))
    row = lambda text, d, h, m=0, **more: {"text": text, "due": when(d, h, m).timestamp(), "lead": [15], "fired": [], **more}
    put("deadlines.json", [row("Dentist", tom, 12, 20), row("Choir", tom, 20), row("Dinner with Robin", tom, 14), "junk"])
    put("reminders.json", [{"text": "water the ferns", "due": when(tom, 9).timestamp()}, {"text": "take the pills", "due": when(tom, 8).timestamp(), "every": ["mon"]}])
    put("threads.json", [{"kind": "theirs", "text": t, "at": when(today, 17).timestamp()} for t in ("mend the kite", "call the yard", "sweep")])
    blind = [agenda(x) for x in ("today", "tomorrow", "next")]
    seen = agenda("refresh")
    check("a calendar that was not read is still handed to the mind (exit 3), and the refresh that cannot read it says what they told him all the same",
          [r.returncode for r in blind] == [3] * 3 and seen.returncode == 3 and "12:20  Dentist" in seen.stdout and "09:00  reminder: water the ferns" in seen.stdout and "not read:" in seen.stdout and "nothing in their calendar was checked" in seen.stdout and "could not look" in seen.stdout, seen.stdout + seen.stderr)
    cal = [{"title": "Dentist, Dr Moura", "start": when(tom, 12, 20).isoformat()}, {"title": "Call Robin", "start": when(tom, 14).isoformat()}]
    agenda("set", "--from", today.isoformat(), "--through", (today + dt.timedelta(days=3)).isoformat(), stdin=json.dumps(cal))
    r = py("-c", "import sys, json, agenda as A; print(json.dumps([e.get('guests') for e in A.clean(json.load(sys.stdin))[0]]))", stdin=json.dumps([
        {"title": "A", "start": when(tom, 9).isoformat(), "attendees": [{"self": True}, {"email": "robin@example.org"}]}, {"title": "B", "start": when(tom, 10).isoformat(), "attendees": [{"self": True}]}, {"title": "C", "start": when(tom, 11).isoformat()}]))
    check("an entry keeps how many others are on it, and says nothing where it does not know of any", r.stdout.strip() == "[1, null, null]", r.stdout + r.stderr)
    kept = [(x["text"], x.get("src")) for x in json.load(open(os.path.join(track, "deadlines.json"), encoding="utf-8"))]
    check("the same thing told and written down is announced once; two things that share a word are both announced", sorted(kept, key=str) == sorted([("Dentist", None), ("Choir", None), ("Dinner with Robin", None), ("Call Robin", "agenda")], key=str), str(kept))
    r = agenda("tomorrow"); said = r.stdout
    check("\"what's on tomorrow?\": the calendar in its usual words, then what they told him, each thing once, then his reminder; one that comes every week is no news",
          said.startswith("Tomorrow you have Dentist, Dr Moura at twenty past twelve and Call Robin at two in the afternoon.") and "Not in it, but you told me: Dinner with Robin at two in the afternoon and Choir at eight in the evening." in said
          and "And I remind you at nine in the morning: water the ferns." in said and "pills" not in said and said.count("Dentist") == 1, said + r.stderr)
    none, nxt, week = agenda("today").stdout, agenda("next", h=15).stdout, agenda("week").stdout
    check("...nothing there is said in the usual words, and the week counts all of it", none.startswith("Nothing on your calendar today.") and " 4 things in all through " in week, none + week)
    # the app beside it, made up: it holds a reading of a minute ago; it holds none, for he has just moved it himself, and the new one comes; that one never comes
    BESIDE = """import sys, io, json, agenda as A, notskynet_paths as P
how, old, new, calls = sys.argv[1], sys.argv[2], sys.argv[3], []
def put(start):
    was = sys.stdin, sys.stdout; sys.stdin, sys.stdout = io.TextIOWrapper(io.BytesIO(json.dumps([{"id": "a", "title": "Dentist", "start": start}]).encode())), io.StringIO()
    A.main(["set"]); sys.stdin, sys.stdout = was
def app(path, params=None, body=None, timeout=3, as_json=False):
    calls.append(timeout)
    if how == "moved" and len(calls) == 1: put(new)
    return {"ok": True} if as_json and how != "never" else None
P.endpoint, P.call_app, P.page = (lambda: {"port": 1}), app, (lambda *a, **k: None)
put(old); calls.clear(); A.main(["today"]); print(calls)"""
    beside = {how: py("-c", BESIDE, how, when(today, 22).isoformat(), when(today, 23).isoformat()).stdout for how in ("held", "moved", "never")}
    check("\"what's on today?\" right after he moved something himself waits for the new hour; when that does not come, the old one is told with the time it was read",
          beside["held"].startswith("Today you have Dentist at ten") and "[7, 1.5]" in beside["held"] and "Dentist at eleven" in beside["moved"] and beside["never"].startswith("As of six this evening, today you have Dentist at ten"), str(beside))
    agenda("set", "--from", today.isoformat(), "--through", (today + dt.timedelta(days=3)).isoformat(), stdin=json.dumps(cal))
    put("deadlines.json", [row("Ferry", tom, 7)]); nxt = agenda("next").stdout
    check("\"what's next?\" may be something they told him", nxt.startswith("Next is Ferry, tomorrow at seven in the morning. You told me that one"), nxt)
    put("deadlines.json", [row("Dentist", tom, 12, 20), row("Old one", tom, 13, src="agenda"), row("Regatta", today + dt.timedelta(days=1), 23, 58)])
    r = py("-c", COMING, when(today, 18).isoformat())
    try:
        coming, near, waits, whole = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the homecoming reads it", False, (r.stdout + r.stderr)[-500:]); return
    text = " | ".join(coming)
    check("asked in the evening, all of tomorrow is there, in order, each thing once, and nothing that has left the calendar", [x[10:] for x in coming] == ["reminder: take the pills", "reminder: water the ferns", "Dentist, Dr Moura", "Call Robin", "Regatta"] and near == [], text)
    check("...what stands on a whole day is only there when they ask for the calendar", len(whole) == len(coming), str(whole))
    put("deadlines.json", [row("Dentist", tom, 12, 20), row("Regatta", tom, 23, 58)]); put("reminders.json", [])
    days = ("--from", today.isoformat(), "--through", (today + dt.timedelta(days=3)).isoformat()); told = lambda: [(x["text"], dt.datetime.fromtimestamp(x["due"]).strftime("%H:%M"), x["fired"]) for x in json.load(open(os.path.join(track, "deadlines.json"), encoding="utf-8")) if x.get("src") != "agenda"]
    ev = lambda h, m=0, **more: {"title": "Dentist, Dr Moura", "start": when(tom, h, m).isoformat(), **more}
    steps = []
    for first, then in (([ev(12, 20, id="a")], [ev(15, id="a")]), ([ev(12, 20)], [ev(15)])):
        put("deadlines.json", [row("Dentist", tom, 12, 20), row("Regatta", tom, 23, 58)])
        for c in (first, then, []):
            agenda("set", *days, stdin=json.dumps(c)); steps.append(told())
    R = ("Regatta", "23:58", [])
    check("a plan of theirs that is in the calendar moves with it, and goes when it is gone; what is not in it stays", steps == [[("Dentist", "12:20", []), R], [("Dentist", "15:00", []), R], [R]] * 2, str(steps))
    # moved by hand first, then in the calendar; and one appointment that stands there twice
    nudge = lambda *a: subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "reminders", "nudge.py"), *a], capture_output=True, text=True, encoding="utf-8", timeout=60, env={**env(18), "PYTHONPATH": env(18)["PYTHONPATH"] + os.pathsep + os.path.join(ROOT, "app", "features", "reminders")}).stdout
    put("deadlines.json", [row("Dentist", tom, 12, 20), row("Choir", tom, 20)]); agenda("set", *days, stdin=json.dumps([ev(12, 20, id="a")]))
    out = [nudge("move", "dentist", "--by", "1h")]; agenda("set", *days, stdin=json.dumps([ev(13, 20, id="a")])); once = told(); said = agenda("tomorrow").stdout
    agenda("set", *days, stdin=json.dumps([ev(15, id="a")])); then = told(); agenda("set", *days, stdin=json.dumps([])); gone = told()
    check("a plan they moved themselves is not moved again when the calendar follows, and goes with its event all the same", once[0][:2] == ("Dentist", "13:20") and "you told me: Dentist" not in said and then[0][1] == "15:00" and [x[0] for x in gone] == ["Choir"], str((once, said, then, gone)))
    put("deadlines.json", [{**row("Dentist", tom, 12, 20), "lead": [60, 10, 3], "fired": [60, 10], "half": 3}]); [agenda("set", *days, stdin=json.dumps([ev(h, 20, id="a")])) for h in (12, 15)]
    odd = json.load(open(os.path.join(track, "deadlines.json"), encoding="utf-8"))[0]
    check("...and a warning that was only for the old hour does not go along", odd["lead"] == [60, 10] and odd["fired"] == [] and "half" not in odd and dt.datetime.fromtimestamp(odd["due"]).hour == 15, str(odd))
    # done with a plan that is in the calendar too, within the day: the next reading does not announce it after all
    put("deadlines.json", [row("Dentist", tom, 12, 20)]); agenda("set", *days, stdin=json.dumps([ev(12, 20, id="a")])); off = nudge("done", "dentist"); agenda("set", *days, stdin=json.dumps([ev(12, 20, id="a")]))
    there = lambda: [(x["text"], x["fired"]) for x in json.load(open(os.path.join(track, "deadlines.json"), encoding="utf-8"))]
    still = there(); agenda("set", *days, stdin=json.dumps([ev(14, id="a")]))
    check("a plan they said is done is not announced from the calendar in its place; at another hour it is new", "still stands in their calendar" in off and still == [("Dentist, Dr Moura", [15])] and there() == [("Dentist, Dr Moura", [])], str((off, still, there())))
    # a call is off: what the calendar would say of it at that hour goes with it, also days ahead and over the next readings; at a new hour it is new.
    # What only shares a word with it, a reminder to prepare for it, leaves the thing itself announced and named
    far, late = tom + dt.timedelta(days=1), when(tom, 15)
    l = [{"id": "a", "title": "Call with the studio in Oslo", "start": late.isoformat()}, {"id": "b", "title": "Ferry tickets", "start": when(tom, 17).isoformat()}, {"id": "c", "title": "Kite fair", "start": when(far, 11).isoformat()}]
    remind = lambda *a: subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "reminders", "remind.py"), *a], capture_output=True, text=True, encoding="utf-8", timeout=60, env={**env(18), "PYTHONPATH": env(18)["PYTHONPATH"] + os.pathsep + os.path.join(ROOT, "app", "features", "reminders")}).stdout
    rows = lambda: {x["text"]: x["fired"] for x in json.load(open(os.path.join(track, "deadlines.json"), encoding="utf-8"))}
    put("deadlines.json", []); put("reminders.json", [{"text": "Call Oslo", "due": when(tom, 15).timestamp()}, {"text": "buy the ferry snacks", "due": when(tom, 12).timestamp()}])
    agenda("set", *days, stdin=json.dumps(l)); was = rows(); gone = [remind("remove", "call oslo"), nudge("remove", "kite fair"), remind("remove", "ferry snacks")]; agenda("set", *days, stdin=json.dumps(l)); quiet = rows(); off_ = sorted(x["text"] for x in json.load(open(os.path.join(track, "deadlines.json"), encoding="utf-8")) if x.get("off"))
    l[2]["start"] = when(tom, 16).isoformat(); agenda("set", *days, stdin=json.dumps(l)); anew = rows()
    check("taken off one list, the calendar's own warning for it is silent too, days ahead as well and after the next reading; moved to another hour it is new",
          was == {"Call with the studio in Oslo": [], "Ferry tickets": []} and quiet == {"Call with the studio in Oslo": [15], "Ferry tickets": [], "Kite fair": [15]} and anew["Kite fair"] == [] and "Call with the studio in Oslo" in gone[0] and "nothing is said of it" in gone[1] and off_ == ["Call with the studio in Oslo", "Kite fair"], str((was, quiet, anew, gone)))
    check("...what only shares a word with it is named with the way to take it off, and left", 'nudge.py remove "Ferry tickets"' in gone[2], gone[2])
    put("deadlines.json", [row("Buy wine for dinner with Clara", tom, 16)]); put("reminders.json", [{"text": "Book a table for dinner with Clara", "due": when(tom, 12).timestamp()}])
    dinner = json.dumps([{"id": "d", "title": "Dinner with Clara", "start": when(tom, 17).isoformat()}])
    agenda("set", *days, stdin=dinner); prep = [remind("remove", "table"), nudge("done", "buy wine")]; agenda("set", *days, stdin=dinner)
    check("a reminder to prepare for something, taken off or done, never silences the thing itself: it is named", rows() == {"Dinner with Clara": []} and all('nudge.py remove "Dinner with Clara"' in x and "Nothing is said" not in x for x in prep), str((rows(), prep)))
    # what they took off is listed nowhere as a thing he watches; one that stands is
    put("deadlines.json", [row("Call the harbour", tom, 9, src="agenda", off=True), row("Kite fair", tom, 11)])
    eye = py(os.path.join(ROOT, "app", "features", "presence", "lookouts.py")); shown = open(next(os.path.join(d, x) for d, _, l in os.walk(home) for x in l if x == "lookouts.html"), encoding="utf-8").read()
    falls = py("-c", "import away, datetime as dt, json, sys; print(json.dumps([x[2] for x in away.things(dt.datetime.fromisoformat(sys.argv[1]), 3, [])]))", when(today, 18).isoformat())
    check("a warning they took off is not among what he keeps an eye on, nor told a second time beside a trip", "1 reminder or deadline ahead" in eye.stdout and "harbour" not in shown and "Kite fair" in shown and json.loads(falls.stdout or "[]") == ["Kite fair"], eye.stdout + eye.stderr + falls.stdout + falls.stderr)
    soon = (dt.datetime.now() + dt.timedelta(hours=2)).timestamp(); next_ = {"text": "Call with Sam", "due": soon, "lead": [15], "fired": [15], "src": "agenda"}
    def greeting(l):
        put("deadlines.json", l)
        return subprocess.run(["node", "-e", "const { Nudger } = require(process.argv[1]); console.log(new Nudger({ log() {} }).upcoming());", os.path.join(ROOT, "app", "features", "reminders", "nudger.js")], capture_output=True, text=True, encoding="utf-8", env=env(18), timeout=60).stdout.strip()
    check("what they had taken off is not in the greeting when they come back either; what was only warned of is", [greeting([{**next_, "off": True}]), greeting([next_])] == ["", "In about 2 hours: Call with Sam."], "")
    marks = ["CANCELLED: Lunch", "Lunch (cancelled)", "Lunch - canceled", "CANCELLED Lunch", "Cancelled", "Cancelled flights talk", "Cancel the gym", "Lunch"]
    put("deadlines.json", []); put("reminders.json", []); agenda("set", *days, stdin=json.dumps([{"title": x, "start": when(tom, 9 + i).isoformat()} for i, x in enumerate(marks)]))
    check("an entry marked as cancelled and left standing gives no warning and is not what comes next; one that only speaks of it does", list(rows()) == marks[5:] and "flights" in agenda("next").stdout, str(rows()))
    put("deadlines.json", [row("Choir", tom, 20)])
    out.append(nudge("move", "choir", "--by", "-9h"))
    agenda("set", *days, stdin=json.dumps([{"id": x, "title": t, "start": when(tom, 17).isoformat()} for x, t in (("a", "Dinner with Clara"), ("b", "Clara dinner"), ("c", "Lesson 1"), ("d", "Lesson 2"))]))
    all_of = lambda: [x["text"] for x in json.load(open(os.path.join(track, "deadlines.json"), encoding="utf-8"))]
    said, mine = agenda("tomorrow").stdout, all_of()
    check("one appointment that stands in the calendar twice is one, said and announced once; two that differ in one word are two", said.count("inner") == 1 and "Lesson 1" in said and "Lesson 2" in said and sorted(mine) == ["Choir", "Dinner with Clara", "Lesson 1", "Lesson 2"], said + str(mine))
    out.append(nudge("add", "Match with Robin", "--at", when(tom, 16).strftime("%Y-%m-%d %H:%M"), "--lead", "15")); out.append(nudge("list"))
    check("set or moved, it says what else is near that hour, and what they decide goes into the list", "Near it" in out[0] and "12:20 Dentist, Dr Moura (in their calendar)" in out[0] and "Near it" not in out[1] and "17:00 Dinner with Clara (in their calendar)" in out[2] and "Match" not in out[2].split("Near it")[1], str(out))
    check("the list says when each is announced", "Match with Robin (warned 15 minutes before)" in out[3], out[3])
    agenda("set", *days, stdin=json.dumps([{"title": "Clara's birthday", "start": tom.isoformat()}, {"title": "Choir camp", "start": when(today, 9).isoformat(), "end": when(today, 21).isoformat()}]))
    whole = json.loads(py("-c", COMING, when(today, 18).isoformat()).stdout.strip().splitlines()[-1])[3]
    check("asked for the calendar: what stands on a whole day and what runs now are there too", f"{tom:%a} all day Clara's birthday" in whole and "now, until 21:00 Choir camp" in whole, str(whole))
    check("two things they said they would do are kept in sight, not one", waits.count("something they said they would do") == 2, str(waits))
