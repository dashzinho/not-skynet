"""Which language a piece of text is in, from its common short words: good enough to tell his French from his English.
Shared by the ears (which model to listen with) and the voice (how to pronounce a line).

    import languages
    languages.guess("Est-ce que tu peux ouvrir Spotify")   # -> "fr"   ("en" when unsure)"""
import re

import json, os  # noqa: E402

# the word lists live in languages.json, shared with the app (languages.js)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "languages.json"), encoding="utf-8") as _f:
    WORDS = {k: set(v) for k, v in json.load(_f).items() if not k.startswith("_")}


def _scores(text):
    """(how many of its words each language knows, the other language that knows most), or (None, None) without words."""
    ws = [w.replace("'", "") for w in re.findall(r"[a-zà-ÿ']+", str(text).lower())]
    if not ws:
        return None, None
    scores = {k: sum(w in v for w in ws) for k, v in WORDS.items()}
    return scores, max((k for k in scores if k != "en"), key=scores.get)


def guess(text):
    """"en", "fr", "pt", "es", "de" or "it": another language only with at least two of its words, and more of them
    than English words."""
    scores, best = _scores(text)
    return best if scores and scores[best] >= 2 and scores[best] > scores["en"] else "en"


def tied(text):
    """A line guess() calls English only because it is a tie: another language has two of its words in it or more,
    and English as many ("a" and "no" are Portuguese words too). Nothing here says which of the two it is, so what
    depends on the line being English does not rely on it (ears/listener.py: the words heard over his own voice)."""
    scores, best = _scores(text)
    return bool(scores) and scores[best] >= 2 and scores[best] == scores["en"]


_STOCK = None


def of_line(text):
    """The language of a line Assistant says: his own stock lines ("Je vérifie.") are looked up in app/features/voice/phrases.json
    (too short to tell from their words), anything else is guessed. The voice uses it to pronounce a line and the ears
    to hear him say it, so his own French is not taken for someone talking over him."""
    global _STOCK
    if _STOCK is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "features", "voice", "phrases.json"), encoding="utf-8") as f:
                _STOCK = {line: lang for lang, cats in json.load(f).items() if not lang.startswith("_") for pool in cats.values() for line in pool}
        except Exception:
            _STOCK = {}
    return _STOCK.get(str(text or "").strip()) or guess(text)
