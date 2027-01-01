"""27 Dec 2026: "I said hey and never got back anything". Four times he woke and gave up after eight silent seconds. They
had said the name and waited for an answer, and he was waiting for the request; and their new headset gave the same voice
a sixth as loud, so that the speech detector missed words. Quiet after his name, he now answers to it, and while a request
is recorded the detector hears a quiet microphone louder."""
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    import numpy as np
    import listener as L

    class Clock:
        t = 1000.0
        def monotonic(self): return self.t
        def __getattr__(self, name): return getattr(time, name)

    class Vad:
        def predict(self, chunk, frame_size=640): return 1.0 if chunk[0] >= 2000 else 0.0

    quiet, loud, faint = (np.full(L.BLOCK, v, np.int16) for v in (0, 3000, 500))

    def play(script, called=True, back=True, by=1.0, says={}):
        """says: {block: "1" / "0"}: the app says he begins or stops speaking. -> (when he answered, blocks read, blocks kept or None)"""
        clock, n, at = Clock(), [0], []
        def chunk():
            if n[0] in says: L.commands.put("speaking " + says[n[0]])
            c = script[n[0]] if n[0] < len(script) else "q"
            n[0] += 1; clock.t += 0.0801
            if n[0] > 600: raise RuntimeError("never ended")
            return {"q": quiet, "s": loud, "f": faint}[c]
        keep = L.get_chunk, L.time, L.emit, L.whisper, L.BOOST, L.SPEAKING
        L.get_chunk, L.time, L.whisper, L.BOOST = chunk, clock, None, by
        L.emit = lambda e, **d: at.append(n[0]) if e == "called" else None
        L.BACK.set() if back else L.BACK.clear()
        try:
            r = L.record(Vad(), 8.0, called=called)
        finally:
            L.get_chunk, L.time, L.emit, L.whisper, L.BOOST, L.SPEAKING = keep
            L.BACK.set()
        return at, n[0], r and len(r[0]) // L.BLOCK

    at, n, r = play("q" * 300)
    check("his name and nothing more: he answers once, within a second, and then has the full eight seconds for the request", len(at) == 1 and 8 <= at[0] <= 11 and 105 <= n <= 114 and r is None, str((at, n, r)))
    at, n, r = play("qqq" + "s" * 12)
    check("a request that follows the name is not talked over", at == [] and r, str((at, n, r)))
    at, n, r = play("q" * 300, called=False)
    check("a wake that was not plainly them is not answered out loud", at == [] and r is None and n <= 102, str((at, n, r)))
    at, n, r = play("q" * 300, back=False)
    check("...nor is anything said while his hearing is still coming back: he answers when he can be used", at == [], str(at))
    at, n, r = play("q" * 25 + "s" * 8 + "q" * 300, says={23: "1", 33: "0"})
    check("what he says himself is not taken for theirs", len(at) == 1 and r is None and n > 125, str((at, n, r)))
    at, n, r = play("q" * 25 + "s" * 8 + "q" * 10 + "s" * 12, says={23: "1", 33: "0"})
    check("...and what they say after it is", len(at) == 1 and r, str((at, n, r)))
    check("a faint voice is lost as it comes, and heard when the name set the measure", play("qqq" + "f" * 12, called=False)[2] is None and play("qqq" + "f" * 12, called=False, by=L.boost(0.13))[2], "")
    check("...a voice that is loud enough is left as it is, and nothing is made more than six times louder", (L.boost(1.0), L.boost(0.8), L.boost(0.01), L.boost(None)) == (1.0, 1.0, 6.0, 1.0), "")
    # "Any other mail, Nova?": the wake word is handed what the open conversation held
    keep = L.transcribe, L.not_theirs, L.wakename.current, L.emit, L.get_chunk, L.time
    try:
        def ends(words, before="qqq" + "s" * 20 + "q" * 3, theirs=""):
            clock, at = Clock(), []
            def chunk():
                clock.t += 0.0801
                if clock.t > 1030: raise RuntimeError("never ended")
                return quiet
            L.get_chunk, L.time = chunk, clock
            L.transcribe, L.not_theirs, L.wakename.current, L.emit = (lambda s, **k: words), (lambda s, *a, **k: (theirs, 0.9, False)), (lambda: "Nova"), (lambda e, **d: at.append(e))
            r = L.record(Vad(), 8.0, called=True, held=[{"q": quiet, "s": loud}[c] for c in before])
            return r and r[1], at.count("called"), bool(L.LAST["held"])
        good = [ends(t) for t in ("Any other mail, Nova?", "Who is it from, Nova?", "Dim the lamp, Nova.")]
        check("a request with his name at its end is the request, whichever ear woke", [g[1:] for g in good] == [(0, True)] * 3 and good[0][0] == "Any other mail, Nova?", str(good))
        none = [ends("The soup needs salt. Nova?"), ends("Nova?"), ends("Any other mail, Nova?", theirs="voice"), ends("any other mail, Nova?", before="s" * 26),
                *(ends("Did you lock the door? Nova?", before="qqq" + "s" * 12 + "q" * gap + "s" * 5 + "q" * 7) for gap in (6, 12, 20))]
        check("...not what was only said before his name, another voice, or half a sentence: he answers to his name as ever", none == [(None, 1, False)] * 7, str(none))
        check("...a short breath before his name is no such pause", ends("Any other mail? Nova?", before="qqq" + "s" * 12 + "qqq" + "s" * 5 + "q" * 7)[2])
    finally:
        L.transcribe, L.not_theirs, L.wakename.current, L.emit, L.get_chunk, L.time = keep
    ear, src = (open(os.path.join(ROOT, "app", "features", "ears", f), encoding="utf-8").read() for f in ("ear.js", "listener.py"))
    check("...and a yes before his name is held to the rule of one said without it", '(trigger == "open" or LAST["held"]) and not wakename.addressed(text)[0]) and openconv.is_yes(text)' in src, "")
    check("he says nothing of the kind while a question waits for their yes", "m.e === 'called' && !(J.pendingAsk && J.pendingAsk())" in ear, "")
    check("each wake sets the measure, and a wake that heard nothing keeps all of its sound", "BOOST = boost(woke_by.get(" in src and "BOOST" in L.main.__code__.co_names and "BOOST" not in L.main.__code__.co_varnames and "chunks[-int(20 * RATE" in src, "")
