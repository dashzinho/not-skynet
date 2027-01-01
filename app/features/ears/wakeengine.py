"""What listens for the wake word. One small interface, two engines behind it, chosen by the name the person gave
the assistant (engine/settings/notskynet_paths.py: assistant()) or by "wakeEngine" in config/settings.json:

  ready-made  openwakeword's own models (alexa, hey_mycroft, hey_rhasspy), or any other openwakeword model:
              "wakeModel" is a path to an .onnx someone trained, or the name of a model that package publishes. The most accurate: each was trained on
              thousands of voices saying that one phrase.
  keyword     any name, typed, no training: sherpa-onnx's open-vocabulary keyword spotter (English). Two spotters
              listen: a strict one, whose "Hey <name>" is a wake, and a loose one, whose hit (like the bare name) is only "near": the ear then
              checks the words themselves (ears/wakename.py), as it does for the bare name with a ready-made model.

Every engine answers score(chunk) for 80 ms of sound (1280 samples, 16 kHz, int16) with a number from 0 to 1 in the
scale the listener already uses: at or above the wake bar is a wake, NEAR up to the bar is worth checking by its
words, under that is nothing.

Why (18 Dec 2026): the wake word was one ready-made model for one name. Measured before this was written, on phrases
in 28 voices: the keyword spotter caught 86 to 100 in 100 of eleven different names said clearly and 79 to 100 with
room noise under them, and fired on no clip that did not hold the word; on one person's own microphone, across a
room, it caught far fewer than the ready-made model for the same name. So a ready-made model is used whenever there
is one for the name, and the keyword engine is for every other name.
"""
import os, re

import wakename

READY = {"alexa": "alexa_v0.1", "mycroft": "hey_mycroft_v0.1", "rhasspy": "hey_rhasspy_v0.1"}
FALLBACK = READY["mycroft"]         # listened for when nothing else can be: the ear is never left deaf
# What the keyword engine answers: a wake, or worth checking by its words. (22 Dec 2026: "worth checking" was 0.2, over
# the wake bar of someone who set the sensitivity high, for whom the name in any sentence was then a wake. It is
# under the lowest bar there is, engine/settings/settings.js: sensitivity, and over ears/wakename.py: NEAR_MIN.)
HIT, NEAR_HIT = 1.0, 0.08
DIGITS = "zero one two three four five six seven eight nine".split()
KWS_DIR = "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
KWS_FILES = ("tokens.txt", "bpe.model", "encoder-epoch-12-avg-2-chunk-16-left-64.onnx", "decoder-epoch-12-avg-2-chunk-16-left-64.onnx",
             "joiner-epoch-12-avg-2-chunk-16-left-64.onnx")


def ready_for(name):
    """The ready-made model for this name, or None: "Alexa", "Mycroft", "Hey Mycroft"..."""
    n = re.sub(r"^(?:hey|ok|okay)\s+", "", str(name or "").strip().lower())
    return READY.get(n)


def phrases(name):
    """What is listened for, for a name: "HEY NOVA" and "NOVA" (the spotter's letters are capitals)."""
    n = wakename.plain(name)
    if any(c.isalpha() and not c.isascii() for c in n):       # (another alphabet: it has no letters for it, and half a name is another name)
        return []
    n = re.sub(r"[0-9]", lambda d: f" {DIGITS[int(d[0])]} ", n)       # (it has no digits either: "K9" was listened for as "K")
    n = re.sub(r"[^a-z' ]+", " ", n).strip().upper()
    n = re.sub(r"\s+", " ", n)
    return [f"HEY {n}", n] if n else []


def keyword_ready(model_dir):
    """Is everything the keyword engine needs here? (the model's files, and the package that splits a name into its pieces)"""
    d = os.path.join(model_dir, KWS_DIR)
    if not all(os.path.exists(os.path.join(d, f)) for f in KWS_FILES):
        return False
    try:
        import sentencepiece  # noqa: F401
        import sherpa_onnx
        return hasattr(sherpa_onnx, "KeywordSpotter")
    except Exception:
        return False


KWS_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/" + KWS_DIR + ".tar.bz2"


def own_model(settings):
    """The person's own "wakeModel": a file that is there, or a model the package publishes, by its name. Else ""."""
    f = str((settings or {}).get("wakeModel") or "").strip()
    return f if f and os.path.exists(f) or re.fullmatch(r"[a-z][a-z0-9_.]{2,40}", f) else ""


def choose(name, settings=None, model_dir=""):
    """(engine, what) for this person: ("ready", model name or file) or ("keyword", the name).
    "wakeModel" (a file) and "wakeEngine" ("ready" or "keyword") in the settings decide when they are given; else a
    ready-made model when there is one for the name, the keyword engine when it is installed, and failing both the
    product's own ready-made word, with why."""
    s = settings or {}
    f = own_model(s)
    if f:
        return "ready", f, ""
    want = str(s.get("wakeEngine") or "").strip().lower()
    r = ready_for(name)
    if want != "keyword" and r:
        return "ready", r, ""
    if want != "ready" and phrases(name) and keyword_ready(model_dir):
        return "keyword", name, ""
    why = "no ready-made wake word for this name, and the keyword engine is not installed" if not r else ""
    return "ready", r or FALLBACK, why


class Ready:
    """openwakeword: one model, its own score."""

    def __init__(self, what):
        import openwakeword
        from openwakeword.model import Model
        try:
            self.m = Model(wakeword_models=[what], inference_framework="onnx")
        except Exception:
            if os.path.exists(str(what)):
                raise
            openwakeword.utils.download_models([what])
            self.m = Model(wakeword_models=[what], inference_framework="onnx")
        self.key = next(iter(self.m.models.keys()))
        self.kind, self.what = "ready", what

    def score(self, chunk):
        return float(self.m.predict(chunk)[self.key])

    def reset(self):
        self.m.reset()


class Keyword:
    """sherpa-onnx's keyword spotter, for a typed name. A strict spotter (a wake) and a loose one (worth a look)."""

    STRICT, LOOSE = (0.25, 1.0), (0.1, 2.0)        # (threshold, boost): as measured, above

    def __init__(self, name, model_dir, work_dir):
        import numpy as np
        import sentencepiece as sp
        import sherpa_onnx
        self.np = np
        d = os.path.join(model_dir, KWS_DIR)
        enc = sp.SentencePieceProcessor(model_file=os.path.join(d, "bpe.model"))
        ph = phrases(name)
        if not ph:
            raise ValueError("no name to listen for")
        os.makedirs(work_dir, exist_ok=True)
        kw = os.path.join(work_dir, "wake-keywords.txt")
        with open(kw, "w", encoding="utf-8") as f:
            f.write("".join(" ".join(enc.encode(p, out_type=str)) + " @" + p.replace(" ", "_") + "\n" for p in ph))
        make = lambda thr, boost: sherpa_onnx.KeywordSpotter(
            tokens=os.path.join(d, "tokens.txt"), encoder=os.path.join(d, KWS_FILES[2]), decoder=os.path.join(d, KWS_FILES[3]), joiner=os.path.join(d, KWS_FILES[4]),
            num_threads=1, keywords_file=kw, keywords_score=boost, keywords_threshold=thr, provider="cpu")
        self.sp = [make(*self.STRICT), make(*self.LOOSE)]
        self.st = [s.create_stream() for s in self.sp]
        self.kind, self.what = "keyword", name

    def _hit(self, i, x):
        sp, st = self.sp[i], self.st[i]
        st.accept_waveform(16000, x)
        hit = ""
        while sp.is_ready(st):
            sp.decode_stream(st)
            k = sp.get_result(st)
            if k:
                hit = hit if hit.startswith("HEY") else str(k)
                sp.reset_stream(st)
        return hit

    def score(self, chunk):
        # "Hey <name>", heard by the strict spotter, is a wake. The name alone is a word people also say in the middle
        # of a sentence ("are you coming on Friday"): like anything the loose spotter hears, it is only worth a look,
        # and the ear then checks that the name stands at the start of what was said (ears/wakename.py).
        x = self.np.asarray(chunk, dtype=self.np.float32) / 32768.0
        strict, loose = self._hit(0, x), self._hit(1, x)
        return HIT if strict.startswith("HEY") else NEAR_HIT if (strict or loose) else 0.0

    def reset(self):
        self.st = [s.create_stream() for s in self.sp]


def make(name=None, settings=None, model_dir=None, work_dir=None, log=None):
    """The engine for this person, ready to listen. Falls back to the ready-made word, saying why, rather than leave
    the ear deaf. With nothing given: this instance's own name, settings and folders."""
    if name is None or settings is None or model_dir is None or work_dir is None:
        import notskynet_paths as P
        name = P.assistant() if name is None else name
        settings = P.settings() if settings is None else settings
        model_dir = P.MODEL if model_dir is None else model_dir
        work_dir = P.STATE if work_dir is None else work_dir
    kind, what, why = choose(name, settings, model_dir)
    if why and log:
        log(why)
    if kind == "keyword":
        try:
            return Keyword(what, model_dir, work_dir)
        except Exception as e:
            if log:
                log(f"the keyword engine did not start ({type(e).__name__}: {str(e)[:80]}): the ready-made wake word is used")
            return Ready(FALLBACK)
    try:
        return Ready(what)
    except Exception as e:
        if what == FALLBACK:
            raise
        if log:
            log(f"the wake word model {os.path.basename(str(what))} did not load ({type(e).__name__}): the ready-made wake word is used")
        return Ready(FALLBACK)


def said(engine=None, name=None):
    """What the person says to wake the assistant, as shown and spoken: "Hey Nova"."""
    if name is None:
        import notskynet_paths as P
        name = P.assistant()
    return "Hey " + str(name)
