"""5 Dec 2026: "why can you not schedule the sending of an email, as a task for you to do?" A mail can be approved now
for a later time (mind/mailtimer.py): his yes to a question that names what, to whom and when keeps exactly that call,
and the lock on what goes out lets exactly that call through, once, when its time has come. Nothing else passes: no
yes, no time in the question, another input, too early, hours too late, a second time."""
import json, os, subprocess, sys, tempfile, time
import datetime as dt

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = "mcp__mail__send_message"


@spoken.with_key()
def run(check):
    home = tempfile.mkdtemp(prefix="assistant-timed-")
    raw = os.path.join(home, "brain", "raw"); os.makedirs(raw); os.makedirs(os.path.join(home, "state")); os.makedirs(os.path.join(home, "config"))
    env = dict(os.environ, NOTSKYNET_HOME=home, ASSISTANT="1", PYTHONUTF8="1")
    env.pop("NOTSKYNET_UNATTENDED", None)
    day = time.strftime("%Y-%m-%d")
    at = dt.datetime.now() + dt.timedelta(hours=2)
    AT, HM = at.strftime("%Y-%m-%d %H:%M"), at.strftime("%H:%M")

    def record(turns):
        now = time.time()
        with open(os.path.join(raw, day + ".jsonl"), "w", encoding="utf-8") as f:
            for ago, role, text in turns:
                f.write(json.dumps(spoken.line({"kind": "turn", "role": role, "text": text, "t": now - ago})) + "\n")

    def timer(*a):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "mind", "mailtimer.py"), *a], capture_output=True, text=True, encoding="utf-8", env=env, cwd=ROOT, timeout=60)
        return r.returncode, r.stdout.strip()

    def hook(inp, tool=TOOL, e=None, **more):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard_send.py")], input=json.dumps({"tool_name": tool, "tool_input": inp, **more}),
                           capture_output=True, text=True, encoding="utf-8", env=e or env, cwd=ROOT, timeout=60)
        try:
            return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]
        except Exception:
            return "pass"

    def shift(seconds):                     # the kept time moved, as if the clock had
        f = os.path.join(home, "state", "sending", "send-timed.json")
        items = json.load(open(f, encoding="utf-8"))
        for e in items:
            e["at"] = int(time.time() + seconds)
        json.dump(items, open(f, "w", encoding="utf-8"))

    inp = {"to": ["maria@gmail.example.com"], "subject": "Parcel", "body": "It came."}
    args = ("add", "--at", AT, "--tool", TOOL, "--input", json.dumps(inp), "--what", "the mail to Maria about the parcel")
    record([(30, "assistant", "The draft to Maria is ready."), (12, "user", "Okay.")])
    check("without a yes to a question, nothing is kept for later", timer(*args)[0] == 1 and "NOT ADDED" in timer(*args)[1], timer(*args)[1])
    record([(30, "assistant", "The mail to Maria about the parcel is drafted. Shall I send it?"), (12, "user", "Yes.")])
    check("a yes to a question that never said when is not a yes for later", timer(*args)[0] == 1 and f"at {HM}?" in timer(*args)[1], timer(*args)[1])
    record([(30, "assistant", f"The mail to Maria about the parcel is drafted. Shall I send it at {HM}?"), (12, "user", "Yes, do that.")])
    code, out = timer(*args)
    sched = json.load(open(os.path.join(home, "config", "schedule.json"), encoding="utf-8"))
    check("his yes to what, to whom and when keeps the mail for that time, as a task on the schedule", code == 0 and out.startswith("Added") and len(sched) == 1
          and sched[0]["at"] == HM and sched[0]["on"] == AT[:10] and sched[0]["side"] is False and 'maria@gmail.example.com' in sched[0]["prompt"], out + str(sched)[:200])
    record([(30, "assistant", "Here is the thread."), (12, "user", "Okay.")])
    check("before its time the call is refused like any other", hook(inp) == "deny", "")
    shift(-60)
    check("at its time another input is still refused", hook({"to": ["maria@gmail.example.com"], "body": "Something else."}) == "deny", "")
    check("...a background helper cannot use it", hook(inp, agent_id="a1") == "deny", "")
    check("...and exactly that call goes through, with nobody asked again", hook(inp) == "pass", "")
    check("...once: a second time it is refused", hook(inp) == "deny", "")
    check("the list says it was sent", "sent" in timer("list")[1], timer("list")[1])

    record([(30, "assistant", f"The answer to Sam is drafted. Shall I send it at {HM}?"), (12, "user", "Yes.")])
    inp2 = {"to": ["sam@gmail.example.com"], "body": "Yes, at nine."}
    code, out = timer("add", "--at", AT, "--tool", TOOL, "--input", json.dumps(inp2), "--what", "the answer to Sam")
    record([(30, "assistant", "Here is the thread."), (12, "user", "Okay.")])
    shift(-4 * 3600)
    check("hours past its time it does not go any more, and the list says so", code == 0 and hook(inp2) == "deny" and "NOT SENT" in timer("list")[1], timer("list")[1])
    shift(3600)
    eid = out.split("(")[1].split(")")[0]
    c2, o2 = timer("cancel", eid)
    sched = json.load(open(os.path.join(home, "config", "schedule.json"), encoding="utf-8"))
    shift(-60)
    check("cancelled, it is off the schedule and never goes", c2 == 0 and all(eid not in e["name"] for e in sched) and hook(inp2) == "deny", o2)
    past = (dt.datetime.now() - dt.timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M")
    record([(30, "assistant", f"The answer to Sam is drafted. Shall I send it at {HM}?"), (12, "user", "Yes.")])
    check("a time already past is not kept", timer("add", "--at", past, "--tool", TOOL, "--input", json.dumps(inp2), "--what", "x")[0] == 1, "")
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("he knows he can time a mail, and how", "mailtimer.py add --at" in ins and "Never say a mail cannot be timed" in ins, "")
