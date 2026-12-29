"""15 Dec 2026: the check for talking over him (BargeWatcher) had the weakness the stop heard at rest (StopWatcher)
had until 14 Dec. Every "speaking 0" and "speaking 1" from the app resets it, and a reset threw away the transcription
then under way: a "stop" said as his sentence ended, which is when it is said, came back a moment after the reset and
was dropped with nothing in the log. Its result was also a single place that a second transcription could write over.
Now a transcription under way at a reset (or back and not yet looked at) is still examined, for a stop and nothing
else: the loop collects it on every turn (poll). An ordinary cut-in from before a reset stays dropped, as it must: the
reset is what keeps his own echo from cutting him off. The one stop that is not acted on is one from before a request
that has since been recorded (forget), and that leaves a "bargelost" event: the kind only, never the words.
The rules that decide what a cut-in is (verdict) are not touched."""
import threading
import time


def run(check):
    import numpy as np
    import listener as L

    class Vad:                                   # speech is a chunk that is not all zeros
        def predict(self, chunk, frame_size=640):
            return 1.0 if chunk[0] else 0.0

    speech = np.full(L.BLOCK, 3000, np.int16)
    events, said, calls = [], [], []
    gate = threading.Event()

    def held(samples, lang=None, fast=False):    # a transcription that comes back when the test lets it
        calls.append(len(samples))
        text = said.pop(0) if said else ""
        gate.wait(5)
        return text

    def settle(before):
        for t in set(threading.enumerate()) - before:
            t.join(5)

    def under_way(his="The match kicks off at eight tonight and Benfica are favourites."):
        """A watcher with one transcription started and not yet back, as when he talks over the end of a sentence."""
        gate.clear()
        w = L.BargeWatcher()
        w.voice_on, w.echo = False, []           # (no voiceprint in this test, and nothing to write to the home)
        w.saying(his)
        before = set(threading.enumerate())
        n = len(calls)
        hits = [w.feed(Vad(), speech) for _ in range(20)]
        end = time.monotonic() + 2
        while len(calls) == n and time.monotonic() < end:      # (the thread has been started; let it reach the model)
            time.sleep(0.002)
        return w, before, len(calls) == n + 1 and not any(hits)

    def finish(w, before):
        gate.set()
        settle(before)

    def polls(w, feed=False):
        got = []
        for _ in range(3):
            r = w.poll()
            if r:
                got.append(r)
            if feed:
                r = w.feed(Vad(), speech)
                if r:
                    got.append(("feed",) + tuple(r[:2]))
        return got

    def lost():
        return [d for e, d in events if e == "bargelost"]

    keep = L.transcribe, L.emit, L.whisper, L.save_echo
    L.transcribe, L.whisper, L.save_echo = held, object(), lambda scores: None
    L.emit = lambda event, **data: events.append((event, data))
    try:
        # as before: a stop whose transcription comes back while he is still speaking halts him from feed()
        said[:], events[:] = ["Stop."], []
        w, before, started = under_way()
        check("while he speaks, what the microphone hears is transcribed off the loop", started, str(calls))
        finish(w, before)
        hit = w.feed(Vad(), speech)
        check("a stop that comes back while he is still speaking is reported by feed(), as before",
              bool(hit) and hit[0] == "stop" and w.poll() is None and lost() == [], f"{hit and hit[:2]} {events}")

        # the lost one: "stop" said as his sentence ends; "speaking 0" resets the watcher, then the words come back
        said[:], events[:] = ["Stop."], []
        w, before, started = under_way()
        w.reset()
        check("nothing is reported before the transcription is back", started and w.poll() is None, "")
        finish(w, before)
        got = polls(w)
        check("a stop whose transcription was under way when he finished his sentence is still reported, once",
              got == ["Stop."] and lost() == [], f"{got} {events}")

        said[:], events[:] = ["No, I meant tomorrow's match."], []
        w, before, started = under_way()
        w.reset()
        finish(w, before)
        got = polls(w, feed=True)
        check("an ordinary cut-in from before the reset is discarded as before: nothing reported, nothing in the log",
              started and got == [] and events == [], f"{got} {events}")

        said[:], events[:] = ["Hold on."], []
        w, before, started = under_way("Hold on, I am still looking at the figures for you.")
        w.reset()
        finish(w, before)
        got = polls(w)
        check("his own words coming back (\"hold on\" while he is saying it) are not a stop after a reset either",
              started and got == [] and events == [], f"{got} {events}")

        # back, but not yet looked at when the reset comes (the app's "speaking 0" is read before the audio is fed)
        said[:], events[:] = ["Assistant, stop."], []
        w, before, started = under_way()
        finish(w, before)
        w.reset()
        got = polls(w)
        check("a stop that was back but not yet looked at when the reset came is reported too", got == ["Assistant, stop."], f"{got} {events}")

        # two resets in a row ("speaking 0" then "speaking 1" for his next sentence)
        said[:], events[:] = ["Stop."], []
        w, before, started = under_way()
        w.reset()
        w.reset()
        finish(w, before)
        got = polls(w, feed=True)
        check("...and so is one that outlives two resets (his next sentence has begun)", got == ["Stop."], f"{got} {events}")

        # a request has been recorded since: the stop was not said to it
        said[:], events[:] = ["Stop."], []
        w, before, started = under_way()
        w.reset()
        w.forget()
        finish(w, before)
        got = polls(w)
        check("a stop from before a request that has since been recorded is not acted on", got == [], str(got))
        check("...and the log says so: the kind and the reason, never the words",
              lost() == [{"kind": "stop", "why": "request"}], str(events))

        said[:], events[:] = ["No, I meant tomorrow's match."], []
        w, before, started = under_way()
        w.reset()
        w.forget()
        finish(w, before)
        got = polls(w)
        check("ordinary speech from before a request leaves nothing in the log", got == [] and events == [], f"{got} {events}")

        # after a false cut-in the words are not trusted for a while (bargecool): that holds for a late stop too
        said[:], events[:] = ["Stop."], []
        w, before, started = under_way()
        w.words_off_until = time.monotonic() + 60
        w.reset()
        finish(w, before)
        got = polls(w)
        check("while words are not trusted (after a false cut-in) a late stop is not acted on, and that is in the log",
              got == [] and lost() == [{"kind": "stop", "why": "cool"}], f"{got} {events}")

        # one place for a result: a transcription from before a reset can no longer write over the one that follows
        said[:], events[:] = ["It is raining.", "Stop."], []
        w, before, started = under_way()
        w.reset()
        for _ in range(20):
            w.feed(Vad(), speech)
        check("a transcription from before a reset does not write over, or run beside more than, the one after it", len(calls) >= 2 and w.busy, str(len(calls)))
        finish(w, before)
        hit = w.feed(Vad(), speech)
        check("...the one after the reset is judged by feed() as always", bool(hit) and hit[0] == "stop" and polls(w) == [], f"{hit and hit[:2]}")

        t = time.monotonic()
        for _ in range(2000):
            w.poll()
        check("poll() costs nothing when there is nothing (the loop calls it on every turn)", time.monotonic() - t < 0.05, f"{time.monotonic() - t:.3f}s")

        src = open(L.__file__, encoding="utf-8").read()
        loop = src[src.index("\n    while True:\n        chunk = get_chunk()"):]
        check("the loop collects a late stop on every turn, before anything that skips the rest of it",
              "\n        late = barge.poll()" in loop and loop.index("\n        late = barge.poll()") < loop.index("\n        if enroll_until:"), "")
        check("...and a request being recorded is where what was said before it stops counting",
              "barge.forget()" in loop[loop.index("watcher.forget()        #"):][:400], "")
    finally:
        gate.set()
        L.transcribe, L.emit, L.whisper, L.save_echo = keep
