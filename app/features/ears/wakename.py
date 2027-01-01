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
import re, unicodedata

NEAR_MIN = 0.06      # a wake-word score at or above this (and under the wake bar) is checked by its words
NEAR_ASLEEP = 0.01   # ...told to sleep: "Nova, wake up please" scored 0.02 to 0.18, ordinary sentences never between 0.01 and 0.06 (215 made-up ones)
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


_PLAIN = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ð": "d", "ı": "i", "ß": "ss", "æ": "ae", "œ": "oe", "þ": "th"})


def plain(name):
    """A name in small letters without its accents ("Zoë": "zoe"), the way a recogniser may write it (engine/settings/paths.js: heardName)."""
    return "".join(c for c in unicodedata.normalize("NFD", str(name or "").lower().translate(_PLAIN)) if not unicodedata.combining(c))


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
        for n in (str(x or "").lower(), plain(x)):
            n = re.sub(r"\s+", " ", n).strip()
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


def after_call(text, name=None, heard=None):
    """What they said after his name, where the recording begins with it (ears/listener.py, record: they said both in one breath). The name is known to
    be there, so it is looked for among the first words, whatever was heard before it, and a "hey" with a name written wrong is taken off too."""
    t = str(text or "")
    m = (re.match(r"^\W*(?:[^\s.!?]+[\s.!?]+){0,5}?" + pattern(name or current(), heard_here() if heard is None else heard) + r"(?![^\W_])(.*)$", t, re.I | re.S)
         or re.match(r"^\W*(?:hey|hay)[\s,]+[^\W\d_]+[,.!?](.*)$", t, re.I | re.S))
    rest = re.sub(r"^[\s,.!?:;-]+", "", m.group(1)) if m else ""
    return rest if re.search(r"[^\W_]", rest) else t


def called(text, name=None, heard=None):
    """His name set off from the rest wherever it stands ("That wasn't for you, Nova. ..."), or, for a recogniser seldom writes the comma, the
    last word of a sentence that was whole without it ("There's somebody here now Nova"). Where it may be what the verb is about ("I built
    Nova") it is not to him. For the open conversation, where the voice is known to be theirs; it wakes nobody."""
    who, day = pattern(name or current(), heard_here() if heard is None else heard), DAY.fullmatch(name or current())
    for s in re.split(r"(?<=[.!?])\s+", str(text or "")):
        if re.search(r"\byou\s+" + who + r"\s*(?:[,.!?;:]|$)|[,;:]\s*" + who + r"\s*[,;:]", s, re.I):
            return True
        m = re.match(r"(.*[^\W_])(\W+)" + who + r"\W*$", s, re.I | re.S)
        if m and not OUR.search(m[1]) and (re.search(r"[,;:]", m[2]) or not day and not OF_HIM.search(m[1]) and (WHOLE.search(m[1]) or IS_SO.search(m[1]))):
            return True
    return False


# (a name that is a day of the week too, "the ferry goes Friday", needs the comma)
DAY = re.compile(r"(?:mon|tues|wednes|thurs|fri|satur|sun)day", re.I)
OUR = re.compile(r"\b(?:my|our|the|his|her|their|an?|new|called|named)\s+(?:\w+\s+){0,2}(?:assistant|helper|computer|robot|ai|app|program|gadget|butler)$", re.I)
# a sentence that is whole before his name: it ends in a word nothing can follow as its object, or says how something is ("the kites are in the hall")
WHOLE = re.compile(r"(?:\b(?:it|this|that|me|them|us|one|ones|here|there|now|then|again|back|home|too|already|yet|today|tonight|tomorrow|please|thanks|thank you|(?:good )?(?:night|morning|evening)|(?:go|carry|come|hold|hang) on))$", re.I)
IS_SO = re.compile(r"(?:\b(?:is|are|am|was|were)|\w['\u2019](?:s|m|re))\s+(?:\S+\s+)*\S+$", re.I)
# ...unless what stands right before his name leads on to it: "it was all Nova", "I named it Nova", "we're proud of Nova", "I'm fixing Nova", "he's broken Nova"
OF_HIM = re.compile(r"(?:\b(?:to|with|about|for|from|of|by|at|like|than|as|without|behind|against|versus|the|a|an|my|our|your|his|her|their|another|is|was|be|been|are|were|and|or|but|if|because|who|"
                    r"just|only|all|not|probably|maybe|still|really|always|called|named)|\w+ing(?: on)?|(?:call|nam)\w* (?:it|this|that|him|her|them)|, that|['\u2019]s (?:\w+ed|\w+en|met|got|made|built|left|lost|had))$", re.I)


# 30 Dec 2026: told to go to sleep, he woke at his name, said to someone or about him. Asleep, it takes "wake up" with the name. It is
# heard by the small model, in any accent, so what only sounds like it counts too: the name beside it, and the wake word's own score
# before anything is transcribed at all, are what keep the rest out. And the name twice, with nothing else: whoever says that is calling.
ASLEEP_BLOCKS = 60   # how much is kept to read then (4.8 s): "wake up" may stand before the name or after it
ASLEEP_BEFORE = 20   # ...of it, this many blocks from before the first sound of the name
ASLEEP_MOST = 38     # they are let finish: read once it has been quiet for ASLEEP_QUIET blocks, or after this many at the latest
ASLEEP_QUIET = 7     # (a fixed second was too short: 6 of 28 made-up voices were heard to the end, 30 Dec 2026)
TWICE = 6.0          # seconds within which the name alone, said again, is a call
UP = (r"(?:(?:a?wak(?:e|ing)|woke|week|weak|wick|wait|way|whack|wack|quake|vake|bake|wik|wek|weck|rake)[\s\-]*(?:up|app|op|ap|hope|cup)\b"
      r"|(?:wakeup|wakey|wake|weakup|wikap|wakup)\b|(?:get|come|time to get)\s+(?:up|back)\b|good morning\b"
      r"|(?:acorda|despierta|r[ée]veil|wach auf|aufwachen|sveglia)\w*(?:-\w+)?)")
# ...or the shape of it, in an accent ("wacky up", "walk your", "wacken up it"): only as the whole of what comes before the name
LIKE_UP = r"a?w(?:al|[aeiu]{1,2})(?:k|c|g)\w*(?:[\s\-]+(?!with|to|by|for|from|and|like|past|over)\w{1,6}){0,3}"
# ...and after the name, where what follows is talk of him as often ("Nova walks the dog"): only what ends the way "up" does
LIKE_UP_AFTER = r"a?w(?:al|[aeiu]{1,2})[kcg](?!(?:s|e[ds]|ends?|ing)\b)(?:\w*(?:oup|up|op|ap|ope)|\w*(?:[\s\-]+\w{1,6})?[\s\-]+(?:up|app?|op|ope|hope|cup))"
BEFORE = r"(?:(?:hey|hay|hi|a|ah|eh|uh|um|oh|ok|okay|yo|hello|and|so|now|no|yes|please|come on|alright|all right|well|can you|could you|you can|time to)[\s,.!]+){0,3}"


def rouses(text, scored=False, name=None, heard=None):
    """('up', what they said after it) when the words wake him who is asleep, ('name', '') when they are his name and nothing
    else, ('', '') otherwise. They must begin a sentence ("when I wake up, Nova ..." is about them). scored: the wake word
    itself was heard, not only something near it; a "wake up" is then enough where the model could not write the name."""
    who = pattern(name or current(), heard_here() if heard is None else heard) + r"(?![^\W_])"
    # ("hey" is written "They" by the small model: only with "wake up" and the name, and nothing more. "They wake up Nova at seven" is about them)
    hey = r"(?:they|the|day|hate|eight|ay|aye)[\s,.!]+(?=(?:wake[\s\-]?up\W+" + who + r"|" + who + r"\W+wake[\s\-]?up)(?:\W+(?:please|now))?\W*$)"
    call = r"(?:" + hey + r"|" + BEFORE + r")(?:" + UP + r"(?:[\s,]+(?:now|please|again|from|for|you|my|the|in|on|a|to)){0,2}[\s,]*" + who + r"(?!\s+(?:is|was|sounds|means)\s+(?:an?|not|what|how|just|so|too|such)\b)|(?:" + who + r"[\s,]*)+(?:(?:please|now|can you|could you|you can|time to)[\s,]+)?" + UP + r"(?!\s+words?\b))"
    names, parts = 0, [re.sub(r"^\W+", "", t) for t in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", str(text or "")).strip())]
    for i, t in enumerate(parts):
        m = re.match(call, t, re.I)
        if not m:
            m = re.fullmatch(BEFORE + r"(?:" + LIKE_UP + r"[\s,]*" + who + r"|" + who + r"[\s,]+" + LIKE_UP_AFTER + r")\W*", t, re.I)
        if not m and scored and len(t.split()) <= 5:
            m = re.match(BEFORE + r"wake[\s\-]?up\b", t, re.I)
        if m:
            return "up", " ".join([t[m.end():].strip(" ,.!?")] + parts[i + 1:]).strip()
        bare = re.fullmatch(BEFORE + r"((?:" + who + r"\W*)+)", t, re.I)
        names += len(re.findall(who, bare.group(1), re.I)) if bare else -99 if t else 0
    return ("up", "") if names > 1 else ("name", "") if names == 1 else ("", "")


def near_miss(score, bar, asleep=False):
    """Is this wake-word score worth checking by its words?"""
    return (NEAR_ASLEEP if asleep else NEAR_MIN) <= score < bar
