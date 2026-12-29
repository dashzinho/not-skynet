"""15 Dec 2026: a yes given as the answer stays good for five minutes while he talks of something else, unless what he
says since takes it back (consent.py, NO). "Not that", "not this one" and "no, not that one" were written in the record
(mind/requests.js counts "not" as a refusal) and took nothing back: none of NO's words is in them. A short sentence
that opens with "not" is now a no to what is waiting. Only short, and only at its opening: "it's not that hard, go
ahead" is him talking. Nothing here makes anything a yes."""
import datetime as dt
import json
import os
import sys
import tempfile
import time

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import consent

    def record(d, turns, t0):
        with open(os.path.join(d, dt.date.today().isoformat() + ".jsonl"), "w", encoding="utf-8") as f:
            for at, text in turns:
                f.write(json.dumps(spoken.line({"t": t0 + at, "kind": "turn", "role": "user", "text": text})) + "\n")

    def held(after):
        """He said yes to the question; then `after`. Is the yes still good? By both rules that keep a yes."""
        with tempfile.TemporaryDirectory() as d:
            t0 = time.time() - 1000
            record(d, [(5, "Yes, go ahead."), (20, after)], t0)
            return consent.answered_yes_since(t0, d, now=t0 + 25)[0], consent.yes_stands_since(t0, d)[0]

    with spoken.with_key():
        check("a yes holds while he talks about something else (as before)", held("And what is the weather like today?") == (True, True))
        for words in ("Not that.", "not this one", "No, not that one.", "Assistant, not that", "Not the second one", "not like that", "Uh, not now", "Not yet."):
            check(f"\"{words}\" after the yes takes it back", held(words) == (False, False), str(held(words)))
        for words in ("It's not that hard, is it, the weather?", "I did not sleep well, what is on today?", "Whether or not it rains, what is the forecast for today?"):
            check(f"a sentence with \"not\" somewhere in it is him talking, and takes nothing back: \"{words}\"", held(words) == (True, True), str(held(words)))
        check("a long sentence that opens with \"not\" is not a no either", held("Not that it matters much, but what is the weather like today?") == (True, True))
        check("none of them is a yes", not any(consent.said_yes(w) for w in ("not that", "not this one", "it's not that hard, go ahead", "not yet", "no, not that one")))
        check("the words that always took a yes back still do", all(held(w) == (False, False) for w in ("Actually no, wait.", "Hold on.", "cancel that", "não")))
