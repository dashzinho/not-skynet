"""22 Nov 2026: a reminder was said "Reminder. stretch", like a machine. "Remind me to stretch" keeps "stretch", so
it was "Just reminding you to stretch.", by a guess at what is something to do. The guess was wrong for "Rice", so all
of them are "Just a reminder: stretch."."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    js = "const R=require('./app/features/reminders/reminders.js'); console.log(JSON.stringify(['stretch','to drink water','the parcel at the post office','Sam called',''].map(R.spoken)))"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip())
    except Exception:
        check("the reminder phrasing ran", False, r.stderr[-300:]); return
    check("something to do is said like a person", o[0] == "Just a reminder: stretch." and o[1] == "Just a reminder: drink water.", str(o))
    check("anything else is a plain reminder", o[2] == "Just a reminder: the parcel at the post office." and o[3] == "Just a reminder: Sam called.", str(o))
    js = """const R=require('./app/features/reminders/reminders.js'), now=new Date(2026,2,5,18,0,0).getTime(), late=(s,t='stretch') => R.spoken(t,{ due: now/1000-s, now });
console.log(JSON.stringify([late(9), late(20*60), late(86400), late(3*86400), late(7*86400), late(20*60,'')]))"""
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    check("one that comes late says when it was for", json.loads(r.stdout or "0") == ["Just a reminder: stretch.", "This one was for five forty: stretch.", "This one was for yesterday at six o'clock: stretch.",
          "This one was for Monday at six o'clock: stretch.", "This one was for Thursday 26 February: stretch.", "This one was for five forty."], r.stdout + r.stderr[-300:])
    check("an empty one still makes sense", o[4] == "Just a reminder.", str(o))
