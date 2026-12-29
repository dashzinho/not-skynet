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
          all(c != 0 and len(out.splitlines()) == 1 and "Use:" in out and "Traceback" not in err for c, out, err in wrong) and rem("list")[1] == "", str(wrong)[:600])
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
          r1[0] == 0 and r1[1].startswith("removed: ") and "the dentist" in r1[1] and r2[0] != 0 and "the dentist" not in left and len(left.splitlines()) == 5, str((r1, r2, left)))
    late = (now + dt.timedelta(days=9)).replace(hour=10, minute=0, second=0, microsecond=0)
    rem("add", "call the team", "--at", late.strftime("%Y-%m-%d %H:%M"))
    r3 = rem("remove", "tea"); left = rem("list")[1]
    check("a word inside another word takes no reminder away, the one that comes near is named, and the list says the date", r3[0] != 0 and "none removed" in r3[1] and "call the team" in r3[1]
          and late.strftime("%a %d %b %H:%M") + " call the team" in left, str((r3, left)))
