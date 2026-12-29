"""15 Dec 2026, from a week of logs: of 54 times he woke and then heard nothing, 44 had fewer than three blocks of
speech in the 1.6 s that woke him. That looks like a way to tell a false wake from a real one, but the audio of the
real wakes was never kept, so nobody can say that no real "Hey Assistant" would be refused. Nothing is refused: every
wake now says how many blocks of speech its audio held (and how loud it was), so the decision can be made on a week
of both kinds."""


def run(check):
    import numpy as np
    import listener as L

    class Vad:                                   # speech is a chunk that is not all zeros; remembers like the real one
        def __init__(self):
            self._h, self._c, self.heard = "h0", "c0", 0

        def predict(self, chunk, frame_size=640):
            self.heard += 1
            self._h, self._c = f"h{self.heard}", f"c{self.heard}"
            return 1.0 if chunk[0] else 0.0

    quiet, speech = np.zeros(L.BLOCK, np.int16), np.full(L.BLOCK, 3000, np.int16)
    vad = Vad()
    ev = L.wake_evidence(vad, [quiet] * 13 + [speech] * 7)
    check("a wake says how many blocks of speech its audio held, and how loud it was",
          ev == {"level": L.level_of(speech), "speech": 7}, str(ev))
    check("...every block of it was looked at, and the detector is left as it was for the request that follows",
          vad.heard == 20 and (vad._h, vad._c) == ("h0", "c0"), f"{vad.heard} {vad._h}")
    ev = L.wake_evidence(Vad(), [quiet] * 20)
    check("a wake on no speech at all says 0", ev == {"level": 0.0, "speech": 0}, str(ev))

    class Broken:
        def predict(self, chunk, frame_size=640):
            raise RuntimeError("no model")
    ev = L.wake_evidence(Broken(), [speech] * 20)
    check("a count that fails never stops him waking: the level alone", ev == {"level": L.level_of(speech)}, str(ev))

    src = open(L.__file__, encoding="utf-8").read()
    loop = src[src.index("\n    while True:\n        chunk = get_chunk()"):]
    check("the wake event carries it", 'woke_by = wake_evidence(vad, wakebuf)' in loop and 'emit("wake", score=round(score, 2), **woke_by)' in loop, "")
    i = loop.index('if trigger == "wake":\n            wv = voice_of(')
    check("...and it is evidence only: nothing about whether he wakes reads it",
          "wake_evidence" not in loop[i:loop.index("watcher.forget()        #")] and loop.count("wake_evidence(") == 1, "")
