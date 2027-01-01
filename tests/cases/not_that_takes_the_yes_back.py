"""15 Dec 2026: a yes stays good while he talks of something else, unless what he says since takes it back (consent.py,
stops). "Not that", "not this one" and "no, not that one" were written in the record and took nothing back: none of NO's
words is in them. A short sentence that opens with "not" is a no to what is waiting. Only short, and only at its opening:
"it's not that hard, go ahead" is him talking. Nothing here makes anything a yes."""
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
    acts = [{"kind": "delete", "target": "d:/made-up/letters"}]

    def held(after):
        """He said yes to the question; then `after`. Is the yes still good? For the step, and for the tool that asked."""
        with tempfile.TemporaryDirectory() as d:
            state, raw, t = os.path.join(d, "state"), os.path.join(d, "raw"), time.time()
            os.makedirs(state)
            consent.note_ask("guard", state=state, key="k", acts=acts)
            spoken.answer(state, raw, "Yes, go ahead.", t=t + 2)
            with open(os.path.join(raw, dt.date.fromtimestamp(t + 2).isoformat() + ".jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(spoken.line({"t": round(t + 5), "kind": "turn", "role": "user", "text": after})) + "\n")
            return consent.given("k", acts, now=t + 6, raw_dir=raw, state=state) is not None, consent.answered_yes_since(t - 1, raw, now=t + 6, mine=lambda k: k == "k", state=state)[0]

    with spoken.with_key():
        check("a yes holds while he talks about something else (as before)", held("And what is the weather like today?") == (True, True))
        for words in ("Not that.", "not this one", "No, not that one.", "Assistant, not that", "Not the second one", "not like that", "Uh, not now", "Not yet.", "Actually, keep them.", "Actually keep them, I want to look through those again one day.", "Actually, I would rather we keep the letters for the winter after all."):
            check(f"\"{words}\" after the yes takes it back", held(words) == (False, False), str(held(words)))
        for words in ("It's not that hard, is it, the weather?", "I did not sleep well, what is on today?", "Whether or not it rains, what is the forecast for today?",
                      "Great, I'll leave that to you then, I'm off to the choir.", "Could you put the lamps on and leave them on until ten.", "And keep it short when you tell me how it went, please."):
            check(f"a sentence with \"not\" somewhere in it is him talking, and takes nothing back: \"{words}\"", held(words) == (True, True), str(held(words)))
        check("a long sentence that opens with \"not\" is not a no either", held("Not that it matters much, but what is the weather like today?") == (True, True))
        check("none of them is a yes", not any(consent.said_yes(w) for w in ("not that", "not this one", "it's not that hard, go ahead", "not yet", "no, not that one")))
        check("the words that always took a yes back still do", all(held(w) == (False, False) for w in ("Actually no, wait.", "Hold on.", "cancel that", "não")))
