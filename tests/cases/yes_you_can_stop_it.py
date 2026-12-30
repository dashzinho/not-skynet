"""26 Dec 2026: he had started their app's little server, was told to close it, and asked "Shall I stop it?" "Uh, yeah, yeah,
you can stop it." was refused: "stop" is one of the words of a no. He said 'I heard "yes, you can stop it", but it didn't
register', and with a match on in the room the next three were taken out as his own voice, coming back. Then nothing.
Since 30 Dec 2026 closing a program asks nothing (one_question_each.py); what is left here is a "stop" in the answer to
another question, and his own words coming back."""
import json, os, subprocess

import asking

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

WORDS = r"""const L = require('./app/features/ears/hearing.js');
const said = ['I heard "yes, you can stop it", but it didn\'t register.', 'Shall I stop it?'], yes = 'Yes, you can stop it.';
const go = (t, trigger, after) => L.stripEcho(t, said, trigger, 0.4, 0, after);
console.log(JSON.stringify({ later: [go(yes, 'followup', 3), go(yes, 'wake', 13)], near: [go(yes, 'followup', 0.8), go(yes, 'followup', undefined), go(yes, 'followup', 0), go(yes, 'followup', NaN)],
  over: go(yes, 'barge', 9), both: go('I heard yes, you can stop it, but it didn\'t register. ' + yes, 'followup', 3) }));"""


def run(check):
    wrong, unasked = [], []
    with asking.App() as app:
        for i, words in enumerate((["Uh, yeah, yeah, you can stop it."], ["Yes, stop it."], ["No, stop."], ["Stop it."], ["Stop."], ["yes, no, stop"], ["No, you can't stop it."], ["Yes, but don't stop it."], ["Yes.", "No wait, stop."])):
            gone = f"Remove-Item D:/made-up/letters{i} -Recurse"
            app.guard(gone, tool="PowerShell")
            if not app.asked["said"]:
                unasked.append(words)
            app.hear(words[0], score=0.6)
            for more in words[1:]:
                app.do("talk", text=more)
            if not app.guard(gone, tool="PowerShell"):
                wrong.append(words)
            app.do("press", yes=False)
        check("asked about something else, \"you can stop it\" is no yes; nor is a stop, a no, or a yes taken back", not wrong and not unasked, str([wrong, unasked]))
    with asking.App() as app:
        app.guard(gone, tool="PowerShell"); app.hear("Yes, go ahead.", score=0.6)
        check("...and a yes to it still is", app.guard(gone, tool="PowerShell") == "")

    r = subprocess.run(["node", "-e", WORDS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
    o = json.loads(r.stdout) if r.stdout.strip() else {}
    check("a yes in his own words, said seconds after he stopped, is theirs, noise in the room or not", o.get("later") == ["Yes, you can stop it."] * 2, str(o) + r.stderr[-300:])
    check("...right after him, over him, or when it is not known, it is taken out as before", o.get("near") == [""] * 4 and o.get("over") == "", str(o))
    check("his voice at the start of the same recording is still taken out", o.get("both") == "Yes, you can stop it.", str(o))
