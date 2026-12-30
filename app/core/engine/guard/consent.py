"""His yes: the one place that decides whether what the person said is a clear yes, and finds what they said after a
question. Used by the safety guard (risky commands) and by appkit Confirm (an app CLI acting for them), so both agree
on what a yes is.

    import consent
    consent.said_yes("yes, send it")            # True
    consent.said_yes("yes but change the end")  # False: a no or a change in it is never a yes
    consent.note_ask("guard", acts=[...], key=k)  # a question: the app says it, hears the answer and signs what it was
    consent.given(k, acts)                        # the question whose yes covers this step, or None (engine/guard/act.py)
    consent.answered_yes_since(t0, mine=...)      # (True, "yes please") if that question got a yes

One question, one judge (engine/guard/judge.js, asked by engine/guard/asks.js): the answer stands in the record as
"[yes AT H] their words", signed; AT is when the question was asked and H what it was, so a yes says itself what it is
to. It covers those acts to their end: another wording, a second try, the later steps of the same job.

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
         "reply": r"\b(?:reply|replies|replying|answer|respond|accept|decline)\w*",
         "delete": r"\b(?:delete|deleting|trash|remove|bin|erase)\w*",
         "uninstall": r"\b(?:uninstall|remove|removing)\w*", "install": r"\b(?:install|update|upgrade)\w*", "publish": r"\b(?:push|publish)\w*",
         "later": r"\b(?:send|sending|forward|reply|answer|e-?mail|mail|message|schedul|tim(?:e|ed|ing)\b)\w*"}
# "Schedule it." is the yes to "Shall I schedule it?", and to nothing else (it is no yes to "Shall I send it now?")
SCHEDULE_IT = r"(?:(?:yes|yeah|yep|ok|okay|sure|please)[,.!]?\s+)*(?:please\s+)?(?:schedule|time|set|plan|programa|agenda|programme|planifie)\s+(?:it|that|this|the (?:e-?mail|mail|message))(?:\s+(?:please|then|up))?\W*$"


# 30 Dec 2026: "Yes, do all three, you don't have to ask me again" was a no, for its "don't". Saying that
# nothing need be asked refuses nothing; by itself it answers nothing either (what else was said decides).
NO_NEED = re.compile(r"\b(?:(?:you|we|there(?:'s| is))\s+)?(?:(?:really|literally|honestly|just|like)\s+)*(?:"
                     r"(?:don['\u2019]?t|do not)\s+(?:(?:even|really|always)\s+)*(?:need(?:\s+to\s+(?:ask|wait for|have|get))?|have\s+to\s+(?:ask|wait for|get))"
                     r"|no\s+need\s+(?:to\s+(?:ask|wait for|get)|for)|(?:don['\u2019]?t|do not|never|stop)\s+ask(?:ing)?(?=\s+(?:me|for|again|every|about)\b|\W*$))"
                     r"(?:\s+(?:me|again|every time|each time|any ?more|first))*"
                     r"(?:\s+(?:for|about)(?=\s+(?:my|a|the|any)\s+(?:yes|permission|approval|ok|okay|confirmation|go[- ]ahead)\b))?"
                     r"(?:\s+(?:my|a|the|any)\s+(?:yes|permission|approval|ok|okay|confirmation|go[- ]ahead)\b)?", re.I)


def no_need(text):
    """Their words without "you don't need my yes", "no need to ask" and the like; whole when it says something else
    that is not needed ("you don't need to send it", "I don't need it")."""
    def cut(m):
        s = m.group(0)
        return " " if re.search(r"\bask|\b(?:yes|permission|approval|ok|okay|confirmation|go[- ]ahead)$", s, re.I) else s
    return NO_NEED.sub(cut, str(text or ""))


def said_yes(text):
    """A clear yes and nothing that takes it back: no "no" or "not" in it, no condition ("if", "but", "first"), no
    putting it off, no question, and short. Bracketed notes in front are ignored."""
    t = re.sub(r"^(?:\[[^\]]*\]\s*)+", "", str(text or "")).strip()
    t = re.sub(r"^\W+", "", re.sub(r"\s+", " ", no_need(t)))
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
    t = no_need(text)
    return bool(NO.search(t)) or (len(t.split()) <= MAX_NO_WORDS and bool(NOT_THIS.match(t)))


# After a yes: is this a no to it? A few words that refuse, or the act itself refused in any sentence. The talk of a long
# job is full of "no" and "wait" that are about something else.
_NOT_IT = re.compile(r"\b(?:don['\u2019]?t|do not|never|stop|cancel)\W+(?:\w+\W+)?(?:it|that|this|them|delet\w*|remov\w*|send\w*|(?:un)?install\w*|pay\w*|buy\w*|order\w*|push\w*|publish\w*|sell\w*)\b", re.I)


def stops(text):
    t = PRESSED.sub("", no_need(text))
    return bool(_NOT_IT.search(t)) or (len(t.split()) <= MAX_NO_WORDS and takes_back(t))


# What an answer was, as the app writes it (memory/record/index.js; it takes the mark out of anything said, typed or posted).
PRESSED = re.compile(r"^\[(yes|but|no) (\d+(?:\.\d+)?) ([0-9a-f]{16})\]\s*")
HOLD = 600               # a yes is good this long
HOLD_JOB = 3600          # ...and for the steps of a whole job this long, unless they stop it


def mark(q):
    """what a question was, as a few letters the app signs with the answer: changed afterwards, it has no answer"""
    import hashlib
    return hashlib.sha256(json.dumps([q.get(k) for k in ("at", "source", "key", "acts", "text")], sort_keys=True, ensure_ascii=False).encode("utf-8", "surrogatepass")).hexdigest()[:16]


def _answers(raw_dir=None, state=None, since=None, now=None):
    """[(question, "yes" | "but" | "no", when, their words)] that still stand, newest first"""
    import time
    now = now if now is not None else time.time()
    turns = user_turns_since(since if since is not None else now - HOLD_JOB - 900, raw_dir)
    from_ = handed_over(state)
    asked = {(f"{q['at']:.3f}", mark(q)): q for q in _questions(state) if q["at"] >= from_}      # (what another AI asked for goes on its own question only)
    out = []
    for i, e in enumerate(turns):
        m = PRESSED.match(str(e.get("text", "")))
        q = m and asked.get((f"{float(m[2]):.3f}", m[3]))
        if not q:
            continue
        # (a later answer to another question is no word about this one)
        later = [str(x.get("text", "")) for x in turns[i + 1:]]
        over = any(PRESSED.match(x)[1] == "no" and PRESSED.match(x)[2] == m[2] if PRESSED.match(x) else stops(x) for x in later)
        out.append((q, "no" if over else m[1], float(e.get("t") or 0), PRESSED.sub("", str(e.get("text", "")))))
    return out[::-1]


def given(key, acts, now=None, raw_dir=None, state=None):
    """The question whose yes covers this step, or None. Either it is the very step that was asked about, or everything it
    does is within what was asked (act.covers). What goes only once on one yes (act.once) is
    looked up in what was spent. A message is that very message, unless it was part of a job. "Yes, but not the letters": the
    others (act.chosen), and a message only in other words than the ones they had something against."""
    import time
    import act
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        return None
    now = now if now is not None else time.time()
    for q, verdict, when, words in _answers(raw_dir, state, now=now):
        asked, spent = q.get("acts") or [], q.get("used") or []
        job = any(a.get("job") for a in asked)
        if verdict == "no" or now - when > (HOLD_JOB if job else HOLD):
            continue
        if verdict == "but" and key == q["key"]:
            continue                                           # (the very step they wanted otherwise)
        may = act.chosen(words, asked) if verdict == "but" and len(asked) > 1 else set(range(len(asked)))
        if verdict == "yes" and key == q["key"] and not (key in spent and any(map(act.once, asked))):
            return dict(q, words=words, takes=[key])
        takes = []
        for a in acts:
            n = next((i for i, x in enumerate(asked) if i in may and act.covers(x, a) and (job or verdict == "but" or a["kind"] != "send" or a["target"].startswith("screen:")) and not (act.once(x) and (i in spent or i in takes or q["key"] in spent))), None)
            if n is None:
                break
            takes.append(n)
        else:
            if acts and (verdict == "yes" or len(asked) > 1 or asked[0]["kind"] == "send"):
                return dict(q, words=words, takes=takes)
    return None


def spend(q, step="", now=None, state=None):
    """This step is being done on it. go, step, takes: for the tool that presses on the screen (screenrisk.grant)."""
    import time
    now = now if now is not None else time.time()
    _keep([dict(x, used=[*(x.get("used") or []), *q.get("takes", [])][-40:], go=now, step=str(step)[:4000], takes=q.get("takes", [])) if x["at"] == q["at"] else x for x in _questions(state)], state)


def unspend(q, state=None):
    """It could not be done at all, and nothing went out: the yes is whole again."""
    _keep([dict(x, used=[u for u in x.get("used") or [] if u not in q.get("takes", [])], go=0) if x["at"] == q["at"] else x for x in _questions(state)], state)


def refused(key, acts, now=None, state=None):
    """Did they just say no to this very thing? Until they speak again: what they ask for next is theirs to ask, and a message
    in other words is another message."""
    import time
    now = now if now is not None else time.time()
    same = lambda q: q["key"] == key or (acts and q.get("acts") == acts and all(a.get("target") and a["kind"] != "send" for a in acts))
    when = max((w for q, v, w, _ in _answers(None, state, now=now) if v == "no" and now - w < 300 and same(q)), default=0)
    if not when:
        return False
    said = [str(e.get("text", "")) for e in user_turns_since(when - 1.5)]          # (times are whole seconds: the order tells)
    no = max((i for i, x in enumerate(said) if (m := PRESSED.match(x)) and m[1] == "no"), default=-1)
    return all(PRESSED.match(x) for x in said[no + 1:])


def verdict(at, state=None):
    """what the question asked at that time was answered: "yes", "but", "no" or '' (askctl.py wait), and their words"""
    return next(((v, w) for q, v, _, w in _answers(None, state) if q["at"] == at), ("", ""))


def answered_yes_since(t0, raw_dir=None, now=None, mine=None, state=None):
    """(yes, their words): did the caller's own question (mine: by the key it was noted with), asked at t0 or later, get a
    yes that still stands? (False, "") when it was not answered."""
    import time
    now = now if now is not None else time.time()
    for q, v, when, words in _answers(raw_dir, state, now=now):
        if q["at"] >= t0 - 1 and mine and mine(q["key"]):
            return v == "yes" and now - when <= HOLD, words
    return False, ""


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


SAID = "said in the conversation"


def used_up(raw_dir=None, state=None):
    """What asked_then_yes let through has gone: the same words let nothing else through."""
    import time
    last = user_turns_since(time.time() - 900, raw_dir)[-1:]
    if last:
        _keep([{"at": float(last[0].get("t") or 0), "source": "said", "key": SAID, "acts": [], "text": str(last[0].get("text", ""))[:200], "shown": ""}, *_questions(state)], state)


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
    # (nor one about what has been: "You got a mail from Robin that they were collected. Was that you?" asks for nothing to be done)
    last = re.split(r"(?<=[.!?])\s+", asked)[-1]
    if about in ("send", "reply") and CHECKS.search(last) and CAME.search(asked) and not re.search(r"(?i)\b(?:draft|(?:to|i'?ll|i will|shall i|i can) (?:send|reply|answer))\b", asked):
        return False, asked, words
    if not OFFER.search(last) and (BEEN.match(last) or (WAS.search(last) and not re.search(rx, last, re.I))):
        return False, asked, words
    low = asked.lower()
    if any(n and str(n).lower() not in low for n in names):
        return False, asked, words
    if any(q["key"] == SAID and q["at"] == float(turns[i].get("t") or 0) and q.get("text") == words[:200] for q in _questions(state)):
        return False, asked, words                              # (one yes, one of these)
    before = float(turns[j].get("t") or 0) if j >= 0 else now - 900
    if any(q["key"] != SAID and before < q["at"] < float(turns[i].get("t") or 0) and not (mine and mine(q["key"])) for q in _questions(state)):
        return False, asked, words
    return True, asked, words


WAS = re.compile(r"(?i)\b(?:was|were|did|had|have you|has (?:he|she|it|that))\b")
BEEN = re.compile(r"(?i)\W*(?:was|were|did|had|have you|has)\b")
OFFER = re.compile(r"(?i)\b(?:shall|should|want me|do i|may i|can i|had in mind)\b")
# "Robin's mail says they were collected. Is that right?", "Did I get that right?", "Shall I tick it off?": nothing is offered to be sent
CAME = re.compile(r"(?i)\b(?:got|received|sent you|wrote|mailed|mail (?:from|says|said)|message from|says)\b")
CHECKS = re.compile(r"(?i)\b(?:is|was|does|did) (?:that|this|it|i) .{0,12}\b(?:right|correct|so|you|done|settled)\W*$|\bdo you know\b|\b(?:shall|should|can|may) (?:i|we) (?:tick|mark|take|cross|go on|move on|drop)\b")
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


def note_ask(source, text="", what="", minutes=15, state=None, key="", acts=(), shown="", helper=False, after=""):
    """Put a question to them: the app says it (engine/guard/asks.js), hears the answer and writes what it was. Returns when
    it was asked. The same one again while it waits is the same question. A run nobody attends has none.
    text: the question, word for word; without it, it is made from acts. key: what the asker knows its step by.
    shown: the step itself, for the card. helper: a helper asks, and waits for the answer itself (askctl.py wait).
    after "turn": say it once the reply has ended, which explains what it is about."""
    import time
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        return 0
    now, key = time.time(), str(key)[:4000]
    if acts and not text:
        import act
        text = act.words(acts, whole=any(a.get("job") for a in acts))
    was = waiting(state)
    old = _questions(state)
    if was and was.get("key") == key and was.get("text") == text and old and old[-1]["at"] == was["at"]:
        return was["at"]
    q = {"at": round(now, 3), "source": source, "key": key, "acts": list(acts), "text": str(text)[:1000], "shown": str(shown)[:4000]}
    # (the words of an older one, a message among them, are not kept once no yes to it can still count)
    try:
        _keep([x for x in old if now - x["at"] < HOLD_JOB + 900] + [q], state)
        d = {**q, "h": mark(q), "until": now + minutes * 60, "what": what, "helper": bool(helper), "after": after}
        with open(_ask_file(state), "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False)
    except OSError:
        return 0
    return q["at"]


def step_key(tool, cwd, step):
    """a step as its own: the tool, the folder and the whole of it, however it was spaced"""
    import hashlib
    return hashlib.sha256("\n".join((str(tool), os.path.abspath(cwd or ".").lower(), re.sub(r"\s+", " ", str(step)).strip())).encode("utf-8", "surrogatepass")).hexdigest()


OTHER_FOR = 45           # s: a question is left alone this long before another step's takes its place


def decide(key, acts, shown="", helper=False, text="", what=""):
    """For the guards, once nothing else refuses a step that needs a yes. ("go", their words) when one covers it, spent on it;
    else ("ask" | "wait" | "no", what the model is told). It is the app that asks, never the model."""
    import time
    q = given(key, acts)
    if q:
        spend(q, shown)
        w = waiting()
        if w and (w.get("key") == key or w["at"] == q["at"]):
            clear_ask()
        return "go", q["words"]
    if refused(key, acts):
        return "no", "They said no to this. Do not do it, do not look for another way to it, and do not ask again."
    w = waiting()
    if w and w.get("key") != key and time.time() - w["at"] < OTHER_FOR:
        return "wait", ("Another question is with them and has no answer yet, so this step was not done. " + (
            "Run  askctl.py wait  and then this step again." if helper else "End your turn: you are told the answer. Then run this step again. (For several steps that need a yes, put the whole job to them at once: askctl.py job.)"))
    at = note_ask("guard", text=text, what=what, key=key, acts=acts, shown=shown, helper=helper)
    said = (waiting() or {}).get("text", "")
    if not at:
        return "no", "This needs their yes, and the question could not be put to them. Do not do it."
    return "ask", (f"Not done yet: it needs their yes, and the app is asking them now, in these words: \"{said}\" " + (
        "Run  askctl.py wait  : it tells you the answer. After a yes, run the same step again." if helper else
        "Do not ask yourself, say nothing about it, and end your turn. You are told the answer; after a yes do the step, in any wording, and what the same job still needs."))


def waiting(state=None, now=None):
    """the question that waits for their answer now, or None"""
    import time
    try:
        with open(_ask_file(state), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if float(d["until"]) > (now if now is not None else time.time()) else None
    except (OSError, ValueError, TypeError, KeyError):
        return None


def clear_ask(state=None):
    try:
        os.remove(_ask_file(state))
    except OSError:
        pass
