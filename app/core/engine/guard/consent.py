"""His yes: the one place that decides whether what the person said is a clear yes, and finds what they said after a
question. Used by the safety guard (risky commands) and by appkit Confirm (an app CLI acting for them), so both agree
on what a yes is.

    import consent
    consent.said_yes("yes, send it")            # True
    consent.said_yes("yes but change the end")  # False: a no or a change in it is never a yes
    consent.answered_yes_since(t0)              # (True, "yes please") if the last thing said after t0 is a clear yes

What they said comes from the raw record (<brain>/raw/DATE.jsonl, kind "turn", role "user"), written by the app the
moment it is heard, before the model sees it: the model cannot make a yes up."""
import datetime as dt
import json
import os
import re


def _name():
    """The assistant's name as a pattern: people say it before their yes or no ("Nova, yes"). (18 Dec 2026: one name
    was written into every pattern here; it is the person's own choice now, engine/settings/notskynet_paths.py: assistant().)"""
    try:
        import notskynet_paths as P
        # (until 27 Dec 2026 the record of their words carried the product's default name where they addressed it:
        # both are read here)
        # ...and the plain word, which people say to any of them ("assistant, yes")
        names = {P.assistant().lower(), str(P.product().get("assistant") or "assistant").lower(), "assistant"}
        return "(?:" + "|".join(re.escape(n).replace(r"\ ", r"\s+") for n in sorted(names)) + ")"
    except Exception:
        return "(?:assistant)"


NAME = _name()

YES = re.compile(
    r"^(?:(?:hey |ok |okay )?" + NAME + r"[,.!]?\s*)?(?:"
    r"yes|yeah|yep|yup|sure|ok|okay|go ahead|go right ahead|proceed|go for it|go on|go(?=\W*$)|do it|run it|please do|confirm(?:ed)?|correct|right|absolutely|"
    r"(?:it|that)(?:'s| is) (?:ok|okay|fine|alright|all right|good)|fine|alright|sounds good|that works|works for me|all good|"
    r"please|do that|just do it|i (?:already |just )?said yes|that(?:'s| is) a yes|mhm+|mm-?hm+|uh[- ]?huh|sure thing|"
    r"definitely|of course|send it|send|post it|buy it|delete it|exactly|i do(?=\W*$)|just (?:do|run|send) it|that(?:'s| is) (?:correct|right)|"
    r"sim|claro|pode|podes|envia|manda|oui|ouais|vas-y|envoie|d'accord|s[ií]|vale|ja|genau|certo)\b", re.I)
NO = re.compile(r"\b(?:no|nope|don'?t|do not|wait|stop|cancel|never|hold on|not yet|change|não|nao|espera|non|attends|annule|nein|warte|"
                r"skip|leave|ignore|abort|nah|never ?mind|hang on|think|tomorrow|shut up|scrap|nobody|no one|kill|para|nicht)\b", re.I)
# 15 Dec 2026: "not that", "not this one", "no, not that one" said after a yes were in the record and took nothing
# back: none of NO's words is in them (mind/requests.js has had "not" among its refusals since 14 Dec, so they were
# written, and read here by a pattern without it). "Not" by itself cannot join NO: a yes that is held must outlast
# "it's not that hard, is it" and "I did not sleep well". So: a short sentence (six words at most) that OPENS with
# "not", after his name or a sound. It only ever takes a yes back (takes_back, below); said_yes never read it.
NOT_THIS = re.compile(r"^\W*(?:(?:no|nope|nah|oh|ah|uh+|um+|er+|well|ok|okay|hey|and|but|actually|please|" + NAME + r")\b[\s,.!?;:-]*)*not\b", re.I)
MAX_NO_WORDS = 6
# A yes that is taken back, put off, made to depend on something, or is really a question, is not a yes
# (23 Nov 2026: "absolutely not", "ok, forget it", "sure, another time", "yes if you take out the network part" and
# "right, what does it do?" all counted, because each opens with a yes word).
NOT_A_YES = re.compile(r"\b(?:not|n't|rather|later|forget|but|if|unless|except|first|maybe|perhaps|another time|some other time|busy|instead|only|without|remove|take out|"
                       r"what|why|how|which|who|when|where|tell me|show me|explain|details?|wrong|dangerous|risky|sure about|yeah right|hmm+|depois|d'abord|plus tard|aber|wenn|sp[aä]ter)\b", re.I)
MAX_WORDS = 10            # a yes is short; a long sentence that opens with "ok" is him talking, not agreeing
# Permission given in so many words is a yes however it opens, and may be a full sentence (23 Nov 2026: asked five times
# to restart Discord, he answered "Uh, you can restart Discord, by the way", "Yes, you have my approval to force close
# Discord and launch it with debugging" and "I say yes"; none counted, and he was asked again each time).
LEAD = re.compile(r"^(?:(?:uh+|um+|er+|well|so|and|look|listen|ok|okay|alright|please|i (?:say|said)|say|like i said|as i said|again|" + NAME + r"|hey " + NAME + r")\b[\s,.!:;-]*)+", re.I)
GRANT = re.compile(r"^(?:yes|yeah|yep|go ahead|do it|(?:yes[,.!]?\s*)?you (?:have|got|'ve got) my (?:approval|permission|authori[sz]ation|consent|ok|okay|go[- ]ahead|yes|blessing)|"
                   r"i (?:approve|authori[sz]e|agree|allow it|confirm)|approved|permission granted|you (?:can|may)|feel free|tens a minha|podes|pode|tu peux|du darfst)\b", re.I)
MAX_GRANT_WORDS = 28
# What stands in front of the answer and is no part of it: a sound, a greeting, his name. The wake word said before a
# yes is heard as anything ("A Assistant, yes." on 1 Dec 2026, refused as "not a clean answer"; the same recording heard
# again gives "A Assistant? Yes.", "Eh Assistant? Yes." and "Hey Assistant, yes").
ADDRESS = re.compile(r"^(?:(?:a|ah|ay|eh|hey|hi|oh|ok|okay|and|so|uh+|um+|mm+|well|yes|yeah)\b[\s,.!?-]*)*" + NAME + r"\b[\s,.!?:;-]*(?=\S)", re.I)
SOUND = re.compile(r"^(?:(?:ah|oh|eh|mm+)\b[\s,.!]+(?!h))+(?=\S)", re.I)          # (not "mm-hm", not "uh huh": those are the yes)
ASIDE = re.compile(r"^(.{2,120}?)[,.;]?\s+(?:but|and)\s+why\s+(?:can(?:'t|not)?|couldn't|could|didn't|did|doesn't|does|isn't|wasn't|won't)\b[^?]*\?\s*$", re.I | re.S)
PERMITS = re.compile(r"\b(?:you can|you may|go ahead|do (?:it|both|that)|send it)\b", re.I)
# what a question must be about for a yes to it to let something go out, or be deleted (asked_then_yes)
ABOUT = {"send": r"\b(?:send|sending|forward|reply|answer|e-?mail|mail|message|post|share|invite|invitation|accept|decline)\w*",
         "delete": r"\b(?:delete|deleting|trash|remove|bin|erase)\w*",
         "later": r"\b(?:send|sending|forward|reply|answer|e-?mail|mail|message|schedul|tim(?:e|ed|ing)\b)\w*"}
# "Schedule it." is the yes to "Shall I schedule it?", and to nothing else (it is no yes to "Shall I send it now?")
SCHEDULE_IT = r"(?:(?:yes|yeah|yep|ok|okay|sure|please)[,.!]?\s+)*(?:please\s+)?(?:schedule|time|set|plan|programa|agenda|programme|planifie)\s+(?:it|that|this|the (?:e-?mail|mail|message))(?:\s+(?:please|then|up))?\W*$"


# "Stop", "kill" and "close" are a no to every question but one: whether to stop, kill or close something. 26 Dec 2026:
# "Shall I stop it?", "Uh, yeah, yeah, you can stop it." and it was refused; so were the three after it.
STOP_IT = re.compile(r"\b(?:stop|kill|end|quit|close|shut(?: down)?)\s+(?:it|that|this|them|both|the [\w-]+(?: [\w-]+)?)(?:\s+down)?(?=\s+(?:now|please|then)\b|\W*$|[,.!])", re.I)
AGREES = re.compile(r"\b(?:yes|yeah|yep|yup|sure|ok|okay|go ahead|please|you can|you may)\b", re.I)


def _answer(text, stopping):
    """Their words, where `stopping` (the question was whether to stop something): with an agreement in front, "stop it" is "do it"."""
    t = str(text or "")
    m = STOP_IT.search(t) if stopping else None
    return STOP_IT.sub("do it", t) if m and AGREES.search(t[:m.start()]) else t


def _stopping(mine, state):
    """Is the caller's own question whether to end a program? Only as the guard notes it, in its own fixed words (never read
    from a message that waits, which may say "stop" or "close" itself)."""
    own = [q for q in _questions(state) if mine and mine(q["key"])]
    return bool(own and own[-1].get("source") == "guard" and own[-1].get("about") == "kill a program")


def said_yes(text):
    """A clear yes and nothing that takes it back: no "no" or "not" in it, no condition ("if", "but", "first"), no
    putting it off, no question, and short. Bracketed notes in front are ignored."""
    t = re.sub(r"^(?:\[[^\]]*\]\s*)+", "", str(text or "")).strip()
    t = re.sub(r"^\W+", "", t)
    if not re.search(r"[^\W\d_]", t):                           # (nothing said: a noise, a dot)
        return False
    named = ADDRESS.match(t)
    if named:                                                   # "A Assistant? Yes." (a yes word in front of the name stays said)
        t = ("yes, " if re.match(r"(?:yes|yeah)\b", t, re.I) else "") + t[named.end():]
    t = SOUND.sub("", t)                                        # "Oh yes", "Mm, yes"
    t = re.sub(r"\bwhy not\b", "", t, flags=re.I).strip() or t          # ("yeah, sure, why not" is a yes, not a question)
    # "Yes, send it now" is heard as "Yes, send it, no" (1 Dec 2026, three times in a minute: "And Assistant, yes, and
    # no", "Yes and Now", "Yes, send it, no."). After a yes that names the action, a bare closing "no" is "now".
    # Only that: a yes, the action by name, then "no". "Yes and no" on its own is what it says, not a yes (review,
    # 1 Dec 2026: it counted, and so did "yes I heard that, no").
    t = re.sub(r"^((?:and |so |ok(?:ay)? )?(?:" + NAME + r"[,.]?\s*)?(?:yes|yeah|yep|go ahead|do it)[,.]?\s+(?:please\s+)?(?:send it|send|do it|go ahead)),?\s+(?:and\s+)?no\W*$", r"\1 now", t, flags=re.I)
    t = re.sub(r"^no (?:problem|worries)\b[,.!]?\s*", "", t, flags=re.I).strip() or "ok"       # ("no problem, go ahead")
    # "Yes, cancel it" / "yes, delete that" answers a question about cancelling or deleting: the verb is the action
    if re.match(r"^(?:" + NAME + r"[,.]?\s*)?(?:yes|yeah|yep|sure|ok|okay)[,.!]?\s+(?:please\s+)?(?:cancel|remove|delete)\s+(?:it|that|them|the \w+)(?:\s+please)?\W*$", t, re.I):
        return True
    # Permission in so many words, then a "but why can't you ...?" about something else, is still the permission
    # (5 Dec 2026: "Yes, you can do both, but why can you not schedule the sending of an email?" was refused, and it
    # took him four yeses to get one mail forwarded). Only a why about what cannot or did not happen: "but why
    # would you send that?" doubts the action and stays a question.
    aside = ASIDE.match(t)
    if aside and PERMITS.search(aside.group(1)) and said_yes(aside.group(1)):
        return True
    if not t or "?" in t or NO.search(t) or NOT_A_YES.search(t) or re.search(r"n['’]t\b|\bcannot\b", t, re.I):
        return False
    if len(t.split()) <= MAX_WORDS and YES.search(t):
        return True
    t = LEAD.sub("", t)                                         # "uh, ...", "I say yes", "Assistant, ..."
    return bool(t) and len(t.split()) <= MAX_GRANT_WORDS and bool(GRANT.search(t))


def _theirs(e):
    """The app signs what they said (memory/record/index.js) with a key only it holds, and gives its children the key that
    checks the signature (NOTSKYNET_SIGN_PUB, engine/guard/turnsig.py). A line without the app's signature was not written by
    the app: 10 Dec 2026, a "yes" appended to the record by a run nobody attends counted as theirs.
    (14 Dec 2026: the signature was an HMAC with the key of the run, which the conversation's own session holds too, so
    that session could sign a yes itself. The key that checks no longer signs.)
    No key, no yes: a run nobody attends is given none, and what the app did not start cannot tell who wrote a line
    (24 Dec 2026: there an unsigned line counted, so an ability run outside the app could take a yes nobody said)."""
    pub = os.environ.get("NOTSKYNET_SIGN_PUB")
    if not pub:
        return False
    try:
        import turnsig
        return turnsig.theirs(pub, e.get("t"), e.get("text"), e.get("sig"))
    except Exception:
        return False


def _turns_since(t0, raw_dir=None):
    """What was said after t0 (epoch seconds) by either, oldest first, from the raw record of today and yesterday."""
    if raw_dir is None:
        import notskynet_paths as P
        raw_dir = P.RAW
    out = []
    for d in (dt.date.today() - dt.timedelta(days=1), dt.date.today()):
        try:
            with open(os.path.join(raw_dir, f"{d.isoformat()}.jsonl"), encoding="utf-8") as fh:
                for line in fh:
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    if e.get("kind") == "turn" and float(e.get("t") or 0) > t0 and not (e.get("role") == "user" and (e.get("via") or not _theirs(e))):      # (via: posted to the app, not said)
                        out.append(e)
        except OSError:
            pass
    return sorted(out, key=lambda e: e.get("t") or 0)


def user_turns_since(t0, raw_dir=None):
    """What the person said after t0."""
    return [e for e in _turns_since(t0, raw_dir) if e.get("role") == "user"]


def takes_back(text):
    """What they said after a yes is a no to it: one of NO's words anywhere, or a short sentence that opens with "not"."""
    t = str(text or "")
    return bool(NO.search(t)) or (len(t.split()) <= MAX_NO_WORDS and bool(NOT_THIS.match(t)))


_judged = {}             # (one check looks at the same yes more than once)


def _for_something_else(turn, said_since, at, own, state):
    """Was this yes the answer to something asked aloud since, that nobody noted (note_ask)? 23 Dec 2026: a mail waited,
    they heard "Sunny. Shall I put it on screen?", and their yes to that sent the mail. The running app has it read by a
    small session (engine/guard/whichyes.js). Held back, the question is noted anew: the next yes is read with what was said from
    then on, so that one mix-up is not in the way of the answer that clears it up. No app, no answer in time: False, and
    the yes counts by the rules here alone."""
    talk = []
    for e in said_since:
        if e is turn or float(e.get("t") or 0) >= at - 0.5:       # (the record rounds to whole seconds)
            talk.append({"role": e.get("role"), "text": PRESSED.sub("", str(e.get("text", "")))})
        if e is turn:
            break
    about = own.get("about") or "an action of the assistant's"
    if re.search(r"\s", str(own.get("key") or "")):                # (a command; what an app prepared has only a number)
        about += ": " + own["key"]
    k = json.dumps([about, talk])
    if k not in _judged:
        import notskynet_paths as P
        _judged[k] = bool((P.call_app("/whichyes", body={"about": about[:600], "talk": [dict(e, text=e["text"][:200] + " ... " + e["text"][-200:] if len(e["text"]) > 400 else e["text"]) for e in talk[-10:]]}, timeout=5, as_json=True) or {}).get("other"))
        if _judged[k] and own:
            _note(own["source"], own["key"], own.get("about", ""), state)
    return _judged[k]


def _meant_here(turn, said_since, t0, mine, state):
    """What they said at `turn` answers the caller's own question: nothing else was asked of them (note_ask) between the
    two. 23 Dec 2026: a push the guard held and a message prepared after it both went on one "yes", with only the
    message shown. Commands the guard held one after the other are one question, unless they spoke in between or were
    asked something (said_since: what both said since t0)."""
    said = float(turn.get("t") or 0)
    since = [q for q in _questions(state) if q["at"] >= t0 - 1]
    press = PRESSED.match(str(turn.get("text", "")))
    asked = [q for q in since if (q["at"] <= float(press.group(1)) if press else q["at"] < said)]
    if press and not (asked and asked[-1]["at"] == float(press.group(1))):
        return False                                       # (the card was of a question the caller does not know of, or none that was put to them)
    own = [q for q in asked if mine and mine(q["key"])]
    if not own and mine and any(mine(q["key"]) for q in since):
        return False                                       # (said before it was asked: the guard's log knows whole seconds only)
    at = own[-1]["at"] if own else t0
    later = [q for q in asked if q["at"] > at]
    if later and not (own and all(q["source"] == "guard" for q in own[-1:] + later) and not any(
            at < float(e.get("t") or 0) < later[-1]["at"] and (e.get("role") == "user" or "?" in str(e.get("text", ""))) for e in said_since)):
        return False
    if handed_over(state) and not own:
        return False                                       # (what another AI asked for goes on a yes to its own question, no other)
    # (a press on the very card: there is nothing to read out of the talk around it. On the card of a command held right
    # after this one it is read as a spoken yes is: were both asked about?)
    if press and (not own or own[-1]["at"] == float(press.group(1))):
        return bool(own)
    return not _for_something_else(turn, said_since, at, own[-1] if own else {}, state)


# The Yes on the card of the question that waits (screen/press.py), as the app writes it: with the time that question was
# asked, so it says itself which one it answers. The app strips the mark from anything said, typed or posted
# (memory/record/index.js), and the line is signed like any other of theirs.
PRESSED = re.compile(r"^\[pressed (\d+(?:\.\d+)?)\] ")


HOLD = 300               # a yes given as the answer stays good this long while they talk about something else


def answered_yes_since(t0, raw_dir=None, now=None, mine=None, state=None):
    """(yes, their words): yes if the LAST thing they said after t0 is a clear yes, or if their FIRST words after t0
    (the answer to the question) were a clear yes, said within the last few minutes, and nothing they said since
    takes it back (24 Nov 2026: he said yes, then asked for his briefing, and the yes was gone: he was asked again
    and again). (False, "") if they said nothing yet. A yes counts for the question asked last before it only: `mine`
    tells the caller's own question by the key it was noted with (note_ask)."""
    import time
    t0 = max(t0, handed_over(state) or 0)
    both = _turns_since(t0, raw_dir)
    turns = [e for e in both if e.get("role") == "user"]
    if not turns:
        return False, ""
    stopping = _stopping(mine, state)
    last = str(turns[-1].get("text", ""))
    if said_yes(_answer(last, stopping)) and _meant_here(turns[-1], both, t0, mine, state):
        return True, last
    first = str(turns[0].get("text", ""))
    age = (now if now is not None else time.time()) - float(turns[0].get("t") or 0)
    if said_yes(_answer(first, stopping)) and age <= HOLD and _meant_here(turns[0], both, t0, mine, state) and not any(takes_back(_answer(e.get("text", ""), stopping)) for e in turns[1:]):
        return True, first
    return False, last


def handed_over(state=None):
    """Is something being done that another AI asked for (mind/gate.js)? Then what the person ordered or agreed to a moment
    ago was not said to it: only a yes to its own question, asked since, lets anything go. -> when it began, or 0. One that
    cannot be read counts as begun just now."""
    import time
    try:
        with open(os.path.join(os.path.dirname(_questions_file(state)), "gate.json"), encoding="utf-8") as fh:
            return float(json.load(fh)["since"])
    except FileNotFoundError:
        return 0
    except Exception:
        return time.time()


def asked_then_yes(about, raw_dir=None, now=None, within=180, names=(), also=None, mine=None, state=None):
    """(True, the question, their words) when the last thing they said, in the last few minutes, is a clear yes, and
    what Assistant said just before it ended in a question about this very kind of thing (about: "send" or "delete"),
    naming every one of `names` (who it goes to). Then the yes was already given when the action is first tried, and
    it is not asked a second time (4 and 5 Dec 2026: "Shall I send it?", "Go ahead Assistant, you can send it.", and then
    "One more yes for the safety catch": every mail took two yeses). Not when the guard or an app put its own question to
    them since they spoke before (note_ask): the yes is to that one. `mine`: as in answered_yes_since."""
    import time
    if handed_over(state):
        return False, "", ""
    now = now if now is not None else time.time()
    turns = [e for e in _turns_since(now - 900, raw_dir) if float(e.get("t") or 0) <= now + 5]
    theirs = [i for i, e in enumerate(turns) if e.get("role") == "user"]
    if not theirs:
        return False, "", ""
    i = theirs[-1]
    words = str(turns[i].get("text", ""))
    if PRESSED.match(words):                                    # (a press answers the card it was on, which was never this question)
        return False, "", words
    # `also`: words that are a yes to THIS kind of question only ("Schedule it." after "Shall I schedule it?")
    echo = bool(also and re.match(also, re.sub(r"^\W+", "", words), re.I) and not NO.search(words) and "?" not in words)
    if now - float(turns[i].get("t") or 0) > within or not (said_yes(words) or echo):
        return False, "", words
    j = theirs[-2] if len(theirs) > 1 else -1
    asked = " ".join(str(e.get("text", "")) for e in turns[j + 1:i] if e.get("role") != "user").strip()
    if not asked.endswith("?"):
        return False, asked, words
    # the question and what led up to it (the last three sentences) are about this; a question that is itself about
    # something else ("I sent it. Shall I close the page?") is not
    parts = re.split(r"(?<=[.!?:])\s+", asked)
    rx = ABOUT.get(about, about)
    if not re.search(rx, " ".join(parts[-3:]), re.I) or (re.search(r"\b(?:close|open|show|hide|read|check|look)\b", parts[-1], re.I) and not re.search(rx, parts[-1], re.I)):
        return False, asked, words
    low = asked.lower()
    if any(n and str(n).lower() not in low for n in names):
        return False, asked, words
    before = float(turns[j].get("t") or 0) if j >= 0 else now - 900
    if any(before < q["at"] < float(turns[i].get("t") or 0) and not (mine and mine(q["key"])) for q in _questions(state)):
        return False, asked, words
    return True, asked, words


ORDER = re.compile(r"\b(?:send|sends|text|message|tell|write|reply|answer|whatsapp|envoie|envoyer|envoies|dis|écris|ecris|manda|mandar|envia|enviar|diz|escreve|schick|schreib|sag)\b", re.I)
ORDER_NOT = re.compile(r"\b(?:don'?t|do not|not|never|wait|stop|cancel|should i|shall i|would you|what if|draft|prepare|show me|later|tomorrow|tonight|at \d|in the morning|"
                       r"ne\b|pas|não|nao|nicht|demain|amanhã|morgen)\b", re.I)
_FILL = set("the a an to of and or for that this with from have has was were are you your she her him his they them it its i me my we our be been is on in at as so "
            "just like saying says say please tell send message".split())


def _fold(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if not unicodedata.combining(c)).casefold()


def ordered(to, text, raw_dir=None, now=None, within=240):
    """(True, their words) when they have just told Assistant, in so many words, to send this message to this person:
    the order ("send", "tell", "message" ...) and the person's name are in what they said in the last few minutes,
    most of the message's own words are theirs, and nothing in their last words takes it back or puts it off. Then
    the order is the yes ("Can you send a message to Robin saying don't forget to water the plants",
    "Send it now, send it now", "Yes, yes, send it": three times for one message. An order to
    send is meant to send.) A message Assistant worded himself, another person, a "not now", or a question whether to
    send is not an order: that is asked as before."""
    import time
    if handed_over():
        return False, ""
    now = now if now is not None else time.time()
    turns = [e for e in user_turns_since(now - within, raw_dir) if float(e.get("t") or 0) <= now + 5][-3:]
    if not turns:
        return False, ""
    last = str(turns[-1].get("text", ""))
    said = _fold(" ".join(str(e.get("text", "")) for e in turns))
    name = [w for w in re.findall(r"[a-z0-9']+", _fold(to)) if len(w) > 1][:1]
    if not name or not re.search(r"\b" + re.escape(name[0]) + r"\b", said):
        return False, last
    if not ORDER.search(said):
        return False, last
    rest = _fold(last).replace(_fold(text).strip(" .!?"), " ")           # their last words, without the message itself
    rest = re.sub(r"\bdon'?t forget\b", " ", rest)
    if "?" in rest and not ORDER.search(rest):
        return False, last
    if (NO.search(rest) or ORDER_NOT.search(rest)) and not re.search(r"(?<!not )\b(?:now|right away|maintenant|agora|jetzt)\b", rest):
        return False, last
    words = [w for w in re.findall(r"[a-z0-9']+", _fold(text)) if w not in _FILL and len(w) > 2]
    if not words:
        return False, last
    theirs = sum(1 for w in words if re.search(r"\b" + re.escape(w) + r"\b", said))
    if theirs / len(words) < 0.7:
        return False, last
    return True, last


def yes_stands_since(t0, raw_dir=None, mine=None, state=None):
    """(True, words) when they said a clear yes after t0 and nothing they said after THAT yes is a no. For a yes that
    is used a second time (an action tried again after it failed before anything was done). `mine`: as in
    answered_yes_since (a yes to something else said since does not hide a no)."""
    t0 = max(t0, handed_over(state) or 0)
    both = _turns_since(t0, raw_dir)
    turns = [e for e in both if e.get("role") == "user"]
    for i in range(len(turns) - 1, -1, -1):
        if said_yes(str(turns[i].get("text", ""))) and _meant_here(turns[i], both, t0, mine, state):
            if any(takes_back(e.get("text", "")) for e in turns[i + 1:]):
                return False, ""
            return True, str(turns[i].get("text", ""))
    return False, ""


# ---- the question that is waiting for their yes (one at a time): written by whoever asks (the safety guard when it
# blocks a command, an app CLI's Confirm when it prepares an action), read by the app, which shows it on his stage and
# does not let the spoken question be lost while they talk (app/core/engine/guard/asks.js).
def _ask_file(state=None):
    if state is None:
        import notskynet_paths as P
        state = P.STATE
    return os.path.join(state, "ask-pending.json")


def _questions_file(state=None):
    return os.path.join(os.path.dirname(_ask_file(state)), "live", "yes-questions.json")


def _questions(state=None):
    """the last questions put to them, oldest first: {"at", "source", "key"}"""
    try:
        with open(_questions_file(state), encoding="utf-8") as fh:
            return [q for q in json.load(fh) if isinstance(q["at"], (int, float)) and isinstance(q["key"], str)]
    except (OSError, ValueError, TypeError, KeyError):
        return []


def _keep(questions, state=None):
    f = _questions_file(state)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8") as fh:
        json.dump(questions[-30:], fh, ensure_ascii=False)


def _note(source, key, about, state=None):
    import time
    now = time.time()
    # (what an older one was about, a message's words say, is not kept once nothing waits for it)
    _keep([dict(q, about="") if now - q["at"] > 900 else q for q in _questions(state)] + [{"at": now, "source": source, "key": str(key)[:2000], "about": str(about)[:600]}], state)
    return now


def note_ask(source, text="", what="", minutes=15, state=None, key="", about=""):
    """key: what the asker knows its question by (the command that was held, the id of what was prepared).
    about: the action in words, for who reads what a yes was to (engine/guard/whichyes.js); else the question itself."""
    import time
    try:
        at = _note(source, key, about or text or what or "", state)       # (one time for both files: the card's press names it, PRESSED)
        f = _ask_file(state)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-8") as fh:
            json.dump({"at": at, "until": at + minutes * 60, "source": source, "text": str(text or "")[:4000], "what": str(what or "")[:80], "key": str(key)[:2000]}, fh, ensure_ascii=False)
    except OSError:
        pass


def clear_ask(state=None):
    try:
        _keep([dict(q, about="") for q in _questions(state)], state)
        os.remove(_ask_file(state))
    except OSError:
        pass
