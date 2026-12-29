"""Waking on the name alone: "Nova" as well as "Hey Nova" (whatever the person calls the assistant).

A wake-word model is trained on "hey" and the name; the bare name scores lower, usually
under the bar. So a near miss (a score in the band NEAR_MIN up to the wake bar, with speech in it) is checked a second
way: the last second and a half is transcribed and woken on only when the words are the name used to address him,
at the start of what was said ("Nova", "Nova, open Spotify", "hey Nova", "a Nova", "ok Novah"). The name in
the middle of a sentence ("I told Nova that", "the Nova app") does not wake him: that keeps false wakes low.

22 Dec 2026: only the last 1.6 s were read, so a sentence often reached the check without its beginning, and "are you
coming on Friday, or" stood there as "Friday, or". Measured in 14 voices with six sentences that hold the default
name in passing: 21 of 84 woke him, 24 of 84 across a room; with 2.6 s, 1 and 1. "Hey Friday" across a room was
caught 25 times in 28 instead of 22. More is heard before the name now, so it may also open a later sentence of it
("That's it. Nova, open Spotify").
Pure functions, no audio: tested in tests/cases/wake_on_the_name.py.
"""
import re

NEAR_MIN = 0.06      # a wake-word score at or above this (and under the wake bar) is checked by its words
BLOCKS = 32          # how much is read for that check, in blocks of 80 ms: 2.6 s, about 1.3 s of it before the name
MIN_SPEECH = 3       # speech blocks (80 ms each) the clip must hold to be worth transcribing
GAP = 1.5            # seconds between two such checks at most once (a television must not keep the card busy)

# The ways a recogniser really mishears a name are the person's own: "wakeHeard" in config/settings.json, a list of
# spellings (19 Dec 2026: one name's mishearings were written here; a product for any name keeps them with the person).
LEAD = r"(?:(?:hey|hay|hi|a|ah|eh|uh|um|oh|ok|okay|yo|hello|say)[\s,.!]+){0,2}"
_made = {}


def current():
    """What the assistant is called here (the person's choice, else the product's default: engine/settings/notskynet_paths.py)."""
    try:
        import notskynet_paths as P
        return P.assistant()
    except Exception:
        return "Assistant"


def heard_here():
    """The person's own list of how their assistant's name gets written by the recogniser (settings "wakeHeard")."""
    try:
        import notskynet_paths as P
        v = P.settings().get("wakeHeard") or []
        return tuple(str(x)[:24] for x in v if isinstance(x, str) and re.fullmatch(r"[^\W\d_][\w '\-]{1,23}", x.strip()))[:20] if isinstance(v, list) else ()
    except Exception:
        return ()


def _one(n):
    out = []
    for ch in n:
        out.append(re.escape(ch) + "+" if ch.isalnum() else r"[\s'\-]*")
    return r"\s?".join(out) + "h?"


def pattern(name, heard=()):
    """The name as a recogniser may write it (18 Dec 2026: the name is the person's own, it was one name written
    here): its letters, each one or more times ("Novah", "Novaa"), a space or a dash where the name has one or
    where the recogniser puts one, and an h it may add at the end. No other letters: a name is not guessed from a
    word that is like it. The spellings the person listed as heard for it are read the same way, beside it."""
    forms = []
    for x in [name] + list(heard or ()):
        n = re.sub(r"\s+", " ", str(x or "").strip().lower())
        if n and n not in forms:
            forms.append(n)
    if not forms:
        forms = ["assistant"]
    return "(?:" + "|".join(_one(n) for n in sorted(forms, key=len, reverse=True)) + ")"


def _re_for(name, heard=()):
    k = (name, tuple(heard or ()))
    if k not in _made:
        _made.clear()
        _made[k] = re.compile(r"^\W*" + LEAD + pattern(name, heard) + r"(?:\b|$)(?P<rest>.*)$", re.I | re.S)
    return _made[k]


def spellings(name=None):
    """The name as the recogniser should expect it (ears/listener.py: its hot words)."""
    return str(name or current())


def addressed(text, name=None, heard=None):
    """(True, the rest after the name) when the words begin by calling him by name; (False, "") otherwise."""
    rx = _re_for(name or current(), heard_here() if heard is None else heard)
    m = rx.match(text or "")
    if not m:                                    # the name at the start of a later sentence of what was heard
        m = next((x for x in map(rx.match, re.split(r"(?<=[.!?])\s+", text or "")[1:]) if x), None)
    if not m:
        return False, ""
    rest = re.sub(r"^[\s,.!?:;-]+", "", m.group("rest") or "").strip()
    return True, rest


def near_miss(score, bar):
    """Is this wake-word score worth checking by its words?"""
    return NEAR_MIN <= score < bar
