"""26 Dec 2026, a week of his own logs: "sometimes he ... gets cut off". Five times that week he stopped in the middle of
a sentence because the cut-in check took what the microphone heard for the person talking over him. Four of the five
were not the person: other people in the room or the television, three of them talk in another language that the
recogniser wrote down as English words; he then listened to them for up to sixteen seconds and the rest of his
sentence was never said. Two transcriptions with words he was not saying were enough, whoever said them.
Now words alone cut him off only when a voice near the enrolled one was heard in the last two seconds, at the bar
that makes him hesitate (not the firm one: talking over a film the person scored 0.44 to 0.51). A cue word ("wait"),
"stop" and the voice itself cut him off as before, and so do words alone while nobody is enrolled.
The fourth was his own voice: a five-word line of his in Portuguese held two words that are English too, so the line
was taken for English, the microphone was heard as English, and his own Portuguese came back as English words. A line
that is English only by such a tie is now treated like his other languages: words alone do not cut him off."""
import threading
import time


def run(check):
    import numpy as np
    import languages
    import listener as L
    import speaker

    class Vad:                                   # speech is a chunk that is not all zeros
        def predict(self, chunk, frame_size=640):
            return 1.0 if chunk[0] else 0.0

    speech = np.full(L.BLOCK, 3000, np.int16)
    HIS = "The match kicks off at eight tonight and the home side are favourites."
    ROOM = ["The soup is nearly ready now.", "Bring those plates over here please.", "Nobody wants bread with this.", "Maybe pour some water first."]
    TIE = "A lista no ecrã."                      # (Portuguese; "a" and "no" are English words as well)

    def talk_over(voice, heard, enrolled=True, his=HIS):
        """What the cut-in check does while he says `his`, when the microphone is transcribed as `heard` (one after
        another) and the voice in it scores `voice` against the enrolled one: (what feed() returned, the events)."""
        said, events = list(heard), []
        L.transcribe = lambda samples, lang=None, fast=False: said.pop(0) if said else ""
        L.emit = lambda event, **data: events.append((event, data))
        speaker.score = lambda samples: voice
        before = set(threading.enumerate())
        w = L.BargeWatcher()
        w.voice_on, w.echo = enrolled, [0.33] * 10       # (his own voice in this room: the bars are 0.42 and 0.50)
        w.saying(his)
        hit = None
        for _ in range(60):
            hit = w.feed(Vad(), speech)
            end = time.monotonic() + 2
            while (w.busy or w.vbusy) and time.monotonic() < end:    # (each look at the microphone is back before the next block)
                time.sleep(0.001)
            if hit:
                break
        for t in set(threading.enumerate()) - before:
            t.join(5)
        return hit, events

    keep = L.transcribe, L.emit, L.whisper, L.save_echo, speaker.score
    L.whisper, L.save_echo = object(), lambda scores: None
    try:
        hit, events = talk_over(0.2, ROOM)
        lost = [d for e, d in events if e == "bargelost"]
        check("people talking in the room, in a voice that is not theirs: he is not cut off", hit is None, str(hit and hit[:2]))
        check("...and the log says so, without their words", bool(lost) and all(d == {"kind": "barge", "why": "voice"} for d in lost), str(lost))
        check("...while the words heard were the kind that used to cut him off", sum(d.get("verdict") == "barge" for e, d in events if e == "bargecheck") >= 2,
              str([d.get("verdict") for e, d in events if e == "bargecheck"]))
        hit, _ = talk_over(0.46, ROOM)
        check("the person talking over sound (near their voice, under the firm bar): he stops", bool(hit) and hit[0] == "barge", str(hit and hit[:2]))
        hit, _ = talk_over(0.2, ROOM, enrolled=False)
        check("nobody enrolled yet: the words decide, as before", bool(hit) and hit[0] == "barge", str(hit and hit[:2]))
        hit, _ = talk_over(0.2, ["Stop."])
        check("a stop needs no voice, as before", bool(hit) and hit[0] == "stop", str(hit and hit[:2]))
        hit, _ = talk_over(0.2, ["Okay, wait, which one did you mean?"])
        check("nor does a cue word, as before", bool(hit) and hit[0] == "barge", str(hit and hit[:2]))

        tied = getattr(languages, "tied", lambda text: None)
        check("a line that is English only by a tie is known as one", languages.guess(TIE) == "en" and tied(TIE) is True, f"{languages.guess(TIE)} {tied(TIE)}")
        check("plain English, another language beyond doubt and nothing at all are not",
              [tied(t) for t in (HIS, "Vou ver a lista de compras para a semana que vem.", "", "Checking.")] == [False] * 4,
              str([tied(t) for t in (HIS, "Vou ver a lista de compras para a semana que vem.", "", "Checking.")]))
        hit, events = talk_over(0.2, ROOM, enrolled=False, his=TIE)
        check("while he says such a line, words alone do not cut him off (his own voice, heard as English)", hit is None, str(hit and hit[:2]))
        check("...and the log shows the verdict acted on", [d.get("verdict") for e, d in events if e == "bargecheck"][:2] == [None, None],
              str([d.get("verdict") for e, d in events if e == "bargecheck"]))
        hit, _ = talk_over(0.2, ["Okay, wait, which one did you mean?"], enrolled=False, his=TIE)
        check("...a cue word still does", bool(hit) and hit[0] == "barge", str(hit and hit[:2]))
    finally:
        L.transcribe, L.emit, L.whisper, L.save_echo, speaker.score = keep
