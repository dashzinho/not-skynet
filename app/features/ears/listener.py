"""Hands-free ear for Assistant.

Waits for "Hey Assistant", records until a few seconds of silence, transcribes locally and prints the
result. Talks to the HUD server over stdio: one JSON object per line out, plain commands in
(listen, cancel, pause, resume). Everything runs on this machine; no audio leaves it.
"""
import io
import os
import json
import math
import queue
import re
import sys
import threading
import time
import wave
import winsound
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # before numpy, which reserves 32 MB for each (tests/cases/helpers_reserve_only_what_they_use.py)
import pcaudio                 # (ears/: beside this file)
import speechmodel             # (ears/: which speech models there are; the installer fetches them with it)
import turnend                 # (ears/: how sure a small model is that he has finished)
import wakename                # (ears/: waking on the bare name, "Assistant", checked by its words)
import openconv                # (ears/: speaking to him without his name while a conversation is open)
from micuser import mic_user   # (app/core: another app on the microphone)
import wakeengine              # (ears/: what listens for the wake word: a ready-made model, or any typed name)

import numpy as np
import sounddevice as sd
from openwakeword.vad import VAD
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

RATE = 16000
BLOCK = 1280                # 80 ms, the frame size the wake-word model expects
# Tunable live from the HUD ("set <key> <value>" on stdin)
CFG = {
    "wake": 0.35,     # wake-word score needed; lower = easier to wake, more false triggers
    "turn": 1.0,     # the model that hears whether he is done (turnend.py): 0 off, 1 logged and it may cut the patient wait (turn_patient), 2 it also moves the others
    "silence": 2.0,  # seconds of quiet that end a request (the app sends his setting at start: engine/settings/settings.js)
    "start": 8.0,     # seconds to wait for you to start talking after the wake word
    "follow": 6.0,    # same, for follow-up listening after a reply
    "speaker": 0.45,  # voiceprint match needed (0 = off; the print is made by "learn my voice", voice.py enroll)
    "volume": 1.0,    # loudness of the chimes (replies use the same setting via speak.ps1)
    "gpu": 1.0,       # 1 = transcribe on the graphics card when there is one (with game mode), 0 = CPU only
}
SPEECH_THRESHOLD = 0.5
MAX_SECONDS = 120.0
WHISPER_MODEL = speechmodel.SMALL   # CPU model: fallback, and while a game has the graphics card
GPU_MODEL = speechmodel.BIG         # on the graphics card when there is one: faster and more accurate

# Which recogniser hears (19 Dec 2026: it was this one, written here; engine/plugs/engines.py says how a person names
# another): "hearingEngine" in the settings. "whisper:NAME" is the built-in one in another size on the graphics
# card; "server:ADDRESS#MODEL" is any program or service that speaks the OpenAI transcription protocol.
import engines                 # noqa: E402  (app/core)
HEAR_SERVER, HEAR_KEY, HEAR_WHY = None, "", ""
try:
    _kind, _rest = engines.parse(P.settings().get("hearingEngine"), "whisper")
    if engines.outside(P.settings().get("hearingEngine"), "hearing"):       # a service, or an engine someone added
        HEAR_SERVER = engines.resolve(P.settings().get("hearingEngine"), "hearing")
        HEAR_KEY = engines.key("hearing", kind=_kind)
    elif _kind == "whisper":
        if _rest and engines.NAME.fullmatch(_rest):
            GPU_MODEL = _rest
    else:
        HEAR_WHY = f"\"{_kind}\" is not a hearing engine (whisper, server:ADDRESS#MODEL, openai:MODEL, elevenlabs): the built-in one is used"
except engines.EngineError as _e:
    HEAR_WHY = f"hearingEngine: {_e}: the built-in one is used"

out_lock = threading.Lock()
ROOT = P.ROOT
CLIPS = P.data("clips")
SURE = threading.local()         # .of: how sure this thread's last transcription was of its words (not there, or None: not known)
LAST = {"loop": False, "rec": None, "waited": None, "sure": None}      # what the last transcription and recording ran into (for saving clips)


def emit(event, **data):
    with out_lock:
        sys.stdout.write(json.dumps({"e": event, **data}) + "\n")
        sys.stdout.flush()


def tone(freqs, ms=110, volume=0.18):
    """A soft chime as in-memory WAV bytes: sine plus a quiet octave, gentle attack and a natural decay,
    so it sounds like a muted bell rather than a computer beep."""
    frames = []
    for f in freqs:
        n = int(RATE * ms / 1000)
        t = np.arange(n) / RATE
        env = np.minimum(1, t / 0.008) * np.exp(-t / (ms / 1000 / 2.5))
        frames.append((np.sin(2 * math.pi * f * t) + 0.25 * np.sin(4 * math.pi * f * t)) * env * volume * 0.8)
    pcm = (np.concatenate(frames) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


# Soft, short earcons instead of beeps: a warm low "bloop" when he wakes, nothing when your turn ends
# (the orb shows it), and a quiet low note when nothing was heard.
CHIME_WAKE = ([392, 587], 70)
CHIME_CANCEL = ([294], 90)
# 26 Dec 2026, a week of logs: muted, he chimed "go on" as ever, wrote his answer and said nothing; they asked five
# times in ten minutes. While his voice is muted (the file voice/speech.js keeps) the wake word gets two falling notes
# instead: heard, and no spoken answer will come. The orb says the way out (screen/display.js).
CHIME_MUTED = ([440, 330], 90)
# 26 Dec 2026, the same week: a spoken request for his own screen (hide it, show it) was done in silence, four times.
# One short high note when it is done, at the app's word ("chime done", mind/local-actions.js): heard, and done.
CHIME_DONE = ([784], 60)


def chime(spec):
    if spec is None or CFG["volume"] <= 0:
        return
    clip = tone(spec[0], ms=spec[1], volume=min(0.9, 0.18 * CFG["volume"]))
    threading.Thread(target=winsound.PlaySound, args=(clip, winsound.SND_MEMORY), daemon=True).start()


def wake_chime():
    return CHIME_MUTED if os.path.exists(P.data("muted")) else CHIME_WAKE


audio = queue.Queue()
commands = queue.Queue()


def on_audio(indata, frames, when, status):
    audio.put(indata[:, 0].copy())


def read_commands():
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")   # the server writes UTF-8 (accents, other alphabets...)
    except Exception:
        pass
    for line in sys.stdin:
        parts = line.split()
        if len(parts) == 3 and parts[0] == "set" and parts[1] in CFG:
            try:
                CFG[parts[1]] = float(parts[2])
            except ValueError:
                pass
            continue
        if parts[:1] == ["mic"]:              # they chose another microphone (settings "mic"): also in the middle of a request
            mic["reopen"] = "chosen"
            continue
        commands.put(line.strip())
    # The HUD closed our stdin: it is gone, so are we
    import os
    os._exit(0)


whisper = None
SPEAKING = False        # Assistant is talking: never record while he does, it would be his own voice


def _cuda_dlls():
    """faster-whisper needs cuBLAS and cuDNN; they come from the nvidia-* pip packages in the venv."""
    import site
    for p in site.getsitepackages() + [site.getusersitepackages()]:
        for sub in ("nvidia/cublas/bin", "nvidia/cudnn/bin", "nvidia/cuda_runtime/bin"):
            d = os.path.join(p, sub)
            if os.path.isdir(d):
                try:
                    os.add_dll_directory(d)
                except OSError:
                    pass
                os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


models = {"cpu": None, "gpu": None}
moving = threading.RLock()       # one move at a time: back from a rest and the watch below could both load the big model
BACK = threading.Event()         # clear while the big model is on its way back from a rest: a request waits for it
BACK.set()
BACK_MOST = 8                    # seconds at most, then the small one reads it (it takes 2.2 s; 27 Dec 2026)
on_gpu = False


def _load(kind):
    from faster_whisper import WhisperModel
    if kind == "gpu":
        _cuda_dlls()
        m = WhisperModel(GPU_MODEL, device="cuda", compute_type="int8_float16")
        list(m.transcribe(np.zeros(RATE, dtype=np.float32), language="en")[0])   # fails here, not mid-request, if CUDA is broken
        return m
    return WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")


def use(kind):
    """Switch transcription to the CPU or the GPU model. Leaving the GPU frees its memory for games."""
    if HEAR_SERVER is not None:        # a server hears: there is no model of his own to move
        return
    with moving:
        _use(kind)


def _use(kind):
    global whisper, on_gpu
    if kind == "gpu":
        if models["gpu"] is None:
            models["gpu"] = _load("gpu")
        whisper, on_gpu = models["gpu"], True
    else:
        if models["cpu"] is None:
            models["cpu"] = _load("cpu")
        whisper, on_gpu = models["cpu"], False
        if models["gpu"] is not None:
            models["gpu"] = None
            import gc
            gc.collect()
    emit("model", device=kind, name=GPU_MODEL if kind == "gpu" else WHISPER_MODEL)
    try:                                   # what loading left behind and listening never reads again goes back
        import resources
        resources.trim_memory()
    except Exception:
        pass


try:                                     # the resource watcher keeps the ears at normal processor priority
    os.makedirs(P.data("run"), exist_ok=True)
    open(P.data("run", "ear.pid"), "w", encoding="utf-8").write(str(os.getpid()))
except OSError:
    pass
IDLE = False      # he has not been used for a while: the small model on the CPU, the graphics card left alone


def memory_wanted():
    """Idle, the big model stays on the card while the card and the RAM have room (a loaded model costs nothing),
    so "Hey Assistant" is heard as well as ever; it leaves only when the PC wants that memory."""
    import resources
    snap = resources.snapshot() or {}
    f, r = snap.get("gpu_free_gb"), snap.get("ram_free_gb")
    return resources.the_games(snap) or (f is not None and f < 2.5) or (r is not None and r < resources.idle_ram_floor(snap))   # like the natural voice


def set_idle(on):
    """Idle: the big model leaves the graphics card only if the PC wants its memory (the small CPU one then hears the
    wake word's request). Active again: the big one loads while he talks, and his request waits for it (BACK)."""
    global IDLE
    if on and not IDLE:
        IDLE = True
        if on_gpu and memory_wanted():
            use("cpu")
        emit("idle", on=True, rests=CFG.get("gpu", 1) > 0 and not on_gpu)      # (rests: it was let go, his screen shows it)
    elif not on and IDLE:
        IDLE = False
        import resources
        lv = resources.gpu_level()
        loads = CFG.get("gpu", 1) > 0 and (lv is None or lv < 3) and not on_gpu
        emit("idle", on=False, loads=loads)
        if loads and gpu_busy() is None:
            emit("back")
        elif loads:
            def back():
                try:
                    use("gpu")
                except Exception as exc:
                    emit("error", message=f"back to GPU failed: {exc}")
                finally:
                    BACK.set()
                    emit("back")
            BACK.clear()
            threading.Thread(target=back, daemon=True).start()


def gpu_busy():
    """Graphics card load in percent, not counting Assistant's own short bursts; None without an NVIDIA card."""
    import subprocess
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=4, creationflags=0x08000000)
        return float(r.stdout.strip().splitlines()[0])
    except Exception:
        return None


def game_watch():
    """Game mode: when the graphics card is needed elsewhere, transcribe on the CPU and give the card's memory back.
    It follows the PC's resource watcher (app/core/engine/run/resources.py, run by the voice): the ears are the last to leave the
    card, at its extreme level, after the other-language voices and the natural voice. Without the watcher (the voice
    is down) it decides on its own, with the same bar."""
    import resources
    busy_since = calm_since = None
    while True:
        time.sleep(5)
        if CFG.get("gpu", 1) <= 0:
            continue
        if IDLE:
            if on_gpu and memory_wanted():
                use("cpu")                     # idle, and the PC wants the memory: let it go
            continue
        lv = resources.gpu_level()
        if lv is not None:
            busy_since = calm_since = None
            if lv >= 3 and on_gpu:
                emit("gamemode", on=True, level=lv)
                use("cpu")
            elif lv < 3 and not on_gpu:
                try:
                    use("gpu")
                    emit("gamemode", on=False, level=lv)
                except Exception as exc:
                    emit("error", message=f"back to GPU failed: {exc}")
                    time.sleep(600)
            continue
        u = gpu_busy()
        if u is None:
            continue
        now = time.monotonic()
        if u >= 95:
            calm_since = None
            busy_since = busy_since or now
            if on_gpu and now - busy_since > 15:
                emit("gamemode", on=True, util=u)
                use("cpu")
        else:
            busy_since = None
            if u < 85:
                calm_since = calm_since or now
                if not on_gpu and now - calm_since > 60:
                    try:
                        use("gpu")
                        emit("gamemode", on=False, util=u)
                    except Exception as exc:
                        emit("error", message=f"back to GPU failed: {exc}")
                        calm_since = now + 600
            else:
                calm_since = None


def load_whisper():
    global whisper
    if HEAR_WHY:
        emit("error", message=HEAR_WHY)
    if HEAR_SERVER is not None:
        whisper = HEAR_SERVER
        emit("model", device="server", name=(HEAR_SERVER["model"] or "the server's own") + " at " + HEAR_SERVER["host"])
        emit("ready")
        return
    try:
        try:
            if CFG.get("gpu", 1) > 0 and (gpu_busy() is not None):
                use("gpu")
                threading.Thread(target=game_watch, daemon=True).start()
            else:
                use("cpu")
        except Exception as exc:
            emit("error", message=f"GPU speech model unavailable, using the CPU one: {str(exc)[:200]}")
            use("cpu")
        emit("ready")
    except Exception as exc:  # e.g. first-run download failed
        emit("error", message=f"speech model failed to load: {exc}")


LANGS = ("en", "fr", "pt", "es", "de", "it")
# Names the speech model should expect: a base list, plus his own words: config/hotwords.txt (words he had to
# correct: added by the server when he says "I said ..." and by the nightly self-review) and "hotwords" in
# config/personal.json (apps and names only he uses). Re-read when the file changes.
def voice_names():
    """His voices' names (config/voices): said to switch voice, and misheard without a hint (22 Nov 2026: "Aldis" for
    Alice, "M" for Emma, "hard" for Heart)."""
    names = []
    try:
        d = os.path.join(P.CONFIG, "voices")
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                lab = str(json.load(open(os.path.join(d, f), encoding="utf-8")).get("label") or "")
                if lab.replace("·", " ").split():
                    names.append(lab.replace("·", " ").split()[0])
    except (OSError, ValueError):
        pass
    return names


BASE_HOTWORDS = " ".join([wakename.spellings(), "Spotify", "WhatsApp", "Chrome", "Discord", "Claude", "dock", "undock"] + [str(w) for w in (P.personal().get("hotwords") or [])] + voice_names())
# What people say to him, and with an accent was written as something that sounds like it ("auto mode" as
# "outdoor mode", "node" as "note", "How long until it is done" as "How long do you today"). Measured on the saved clips.
# Never a yes or a go-ahead in here: with one in it an unclear "Uh, yes..." came out as "Yes, go ahead". Nor how a
# command begins: with "go on auto mode" in it, "Please don't go" got the rest of that sentence too.
OFTEN = "brain, node, auto mode, low mode, how long until it is done"


def expect():
    """What the model is told before each request in English."""
    name = wakename.spellings()
    rest = BASE_HOTWORDS[len(name):].split() if BASE_HOTWORDS.startswith(name) else BASE_HOTWORDS.split()
    return f"A spoken request to {name}, an assistant on a Windows PC. Words often said: open {name}, {OFTEN}, {', '.join(rest)}."


HOTWORDS_FILE = P.data("hotwords.txt")
_hot = {"mtime": None, "words": BASE_HOTWORDS}


def hotwords():
    try:
        m = os.path.getmtime(HOTWORDS_FILE)
    except OSError:
        return BASE_HOTWORDS
    if m != _hot["mtime"]:
        try:
            extra = open(HOTWORDS_FILE, encoding="utf-8").read().split()
            _hot["words"] = " ".join([BASE_HOTWORDS] + list(dict.fromkeys(extra)))[:600]
            _hot["mtime"] = m
        except OSError:
            pass
    return _hot["words"]



def transcribe(samples, lang=None, fast=False):
    """Speech to text. If the graphics card fails mid-request (driver reset, out of memory while a game starts), the
    request is done again on the processor at once, and later ones stay there until game_watch moves back.
    fast: the single best guess, no search (for the checks made twice a second while Assistant is talking: they share the
    graphics card with his voice, and only have to tell his words from the person's)."""
    if HEAR_SERVER is not None:
        return _by_server(samples, lang, fast)
    try:
        return _transcribe(samples, lang, fast)
    except Exception as exc:
        if not on_gpu:
            raise
        emit("gpufail", message=str(exc)[:160])
        with _switch:
            if on_gpu:
                use("cpu")
        return _transcribe(samples, lang, fast)


_switch = threading.Lock()
_server_said = [0.0]
_server_failed = [False]      # the last answer was none at all, which is not the same as nothing said


def _by_server(samples, lang=None, fast=False):
    """Speech to text by the server the person named. It is told the language only when the caller knows it (the
    server detects it otherwise) and the words to expect. When it fails nothing was heard, and that is said, once a
    minute at most: a request is never invented, and the built-in model is not loaded behind the person's back."""
    while whisper is None:
        time.sleep(0.1)
    try:
        text = engines.transcribe(HEAR_SERVER, np.asarray(samples, dtype=np.int16).tobytes(), RATE,
                                  lang if lang in LANGS else None, hotwords(), HEAR_KEY, timeout=8.0 if fast else 30.0)
    except engines.EngineError as exc:
        _server_failed[0] = True
        if time.monotonic() - _server_said[0] > 60:
            _server_said[0] = time.monotonic()
            emit("error", message=f"hearing: {exc}")
        return ""
    _server_failed[0] = False
    if not fast:
        LAST["sure"] = None                  # a server does not say how sure it is
    return clean(text)


# 27 Dec 2026: a short sentence with a name in it is a close call for the speech model, and falls either way: "Dock Claude
# Desktop" came out as "Doc, clad this up", and with a moment of quiet put in front as "Duck, Claude Desktop". When the words
# were a close call it listens a second time, that way, and the mind is given both.
CLOSE = -0.45


def other_hearing(samples, text):
    """What a second listening makes of a short, doubtful sentence, when it is something else. None otherwise."""
    if HEAR_SERVER is not None or not on_gpu or whisper is None or not 2 <= len(text.split()) <= 14:
        return None
    pcm = np.concatenate([np.zeros(int(RATE * 0.3), np.float32), samples.astype(np.float32) / 32768.0])
    lang = guess_lang(text) or "en"
    segments, _ = whisper.transcribe(pcm, language=lang if lang in LANGS else "en", beam_size=5, vad_filter=True, condition_on_previous_text=False,
                                     temperature=0.0, initial_prompt=expect() if lang == "en" else None, hotwords=hotwords())
    segments = list(segments)
    if not segments or any(s.no_speech_prob >= 0.85 or s.avg_logprob < -1.0 or s.compression_ratio > 2.4 for s in segments):
        return None
    other = " ".join(s.text.strip() for s in segments).strip()
    same = lambda t: re.sub(r"\b(?:uh+|ah+|um+|oh|er+)\b|[\W_]+", " ", t.lower()).split()
    return other[:160] if same(other) and same(other) != same(text) else None


def _transcribe(samples, lang=None, fast=False):
    """Speech to text. The language is detected (English unless another one is clearly more likely), or given:
    while Assistant talks, the barge-in check passes the language he is speaking in, so his own French is heard as French."""
    while whisper is None:
        time.sleep(0.1)
    if not fast:
        BACK.wait(BACK_MOST)
    model = whisper
    pcm = samples.astype(np.float32) / 32768.0
    if lang not in LANGS:
        lang = "en"
        try:
            _l, _p, probs = model.detect_language(pcm)
            pr = dict(probs)
            top = max(LANGS, key=lambda k: pr.get(k, 0))
            if top != "en" and pr.get(top, 0) > 0.5 and pr.get(top, 0) > pr.get("en", 0) * 1.3:
                lang = top
        except Exception:
            pass
    segments, _ = model.transcribe(
        pcm, language=lang, beam_size=1 if fast else 5, vad_filter=True, condition_on_previous_text=False,
        compression_ratio_threshold=2.6, log_prob_threshold=-2.0, no_speech_threshold=0.8,
        hallucination_silence_threshold=1.5, temperature=0.0,
        initial_prompt=expect() if lang == "en" else None,
        hotwords=hotwords(),
    )
    out, worst = [], 0.0
    for s in list(segments):            # decoding happens here: inside the GPU fallback above
        if s.no_speech_prob >= 0.85 or s.avg_logprob < -2.0 or s.compression_ratio > 2.6:
            emit("filtered", text=s.text.strip()[:120], nsp=round(s.no_speech_prob, 2), lp=round(s.avg_logprob, 2))
            continue
        out.append(s.text.strip())
        worst = min(worst, float(s.avg_logprob))
    SURE.of = worst                          # (for the checks made while he talks: BargeWatcher.faint)
    if not fast:
        LAST["sure"] = round(worst, 2)       # how sure the words are (the least sure sentence): told with the text
    return clean(" ".join(out).strip())


# Whisper was trained on subtitled video, so silence and noise come out as the subtitles' credits, in any language
# ("Sous-titrage ST' 501", sent to Claude as a request every time). Only when that is ALL that
# was heard: a real sentence that mentions subtitles is kept.
_CAPTION_RES = None


def is_caption(text):
    import re
    global _CAPTION_RES
    if _CAPTION_RES is None:
        # a subtitle word counts only with a credit next to it (a number, "par", "by", Amara, a broadcaster):
        # "Sous-titrage du film en anglais, stp" or "Legendas em português, por favor" are requests
        credit = r"(?=.*(?:\d|\bst'|\bpar\b|\bby\b|\bpela\b|\bzdf\b|amara|radio[- ]canada|r[ée]alis[ée]s\b|communaut[ée]|comunidad))"
        _CAPTION_RES = [re.compile(p, re.I) for p in (
            r"^(?:sous[- ]titr(?:age|es?)|untertitel(?:ung)?|legendas?|subt[ií]tulos?)\b" + credit + r".{0,70}$",
            r"amara\.org", r"\bim auftrag des zdf\b", r"^subtitles? by\b", r"^transcri(?:bed|ption) by\b",
            r"^(?:merci d'avoir regard[ée]|obrigad[oa] por assistir|gracias por ver(?: el v[ií]deo)?|danke f[üu]rs zuschauen|"
            r"thanks? (?:you )?for watching|please (?:like and )?subscribe|like and subscribe)\W*$",
            r"^ご視聴ありがとうございました\W*$")]
    t = re.sub(r"\s+", " ", (text or "").strip())
    return bool(t) and len(t.split()) <= 12 and any(r.search(t) for r in _CAPTION_RES)


def clean(text):
    """Drop looped hallucinations: repeated sentences or phrases are collapsed, junk is discarded."""
    import re
    parts = [x.strip() for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]
    seen, kept = set(), []
    for x in parts:
        k = re.sub(r"\W+", " ", x.lower()).strip()
        if k in seen:
            continue
        seen.add(k); kept.append(x)
    text = " ".join(kept)
    if is_caption(text):
        emit("filtered", text=text[:300], why="caption")
        return ""
    # A real loop is the same phrase back to back ("I don't know, I don't know, I don't know"). Cut the text where it
    # starts repeating and keep everything before it: in a long request ordinary phrases recur ("like in the"), and
    # throwing the whole request away for that lost everything he said.
    toks = text.split()
    norm = [re.sub(r"[^\w']", "", t.lower()) for t in toks]
    # Whisper's loops run to the end of the clip ("...to use it to use it to use it to"). A repeat followed by more
    # speech is just how people talk ("No, no, no, I meant..."), unless it goes on absurdly long (6+ times).
    cut = None
    n = len(norm)
    for k in range(1, 9):
        need = 3 if k <= 4 else 2                    # short phrases must repeat 3 times in a row, long ones twice
        for i in range(0, n - k * need + 1):
            seg = norm[i:i + k]
            if not any(seg) or not all(norm[i + j * k:i + (j + 1) * k] == seg for j in range(1, need)):
                continue
            r = need
            while norm[i + r * k:i + (r + 1) * k] == seg:
                r += 1
            rest = norm[i + r * k:]
            to_the_end = rest == seg[:len(rest)]     # nothing after the loop but a cut-off copy of it
            if (to_the_end or r >= 6) and (cut is None or i + k < cut):
                cut, start = i + k, i                # keep one copy of the phrase
            break
    if cut is not None:
        kept_toks = toks[:cut]
        LAST["loop"] = True
        emit("filtered", text=text[:3000], why="loop", kept=" ".join(kept_toks)[-80:])
        if start <= 2 or len([w for w in norm[:cut] if w]) < 3:
            return ""                                # nothing but the loop (usually invented from noise)
        text = " ".join(kept_toks).rstrip(",;") + ("" if kept_toks[-1][-1:] in ".?!" else ".")
    words = [w for w in norm if w]
    return text if words else ""


_MIC_EDGES, _mic_peak = None, [0.05] * 8


def mic_bands(chunk):
    """Your voice in 8 frequency bands (120 Hz to 6 kHz), each 0..1 relative to your recent loudest, for the orb."""
    global _MIC_EDGES
    x = chunk.astype(np.float32) / 32768.0
    n = len(x)
    if _MIC_EDGES is None:
        f = np.fft.rfftfreq(n, 1 / RATE)
        e = np.geomspace(120, 6000, 9)
        _MIC_EDGES = [(int(np.searchsorted(f, e[i])), max(int(np.searchsorted(f, e[i])) + 1, int(np.searchsorted(f, e[i + 1])))) for i in range(8)]
    m = np.abs(np.fft.rfft(x * np.hanning(n)))
    out = []
    for i, (a, b) in enumerate(_MIC_EDGES):
        v = float(m[a:b].mean())
        _mic_peak[i] = max(_mic_peak[i] * 0.997, v, 0.02)
        out.append(round(min(1.0, v / _mic_peak[i]), 2))
    return out


def level_of(chunk):
    rms = float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2))) / 32768.0
    return round(min(1.0, rms * 12), 3)


def voiced_only(samples, floor=300.0):
    """Just the parts of a clip where someone is speaking (30 ms frames clearly above the clip's quiet floor)."""
    n = 480
    k = len(samples) // n
    if k < 4:
        return samples
    fr = samples[:k * n].astype(np.float32).reshape(k, n)
    rms = np.sqrt((fr ** 2).mean(axis=1))
    keep = rms > max(floor, 0.25 * float(np.percentile(rms, 95)))
    return fr[keep].astype(np.int16).ravel() if keep.any() else samples


def learn_voice(samples):
    try:
        v = voiced_only(samples)
        # enough voice to be a fair sample, and a request, not a programme (a sentence of his is a few seconds; the
        # forty-second "requests" of 1 Dec 2026 were a video)
        if RATE * 1.5 <= len(v) <= RATE * 15:
            import speaker
            if speaker.learn(v):
                emit("voicelearned", seconds=round(len(v) / RATE, 1))
    except Exception as exc:
        emit("error", message=f"voiceprint learning failed: {exc}")


LAST_SPEAKER_SCORE = 1.0     # the voiceprint score of the last clip judged (1.0: not judged, or no voiceprint)
# Whether the last clip refused was a short one that read under the bar: the one refusal that may be theirs (a short
# answer reads low), and so the only one after which an answer is listened for once more (main). False for what was
# made out to be something else: the PC's own sound, a long stretch that is not their voice, a weak wake word.
REFUSED_SHORT = False
SOMEBODY = False         # ...and whether it was somebody else, and not what the PC played: told to the app (openconv.py, somebody)


def long_and_not_him(samples):
    """A long stretch of speech (five seconds of voice and more) that does not sound like the voice he ENROLLED: a
    video, a programme, someone on a call. Judged against the enrolled print alone, whatever the learnt one says.
    (His own sentences of that length score 0.56 to 0.75 against it; a video narrator 0.27, other people 0.22.)"""
    try:
        import speaker
        if not speaker.enrolled():
            return False
        v = voiced_only(samples)
        if len(v) < RATE * 5:
            return False
        sc = speaker.score_enrolled(v)
        if sc < 0.40:
            emit("speaker", score=round(sc, 2), need=0.4, trigger="long", enrolled=True)
            return True
    except Exception:
        pass
    return False


def speaker_ok(samples, trigger="wake", brief=False):
    """Is this the owner talking? After a clear wake word the bar is lower (someone did say "hey Assistant"); in follow-up
    and barge-in listening it stays strict, because that is where Assistant's own voice and the TV leak in.
    Clips too short to judge are let through after a wake word. brief: a word or two said over him right after they asked
    ("At ten."): half a second scores what their short answers do, and is held to the same bar. Rejections are transcribed into the log for tuning."""
    global LAST_SPEAKER_SCORE, REFUSED_SHORT, SOMEBODY
    REFUSED_SHORT = SOMEBODY = False
    try:
        import speaker
        if not speaker.enrolled():
            return True
        if trigger == "key":
            return True          # he pressed the talk key: nobody else is at his keyboard
        wt, ws = LAST_WAKE_VOICE
        ws = ws if wt >= WAKE["at"] else 0.0       # the score of this wake word, not an earlier one's (a long request outlived a 20 s limit)
        # a wake word plainly in his voice vouches for the request: music or a video under it must not throw it away
        # (the two rules below judge everything in the recording, and the music is in it)
        his_wake = trigger == "wake" and ws >= 0.5
        spk, spk_alike, spk_loud = pcaudio.from_speakers(len(samples) // 1280)
        if spk and spk_alike >= 0.7 and trigger != "barge" and not his_wake and len(samples) >= RATE * 3:     # (cutting in: his own voice is in that clip by design)
            # what was recorded rose and fell with what the PC was playing: the loudspeakers, unless it is plainly
            # his voice (he talks over a video: then the two do not match, or his enrolled voice is in it)
            try:
                import speaker
                v0 = voiced_only(samples)
                him = speaker.enrolled() and len(v0) >= RATE * 0.8 and speaker.score_enrolled(v0) >= 0.5
            except Exception:
                him = False
            if not him:
                emit("speaker", score=0, need=0, trigger="speakers", alike=spk_alike, loud=spk_loud)
                emit("rejected", score=0, text="(the PC's own sound)")
                return False
        if trigger != "barge" and not his_wake and long_and_not_him(samples):    # (cutting in: Assistant's own voice is in that clip)
            SOMEBODY = not spk
            try:
                heard = transcribe(samples[:RATE * 12])
                emit("rejected", score=0, text=heard[:160])
                save_clip("rejected", samples[:RATE * 30], text=heard[:300], trigger=trigger)
            except Exception:
                pass
            return False
        voiced = voiced_only(samples)
        if trigger == "wake" and weak_wake(WAKE["score"], ws):
            # A television woke him (24 Nov 2026: answers aloud to a programme nobody had asked about). Its speech
            # is quiet, so it had "too little voice to judge" and was let through, or the wake word sounded 0.30
            # like him and the request was trusted. With a wake word that was neither clear nor his, the request
            # itself must be his voice: judged on the quiet speech too, at a bar the television stayed under
            # (0.35 to 0.49 on the saved clips; his own 0.57 and up, one at 0.43 over a video). The better of two
            # readings counts: with the quiet speech, and without it (over a playing video the quiet part is the
            # video: his request scored 0.43 with it and 0.61 without).
            quiet = voiced_only(samples, floor=60.0)
            sc = max(speaker.score(quiet if len(quiet) >= RATE * 0.8 else samples), speaker.score(voiced if len(voiced) >= RATE * 0.8 else samples))
            need = CFG["speaker"] + WEAK_EXTRA
            emit("speaker", score=round(sc, 2), need=round(need, 2), trigger=trigger, weak=True, wake_voice=ws)
            if sc >= need:
                return True
            try:
                heard = transcribe(samples)
                emit("rejected", score=round(sc, 2), text=heard[:160])
                save_clip("rejected", samples, text=heard[:300], score=round(sc, 3), need=round(need, 3), trigger=trigger)
            except Exception:
                pass
            return False
        if trigger == "wake" and len(voiced) < RATE * 1.2:
            emit("speaker", score=round(ws, 2), need=round(CFG["speaker"], 2), trigger=trigger, wake_voice=ws)      # (the name was said in the same breath: its voice is the measure)
            return True          # "What's up?": too little voice to judge, and he did say the wake word
        sc = speaker.score(voiced if len(voiced) >= RATE * 0.8 else samples)   # judge his voice, not the silence around it
        if trigger == "wake" and ws >= 0.30:
            # The wake word itself sounded like him: music or noise during the request must not throw it away
            emit("speaker", score=round(sc, 2), need=0, trigger=trigger, wake_voice=ws)
            return True
        # After a wake word, or cutting in (his own voice is mixed into the start of that clip), the bar is lower
        # Follow-ups are gentler too: real answers ("So fix it", "How are you doing?") were thrown away at 0.2-0.4,
        # and his own voice in the mic is removed separately (the server strips his sentences from a request)
        need = CFG["speaker"] * {"wake": 0.85, "barge": 0.85, "followup": 0.7}.get("followup" if brief else trigger, 1.0)
        # The gentle follow-up bar is for his short answers ("That's fine", "Yeah, go ahead": 0.38 to 0.52). A long
        # sentence of his scores 0.85 and up; a long one under his full bar is someone else in the room or the
        # television (1 Dec 2026: fifteen words in another language at 0.35 were answered, in that language).
        if trigger == "followup" and len(voiced) >= RATE * 2.5:
            need = CFG["speaker"]
        if trigger == "followup" and sc < need:
            # He speaks quietly in a conversation, and the loud parts alone are then a fraction of a second: judged
            # on those, "Can you read me the headlines?" and "Can you open Chrome?" were thrown away (0.31 and 0.23:
            # each had to be said again). With the quiet speech in it, his follow-ups in the saved
            # clips score 0.58 to 0.63 and a television's 0.14 to 0.42: that reading counts at his full bar and a bit.
            quiet = voiced_only(samples, floor=60.0)
            if len(quiet) >= RATE * 0.8:
                sq = speaker.score(quiet)
                if sq >= CFG["speaker"] + WEAK_EXTRA:
                    emit("speaker", score=round(sq, 2), need=round(CFG["speaker"] + WEAK_EXTRA, 2), trigger=trigger, quiet=True)
                    LAST_SPEAKER_SCORE = sq
                    return True
        emit("speaker", score=round(sc, 2), need=round(need, 2), trigger=trigger)
        LAST_SPEAKER_SCORE = sc
        if sc >= need:
            return True
        REFUSED_SHORT = len(voiced) < RATE * 2.5
        SOMEBODY = trigger != "barge" and not spk and len(voiced) >= RATE * 0.8 and sc < openconv.STRANGER
        try:
            heard = transcribe(samples)
            # A bare "Stop." holds too little voice to reach the bar, and was heard, refused, and talked over. For that word alone
            # something like their voice will do: one stop too many costs a "go on".
            if trigger == "barge" and sc >= CFG["speaker"] * 0.65 and STOP_RE.match(heard):
                return True
            emit("rejected", score=round(sc, 2), text=heard[:160])
            save_clip("rejected" if trigger != "barge" else "barge", samples, text=heard[:300], score=round(sc, 3), need=round(need, 3), trigger=trigger)
        except Exception:
            pass
        return False
    except Exception as exc:
        emit("error", message=f"speaker check failed: {exc}")
        return True


BOOST = 1.0                       # how much louder the speech detector hears a request (boost(), set by each wake word)
LAST_WAKE_VOICE = (0.0, 0.0)      # (when, score) of the last wake word: if it sounded like him, his request is trusted

def not_theirs(samples, answer=False, final=False):
    """For the open conversation (ears/openconv.py): ("" when this is the enrolled voice, else the reason; its score;
    whether it rose and fell with what the PC was playing). A voiceprint is needed, at the usual full bar; an answer
    to a question he has just asked has the bar short answers have after a reply (speaker_ok above), a long one the
    full bar as there. What fails leaves no words anywhere: speaker_ok writes what it refuses into the log and keeps
    the clip; this never does. final: the whole of what was said, once it is taken (the app wants the figure)."""
    import speaker
    if not speaker.enrolled():
        return "no voice", None, False
    voiced, pc = voiced_only(samples), pcaudio.from_speakers(len(samples) // BLOCK)[0]
    if len(voiced) < RATE * (0.25 if answer else 0.35):      # (answer "just": they have just asked him something. As short as an answer, at the full bar; "one": within seconds of it, under a second of voice: "The fifth." scores what a short answer does)
        return "speakers" if pc else "voice", None, pc
    if pc:
        # Their own short sentences match unrelated sound by chance (one second: about one in seven), so the match
        # alone does not refuse them: the voice they enrolled does. However short: under 0.8 s a programme reaches
        # 0.5 no more often than over it (2 of 558 cuts of the kept clips; 4 of 268), their own voice 123 of 409 times.
        him = speaker.score_enrolled(voiced)
        if him < 0.5:
            return "speakers", him, True
    full = CFG["speaker"] or 0.45
    sc, need = speaker.score(voiced if len(voiced) >= RATE * 0.8 else samples), full * (0.7 if answer is True and len(voiced) < RATE * 2.5 or answer == "one" and len(voiced) < RATE else 1.0)
    if sc < need or long_and_not_him(samples):
        return "voice", sc, pc
    if final:
        emit("speaker", score=round(sc, 2), need=round(need, 2), trigger="open")
    return "", sc, pc


HIS_TAIL = 3         # blocks (0.24 s) after he stops speaking that are still his: the sound card holds 0.1 s, the room the rest


GAP_LOST = [False]   # something short was said as he ended, near their voice, and not taken: after a question of his he asks for it again


def sounds_like_them(samples, least=0.25):
    """Not sure enough to act on, but no stranger either (they reach 0.18)."""
    try:
        import speaker
        return speaker.enrolled() and speaker.score(samples) >= least
    except Exception:
        return False


def said_in_the_gap(vad, blocks, his=HIS_TAIL, awaited=False):
    """What they began to say between the end of his voice and the listening for an answer, as openconv.SoFar, or None.
    `blocks`: all of it, up to now; `his`: how many of the first are still his (none, when they began before he
    ended: BargeWatcher.over_his_end). The app waits about a second before it says "listen", and what was said meanwhile
    was dropped: in 9 of 52 saved follow-ups they were already talking as the recording began. Still talking: it is
    handed over and judged with the rest, as ever. Already over: only in their voice (whose it is cannot be told before
    one is enrolled: then as anywhere, speaker_ok), or a cough would use up the listening.
    awaited: he has just asked them something. "Yes." is half a second, too short for that rule, and right on his last word a
    part of it counted as his: near enough to their voice for a short answer, it is handed over and judged as one."""
    if awaited and cancelling():
        his = min(his, 1)
    GAP_LOST[0] = False
    first, speech, quiet = None, 0, 0
    for i, c in enumerate(blocks):
        if vad.predict(c, frame_size=640) >= SPEECH_THRESHOLD and i >= his:
            first, speech, quiet = (i if first is None else first), speech + 1, 0
        else:
            quiet += 1
            if quiet >= openconv.END:
                first, speech = None, 0
    if first is None:
        return None
    chunks = blocks[max(0, first - 2):]
    if quiet >= PAUSE_BLOCKS:
        why, sc, pc = not_theirs(np.concatenate(chunks), True)
        if speech < 4 or why not in ("", "no voice"):
            near = speech >= 2 and not pc and (speech < 4 or sc is None)          # (too short for the rule; what it judged and refused stays refused)
            GAP_LOST[0] = near and sounds_like_them(np.concatenate(chunks))
            if not (awaited and GAP_LOST[0] and sounds_like_them(np.concatenate(chunks), (CFG["speaker"] or 0.45) * 0.7)):
                return None
            GAP_LOST[0], speech = False, max(speech, 4)          # (four: record() clears less than that away as a cough)
    return openconv.SoFar(chunks, speech, quiet)


WAKE = {"score": 1.0, "at": 0.0}  # how clearly the last wake word was heard (as it first crossed the bar), and when
WEAK_EXTRA = 0.05                 # a weak wake word: the request must match his voice this much above the usual bar


def weak_wake(score, voice):
    """A wake word that was neither clear (under 0.5) nor in his voice (under 0.5): of the wake-ups in the logs,
    his own were one or the other nine times in ten, a television's almost never. One that is nothing like his
    voice (under 0.2) is weak however clear: the score is taken as the wake word first crosses the bar, so "clear"
    says little, and a programme was let through at 0.56 with a voice of 0.18."""
    return voice < 0.5 and (score < 0.5 or voice < 0.2)


NOT_HIM = 0.25                    # a wake word under this against his voice, and not clear either, is not answered at all


def not_him(score, voice):
    """A wake word that is neither clear nor anything like his voice: a television. It is not answered: no chime, no
    eight seconds of listening, nothing he was saying is cut off (24 Nov 2026: every one of the 34 logged "wake-ups
    that heard nothing" was this, twenty-seven of them under these limits; of his own ninety-three wake-ups, one)."""
    return voice is not None and voice < NOT_HIM and score < 0.5


NOT_HIM_AT_ALL = 0.17
MIN_NAME_SPEECH = 99               # (a speech count that failed: the name check goes ahead)
LAST_IGNORED = 0.0


def far_voice(voice, level):
    """A wake word the model is sure of, in a voice nothing like his and quiet: a television across the room. Not
    answered either (1 Dec 2026, 18:05: one such woke the heavy parts from rest and listened to an empty room; in the
    logs six clear wake words under these limits, none of them his). Said again within fifteen seconds it is
    answered, so a voiceprint gone wrong (a new microphone) never leaves him unheard."""
    return voice is not None and level is not None and voice < NOT_HIM_AT_ALL and level < 0.12


def voice_of(samples):
    """How much this sounds like the owner, or None (no voiceprint, or it cannot be judged). About 15 ms."""
    try:
        import speaker
        if speaker.enrolled():
            return round(speaker.score(samples), 2)
    except Exception:
        pass
    return None


def wake_voice(samples, sc=None):
    """How much the wake word itself sounds like the owner (logged, and used to trust the request that follows)."""
    global LAST_WAKE_VOICE
    sc = voice_of(samples) if sc is None else sc
    if sc is not None:
        LAST_WAKE_VOICE = (time.monotonic(), sc)
        emit("wakevoice", score=sc)


ECHO = None      # echo cancellation, when settings ask for it and its package is there (ears/echo.py)


def start_echo():
    global ECHO
    try:
        import echo
        if not echo.wanted():
            try:
                os.remove(echo.PORT_FILE)             # the voice stops sending what it plays
            except OSError:
                pass
            return
        e = echo.Echo(emit)
        if e.ok:
            ECHO = e
            emit("echo", on=True)
        else:
            emit("error", message=f"echo cancellation is not available ({e.why}): the microphone is used as it is")
    except Exception as exc:
        emit("error", message=f"echo cancellation could not start: {exc}")


def cancelling():
    """Is his own voice being taken out of the microphone now? (Another voice than the daemon's, Windows' own, does not
    send what it plays: then it is not, whatever the setting says.)"""
    return ECHO is not None and ECHO.ok and time.monotonic() - ECHO.last_ref < 5


def drain():
    while not audio.empty():
        audio.get_nowait()


mic = {"stream": None, "last": time.monotonic()}


def microphones():
    """The microphones there are, by name, as the sound system Windows gives us first lists them -> [(number, name)]"""
    try:
        host = sd.query_devices(kind="input")["hostapi"]
        # (the first of that list is no microphone but Windows' own "whatever is the default")
        return [(i, d["name"]) for i, d in enumerate(sd.query_devices())
                if d["hostapi"] == host and d["max_input_channels"] > 0 and "Sound Mapper" not in d["name"]]
    except Exception:
        return []


def chosen_mic(there):
    """Which of them they chose (settings "mic", 27 Dec 2026: a headset and a webcam, one or the other). None: the one
    Windows uses, also while the chosen one is not plugged in."""
    want = str(P.settings().get("mic") or "")
    return next((i for i, name in there if want and name == want), None)


def open_mic():
    """(Re)open the microphone they chose, or the default one. Re-scans devices first, so an unplugged or newly plugged mic is picked up."""
    try:
        if mic["stream"] is not None:
            mic["stream"].close()
    except Exception:
        pass
    mic["stream"] = None
    try:
        sd._terminate()
        sd._initialize()
    except Exception:
        pass
    try:
        there = microphones()
        pick = chosen_mic(there)
        s = sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK, callback=on_audio, device=pick)
        s.start()
        mic["stream"], mic["last"] = s, time.monotonic()
        mic["name"] = dict(there).get(pick) or sd.query_devices(kind="input")["name"]
        emit("mic", name=mic["name"], all=[name for _, name in there])
        return True
    except Exception as exc:
        emit("error", message=f"microphone unavailable: {exc}")
        return False


def get_chunk():
    """Next 80 ms of audio. If the microphone goes silent at the driver level (unplugged, sleep, driver reset),
    reopen it instead of waiting forever, so Assistant never goes deaf without saying so. Also: a new default
    microphone (headset plugged in, Bluetooth back) is switched to, and a microphone sending pure silence (muted
    in Windows) is reopened once, then reported."""
    while True:
        why = mic.pop("reopen", None)
        if why:
            was = mic.get("name")
            if open_mic() and why == "device" and mic["name"] != was:
                emit("micchange", name=mic["name"])
        try:
            c = audio.get(timeout=1.0)
            now = time.monotonic()
            mic["last"] = now
            pcaudio.feed(c)                                  # is it the PC's own loudspeakers he hears? (ears/pcaudio.py)
            if c.any():
                mic["zero_since"], mic["zero_tries"] = None, 0
            else:
                mic["zero_since"] = mic.get("zero_since") or now
                if now - mic["zero_since"] > 15 and mic.get("zero_tries", 0) < 2:
                    mic["zero_tries"] = mic.get("zero_tries", 0) + 1
                    emit("micsilent", again=mic["zero_tries"] > 1)
                    mic["zero_since"] = now
                    if mic["zero_tries"] == 1:
                        mic["reopen"] = "silent"
            return ECHO.clean(c) if ECHO is not None else c      # his own voice taken out first (ears/echo.py)
        except queue.Empty:
            if time.monotonic() - mic["last"] > 2.5:
                emit("error", message="microphone stopped sending audio, reopening it")
                if not open_mic():
                    time.sleep(3)
                mic["last"] = time.monotonic()


def device_watch():
    """Notices when Windows' default microphone changes and switches to it."""
    try:
        import comtypes
        from pycaw.pycaw import AudioUtilities
        comtypes.CoInitialize()
    except Exception:
        return

    def current():
        try:
            d = AudioUtilities.GetMicrophone()
            return d.GetId() if d is not None else None
        except Exception:
            return None
    last = current()
    while True:
        time.sleep(3)
        now = current()
        if now and now != last:
            mic["reopen"] = "device"
        last = now or last


def warm_whisper():
    """One tiny transcription so the next real one runs at full speed (after waking from sleep the graphics card and
    the model's memory are cold)."""
    try:
        m = whisper
        if m is not None and HEAR_SERVER is None:
            list(m.transcribe(np.zeros(RATE, dtype=np.float32), language="en", beam_size=1)[0])
    except Exception:
        pass


def sleep_watch():
    """The PC slept: reopen the microphone and warm the speech model, so the first request after waking works."""
    last = time.time()
    while True:
        time.sleep(5)
        now = time.time()
        gap = now - last - 5
        last = now
        if gap > 30:
            emit("resumed", gap=round(gap))
            mic["reopen"] = "resume"
            threading.Thread(target=warm_whisper, daemon=True).start()


def a_request(samples):
    """A recording of a request's length that does not sound like a programme: under half a minute, and where there
    is enough voice to tell (five seconds), at least something like the voice he enrolled (the limit of
    long_and_not_him; his short answers have too little voice to judge and count as his)."""
    try:
        import speaker
        x = np.asarray(samples, dtype=np.int16)
        if len(x) > RATE * 30:
            return False
        v = voiced_only(x)
        return not (speaker.enrolled() and len(v) >= RATE * 5 and speaker.score_enrolled(v) < 0.40)
    except Exception:
        return True


def save_clip(kind, samples, **meta):
    """Keeps a recording of a moment worth testing against later (tests/replay.py): rejected as not him, a wake-up
    that heard nothing, a loop, and ordinary accepted requests as the baseline. Only on this PC, in data/clips."""
    if samples is None or len(samples) < RATE * 0.4:
        return

    def go():
        try:
            os.makedirs(CLIPS, exist_ok=True)
            cid = time.strftime("%Y%m%d-%H%M%S") + "-" + kind
            with wave.open(os.path.join(CLIPS, cid + ".wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(RATE)
                w.writeframes(np.asarray(samples, dtype=np.int16).tobytes())
            info = {"kind": kind, "t": round(time.time()), **meta}
            with open(os.path.join(CLIPS, cid + ".json"), "w", encoding="utf-8") as f:
                json.dump(info, f)
            if kind == "ok" and meta.get("text"):     # the baseline: what was heard and accepted
                # "must be accepted" unless it looks like a programme: what was let through may have been the
                # television (1 Dec 2026: two 99-second stretches of a video were accepted, labelled "accept", and
                # the replay then called it a failure that they are rejected now)
                with open(os.path.join(CLIPS, cid + ".label.json"), "w", encoding="utf-8") as f:
                    json.dump({**({"speaker": "accept"} if a_request(samples) else {}), "text": meta["text"], "why": "an accepted request"}, f)
            prune_clips()
            emit("clip", id=cid, kind=kind, text=str(meta.get("text", ""))[:200])
        except Exception as exc:
            emit("error", message=f"could not save a clip: {exc}")
    threading.Thread(target=go, daemon=True).start()


PRUNE_LOCK = threading.Lock()


def prune_clips(keep_ok=60, keep_other=200):
    """(One at a time: two clips saved in the same second both pruned, and one read the date of a file the other had
    just deleted: "could not save a clip", 30 Nov 2026, though the clip was saved.)"""
    import glob

    def age(f):
        try:
            return os.path.getmtime(f)
        except OSError:
            return 0.0
    with PRUNE_LOCK:
        _prune(glob, age, keep_ok, keep_other)


def _prune(glob, age, keep_ok, keep_other):
    for kinds, keep in ((("ok",), keep_ok), (("rejected", "missed", "loop", "barge"), keep_other)):
        files = sorted([f for f in glob.glob(os.path.join(CLIPS, "*.wav")) if f.rsplit("-", 1)[-1][:-4] in kinds], key=age)
        for f in files[:max(0, len(files) - keep)]:
            base = f[:-4]
            for ext in (".wav", ".json", ".label.json"):
                try:
                    os.remove(base + ext)
                except OSError:
                    pass


def wake_evidence(vad, blocks):
    """What the audio that woke him held: its loudest block and how many of its blocks were speech.
    15 Dec 2026: of 54 wakes followed by nothing in a week, 44 had fewer than 3 speech blocks here; the audio of real
    wakes was never kept, so whether a real "Hey Assistant" ever has so few is not known. This is logged with every wake
    and decides nothing. The detector's memory is put back as it was, so the request that follows is heard exactly
    as before, and a count that fails is left out: it must never be why he does not wake."""
    out = {"level": round(max(level_of(c) for c in blocks), 3)}
    try:
        h, c = getattr(vad, "_h", None), getattr(vad, "_c", None)
        try:
            out["speech"] = sum(1 for b in blocks if vad.predict(b, frame_size=640) >= SPEECH_THRESHOLD)
        finally:
            if h is not None and c is not None:
                vad._h, vad._c = h, c
    except Exception:
        out.pop("speech", None)
    return out


def name_speech(vad, blocks):
    """Speech blocks in a near miss of the wake word, before its words are checked (only the bare-name check reads
    this; the real wake word never does). A count that fails lets the check go ahead."""
    return wake_evidence(vad, blocks).get("speech", MIN_NAME_SPEECH)


# 27 Dec 2026: the default microphone became a headset that gives the same voice a sixth as loud, and the speech detector
# lost words of it (one clip: 1 block of speech as it came, 6 made louder). While a request is recorded, the detector alone
# hears it as loud as the name should have been. The recording itself, and every check of whose voice it is, stay as they are.
LOUD, LOUDER = 0.8, 6.0


def boost(level):
    return min(LOUDER, max(1.0, LOUD / level)) if level else 1.0


def louder(chunk, by):
    return chunk if by <= 1 else np.clip(chunk.astype(np.float32) * by, -32767, 32767).astype(np.int16)


CALLED = 0.7            # seconds of quiet after their name alone, then he answers to it (at 1.6 they had nearly always begun without an answer)
WOKEN = 0.9             # ...and when that woke him from a rest ("I'm awake."), counted from when he can be used at the earliest
ASLEEP = False          # he rests, his voice or his hearing too ("asleep 1", engine/run/idle.js): the next call by name wakes him
SOUND = False           # ...and he was told to ("asleep 2"): only "wake up" with his name does, or his name twice (ears/wakename.py, rouses)


# While he talks a faint likeness to his name is no call: a word of his own line scored 0.38, and he stopped himself with "Yes?".
# Their voice over his is the cut-in's to hear, with its words.
WAKE_OVER_HIM = 0.6


def called_by_them(evidence):
    """Was it plainly them who said the name? A television is not answered out loud."""
    if CFG["speaker"] > 0 and os.path.exists(P.data("voiceprint.npy")):
        return LAST_WAKE_VOICE[0] >= WAKE["at"] and LAST_WAKE_VOICE[1] >= 0.35
    return evidence.get("speech", 0) >= 3


# One early transcript at a time (30 Dec 2026): the model does one after the other anyway, so with a game on the card those
# of earlier pauses, out of date already, were all written in full before the one that counted.
early_turn = threading.Lock()
EARLY_WAIT = 30         # seconds at most for that turn, and at the end of a request for the transcript under way


# the last thing said before the name, and nothing but it ("No thanks, I'm full. Assistant?" is a call)
THANKED = re.compile(r"(?:^|[.!?,]\s*)(?:(?:alright|all right|ok|okay|great|perfect|cool|nice|well|right|and|many|so)\W+)*(?:(?P<night>good ?night|night night|boa noite|bonne nuit)|"
                     r"thanks|thank you|cheers|obrigad[oa]|merci|gracias|danke)(?: (?:a lot|so much|very much|then|again|for that|for now))*(?:\W+(?:hey\W+)?[\w'-]+)?\W*$", re.I)


def thanked(before):
    """What stood before his name, when it was no call at all: "Alright, thanks, Assistant" was answered with "Yes?"."""
    try:
        text = transcribe(np.concatenate(before), fast=True) if before else ""
    except Exception:
        text = ""
    m = THANKED.search(text)
    return {} if not m else {"night": True} if m["night"] else {"thanks": True}


def before_the_name(vad, blocks):
    """(the sound, its words) when what they said ends with his name and is a request by itself ("Who is it from, Nova?"); else None. The
    wake word and the open conversation are two ears: the one that wakes him has to be handed what the other holds, or it is lost."""
    first = blocks[:-NAME_BLOCKS]
    # (a name after a pause is a call: "Did you lock the door?" was for somebody in the room, and then "Nova?". So is one block at a time looked for that pause)
    flags = "".join("s" if name_speech(vad, [b]) else "q" for b in blocks).rstrip("q")
    if re.search("q{%d}" % openconv.PAUSE, flags[-NAME_BLOCKS - openconv.PAUSE:]):
        return None
    # (from where they began: half a sentence is no request. And in their voice, judged without the name)
    if not first or name_speech(vad, blocks[:3]) or name_speech(vad, first) < HELD_SPEECH:
        return None
    try:
        if not_theirs(np.concatenate(first), "one")[0] not in ("", "no voice"):
            return None
        sound = np.concatenate(blocks)
        text = transcribe(sound)
    except Exception:
        return None
    return (sound, text) if openconv.ends_with_name(text) else None


NAME_KEPT = 20                         # blocks (1.6 s): "hey" and his name, and the moment it took to know it
NAME_BLOCKS, HELD_SPEECH = 12, 6       # at the end of that, as much is his name and the moment it took to know it (1 s); before it, at least so many blocks with speech


def record(vad, start_timeout, preroll=None, so_far=None, follow=False, called=False, woken=False, before=None, held=None):
    """Collect audio until the end of the request. While you pause, the audio so far is already being transcribed
    in the background; if the pause turns out to be the end, that text is reused so there is almost no wait.
    A sentence that already ends with . ? or ! also ends the request sooner than one that trails off.
    preroll: the audio from before a cut-in or with the name. so_far (openconv.SoFar): what was already followed block
    by block, so a pause that has begun goes on counting. follow: a follow-up, which ends if he starts to speak
    before they do.
    called: they said his name. 27 Dec 2026: they called him four times, waited for an answer, and he waited for the
    request, eight seconds each, in silence. Quiet after the name, he now says so (once he can be used), and the time to
    begin counts from there; what he says is not taken for theirs.
    woken: that woke him from a rest (27 Dec 2026: a rest that ends without a word looks like a fault): he says so as soon
    as he can be used, unless they are already talking (his answer says it then).
    held: the sound that ended with his name, from where they began: what was asked may all have been said before it.
    Returns (samples, text_or_None), or None if cancelled/empty."""
    global SPEAKING
    chunks, started, speech_blocks, quiet_blocks = list(preroll or []), bool(preroll), (4 if preroll else 0), 0
    known = None
    if so_far:
        chunks, started, speech_blocks, quiet_blocks, known = list(so_far.chunks), True, so_far.speech, so_far.quiet, so_far.text
    LAST["rec"], LAST["loop"], LAST["other"], LAST["held"], LAST["name"] = None, False, None, False, 0
    # Said in one breath with his name ("Nova, and the kites tonight, what time ..."), the first words are over before the name is recognised, and the
    # recording began behind them. So what was heard before goes in front, name and all, when they are still talking as it begins
    breath = list(before or [])[-NAME_KEPT:] if not chunks else []
    begun = still = time.monotonic()          # still: since when it is quiet
    answered = 0.0                            # when he answered to his name
    # 25 Dec 2026: how long the microphone was quiet before their first word, counted in the audio like the rest (told
    # with the text as `lead`: what follows a silence is not his echo, ears/hearing.js). his: his voice may be in this
    # recording (they were already talking as it began, or he spoke during it), and then no quiet is claimed. Only
    # when listening for an answer: a wake word or the talk key can come while he speaks (main() itself clears
    # SPEAKING for them, before his "speaking 0"), so the start of such a recording may still be him.
    lead_blocks, his = 0, started or SPEAKING or not follow
    # 15 Dec 2026: the quiet that ends a request is counted in the audio itself (blocks read since the last one with
    # speech), not on the clock. The audio waits in a queue: when this loop stalled, the clock ran on and the first
    # quiet block read afterwards looked like seconds of silence, ending the request with his next words still
    # queued; and quiet read quickly from the queue counted for less than it was, so the tail kept was too long. In
    # 59 saved clips, 3 held a pause longer than the limit in force (one of 10.3 s) and 6 kept 0.64-0.8 s of
    # trailing silence instead of 0.4 s. No limit is changed: with a clock that keeps time this is the same number.
    # ...and, for the owner's decision on when a request ends, the pauses inside it: seconds, and how many words had
    # been heard by then when the early transcript knew. Numbers only (LAST["pauses"], sent by emit_pauses()).
    pauses, pause_words, rule = [], [], "silence"
    LAST["pauses"] = None
    spec = {"thread": None, "text": known, "speech": speech_blocks if known else -1, "token": 0}
    # how sure the turn model is that he is done, asked once at each pause (16 Dec 2026). Numbers only.
    sure = {"p": None, "speech": -1, "asked": -1}
    pause_sure = []

    def run_sure(snapshot, sb):
        p = turnend.prob(snapshot)
        if p is not None:
            sure["p"], sure["speech"] = round(p, 2), sb

    def run_spec(snapshot, token, sb):
        if not early_turn.acquire(timeout=EARLY_WAIT):      # (the card hangs: main() tries, and the app watches over that)
            return
        try:
            if spec["token"] != token:          # they talked on while it waited
                return
            t = transcribe(snapshot)
            t = wakename.after_call(t) if LAST["name"] and t else t
        except Exception:
            t = None
        finally:
            early_turn.release()
        if spec["token"] == token:
            doubt = LAST.get("sure")
            spec["text"], spec["speech"], spec["other"] = t, sb, None
            tell_early(t)
            if t and doubt is not None and doubt < CLOSE:       # (while the pause is still waited out; nobody waits for it)
                def again():
                    try:
                        o = other_hearing(snapshot[LAST["name"]:], t)
                    except Exception:
                        o = None
                    if spec["token"] == token:
                        spec["other"] = o
                threading.Thread(target=again, daemon=True).start()

    def tell_early(t):
        # (the screen pilot's first plan, mind/pilot.js, is got ready on these words while the pause is still being
        # waited out, so it is there the moment the request ends. Nothing is done with them otherwise: if
        # he carries on talking, or the voice turns out not to be his, they are forgotten.)
        if t and len(t.split()) >= 3:
            emit("early", text=t)

    tell_early(known)
    while True:
        try:
            cmd = commands.get_nowait()
            if cmd in ("cancel", "pause"):
                if cmd == "pause":
                    commands.put(cmd)
                return None
            if cmd.startswith("speaking "):
                SPEAKING = cmd.endswith("1")
                his = his or SPEAKING
                if SPEAKING and follow and not started:      # what follows would be his own voice
                    return None
        except queue.Empty:
            pass
        chunk = get_chunk()
        now = time.monotonic()
        chunks.append(chunk)
        speaking = vad.predict(louder(chunk, BOOST), frame_size=640) >= SPEECH_THRESHOLD
        if answered and not started and now - answered < 6 and (SPEAKING or now - still < 0.3):
            if SPEAKING:
                still = now
            speaking, begun = False, now          # his own "Yes?", and its last sound in the room
        elif speaking:
            still = now
        if called and not started and BACK.is_set() and now - still > (WOKEN if woken else CALLED):
            asked = before_the_name(vad, held) if held and not woken else None
            if asked:                             # ("Any other mail, Nova?": nothing more is to come)
                LAST.update(waited=round(now - still, 2), ended=time.monotonic(), lead=0, held=True)
                return asked
            called, answered, begun = False, now, now
            emit("called", woken=woken, **thanked(before))
        if speaking:
            if breath and not started and len(chunks) <= PAUSE_BLOCKS:
                chunks, LAST["name"] = breath + chunks, len(breath) * BLOCK
            breath = []
            if started and quiet_blocks >= PAUSE_BLOCKS and len(pauses) < 40:
                heard = spec["text"] if spec["speech"] == speech_blocks else None
                pauses.append(round(quiet_blocks * BLOCK / RATE, 2))
                pause_words.append(len(heard.split()) if heard else None)
                pause_sure.append(sure["p"] if sure["speech"] == speech_blocks else None)
            started, quiet_blocks = True, 0
            speech_blocks += 1
            if spec["thread"] is not None:          # you carried on talking: the early transcript is stale
                spec["token"] += 1
                spec["thread"], spec["text"] = None, None
        else:
            quiet_blocks += 1
            if not started:
                lead_blocks += 1
        quiet = quiet_blocks * BLOCK / RATE
        emit("level", v=level_of(chunk), rec=True, quiet=round(quiet, 1) if started else 0, b=mic_bands(chunk),
             left=1 if started else round(max(0.0, 1 - (now - begun) / start_timeout), 1))      # (of the time he waits for their words)
        if not started and now - begun > start_timeout:
            LAST["rec"] = chunks[-int(20 * RATE / BLOCK):]     # all of it (the last 4 s left out what was said right after the name), for the "heard nothing" clip
            return None
        if started and speech_blocks >= 4 and quiet >= 0.45 and spec["thread"] is None and spec["speech"] != speech_blocks and whisper is not None:
            spec["token"] += 1
            spec["thread"] = threading.Thread(target=run_spec, args=(np.concatenate(chunks), spec["token"], speech_blocks), daemon=True)
            spec["thread"].start()
        if started and speech_blocks >= 4 and quiet_blocks >= PAUSE_BLOCKS and sure["asked"] != speech_blocks and CFG["turn"] >= 1:
            sure["asked"] = speech_blocks       # (always on the same length of quiet, also when the pause was well under way: so_far)
            threading.Thread(target=run_sure, args=(np.concatenate(chunks[:len(chunks) - quiet_blocks + PAUSE_BLOCKS]), speech_blocks), daemon=True).start()
        limit, rule = CFG["silence"], "silence"
        txt = spec["text"]
        if txt and spec["speech"] == speech_blocks:
            # Turn-taking like a person: answer quickly after a finished sentence, wait patiently after one that
            # trails off ("is my...", "and um"), so he is neither left waiting nor cut off mid-thought.
            limit, rule = turn_rule(txt, limit)
            if CFG["turn"] >= 2 and sure["speech"] == speech_blocks:
                limit, rule = turn_sure(limit, rule, sure["p"])
            if CFG["turn"] >= 1 and sure["speech"] == speech_blocks:
                limit, rule = turn_patient(limit, rule, sure["p"])
        if started and quiet >= limit:
            if speech_blocks < 4 and not preroll and now - begun < start_timeout:
                # Only a scrap so far (the tail of "Hey Assistant", a breath) and then a pause: people say the name,
                # pause, then ask. Keep waiting for the real request instead of giving up.
                lead_blocks = quiet_blocks        # (the quiet since that scrap)
                chunks, started, speech_blocks, quiet_blocks, LAST["name"] = chunks[-3:], False, 0, 0, 0
                pauses, pause_words, pause_sure = [], [], []
                spec["token"] += 1
                spec["thread"], spec["text"] = None, None
                continue
            break
        if now - begun > MAX_SECONDS:
            limit, rule = MAX_SECONDS, "max"
            break
    if speech_blocks < 4:   # under ~0.3 s of speech: a cough, a click (waiting periods restart instead, see below)
        return None
    LAST["waited"], LAST["ended"] = round(quiet, 2), time.monotonic()
    LAST["lead"] = 0 if his else round(lead_blocks * BLOCK / RATE, 2)
    LAST["pauses"] = {"pauses": pauses, "words": pause_words, "ended": round(quiet, 2), "limit": round(limit, 2), "rule": rule,
                     "sure": sure["p"] if sure["speech"] == speech_blocks else None, "pause_sure": pause_sure}
    keep = len(chunks) - max(quiet_blocks - 5, 0)     # drop the trailing silence, keep 0.4 s (five blocks)
    samples = np.concatenate(chunks[:max(keep, 1)])
    text = None
    th = spec["thread"]
    if th is not None and th.is_alive():
        # (30 Dec 2026: after four seconds it was thrown away and the same audio done again behind it, up to 50 s in a
        # game. Said first: a listener that is silent while it listens is restarted after 30 s, engine/run/health.js)
        emit("state", s="transcribing")
        th.join(timeout=EARLY_WAIT)
        if th.is_alive():
            spec["token"] += 1                  # (main() does it: this one no longer counts, whenever it comes)
    if spec["speech"] == speech_blocks:
        text = spec["text"]
        LAST["other"] = spec.get("other")
    return samples, text


PAUSE_BLOCKS = 4        # 0.32 s without speech, inside a request, is a pause worth reporting; less is the gap between words
# what set the wait that ended a request: the silence setting alone (no early transcript in time), the branch of
# turn_rule below, or the longest a request may be
TURN_RULES = ("silence", "base", "trailing", "opener", "short", "sentence", "patient", "max",
              "short+sure", "sentence+sure", "short+unsure", "sentence+unsure", "patient+sure")


def emit_pauses():
    """The pauses inside the request just recorded, the wait that ended it and the rule that set that wait
    (15 Dec 2026: what the next change to the end-of-speech rules is decided on). Numbers only: never his words."""
    p = LAST.get("pauses")
    if p:
        emit("pauses", **p)


# Only "wait", in whatever words (ears/waits.json). STOP_RE takes them with the word itself in them: "One moment." is said by him as well, and goes the way where the voice is judged
WAITS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "waits.json"), encoding="utf-8"))["only"]


# Words a sentence does not end on: when the early transcript stops on one of these he is still mid-thought
TRAILING = set("""a an the my your his her our their this that these those some any to of for with in on at by from
about into over and or but so because if when while than then like um uh er erm hmm is are was were be been am
can could would should will shall do does did have has had i you we they he she it what which who where how why
just really very more most also not no too through around before after between without under up out kind sort
going gonna wanna trying it's that's there's i'm you're we're they're let's""".split())
# a short piece that opens like the start of a longer thought, with no full stop yet ("So in May" ...: cut off
# there, a person has to start again)
OPENERS = set("so and but because also then plus or well okay ok".split())


# (23 Nov 2026: a rule that ended a single question of up to ten words after 1.1 s was tried and withdrawn the same day.
# On 272 logged requests it helped 15, by 0.75 s each, and exposed 5 two-part requests to being cut at their
# first question mark ("Can you look through my old holiday photos?" ... "Only the ones from Oslo."). The wait after
# his last word is now logged with every request (`waited`), so the next change here is made on data.)


def turn_limit(text, base):
    """Seconds of silence that end the request, given what he has said so far."""
    return turn_rule(text, base)[0]


def turn_sure(limit, rule, p):
    """The wait and its rule, moved by how sure the turn model is that he is done (setting "turnModel": 2). Only a
    sentence his words already show as complete is touched. On his 54 saved requests the model was 0.9 or surer at
    the true end of 51 % and at 20 % of the pauses inside one, and under 0.2 at 44 % of those pauses and 20 % of the
    ends: so it may take a little off a wait and add a little to one, and never decides alone."""
    if p is None or rule not in ("short", "sentence"):
        return limit, rule
    if p >= 0.9:
        return min(limit, 0.7), rule + "+sure"
    if p < 0.2:
        return limit + 0.5, rule + "+unsure"
    return limit, rule


# 22 Dec 2026: the "patient" wait (his words do not read as finished, so up to 3.2 s) was 30 % of his requests and
# half of all the time spent waiting: 2.7 s at the median. Replayed on 306 logged requests: where the turn model was 0.9
# or surer that he was done it was right at 66 % of those ends, and a wait of 1.5 s would have taken about 0.7 s off
# each; 5 requests (1.6 %) had a pause of 1.5 s or more inside them that it was as sure of, and would have been cut
# there (since 14 Dec what he says next is folded into the running turn). The shortest wait that saved most: 1.2 s
# would cut 2.9 %, 1.8 s saves a fifth less. So, unlike turn_sure, this acts in the default setting (turn 1).
PATIENT_SURE, PATIENT_SURE_P = 1.5, 0.9


def turn_patient(limit, rule, p):
    """The patient wait cut to PATIENT_SURE when the turn model is PATIENT_SURE_P or surer that he is done; never
    lengthened, and no other rule touched."""
    if rule != "patient" or p is None or p < PATIENT_SURE_P or limit <= PATIENT_SURE:
        return limit, rule
    return PATIENT_SURE, "patient+sure"


def turn_rule(text, base):
    """turn_limit, and the name of the rule that gave it (15 Dec 2026: reported with each request, see emit_pauses;
    the rules themselves are as they were)."""
    t = text.strip()
    words = re.sub(r"[^\w\s']", " ", t.lower()).split()
    if not words:
        return base, "base"
    n = len(words)
    if t.endswith(("...", "…", ",", "-", "—")) or (words[-1] in TRAILING and t[-1:] not in ".?!"):
        return max(base, 3.0), "trailing"        # trailing off: give him time to finish
    if t[-1:] not in ".?!" and n <= 4 and words[0] in OPENERS:
        return max(base, 3.0), "opener"        # "So in May": the start of what he is about to say
    if t[-1:] in ".?!" and 2 <= n <= 7:
        return min(base, 0.9), "short"        # a short, complete request ("what's the time?"): reply now
    if t[-1:] in ".?!" and 8 <= n <= 20:
        # 14 Dec 2026: a complete sentence of 8 to 20 words. Over 8-14 Dec, 333 requests waited 2.08 s at the median
        # (8-14 words 2.0 s, 15-20 words 2.24 s); in the 60 saved good clips none of the 38 requests of 20 words or
        # fewer had a pause of 0.9 s or more inside it. About 101 requests a week gain 0.8 s; the estimated cost is
        # one extra early cut in 60. The 23 Nov rule above was withdrawn for cutting two-part requests; since 14 Dec
        # something said after an early cut is acknowledged and folded into the running turn (mind/requests.js), so
        # a cut costs a merge, not a lost request.
        return min(base, 1.2), "sentence"
    # Whisper ends almost every sentence with a full stop, so a pause between two sentences is not the end.
    # The longer he has been talking, the more patient: someone explaining something pauses to think.
    return base + min(1.2, n / 25), "patient"


STOP_RE = re.compile(r"(?=.*\b(?:wait|hold|hang)\b)" + WAITS + r"|^\s*(?:(?:no|ok|okay|uh|um|oh|hey|yeah|please)[,.]?\s+){0,2}(?:assistant[,.]?\s+)?(?:stop(?:,? (?:talking|it|that|now|please))?|cancel(?: that)?|never\s?mind|abort|shut up|be quiet|that'?s enough|enough|quiet)\W*(?:assistant\W*)?$", re.I)


HOLDS = re.compile(r"\b(?:wait|hold|hang)\b", re.I)       # (these hold the work; the others end it)
# ...and of those others, which end the talk too. A plain "stop" does not: it is said to him, and what they want instead comes right after it
ENDS = re.compile(r"\b(?:talking|shut up|quiet|enough|never\s?mind|abort)\b|\W(?:thanks|thank you|cheers)\W*$", re.I)


class StopWatcher:
    """Hears short stand-alone utterances (<= 2.5 s) at any time, with no wake word, and reports a stop phrase.
    Only the exact phrases in STOP_RE count, so ordinary speech and Assistant's own voice are ignored.
    14 Dec 2026: the transcription is done on a thread of its own, as BargeWatcher's is. It used to run here, on the
    loop that reads the microphone: in the week of 8-14 Dec the log had 26 "lag" events, each throwing away over 2 s
    of audio, 25 of them on the processor model at rest, where one transcription takes longer than the loop may fall
    behind.
    14 Dec 2026, later (a review of that change): a spoken "stop" could be lost with nothing in the log. Its result was
    only looked at inside feed(), which the loop skips while he speaks, and was thrown away when over 4 s old: a "stop"
    said just as he began a sentence was gone, and that is when it is said. One utterance could wait, so a second one
    replaced a waiting "stop". And the 4 s ran from when it was said, so a busy processor alone could lose it. Now:
    poll() hands over a finished stop and the loop calls it on every turn; up to WAITING utterances wait their turn; a
    stop is never dropped for being late (it is how he is halted: late is better than never). The one stop that is not
    acted on is one from before forget() (a request recorded after it: it would stop the wrong thing). That, an
    utterance pushed out or dropped unlooked-at, and a transcription that failed each leave a "stoplost" event: the
    reason only, never the words. What the loop and the thread share (jobs, results, busy, token) is only touched
    under the lock, which is never held while anything slow happens."""
    WAITING = 4          # utterances that can wait for the one being transcribed; a fifth pushes the oldest out

    def __init__(self):
        self.pre, self.buf, self.active = [], [], False
        self.n = 0
        self.last_speech = 0
        self.speech_blocks = 0
        self.too_long = False
        self.lock = threading.Lock()
        self.jobs, self.results, self.busy, self.token, self.why = [], [], False, 0, "request"
        self.theirs = False      # was the last one poll() gave a "wait" in their voice?
        self.strange = False     # ...or any of them in a voice that is surely somebody else's (a television's)?

    def forget(self, why="request"):
        """A request is being recorded: nothing said before it is reported after it (a late "stop" would stop the
        new request instead of what it was said to). One already being transcribed is still judged by poll(), so
        that a stop dropped here is in the log."""
        with self.lock:
            self.token += 1
            self.why = why
            n, self.jobs = len(self.jobs), []
        self.pre, self.buf, self.active = [], [], False
        if n:
            emit("stoplost", why=why, waiting=n)

    def _run(self):
        while True:
            with self.lock:
                if not self.jobs:
                    self.busy = False
                    return
                buf, token = self.jobs.pop(0)
            try:
                text, err = transcribe(np.concatenate(buf)), None
            except Exception as exc:
                text, err = "", type(exc).__name__
            try:            # ("wait" holds the work he does in silence, and is said to anybody: whose voice it was goes with it)
                why, score = not_theirs(np.concatenate(buf), "one")[:2] if text and STOP_RE.match(text) else ("", None)
                theirs, strange = bool(text and HOLDS.search(text)) and not why, score is not None and score < openconv.STRANGER
            except Exception:
                theirs = strange = False
            with self.lock:
                self.results.append((text, token, err, theirs, strange))

    def poll(self):
        """The stop phrase whose transcription is back, if any. Costs nothing when there is none: the loop calls it
        on every turn, whatever else it is doing."""
        if not self.results:
            return None
        with self.lock:
            done, self.results = self.results, []
            token, why = self.token, self.why
        heard, self.theirs, self.strange = None, False, False
        for text, tok, err, theirs, strange in done:
            if err:
                emit("stoplost", why="error", error=err)
            elif text and STOP_RE.match(text):
                if tok == token:
                    heard, self.theirs, self.strange = heard or text, self.theirs or theirs, strange
                else:
                    emit("stoplost", why=why, stop=True)
        return heard

    def feed(self, vad, chunk):
        self._feed(vad, chunk)
        return self.poll()

    def _wait(self, buf):
        with self.lock:
            self.jobs.append((buf, self.token))
            over = len(self.jobs) > self.WAITING
            if over:
                self.jobs.pop(0)
            start, self.busy = not self.busy, True
        if over:
            emit("stoplost", why="queue")
        if start:
            threading.Thread(target=self._run, daemon=True).start()

    def _feed(self, vad, chunk):
        self.n += 1
        now = self.n
        sp = vad.predict(chunk, frame_size=640) >= SPEECH_THRESHOLD
        if sp:
            if not self.active:
                self.active, self.buf, self.speech_blocks, self.too_long = True, list(self.pre), 0, False
            self.last_speech = now
            self.speech_blocks += 1
        if self.active:
            self.buf.append(chunk)
            if len(self.buf) * BLOCK / RATE > 2.8:      # a sentence, not a command: ignore until it ends
                self.too_long = True
            if not sp and now - self.last_speech > 7:      # ~0.55 s of quiet
                buf, ok = self.buf, (not self.too_long and self.speech_blocks >= 3)
                self.active, self.buf = False, []
                if ok:
                    self._wait(buf)
        else:
            self.pre.append(chunk)
            self.pre = self.pre[-3:]
        return None


NUM_WORDS = set("""zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen
seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion
half quarter point percent degrees o'clock oclock am pm first second third""".split())
FILLER = set("um uh er erm hmm mm ah oh".split())
# Whisper invents these from noise and music; on their own they are never someone talking over Assistant
HALLUCINATED = {"thank you", "thanks", "thank you very much", "thanks for watching", "thank you for watching", "you",
                "bye", "bye bye", "okay", "ok", "so", "the end", "please subscribe", "subtitles by"}
# ...and these video outros, whole: 23 Nov 2026, the log had "I'll see you next time." ruled a cut-in eight times in a day
OUTRO_RE = re.compile(r"^(?:(?:i ?ll|we ?ll|i will|we will) )?see you (?:all |guys )?(?:in the |on the )?next (?:time|video|one|episode)"
                      r"|^thanks? (?:you )?(?:so much |very much )?for watching|^(?:please )?(?:like and )?subscribe")
CUE_WORDS = {"no", "nope", "wait", "stop", "assistant", "actually", "hold", "hang", "not", "wrong", "hey",
             "non", "attends", "attendez", "arrête", "arrete", "pardon", "não", "espera", "para", "nein", "warte"}
# "I am listening", said while he talks: nobody stops for it ("right" is as often written "write")
BACKCHANNEL = set("amen m mm hum mhm mh mmh mmhm mmhmm hm hmm huh uhhuh aha ah oh ooh yeah yep yup right write ok okay wow nice cool ha haha".split())
# ...and of these the ones that are no word: an answer only once he has finished asking
HUMS = BACKCHANNEL - set("yeah yep yup right write ok okay wow nice cool".split())
GONE_ON = 8          # words he may have gone on by since he asked, and "yeah" is still the answer
# Small words Whisper easily gets wrong in his own voice: they never count as evidence on their own
STOP_WORDS = set("""a an the i im ive id ill you your youre we they he she it its is are was were be been am do does did
have has had can could will would should shall may might must to of for with in on at by from about into over and or
but so if then than that this these those there here what which who when where how why our my me us them his her
their as up out off just very also all any some one get got go going""".split())


import languages  # noqa: E402  (app/core: the same guess the voice uses)
guess_lang = languages.guess


def words_of(text):
    return [w.replace("'", "") for w in re.findall(r"[a-z0-9']+", text.lower())]


UNITS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}


def numbers_in(text):
    """The numbers in it by value, in digits or words. Not "one" by itself ("that one"), nor words like "half"."""
    out, n, last = [], None, ""
    ws = words_of(re.sub(r"(?<=\d)[,. ](?=\d{3}\b)", "", text))
    for w in ws + [""]:
        size = 100 if w == "hundred" else 1000 if w == "thousand" else 0
        unit = UNITS.get(w)
        if size:
            n = (n or 1) * size if n is None or n < size else n - n % 100 + (n % 100 or 1) * size
        elif w in TENS:
            if n is not None and not (last in ("hundred", "thousand") or last == "and" and n >= 100):
                out.append(n); n = None
            n = (n or 0) + TENS[w]
        elif unit is not None:
            if n is not None and not (last in ("hundred", "thousand") or last == "and" and n >= 100 or last in TENS and 0 < unit < 10):
                out.append(n); n = None
            n = (n or 0) + unit
        elif w != "and" or n is None:
            if n is not None and not (n == 1 and last == "one"):
                out.append(n)
            n = None
            if w.isdigit():
                out.append(int(w))
        last = w
    return out


def better_whole(first, full, clean_start, clear):
    """Is the whole recording to be sent, not the first look that stopped him? One word too when his voice was taken out and it is
    none of his (clear): not one Whisper invents, nor in place of a stop, nor a piece of what the first look had."""
    one = " ".join(words_of(full))
    if clean_start and lost_its_end(first, full):
        return False
    return len(one.split()) >= 2 or not first or bool(clear and not clean_start and one and one not in HALLUCINATED and not openconv.is_yes(full) and not STOP_RE.match(first) and one not in words_of(first))


def lost_its_end(first, full):
    """Begun before he spoke, the first look had it clean ("Anything I should know?"); over his voice the end of it was
    lost ("Anything I should..."). Then the first look is the better one."""
    a, b = words_of(first), words_of(full)
    return bool(re.search(r"(?:\.\.\.|\u2026)\s*$", full)) and len(a) > len(b) and a[:len(b)] == b


def sound_key(w):
    """Rough sound-alike key (Soundex): "right"/"write", "colour"/"collar" share one, so a word Whisper misspells
    in Assistant's own voice still counts as his."""
    w = re.sub(r"[^a-z]", "", w.lower())
    if not w:
        return ""
    if w.startswith(("wr", "kn", "gn", "ps")):
        w = w[1:]
    # silent and doubled letters: "right"/"write", "phone"/"fone", "check"/"chek"
    w = re.sub(r"gh(?=t|$)", "", w)
    w = w.replace("ph", "f").replace("ck", "k").replace("tch", "ch")
    codes = {**dict.fromkeys("bfpv", "1"), **dict.fromkeys("cgjkqsxz", "2"), **dict.fromkeys("dt", "3"), "l": "4",
             **dict.fromkeys("mn", "5"), "r": "6"}
    out, prev = w[0], codes.get(w[0], "")
    for ch in w[1:]:
        c = codes.get(ch, "")
        if c and c != prev:
            out += c
        if ch not in "hw":
            prev = c
    return (out + "000")[:4]


ECHO_FILE = P.data("echo-scores.json")
ECHO_DEFAULT = 0.55


def load_echo():
    """His own voice's voiceprint scores learnt in earlier runs: without them every restart started from a guess that
    was too low, and his voice through the speakers cut him off (21 Nov 2026)."""
    try:
        v = json.load(open(ECHO_FILE, encoding="utf-8"))
        return [float(x) for x in v if -1 <= float(x) <= 1][-100:]     # (under 0: plainly not them)
    except Exception:
        return []


def save_echo(scores):
    try:
        tmp = ECHO_FILE + ".tmp"
        json.dump([round(x, 3) for x in scores[-100:]], open(tmp, "w", encoding="utf-8"))
        os.replace(tmp, ECHO_FILE)
    except Exception:
        pass


class BargeWatcher:
    """Notices you talking over Assistant. His own voice leaks into the microphone just as loudly as yours, so loudness
    cannot tell you apart, but words can: while he speaks, the last couple of seconds are transcribed about twice a
    second and compared with what he is saying. Words he is not saying himself mean you are talking.
    15 Dec 2026: a "stop" could be lost here with nothing in the log, as in StopWatcher until the day before. The app's
    "speaking 0" and "speaking 1" each call reset(), and a transcription then under way was thrown away when it came
    back: a "stop" said as his sentence ended, which is when it is said. Now what was under way at a reset (or back
    and not yet looked at) is still examined, for a stop and nothing else, by poll(), which the loop calls on every
    turn. An ordinary cut-in from before a reset stays dropped: the reset is what keeps his own echo from cutting him
    off. The one stop not acted on is one from before a request since recorded (forget()), or while words are not
    trusted (bargecool); each leaves a "bargelost" event, the kind and the reason only. A transcription from before
    a reset no longer shares the place of, or frees the turn of, the one after it. What the loop and the threads
    share (result, late, busy, token, era) is only touched under the lock. verdict() is as it was."""
    WINDOW = 31          # 2.5 s of audio
    STEP = 5             # transcribe at most every 0.4 s

    def __init__(self):
        self.said = []   # (time, set of words) for what he has said lately
        self.spoken = []                 # [(when, his line as he said it, whether it asks something)], as far back as said
        self.lang = "en"
        self.tied = False                 # the line he is saying may as well be in another language (languages.tied)
        self.asked = self.works = -99.0   # when they last asked him something; until when he is taken to be at work on it
        self.words_off_until = 0.0        # after a false cut-in: only the voiceprint can cut him off for a while
        self.echo = load_echo()   # voiceprint scores of his own voice through this mic (kept across restarts: same room)
        self.echo_saved = time.monotonic()
        self.since_talk, self.hushed = 0.0, -99.0     # when he began to talk, and when he last stopped (talks())
        self.duck_scores = []     # scores that made him hesitate, until it is clear whether it was you
        self.ducked, self.vain = False, []     # (vain: when he got his voice back and nobody had cut in)
        try:
            import speaker
            self.voice_on = speaker.enrolled()
        except Exception:
            self.voice_on = False
        self.lock = threading.Lock()
        self.late, self.era, self.result, self.result_era, self.token = [], 0, None, 0, 0
        self.expecting = lambda: ()       # the words he told them to say (OpenWatcher.expecting)
        self.sure = None                  # how sure the ears were of the words in self.result (SURE)
        self.reset()

    def reset(self):
        if self.ducked:
            vain = self.vain
            self.set_duck(False)
            self.vain = vain             # (he had finished, or it was them: not for nothing)
        self.buf, self.vad = [], []
        with self.lock:
            if self.result is not None:       # back, not yet looked at: it may be the "stop" that ended his sentence
                self.late.append((self.result[0], self.result_era, self.result[3]))
            self.busy, self.result = False, None
            self.token += 1
        self.since, self.n = 0, 0
        self.pending, self.pending_at, self.checks = set(), 0, 0
        self.before = []             # what they had said as he began to speak
        self.last_text = []          # what the last look read
        self.last_new = set()        # the words that were not his at the last look
        self.vbusy, self.vresult, self.vlast, self.vhits, self.duck_at = False, None, 0, 0, 0
        self.voiced_until = self.near_until = 0
        self.dip_ready, self.dip_from = True, -99
        self.burst = self.no_burst()
        self.begun, self.whole, self.again, self.how = [], None, False, (False, False)
        if getattr(self, "echo", None):
            save_echo(self.echo)

    def carry(self, blocks, adding=False, just=False):
        """He starts to talk while they are in the middle of a sentence: `blocks`, what they had said by then. The reset at his
        first word threw it away, and of a question only its last words were left, or nothing. It was recorded before he made a
        sound, so no word of it can be his: in their voice, it is a cut-in. Not one word alone ("okay", "thanks" while he was
        thinking), nor what is plainly for somebody else in the room."""
        if not blocks or not self.voice_on or whisper is None:
            return
        self.begun, self.how = list(blocks), (adding, just)
        with self.lock:
            token = self.token
        threading.Thread(target=self._begun, args=(np.concatenate(blocks), token), daemon=True).start()

    def _begun(self, snap, token, whole=False):
        """whole: a second look, once they have finished, at a beginning that was theirs and said too little (\"No, the\")."""
        s, bar = 0.0, 0.45 if self.how[1] else self.VOICE_FIRM         # (just asked: the bar of the open conversation, which is what this is)
        try:
            import speaker
            s = speaker.score(snap)
            text = transcribe(snap, fast=True) if s >= bar else ""
        except Exception:
            text = ""
        with self.lock:
            if token == self.token:
                if not whole:
                    self.before = list(snap.reshape(-1, BLOCK)) if s >= bar else []      # (theirs: kept for so_far(), whatever the words)
                ws = words_of(text)
                # (said to him, by the rule for words without his name; and never a yes: it is older than any question he asks now)
                asks = re.sub(r"[\s.,\u2026-]+$", "", text)
                adding, just = self.how
                ok = just and " ".join(ws) not in HALLUCINATED and openconv.to_him(text, 1) or (sum(w not in FILLER for w in ws) >= 2 and " ".join(ws) not in HALLUCINATED and not openconv.is_yes(text)
                      and any(openconv.meant(t, self.lang, adding=adding)[0] for t in (text, asks + "?")))
                rest = " ".join(ws[1:] if ws[:1] in (["no"], ["know"]) else ws)          # ("no" is what they had begun; is the rest his?)
                if whole and (self.all_his(rest, True) or self.mostly_his(rest) if just else sum(w not in FILLER and not self.known(w) for w in ws) < 2):
                    # (his own line is in it by now; not when they began with a request he is not saying: "Remove the garden lamp" over a line about the garden)
                    ok = ok and bool(openconv.REQUEST.match(text)) and any(w not in FILLER and not self.known(w) for w in ws[:2])
                self.whole = text if ok or self.verdict(text)[0] == "stop" else ""
                emit("begun", ms=round(len(snap) / 16), voice=round(float(s), 2), words=len(ws), took=bool(self.whole), again=whole)

    def just(self):
        now = time.monotonic()
        return now - self.asked < openconv.JUST_SECS or now < self.works

    def is_them(self, blocks, bar=0.45):
        try:
            import speaker
            return speaker.score(np.concatenate(blocks)) >= bar
        except Exception:
            return False

    def over_his_end(self):
        """What they are saying as he ends, from where they began. The reset at his last word threw it away, and the
        follow-up began in the middle of their sentence. Whose voice it is, is judged there as ever: so nothing before
        one is enrolled, nor while his own voice is still in the microphone (it could be the end of his own line)."""
        # (just after they asked him something, also what they had finished a second before he did: too short for a cut-in)
        lately = 15 if self.just() else 5
        last = next((i for i in range(len(self.vad) - 1, -1, -1) if self.vad[i]), -99)
        if not self.voice_on or not cancelling() or len(self.vad) - last > lately:
            return []
        first = last
        for i in range(last, -1, -1):
            if self.vad[i]:
                first = i
            elif first - i > 5:
                break
        return self.buf[max(0, first - 2):]

    def forget(self):
        """A request is being recorded: a "stop" said before it is not reported after it (it would stop the wrong
        thing). poll() still judges it, so that it is in the log."""
        with self.lock:
            self.era += 1

    def poll(self):
        """The stop phrase in a transcription that a reset() overtook, if there is one. Only a stop: any other
        verdict on it stays dropped. Costs nothing when there is none."""
        if not self.late:
            return None
        with self.lock:
            done, self.late = self.late, []
            era = self.era
        heard = None
        for text, was, clipped in done:
            if not text or self.verdict(text, clipped)[0] != "stop":
                continue
            if was != era:
                emit("bargelost", kind="stop", why="request")
            elif time.monotonic() < self.words_off_until:
                emit("bargelost", kind="stop", why="cool")
            else:
                heard = heard or self.strip_echo(text) or text
        return heard

    def talks(self, on):
        """He begins or stops. A short gap is still the same reply: its lines stay his to the end."""
        now = time.monotonic()
        if on and now - self.hushed > 5:
            self.since_talk = now
        if not on:
            self.hushed = now
        self.said = self.lately(now)

    def asked_by(self, since=GONE_ON):
        """Has he come to a question of his, with no more than so many words after it? Not one that is still to come (his lines are known
        before they are heard), nor one further back: a question read out of a mail made a hum stop him."""
        now, end, lines = time.monotonic(), 0.0, []
        for at, line, q in list(self.spoken):
            start = max(at, end)
            end = start + len(line.split()) / 3.5              # (words a second, about: no more is known of where he is)
            lines.append((start, len(line.split()), q))
        for start, n, q in reversed(lines):
            if q:
                return since >= q[1] and now >= start + q[0] / 3.5
            since -= n
            if since < 0:
                break
        return False

    def listening(self, ws):
        """Only the sounds of somebody listening? "Yeah" may answer a question he has just put, a hum only once he has finished."""
        return all(w in BACKCHANNEL for w in ws) and not (self.asked_by(0) or not set(ws) <= HUMS and self.asked_by())

    def his_words(self, ws):
        """These words, in this order, are a piece of a line of his."""
        return any(f" {' '.join(ws)} " in f" {line} " for _at, line, _q in self.spoken)

    def lately(self, now, said=None):
        """His lines of the last 30 s and all of the reply he is in (a line is told before its sound starts). It was 90 s:
        an answer on the same subject was then mostly "his" words, and did not stop him. Nothing from before their last request:
        that line was over or cut off and cannot be in the microphone (3 s: one told just as they were being heard)."""
        return [s for s in (self.said if said is None else said) if (now - s[0] < 30 or s[0] >= self.since_talk - 10) and s[0] >= self.asked - 3]

    @staticmethod
    def question(text):
        """(how many words stand before the last question in it, how many behind it), or None"""
        m = re.match(r"(.*)\?(.*)$", text, re.S)
        return (len(words_of(re.match(r"(?:.*[.!?:]\s)?", m[1], re.S)[0])), len(words_of(m[2]))) if m else None

    def saying(self, text):
        now = time.monotonic()
        ws = words_of(text)
        # His words, the pairs of words he runs together ("Robin is" heard as "robins") and how they sound
        allw = set(ws) | {a + b for a, b in zip(ws, ws[1:])}
        keys = {sound_key(w) for w in allw if len(w) >= 3}
        self.said = self.lately(now) + [(now, allw, keys)]
        self.spoken = self.lately(now, self.spoken) + [(now, " ".join(ws), self.question(text))]
        self.lang = languages.of_line(text)   # transcribe the mic in the language he is speaking (his stock lines too)
        self.tied = self.lang == "en" and languages.tied(text)

    def known(self, w):
        for _, ws, _k in self.said:
            if w in ws:
                return True
        if w in CUE_WORDS:
            return False     # "wait" sounds like "with": cue words only ever match exactly
        if len(w) >= 4:
            k = sound_key(w)
            if any(k in keys for _, _w, keys in self.said):
                return True
        if len(w) >= 4:      # "colour"/"color", "Kokoro said it slightly differently": close enough is his
            import difflib
            for _, ws, _k in self.said:
                if difflib.get_close_matches(w, ws, n=1, cutoff=0.75):
                    return True
        return False

    def verdict(self, text, clipped_start=False, voiced=False):
        """'stop', 'barge' or None for a transcript of the microphone while he talks. Words cut off at the edges of
        the audio window are not trusted ("Done, I've" heard as "Don't I..."), nor are small words on their own."""
        t = text.strip()
        ws = words_of(t)
        if not ws or " ".join(ws) in HALLUCINATED or OUTRO_RE.match(" ".join(ws)):
            return None, []
        last = re.split(r"(?<=[.!?])\s+", t)[-1]
        for part in (t, last):          # "stop" alone, or "...the list. Wait."
            if STOP_RE.match(part):
                pw = words_of(part)
                return ("stop", pw) if any(not self.known(w) for w in pw) else (None, [])
        if re.search(r"(\.\.\.|…|-)\s*$", t):
            ws = ws[:-1]              # trailing off mid-word: the last word is a guess
        if clipped_start and ws and ws[0] not in CUE_WORDS:
            ws = ws[1:]               # the window began mid-word
        content = [w for w in ws if w not in NUM_WORDS and w not in FILLER and not w.isdigit()]
        foreign = [w for w in content if not self.known(w)]
        # (their voice, for sure, and a whole sentence in an order he never said: "Okay, go on with the story." over the story)
        if self.vhits >= 3 and len(ws) >= 5 and any(w not in STOP_WORDS and w not in BACKCHANNEL for w in content) and not any(self.his_words(ws[i:i + 3]) for i in range(len(ws) - 2)):
            return "barge!", foreign or content
        if not foreign or self.listening(foreign):
            return None, foreign
        strong = [w for w in foreign if w not in STOP_WORDS and len(w) >= 3]
        clause_cue = any(w in CUE_WORDS for w in foreign if re.search(r"(?:^|[.,!?;:\-—]\s*)" + re.escape(w) + r"\b", t.lower()))
        if clause_cue and len(foreign) >= 2:
            return "barge!", foreign        # "..., wait, which one?" / "No, I meant...": clear at once
        if len(strong) >= 2 and len(foreign) >= 0.5 * len(content):
            return "barge", foreign
        if len(content) >= 3 and len(foreign) >= 0.8 * len(content) and strong:
            return "barge", foreign         # nothing in it is what he is saying
        if voiced and len(foreign) >= 0.5 * len(content) and any(not self.near(w) for w in strong):
            return "barge!", foreign        # it sounded like you a moment ago, and these are not his words
        return None, foreign

    # Measured on 40 short clips of a made-up voice (1 Jan 2027): hums written down as some word scored -0.73 to -1.0, real single
    # words -0.47 to -0.70, two words down to -0.76. "Amen" and "M.M. Hum" are hums too near a real word to tell by that: in BACKCHANNEL.
    FAINT = -0.8

    def faint(self, text):
        """One word, and the ears are not sure of it: as often a hum (it has no spelling) as a word of theirs. That alone does not cost him
        his sentence. He has lowered his voice by then, and a second word stops him, the same one again too. Never an objection, a request
        with its verb, a question, a number, his name, an answer, or a word he told them to say."""
        ws = [w for w in words_of(text) if len(w) > 1 and w not in FILLER and w not in BACKCHANNEL]
        return (self.sure is not None and self.sure < self.FAINT and len(ws) < 2 and not set(ws) & CUE_WORDS and not self.asked_by() and "?" not in text
                and not numbers_in(text) and not openconv.REQUEST.match(text) and not wakename.addressed(text)[0] and not openconv.expected(text, self.expecting()))

    def acted(self, kind):
        """The verdict that is acted on: in other languages his own voice is misheard too easily, so there only a cue
        word ("barge!"), "stop" or the voiceprint can cut him off. The same for a line that is English only by a tie
        (26 Dec 2026, a week of logs: a five-word line of his in another language held two words that are English too, was
        listened to as English, and his own voice came back as English words that cut him off)."""
        return None if kind == "barge" and (self.lang != "en" or self.tied) else kind

    def theirs(self):
        """May words alone cut him off now? Only when a voice near theirs was heard in the last two seconds, at the
        bar that makes him hesitate (voice_hit), not the firm one: talking over a video they scored 0.44 to 0.51.
        26 Dec 2026, a week of logs: of five cut-ins, four were other people or the television, three of them talk
        in another language written down as English words. Two transcriptions with new words were enough, whoever
        spoke, and none of the four had a voice near theirs. Without a voiceprint the words decide, as before."""
        return not self.voice_on or self.n <= self.near_until

    def near(self, w):
        """A near miss of one of his words ("god" for "got"): his voice misheard, not a new word."""
        import difflib
        return any(difflib.get_close_matches(w, ws, n=1, cutoff=0.6) for _, ws, _k in self.said)

    def new_number(self, text):
        """A few words with a number in them that he has not said: "40 euros" is his "forty euros"."""
        # (his lines are known before they are heard: "Ten." over "Eight minutes." was dropped for the "quarter to ten" that came after. No
        # voice of his says five words a second. Each line from its own beginning: "On it." seven seconds before let all of the next one count)
        said, end, now = set(), 0.0, time.monotonic()
        for at, line, _q in self.spoken:
            ws, start = line.split(), max(at, end)
            said |= set(numbers_in(" ".join(ws[:max(0, int((now - start) * 5) + 3)])))
            end = start + len(ws) / 5
        return len(words_of(text)) <= 6 and any(n not in said for n in numbers_in(text))

    def all_his(self, text, sure=False):
        """Is everything in this transcript something he said himself (his voice coming back through the mic)? sure: it is
        surely their voice, so a word that only sounds like one of his is not his."""
        if sure and cancelling():
            # his voice is taken out, and this one is theirs: his only when it is a piece of his line, word for word
            # ("And what about a book?" was dropped because he had just said "book"), and never a word or two ("Stop.", "Which one?")
            return len(words_of(text)) >= 3 and self.his_words(words_of(text))
        content = [w for w in words_of(text) if w not in FILLER and w not in STOP_WORDS and w not in NUM_WORDS and not w.isdigit()]
        return bool(content) and all(any(w in ws for _, ws, _k in self.said) if sure else self.known(w) for w in content)

    def mostly_his(self, text):
        """Most of it is his own words, misheard ("I'll show you she is Marino Kardigan" while he read out the Merino
        cardigan): his voice coming back, unless it calls him (a cue word that is not his)."""
        ws = [w for w in words_of(text) if w not in FILLER]
        if any(w in CUE_WORDS and not self.known(w) for w in ws):
            return False
        content = [w for w in ws if w not in STOP_WORDS and w not in NUM_WORDS and not w.isdigit()]
        return len(content) >= 2 and sum(self.known(w) for w in content) >= 0.6 * len(content)

    def strip_echo(self, text):
        """Drop his own words from the start of what was recorded (the audio from just before you cut in):
        whole leading clauses that are mostly his, then any of his words left right before yours."""
        if cancelling():
            # his voice is taken out of the microphone: what is left of it is a piece of his line, word for word. One word
            # he used too is theirs ("How long did it take?" lost its "how")
            parts = text.split()
            ws = [" ".join(words_of(p)) for p in parts]
            i = next((k for k in range(min(len(ws) - 1, 12), 2, -1) if self.his_words(ws[:k])), 0)
            return " ".join(parts[i:])
        clauses = re.split(r"(?<=[.!?,;])\s+", text.strip())
        while len(clauses) > 1:
            cw = [w for w in words_of(clauses[0]) if w not in FILLER]
            if any(w in CUE_WORDS and not self.known(w) for w in cw):
                break
            content = [w for w in cw if w not in STOP_WORDS and w not in NUM_WORDS] or cw
            if content and sum(not self.known(w) for w in content) >= 0.5 * len(content):
                break
            clauses = clauses[1:]
        text = " ".join(clauses)
        parts = text.split()
        i = 0
        while i < len(parts) and i < 10:
            w = words_of(parts[i])
            if not w or (w[0] not in CUE_WORDS and self.known(w[0])):
                i += 1
            else:
                break
        rest = " ".join(parts[i:]).strip()
        return rest if len(words_of(rest)) >= 1 else text

    # ---- your voice: the fast path. Speech that sounds like the enrolled owner cuts him off within ~half a second,
    # whatever the words; anyone else (the TV, a guest, his own voice) does not match the voiceprint. ----
    VOICE_FIRM = 0.50     # never trigger below this, whatever the room (other voices peak ~0.46, his own ~0.37)
    VOICE_EVERY = 3       # check every 0.24 s while there is speech

    def echo_base(self):
        """How much his own voice, as this microphone hears it in this room, resembles yours (learnt as he talks).
        With nothing learnt yet the guess is cautious: through speakers his voice scores 0.5-0.6 against yours.
        With his voice taken out of the microphone there is nothing to learn: what scored high was the person, not
        loud enough yet, and each failed try raised the bar for the next. Then the bars stay at 0.42 and 0.50."""
        if cancelling():
            return 0.30
        if len(self.echo) < 5:
            return ECHO_DEFAULT
        return max(0.30, float(np.percentile(self.echo, 90)))

    def remember_echo(self, scores):
        if cancelling():
            return
        self.echo = (self.echo + list(scores))[-100:]
        if time.monotonic() - self.echo_saved > 30:
            self.echo_saved = time.monotonic()
            save_echo(self.echo)

    def set_duck(self, on, learn=False):
        if on:
            self.duck_at = self.n
        elif self.ducked and learn and self.duck_scores:
            # he hesitated and nobody cut in: those scores were his own voice, so the bar moves above them
            self.remember_echo(self.duck_scores)
        if not on:
            self.duck_scores = []
        if on != self.ducked:
            self.ducked = on
            # He waits in the middle of the word, as a person does: at a third of his voice he still covered a normal one.
            # Twice for nothing within half a minute (a television, others talking): then he only lowers it.
            now = time.monotonic()
            self.vain = [t for t in self.vain if now - t < 30] + ([now] if not on and not self.burst["stopped"] else [])
            emit("duck", on=on, **({"wait": True} if on and cancelling() and len(self.vain) < 2 else {}))
            if not on and not self.burst["stopped"]:       # (a stop is told at once: feed())
                self.tell_burst()

    # One line in the log for each time he lowered his voice, and for each stop: numbers only. A try that led nowhere left nothing.
    @staticmethod
    def no_burst():
        return {"first": 0, "speech": 0, "voice": None, "looks": 0, "empty": 0, "his": 0, "new": 0, "stopped": 0}

    def tell_burst(self):
        b, ms = self.burst, BLOCK * 1000 // RATE
        emit("bargetry", speech_ms=b["speech"] * ms, voice=b["voice"], looks=b["looks"], empty=b["empty"], his=b["his"], new=b["new"],
             stopped=b["stopped"], **({"stop_ms": (self.n - b["first"] + 1) * ms} if b["stopped"] and b["first"] else {}))
        self.burst = {**self.no_burst(), "first": b["first"], "stopped": b["stopped"]}     # (the time to a stop counts from where they began)

    def voice_hit(self, s):
        self.burst["voice"] = round(max(s, self.burst["voice"] if self.burst["voice"] is not None else -1.0), 2)
        base = self.echo_base()
        if s >= max(self.VOICE_FIRM, base + 0.12):
            self.vhits += 1
        else:
            self.vhits = 0
        if s >= max(0.42, base + 0.06):
            self.near_until = self.n + 25    # (for words that are weak evidence alone: theirs())
            self.set_duck(True)          # maybe you: he hesitates (drops his voice) while it is confirmed
            self.duck_scores.append(s)
            emit("bargevoice", score=round(s, 2), base=round(base, 2), hits=self.vhits)
        else:
            self.remember_echo([s])
        if self.vhits >= 2:
            self.voiced_until = self.n + 25   # sounds like you: for the next ~2 s, one word he is not saying is enough
            self.set_duck(True)
        return False

    def _vrun(self, snap, token):
        try:
            import speaker
            s = speaker.score(snap)
        except Exception:
            s = 0.0
        finally:
            self.vbusy = False
        self.vresult = (s, token)

    DIP_HOLD = 31        # blocks (2.5 s) he keeps his voice down for speech nobody has judged yet

    def feed(self, vad, chunk):
        """Returns ('stop'|'barge', text, preroll) when you cut in, else None."""
        hit = self._look(vad, chunk)
        if hit:
            self.burst["stopped"] = 1
            self.tell_burst()        # (also when he had his full voice back by then: it was logged as a try that failed)
        return hit

    def dip(self):
        """He falls quiet (set_duck) as soon as there is speech over his voice, before knowing whose: at full voice he covered the very
        words and the voice he had to judge. It stops nothing by itself. Once for one stretch of speech: a
        television that never pauses makes one dip, one that pauses for 0.7 s makes the next. After half a second of his own, not the whole one
        words wait for: a dip judges nothing, and people do begin in a pause between two of his lines."""
        if not any(self.vad[-8:]):
            self.dip_ready = True
            if not self.ducked:
                self.burst = self.no_burst()
        if self.vad[-1]:
            self.burst["speech"] += 1
            self.burst["first"] = self.burst["first"] or self.n
        if self.voice_on and self.dip_ready and not self.ducked and self.n > 6 and sum(self.vad[-8:]) >= 4 and cancelling():
            self.set_duck(True)
            self.dip_ready, self.dip_from, self.duck_at = False, self.n, -99
        held = self.n - self.dip_from <= self.DIP_HOLD and any(self.vad[-5:])
        if self.ducked and self.n - self.duck_at > 15 and not held:
            self.set_duck(False, learn=True)   # nothing confirmed it within ~1.2 s: his own voice; carry on at full voice

    def so_far(self):
        """What they have said so far (~1.5 s before the look that heard them), to this very moment: they talk on while it is
        read, and that piece was lost ("So do I need a jacket?" arrived as "So do I need a ticket?")."""
        said = self.buf[-19 - self.since:]
        return self.before + said if len(said) == self.n else said          # (begun before he spoke: "Cancel it, we're ordering pizza" lost its start)

    def _look(self, vad, chunk):
        self.buf.append(chunk)
        self.vad.append(vad.predict(chunk, frame_size=640) >= SPEECH_THRESHOLD)
        self.buf, self.vad = self.buf[-self.WINDOW:], self.vad[-self.WINDOW:]
        self.since += 1
        self.n += 1
        if self.begun:
            self.begun.append(chunk)
            if self.whole is not None:
                if self.whole:
                    return "stop" if self.verdict(self.whole)[0] == "stop" else "barge", self.whole, self.begun
                if not (self.before or self.how[1]) or self.again or not cancelling() and self.n > 12 or self.n > 40:
                    self.begun = []      # not them, or no words in it: as if nothing had been said
                elif self.n > 4 and cancelling() and not any(self.vad[-5:]):          # (his voice is taken out from a moment after he begins, not from the first)
                    self.again, self.whole = True, None
                    threading.Thread(target=self._begun, args=(np.concatenate(self.begun), self.token, True), daemon=True).start()
        if self.vresult is not None:
            s, token = self.vresult
            self.vresult = None
            if token == self.token and self.voice_hit(s):
                return "barge", "", list(self.buf)
        if (self.voice_on and not self.vbusy and self.n > 12 and self.n - self.vlast >= self.VOICE_EVERY
                and sum(self.vad[-8:]) >= 4):
            self.vbusy, self.vlast = True, self.n
            threading.Thread(target=self._vrun, args=(np.concatenate(self.buf[-15:]), self.token), daemon=True).start()
        self.dip()
        if self.result is not None:
            with self.lock:
                text, token, buf, clipped = self.result
                self.result = None
            sure = self.n <= self.voiced_until and self.vhits >= 2          # (and their voice at the last look too: not his, or the TV's, just after it)
            if time.monotonic() < self.words_off_until and not sure and not (self.n <= self.near_until and STOP_RE.match(text)):
                text = ""                # (after a cut-in that was not theirs only their own voice counts for a while: here it is)
            if token == self.token:
                self.burst["looks"] += 1
                self.burst["empty"] += not text
            if token == self.token and text:
                voiced = self.n <= self.voiced_until
                kind, foreign = self.verdict(text, clipped, voiced)
                self.burst["his"] += not foreign
                self.burst["new"] = max(self.burst["new"], len(foreign))
                kind = self.acted(kind)
                # Surely their voice, and the same word that is not his in two looks running: a short sentence has no more new
                # words to give at the second look ("And I hate fish." was heard three times, and let go). A word that only sounds
                # like one of his ("cold", he said "cloud") is theirs then: in their voice it is no mishearing of his.
                fresh = {w for w in words_of(text) if len(w) >= 3 and w not in STOP_WORDS and w not in FILLER and not self.listening([w]) and not any(w in ws for _, ws, _k in self.said)}
                if kind in (None, "barge") and sure and fresh & self.last_new:
                    kind = "barge!"
                # ("Got it, then what?" is all small words, and was heard three times: as said twice, in their voice, it is theirs)
                new = [w for w in foreign if w not in BACKCHANNEL]
                if kind in (None, "barge") and sure and new and len(words_of(text)) >= 2 and words_of(text) == self.last_text:
                    kind = "barge!"
                # ("No, at one." over his first line: small words, a number and a no, three times heard and let go. They have only just asked)
                # (in the first second of his line their voice was asked about once at most: now, then; with his own taken out, or it could be his)
                if (kind in (None, "barge") and foreign and self.just() and openconv.to_him(text) and not self.all_his(text, True)
                        and (sure or self.voice_on and cancelling() and self.is_them(buf))):
                    kind = "barge!"
                # ("Drop the plumber one." over "the plumber, then the letter": every word had been in a line of his within the half minute.
                # Surely their voice, his own taken out, a whole request or question, and not a piece of his line word for word)
                if kind in (None, "barge") and sure and cancelling() and len(words_of(text)) >= 3 and openconv.meant(text, self.lang)[0] and not self.all_his(text, True):
                    kind = "barge!"
                # ("Forty-five." over "forty euros": no number was ever a word of theirs. In their voice, his own taken out, one he has not said is)
                # ("Seventy." is over before their voice was asked about twice: asked once more, of all that was heard)
                if kind in (None, "barge") and cancelling() and time.monotonic() - self.asked < 20 and self.new_number(text) and (sure or self.voice_on and self.is_them(buf)):
                    kind = "barge!"
                # ("At ten." right after they asked, the same at two looks and nothing of his: half a second of a voice scores little)
                if (kind in (None, "barge") and (foreign or self.new_number(text)) and cancelling() and self.voice_on and self.just() and words_of(text) == self.last_text and len(self.last_text) <= 3
                        and openconv.to_him(text, 1) and not self.all_his(text) and self.is_them(buf, CFG["speaker"] * 0.7)):
                    kind = "barge!"
                # ("At six." heard as "At 6," and then "Add 6.": a bare number he has not said, twice the same one, seconds after they asked: so little
                # voice that theirs may score a quarter)
                if (kind in (None, "barge") and cancelling() and self.voice_on and time.monotonic() - self.asked < openconv.JUST_SECS and len(words_of(text)) <= 2
                        and self.new_number(text) and numbers_in(text) == numbers_in(" ".join(self.last_text)) and self.is_them(buf, 0.25)):
                    kind = "barge!"
                if kind == "barge!" and self.faint(text):
                    kind = None
                self.last_new, self.last_text = fresh, words_of(text)
                if kind and voiced:
                    self.duck_scores = []    # it was you: those scores are not his echo
                if foreign or kind:      # the verdict acted on (22 Nov: the log showed "barge" for ones then dropped)
                    emit("bargecheck", text=text[:120], foreign=foreign[:8], verdict=kind, lang=self.lang, **({} if self.sure is None else {"sure": round(self.sure, 2)}))
                self.checks += 1
                if kind == "stop":
                    return kind, self.strip_echo(text), buf
                if kind == "barge!":
                    return "barge", self.strip_echo(text), buf
                if kind == "barge":
                    # Weaker evidence needs a second check (within the next two) with new words: a real
                    # interruption keeps going, a one-off mishearing of his own voice does not
                    if self.pending and self.checks - self.pending_at <= 2 and set(foreign) - self.pending:
                        if self.theirs():
                            return kind, self.strip_echo(text), buf
                        emit("bargelost", kind="barge", why="voice")     # (the kind and the reason only, as for a stop)
                    self.pending, self.pending_at = set(foreign), self.checks
                    self.set_duck(True)
        # Not in his first second: nobody cuts in that fast, and that is where his own first word is clipped
        # (a "Stop." is over in a third of a second, too short for that: it is looked at as soon as it ends)
        brief = 3 <= sum(self.vad[-12:]) < 5 and not any(self.vad[-2:]) and cancelling()
        if not self.busy and self.n > 12 and self.since >= self.STEP and whisper is not None and (brief or sum(self.vad[-12:]) >= 5):
            with self.lock:
                self.busy, token, era = True, self.token, self.era
            self.since, snap = 0, list(self.buf)
            clipped = len(snap) == self.WINDOW and self.vad[0]
            threading.Thread(target=self._run, args=(snap, token, clipped, era), daemon=True).start()
        return None

    def _run(self, snap, token, clipped, era=0):
        SURE.of = None
        try:
            text = transcribe(np.concatenate(snap), self.lang, fast=True)
        except Exception:
            text = ""
        with self.lock:
            if token == self.token:
                self.sure = SURE.of
                self.busy, self.result, self.result_era = False, (text, token, snap, clipped), era
            elif text:
                self.late.append((text, era, clipped))     # overtaken by a reset: poll() looks for a stop in it


def main():
    global SPEAKING, LAST_SPEAKER_SCORE, LAST_IGNORED, BOOST, ASLEEP, SOUND
    start_echo()
    threading.Thread(target=read_commands, daemon=True).start()
    threading.Thread(target=load_whisper, daemon=True).start()
    threading.Thread(target=device_watch, daemon=True).start()
    threading.Thread(target=sleep_watch, daemon=True).start()
    # (18 Dec 2026: the wake word was one ready-made model for one name. Which engine listens is now chosen by the
    # name the person gave the assistant: ears/wakeengine.py, where what was measured is written.)
    wake_notes = []
    try:
        wake = wakeengine.make(log=wake_notes.append)
        vad = VAD()
    except Exception as exc:
        # a fresh install: the wake word package ships without its models (23 Nov 2026: found by reading its file
        # list; on the PC this was built on they had been fetched by hand). Fetched once, from the package's own list.
        emit("error", message=f"the wake word models are missing ({str(exc)[:80]}): downloading them once")
        import openwakeword.utils
        openwakeword.utils.download_models([wakeengine.FALLBACK])
        wake = wakeengine.make(log=wake_notes.append)
        vad = VAD()
    emit("wakeword", engine=wake.kind, said=wakeengine.said(), note="; ".join(wake_notes)[:200])
    watcher = StopWatcher()
    talk = openconv.OpenWatcher(emit, not_theirs, transcribe, mic_user)
    talk_vad, talk_deaf = None, 0        # (a detector of its own: it remembers what it heard, and the others feed theirs)
    barge = BargeWatcher()
    barge.expecting = talk.expecting

    def asked_now(text):
        """They have just said this to him: what follows it in the next seconds belongs to it. After a stop too ("Stop.", "Just the first one."),
        but not one that ends the talk, nor with somebody else about: what comes then may be for them."""
        bare = re.sub(r"\W+(?:thanks|thank you|cheers)\W*$", "", text, flags=re.I)
        cut = bool(STOP_RE.match(bare)); stop = cut and not HOLDS.search(bare)
        over = stop and bool(ENDS.search(text) or talk.company()) or not cut and openconv.waits(text)      # ("Hang on, the phone": what comes next is for the caller)
        talk.cut = cut and not over
        talk.spoke = float("-inf") if over else talk.spoke
        talk.asked = barge.asked = float("-inf") if over else time.monotonic()
        if stop or over:
            talk.works = barge.works = float("-inf")

    def stopped(text):
        """theirs: a "wait" in their own voice, with nobody else heard in the last minutes: it is said to him (ears/ear.js)."""
        emit("stop", text=text, **({"theirs": True} if watcher.theirs and not talk.company() else {}))
        if not watcher.strange:          # (it stops him whoever says it; what they say next is no more for him than before when it was not them)
            asked_now(text)

    paused = False
    # "stop" with no wake word is listened for only while there is something of his to stop (the app says so:
    # "stopwatch 1|0"). 24 Nov 2026: with nothing running, every short sentence in the room (a television all evening)
    # was still transcribed on the graphics card to see whether it said "stop". Until the app says otherwise: on.
    stop_on = True
    while not open_mic():       # no microphone yet: keep trying instead of exiting
        time.sleep(5)
    emit("state", s="standby")
    ticks = 0
    best_score = best_level = 0.0
    speaking_now, BARGE = False, True
    recent, wakebuf, namebuf = [], [], []    # (namebuf: longer, for the words before a name: ears/wakename.py)
    barge_text, clean_start = None, False
    # the bare name (16 Dec 2026): a near miss of the wake word is transcribed and woken on when it calls him by name
    name = {"cand": None, "job": None, "last": 0.0, "score": 0.0, "pre": None, "at": 0, "from": 0, "alone": 0.0}
    follow_wait = None
    # 26 Dec 2026, a week of logs: he asked a question, their short answer read under the voice bar (0.13 to 0.31 of
    # 0.32) and was dropped without a sound; five or six times they said the wake word and began again. In the
    # listening opened for an answer to his question ("listen 20"), words refused for their voice now get the low
    # note and the listening opens once more, for as long (`retried`: once, never a third time). Only there: what
    # is said in the room after an ordinary reply still gets no sound from him, nor while they dictate ("listen
    # dictation 20", mind/dictation.js: that listening opens again by itself, and would sound at every other voice).
    # And only for a short clip under the bar (REFUSED_SHORT): the PC's own sound, or a long stretch that is not
    # their voice, is the room or the television, and a second listening would give it a second go at the answer.
    retried = False
    gap = None                               # what the microphone heard in the ten seconds since he stopped speaking (said_in_the_gap)
    gap_his = HIS_TAIL                       # ...and how many blocks of it are still his
    name_pre = None
    enroll_until, enroll_buf = 0.0, []       # learning his voice: what he reads aloud, never Assistant's own voice
    while True:
        chunk = get_chunk()
        trigger = None
        name_pre = None          # (set and used within one turn: never left over for a later wake)
        if audio.qsize() > 25:      # over 2 s behind: we can't keep up, say so and catch up
            emit("lag", blocks=audio.qsize())
            drain()
        if gap is not None:
            gap = gap + [chunk] if len(gap) < 125 else None       # (later than that, it was not said to him)
        try:
            cmd = commands.get_nowait()
            if cmd == "pause":
                paused = True
                emit("state", s="paused")
            elif cmd == "resume":
                paused = False
                wake.reset()
                emit("state", s="standby")
            elif cmd == "listen key":
                # the talk key: he pressed it, so stop treating the moment as Assistant's (the "speaking 0" for the line
                # that was just hushed arrives a quarter second later) and listen as after a wake word in his voice
                SPEAKING = speaking_now = False
                barge.reset()
                trigger, follow_wait = "key", None
            elif cmd == "listen" or cmd.startswith("listen "):
                if cmd == "listen now":      # their click: what they said before it was not for him
                    gap = None
                if not SPEAKING:
                    trigger = "followup"
                    try:      # "listen 12": he asked a question, so wait longer for the answer
                        follow_wait = float(cmd.split()[-1]) if " " in cmd else None
                    except ValueError:
                        follow_wait = None
                    retried = len(cmd.split()) > 2     # (the loop's own "listen again 20", below: the second listening for one answer; or dictation's)
            elif cmd.startswith("speaking "):
                SPEAKING = speaking_now = cmd.endswith("1")
                over = [] if speaking_now else barge.over_his_end()
                begun = talk.begun() if speaking_now else []
                barge.reset()
                barge.talks(speaking_now)
                barge.carry(begun, talk.adding(), talk.just())
                talk.reset()
                talk.follow(over)
                if speaking_now:
                    talk.perhaps = False # (he answers it, so it was for him)
                    talk.answer(0)       # (what he asked before is not what he asks now)
                else:
                    talk.exchanged()
                    talk.spoke = talk.clock()
                gap = None if speaking_now else over + [chunk]
                gap_his = 0 if over else HIS_TAIL
                # (deaf for his last sound in the room; not when his voice is taken out and they have just asked: "And beans." is over by then)
                talk_deaf = 0 if cancelling() and talk.just() else HIS_TAIL
            elif cmd.startswith("open "):
                # "open 300 live": spoken to without his name for so many seconds; "open 300 trial" only counts; "open 300 said"
                # (By name) takes nothing but what he told them to say; "open 0"
                try:
                    how = (cmd.split()[2:] + [""])[0]
                    talk.open(min(3600.0, float(cmd.split()[1])), how == "live", how == "trial")
                    if talk.on() and talk_vad is None:
                        talk_vad = VAD()
                except ValueError:
                    pass
            elif cmd.startswith("answer "):          # he asked them something: "answer 60" (ears/openconv.py)
                try:
                    talk.answer(min(600.0, float(cmd.split()[1])))
                except ValueError:
                    pass
            elif cmd.startswith("works "):           # he is at work on what they asked ("works 30"): what they add belongs to it
                try:
                    secs = min(60.0, float(cmd.split()[1]))
                    talk.works = barge.works = time.monotonic() + secs if secs else float("-inf")       # (0: stopped. Whether the talk is over with it, their words said: asked_now)
                except ValueError:
                    pass
            elif cmd.startswith("room "):            # "room waits": he was told to wait; "room busy": a game, a film; "room free"
                talk.room = cmd[5:].replace("free", "")
            elif cmd.startswith("expect "):          # what he told them to say, or "carry on" after a "wait" ("expect 600 next|boiling")
                try:
                    _, secs, words = cmd.split(" ", 2)
                    talk.expect(min(900.0, float(secs)), words.split("|"))
                except ValueError:
                    pass
            elif cmd.startswith("saying "):
                barge.saying(cmd[7:])
            elif cmd.startswith("bargecool "):
                try:
                    barge.words_off_until = time.monotonic() + float(cmd.split()[1])
                except ValueError:
                    pass
            elif cmd.startswith("idle "):
                set_idle(cmd.endswith("1"))
            elif cmd.startswith("stopwatch "):
                if cmd.endswith("1") and not stop_on:
                    watcher.forget("off")        # from now: nothing heard before counts (14 Dec 2026: a new StopWatcher here dropped a stop still being transcribed unseen)
                stop_on = cmd.endswith("1")
            elif cmd.startswith("bargein "):
                BARGE = cmd.endswith("1")
            elif cmd.startswith("asleep "):
                ASLEEP, SOUND = not cmd.endswith("0"), cmd.endswith("2")
                name["cand"], name["alone"] = None, 0.0
            elif cmd == "chime done":
                chime(CHIME_DONE)
            elif cmd.startswith("enroll"):
                try:
                    enroll_until = time.monotonic() + min(120.0, float(cmd.split()[1]) if " " in cmd else 60.0)
                except ValueError:
                    enroll_until = time.monotonic() + 60.0
                enroll_buf = []
                emit("enrolling", seconds=round(enroll_until - time.monotonic()))
        except queue.Empty:
            pass
        # 14 Dec 2026: a "stop" whose transcription is back is acted on now, on every turn: this used to sit inside
        # watcher.feed(), which is skipped while he speaks, and a "stop" said as he began a sentence was lost
        heard = watcher.poll()
        if heard:
            stopped(heard)
            gap = None                       # (acted on: taken from the gap as well, it was a second stop, which ends everything)
            wake.reset()
        # 15 Dec 2026: the same for a "stop" said over the end of his sentence: its transcription comes back after
        # the "speaking 0" that reset the cut-in check, and used to be dropped there unseen (BargeWatcher.poll)
        late = barge.poll()
        if late:
            emit("stop", text=late, late=True)
            asked_now(late)
            gap = None
            wake.reset()
        if enroll_until:
            # learning his voice: keep what the mic hears while Assistant is quiet; no wake word, no requests meanwhile
            if not speaking_now:
                enroll_buf.append(chunk)
            ticks += 1
            done = time.monotonic() > enroll_until
            if not done and ticks % 25 == 0 and enroll_buf:
                import speaker
                done = len(speaker.voiced_parts(np.concatenate(enroll_buf))) >= RATE * 20
            if done:
                take, enroll_until, enroll_buf = enroll_buf, 0.0, []

                def finish(chunks):
                    try:
                        import speaker
                        r = speaker.enroll_from(np.concatenate(chunks) if chunks else np.zeros(0, np.int16))
                        emit("enrolled" if r.get("ok") else "enrollfailed", **r)
                    except Exception as exc:
                        emit("enrollfailed", why=f"{type(exc).__name__}: {exc}")
                threading.Thread(target=finish, args=(take,), daemon=True).start()
                wake.reset()
            continue
        ticks += 1
        recent.append(chunk)
        recent = recent[-9:]
        wakebuf.append(chunk)
        wakebuf = wakebuf[-20:]
        namebuf.append(chunk)
        namebuf = namebuf[-wakename.ASLEEP_BLOCKS:]
        if trigger is None and speaking_now and BARGE and not paused:
            # Talking over Assistant: words in the microphone that he is not saying himself
            hit = barge.feed(vad, chunk)
            if hit:
                # "stop" or a real interruption: he goes quiet at once either way, and the rest of what you say
                # is still recorded ("Hang on, put the blue one first"); the server tells a bare stop from a request
                kind, heard, pre_buf = hit
                clean_start = bool(barge.whole)      # (they had begun before him: carry())
                pre_buf = pre_buf if clean_start else barge.so_far()
                barge.reset()
                trigger, barge_text = "barge", heard
                recent = pre_buf                     # keep what you have said so far (~1.5 s)
        if ticks % 2 == 0:
            emit("level", v=level_of(chunk), rec=False)
        if trigger is None and not paused:
            score = wake.score(chunk)
            best_score, best_level = max(best_score, score), max(best_level, level_of(chunk))
            if ticks % 125 == 0:    # every 10 s: how close did anything come to waking us? (the app logs only the near ones)
                emit("heartbeat", best_score=round(best_score, 2), peak_level=best_level)
                best_score = best_level = 0.0
            if score >= CFG["wake"] and SOUND:
                # asleep, the name alone does not wake him: its words are read, once they have finished
                if name["cand"] is None and name["job"] is None and whisper is not None:
                    name["cand"], name["score"] = ticks, score
                elif name["cand"] is not None:
                    name["score"] = max(name["score"], score)
            elif score >= (max(CFG["wake"], WAKE_OVER_HIM) if speaking_now else CFG["wake"]):
                trigger = "wake"
                name["cand"] = None
            elif (wakename.near_miss(score, CFG["wake"], SOUND) and name["cand"] is None and name["job"] is None
                  and whisper is not None and not speaking_now and time.monotonic() - name["last"] >= wakename.GAP):
                name["cand"], name["score"] = ticks, score
            elif name["cand"] is not None:
                name["score"] = max(name["score"], score)
            if trigger is None and name["cand"] is not None and ticks - name["cand"] >= 8 and (not SOUND or ticks - name["cand"] >= wakename.ASLEEP_MOST
                                                                                                or not name_speech(vad, namebuf[-wakename.ASLEEP_QUIET:])
                                                                                                and name_speech(vad, namebuf) >= wakename.MIN_SPEECH):
                # 640 ms after the near miss: the name has been said; is it the name, at the start of what was said?
                name["at"], name["from"] = ticks, name["cand"]
                clip, name["cand"], name["last"] = namebuf[-(wakename.ASLEEP_BEFORE + ticks - name["cand"] if SOUND else wakename.BLOCKS):], None, time.monotonic()
                if name_speech(vad, clip) >= wakename.MIN_SPEECH:
                    box = {"done": False, "text": "", "failed": False}

                    def check_name(b=box, c=np.concatenate(clip)):
                        try:
                            b["text"] = transcribe(c, lang="en", fast=True)
                            b["failed"] = HEAR_SERVER is not None and _server_failed[0]
                        except Exception:
                            b["text"], b["failed"] = "", True
                        b["done"] = True
                    name["job"], name["pre"] = box, clip[-20:]      # (what a request keeps: the name and after)
                    threading.Thread(target=check_name, daemon=True).start()
            if trigger is None and name["job"] is not None and name["job"]["done"]:
                heard, unread, name["job"] = name["job"]["text"], name["job"]["failed"], None
                ok, rest = wakename.addressed(heard)
                if SOUND:
                    how, more = wakename.rouses(heard, name["score"] >= CFG["wake"])
                    if unread and name["score"] >= CFG["wake"]:
                        how = "name"        # the words cannot be read (the hearing server is away): his name, called twice, is the way
                    since = name_speech(vad, namebuf[-max(1, ticks - name["at"]):])
                    twice = how == "name" and time.monotonic() - name["alone"] <= wakename.TWICE
                    if how == "name" and since and ticks - name["from"] < wakename.ASLEEP_MOST:
                        name["cand"] = name["from"]          # "Assistant ... wake up", with a breath between: once more, with the rest
                    else:
                        name["alone"] = time.monotonic() if how == "name" else 0.0
                    ok = how == "up" or twice
                    # what they asked in the same breath, or went on to say while the words were read, is a request
                    said = namebuf[-max(20, wakename.ASLEEP_BEFORE + ticks - name["from"]):]
                    rest = len(more.split()) > 1 or since >= wakename.MIN_SPEECH
                    name["pre"] = said
                    if ok:
                        wakebuf = said         # (whose voice it is: of the whole of it, not of the quiet after)
                emit("namecheck", text=heard[:80], score=round(name["score"], 2), woke=ok)
                if ok and not speaking_now:
                    trigger, score = "wake", name["score"]
                    name_pre = name["pre"] if rest else None   # "Assistant, open Spotify" said in one breath: keep it
        if trigger is None and not paused and whisper is not None and not speaking_now and stop_on:   # while he talks, BargeWatcher hears "stop"
            heard = watcher.feed(vad, chunk)
            if heard:
                stopped(heard)
                gap = None
                wake.reset()
        so_far = None
        if trigger is None and not paused and not speaking_now and whisper is not None and talk.on():
            so_far = talk.feed(talk_vad.predict(chunk, frame_size=640) >= SPEECH_THRESHOLD and not talk_deaf, chunk)
            talk_deaf = max(0, talk_deaf - 1)
            if so_far:
                trigger = "open"
        if trigger is None:
            continue
        answering = trigger == "open" and talk.answering()
        held = (talk.begun() or list(namebuf)) if trigger == "wake" else None
        talk.reset()

        wv = None
        if trigger == "wake":
            wv = voice_of(np.concatenate(wakebuf))
            wlevel = round(max(level_of(c) for c in wakebuf), 3)
            far = far_voice(wv, wlevel) and time.monotonic() - LAST_IGNORED > 15
            # ...or it came out of the PC's own loudspeakers (a video, a stream), and the voice is not his by the bar it always has
            # (a stricter one let go calls that were plainly theirs, made again at once)
            spk, spk_alike, spk_loud = pcaudio.from_speakers(len(wakebuf) + 6)
            if spk and not speaking_now and not (wv is not None and wv >= (CFG["speaker"] or 0.6)) and time.monotonic() - LAST_IGNORED > 15:   # (while Assistant talks, HE is what the PC plays)
                LAST_IGNORED = time.monotonic()
                emit("wakeignored", score=round(score, 2), voice=wv, level=wlevel, why="speakers", alike=spk_alike)
                wake.reset()
                trigger = None
                continue
            if CFG["speaker"] > 0 and (not_him(score, wv) or far):
                if far_voice(wv, wlevel):
                    LAST_IGNORED = time.monotonic()
                emit("wakeignored", score=round(score, 2), voice=wv, level=wlevel)
                wake.reset()
                trigger = None
                continue
        pre = None
        if trigger == "wake" and name_pre:
            pre, name_pre = list(name_pre), None
        watcher.forget()        # (14 Dec 2026: its transcription is on a thread now; a "stop" from before this request is not for it)
        barge.forget()          # (15 Dec 2026: nor is one still being transcribed by the cut-in check)
        # 26 Dec 2026, a week of logs: their name said inside a request (taken without it, in Open conversation) was
        # still being looked at by the name check when the request ended; it then woke him, and eight seconds of
        # listening to nobody held the answer back. A name heard before or in a request is part of that request.
        name["cand"] = name["job"] = None
        called_with = list(namebuf) if trigger == "wake" else None
        namebuf = []            # (it belongs to this request, and to none after it)
        if trigger in ("wake", "barge"):
            SPEAKING = speaking_now = False
        if trigger == "barge":
            emit("bargein")
            pre = list(recent)
            speaking_now = False
        if trigger == "wake":
            WAKE["score"], WAKE["at"] = score, time.monotonic()
            woke_by = wake_evidence(vad, wakebuf)
            BOOST = boost(woke_by.get("level"))
            emit("wake", score=round(score, 2), **woke_by)
            set_idle(False)                # the big model comes back while he is still talking
            chime(wake_chime())
            woken, ASLEEP, SOUND = ASLEEP, False, False
            wake_voice(None, wv)           # (judged before the chime now: no race with a short request)
        emit("state", s="listening")
        over_him = lost = False
        if trigger == "followup" and gap:
            so_far = said_in_the_gap(vad, gap, gap_his, follow_wait is not None)
            lost = GAP_LOST[0] and follow_wait is not None       # ("Yes." over the last word of his question: he waited twenty seconds for it)
            over_him = bool(so_far) and not gap_his      # begun before he had finished
        gap = None
        if trigger in ("followup", "key") and not so_far:
            drain()     # follow-up: drop anything heard while he was still talking
        if lost:                # (said first and not instead of listening: he asks again, or their next word is heard)
            emit("cancelled", unheard=True)
            emit("state", s="listening")
        rec = record(vad, CFG["start"] if trigger in ("wake", "key") else (follow_wait or CFG["follow"]), pre, so_far, trigger == "followup", trigger == "wake" and called_by_them(woke_by), trigger == "wake" and woken, called_with, held)
        speaking_now = SPEAKING
        answer_wait, follow_wait = follow_wait if trigger == "followup" else None, None
        samples, early = rec if rec else (None, None)
        if trigger == "barge":
            # You cut in: what you said is already known from the check, the rest of the recording adds to it
            text, rejected = barge_text or "", False
            LAST_SPEAKER_SCORE = 1.0
            if samples is not None and CFG["speaker"] > 0 and not speaker_ok(samples, "barge", barge.just() and 0 < len(words_of(text)) <= 3):
                text, rejected = "", True     # not you (the TV, or his own voice misheard): the server lets him carry on
                emit("cancelled", why="voice", barge=True)
            elif samples is not None:
                try:
                    full = early if early else transcribe(samples)
                except Exception:
                    full = ""
                full = barge.strip_echo(full) if full and not clean_start else full
                if better_whole(text, full, clean_start, cancelling() and not barge.known(" ".join(words_of(full)))):
                    text = full      # the whole recording, with his voice gone after the first second, is the better one
            # his own voice back: all of it his, or mostly his and only a doubtful match to yours (your cut-ins
            # scored 0.41-0.87 in the log, his echo up to 0.46: below a firm match the words decide)
            if text and not clean_start and (barge.all_his(text, LAST_SPEAKER_SCORE >= BargeWatcher.VOICE_FIRM) or (LAST_SPEAKER_SCORE < BargeWatcher.VOICE_FIRM and barge.mostly_his(text))):
                emit("cancelled", why="echo", barge=True, text=text[:120])
                text, rejected = "", True     # only his own voice came back through the mic: he carries on
            if text:
                # (begun before he spoke: no answer, and no yes, to what he asks now)
                asked_now(text)
                emit("text", text=text, barge=True, trigger="barge", **({"begun": True, **({"bareyes": True} if openconv.is_yes(text) else {})} if clean_start else {}))
                emit_pauses()
            elif not rejected:
                emit("cancelled", barge=True)    # a cough, a "hmm": nothing came of it, he carries on where he was
            barge_text = None
        elif samples is None:
            if trigger == "wake":
                if not called_by_them(woke_by):      # (them: he has answered to his name, and nothing more was said)
                    chime(CHIME_CANCEL)
                if LAST["rec"]:
                    save_clip("missed", np.concatenate(list(wakebuf) + list(LAST["rec"])))
            emit("cancelled")
        elif trigger == "open" and not_theirs(samples, answering or (so_far.why == "said" or talk.one()) and "one" or talk.just() and "just", True)[0]:
            emit("cancelled", why="open")       # (someone else went on where they began: nothing is kept of it)
        elif trigger != "open" and CFG["speaker"] > 0 and not speaker_ok(samples[LAST["name"]:], trigger):
            if SOMEBODY:
                talk.somebody()
            unheard = trigger == "wake" and called_by_them(woke_by)       # (he asks them to say it again, features/presence/cues.js)
            if trigger == "wake" and not unheard:
                chime(CHIME_CANCEL)     # he said the wake word: let him hear that it was not accepted
            again = bool(answer_wait) and not retried and not SPEAKING and not paused and REFUSED_SHORT
            if again:
                chime(CHIME_CANCEL)     # an answer to his question, not taken: the same note, and once more (retried)
                commands.put(f"listen again {answer_wait:g}")
            emit("cancelled", why="voice", **({"again": True} if again else {}), **({"unheard": True} if unheard else {}))
        else:
            emit("state", s="transcribing")
            try:
                text = early if early else transcribe(samples)
                text = wakename.after_call(text) if LAST["name"] and text and not early else text
            except Exception as exc:
                text = ""
                emit("error", message=f"transcription failed: {exc}")
            if LAST["loop"]:
                save_clip("loop", samples, text=text)
            # (a yes begun over his last words may be to the sentence before his question: an answer, never a permission)
            # (and one said before his name, which is at its end, is held to the same rule as without it)
            bare = bool(text) and (over_him or (trigger == "open" or LAST["held"]) and not wakename.addressed(text)[0]) and openconv.is_yes(text)
            if text and trigger == "followup" and answer_wait is None and openconv.to_other(text, talk.company()):
                text = ""                # ("Robin, can you taste that?", after a line of his own: theirs, and for their guest. Not where he asked, or writes what they say: that may begin with any name)
            if text and trigger in ("followup", "open") and re.fullmatch(r"(?:\W*(?:amen|hum|m+h*m*|h+m+|uh+|ah+|oh))+\W*", text, re.I) and re.search(r"amen|hum\b", text, re.I):
                text, bare = "", False   # ("mm", written "Amen.": nothing was said)
            if bare and trigger == "open" and not answering and not wakename.called(text) and not openconv.asks(text) and not openconv.expected(text, talk.expecting()):
                text = ""                # (no yes without his name, but as the answer to his question: ears/openconv.py)
            led = bool(text) and not bare and trigger == "open" and not answering and (openconv.meant(text, talk.lang, words=talk.expecting(), waiting=talk.room == "waits") in ((True, "led"), (False, "words")) and so_far.why == "led" or openconv.meant(text, talk.lang, words=talk.expecting())[1] == "led")      # (heard because he leads them: no answer to a question of the guard, no permission)
            if text:
                talk.answer(0)
                talk.lang = guess_lang(text) or "en"
                gone = talk.missed(text)
                asked_now(text)
                talk.perhaps = led and so_far.why == "led" and "next" not in talk.expecting()
                if talk.perhaps:
                    talk.spoke = float("-inf")       # (one look for each time he spoke)
                more = {"bareyes": True, "request": trigger == "open" and not answering and openconv.asks(text)} if bare else {"bareyes": True, "request": True, "led": True} if led else {}
                more.update({"other": LAST["other"]} if early and LAST.get("other") else {}, **({"missed": gone} if gone else {}))
                emit("text", text=text, trigger=trigger, waited=LAST.get("waited"), lead=LAST.get("lead"), written=round(time.monotonic() - LAST["ended"], 2), sure=LAST.get("sure"), **more)
                emit_pauses()
                save_clip("ok", samples, text=text, trigger=trigger, wake=round(float(WAKE["score"]), 2),
                          wake_voice=round(float(LAST_WAKE_VOICE[1] if LAST_WAKE_VOICE[0] >= WAKE["at"] else 0.0), 2))
                if trigger == "wake":
                    # Certainly him (he said the wake word and was accepted): teach the voiceprint how he sounds here
                    threading.Thread(target=learn_voice, args=(samples[LAST["name"]:],), daemon=True).start()
            else:
                emit("cancelled", **({"unheard": True} if trigger == "wake" and called_by_them(woke_by) else {}))
        wake.reset()
        drain()
        emit("state", s="paused" if paused else "standby")


if __name__ == "__main__":
    main()
