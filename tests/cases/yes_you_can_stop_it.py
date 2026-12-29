"""26 Dec 2026: he had started their app's little server, was told to close it, and asked "Shall I stop it?" "Uh, yeah, yeah,
you can stop it." was refused: "stop" is one of the words of a no. He said 'I heard "yes, you can stop it", but it didn't
register', and with a match on in the room the next three were taken out as his own voice, coming back. Then nothing."""
import datetime as dt, json, os, subprocess, sys, tempfile, time

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GUARD = os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")

WORDS = r"""const L = require('./app/features/ears/hearing.js');
const said = ['I heard "yes, you can stop it", but it didn\'t register.', 'Shall I stop it?'], yes = 'Yes, you can stop it.';
const go = (t, trigger, after) => L.stripEcho(t, said, trigger, 0.4, 0, after);
console.log(JSON.stringify({ later: [go(yes, 'followup', 3), go(yes, 'wake', 13)], near: [go(yes, 'followup', 0.8), go(yes, 'followup', undefined), go(yes, 'followup', 0), go(yes, 'followup', NaN)],
  over: go(yes, 'barge', 9), both: go('I heard yes, you can stop it, but it didn\'t register. ' + yes, 'followup', 3) }));"""


@spoken.with_key()
def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import consent
    home = tempfile.mkdtemp(prefix="assistant-stop-")
    env = {**os.environ, "ASSISTANT": "1", "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"}
    state, raw = os.path.join(home, "state"), os.path.join(home, "brain", "raw")
    os.makedirs(os.path.join(state, "logs")); os.makedirs(raw)
    day = os.path.join(raw, f"{dt.date.today().isoformat()}.jsonl")

    def denied(cmd, tool="PowerShell"):
        r = subprocess.run([sys.executable, GUARD], input=json.dumps({"tool_name": tool, "tool_input": {"command": cmd}}), capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        return '"deny"' in r.stdout

    def answer(cmd, *words):
        """the command is held, they say these, and it is run again with the marker: does it go?"""
        for f in (day, os.path.join(state, "logs", "actions.log"), os.path.join(state, "live", "yes-questions.json")):
            if os.path.exists(f):
                os.remove(f)
        held = denied(cmd)
        t = time.time()
        with open(day, "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(spoken.line({"kind": "turn", "role": "user", "t": t + 1 + i, "text": w})) + "\n" for i, w in enumerate(words)))
        return held and not denied(cmd + "  # assistant-confirmed")
    kill, gone = "taskkill /PID 999999 /T /F", "Remove-Item D:/made-up/letters -Recurse"
    yes = [["Uh, yeah, yeah, you can stop it."], ["Yes, stop it."], ["Yes, you can kill it now."], ["Yes, you can stop it.", "Yes, you can stop it."], ["yes"], ["Okay, close the server."]]
    no = [["No, stop."], ["Stop it."], ["Stop."], ["yes, no, stop"], ["No, you can't stop it."], ["Yes.", "No wait, stop."], ["Yes, but don't stop it."]]
    wrong = [w for w in yes if not answer(kill, *w)]
    check("asked whether to stop a program, \"yes, you can stop it\" is a yes", not wrong, str(wrong))
    wrong = [w for w in no if answer(kill, *w)]
    check("...and a stop with no yes, a no, and a yes taken back are not", not wrong, str(wrong))
    wrong = [w for w in yes[:4] if answer(gone, *w)]
    check("asked about anything else, \"you can stop it\" is no yes", not wrong, str(wrong))
    check("...and a yes to that still is", answer(gone, "Yes, go ahead."))
    check("a message that says \"kill a program\" does not make its question one about stopping", not consent._answer("yes, you can stop it", False).endswith("do it"))

    # what he started himself needs no question
    d = tempfile.mkdtemp(prefix="made-up-app-")
    bat, other = os.path.join(d, "serve-it.py"), os.path.join(d, "theirs.py")
    for f in (bat, other):
        open(f, "w").write("import time; time.sleep(60)")
    log = os.path.join(state, "logs", "actions.log")
    ps = [subprocess.Popen([sys.executable, f], creationflags=0x08000000) for f in (bat, other)]
    try:
        import psutil
        born = psutil.Process(ps[0].pid).create_time()

        def wrote(kind, ago=1):
            open(log, "w", encoding="utf-8").write(f"{dt.datetime.fromtimestamp(born - ago):%Y-%m-%d %H:%M:%S}  {kind}  {('Start-Process ' + bat)!r}\n")
        stop = f"taskkill /PID {ps[0].pid} /T /F"
        wrote("PowerShell")
        check("a script he started himself is closed without a question", not denied(stop))
        wrote("PowerShell")
        check("...also the other way of writing it", not denied(f"Stop-Process -Id {ps[0].pid} -Force"))
        bad = []
        for name, cmd in (("theirs", f"taskkill /PID {ps[1].pid} /F"), ("two at once", stop + f"; taskkill /PID {ps[1].pid} /F"), ("by name", "taskkill /IM python.exe /F"), ("with more behind it", stop + " & taskkill /IM code.exe /F")):
            wrote("PowerShell")
            if not denied(cmd): bad.append(name)
        for kind, ago in (("PowerShell?", 1), ("PowerShell", 3600)):
            wrote(kind, ago)
            if not denied(stop): bad.append(f"{kind} {ago}")
        check("anything else still asks: theirs, several, by name, one that was held or started long before", not bad, str(bad))
    finally:
        for p in ps:
            p.kill()

    r = subprocess.run(["node", "-e", WORDS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
    o = json.loads(r.stdout) if r.stdout.strip() else {}
    check("a yes in his own words, said seconds after he stopped, is theirs, noise in the room or not", o.get("later") == ["Yes, you can stop it."] * 2, str(o) + r.stderr[-300:])
    check("...right after him, over him, or when it is not known, it is taken out as before", o.get("near") == [""] * 4 and o.get("over") == "", str(o))
    check("his voice at the start of the same recording is still taken out", o.get("both") == "Yes, you can stop it.", str(o))
