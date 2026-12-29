"""14 Dec 2026: over 8-14 Dec, 333 requests waited 2.08 s at the median between his last word and the end of listening
(8-14 words 2.0 s, 15-20 words 2.24 s). A complete sentence of 8 to 20 words now ends after 1.2 s of silence at most.
Here: exactly that rule, and that every other one is as it was (trailing off, openers, the short request at 0.9 s,
unfinished sentences, and anything over 20 words)."""


def run(check):
    import listener as L

    def sentence(n, end="."):
        return " ".join(["Please"] + ["check"] * (n - 2) + ["messages"]) + end

    tl = L.turn_limit
    got = {n: tl(sentence(n), 1.5) for n in (7, 8, 14, 20, 21, 30)}
    check("a complete sentence of 8 to 20 words ends after 1.2 s of silence", got[8] == got[14] == got[20] == 1.2, str(got))
    check("...a question or an exclamation too", tl(sentence(9, "?"), 1.5) == 1.2 and tl(sentence(12, "!"), 1.5) == 1.2, "")
    check("...and never later than the wait he has set", tl(sentence(10), 1.0) == 1.0 and tl(sentence(10), 2.0) == 1.2, "")
    check("7 words is still the short request (0.9 s)", got[7] == 0.9, str(got))
    check("over 20 words keeps its patience", abs(got[21] - (1.5 + 21 / 25)) < 1e-9 and abs(got[30] - 2.7) < 1e-9, str(got))
    check("an unfinished sentence of that length keeps its patience (no full stop yet)",
          abs(tl(sentence(10, ""), 1.5) - 1.9) < 1e-9 and abs(tl(sentence(16, ""), 1.5) - (1.5 + 16 / 25)) < 1e-9, "")
    check("trailing off still waits 3 s, at any length",
          tl(sentence(10, ","), 1.5) == 3.0 and tl(sentence(10, "..."), 1.5) == 3.0 and tl("Can you check my messages and then tell me the", 1.5) == 3.0, "")
    check("an opener still waits 3 s", tl("So in May", 1.5) == 3.0 and tl("And then", 1.5) == 3.0, "")
    check("as people say them: a one-sentence request is taken sooner, a two-word one as before",
          tl("Can you look through my old holiday photos?", 1.5) == 1.2 and tl("Play some music.", 1.5) == 0.9, "")
