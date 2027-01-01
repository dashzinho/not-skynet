"""A question begun a moment before he started to talk was lost. The reset at his
first word threw away what they had said by then: of "Meanwhile, what is the capital of Peru?" two words were left, and no
answer came. What they had begun is handed over (OpenWatcher.begun, BargeWatcher.carry) and judged by itself: it was
recorded before he made a sound, so it needs their voice and two words, not words he is not saying."""
import time
import types


def run(check):
    import numpy as np
    import listener as L
    import openconv
    import speaker

    class Vad:
        def predict(self, chunk, frame_size=640):
            return 1.0 if chunk[0] else 0.0
    speech, quiet = np.full(L.BLOCK, 3000, np.int16), np.zeros(L.BLOCK, np.int16)
    keep = L.transcribe, L.emit, L.whisper, L.save_echo, L.ECHO, speaker.score
    L.whisper, L.save_echo, L.emit = object(), lambda s: None, lambda e, **d: None
    L.ECHO = types.SimpleNamespace(ok=True, last_ref=time.monotonic() + 600)

    def talk(blocks, live=True):
        w = openconv.OpenWatcher(lambda e, **d: None, lambda s, a: ("voice", 0.1, False), lambda s: "")
        w.open(300, live)
        for b in blocks:
            w.feed(bool(b[0]), b)
        return w.begun()

    def cut(text, voice=0.7, before=12, after=6, reset=False):
        """-> what the check gives as he starts to talk over `before` blocks of theirs"""
        L.transcribe = lambda samples, lang=None, fast=False: text if len(samples) >= before * L.BLOCK else ""
        speaker.score = lambda samples: voice
        b = L.BargeWatcher()
        b.voice_on = True
        b.saying("Lima has about ten million people.")
        b.reset()
        b.carry([speech] * before)
        if reset:
            b.reset()
        for _ in range(after):
            end = time.monotonic() + 0.05
            while b.begun and b.whole is None and time.monotonic() < end:
                time.sleep(0.001)
            hit = b.feed(Vad(), quiet)
            if hit:
                return hit
    def cut_twice(first, second, voice, start=None, before=6, over=5):
        L.transcribe = lambda samples, lang=None, fast=False: (first if len(samples) <= 6 * L.BLOCK else second) if fast and lang is None else ""
        speaker.score = lambda samples: voice if start is None or len(samples) > 6 * L.BLOCK else start
        b = L.BargeWatcher(); b.voice_on = True; b.talks(True); b.saying("Lima has about ten million people."); b.reset(); b.carry([speech] * before, True, True)
        for i in range(24):
            end = time.monotonic() + 0.05
            while b.begun and b.whole is None and time.monotonic() < end:
                time.sleep(0.001)
            c = speech if i < over else quiet
            hit = b.feed(Vad(), c)
            if hit:
                return hit
    try:
        check("what they had begun is handed over, from its first sound", len(talk([quiet] * 3 + [speech] * 14)) == 17, str(len(talk([quiet] * 3 + [speech] * 14))))
        check("...also when they have just finished", len(talk([speech] * 8 + [quiet] * 4)) == 12)
        check("...and nothing when nobody spoke, or it is not open for real", talk([quiet] * 20) == [] and talk([speech] * 14, live=False) == [])
        hit = cut("Meanwhile, what is the capital of")
        check("it cuts him off, with all they had said", hit is not None and hit[0] == "barge" and hit[1].startswith("Meanwhile") and len(hit[2]) >= 13, str(hit and hit[:2]))
        hit = cut("Mute yourself.", before=9)
        check("two words that were already over count too", hit is not None and hit[0] == "barge", str(hit and hit[:2]))
        hit = cut("Stop.", before=5)
        check("a stop is a stop", hit is not None and hit[0] == "stop", str(hit and hit[:2]))
        check("a word he is saying himself is still theirs: he had not begun", (cut("How many people has Lima") or [0])[0] == "barge")
        late = lambda second, voice=0.7: cut_twice("No,", second, voice)
        check("begun before him and ended over him, too short to judge at first: looked at again when they pause", (late("Know the green lamp.") or [0])[0] == "barge")
        check("...also when so little had been said that not even the voice could be told", (cut_twice("", "No, the green lamp.", 0.7, 0.1) or [0])[0] == "barge" and cut_twice("", "No, the green lamp.", 0.2, 0.1) is None)
        check("...not when all that came after is his own line, nor in another voice", late("No. Lima has about ten million people.") is None and late("No, the green lamp.", 0.2) is None, str((late("No. Lima has about ten million people."), late("No, the green lamp.", 0.2)))[:300])
        src = open(L.__file__, encoding="utf-8").read()
        check("a faint likeness to his name is no call while he is talking himself", L.WAKE_OVER_HIM == 0.6 and "WAKE_OVER_HIM) if speaking_now else" in src, "")
        end = [L.lost_its_end("Anything I should know?", "Anything I should..."), L.lost_its_end("Anything I", "Anything I should know?"), L.lost_its_end("Anything I should know?", "Anything else."), L.lost_its_end("Any", "Any...")]
        check("what they began before him and ended under his voice keeps the end the first look had", end == [True, False, False, False], str(end))
        # his voice is taken out of the microphone from a moment after he begins: until then the first look must not be the last
        was, asked = L.cancelling, []
        L.cancelling = lambda: asked.append(1) or len(asked) > 4
        try:
            soon = cut_twice("", "Is it raining?", 0.7, 0.44)
            L.cancelling = lambda: False
            never = cut_twice("", "Is it raining?", 0.7, 0.44)
        finally:
            L.cancelling = was
        check("...also when his voice is only taken out a moment later; not when it never is", (soon or [0])[0] == "barge" and never is None, str((soon and soon[:2], never and never[:2])))
        w = openconv.OpenWatcher(lambda e, **d: None, lambda s, a: ("voice", 0.1, False), lambda s: "", clock=lambda: 100.0)
        got = []
        for ago in (3, 60):
            w.open(300, True); w.asked = 100.0 - ago; w.feed(True, speech); got.append(len(w.begun()))
        first = [(cut_twice("", "What did I miss?", 0.7, 0.1, before=k, over=4) or [0])[0] for k in (1, 0)]
        check("a tenth of a second before him is enough just after they asked something, for a question whose rest over his voice is too short to be looked at", got[0] == 1 and got[1] == 0 and first == ["barge", 0], str((got, first)))
        check("...a request with words of his line in it is theirs, by the verb he is not saying", (late("Remove the ten million people.") or [0])[0] == "barge" and late("Know Lima has ten million people.") is None)
        w = openconv.OpenWatcher(lambda e, **d: None, lambda s, a: ("", 0.7, False), lambda s: "", clock=lambda: 100.0)
        w.open(300, True)
        b = L.BargeWatcher()
        at_work = []
        for until in (0.0, 1e12):               # not at work; at work on what they asked half a minute ago
            w.works = b.works = until
            at_work.append((w.just(), b.just()))
        check("while he is at work on what they asked, what they add belongs to it, however late", at_work == [(False, False), (True, True)], str(at_work))
        check("one word while he was thinking does not cut him off", cut("Okay.") is None and cut("Um, thanks.") is None)
        check("nor a yes, which is older than what he asks now, nor something merely told", cut("Yes, go ahead.") is None and cut("I think the soup needs more salt.") is None)
        check("somebody else's voice does not", cut("Meanwhile, what is the capital of", voice=0.3) is None)
        check("nor what is said to somebody else", cut("Honey, what is the capital of") is None)
        check("what belongs to an earlier line of his is left alone", cut("Meanwhile, what is the capital of", reset=True) is None)
    finally:
        L.transcribe, L.emit, L.whisper, L.save_echo, L.ECHO, speaker.score = keep
