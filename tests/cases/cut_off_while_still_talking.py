"""15 Dec 2026, from an offline replay of the saved clips and a week of logs: the quiet that ends a request was counted
on the wall clock, while the audio it is about waits in a queue. When the loop that reads the microphone stalls (a
transcription taking the processor), the clock runs on and the audio does not: the first quiet block read after the
stall looked like seconds of silence and ended the request with his next words still in the queue; and quiet read
quickly from the queue counted for less than it was, so the tail kept was too long. Of 59 clips, 3 held a pause
longer than the limit in force (one of 10.3 s) and 6 kept 0.64 to 0.8 s of trailing silence instead of 0.4 s.
Quiet is now counted in the audio itself: blocks read since the last block with speech, times 80 ms. No limit and no
rule of turn_limit is changed: with a clock that keeps time, a request ends on the same block as before.

The same day, for the owner's decision on when a request ends: each finished request now leaves the pauses inside it
(seconds, and how many words were heard by then when the early transcript had them), the wait that ended it and the
rule that set that wait. Numbers only, never the words; the app writes them to the log as one short line."""
import json
import os
import subprocess
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    import numpy as np
    import listener as L

    class Vad:                                   # speech is a chunk that is not all zeros
        def predict(self, chunk, frame_size=640):
            return 1.0 if chunk[0] else 0.0

    class Clock:                                 # the listener's clock, moved by the script and by nothing else
        t = 1000.0

        def monotonic(self):
            return self.t

        def __getattr__(self, name):
            return getattr(time, name)

    class Ran(Exception):                        # the script ran out: the request had not ended
        pass

    quiet, speech = np.zeros(L.BLOCK, np.int16), np.full(L.BLOCK, 3000, np.int16)
    events = []

    def play(script, steps=None, said=None, silence=1.9):
        """Record the scripted blocks ("s" speech, "q" quiet). The clock moves 80 ms a block, as a microphone does,
        or steps[i] seconds before block i. `said`: what the early transcript returns, call by call (None: no speech
        model). Returns (blocks read, blocks kept, text, what record() left in LAST), or None when it gave up."""
        clock, todo, read, before = Clock(), list(script), [0], set(threading.enumerate())
        texts = list(said or [])

        def chunk():
            for t in set(threading.enumerate()) - before:      # the early transcript, if one is running: wait for it,
                t.join(5)                                      # so the run does not depend on how fast a thread starts
            if not todo:
                raise Ran()
            i = read[0]
            read[0] += 1
            clock.t += (steps or {}).get(i, 0.0801)            # (a hair over 80 ms: a block is never early)
            return speech if todo.pop(0) == "s" else quiet

        keep = L.get_chunk, L.time, L.emit, L.transcribe, L.whisper, L.CFG["silence"], dict(L.LAST)
        L.get_chunk, L.time, L.emit = chunk, clock, lambda event, **data: events.append((event, data))
        L.transcribe = lambda samples, lang=None, fast=False: texts.pop(0) if texts else ""
        L.whisper, L.CFG["silence"] = (object() if said is not None else None), silence
        try:
            r = L.record(Vad(), 8.0)
            last = dict(L.LAST)
        except Ran:
            return "ran out", read[0], None, None
        finally:
            L.get_chunk, L.time, L.emit, L.transcribe, L.whisper, L.CFG["silence"] = keep[:6]
            L.LAST.clear()
            L.LAST.update(keep[6])
        if r is None:
            return None
        return read[0], len(r[0]) // L.BLOCK, r[1], last

    lead = "qqq" + "s" * 10                      # 13 blocks: a moment of quiet, then 0.8 s of speech

    # --- a clock that keeps time: the same end points as before (these held before the change too) ---
    r = play(lead + "q" * 40)
    check("with a clock that keeps time, a request with no early transcript ends on the block where the quiet reaches the setting (1.9 s: the 24th quiet block), and 0.4 s of that quiet is kept",
          r is not None and r[:3] == (37, 18, None) and r[3]["waited"] == 1.92, str(r and r[:3]))
    r = play(lead + "q" * 40, said=["What time is it?"])
    check("...and after a short complete question it still ends at 0.9 s (the 12th quiet block), with the early transcript reused",
          r is not None and r[:3] == (25, 18, "What time is it?") and r[3]["waited"] == 0.96, str(r and r[:3]))
    r = play("q" * 110)
    check("...and nothing said is still given up on after the time allowed to start", r is None, str(r))

    # --- the loop stalls for 3 s while he is still talking: the audio waits in the queue, the clock does not ---
    script = lead + "qq" + "q" + "s" * 10 + "q" * 40
    r = play(script, steps={15: 3.0})
    check("a clock that jumps 3 s while his next words are still in the queue does not end the request: the 0.24 s of quiet heard is 0.24 s",
          r is not None and r[0] == 50 and r[1] == 31, str(r and r[:3]))
    r = play(script, steps={15: 3.0}, said=["Can you check the weather in Lisbon for tomorrow morning?"])
    check("...nor with the speech model loaded: both halves are in what is returned, and it ends 1.2 s after the whole sentence",
          r is not None and r[:3] == (41, 31, "Can you check the weather in Lisbon for tomorrow morning?"), str(r and r[:3]))

    # --- the loop catches up: ten blocks of quiet read from the queue in a few ms each ---
    r = play(lead + "q" * 60, steps={i: 0.005 for i in range(13, 23)})
    check("quiet read quickly from the queue counts in full: the request ends after 1.9 s of it and keeps 0.4 s, not over a second",
          r is not None and r[0] == 37 and r[1] == 18 and r[3]["waited"] == 1.92, str(r and r[:3]))

    # --- what the owner decides the end-of-speech rules on: the pauses inside a request ---
    events[:] = []
    script = lead + "q" * 8 + "s" * 10 + "q" * 4 + "s" * 5 + "qq" + "s" * 5 + "q" * 40
    r = play(script, said=["Can you check the", "Can you check the weather in Lisbon for tomorrow morning?"])
    p = (r[3] or {}).get("pauses") if r and r != "ran out" and r[3] else None
    check("a request leaves the pauses inside it: 0.64 s (four words heard by then) and 0.32 s (not known); a gap of 0.16 s between words is not a pause",
          p is not None and p.get("pauses") == [0.64, 0.32] and p.get("words") == [4, None], str(p))
    check("...the wait that ended it and the rule that set that wait (a complete sentence of 8 to 20 words: 1.2 s)",
          p is not None and p.get("ended") == 1.2 and p.get("limit") == 1.2 and p.get("rule") == "sentence", str(p))
    keep_emit = L.emit
    L.emit = lambda event, **data: events.append((event, data))
    try:
        events[:] = []
        L.LAST["pauses"] = p
        L.emit_pauses()
        L.LAST["pauses"] = None
        L.emit_pauses()
    finally:
        L.emit = keep_emit
    sent = [d for e, d in events if e == "pauses"]
    check("...sent once as an event of its own, numbers and the rule's name only: none of his words",
          len(sent) == 1 and sent[0] == p and all(not isinstance(v, str) or v in L.TURN_RULES for v in sent[0].values())
          and "Lisbon" not in json.dumps(sent), str(sent))
    r = play(lead + "q" * 40)
    p = r[3].get("pauses") if r else None
    check("a request with no pause and no early transcript says so: ended by the silence setting",
          p is not None and p["pauses"] == [] and p["ended"] == 1.92 and p["limit"] == 1.9 and p["rule"] == "silence", str(p))
    names = {L.turn_rule(t, 2.0)[1] for t in ["", "Can you check the", "So in May", "What time is it?",
                                               "Can you set up a skill like when I arrive at my computer?",
                                               "Do the Daily Briefing"]}
    check("each branch of turn_limit has a name, and turn_limit itself answers as before",
          names == {"base", "trailing", "opener", "short", "sentence", "patient"} and names <= set(L.TURN_RULES)
          and all(L.turn_limit(t, 2.0) == L.turn_rule(t, 2.0)[0] for t in ["So in May", "What time is it?", "Do the Daily Briefing"])
          and L.turn_limit("Do the Daily Briefing", 2.0) == 2.0 + 4 / 25, str(names))

    # --- the early transcript is still being written when the request ends: that time is his to wait too ---
    todo, keep = list(lead + "q" * 40), (L.get_chunk, L.emit, L.transcribe, L.whisper, L.CFG["silence"], dict(L.LAST))
    L.get_chunk, L.emit = lambda: speech if todo.pop(0) == "s" else quiet, lambda event, **data: None
    L.transcribe = lambda samples, lang=None, fast=False: time.sleep(0.5) or "What time is it?"
    L.whisper, L.CFG["silence"] = object(), 1.9
    try:
        text = L.record(Vad(), 8.0)[1]
        late = time.monotonic() - L.LAST.get("ended", time.monotonic())
    finally:
        L.get_chunk, L.emit, L.transcribe, L.whisper, L.CFG["silence"] = keep[:5]
        L.LAST.clear()
        L.LAST.update(keep[5])
    check("a transcription that outlasts the quiet is counted from the end of that quiet", text == "What time is it?" and 0.35 <= late <= 1.5, f"{text} {late:.2f}")

    src = open(L.__file__, encoding="utf-8").read()
    loop = src[src.index("\n    while True:\n        chunk = get_chunk()"):]
    check("the pauses follow every request that was heard (his own, and one that cut in)",
          loop.count("emit_pauses()") == 2 and all("emit_pauses()" in loop[i:i + 400] for i in
                                                   [loop.index('emit("text", text=text, barge=True'), loop.index('emit("text", text=text, trigger=trigger')]), "")

    js = r"""
const ear = require('./app/features/ears/ear.js');
console.log(JSON.stringify([
  ear.pausesLine({ e: 'pauses', pauses: [0.64, 0.32], words: [4, null], ended: 1.2, limit: 1.2, rule: 'sentence' }),
  ear.pausesLine({ e: 'pauses', pauses: [], words: [], ended: 1.92, limit: 1.9, rule: 'silence' }),
  ear.pausesLine({ e: 'pauses', pauses: ['my bank account', 0.5], words: ['secret'], ended: 'the words', limit: 2, rule: 'Lisbon tomorrow' }),
]));"""
    out = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        lines = json.loads(out.stdout.strip().splitlines()[-1])
    except Exception:
        lines = [out.stdout + out.stderr]
    check("the app writes them to the log as one short line",
          lines[:2] == ["ear: pauses [0.64/4w,0.32] ended 1.2 (sentence 1.2)", "ear: pauses [] ended 1.92 (silence 1.9)"], str(lines))
    check("...which can hold numbers only, whatever arrives", len(lines) == 3 and lines[2] == "ear: pauses [?,0.5] ended ? (? 2)", str(lines))
    ej = open(os.path.join(ROOT, "app", "features", "ears", "ear.js"), encoding="utf-8").read()
    check("...in place of the raw event, not beside it", "m.e !== 'pauses'" in ej and "J.log(pausesLine(m))" in ej, "")
