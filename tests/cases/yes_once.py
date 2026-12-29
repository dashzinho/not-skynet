"""Every mail took two yeses or more. He was asked "Shall I send it?",
answered "Go ahead Assistant, you can send it.", and was asked again "for the safety catch"; then "Yes, you can
do both, but why can you not schedule the sending of an email?" was refused, "Uh, yes." was answered "Did you say
yes?", and the fourth yes forwarded one mail. A yes to the question just asked, about that very thing and naming who it
goes to, is the yes. Nothing else is: no question, another question, a no, an old yes, a name never said."""
import json, os, subprocess, sys, tempfile, time

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "guard"))


@spoken.with_key()
def run(check):
    import consent, guard_code
    home = tempfile.mkdtemp(prefix="assistant-yes-once-")
    raw = os.path.join(home, "brain", "raw"); os.makedirs(raw); os.makedirs(os.path.join(home, "state"))
    day = time.strftime("%Y-%m-%d")

    def record(turns):
        now = time.time()
        with open(os.path.join(raw, day + ".jsonl"), "w", encoding="utf-8") as f:
            for ago, role, text in turns:
                f.write(json.dumps(spoken.line({"kind": "turn", "role": role, "text": text, "t": now - ago})) + "\n")

    ASK = "I've saved a draft in German to Acme's service address, asking for a firm ship date and tracking numbers. Shall I send it?"
    record([(60, "user", "Yeah, I got two parcels though."), (40, "assistant", "Coming up."), (30, "assistant", ASK), (12, "user", "Go ahead Assistant, you can send it."), (9, "assistant", "On it.")])
    ok = consent.asked_then_yes("send", raw_dir=raw, names=["acme"])
    check("asked \"Shall I send it?\" and answered \"Go ahead Assistant, you can send it.\": that is the yes", ok[0], str(ok))
    check("...not when the question never named who it goes to", not consent.asked_then_yes("send", raw_dir=raw, names=["landlord"])[0], "")
    check("...and not for a deletion: the question was about sending", not consent.asked_then_yes("delete", raw_dir=raw)[0], "")
    record([(30, "assistant", "Both orders are in the draft. It reads well."), (12, "user", "Yes, send it.")])
    check("a yes with no question before it is not an answer", not consent.asked_then_yes("send", raw_dir=raw)[0], "")
    record([(30, "assistant", "The mail to Acme is ready to send. Shall I close the page?"), (12, "user", "Yes.")])
    check("a yes to another question (close the page?) lets nothing out", not consent.asked_then_yes("send", raw_dir=raw, names=[])[0], "")
    record([(30, "assistant", ASK), (12, "user", "No, wait.")])
    check("a no is a no", not consent.asked_then_yes("send", raw_dir=raw)[0], "")
    record([(700, "assistant", ASK), (600, "user", "Yes, send it.")])
    check("a yes of ten minutes ago is not a yes now", not consent.asked_then_yes("send", raw_dir=raw)[0], "")
    record([(90, "assistant", ASK), (70, "user", "Yes."), (50, "assistant", "Sent. Shall I also write to Robin?"), (12, "user", "What did they say today?")])
    check("after the yes he said something else: the old yes is not carried to a new send", not consent.asked_then_yes("send", raw_dir=raw)[0], "")

    # the same through the lock itself
    env = dict(os.environ, NOTSKYNET_HOME=home, ASSISTANT="1")
    env.pop("NOTSKYNET_UNATTENDED", None)

    def hook(inp, tool="mcp__mail__send_message"):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard_send.py")], input=json.dumps({"tool_name": tool, "tool_input": inp}),
                           capture_output=True, text=True, encoding="utf-8", env=env, cwd=ROOT, timeout=60)
        try:
            return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]
        except Exception:
            return "pass"

    mail = {"to": "service@acme.example.com", "subject": "Orders", "body": "When will they ship?"}
    record([(30, "assistant", ASK), (12, "user", "Go ahead Assistant, you can send it.")])
    check("the mail he just said yes to goes out at the first try, with no second question", hook(mail) == "pass", "")
    check("...a mail to someone the question never named still waits", hook({**mail, "to": "sam@other.example.com"}) == "deny", "")
    record([(30, "assistant", "I'd forward the pickup mail now to robin.sample@gmail.example.com, then send a message at half past three. I need a plain yes: shall I do both?"),
            (12, "user", "Yes, you can do both, but why can you not schedule like the sending of an email like as a task for you to do?")])
    check("\"Yes, you can do both, but why can you not schedule ...?\" forwards the mail to the person named", hook({"id": "1", "to": "robin.sample@gmail.example.com"}, "mcp__mail__forward") == "pass", "")
    record([(30, "assistant", "Here is the thread with Sam."), (12, "user", "Okay.")])
    check("with nothing asked, the first try is refused as before", hook(mail) == "deny", "")

    yes = ["Yes, you can do both, but why can you not schedule like the sending of an email like as a task for you to do?",
           "Yeah, you can go ahead and delete them, but why didn't they run?", "Go ahead, and why can't you do that yourself?"]
    no = ["Yes, but why would you send that?", "Yes, but why?", "Why can't you schedule it?", "Yes, you can, but why not tomorrow?", "You can do both, but wait, why can't you schedule it?",
          "No, but why can't you schedule it?"]
    check("permission in so many words, then a why about something else, is a yes", all(consent.said_yes(t) for t in yes), str([t for t in yes if not consent.said_yes(t)]))
    check("...a doubt about the action, a bare \"but why?\" or a no is not", not any(consent.said_yes(t) for t in no), str([t for t in no if consent.said_yes(t)]))

    ear = open(os.path.join(ROOT, "app", "features", "ears", "ear.js"), encoding="utf-8").read()
    rx = ear.split("const PLAIN_YES = /", 1)[1].split("/i;", 1)[0]
    js = "const r=new RegExp(process.argv[1],'i');console.log(JSON.stringify(JSON.parse(process.argv[2]).map(t=>r.test(t))))"
    said = ["Uh, yes.", "Yes.", "Yeah, yes.", "Assistant, yes please.", "Yes, send it.", "Goal.", "E agora", "Yes, the mail.", "Uh, we got another male.", "Yes and no."]
    got = json.loads(subprocess.run(["node", "-e", js, rx, json.dumps(said)], capture_output=True, text=True, encoding="utf-8").stdout or "[]")
    check("a plain yes in his own voice is not \"heard unclearly\" (\"Uh, yes.\" was answered \"Did you say yes?\"); other short words still are", got == [True] * 5 + [False] * 5, str(got))
    check("...and only when the voice is his", "plainYes = PLAIN_YES.test(" in ear and "E.voice.score >= 0.5" in ear and "&& !plainYes" in ear, "")

    PY = "C:/x/python.exe"
    look = PY + " -c \"\nimport sqlite3\nc=sqlite3.connect('file:data/notes.db?mode=ro',uri=True) if __import__('os').path.exists('data/notes.db') else None\nprint(c)\n\""
    check("a read-only look that names its module in full is not \"code that hides what it does\"", guard_code.risky(look, own=[]) is None, str(guard_code.risky(look, own=[])))
    gone = PY + " -c \"__import__('shutil').rmtree('C:/Users/someone/Documents')\""
    check("...what it does with the module is still judged: a delete outside his folders waits", bool(guard_code.risky(gone, own=[])), "")
    built = PY + " -c \"m='o'+'s'; __import__(m).remove('C:/Users/someone/x.txt')\""
    check("...and a module name built at run time is still hidden code", (guard_code.risky(built, own=[]) or "").startswith("run code that hides"), str(guard_code.risky(built, own=[])))

    rep = open(os.path.join(ROOT, "app", "core", "mind", "replies.js"), encoding="utf-8").read()
    nrx = rep.split("const NOTHING_RX = /", 1)[1].split("/i;", 1)[0]
    lines = ["Nothing needs you. One new mail came in: a newsletter, which I marked read.", "No changes since last night.", "All quiet.",
             "Acme answered your chaser: neither order has shipped.", "Nothing stops you collecting the parcel today: it is open three to seven."]
    got = json.loads(subprocess.run(["node", "-e", js, nrx, json.dumps(lines)], capture_output=True, text=True, encoding="utf-8").stdout or "[]")
    check("a routine's \"Nothing needs you\" is not sent to his phone, whatever it was marked; real news is", got == [True, True, True, False, False] and "NOTHING_RX.test(t.replace(TELL_RX, ''))" in rep, str(got))

    disp = open(os.path.join(ROOT, "app", "features", "screen", "display.js"), encoding="utf-8").read()
    check("an answer whose page is already up, shown while he spoke about it, gets no second page over it", "early = { id: show, at: Date.now() }" in disp
          and "held = held.filter((id) => id === early.id);" in disp and "early = null; });" in disp, "")
