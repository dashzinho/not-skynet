"""An order such as "Can you send a message to Robin saying don't forget to water the plants" was answered with a question,
"Send it now, send it now" with another, and only "Yes, yes, send it" was taken. An order to
send is meant to send. His own order, in so many words, with the person named and the message his, is the yes. A message
Assistant worded, another person, a "not now", a question whether to send, or anything that is not a message: asked."""
import json, os, sys, tempfile, time

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))


@spoken.with_key()
def run(check):
    import consent, appkit as K
    home = tempfile.mkdtemp(prefix="assistant-ordered-")
    raw = os.path.join(home, "raw"); os.makedirs(raw)
    state = os.path.join(home, "state"); os.makedirs(state)
    day = time.strftime("%Y-%m-%d")

    def record(turns):
        now = time.time()
        with open(os.path.join(raw, day + ".jsonl"), "w", encoding="utf-8") as f:
            for ago, role, text in turns:
                f.write(json.dumps(spoken.line({"kind": "turn", "role": role, "text": text, "t": now - ago})) + "\n")

    PLANTS = "Don't forget to water the plants"
    o = lambda to, text: consent.ordered(to, text, raw_dir=raw)[0]
    record([(20, "user", "Can you send a message to Robin like saying don't forget to water the plants")])
    check("\"send a message to Robin saying ...\" is the order to send it", o("Robin ☀️", PLANTS), "")
    check("...to that person only", not o("Sam", PLANTS), "")
    check("...and that message only: one Assistant worded himself is asked about", not o("Robin", "Hi Robin, could you book a table and bring the tickets before Friday?"), "")
    record([(60, "user", "Can you send a message to Robin saying don't forget to water the plants"), (40, "assistant", "Should it go now, or tomorrow morning at nine?"), (10, "user", "Send it now, not tomorrow.")])
    check("\"Send it now\" after naming the person and the message is the order", o("Robin", PLANTS), "")
    record([(60, "user", "Tell Robin I'll be there at eight."), (10, "user", "Yes.")])
    check("\"Tell Robin I'll be there at eight\" sends \"I'll be there at eight\"", o("Robin", "I'll be there at eight"), "")
    asked = [[(20, "user", "Should I send a message to Robin saying don't forget to water the plants?")],
             [(20, "user", "Send a message to Robin saying don't forget to water the plants, but not now.")],
             [(20, "user", "Send Robin a message tomorrow saying don't forget to water the plants")],
             [(40, "user", "Send a message to Robin saying don't forget to water the plants"), (10, "user", "No wait, don't.")],
             *([(40, "user", "Send a message to Robin saying don't forget to water the plants"), (10, "user", no)] for no in ("No, don't send it now.", "Wait, not right now.", "Cancel that now.")),
             [(20, "user", "Draft a message to Robin saying don't forget to water the plants")],
             [(20, "user", "Robin said don't forget to water the plants")],
             [(900, "user", "Send a message to Robin saying don't forget to water the plants")]]
    bad = []
    for turns in asked:
        record(turns)
        if o("Robin", PLANTS):
            bad.append(turns[-1][2])
    check("a question whether to send, a \"not now\", a later time, a no, a draft, no order at all or an old order is not an order", not bad, str(bad))

    gate = K.Confirm("testchat", brain=home, state=state)
    record([(20, "user", "Can you send a message to Robin saying don't forget to water the plants")])
    p = gate.prepare({"chat": "Robin ☀️", "text": PLANTS}, ask="Send it?", command="chat.py send")
    took = None
    try:
        took = gate.take(p["prepared"])
    except K.AppError as e:
        took = str(e)
    check("the app's own lock lets his ordered message through with no question", p.get("ordered") is True and "do not ask" in p["next"] and isinstance(took, dict) and took["text"] == PLANTS
          and "send a message to Robin" in gate.approved_by, str([p, took]))
    p2 = gate.prepare({"chat": "Sam", "text": PLANTS}, ask="Send it to Sam?", command="chat.py send")
    refused = False
    try:
        gate.take(p2["prepared"])
    except K.AppError:
        refused = True
    check("...the same message to someone he did not name is asked about, and waits", "ordered" not in p2 and "ask" in p2 and refused, str(p2))
    p3 = gate.prepare({"playlist": "Robin", "text": PLANTS, "delete": True}, ask="Delete?", command="x")
    p4 = gate.prepare({"chat": "Robin", "text": PLANTS, "at": "2026-12-06 09:00"}, ask="Send at nine?", command="x")
    check("...and what is not a message to a person now (a deletion, a message for later) is asked as before", "ordered" not in p3 and "ordered" not in p4, "")
