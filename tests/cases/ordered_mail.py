"""A mail in his own words. "If I tell you to send an email to Robin, just like saying the parcel came, can you do
it?", "Okay, so do it. Send an email." was answered "Send it?". Then "Shall I schedule it?", "Schedule it." was
answered with the same question again "in one go". And a message WhatsApp had taken was reported "not sent" and sent
a second time. A mail he dictated, to an address a send with his yes has gone to before, goes at his order; "Schedule
it." answers "Shall I schedule it?"; a message that is waiting is never sent twice."""
import json, os, subprocess, sys, tempfile, time
import datetime as dt

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
TOOL = "mcp__mail__send_message"
WHO = "robin.sample@gmail.example.com"


@spoken.with_key()
def run(check):
    import consent
    home = tempfile.mkdtemp(prefix="assistant-ordered-mail-")
    raw = os.path.join(home, "brain", "raw"); os.makedirs(raw); os.makedirs(os.path.join(home, "state")); os.makedirs(os.path.join(home, "config"))
    env = dict(os.environ, NOTSKYNET_HOME=home, ASSISTANT="1", PYTHONUTF8="1")
    env.pop("NOTSKYNET_UNATTENDED", None)
    day = time.strftime("%Y-%m-%d")

    def record(turns):
        now = time.time()
        with open(os.path.join(raw, day + ".jsonl"), "w", encoding="utf-8") as f:
            for ago, role, text in turns:
                f.write(json.dumps(spoken.line({"kind": "turn", "role": role, "text": text, "t": now - ago})) + "\n")

    def hook(inp, tool=TOOL):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard_send.py")], input=json.dumps({"tool_name": tool, "tool_input": inp}),
                           capture_output=True, text=True, encoding="utf-8", env=env, cwd=ROOT, timeout=60)
        try:
            return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]
        except Exception:
            return "pass"

    ORDER = [(40, "user", "Another thing, if I tell you to send an email to Robin, just like saying the parcel came, can you do it?"),
             (35, "assistant", "Yes, through your mail."), (8, "user", "Okay, so do it. Send an email.")]
    came = {"to": [WHO], "subject": "Parcel", "body": "The parcel came"}
    record(ORDER)
    check("a first mail to an address is asked about, even at his order", hook({**came, "subject": "Hello"}) == "deny", "")
    record([(30, "assistant", f"Ready: an email to Robin at {WHO}, saying just \"The parcel came\". Send it?"), (8, "user", "Yeah, I confirm.")])
    check("...his yes sends it", hook(came) == "pass", "")
    known = json.load(open(os.path.join(home, "state", "sending", "send-known.json"), encoding="utf-8"))
    check("...and the address is kept as one he has approved", known == [WHO], str(known))
    record(ORDER)
    check("\"send an email to Robin saying the parcel came\", \"so do it\": the next mail there goes with no question", hook({**came, "subject": "The parcel"}) == "pass", "")
    log = open(os.path.join(home, "state", "logs", "actions.log"), encoding="utf-8").read()
    check("...noted as his own order", "send_message!" in log, log[-300:])
    check("...not a text Assistant worded", hook({"to": [WHO], "subject": "Dinner", "body": "Shall we book the Italian place on Friday at eight?"}) == "deny", "")
    check("...not with someone else on it", hook({"to": [WHO, "sam@other.example.com"], "subject": "The parcel", "body": "The parcel came"}) == "deny", "")
    check("...not a forward, a reply or a deletion for good", hook({"to": [WHO], "body": "The parcel came", "id": "7"}, "mcp__mail__forward") == "deny"
          and hook({"to": [WHO], "body": "The parcel came", "id": "7"}, "mcp__mail__delete_message") == "deny"
          and hook({"id": "7"}, "mcp__mail__trash_message") == "pass", "")
    record([(40, "user", "Send an email to Robin saying the parcel came"), (8, "user", "No wait, don't.")])
    check("...and not after he took it back", hook({**came, "subject": "L"}) == "deny", "")
    record([(20, "user", "Send an email to Sam saying the parcel came")])
    check("...nor to that address when he named someone else", hook({**came, "subject": "M"}) == "deny", "")

    # one question for a mail at a later time
    at = dt.datetime.now() + dt.timedelta(hours=2)
    AT, HM = at.strftime("%Y-%m-%d %H:%M"), at.strftime("%H:%M")

    def timer(*a):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "mind", "mailtimer.py"), *a], capture_output=True, text=True, encoding="utf-8", env=env, cwd=ROOT, timeout=60)
        return r.returncode, r.stdout.strip()

    args = ("add", "--at", AT, "--tool", TOOL, "--input", json.dumps(came), "--what", "the mail to Robin saying The parcel came")
    record([(30, "assistant", f"At {HM} then: an email to Robin at {WHO}, subject \"Parcel\", saying \"The parcel came\". Shall I schedule it?"), (8, "user", "Schedule it.")])
    code, out = timer(*args)
    check("\"Shall I schedule it?\", \"Schedule it.\": kept for that time, not asked again", code == 0 and out.startswith("Added"), out)
    sched = json.load(open(os.path.join(home, "config", "schedule.json"), encoding="utf-8"))
    sjs = open(os.path.join(ROOT, "app", "core", "engine", "run", "schedule.js"), encoding="utf-8").read()
    check("...and it goes at its time even while a game or a call is on", sched[-1].get("anytime") is True and "busy && !e.anytime &&" in sjs, str(sched[-1])[:200])
    record([(30, "assistant", f"At {HM} then: an email to Robin at {WHO}, saying \"The parcel came\". Shall I schedule it?"), (8, "user", "Schedule it for Monday instead.")])
    check("...a change is not a yes", timer(*args)[0] == 1, "")
    check("\"Schedule it.\" is a yes to that question only: on its own it is no yes", not consent.said_yes("Schedule it."), "")
    record([(30, "assistant", f"Ready: an email to Sam at sam@other.example.com saying hello. Shall I send it now?"), (8, "user", "Schedule it.")])
    check("...so it sends nothing now", hook({"to": ["sam@other.example.com"], "subject": "Hi", "body": "Hello"}) == "deny", "")

    seed = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("he is told never to send a waiting message a second time, and that the app asks for a timed mail", "NEVER send it again" in seed and "the app asks them: run it again after their yes" in seed, "")
