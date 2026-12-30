"""Open conversation: for a few minutes after an exchange he can be spoken to without his name, also while he works.

22 Dec 2026, asked for by the owner. Measured on three weeks of requests (1,025): one in five needed the name, and of
those 153 of 220 came within five minutes of the request before, when anyone would call it the same conversation. The
short listening after a reply (6 to 20 s) does not cover it, and making that longer takes nearly every sentence in
their voice for a request and holds background work back while it listens.

    w = OpenWatcher(emit=, is_theirs=, hear=)     what the listener runs (one per process, on its own thread for the slow part)
    w.open(seconds, live)                         the app says so after an exchange (ears/ear.js); live False is the trial
    w.feed(speech, chunk)                         every block while he is quiet; returns what was said so far (SoFar) once it is for him
    meant(text, lang)                             (True/False, why): do these words sound meant for him? Pure, no audio
    w.answer(seconds)                             he asked them something: the next words in their voice are the answer
    is_yes(text)                                  would these words count as a yes (engine/guard/consent.py)?

In this order, the cheap and private first: is it their enrolled voice at the usual full bar (a stricter one while it
rises and falls with the PC's own sound), and only then are the words made out, on this PC, and looked at. Whatever
fails is dropped: its words are never in an event, a clip or a log, only the reason. Unsure means silent: they say the
name, as before. While another app is recording (a call) nothing is listened to here at all: what they say is for whoever
they are talking to, and their name for him still wakes him.

When he has just asked them something (w.answer(seconds), until they speak or he does), what they say is the answer,
whatever its form, at the gentler bar short answers have after a reply. 22 Dec 2026, the first evening: he asked, the
owner answered three seconds after the listening had ended, twice, and got silence. The bar was 0.10 over the usual one,
and one second of the owner's own speech reaches that half the time (82% at the usual one, 91% at the answers' one);
and "yeah, it is" would have been refused for its words anyway.

A yes is taken only as that answer, and never as a permission: the app writes it as not said for that (ears/ear.js,
mind/requests.js), and while something waits for a yes it asks for his name with it. Any other yes needs his name.

The trial (settings "openTrial") does all of it in By name and answers nothing, so its numbers can be read before it
is used; in Open conversation it says of what was refused whether anything() would have taken it."""
import collections
import re
import threading
import time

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
SOON, SOON_SPEECH = 60, 13    # anything(): seconds after an exchange, and blocks with speech (one second) it takes
REASONS = ("meant", "named", "answer", "soon", "speakers", "voice", "short", "yes", "words", "long", "no voice", "call", "failed")

# What was said before listener.record() takes over: the blocks, how many held speech, how many without any end them,
# the words when they are known already, and why it was taken.
SoFar = collections.namedtuple("SoFar", "chunks speech quiet text why", defaults=(None, ""))

# ---------------- the words ----------------
LEAD = (r"(?:(?:ok|okay|so|and|but|then|now|also|well|right|alright|cool|great|nice|perfect|thanks|thank you|yeah|yes|no|oh|ah|uh+|um+|er+|hmm+|"
        r"actually|wait|hey|please|just|by the way|in the meantime|one more thing|another thing|maybe|like)\b[\s,.!;:-]*)*")
VERBS = (r"open|close|play|pause|resume|skip|show|tell|give|find|search|look|check|go|read|write|send|call|text|message|reply|answer|remind|set|"
         r"start|run|launch|restart|turn|switch|put|move|add|remove|delete|erase|save|create|make|build|fix|change|update|install|download|upload|"
         r"explain|summari[sz]e|translate|compare|list|book|buy|order|cancel|schedule|remember|forget|note|click|press|type|scroll|commit|push|pull|"
         r"continue|carry|keep|try|do|use|take|bring|get|wake|mute|unmute|dock|enable|disable|clean|test|analy[sz]e|plan|draft|don't|do not|let me know|let's")
ASK = r"what|what's|whats|when|when's|where|where's|who|who's|why|how|how's|which|is|are|do|does|did|was|were|has|have|had|can|could|will|would|should|any"
# asking him for something, wherever it stands in the sentence
FOR_YOU = re.compile(r"\b(?:can|could|would|will|did|do|are|have|should|were) you\b|\bi(?:'d)? (?:want|need|like|would like) you to\b|\btell me\b|\bshow me\b|"
                     r"\blet me know\b|\byou (?:can|could|should|need to|have to|may|forgot|said|told me|didn't|don't|added|made|did|wrote|were|have)\b|"
                     r"\bi (?:told|asked) you\b", re.I)
REQUEST = re.compile(r"^\W*" + LEAD + r"(?:(?:once|when|after|if) [^,]{3,60}, )?(?:" + VERBS + r")\b(?!['’])", re.I)
QUESTION = re.compile(r"^\W*" + LEAD + r"(?:" + ASK + r")\b[^?]*\?", re.I)
# a question that comes after a few words of telling: "So I am playing, how do I check the mods?"
INSIDE = re.compile(r"(?:,|\band|\bbut) (?:how (?:do|can|would|much|many|long)|what (?:is|are|do|does|about|happens)|where (?:is|do|can)|when (?:is|do|does)|why (?:is|do|does|did)|is there|are there)\b[^?]*\?|"
                    r"^\W*(?:" + LEAD + r")(?:anything|something|what about|how about|(?:a )?(?:quick )?question)\b[^?]*\?", re.I)
# the same openings in the other languages he answers in: only when the conversation is in that language, so that
# someone who speaks English to him and French to the room is not taken for speaking to him. English always counts:
# after one request in French "open Spotify" was refused for its words.
OTHER = {
    "fr": re.compile(r"\b(?:peux-tu|pourrais-tu|tu peux|tu pourrais|est-ce que tu|dis-moi|montre-moi|je veux que tu)\b|^\W*(?:alors |et |ok |bon )*(?:ouvre|ferme|lance|joue|mets|montre|cherche|trouve|envoie|appelle|rappelle|quel(?:le)?s?|quand|où|qui|pourquoi|comment|combien)\b", re.I),
    "pt": re.compile(r"\b(?:podes|consegues|podias|diz-me|mostra-me|quero que)\b|^\W*(?:então |e |ok |bom )*(?:abre|fecha|toca|põe|mostra|procura|encontra|envia|manda|liga|lembra|qual|quais|quando|onde|quem|porque|como|quanto)\b", re.I),
    "es": re.compile(r"\b(?:puedes|podrías|dime|muéstrame|quiero que)\b|^\W*(?:entonces |y |ok |bueno )*(?:abre|cierra|pon|muestra|busca|encuentra|envía|manda|llama|recuérdame|qué|cuál|cuándo|dónde|quién|cómo|cuánto)\b", re.I),
    "de": re.compile(r"\b(?:kannst du|könntest du|sag mir|zeig mir|ich will,? dass du)\b|^\W*(?:also |und |ok |gut )*(?:öffne|schließ|spiel|zeig|such|finde|schick|ruf|erinnere|was|welche[rs]?|wann|wo|wer|warum|wie)\b", re.I),
}
# to someone else, whatever its form: a pet name, a person called first, or about him in the third person
TO_OTHERS = re.compile(r"\b(?:babe|baby|honey|darling|sweetheart|my love|amor|chéri|chérie|schatz|mum|mom|mommy|dad|daddy|bro|dude|guys|mate)\b", re.I)


def is_yes(text):
    """Would the one place that decides what a yes is (engine/guard/consent.py) take these words for one? If it cannot be
    asked, everything short is treated as one."""
    try:
        import consent
        return bool(consent.said_yes(text))
    except Exception:
        return len(str(text or "").split()) <= 10


def says_something(text):
    """More than "um", and not said to someone else by name."""
    return bool(re.search(r"[^\W_]", text)) and not re.fullmatch(r"\W*(?:(?:uh+|um+|er+|hmm+|ah+|oh)\W*)+", text, re.I) and not TO_OTHERS.search(text)


def anything(text):
    """The words of the rule for the first minute after an exchange ("openSoon"): whatever was said, but for a bare
    yes. Of 106 requests made by name within a minute of his voice the list below refuses 40, most of them plain
    statements, which no list will catch; this one refuses about 9. The rest of the rule is in OpenWatcher: a second of
    speech at the full bar, nothing playing that sounds alike. How often it would
    answer what was said to someone else is not known, so it is off: "openTrial" logs what it would have taken."""
    t = str(text or "")
    return says_something(t) and not is_yes(t)


def meant(text, lang="en", answer=False):
    """(is it for him, why). Only the reason ever leaves this PC's memory, never the words."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if wakename.addressed(t)[0]:
        return True, "named"
    if answer and says_something(t):
        return True, "answer"
    n = len(re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", t))
    if n < 2:
        return False, "short"
    if is_yes(t):
        return False, "yes"
    if TO_OTHERS.search(t):
        return False, "words"
    parts = [p for p in re.split(r"(?<=[.!?])\s+", t) if p]
    for p in parts:
        k = len(p.split())
        if (k >= 2 and REQUEST.match(p)) or (k >= 3 and (QUESTION.match(p) or INSIDE.search(p) or FOR_YOU.search(p))):
            return True, "meant"
        if lang in OTHER and OTHER[lang].search(p):
            return True, "meant"
    return False, "words"


# ---------------- the audio ----------------
class OpenWatcher:
    """Collects what is said while the conversation is open and looks at it at each pause, on a thread of its own: the
    loop that reads the microphone goes on, so the name still wakes him in the middle of anything said here.
    is_theirs(samples, answer) -> ("" when it is their voice, else the reason; the score; whether it rose and fell with
    the PC's own sound); hear(samples) -> the words; mic_user() -> another app on the microphone, or ""."""

    def __init__(self, emit, is_theirs, hear, mic_user=lambda: "", clock=time.monotonic):
        self.emit, self.is_theirs, self.hear, self.mic_user, self.clock = emit, is_theirs, hear, mic_user, clock
        self.until, self.live, self.soon, self.lang, self.answer_until, self.exchange = 0.0, False, "", "en", 0.0, 0.0
        self.token, self.job = 0, None
        self.reset()

    def reset(self):
        """Whatever was being collected or looked at is let go (he speaks, a request began, the name was said)."""
        self.token += 1
        self.pre, self.buf = [], []
        self.speech = self.quiet = self.looks = self.looked = 0
        self.ignore = False
        self.why, self.score, self.pc, self.would = "", None, False, None

    def answer(self, seconds):
        self.answer_until = self.clock() + seconds if seconds > 0 else 0.0

    def answering(self):
        return self.on() and self.clock() < self.answer_until

    def exchanged(self):
        """An exchange ends now: he has stopped speaking, or they were heard."""
        self.exchange = self.clock()

    def open(self, seconds, live, soon=""):
        """soon: "soon" and any words are taken in the first minute (anything()); "trial" and it is only told what that
        would have taken."""
        was = self.on()
        self.until, self.live, self.soon = (self.clock() + seconds if seconds > 0 else 0.0), bool(live), soon
        self.exchanged()
        if seconds <= 0:
            self.answer_until = 0.0
        if not was or seconds <= 0:
            self.reset()

    def on(self):
        return self.clock() < self.until

    def _look(self, samples, box):
        try:
            why = "call" if self.mic_user() else ""
            if not why:
                why, box["score"], box["pc"] = self.is_theirs(samples, box["answer"])
            if why:
                box["ok"], box["why"] = False, why
            else:
                box["text"] = self.hear(samples)
                box["ok"], box["why"] = meant(box["text"], self.lang, box["answer"] and not box["pc"])
                if self.soon and not box["ok"]:
                    box["would"] = box["early"] and not box["pc"] and anything(box["text"])
                    if box["would"] and self.soon == "soon":
                        box["ok"], box["why"] = True, "soon"
        except Exception:
            box["ok"], box["why"] = False, "failed"
        box["done"] = True

    def _report(self, ok, why):
        self.emit("open", meant=bool(ok), why=why if why in REASONS else "failed", live=self.live, seconds=round(self.speech * BLOCK / RATE, 1),
                  after=round(self.clock() - self.exchange), pc=self.pc, **({} if self.score is None else {"voice": round(float(self.score), 2)}),
                  **({} if ok or self.would is None else {"soon": self.would}))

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
            self.buf, self.speech, self.quiet = list(self.pre), 1, 0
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
                self.score, self.pc, self.would = job["score"], job["pc"], job["would"]
                if job["ok"]:
                    self._report(True, job["why"])
                    if self.live:
                        out = SoFar(self.buf, self.speech, self.quiet, job["text"] if self.looked == self.speech else None, job["why"])
                        self.reset()
                        return out
                    self.ignore = True              # (the trial: counted once, answered never)
                    return None
                self.why = job["why"]
                if self.why in ("speakers", "voice", "no voice", "failed") and self.speech >= UNSURE:
                    self._report(False, self.why)   # not theirs: the rest of it is not looked at either
                    self.ignore = True
                    return None
        least = ANSWER_SPEECH if self.answering() else MIN_SPEECH
        if len(self.buf) > MAX_BLOCKS:
            self._report(False, "long")
            self.ignore = True
            return None
        if (self.quiet >= PAUSE and self.speech >= least and self.job is None and self.looks < LOOKS and self.looked != self.speech):
            self.looks, self.looked = self.looks + 1, self.speech
            self.job = {"done": False, "ok": False, "why": "", "score": None, "pc": False, "would": None, "text": None, "answer": self.answering(),
                        "early": self.speech >= SOON_SPEECH and self.clock() - self.exchange < SOON, "token": self.token}
            threading.Thread(target=self._look, args=(np.concatenate(self.buf), self.job), daemon=True).start()
        elif self.quiet >= END and self.job is None:
            if self.speech >= least:
                self._report(False, self.why or "words")
            self.reset()
        return None
