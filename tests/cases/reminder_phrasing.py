"""22 Nov 2026: a reminder was said "Reminder. stretch", like a machine. "Remind me to stretch" keeps "stretch", so
it is something to do: "Just reminding you to stretch."; anything else is "Just a reminder: the parcel."."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    js = "const R=require('./app/features/reminders/reminders.js'); console.log(JSON.stringify(['stretch','to drink water','the parcel at the post office','Sam called',''].map(R.spoken)))"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip())
    except Exception:
        check("the reminder phrasing ran", False, r.stderr[-300:]); return
    check("something to do is said like a person", o[0] == "Just reminding you to stretch." and o[1] == "Just reminding you to drink water.", str(o))
    check("anything else is a plain reminder", o[2] == "Just a reminder: the parcel at the post office." and o[3] == "Just a reminder: Sam called.", str(o))
    check("an empty one still makes sense", o[4] == "Just a reminder.", str(o))
