"""Open conversation: for a few minutes after an exchange he can be spoken to without his name, also while he works.

22 Dec 2026, asked for by the owner. Measured on three weeks of requests (1,025): one in five needed the name, and of
those 153 of 220 came within five minutes of the request before, when anyone would call it the same conversation. The
short listening after a reply (6 to 20 s) does not cover it, and making that longer takes nearly every sentence in
their voice for a request and holds background work back while it listens.

    w = OpenWatcher(emit=, is_theirs=, hear=)     what the listener runs (one per process, on its own thread for the slow part)
    w.open(seconds, live, trial)                  the app says so after an exchange (ears/ear.js); neither: only for expect()
    w.feed(speech, chunk)                         every block while he is quiet; returns what was said so far (SoFar) once it is for him
    meant(text, lang)                             (True/False, why): do these words sound meant for him? Pure, no audio
    w.answer(seconds)                             he asked them something: the next words in their voice are the answer
    w.expect(seconds, words)                      he told them to say one of these: it is to him
    w.spoke, w.room                               when he last stopped speaking; "waits" (they told him to) or "busy" (a game, a film)
    w.somebody()                                  a voice that is not theirs: told to the app ("company"), for what is private
    w.missed(text)                                what was let go shortly before, when these words ask after it
    is_yes(text)                                  would these words count as a yes (engine/guard/consent.py)?

In this order, the cheap and private first: is it their enrolled voice at the usual full bar (a stricter one while it
rises and falls with the PC's own sound), and only then are the words made out, on this PC, and looked at. Whatever
fails is dropped: its words are never in an event, a clip or a log, only the reason. (One exception: "did you hear me?" with his
name within two minutes says that they were for him, and they go with it: missed().) Unsure means silent: they say the name, as before. While another app is recording (a call) nothing is listened to here at all: what they say is for whoever
they are talking to, and their name for him still wakes him.

When he has just asked them something (w.answer(seconds), until they speak or he does), what they say is the answer,
whatever its form, at the gentler bar short answers have after a reply. 22 Dec 2026, the first evening: he asked, the
owner answered three seconds after the listening had ended, twice, and got silence. The bar was 0.10 over the usual one,
and one second of the owner's own speech reaches that half the time (82% at the usual one, 91% at the answers' one);
and "yeah, it is" would have been refused for its words anyway.

A yes is taken only as that answer, and never as a permission: the app writes it as not said for that (ears/ear.js,
mind/requests.js), and while something waits for a yes it asks for his name with it. Any other yes needs his name.

The trial (settings "openTrial") does all of it in By name and answers nothing, so its numbers can be read before it
is used.

Words he has told them to say (w.expect(seconds, words): "Say next when it's boiling.") are to him wherever they stand at the
end of a short sentence, however softly said, and in By name too: there nothing else is taken, and nothing else reported. While he waits for "next"
he leads them step by step: whatever their voice says then goes to him, unless it is plainly to others or somebody else is about. A silence costs them more there
than a needless look by the mind, which can answer with nothing."""
import collections
import json
import os
import re
import threading
import time
import unicodedata

import numpy as np

import wakename

RATE, BLOCK = 16000, 1280
PAUSE = 5                # blocks without speech (0.4 s) after which what was said so far is looked at
END = 15                 # ...and after which (1.2 s) it is over
MIN_SPEECH = 6           # blocks with speech (about half a second) to be worth a look
MAX_BLOCKS = 250         # 20 s without being taken: someone is telling a story; ignored until they pause
LOOKS = 3                # how many times one utterance is looked at, as it grows
UNSURE = 25              # their voice is judged again, as more is said, until this much speech (2 s): one second says little
ANSWER_SPEECH = 4        # an answer may be this short ("Yes.", a third of a second)
REASONS = ("meant", "named", "answer", "said", "speakers", "voice", "short", "yes", "words", "long", "no voice", "call", "failed", "led")

# What was said before listener.record() takes over: the blocks, how many held speech, how many without any end them,
# the words when they are known already, and why it was taken.
SoFar = collections.namedtuple("SoFar", "chunks speech quiet text why", defaults=(None, ""))

# ---------------- the words ----------------
LEAD = (r"(?:(?:ok|okay|meanwhile|first|quickly|so|and|but|then|now|also|well|right|alright|cool|great|nice|perfect|thanks|thank you|yeah|yes|no|oh|ah|uh+|um+|er+m*|hm+|mm+|"
        r"actually|wait|hey|please|just|by the way|in the meantime|one more thing|another thing|maybe|like)\b[\s,.!;:-]*)*")
VERBS = (r"open|close|play|pause|resume|skip|show|tell|give|find|search|look|check|go|read|write|send|call|text|message|reply|answer|remind|set|"
         r"start|run|launch|restart|turn|switch|put|move|add|remove|delete|erase|save|create|make|build|fix|change|update|install|download|upload|"
         r"explain|summari[sz]e|translate|compare|list|book|buy|order|cancel|schedule|remember|forget|note|click|press|type|scroll|commit|push|pull|"
         r"continue|carry|keep|try|do|use|take|bring|get|wake|mute|unmute|dock|enable|disable|clean|test|analy[sz]e|plan|draft|don't|do not|let me know|let's|drop (?:it|that|this|the)|never mind|leave (?:it|that|this|the)|"
         r"stop (?:it|that|this|the|(?:look|search|check|watch|read|remind|tell|play|work|do|writ|count|track|talk|ask)ing)")
ASK = r"what|what's|whats|when|when's|where|where's|who|who's|why|how|how's|which|is|are|do|does|did|was|were|has|have|had|can|could|will|would|should|any"
# asking him for something, wherever it stands in the sentence
FOR_YOU = re.compile(r"\b(?:can|could|would|will) you\b|\bi(?:'d)? (?:want|need|like|would like) you to\b|\btell me\b|\bshow me\b|"
                     r"\blet me know\b|(?:,|\bthen) (?:please )?remind me\b", re.I)
# ...and about what "you" did or are: to him, but with somebody else in the room as often to them
ABOUT_YOU = re.compile(r"\b(?:did|do|are|have|should|were) you\b|\byou (?:can|could|should|need to|have to|may|forgot|said|told me|didn't|don't|added|made|did|wrote|were|have)\b|"
                       r"\bi (?:told|asked) you\b", re.I)
REQUEST = re.compile(r"^\W*" + LEAD + r"(?:(?:once|when|after|if) [^,]{3,60}, )?(?:" + VERBS + r")\b(?!['’])", re.I)
# "Guide me through ...", "Teach me a ...": whatever the verb, but for what is told ("Gave me a fright") and what is asked of hands ("Pass me the salt").
# And more that is asked of an assistant, with what it is to be done to: by itself each is as often a noun ("Record heat", "Share prices").
MORE = (r"dim|brighten|lower|raise|reduce|increase|repeat|rephrase|rewrite|shorten|simplify|describe|define|spell|pronounce|calculate|convert|estimate|measure|"
        r"say|suggest|recommend|choose|name|rank|rate|review|proofread|correct|sort|rename|organi[sz]e|tidy up|sum up|recap|print|copy|share|forward|archive|attach|"
        r"highlight|crop|rotate|swap|split|merge|undo|redo|reload|refresh|reboot|connect|disconnect|minimi[sz]e|maximi[sz]e|pin|zoom|rewind|shuffle|queue|record|"
        r"monitor|log|snooze|postpone|reschedule|decline|accept|reserve|invite|research|solve|sketch|draw|invent|prepare|debug|block|hang up|slow down|speed up|finish|double|mark|expand|verify|narrate|adjust|resize|reword|outline|extract|critique|bookmark|demonstrate|point out|lay out|fill in|mail|email")
ORDER = re.compile(r"^\W*" + LEAD + r"(?:(?!(?:for|to|with|from|by|at|about|between|like|and|or|let|told|gave|made|got|sent|brought|took|bought|left|cost|did|does|do|has|had|was|is|"
                   r"excuse|trust|believe|forgive|pardon|wish|bless|pass|hand|pour|grab|fetch|throw|lend|cut|kiss|join|help|follow|meet)\b|\w+ed\b|\w*[^s\W]s\b)[a-z]{3,} (?:me|us) (?:through|back|to|on|about|in|for|with|how|what|when|an?|the|some|two|three|my)\b|"
                   r"(?:" + MORE + r") (?:(?:in|out|up|down) )?(?:on |from |to )?(?:my|our|the|this|that|these|those|an?|it|them|all|some|what|two|three|four|five|ten|\w+(?:ty|teen|elve))\b)", re.I)
QUESTION = re.compile(r"^\W*" + LEAD + r"(?:" + ASK + r")\b[^?]*\?", re.I)
# a question that comes after a few words of telling: "So I am playing, how do I check the mods?"
INSIDE = re.compile(r"(?:,|\band|\bbut) (?:how (?:do|can|would|much|many|long)|what(?:['’]s| (?:is|are|do|does|about|happens))\b|wh(?:ere|en|o)['’]s|where (?:is|do|can)|when (?:is|do|does)|why (?:is|do|does|did)|is there|are there)\b[^?]*\?|"
                    r"^\W*(?:" + LEAD + r")(?:anything|something|what about|how about|(?:a )?(?:quick )?question)\b[^?]*\?", re.I)
# ...and after any other word in front of it ("Right-o, what did Robin want again?", "Hang on a minute, when is that?"): their voice, the talk open and
# nobody else about say the rest, so no list of what may stand there
WHEREVER = re.compile(r"(?:^|[,.;:!\u2026\u2013-]\s*)(?:(?:and|but|so|or)\s+)?(?:" + ASK + r")\b[^?]*\?", re.I)
# the same openings in the other languages he answers in: only when the conversation is in that language, so that
# someone who speaks English to him and French to the room is not taken for speaking to him. English always counts:
# after one request in French "open Spotify" was refused for its words.
OTHER = {
    "fr": re.compile(r"\b(?:peux-tu|pourrais-tu|tu peux|tu pourrais|est-ce que tu|dis-moi|montre-moi|je veux que tu)\b|^\W*(?:alors |et |ok |bon )*(?:ouvre|ferme|lance|joue|mets|montre|cherche|trouve|envoie|appelle|rappelle|quel(?:le)?s?|quand|où|qui|pourquoi|comment|combien)\b", re.I),
    "pt": re.compile(r"\b(?:podes|consegues|podias|diz-me|mostra-me|quero que)\b|^\W*(?:então |e |ok |bom )*(?:abre|fecha|toca|põe|mostra|procura|encontra|envia|manda|liga|lembra|qual|quais|quando|onde|quem|porque|como|quanto)\b", re.I),
    "es": re.compile(r"\b(?:puedes|podrías|dime|muéstrame|quiero que)\b|^\W*(?:entonces |y |ok |bueno )*(?:abre|cierra|pon|muestra|busca|encuentra|envía|manda|llama|recuérdame|qué|cuál|cuándo|dónde|quién|cómo|cuánto)\b", re.I),
    "de": re.compile(r"\b(?:kannst du|könntest du|sag mir|zeig mir|ich will,? dass du)\b|^\W*(?:also |und |ok |gut )*(?:öffne|schließ|spiel|zeig|such|finde|schick|ruf|erinnere|was|welche[rs]?|wann|wo|wer|warum|wie)\b", re.I),
}
# to someone else, whatever its form: a pet name, or one of the family who is called by it ("Mum, ...", "..., dad"), not spoken of ("call my mum"). The
# comma is often not written: in a talk with somebody else the word alone is enough (sounds_meant)
FAMILY = r"(?:baby|mum|mom|mommy|dad|daddy)\b"
TO_OTHERS = re.compile(r"\b(?:babe|honey|darling|sweetheart|my love|amor|chéri|chérie|schatz|guys)\b|(?:(?:^|[.,!?;])\W*" + LEAD + r"|\b(?:you|me)\W+)" + FAMILY + r"\W*(?:$|[,.!?;](?! and\b))", re.I)
# ...but these name nobody, at either end of what is said: for him with nobody else about
MATE = re.compile(r"^\W*(?:mate|man|bro|dude)\s*[,.!]\s*|\W+(?:mate|man|bro|dude)(?=\W*$)", re.I)
BUDDY = re.compile(r"\b(?:mate|bro|dude)\b", re.I)


# "Please open the map.", "Okay, dim the lamp.": the guard's yes begins that way too, but this names what it wants. Not what may answer a question
# of his ("Okay, send it", "Okay, delete the file"): that needs his name, as before.
def asks(text):
    m = re.match(r"\W*(?!.*\b(?:yes|yeah)\b)" + LEAD, text, re.I)
    rest = text[m.end():] if m else ""
    return bool((REQUEST.match(rest) or ORDER.match(rest)) and not is_yes(rest) and len(rest.split()) > 1 and not re.match(
        r"(?:send|forward|share|post|push|publish|commit|delete|remove|erase|install|uninstall|update|buy|order|book|cancel|call|text|message|reply|start|get|run|do|go|carry|keep|continue|accept|decline|\w+ (?:it|that|this|them|these|those|on|please|now|then))\b", rest, re.I))


def is_yes(text):
    """Would the one place that decides what a yes is (engine/guard/consent.py) take these words for one? If it cannot be
    asked, everything short is treated as one."""
    try:
        import consent
        return any(consent.said_yes(t) for t in (text, MATE.sub("", str(text or ""))))
    except Exception:
        return len(str(text or "").split()) <= 10


# A person called by name: "Robin, can you pass the salt?", "Is it done, Clara?". It is known by its place and by what comes with it: a question, an order or
# a "you". The capital letter says nothing (every first word has one: "Fantastic, ...", "Mushrooms, ..."), so the name has to be of somebody there is a page
# about; any other only while they are talking with somebody. In doubt it is no name: a needless look costs less than silence.
NO_NAME = set("monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december today tomorrow tonight "
              "yesterday done ready next again listen look question quick mate man bro dude everyone everybody honestly seriously sir hello hi excuse anyway finally wow gosh blimey jeez tsk god sorry thanks".split())


_people = {"at": None, "names": set()}


def people():
    """The first names there are pages for (people/robin-hill.md), without their accents."""
    try:
        import notskynet_paths as P
        d = os.path.join(P.KNOWLEDGE, "people")
        at = os.path.getmtime(d)
        if at != _people["at"]:
            _people.update(names={f[:-3].split("-")[0].lower() for f in os.listdir(d) if f.endswith(".md")}, at=at)
    except Exception:
        return set()
    return _people["names"]


# "Remind me to call my brother, Robin.": the name says who the brother is. ("Call your sister, Robin." is put to Robin)
WHO_IT_IS = re.compile(r"\b(?:my|his|her|our|their|the|an?|(?!(?:what|who|where|how|when|that|it|here|there)['\u2019])\w+['\u2019]s)\s+(?:[\w'\u2019-]+\s+){0,3}(?:brother|sister|sibling|twin|mother|father|mum|mom|dad|parent|son|daughter|cousin|niece|nephew|aunt|auntie|uncle|"
                       r"grand\w+|gran|nan|wife|husband|partner|girlfriend|boyfriend|fianc\u00e9e?|fiancee?|ex|in-law|friend|mate|buddy|flatmate|roommate|housemate|neighbou?r|guest|host|boss|manager|colleague|coworker|co-worker|assistant|"
                       r"client|customer|supplier|landlord|landlady|lodger|tenant|agent|doctor|dentist|nurse|vet|therapist|physio|trainer|coach|teacher|tutor|professor|student|pupil|lawyer|accountant|builder|plumber|electrician|"
                       r"gardener|cleaner|driver|hairdresser|barber|babysitter|nanny|singer|conductor|captain|leader|organiser|organizer)(?:-in-law)?$", re.I)
# ...and with somebody else about, only behind what nobody asks of a guest ("Can you give this to my mum, Robin?" is as well put to Robin)
FOR_HIM = re.compile(r"^\W*" + LEAD + r"(?:remind me|set (?:a|an|my) |add |put down |schedule |note )", re.I)


def to_other(text, company=0):
    """Is it put to a person by name? company as in meant()."""
    who = people()
    says_who = lambda s: bool(WHO_IT_IS.search(s)) and (not company or bool(FOR_HIM.match(s)))
    bare = lambda w: "".join(c for c in unicodedata.normalize("NFD", w.lower()) if not unicodedata.combining(c))
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    plain = lambda w: company < 2 and bare(w) not in who or w.lower() in NO_NAME or w.lower() in LISTENING or bool(re.fullmatch(LEAD + r"|(?:" + ASK + "|" + VERBS + r")|.*(?:ed|ing|ly)", w, re.I)) or wakename.addressed(w)[0]
    asks = lambda s: re.match(r"\W*(?:" + ASK + "|" + VERBS + r"|next|pass|come|help|wait|hold|you|your|you're|don't|[a-z]+ (?:that|this|it|the|some|me|my))\b", s, re.I) or re.search(r"\byou\b", s, re.I)
    for s in re.split(r"(?<=[.!?])\s+", t):
        m = re.match(r"\W*(?:(?:[Hh]ey|[Hh]i|[Oo]h|[Oo]k|[Oo]kay|[Ss]o|[Aa]nd|[Ss]orry|[Nn]o|[Yy]es|[Yy]eah|[Ww]ell|[Tt]hanks|[Uu]m+|[Uu]h+|[Hh]m+)[\s,]+)*([^\W\d_a-z][^\W\d_]+)\s*,\s*(.+)", s)
        if m and not plain(m.group(1)) and asks(m.group(2)) and not re.search(r"\bI\b|^how (?:much|many|long)", m.group(2)):
            return True
        m = re.match(r"(.*?([\w'\u2019-]+))\s*,\s*([^\W\d_a-z][^\W\d_]+)\W*$", s)
        if m and not plain(m.group(3)) and not says_who(m.group(1)) and m.group(1).count(",") < 2 and not (m.group(2)[:1].isupper() and " " in m.group(1)) and (asks(re.sub(r"^\W*" + LEAD, "", m.group(1), flags=re.I)) or "?" in s or re.search(r"\b(?:please|next)\b", m.group(1), re.I)):
            return True
    return False


def says_something(text):
    """More than "um" (an "mm" is often written "Amen."), and not said to someone else by name."""
    return bool(re.search(r"[^\W_]", text)) and not re.fullmatch(r"\W*(?:(?:uh+|um+|er+|hm+|mm+h*|hum|amen|ah+|oh)\W*)+", text, re.I) and not TO_OTHERS.search(text)


# "Wait." and then "okay, carry on": to him, though it is a yes too. Only after he was told to wait (expected()), while no question of his is open.
GO_ON = re.compile(r"\W*(?:(?:ok|okay|yeah|yes|right|alright|so|and|sorry|now|thanks|thank you)\W+)*(?:(?:you can |just )?(?:carry on|keep going|go on|go ahead|continue)|where were (?:we|you)|(?:what were )?you (?:were )?saying)"
                   r"(?:\W+(?:please|then|now|with (?:it|that)))*\W*", re.I)

# "Oh, and Robin is vegetarian.": put to what they have just asked, in the first seconds after it
ADDS = re.compile(r"\W*(?:oh\W+)?(?:and|also|plus|make (?:it|that)|only|except)\b(?!\W+(?:then|he|she|they|you|we)\b)", re.I)
ADD_SECS = 20
# So long after he last spoke it is who speaks and who is there that says whether words are for him, not their form ("The green kite is better, it
# never tears in the wind."): in their voice beyond a doubt, with nobody else about, his mind reads them, and writes nothing when they were not. It
# counts from his voice and not from theirs, and once for each time he speaks: whoever talks to themselves, a dog or a caller costs him one look and
# no more, for a line he leaves without a word opens nothing. Never a permission ("led")
TALK_SECS, PLAINLY = 30, 0.6
# "I meant Thursday.", "Benfica, I mean, not Sporting.": the same, said after it
MEANT = re.compile(r"(?<!what )\bi (?:meant\b|mean\W*(?:not\b|$))", re.I)
# "Actually, erm, no, not three, make that four.": what is said on the way to what they want is taken out before the forms below are tried
ON_THE_WAY = re.compile(r"\b(?:u+r*m+|e+r+m*|uh+|thingy|sorry|i mean|hang on)\b[\s,.]*|(?:^|(?<=[,.] ))not [^,.!?;]{1,30}[,.;]\s*", re.I)


# "Hang on, phone's ringing.", "Someone's at the door, one sec.": a wait that stands at the beginning or the end, with whatever comes with it (as
# mind/requests.js, waitsToo, reads it). His work and his news have to hear of it, or he reads them into the call
WAIT = re.compile(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "waits.json"), encoding="utf-8"))["only"], re.I)


def waits(text):
    c = re.split(r"(?<=[,.;!])\s+", text)
    return "?" not in text and len(c) <= 5 and not GO_ON.fullmatch(c[-1]) and any(WAIT.search(" ".join(c[:i + 1])) or WAIT.search(" ".join(c[i:])) for i in range(len(c)))


# ...and that it is over, told only while he waits. On the phone they talk in every form there is, in their own voice, so "whatever they say" would
# take him into the call; this is the one thing that is not said to the caller. Anything else needs his name, or the form of a request, as ever
BACK = re.compile(r"(?:^|[,.!;]\s*)(?:(?:ok|okay|right|alright|so|and|sorry|well|yeah|yes|now|there|uh+|um+)[\s,.!]+)*(?:(?:i['\u2019]?m|i am|we['\u2019]?re) (?:back|all yours|free again)|where was i|(?P<call>(?:(?:i['\u2019]?m|i am) )?off the (?:phone|call)|"
                  r"(?:i(?:['\u2019]ve)? )?(?:just )?hung up|(?:the )?(?:call|phone call)(?:['\u2019]s| is) (?:over|done|finished)))(?:\W+(?:again|now|then|from the \w+|thanks|sorry))*\W*(?=$|[,.!;?])", re.I)


ANYWHERE, SHORTLY = r"(?:.*[^\w'’])?", r"\W*(?:(?:ok|okay|yes|yeah|right|so|and|alright|done)\W+)*(?:(?:i['’]?m|it['’]?s|that['’]?s|they['’]?re|we['’]?re|(?:i am|it is|they are|we are))\s+)?(?:(?:all|just|now)\s+)?"


def expected(text, words, company=0):
    """Is it a word he told them to say ("Say next when it's boiling.": "Next.", "Done. Next step.", "It's boiling.")? "Next" may end a
    sentence; any other word is one of ordinary talk too ("Robin is back"), and counts only alone or with what one says around it.
    Either is it too as a sentence of its own, whatever comes with it ("Next. Oh, and how hot?")."""
    t = MATE.sub("", str(text or "")).strip()
    says = lambda s, w, before: re.fullmatch(before + rf"{re.escape(w)}(?:\W+(?:one|step|bit|please|then|now|thanks|thank you|cheers|u+m+|u+h+))*{'' if w == 'next' else '(?!.*[?])'}\W*", s, re.I | re.S)
    if TO_OTHERS.search(t) or to_other(t, company):       # (a word he waits for is his, unless somebody else is named)
        return False
    if len(t.split()) <= 12 and any(GO_ON.fullmatch(t) if w == "carry on" else says(t, w, ANYWHERE if w == "next" else SHORTLY) for w in words):
        return True
    parts = re.split(r"(?<=[.!?])\s+", t)
    return len(parts) > 1 and any(w != "carry on" and says(s, w, SHORTLY) for s in parts for w in words) and not any(map(is_yes, parts))


# "No, the green one.", two seconds after they asked, while he is on it: to him, whatever the words. (No list will do: it is read as "Know the green
# one.", or without its first word.) Not a yes, not "oh nice", not somebody else by name.
JUST_SECS = 8
LISTENING = {"oh", "ah", "nice", "wow", "cool", "great", "right", "yeah", "yes", "yep", "okay", "ok", "sure", "fine", "good", "really", "lovely", "perfect", "thanks", "thank", "you",
             "mhm", "hmm", "mm", "uh", "huh", "um", "well", "so", "that", "thats", "is", "it", "i", "see", "got", "funny", "very",
             "amen", "mmh", "hum", "aha", "ooh", "uhhuh", "mmhm", "mmhmm", "mh", "hm", "ha", "haha", "yup", "write", "awesome", "amazing", "brilliant", "excellent", "interesting", "wonderful"}


def to_him(text, least=2, company=0):
    """What is said to him right after he was asked something. least 1: also "Tomorrow." or "Beans." (their voice is judged first; only in the first seconds, not for as long as he works)."""
    text = MATE.sub("", str(text or ""))
    ws = [w.replace("'", "").replace("’", "") for w in re.findall(r"[^\W_]+(?:['’][^\W_]+)*", str(text or "").lower())]
    return len(ws) >= least and any(w not in LISTENING and len(w) > 2 or w.isdigit() for w in ws) and says_something(text) and not to_other(text, company) and not is_yes(text)


def ends_with_name(text):
    """A request with his name at its end, and nothing after it: "Any other mail, Nova?". Not the name alone, nor one spoken of ("I told Nova")."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    m = re.match(r"(.*[^\W_].*?)(?:[,.;:!?]\s*|\s+)(?:(?:hey|ok|okay)\s+)?" + wakename.pattern(wakename.current(), wakename.heard_here()) + r"\W*$", t, re.I)
    if not m or to_other(m.group(1)):
        return False
    last = re.split(r"(?<=[.!?])\s+", m.group(1).strip())[-1].rstrip(" ,.;:!?")
    return is_yes(last) and last.lower() not in ("ok", "okay", "right", "alright") or any(sounds_meant(x, "en", False, 0)[0] for x in (last, last + "?"))


# "So, Nova, has anything come in?", "Right Nova what time is it?": his name behind the words one begins with, which wakename.addressed() does not know
# (it also counts for a yes) and called() takes only between two commas, that the recogniser seldom writes
OPENS = LEAD.replace("|like)", ")")


def opens_with_name(text):
    name = wakename.current()
    who = r"\W*" + OPENS + wakename.pattern(name, wakename.heard_here()) + r"(?:\s*[,:;!]|\s+(?:" + VERBS + r")\b|\s+(?:" + ASK + r")\b[^?]*\?)"
    return not wakename.DAY.fullmatch(name) and any(re.match(who, s, re.I) for s in re.split(r"(?<=[.!?])\s+", text))


def meant(text, lang="en", answer=False, words=(), adding=False, company=0, waiting=False):
    """(is it for him, why). Only the reason ever leaves this PC's memory, never the words. company: 1, somebody else was heard just now;
    2, and they have said something that was not for him since. waiting: he was told to wait."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    t = t if company else MATE.sub("", t)
    if wakename.addressed(t)[0]:
        return True, "named"
    if expected(t, words, company):
        return True, "said"
    if answer and says_something(t):
        return True, "answer"
    if waiting and any(m["call"] or not company for m in BACK.finditer(t)) and says_something(t):      # ("I'm back" is said to a caller too)
        return True, "meant"
    ok, why = sounds_meant(t, lang, adding, company)
    # (he leads them step by step, and they are alone with him: the mind judges. Never a permission: listener.py marks it)
    return (True, "led") if not ok and not company and "next" in words and to_him(t, 1) else (ok, why)


def sounds_meant(t, lang, adding, company):
    n = len(re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", t))
    if n < 2:
        return False, "short"
    if wakename.called(t) or opens_with_name(t):
        return True, "named"                  # (also a yes: with his name it is for him, and no permission, listener.py)
    if is_yes(t) and not asks(t):
        return False, "yes"
    if TO_OTHERS.search(t) or to_other(t, company) or company and BUDDY.search(t) or company > 1 and re.search(r"(?<!\bmy )\b" + FAMILY, t, re.I):
        return False, "words"
    if not company and waits(t):
        return True, "meant"
    if adding and n >= 3 and (ADDS.match(t) or MEANT.search(t)):
        return True, "meant"
    short = ON_THE_WAY.sub("", t).strip()     # (as it was said first, then without what was said on the way: "..., not the big one. Fix that." has its forms already)
    if is_yes(short) and not asks(short):     # ("Sorry, do it.": a yes all the same)
        short = ""
    parts = [p for u in dict.fromkeys((t, short)) for p in re.split(r"(?<=[.!?])\s+", u) if p and (not is_yes(p) or asks(p))]      # (nor by a yes that comes behind something else)
    for p in parts:
        k = len(p.split())
        you = ABOUT_YOU.search(p)
        friend = you and company > 1 and not adding and not ASKS_AFTER.search(p)      # (right after his own words, or "did you hear me?": to him all the same)
        if (k >= 2 and REQUEST.match(p)) or (k >= 3 and (ORDER.match(p) or FOR_YOU.search(p) or not friend and (you or QUESTION.match(p) or INSIDE.search(p) or not company and WHEREVER.search(p)))):
            return True, "meant"
        if lang in OTHER and OTHER[lang].search(p):
            return True, "meant"
    return False, "words"


# "Did you hear me?": what he let go just before was for him after all. Only what asks whether he heard THEM: "Have you heard from Clara?" is another matter
ASKS_AFTER = re.compile(r"\byou (?:not |even |just |still |ever )*(?:hear|heard) (?:me|what i|(?:any of )?that(?=\W*(?:$|[.?!,])))\b|\bare(?:n't)? you (?:not |even |still )*(?:listening|deaf|there(?=\W*(?:$|[.?!,]))|ignoring me)\b|"
                        r"\bi (?:just |already )?said (?:that|it|so)(?=\W*(?:$|[.?!,]))|\banswer me\b|"
                        r"\bm['’]as[- ]tu entendue?\b|\btu m['’](?:as entendue?|entends|écoutes)\b|\b(?:ouviste-me|estás a ouvir(?:-me)?|ouves-me)\b|\bme (?:oíste|oyes|has oído|escuchas(?:te)?)\b|\b(?:hast du mich gehört|hörst du (?:mich|mir zu))\b", re.I)
LEFT_SECS = 120          # what was let go is kept in memory this long, for that question alone
STRANGER = 0.25          # a voice under this is somebody else's (theirs is not, however short; strangers reach 0.18)


# ---------------- the audio ----------------
class OpenWatcher:
    """Collects what is said while the conversation is open and looks at it at each pause, on a thread of its own: the
    loop that reads the microphone goes on, so the name still wakes him in the middle of anything said here.
    is_theirs(samples, answer) -> ("" when it is their voice, else the reason; the score; whether it rose and fell with
    the PC's own sound); hear(samples) -> the words; mic_user() -> another app on the microphone, or ""."""

    def __init__(self, emit, is_theirs, hear, mic_user=lambda: "", clock=time.monotonic):
        self.emit, self.is_theirs, self.hear, self.mic_user, self.clock = emit, is_theirs, hear, mic_user, clock
        self.trial, self.until, self.live, self.lang, self.answer_until, self.words, self.exchange = False, 0.0, False, "en", 0.0, {}, 0.0
        self.token, self.job, self.asked, self.works = 0, None, float("-inf"), float("-inf")
        self.cut = False         # was the last thing they said to him a "stop", or a "wait" and no more? (listener.py, asked_now)
        self.spoke, self.room, self.told = float("-inf"), "", float("-inf")
        self.perhaps = False     # the last thing taken may not have been for him (TALK_SECS): what follows it is no more for him than before
        self.others, self.left = float("-inf"), []       # when somebody else was heard last; what they said that was let go: (when, words)
        self.reset()

    def reset(self):
        """Whatever was being collected or looked at is let go (he speaks, a request began, the name was said)."""
        self.token += 1
        self.pre, self.buf = [], []
        self.speech = self.quiet = self.looks = self.looked = 0
        self.ignore = self.near = self.still = False
        self.why, self.score, self.pc, self.heard = "", None, False, ""

    def follow(self, blocks):
        """What they had begun over his last words (BargeWatcher.over_his_end): they go on, and only the end of it was heard."""
        if blocks and self.live and self.on() and not self.mic_user():
            self.buf, self.speech, self.near = list(blocks), max(1, len(blocks) - 2), self.just()

    def begun(self):
        """What they have begun to say, or have just said and nobody looked at yet, as he starts to talk: all of it.
        Just after they asked him something, from its first sound: begun a tenth of a second before him, it was too little to be
        handed over, and what was left of it over his voice too short to be looked at ("What did I miss?" was lost)."""
        return list(self.buf) if self.live and self.on() and not self.ignore and self.speech >= (1 if self.just() else ANSWER_SPEECH) and not self.mic_user() else []

    def answer(self, seconds):
        self.answer_until = self.clock() + seconds if seconds > 0 else 0.0

    def expect(self, seconds, words):
        """He told them what to say, or was told to wait: these words are to him, whatever else is said between."""
        self.words.update({w: self.clock() + seconds for w in words if w})

    def expecting(self):
        return [w for w, until in self.words.items() if self.clock() < until]

    def answering(self):
        return self.on() and self.clock() < self.answer_until

    def adding(self):
        """They asked him something, or he spoke to them, a moment ago."""
        return self.live and self.clock() - self.exchange < ADD_SECS

    def just(self):
        """They asked him something so short a moment ago, or he is still at work on it, that whatever they say now belongs to it. (Told to wait: only behind a bare one, cut.)"""
        return self.live and not self.perhaps and (self.cut or self.room != "waits") and (self.clock() - self.asked < JUST_SECS or self.clock() < self.works)

    def one(self):
        """The first seconds after they asked: "The fifth." is about that, however short."""
        return self.live and not self.perhaps and (self.cut or self.room != "waits") and self.clock() - self.asked < JUST_SECS + 2

    def missed(self, text):
        """What was let go in the last two minutes, when they now ask whether he heard it; else "". It is over with any words taken."""
        left, self.left = [x for t, x in self.left if self.clock() - t < LEFT_SECS], []
        return " ".join(left)[-300:] if ASKS_AFTER.search(str(text or "")) else ""

    def company(self):
        """0, or somebody else was heard in the last two minutes: 1; 2 when they have said something since then that was let go (a television
        alone is nobody they talk to)."""
        now = self.clock()
        return 0 if now - self.others >= LEFT_SECS else 2 if any(now - t < LEFT_SECS for t, _ in self.left) else 1

    def somebody(self):
        """Somebody else was heard. What is private is then not said aloud, and the app cannot hear it itself; every ten seconds is enough for it.
        What the PC plays never comes here (pcaudio.py), nor his own voice, which plays there too. A television in the room cannot be told
        from a person: it counts as one. While he was told to wait it is the caller, and nobody in the room: the app does not hear of it."""
        self.others = self.clock()
        if self.room != "waits" and self.others - self.told >= 10:
            self.told = self.others
            self.emit("company")

    def talking(self):
        """He spoke a moment ago, and they are alone with him: TALK_SECS. Not when he was told to wait (they are on the phone), nor over a game."""
        return self.live and not self.room and not self.company() and self.clock() - self.spoke < TALK_SECS

    def exchanged(self):
        """An exchange ends now: he has stopped speaking, or they were heard."""
        self.exchange = self.clock()

    def open(self, seconds, live, trial=False):
        """live: what is for him is taken. trial: it is counted only. Neither (By name): only what he told them to say."""
        was = self.on()
        self.until, self.live, self.trial = (self.clock() + seconds if seconds > 0 else 0.0), bool(live), bool(trial)
        self.exchanged()
        if seconds <= 0:
            self.answer_until, self.words, self.left = 0.0, {}, []
        if not was or seconds <= 0:
            self.reset()

    def on(self):
        return self.clock() < self.until

    def _look(self, samples, box):
        try:
            why = "call" if self.mic_user() else ""
            if not why:
                why, box["score"], box["pc"] = self.is_theirs(samples, box["answer"] or box["one"] and "one" or box["just"] and "just")
                only = why == "voice" and box["brief"] and self.expecting()       # (a word this short scores low: only what he told them to say)
                if only:
                    why, box["score"], box["pc"] = self.is_theirs(samples, "one")
            if why:
                box["ok"], box["why"] = False, why
                if why == "voice" and not box["brief"] and box["score"] is not None and box["score"] < STRANGER:
                    self.somebody()
            else:
                box["text"] = self.hear(samples)
                box["ok"], box["why"] = meant(box["text"], self.lang, box["answer"] and not box["pc"], () if box["pc"] else self.expecting(), self.adding() and not box["pc"], self.company(), self.room == "waits")
                if only and box["why"] != "said":
                    box["ok"], box["why"] = False, "voice"
                if box["ok"] and box["why"] != "said" and not self.live and self.expecting():
                    box["ok"], box["why"] = False, "words"       # (By name: nothing but his word is taken, and it may come right behind this)
                if box["just"] and not box["ok"] and not only and not box["pc"] and not (self.cut and self.company()) and to_him(box["text"], 1 if box["one"] else 2, self.company()):
                    box["ok"], box["why"] = True, "meant"
                if box["still"] and not box["ok"] and box["why"] == "words" and not box["pc"] and (box["score"] or 0) >= PLAINLY and not self.company() and to_him(box["text"], 3):
                    box["ok"], box["why"] = True, "led"
        except Exception:
            box["ok"], box["why"] = False, "failed"
        box["done"] = True

    def _report(self, ok, why):
        if not (self.live or self.trial or why == "said"):
            return                       # (By name, with only a word of his awaited: what is not that word is nobody's figure)
        self.emit("open", meant=bool(ok), why=why if why in REASONS else "failed", live=self.live, seconds=round(self.speech * BLOCK / RATE, 1),
                  after=round(self.clock() - self.exchange), pc=self.pc, **({} if self.score is None else {"voice": round(float(self.score), 2)}))

    def feed(self, speech, chunk):
        """The blocks said so far, once they are for him and the conversation is open for real; else None."""
        if not self.on():
            if self.buf or self.pre:
                self.reset()
            return None
        if not self.buf:
            self.pre.append(chunk)
            self.pre = self.pre[-6:]
            if not speech:
                return None
            self.buf, self.speech, self.quiet, self.near, self.still = list(self.pre), 1, 0, self.just(), self.talking()
            return None
        self.quiet = 0 if speech else self.quiet + 1
        self.speech += 1 if speech else 0
        if self.ignore:
            if self.quiet >= END:
                self.reset()
            return None
        self.buf.append(chunk)
        job = self.job
        if job and job["done"]:
            self.job = None
            if job["token"] == self.token:
                self.score, self.pc = job["score"], job["pc"]
                if job["ok"]:
                    self._report(True, job["why"])
                    if self.live or job["why"] == "said":
                        out = SoFar(self.buf, self.speech, self.quiet, job["text"] if self.looked == self.speech else None, job["why"])
                        self.reset()
                        return out
                    self.ignore = True              # (the trial: counted once, answered never)
                    return None
                self.why, self.heard = job["why"], job["text"] or "" if job["why"] in ("words", "short") else ""
                if self.why in ("speakers", "voice", "no voice", "failed") and self.speech >= UNSURE:
                    self._report(False, self.why)   # not theirs: the rest of it is not looked at either
                    self.ignore = True
                    return None
        least = ANSWER_SPEECH if self.answering() or self.near or self.expecting() else MIN_SPEECH      # ("And cheese." over the end of his first line)
        if len(self.buf) > MAX_BLOCKS:
            self._report(False, "long")
            self.ignore = True
            return None
        if (self.quiet >= PAUSE and self.speech >= least and self.job is None and self.looks < LOOKS and self.looked != self.speech):
            self.looks, self.looked = self.looks + 1, self.speech
            self.job = {"done": False, "ok": False, "why": "", "score": None, "pc": False, "brief": self.speech < 13, "text": None, "answer": self.answering(),
                        "just": self.near, "still": self.still, "one": self.near and self.clock() - self.asked < JUST_SECS, "token": self.token}
            threading.Thread(target=self._look, args=(np.concatenate(self.buf), self.job), daemon=True).start()
        elif self.quiet >= END and self.job is None:
            if self.speech >= least:
                self._report(False, self.why or "words")
                if self.heard and self.live:
                    self.left = [*self.left[-2:], (self.clock(), self.heard)]
            self.reset()
        return None
