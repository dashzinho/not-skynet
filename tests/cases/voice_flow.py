"""22 Nov 2026: he sounded robotic. Each sentence was voiced on its own, so the tune restarted at every full stop, and
at 1.3x speed. Now, after a quick first piece (so he still starts at once), sentences are voiced in twos (never mixing
languages, never too long), and pop-ups still follow him sentence by sentence: each sentence's start inside the audio
is reported as it plays."""
import ast, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load():
    """The daemon's text functions alone (importing it would load the voice model and open the speakers)."""
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import languages
    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    # (15 Dec 2026: pieces() asks quick_head() for a short start of a long first sentence, tests/cases/first_sound_sooner.py)
    names = ("FLOW_WORDS", "FLOW_WORDS_OTHER", "HEAD_OVER", "HEAD_CUT", "DANGLING", "ABBREVIATIONS", "SENTENCES", "TAGS_RX")
    keep = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in ("pieces", "flowing", "marks", "quick_head", "may_cut"))
            or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") in names or any(getattr(e, "id", "") in names for e in getattr(t, "elts", [])) for t in n.targets))]
    ns = {"re": re, "languages": languages}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "tts_daemon", "exec"), ns)
    return ns, src


def run(check):
    ns, src = load()
    text = ("Robin replied ten minutes ago. She says the parcel came too. She asks about dinner on Friday. "
            "Honestly, I'd say yes. Want me to book it?")
    p = ns["pieces"](text, True)
    check("the first sentence is voiced alone, so he starts at once", p[0] == "Robin replied ten minutes ago.", str(p))
    check("the rest is voiced in twos, so the tune carries across full stops",
          p[1:] == ["She says the parcel came too. She asks about dinner on Friday.", "Honestly, I'd say yes. Want me to book it?"], str(p))
    long = "This is a fairly long sentence with quite a lot of words in it, to see the limit. " * 2 + "Short one."
    q = ns["flowing"]([s.strip() + "." for s in long.split(".") if s.strip()])
    check("never more than about thirty words in one go (the next part is ready before this one ends)",
          all(len(x.split()) <= ns["FLOW_WORDS"] or "." not in x[:-1] for x in q), str(q))
    mixed = ns["flowing"](["Je vérifie tout de suite.", "Okay, here it is."])
    check("a French sentence and an English one are never voiced together (each keeps its accent)", len(mixed) == 2, str(mixed))
    m = ns["marks"]("She says hi. Want me to book it?", list(range(1000)))
    check("each sentence of a pair is reported when it starts playing, so pop-ups still follow him",
          [t for _, t in m] == ["She says hi.", "Want me to book it?"] and m[0][0] == 0 and 300 < m[1][0] < 500, str(m))
    check("the player reports every sentence start inside a piece, not only the piece's start",
          "playing.append(mk.pop(0)[1])" in src and "marks(text, s)" in src, "")
    fr = ns["pieces"]("Madrid. C'est la capitale depuis le seizième siècle, au centre du pays. Tu veux que je te montre la carte ?", True)
    check("other languages go in shorter pieces (their model is slower, 22 Nov: a 2.5 s pause after the first word)",
          all(len(x.split()) <= ns["FLOW_WORDS_OTHER"] or "." not in x[:-1] for x in fr[1:]) and len(fr) >= 3, str(fr))
