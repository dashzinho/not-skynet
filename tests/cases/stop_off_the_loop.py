"""14 Dec 2026: the "stop" heard with no wake word (StopWatcher) was transcribed on the loop that reads the microphone.
In the week of 8-14 Dec the log had 26 "lag" events, each throwing away over 2 s of audio, 25 of them on the processor
model at rest, where one transcription takes longer than the 2 s the loop may fall behind. It is now done on a thread
of its own, as the check for talking over him already was. Here, with a slow stand-in for the transcription and no
microphone: feeding a chunk never waits for it, a stop phrase is still reported, once, and ordinary speech never is.

14 Dec 2026, later the same day (a review of that change): a spoken "stop" could now be lost without a word in the log.
Its result was only looked at by feed(), which the loop skips while he speaks, and thrown away when over 4 s old: a
"stop" said just as he began a sentence was gone. One utterance could wait, so a second pushed a waiting "stop" out.
And the 4 s counted from when it was said, so a slow processor alone could lose it. "Stop" is how he is halted: it is
never dropped for being late, results are collected on every turn of the loop (poll), four utterances can wait, and
the one case where a stop is not acted on (a new request was recorded after it) leaves an event, as does every other
utterance that was not looked at."""
import time


def run(check):
    import numpy as np
    import listener as L

    class Vad:                                   # speech is a chunk that is not all zeros
        def predict(self, chunk, frame_size=640):
            return 1.0 if chunk[0] else 0.0

    class Clock:                                 # the listener's clock, which a slow transcription can move forward
        skew = 0.0

        def monotonic(self):
            return time.monotonic() + self.skew

        def __getattr__(self, name):
            return getattr(time, name)

    quiet, speech = np.zeros(L.BLOCK, np.int16), np.full(L.BLOCK, 3000, np.int16)
    said, calls, events = [], [], []
    took = [0.4]

    def slow(samples, lang=None, fast=False):    # a transcription that takes 0.4 s: five chunks of audio
        calls.append(len(samples))
        time.sleep(took[0])
        return said.pop(0) if said else ""

    def play(w, chunks, wait=0.0):
        """Feed the chunks, then quiet for up to `wait` seconds; what was reported, and the longest one feed took."""
        heard, worst, vad = [], 0.0, Vad()
        todo = list(chunks)
        end = None if todo else time.monotonic() + wait
        while todo or time.monotonic() < end:
            c = todo.pop(0) if todo else quiet
            t = time.monotonic()
            r = w.feed(vad, c)
            worst = max(worst, time.monotonic() - t)
            if r:
                heard.append(r)
            if not todo and end is None:
                end = time.monotonic() + wait
            time.sleep(0.005)
        return heard, worst

    def polled(w, wait):
        """What poll() alone reports over `wait` seconds (the loop while feed() is skipped), and its longest call."""
        heard, worst, end = [], 0.0, time.monotonic() + wait
        while time.monotonic() < end:
            t = time.monotonic()
            r = w.poll()
            worst = max(worst, time.monotonic() - t)
            if r:
                heard.append(r)
            time.sleep(0.005)
        return heard, worst

    def lost(why):
        return [d for e, d in events if e == "stoplost" and d.get("why") == why]

    def spoken(n):                               # n chunks of speech, then the quiet that ends it
        return [quiet] * 3 + [speech] * n + [quiet] * 9

    utter = spoken(6)                            # half a second of speech
    keep, keep_emit, keep_time = L.transcribe, L.emit, L.time
    L.transcribe = slow
    L.emit = lambda event, **data: events.append((event, data))
    try:
        said[:] = ["Stop."]
        heard, worst = play(L.StopWatcher(), utter, 1.0)
        check("feeding a chunk does not wait for the transcription (it took 0.4 s; the loop has 0.08 s a chunk)", worst < 0.1, f"{worst:.3f}s")
        check("the stop phrase is still reported, once", heard == ["Stop."] and len(calls) == 1, f"{heard} {calls}")

        said[:] = ["Stop the music in the kitchen."]
        heard, worst = play(L.StopWatcher(), utter, 0.8)
        check("ordinary speech is not a stop", heard == [] and worst < 0.1, f"{heard} {worst:.3f}s")

        said[:] = ["It is raining.", "Assistant, stop."]
        heard, worst = play(L.StopWatcher(), utter + utter, 1.2)
        check("two short utterances, the second while the first is still being transcribed: both are heard, the stop reported once",
              heard == ["Assistant, stop."] and worst < 0.1, f"{heard} {worst:.3f}s")

        # three in a row: two wait while the first is transcribed (the single place there was lost the one in the middle)
        said[:], calls[:], events[:] = ["It is raining.", "Stop.", "Lovely."], [], []
        heard, worst = play(L.StopWatcher(), spoken(6) + spoken(9) + spoken(12), 1.6)
        check("two utterances waiting behind a third are both transcribed, in the order they were said",
              len(calls) == 3 and calls == sorted(calls) and len(set(calls)) == 3 and heard == ["Stop."] and worst < 0.1,
              f"{heard} {calls} {worst:.3f}s")
        check("...and nothing is said to be lost when nothing was", not [e for e in events if e[0] == "stoplost"], str(events))

        def boom(samples, lang=None, fast=False):
            raise RuntimeError("no model")
        L.transcribe, events[:] = boom, []
        heard, worst = play(L.StopWatcher(), utter, 0.3)
        check("a transcription that fails reports nothing and breaks nothing", heard == [], str(heard))
        check("...and the log says an utterance was not looked at (it may have been a stop)",
              len(lost("error")) == 1 and "text" not in lost("error")[0], str(events))
        L.transcribe = slow

        said[:], events[:] = ["Stop."], []
        w = L.StopWatcher()
        play(w, utter)
        w.forget()                               # a request is being recorded now: what was said before it is over
        heard, _ = play(w, [], 0.8)
        check("a stop from before a new request is not reported after it", heard == [], str(heard))
        check("...and the log says so, without the words",
              len(lost("request")) == 1 and lost("request")[0].get("stop") is True and "text" not in lost("request")[0], str(events))

        said[:], events[:] = ["It is raining."], []
        w = L.StopWatcher()
        play(w, utter)
        w.forget()
        play(w, [], 0.8)
        check("ordinary speech from before a new request leaves nothing in the log", events == [], str(events))

        # "stop" said just as he starts a sentence: the loop skips feed() while he speaks, and only poll() is called
        said[:], events[:] = ["Stop."], []
        w = L.StopWatcher()
        play(w, utter)
        heard, worst = polled(w, 0.8)
        check("a stop whose transcription comes back while he is speaking is reported on the next turn of the loop",
              heard == ["Stop."] and worst < 0.05, f"{heard} {worst:.3f}s")
        heard, _ = play(w, [], 0.2)
        check("...once", heard == [], str(heard))

        # a loaded processor: the transcription takes 6 s (the clock is moved, nobody waits)
        clock = L.time = Clock()

        def six(samples, lang=None, fast=False):
            clock.skew += 6.0
            return "Stop."
        L.transcribe, events[:] = six, []
        heard, _ = play(L.StopWatcher(), utter, 0.4)
        check("a stop whose transcription took 6 s is still reported", heard == ["Stop."], f"{heard} {events}")
        L.time, L.transcribe = keep_time, slow

        # a transcription of 2 s and seven utterances behind it: the loop never waits, four wait, the oldest make room
        said[:], calls[:], events[:], took[0] = [], [], [], 2.0
        w = L.StopWatcher()
        heard, worst = play(w, utter * 7)
        t = time.monotonic()
        w.poll()
        worst = max(worst, time.monotonic() - t)
        check("with a transcription that takes 2 s, no call from the loop that reads the microphone takes more than a few ms",
              worst < 0.05, f"{worst:.3f}s")
        check("at most four utterances wait; one pushed out by a newer one is in the log, without words",
              len(calls) == 1 and len(lost("queue")) == 2 and all("text" not in d for d in lost("queue")), f"{calls} {events}")
        events[:] = []
        t = time.monotonic()
        w.forget()                               # (and nothing is left for the thread to transcribe after this test)
        took_forget = time.monotonic() - t
        check("a new request drops the ones still waiting at once, and the log says how many",
              took_forget < 0.05 and len(lost("request")) == 1 and lost("request")[0].get("waiting") == 4, f"{took_forget:.3f}s {events}")
        took[0] = 0.4

        src = open(L.__file__, encoding="utf-8").read()
        loop = src[src.index("\n    while True:\n        chunk = get_chunk()"):]
        check("the loop collects a finished stop on every turn, before anything that skips the rest of it (he is speaking, paused, learning his voice)",
              "\n        heard = watcher.poll()" in loop and loop.index("\n        heard = watcher.poll()") < loop.index("\n        if enroll_until:"), "")
        check("turning the listening for stop back on forgets what was heard before, and says so if it was a stop",
              "watcher = StopWatcher()        # from now" not in loop and "watcher.forget(" in loop[loop.index('cmd.startswith("stopwatch ")'):][:300], "")
    finally:
        L.transcribe, L.emit, L.time = keep, keep_emit, keep_time
