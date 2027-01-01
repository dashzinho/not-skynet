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
# "Right", "okay" and "fine" open any sentence at all: what comes behind them has to agree as well
OPENER = re.compile(r"^\W*(?:(?:" + NAME + r"|hey|so|and|right|ok|okay|alright|all right|fine)\b[\s,.!;:-]*)*\b(?:right|ok|okay|alright|all right|fine)\b[\s,.!;:-]*(?:(?:then|so)\b[\s,.!;:-]*)?(?=\w)", re.I)
AGREES = re.compile(r"(?:(?:" + NAME + r"|yes|yeah|yep|yup|sure|go|carry on|proceed|(?:let's |just |please )?(?:do|run|send|post|buy|delete|remove|cancel|forward|publish|push|install|uninstall|accept|share|book|order|pay)|confirm(?:ed)?|correct|absolutely|"
                    r"(?:it|that|this)(?:'s| is) (?:ok|okay|fine|alright|all right|good|great|perfect|right|correct|a yes)|sounds|looks good|that works|works|all good|please|i (?:do|say|said|agree|approve|confirm|allow|authori[sz]e|already|just)|definitely|of course|exactly|"
                    r"you (?:can|may|have|got|do)|you've|feel free|permission|approved|vas-y|d'accord|claro|pode|sim|oui|s[i\u00ed]|ja|vale|envia|manda|envoie)\b"
                    r"|(?:(?:then|now|thanks|thank you|cheers|good|great|perfect|cool|ready|both|all|mate|man|sir|by me|with me|for me)\b\W*)+$)", re.I)
TELLS = re.compile(r"^\W*(?:(?:" + NAME + r"|yes|yeah|yep|yup|sure|right|ok|okay|alright|fine|exactly|of course|definitely)\b[\s,.!;:-]*)+(?:we|he|she|they|there)(?:\b|')(?!\W+(?:can|may|should) )", re.I)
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
    # ("Right, we finished eating.", "Okay, dinner's ready.", "Yeah, they left.": a word that opens any sentence, and then talk of something else)
    opened = OPENER.match(t)
    if opened and not AGREES.match(t[opened.end():]) or TELLS.match(t):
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


def stops(text, acts=()):
    """acts: what the yes was to ("keep the letters" takes it back as "keep them" does)"""
    import act
    t = PRESSED.sub("", no_need(text))
    name = "|".join(re.escape(w) for a in acts for w in act._names(act._name(a)) if len(w) > 3) or "(?!)"
    # ("them" only where that is all it says: "leave them on until ten" is about the lamps)
    return bool(_NOT_IT.search(t) or re.search(rf"\b(?:keep|leave)\s+(?:(?:the|my|all)\s+)*(?:{name})\b|(?:^|[,.;!])\s*(?:\w+\s+)?(?:keep|leave)\s+(?:it|them|that|those|these|both)(?:\s+please)?\s*(?:$|[,.;!])", t, re.I)) or (len(t.split()) <= MAX_NO_WORDS and takes_back(t))


# What an answer was, as the app writes it (memory/record/index.js; it takes the mark out of anything said, typed or posted).
PRESSED = re.compile(r"^\[(yes|but|no) (\d+(?:\.\d+)?) ([0-9a-f]{16})( own)?\]\s*")          # (own: in words of their own, and the mind took them for the yes)
HOLD = 600               # a yes is good this long
HOLD_JOB = 3600          # ...and for the steps of a whole job this long, unless they stop it


def mark(q):
    """what a question was, as a few letters the app signs with the answer: changed afterwards, it has no answer"""
    import hashlib
    return hashlib.sha256(json.dumps([q.get(k) for k in ("at", "source", "key", "acts", "text")], sort_keys=True, ensure_ascii=False).encode("utf-8", "surrogatepass")).hexdigest()[:16]


def _answers(raw_dir=None, state=None, since=None, now=None):
    """[(question, "yes" | "but" | "own" | "no", when, their words)] that still stand, newest first"""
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
        over = any(PRESSED.match(x)[1] == "no" and PRESSED.match(x)[2] == m[2] if PRESSED.match(x) else stops(x, q.get("acts") or ()) for x in later)
        out.append((q, "no" if over else "own" if m[4] else m[1], float(e.get("t") or 0), PRESSED.sub("", str(e.get("text", "")))))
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
        # entries of their calendar, answered in words of their own: the mind took them for the yes, so its step goes, for what those
        # words leave open and until they speak again
        own, part = verdict == "own", verdict in ("but", "own")
        if own and f" {q['at']:.3f} " not in str(user_turns_since(when - 1.5, raw_dir)[-1].get("text")).split("]")[0]:
            continue
        if verdict == "but" and key == q["key"]:
            continue                                           # (the very step they wanted otherwise)
        may = set(range(len(asked)))
        if part and all(str(x.get("target")).startswith("calendar:") for x in asked):
            may = _left(words, asked, q.get("text"))
        elif part and len(asked) > 1:
            may = act.chosen(re.sub(r"(\w)['\u2019]s\b", r"\1", words), asked)                       # ("not Robin's, just the choir": his name)
        if verdict == "yes" and key == q["key"] and not (key in spent and any(map(act.once, asked))):
            return dict(q, words=words, takes=[key])
        takes = []
        for a in acts:
            n = next((i for i, x in enumerate(asked) if i in may and act.covers(x, a) and (a["kind"] != "delete" or x.get("to") == a.get("to")) and (job or part or a["kind"] != "send" or a["target"].startswith("screen:")) and not (act.once(x) and (i in spent or i in takes or q["key"] in spent))), None)
            if n is None:
                break
            takes.append(n)
        else:
            if acts and (verdict == "yes" or own or len(asked) > 1 or asked[0]["kind"] == "send"):
                return dict(q, words=words, takes=takes)
    return None


def _left(words, acts, text=""):
    """Which of these entries of their calendar an answer in their own words leaves open to the mind's reading: read by the one that reads
    the app's own question (judge.js, leaves). It cannot be read: none, and they are asked."""
    import subprocess
    import notskynet_paths as P
    # (never the folder this runs in: what lies there may have been put there)
    node = next((x for d in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(d) for x in (os.path.join(d, "node.exe"), os.path.join(d, "node")) if os.path.isfile(x)), "")
    js = "const q = JSON.parse(require('fs').readFileSync(0, 'utf8')); console.log(JSON.stringify(require(q.judge).leaves(q.words, q.names, q.agenda, q.text) || []));"
    q = {"judge": os.path.join(os.path.dirname(os.path.abspath(__file__)), "judge.js"), "words": words, "names": [a["target"].split("/", 1)[-1] for a in acts], "agenda": P.data("agenda.json"), "text": text or ""}
    try:
        r = subprocess.run([node, "-e", js], input=json.dumps(q), capture_output=True, text=True, encoding="utf-8", timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return set(json.loads(r.stdout))
    except (OSError, ValueError, subprocess.SubprocessError):
        return set()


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
    """what the question asked at that time was answered: "yes", "but", "own", "no" or '' (askctl.py wait), and their words"""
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
        _keep([{"at": float(last[0].get("t") or 0), "source": "said", "key": SAID, "acts": [], "text": str(last[0].get("text", ""))[:200], "shown": ""}, *_questions(state)[-29:]], state)          # (in front, as the newest question stands last; the file holds thirty)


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
PUT_OFF = r"\b(?:(?:not|nao|nicht|pas) )?(?:later|tomorrow|tonight|at \d+|in the morning|demain|amanha|morgen)\b"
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
    # ("now" undoes what only put it off, never a refusal)
    off = re.sub(PUT_OFF, " ", rest) if re.search(r"\b(?:now|right away|maintenant|agora|jetzt)\b", rest) else rest
    if NO.search(off) or ORDER_NOT.search(off):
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
        tried_again(state)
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


def tried_again(state=None):
    """The mind tried a step again whose question still waits: the app sees the file anew (asks.js), and puts it once more when
    they have spoken of something else since."""
    try:
        os.utime(_ask_file(state))
    except OSError:
        pass


def step_key(tool, cwd, step):
    """a step as its own: the tool, the folder and the whole of it, however it was spaced"""
    import hashlib
    return hashlib.sha256("\n".join((str(tool), os.path.abspath(cwd or ".").lower(), re.sub(r"\s+", " ", str(step)).strip())).encode("utf-8", "surrogatepass")).hexdigest()


PLAIN = ("the question must say what goes, and this line hides it. Run it again as one plain command with the whole path and nothing else on the line:  "
         "rm \"C:/whole/path/name.txt\"  ")


def unclear(key, acts):
    """Why a delete is not asked about as it stands, or "": its name could not be read ("Delete files?" is a question nobody
    can answer), or there is nothing by that name (a yes was given to a folder he had guessed, and asked for again).
    Said once in ten minutes for a step: the same step again is asked as it is."""
    import time
    if not acts or any(a["kind"] != "delete" for a in acts):
        return ""
    def gone(t):
        # (only where the folder two above it is there: a path that is nowhere at all is not judged)
        t = str(t)
        up = os.path.dirname(os.path.dirname(t))
        return os.name == "nt" and re.match(r"[a-z]:/", t) and not re.search(r"[*?\[]", t) and len(up) > 3 and os.path.isdir(up) and not os.path.lexists(t)
    lost = [a["target"] for a in acts if a.get("target") and gone(a["target"])]
    why = PLAIN if not any(a.get("target") or a.get("say") for a in acts) else f"there is nothing at {lost[0]}. Look for its real name and place first. " if lost else ""
    if not why:
        return ""
    path, told = os.path.join(os.path.dirname(_ask_file(None)), "unclear-steps.json"), {}
    try:
        with open(path, encoding="utf-8") as fh:
            told = {k: float(v) for k, v in json.load(fh).items() if time.time() - float(v) < 600}
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    if key in told:
        return ""
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({**told, key: time.time()}, fh)
    except OSError:
        return ""
    return why


def _when(iso, allday):
    """a day and an hour as they are said: today at 15:00, on Wednesday at 10:00, on 12 January"""
    t = dt.datetime.fromisoformat(iso)
    n = (t.date() - dt.date.today()).days
    day = {0: "today", 1: "tomorrow"}.get(n) or (f"on {t:%A}" if 1 < n < 7 else f"on {t.day} {t:%B}" + ("" if t.year == dt.date.today().year else f" {t.year}"))
    return day if allday else f"{day} at {t:%H:%M}"


def entry(ref, by_name=False):
    """An entry of their calendar, out of what the app holds of it (features/presence/agenda.py): {"act", "said"} or None. By its id, and for
    a job also by its title when only one has it. The title is the one last put at hand under that id (by the app, or by agenda.py set), not what
    the call says of it."""
    import act
    import notskynet_paths as P
    ref, events = str(ref or "").strip(), (P.read_json(P.data("agenda.json"), None) or {})
    events = [e for e in (events.get("events") if isinstance(events, dict) else None) or [] if isinstance(e, dict) and e.get("id") and e.get("start")]
    hit, whole = [e for e in events if e["id"] == ref], False
    if not hit and ref:                                    # (the one behind all its days: what goes is every one of them)
        hit = [e for e in events if str(e["id"]).startswith(ref + "_")][:1]
        whole = bool(hit)
    if not hit and by_name:
        plain = lambda s: " ".join(re.findall(r"\w+", str(s).lower()))
        hit = [e for e in events if plain(ref) and plain(e.get("title")) == plain(ref)]
    if len(hit) != 1:
        return None
    e = hit[0]
    title = act.clean(str(e.get("title") or "").replace("/", " ")) or "an entry with no title"
    try:
        said = f"every {title}, the whole series," if whole else f"{title} {_when(e['start'], e.get('allday'))}"
    except ValueError:
        return None
    return {"act": {"kind": "delete", "target": f"calendar:{ref if whole else e['id']}/{title}"}, "said": said, "event": None if whole else e}


_TAKES_OUT = r"\b(?:delete|remove|bin|clear|take\b.{1,60}\b(?:off|out))\b"
_OFFERS = set("shall should i you want me to do can may just go ahead then so and now ok okay the your that this entry event one for with of on at from off out it in calendar diary agenda delete remove bin clear take too well as today tomorrow".split())
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()


_plain = lambda s: set(re.findall(r"[^\W_]+", re.sub(r"(\w)['\u2019]s\b", r"\1", str(s).lower())))
_VERBS = {"delete", "remove", "bin", "clear", "take", "drop", "erase", "ditch", "scrap"}
_head = lambda e: _plain(re.split(r"(?i)\bwith\b", str(e.get("title")))[0]) - _OFFERS      # (what the entry is, without who it is with)


def _only_it(e, named, days):
    """do these words of a title, and the day said with them, fit this entry and no other?"""
    import notskynet_paths as P
    its = lambda d: {DAYS[d.weekday()]} | {0: {"today"}, 1: {"tomorrow"}}.get((d - dt.date.today()).days, set())
    try:
        if not named & _head(e) or days - its(dt.datetime.fromisoformat(e["start"]).date()):
            return False
        return not any(x.get("id") != e["id"] and named <= _plain(x.get("title")) and not days - its(dt.datetime.fromisoformat(x["start"]).date())
                       for x in (P.read_json(P.data("agenda.json"), None) or {}).get("events") or [])
    except (ValueError, TypeError, KeyError, AttributeError):
        return False


def _guest(text, e):
    """One word of the title, then to where: "take Robin off the lunch", "drop Robin for the lunch". That is about a guest, unless the
    title itself is put so ("Dinner at Clara's")."""
    flat = lambda s: " ".join(re.findall(r"[^\W_]+", re.sub(r"(\w)['\u2019]s\b", r"\1", str(s).lower())))
    word = "(?:%s)" % "|".join(map(re.escape, _plain(e.get("title")) - _OFFERS or {"(?!)"}))
    m = re.search(rf"\b{word} (?:off|out of|from|for|on|in|at|to) (?:(?:the|that|this|my) )?{word}\b", flat(text))
    return bool(m) and m[0] not in flat(e.get("title"))


def _offers(asked, e):
    """Does what he said end in an offer to take out this very entry, by its name ("Shall I take the lunch off?")? Every word of it has
    to be about that and nothing else."""
    last = re.split(r"(?<=[.!?])\s+", str(asked).strip())[-1]
    title, said = _plain(e.get("title")) - _OFFERS, _plain(last)
    named, days = said & title, said & {*DAYS, "today", "tomorrow"}
    m = re.search(r"(?i)\b(?:i|me to)\s+(?:(?:just|also|then|now|go ahead and)\s+)*(?:delete|remove|bin|clear|take)\s+(.+)$", last)
    if not last.endswith("?") or not m or not re.search(_TAKES_OUT, last, re.I) or said - title - _OFFERS - days:
        return False
    return not _plain(m[1]) & {"you", "want", "i", "me"} and not _guest(last, e) and _only_it(e, named, days)


def offer_taken(gone):
    """(True, his question, their words) when he has just asked, in words of his own, whether to take out this very entry, and nothing in
    their answer refuses it, doubts it, puts it off or is about another: that is his question answered, and the mind knows how."""
    e = gone.get("event")
    if not e or _plain(e.get("title")) & _VERBS:               # ("yes, clear the attic" may be the doing of it)
        return False, "", ""
    ok, asked, words = asked_then_yes(_TAKES_OUT, also=".")
    return bool(ok and _offers(asked, e) and _left(words, [gone["act"]])), asked, words


# an order to take something out, as a part of a sentence of its own: what stands before the verb only asks nicely, or gives him the word
_ORDERS = re.compile(r"(?:(?:please|just|now|then|so|ok|okay|hey|oh|uh+|um+|well|actually|yes|yeah|and|go ahead|(?:can|could|will|would) you|i(?: want|'d like| would like) you to) )*"
                     r"(?:(?:delete|remove|erase|bin|drop|ditch|scrap|clear|get rid of) (?P<a>.+)|take (?P<b>.+) (?:off|out)(?: .*)?|take (?:off|out) (?P<c>.+))")
_ASIDE = set("please thanks thank again entirely completely altogether away straight right for good my diary him her".split())


def told_to(gone):
    """(True, '', their words) when the last thing they said, in their own voice, is the order to take out this one entry: it is the yes as
    well. By its name, or as "it" when what the two of them said just before names this entry and no other. Any word in the order that is
    not the entry, its day or the calendar, and any doubt, condition or refusal beside it, and they are asked."""
    import time
    e, now = gone.get("event"), time.time()
    turns = [x for x in _turns_since(now - 900) if float(x.get("t") or 0) <= now + 5]
    theirs = [i for i, x in enumerate(turns) if x.get("role") == "user"]
    if not e or not theirs or handed_over() or _plain(e.get("title")) & _VERBS:      # (as in offer_taken)
        return False, "", ""
    at, words = float(turns[theirs[-1]].get("t") or 0), str(turns[theirs[-1]].get("text", ""))
    if now - at > 180 or PRESSED.match(words) or any(q["key"] == SAID and q["at"] == at for q in _questions()):
        return False, "", words
    t = re.sub(NAME, " ", no_need(words).lower().replace("\u2019", "'"), flags=re.I)
    t = re.sub(r"(\b(?:can|could|will|would) you\b[^?.!]*)\?", r"\1.", t)
    found = [m for c in re.split(r"[,.;:!]+|\b(?:and|but)\b", t) if (m := _ORDERS.fullmatch(" ".join(c.split())))]
    if len(found) != 1 or "?" in t:
        return False, "", words
    what, title = _plain(found[0]["a"] or found[0]["b"] or found[0]["c"]), _plain(e.get("title")) - _OFFERS
    named, days = what & title, what & {*DAYS, "today", "tomorrow"}
    if what - title - _OFFERS - _ASIDE - days or _guest(t, e):
        return False, "", words
    if not named and what & {"it", "that", "this"}:
        import notskynet_paths as P
        before = _plain(" ".join(str(x.get("text", "")) for x in turns[theirs[-2] if len(theirs) > 1 else 0:theirs[-1]]))
        others = [x for x in (P.read_json(P.data("agenda.json"), None) or {}).get("events") or [] if x.get("id") != e["id"]]
        named = _head(e) if _head(e) <= before and not any((_head(x) - _head(e)) & before for x in others) else set()
    return bool(_only_it(e, named, days) and _left(t, [gone["act"]], entries([gone]))), "", words


def entries(l):
    """the one question for entries of their calendar"""
    import act
    return f"Delete {act._list([x['said'] for x in l])} from your calendar?".replace(",,", ",")


OTHER_FOR = 45           # s: a question is left alone this long before another step's takes its place
JOINS = 5                # s: in the turn that brought it a question is not said before six (asks.js, LAST), so what else is to be deleted still joins it


def _joined(w, key, acts, shown, text):
    """Two deletions of one turn are one question, whichever way the mind went about them: (key, acts, shown, text) of both, or None."""
    import time
    both = [*(w.get("acts") or []), *acts]
    if (w.get("source") != "guard" or w.get("helper") or time.time() - w["at"] > JOINS or len(both) > 12 or not w.get("acts") or not acts or handed_over()
            or not all(a.get("kind") == "delete" and a.get("target") and not a.get("job") for a in both) or user_turns_since(w["at"] + 1)):
        return None
    dates = [a["target"].startswith("calendar:") for a in both]
    if any(dates) and not all(dates) or text and not all(dates):
        return None
    found = [entry(a["target"][9:].split("/")[0]) for a in both] if all(dates) else []
    if None in found:
        return None
    return f"{w['key']} {key}"[:4000], both, f"{w.get('shown') or ''}\n{shown}", entries(found) if found else ""


class _Alone:
    """One of them at a time: two steps of one turn are looked at side by side, and the second question wrote over the first."""
    def __enter__(self):
        import time
        self.f, end = os.path.join(os.path.dirname(_ask_file(None)), "ask.lock"), time.time() + 3
        while True:
            try:
                os.makedirs(os.path.dirname(self.f), exist_ok=True)
                os.close(os.open(self.f, os.O_CREAT | os.O_EXCL))
                return
            except OSError:
                if time.time() > end:                          # (left behind by one that was ended: it is ours now)
                    return
                time.sleep(0.03)

    def __exit__(self, *_):
        try:
            os.remove(self.f)
        except OSError:
            pass


LOOK = ("a look-up needs no yes when it is written as one. If this only looks something up: put the words in the address itself "
        "(curl -s \"https://site/find?q=two+words\"), or read it with WebFetch, WebSearch or an ability that has it. "
        "If it must send something, run the very same step again: then they are asked. ")


def _first_time(key):
    """A helper's step that sends, not tried before. The mark only decides who hears of it first: with or without it, the step
    is not done until they say yes."""
    f = os.path.join(os.path.dirname(_ask_file(None)), "sends-tried.json")
    try:
        with open(f, encoding="utf-8") as fh:
            tried = [k for k in json.load(fh) if isinstance(k, str)]
    except (OSError, ValueError, TypeError):
        tried = []
    if key in tried:
        return False
    try:
        with open(f, "w", encoding="utf-8") as fh:
            json.dump([*tried, key][-60:], fh)
    except OSError:
        return False
    return True


def decide(key, acts, shown="", helper=False, text="", what=""):
    with _Alone():
        return _decide(key, acts, shown, helper, text, what)


def _decide(key, acts, shown, helper, text, what):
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
    why = "" if text else unclear(key, acts)          # (a question that comes with its own words is asked)
    if why:
        return "plain", f"Not done, and not asked yet: {why}Say nothing about it."
    # a search written with curl -G, or a price list asked by a body, looks like a sending: it was put to them as one, three
    # times in one errand that only read. No rule can tell the two apart safely; the helper that wrote it can.
    if helper and not text and acts and all(a.get("kind") == "out" for a in acts) and _first_time(key):
        return "plain", f"Not done, and not asked yet: {LOOK}Say nothing about it."
    w = waiting()
    bare = lambda a: {k: v for k, v in a.items() if k != "job"}
    within = w and w.get("key") != key and not helper and not w.get("helper") and acts and all(a["kind"] in ("delete", "uninstall") and a.get("target") and bare(a) in map(bare, w.get("acts") or []) for a in acts)
    more = w and not within and w.get("key") != key and not helper and _joined(w, key, acts, shown, text)
    if within:                                                 # (it is in that question already, however long ago it was put: that one is tried again)
        tried_again()
        key, acts, shown, text = w["key"], w["acts"], w.get("shown", ""), w["text"]
    elif more:
        key, acts, shown, text = more
    elif w and w.get("key") != key and time.time() - w["at"] < OTHER_FOR:
        return "wait", ("Another question is with them and has no answer yet, so this step was not done. " + (
            "Run  askctl.py wait  and then this step again." if helper else "End your turn: you are told the answer. Then run this step again. (For several steps that need a yes, put the whole job to them at once: askctl.py job.)"))
    at = note_ask("guard", text=text, what=what, key=key, acts=acts, shown=shown, helper=helper)
    said = (waiting() or {}).get("text", "")
    if not at:
        return "no", "This needs their yes, and the question could not be put to them. Do not do it."
    again = "do the step, in any wording," if acts and all(a.get("target") and not (a["kind"] == "delete" and a.get("to")) for a in acts) else "run that very same step again, letter for letter (their yes is to it alone),"
    return "ask", (f"Not done yet: it needs their yes, and the app is asking them now, in these words: \"{said}\" " + (
        "Run  askctl.py wait  : it tells you the answer. After a yes, run the same step again." if helper else
        f"Do not ask yourself, say nothing about it, and end your turn. You are told the answer; after a yes {again} and what the same job still needs."))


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
