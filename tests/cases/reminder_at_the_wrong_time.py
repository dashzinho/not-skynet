"""15 Dec 2026: the quick local reminder set wrong times without a word. "Remind me to call at 5" was set for five in
the morning, "tonight at 8" for eight the next morning, and "tomorrow at 9", said before nine, fired the same day: the
shortcut knows no day, no part of the day and no repeat, and remind.py moved a time that had passed to the next day
in silence. A wrong answer at once is worse than a right one a little later: the shortcut now takes only what can be
read one way ("in 20 minutes", "at 17:30", "at 5 pm"), everything else goes to the mind; and remind.py says the day
when it is not today, takes a day and a time, and answers a value it cannot read with one line instead of a stack
trace (--in 20min, --at 5pm and a date raised)."""
import datetime as dt, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const I = require('./app/core/mind/intents.js');
const say = JSON.parse(process.argv[1]);
console.log(JSON.stringify(say.map((s) => { const r = I.localIntent(s); return r && r.run ? r.run.slice(1) : null; })));"""

LOCAL = {
    "remind me to stretch in 20 minutes": ["add", "stretch", "--in", "20m"],
    "Remind me in two hours to call Sam.": ["add", "call sam", "--in", "2h"],
    "remind me to take the pizza out in half an hour": ["add", "take the pizza out", "--in", "30m"],
    "remind me to call the bank at 17:30": ["add", "call the bank", "--at", "17:30"],
    "remind me to call the bank at 5 pm": ["add", "call the bank", "--at", "17:00"],
    "remind me to call the bank at 5:30 p.m.": ["add", "call the bank", "--at", "17:30"],
    "remind me at 7 am to water the plants": ["add", "water the plants", "--at", "7:00"],
    "set a reminder to leave at 12 am": ["add", "leave", "--at", "0:00"],
}
MIND = ["remind me to call the bank at 5", "remind me to call the bank at 5:30", "remind me to call mum tonight at 8",
        "remind me to call mum tomorrow at 9", "remind me to call mum tomorrow at 9 am", "remind me at 8 to call mum tonight",
        "remind me to take the bins out every monday at 19:00", "remind me to stretch every day at 15:00",
        "remind me to send the report on friday at 14:00", "remind me to call mum this evening at 8 pm",
        "remind me to go to bed at 12", "remind me to call at 25:00", "remind me to call at 13 pm", "remind me to look at 17:75",
        "remind me in the morning to call mum", "remind me to pay the rent on the 1st at 10 am", "remind me to call next week at 10 am"]


def run(check):
    r = subprocess.run(["node", "-e", JS, json.dumps(list(LOCAL) + MIND)], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the reminder shortcut ran", False, (r.stderr or r.stdout)[-400:]); return
    got = dict(zip(list(LOCAL) + MIND, o))
    bad = {k: got[k] for k in LOCAL if got[k] != LOCAL[k]}
    check("a reminder that can be read one way is still set at once: in N minutes or hours, at 17:30, at 5 pm", not bad, str(bad))
    bad = {k: got[k] for k in MIND if got[k] is not None}
    check("a bare hour (\"at 5\"), a day (\"tomorrow at 9\"), a part of the day (\"tonight at 8\") or a repeat (\"every monday\") is not guessed: it goes to the mind", not bad, str(bad))

    home = tempfile.mkdtemp(prefix="assistant-remind-")
    env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
    tool = os.path.join(ROOT, "app", "features", "reminders", "remind.py")

    def rem(*a):
        p = subprocess.run([sys.executable, tool, *a], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", timeout=60)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    wrong = [rem("add", "x", "--in", "soon"), rem("add", "x", "--at", "5"), rem("add", "x", "--at", "25:00"), rem("add", "x", "--at", "tomorrow"),
             rem("add", "x", "--at", "2020-01-01 09:00"), rem("add", "x", "--at"), rem("add", "x"), rem("add", "--in", "5m"), rem("frobnicate")]
    check("a value remind.py cannot read is answered with one line saying what it takes, not a stack trace, and nothing is set",
          all(c != 0 and len(out.splitlines()) == 1 and "Use:" in out and "Traceback" not in err for c, out, err in wrong) and rem("list")[1].startswith("(One that is not here"), str(wrong)[:600])
    # one that repeats: the first of its days, and on to the next once it is said
    rep = [rem("add", "water the plants", "--at", "10:00", "--every", "monday"), rem("add", "stretch", "--at", "3pm", "--every", "daily"), rem("add", "report", "--at", "9:00", "--every", "tue,fri")]
    no = [rem("add", "x", "--in", "5m", "--every", "mon"), rem("add", "x", "--at", "10:00", "--every", "moon"), rem("add", "x", "--at", "2030-01-07 10:00", "--every", "mon"), rem("add", "x", "--at", "10:00", "--every")]
    kept = json.load(open(next(os.path.join(d, "reminders.json") for d, _s, fs in os.walk(home) if "reminders.json" in fs), encoding="utf-8"))
    first = [dt.datetime.fromtimestamp(x["due"]) for x in kept]
    check("a reminder that repeats is set for the first of its days, and says so", all(c == 0 for c, _o, _e in rep) and rep[0][1].endswith(", and every mon") and rep[1][1].endswith(", and every day") and len(kept) == 3
          and first[0].weekday() == 0 and first[0].hour == 10 and first[2].weekday() in (1, 4) and all(f > dt.datetime.now() for f in first) and "every mon" in rem("list")[1], str([rep, kept])[:500])
    check("...and what is no such day or time is not", all(c != 0 and "Use:" in o for c, o, _e in no), str(no)[:400])
    r = subprocess.run(["node", "-e", "const m = require('./app/features/reminders/reminders.js'); const t = (s) => new Date(s).getTime() / 1000, s = (x) => x ? new Date(x * 1000).toString().slice(0, 21) : 0;"
                        "console.log(JSON.stringify([s(m.nextOf({ due: t('2027-01-04T10:00'), every: ['mon'] }, t('2027-01-04T10:00') * 1000 + 5e3)), s(m.nextOf({ due: t('2027-01-01T09:00'), every: ['tue', 'fri'] }, t('2027-01-20T12:00') * 1000)), m.nextOf({ due: 1 }), m.nextOf({ due: 1, every: ['x'] }), s(m.nextOf({ due: t('2027-03-28T03:30'), clock: [2, 30], every: ['mon'] }, t('2027-03-28T04:00') * 1000))]))"],
                       capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    check("once it is said it waits for the next of its days, days missed while the PC was off are not made up for", json.loads(r.stdout or "null") == ["Mon Jan 11 2027 10:00", "Fri Jan 22 2027 09:00", 0, 0, "Mon Mar 29 2027 02:30"], r.stdout + r.stderr[-300:])
    plan = subprocess.run([sys.executable, "-c", "import notskynet_paths as P; print(P.data('schedule.json'))"], capture_output=True, text=True, env=env).stdout.strip()
    os.makedirs(os.path.dirname(plan), exist_ok=True)
    json.dump([{"name": "Feed the hens", "at": "18:00", "days": "sun"}, {"name": "Old one", "at": "9:00", "on": "2020-01-01"}, {"name": "Off one", "at": "9:00", "off": True}], open(plan, "w", encoding="utf-8"))
    lst, gone = rem("list")[1], rem("remove", "hens")[1]
    check("what repeats on the schedule is named with the reminders, not what is past or off", "Feed the hens (sun 18:00)" in lst and "Old one" not in lst and "Off one" not in lst and "Feed the hens" in gone, lst + gone)
    os.remove(plan); rem("clear")
    now = dt.datetime.now()
    ok = [rem("add", "a", "--in", "20min"), rem("add", "b", "--in", "2 hours"), rem("add", "c", "--at", "5pm"), rem("add", "d", "--at", "5:30 PM")]
    check("...and the ways the mind writes a time are taken: --in 20min, --in \"2 hours\", --at 5pm", all(c == 0 and out.startswith("set for ") for c, out, _ in ok)
          and (ok[2][1].endswith("17:00") and ok[3][1].endswith("17:30")), str(ok))
    past = (now - dt.timedelta(minutes=5)).strftime("%H:%M")
    c, out, _ = rem("add", "moved", "--at", past)
    check("a time that has passed today is tomorrow's, and the answer says so", c == 0 and out == f"set for tomorrow {past}"
          or now.hour == 0 and now.minute < 5, out)             # (just after midnight "five minutes ago" is today's 23:55)
    day = (now + dt.timedelta(days=3)).replace(hour=9, minute=0, second=0, microsecond=0)
    c, out, _ = rem("add", "the dentist", "--at", day.strftime("%Y-%m-%d %H:%M"))
    rows = []
    for root, _, files in os.walk(home):
        if "reminders.json" in files:
            rows = json.load(open(os.path.join(root, "reminders.json"), encoding="utf-8"))
    hit = [x for x in rows if x["text"] == "the dentist"]
    check("a day and a time is set for exactly then, and said with its day", c == 0 and len(hit) == 1 and abs(hit[0]["due"] - day.timestamp()) < 1
          and out == "set for " + day.strftime("%a %d %b %H:%M"), out)
    r1 = rem("remove", "dentist"); r2 = rem("remove", "nothing like it"); left = rem("list")[1]
    check("one reminder can be taken back by its words; one that is not there is said, and the rest stay",
          r1[0] == 0 and r1[1].startswith("removed: ") and "the dentist" in r1[1] and r2[0] != 0 and "the dentist" not in left and len([x for x in left.splitlines() if not x.startswith("(")]) == 5, str((r1, r2, left)))
    rem("add", "lock the shed", "--at", "21:15"); rem("add", "lock the shed", "--at", "22:00")
    both = rem("remove", "shed"); one = rem("remove", "shed", "--at", "22:00"); left = rem("list")[1]
    check("two that say the same at two times are two: neither goes until it is said which", both[0] != 0 and "none removed" in both[1] and "21:15" in both[1] and "22:00" in both[1] and one[0] == 0 and "21:15 lock the shed" in left and "22:00 lock the shed" not in left, str((both, one, left)))
    rem("remove", "shed")
    # one moved over midnight: the next of its days is counted from where it was, once each
    r = subprocess.run(["node", "-e", "const m = require('./app/features/reminders/reminders.js'); const t = (s) => new Date(s).getTime() / 1000, s = (x) => new Date(x * 1000).toString().slice(0, 21), all = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];"
                        "console.log(JSON.stringify([['2027-01-05T00:10', '2027-01-04T23:50', all], ['2027-01-04T23:50', '2027-01-05T00:10', ['tue']]].map(([due, from, every]) => s(m.nextOf({ due: t(due), from: t(from), every }, t(due) * 1000 + 5e3)))));"],
                       capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    check("one moved over midnight is neither skipped the next day nor said twice", json.loads(r.stdout or "null") == ["Tue Jan 05 2027 23:50", "Tue Jan 12 2027 00:10"], r.stdout + r.stderr[-300:])
    # later or sooner by a length: from when it was, to the second
    rem("clear"); f = next(os.path.join(d, "reminders.json") for d, _s, fs in os.walk(home) if "reminders.json" in fs)
    dues = lambda: {x["text"]: x["due"] for x in json.load(open(f, encoding="utf-8"))}
    length = rem("add", "check the bread", "--in", "9m")[1]; rem("add", "feed the hens", "--at", "10:00", "--every", "daily"); a = dues()
    mv = [rem("move", "bread", "--by", "1m"), rem("move", "bread", "--by", "-5m"), rem("move", "hens", "--by", "5m")]; b = dues(); kept = json.load(open(f, encoding="utf-8"))
    check("a length asked for is said back as one", length.startswith("set for 9 minutes from now (") and ", in 5 minutes" in rem("list")[1], length + rem("list")[1])
    check("a reminder is moved by a length, later or sooner, from when it was", all(c == 0 and o.startswith("moved: ") for c, o, _e in mv) and round(b["check the bread"] - a["check the bread"], 3) == -240 and "now in 5 minutes" in mv[1][1], str(mv))
    check("...a repeating one this once: its hour stays", round(b["feed the hens"] - a["feed the hens"]) == 300 and kept[1]["clock"] == [10, 0] and kept[1]["from"] == a["feed the hens"] and "from" not in kept[0], str(kept))
    rows = json.load(open(f, encoding="utf-8")); json.dump([{"text": "turn the soup", "due": now.timestamp() - 90}] + rows, open(f, "w", encoding="utf-8"))
    back, on = rem("move", "soup", "--by", "-1m"), rem("move", "soup", "--by", "10m")
    check("one that was due and waits to be said is put off from now", back[0] != 0 and "ago" in back[1] and on[0] == 0 and "now in 10 minutes" in on[1], str((back, on)))
    rem("remove", "soup")
    rem("add", "check the bread", "--in", "2h"); b = open(f, encoding="utf-8").read()
    bad = [rem("move", "bread", "--by", "1m"), rem("move", "hens", "--by", "-300h"), rem("move", "hens"), rem("move", "lamp", "--by", "1m"), rem("move", "hens", "--by", "a bit")]
    check("...not into the past, not one of two, not without a length: then nothing changes", all(c != 0 for c, _o, _e in bad) and "none moved" in bad[0][1] and "would be past" in bad[1][1] and "--by 1m" in bad[2][1] and open(f, encoding="utf-8").read() == b, str(bad))
    # done with one that comes every day: only this time
    rem("clear"); rem("add", "take your pill", "--at", (now + dt.timedelta(minutes=4)).strftime("%H:%M"), "--every", "daily"); was = dues()["take your pill"]
    kept = rem("remove", "pill"); same = dues(); ok = rem("done", "pill"); then = dues().get("take your pill"); rem("add", "the eggs", "--in", "3m"); one = rem("done", "eggs"); gone = rem("remove", "pill", "--all")
    check("done takes a repeating reminder off for this time only; for good it goes by a word of its own; one that comes once is gone", kept[0] == 1 and "every day" in kept[1] and "--all" in kept[1] and same == {"take your pill": was} and ok[0] == 0 and 82800 <= then - was <= 90000
          and one[0] == 0 and gone[0] == 0 and dues() == {}, str((kept, ok, one, gone)))
    # it has sounded and moved on by itself (the real reminders.js): "done, I took it" leaves the next one alone, also where the one before was said
    # late and the next is near (the PC was off at its hour)
    pill = lambda due, at: json.dump([{"text": "take your pill", "due": due.timestamp(), "every": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"], "clock": [at.hour, at.minute]}], open(f, "w", encoding="utf-8"))
    near = (now + dt.timedelta(minutes=50)).replace(second=0, microsecond=0)
    for name, due, at, far in (("", now - dt.timedelta(seconds=5), now, 80000), (", also when the next is less than an hour away", near - dt.timedelta(days=1), near, 0)):
        pill(due, at)
        subprocess.run(["node", "-e", "const r=process.argv[1],f=process.argv[2];const J={P:{data:()=>f},log(){},say:()=>true,s:{}};require(r+'/app/features/reminders/reminders.js')(J);J.reminders.tick();process.exit(0)", ROOT, f], capture_output=True, timeout=30)
        nxt = dues()["take your pill"]; took = [rem("done", "pill"), rem("done", "pill", "--at", at.strftime("%H:%M"))]; stays = dues()["take your pill"]
        named = rem("done", "pill", "--at", dt.datetime.fromtimestamp(nxt).strftime("%Y-%m-%d %H:%M")); skipped = dues()["take your pill"]
        check("done, said after a repeating reminder has sounded, never skips the next one; one whose day is named is left out" + name, nxt - now.timestamp() > far and stays == nxt and all(c == 0 and o.startswith("Nothing changed") and "comes next" in o for c, o, _e in took) and named[0] == 0 and 82800 <= skipped - nxt <= 90000, str((nxt, took, named, skipped)))
    # one that was not just said, hours ahead: "not needed tonight" is done at the first word, with its hour too, and saying it twice skips no second one
    ahead = (now + dt.timedelta(hours=4)).replace(second=0, microsecond=0); once = []
    for how in ([], ["--at", ahead.strftime("%H:%M")]):
        pill(ahead, ahead); first = rem("done", "pill", *how); then = dues()["take your pill"]; rem("done", "pill", *how); once.append((first[1], then - ahead.timestamp(), dues()["take your pill"] == then))
    rem("clear")
    check("one that has not been said yet is taken off at once, hours ahead, and only once", all(o.startswith("done for this time") and 82800 <= d <= 90000 and same for o, d, same in once), str(once))
    rem("add", "feed the hens", "--at", "10:00", "--every", "daily"); rem("add", "check the bread", "--in", "9m")
    late = (now + dt.timedelta(days=9)).replace(hour=10, minute=0, second=0, microsecond=0)
    rem("add", "call the team", "--at", late.strftime("%Y-%m-%d %H:%M"))
    r3 = rem("remove", "tea"); left = rem("list")[1]
    check("the list says that one they did not name is never taken in its place", "change nothing" in left, left[-200:])
    check("a word inside another word takes no reminder away, the one that comes near is named, and the list says the date", r3[0] != 0 and "none removed" in r3[1] and "call the team" in r3[1]
          and late.strftime("%a %d %b %H:%M") + " call the team" in left, str((r3, left)))
