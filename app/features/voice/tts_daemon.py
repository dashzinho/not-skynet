"""Persistent Kokoro voice. Stays loaded so speech starts at once, plays sentences back to back on one continuous
audio stream (no clicks or dead air between them) and can be cut off instantly (barge-in).

Smoothness:
- The next sentence is synthesised while the current one plays.
- A long first sentence is split at its first comma, so the voice starts after a short clause, not a long sentence.
- Kokoro's own leading/trailing silence is trimmed and replaced by a natural pause that depends on the punctuation.
Instant phrases (learned as you use him): every short phrase he says is kept in data/voice-cache/ and plays with
no synthesis the next time. The server can also warm the cache at startup with the stock phrases (op "warm").

Talks JSON lines over stdin/stdout:
  in:  {"op":"say","text":"...","voice":"bm_george","speed":1.2,"volume":0.5,"interrupt":true}
       {"op":"warm","items":[{"text":"...","voice":"...","speed":1.2}, ...]}
       {"op":"stop"}
       {"op":"duck","gain":0.3}      (dip the voice while he may be being interrupted; gain 1 restores it, gain 0: he waits where he is, HUSH_SECS at most)
       {"op":"ping"}                 (the server's watchdog: answered at once with {"e":"pong"})
       {"op":"wake"}                 (the PC woke from sleep: run the model once so the next reply is not slow)
  out: {"e":"ready"} {"e":"speaking","on":true|false} {"e":"pong"}
       {"e":"piece","text":"..."}   (a sentence or clause starts playing now: pop-ups move to the step he is narrating)
       for the log (speech.js writes them to state/logs/voice.jsonl):
       {"e":"made","by":"...","why":"...","words":7,"ms":412,"cached":false}   (a piece was made, or found in the cache)
       {"e":"first","ms":900,"by":"..."}   (a reply's text to its first sound)
       {"e":"gap","ms":480,...}            (he was silent that long in the middle of an answer: the next piece was late)
       {"e":"stop","ms":61,"out_ms":40}    (a stop that cut sound: from its asking to silence, see monitor_loop)
       {"e":"dropped","why":"stop","unmade":2,"waiting":1,"secs":3.4}   (what a stop or an interrupting line threw away)
       {"e":"late","words":15,"waited":3.6}   (the natural voice did not answer for a piece in time: its twin said it)"""
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # before numpy, which reserves 32 MB for each (tests/cases/helpers_reserve_only_what_they_use.py)
import numpy as np
import sounddevice as sd
from kokoro_onnx import Kokoro
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import engines                 # noqa: E402  (app/core; 19 Dec 2026: it was imported only inside by_server, and synth() asked it too)

sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
here = Path(__file__).parent.parent.parent
LEVEL = Path(P.data("level.txt"))
CACHE = Path(P.data("voice-cache"))
CACHE.mkdir(parents=True, exist_ok=True)
CACHE_MAX_WORDS = 8          # phrases up to this many words are remembered
CACHE_MAX_FILES = 600
RATE = 24000
kokoro = Kokoro(os.path.join(P.MODEL, "kokoro-v1.0.onnx"), os.path.join(P.MODEL, "voices-v1.0.bin"))

out_lock = threading.Lock()


def out(obj):
    with out_lock:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()


# ---------------- synthesis + cache ----------------
import languages  # noqa: E402  (app/core: the same guess the ears use)
ACCENT = {"fr": "fr-fr", "pt": "pt-br", "es": "es", "it": "it"}
def lang_of(voice, text=""):
    """How to pronounce a line: the language of the text itself (so his French is French, in his own voice),
    else the voice's own accent."""
    g = languages.of_line(text)          # his stock lines: their language from phrases.json
    if g != "en":
        return ACCENT.get(g, g)
    return {"b": "en-gb", "p": "pt-br"}.get(voice[:1], "en-us")


def cache_key(text, voice, speed):
    k = f"{voice}|{speed:.2f}|{re.sub(r'\s+', ' ', text.strip().lower())}"
    return CACHE / (hashlib.sha1(k.encode("utf-8")).hexdigest()[:20] + ".npy")


def trim(samples):
    """Drop Kokoro's own silence at both ends, keeping a few ms so consonants are not clipped."""
    nz = np.flatnonzero(np.abs(samples) > 0.004)
    if not len(nz):
        return samples[:0]
    a = max(0, nz[0] - int(0.012 * RATE))
    b = min(len(samples), nz[-1] + int(0.04 * RATE))
    return samples[a:b]


# ---------------- the more natural English voice (optional): Chatterbox, in its own Python ----------------
CB_PY = os.path.join(P.CHATTERBOX, "Scripts", "python.exe")
CB_WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engines", "chatterbox_worker.py")
CB_RMS = 0.075          # its loudness brought to Kokoro's, so switching between them is not a jump
CB_LANGS = {"en", "fr", "pt", "es", "it", "de"}     # what Chatterbox speaks of his languages (Turbo: en; the rest: Multilingual)
RELOAD_WAIT = 3         # still loading (after a start, a mode or a busy spell): a line waits for it only if it is this close to ready
# 15 Dec 2026, a week of logs: one load that failed rested the natural voice for six hours. A failed load now rests
# ten minutes, then thirty, then two hours, then six, starting over once a load has worked (Chatterbox.read).
CB_REST = (600, 1800, 7200, 21600)
CB_LOG_MAX = 1000000    # chatterbox.log starts a new file past this, keeping the one before
MTL_ROOM = 4.0          # GB free on the card to load the other-language model (2.8 GB) and keep a margin
MTL_WAIT = 10           # another language: a line waits at most this long for its model
IDLE_KEEP_GB = 4.0      # idle: under this much free on the card, the other-language model is let go
IDLE_VOICE_GB = 2.5     # idle: under this much free (card or RAM), the natural voice itself is let go
CB_SLOW = 0.95          # making a line takes nearly its own length, three times running: it cannot keep up any more
import resources        # noqa: E402  (app/core: how busy the PC is, and what Assistant may use of it)


class SmallLog:
    """What the natural voice's worker writes on its error output, kept small. 15 Dec 2026: chatterbox.log was 2.9 MB
    and never cut, nearly all of it the progress bars its libraries draw for every line made. They are switched off
    where it is started (TQDM_DISABLE), one that still comes is left out here, and past `limit` the file becomes
    chatterbox.old.log (one generation) and a new one begins. The worker's error output is read by the daemon and
    written here, not handed the file itself: a file a running process holds open cannot be put aside on Windows."""
    BAR = re.compile(r"\d+%\|.*\||\bit/s\]|\bs/it\]")

    def __init__(self, path, limit=1000000):
        self.path, self.limit, self.size, self.lock = path, limit, None, threading.Lock()
        self.old = (path[:-4] if path.endswith(".log") else path) + ".old.log"

    def write(self, text):
        keep = [l for l in str(text).replace("\r", "\n").split("\n") if l.strip() and not self.BAR.search(l)]
        if not keep:
            return
        data = ("\n".join(keep) + "\n").encode("utf-8", "replace")[-max(1, self.limit):]
        with self.lock:
            try:
                if self.size is None:
                    self.size = os.path.getsize(self.path) if os.path.exists(self.path) else 0
                if self.size and self.size + len(data) > self.limit:
                    os.replace(self.path, self.old)
                    self.size = 0
                with open(self.path, "ab") as fh:
                    fh.write(data)
                self.size += len(data)
            except OSError:
                self.size = None                 # (looked at again on the next line)


CB_LOG = SmallLog(P.data("logs", "chatterbox.log"), CB_LOG_MAX)


def kill_tree(p):
    """The worker and what it started (a venv's python.exe is a launcher: killing it alone can leave the real one)."""
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=10,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        p.kill()
    except OSError:
        pass


class Chatterbox:
    """The worker process (engines/chatterbox_worker.py): one voice in every language. While it loads, its twin
    speaks (a line waits for it only when it is nearly ready: see make). It steps aside, and Kokoro speaks, when the
    graphics card is needed elsewhere (resources.py level 2+), when it cannot keep up, or when it is broken."""
    # 26 Dec 2026, a week of logs: once he stopped dead in the middle of a sentence for eight seconds. The natural
    # voice did not answer for one piece, and the wait for it was twelve seconds whatever the piece (fifteen words
    # take it about 1.2 s). Now a piece is waited for three times as long as this PC takes for one of its length
    # (patience), then its twin says it; the voice rests only once that piece is WAIT old (behind), as before.
    WAIT = 12            # seconds: the longest a piece is waited for, and how old an unanswered one is when it rests
    MIN_WAIT = 3.0       # ...and the shortest: what a short piece gets
    START_WORDS = 6      # making a piece takes as long to begin as six more words take (a week of logs: 322 ms, and 57 a word)
    SLOW = "it was slow on a line"

    def __init__(self):
        self.proc, self.ready, self.sr, self.n, self.fails = None, False, 24000, 0, 0
        self.down_until, self.voice, self.booting, self.langs = 0.0, None, True, []
        self.level, self.ram_short, self.ram_critical, self.slow, self.slow_until, self.making = 0, False, False, 0, 0.0, False
        self.mtl, self.gb, self.base_speed = False, 0.0, 1.0
        self.idle, self.snap, self.game = False, {}, False
        self.load_started, self.load_secs = 0.0, 12.0
        self.load_known, self.load_fails = False, 0     # a load was timed since the daemon started; loads that failed running
        self.mtl_started, self.mtl_secs = 0.0, 10.0     # the other-language model: loading since, and how long it takes
        self.replies, self.lock, self.start_lock = queue.Queue(), threading.Lock(), threading.Lock()
        self.costs = {True: [], False: []}              # seconds a word the last pieces took here: English, the other languages
        self.late = None                                # a piece it has not answered, said by the twin: (its number, its file, when it was sent)

    def available(self):
        return os.path.exists(CB_PY) and os.path.exists(CB_WORKER)

    def allowed(self):
        """The card can spare it: not needed elsewhere, keeping up, not broken."""
        now = time.monotonic()
        return (self.available() and self.level < 2 and not self.ram_critical
                and now >= self.down_until and now >= self.slow_until)

    def urgent(self):
        """A real emergency (memory critical, the card full by itself): the voice goes even mid-reply."""
        return self.ram_critical or (self.level >= 3 and (self.snap or {}).get("mode") != "low")

    def alive(self):
        # still loaded while a change waits for the reply to end: the rest of the reply stays in it (22 Nov 2026:
        # "Low power mode." in the natural voice, "Nothing on your graphics card now." in the twin)
        return self.allowed() or (self.ready and self.proc is not None and not self.urgent())

    def why_not(self, lang):
        """Why a line is not in the natural voice (for the health report: the share to maximise)."""
        now = time.monotonic()
        if not self.available():
            return "not installed"
        if self.ram_critical:
            return "the PC was short of memory"
        mode = (self.snap or {}).get("mode")
        if mode == "low":
            return "low power mode (his choice)"
        if self.level >= 2:
            return "the graphics card was full"
        if now < self.slow_until:
            return "it could not keep up"
        if now < self.down_until:
            return "it had failed and was resting"
        if lang != "en" and not self.mtl:
            return f"the {lang} model was not loaded yet"
        if not self.ready:
            return "it was loading"
        return self.SLOW if self.late else "it failed on that line"

    def speaks(self, lang, live=True):
        """English always; another language whenever its model is loaded, or the card has room to load it without
        pushing anything out (MTL_ROOM free): only then does the twin say it."""
        if lang == "en":
            return True
        if not live or lang not in CB_LANGS or self.level > 0 or self.ram_short:
            return False
        free = (self.snap or {}).get("gpu_free_gb")
        return self.mtl or free is None or free >= MTL_ROOM

    def start(self, voice_file=None, langs=None):
        if voice_file is not None:
            self.voice = voice_file      # sent with each line: the worker switches at once, no restart
        if langs:
            self.langs = [l for l in langs if l in CB_LANGS and l != "en"]   # his other languages (profile)
        with self.start_lock:                # the reply, the warm-up and the watcher may all ask at once: one worker
            self._start()

    def _start(self):
        if (self.proc and self.proc.poll() is None) or not self.allowed():
            return
        try:
            # (15 Dec 2026: no progress bars, they were nearly all of a 2.9 MB log; what it still writes: SmallLog)
            env = {**os.environ, "TQDM_DISABLE": "1", "HF_HUB_DISABLE_PROGRESS_BARS": "1"}
            self.proc = subprocess.Popen([CB_PY, "-u", CB_WORKER, self.voice or ""], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                         text=True, encoding="utf-8", errors="replace", env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as exc:
            out({"e": "error", "message": f"chatterbox did not start: {exc}"})
            self.down(600)
            return
        self.ready, self.load_started = False, time.monotonic()
        out({"e": "engine", "name": "chatterbox-loading", "ready": False})
        threading.Thread(target=self.read, args=(self.proc,), daemon=True).start()
        threading.Thread(target=self.read_err, args=(self.proc,), daemon=True).start()

    def read_err(self, proc):
        """The worker's error output, to its log (kept small). Read to its end, so the worker never waits on a full pipe."""
        try:
            for line in proc.stderr:
                CB_LOG.write(line)
        except (OSError, ValueError):
            pass

    def read(self, proc):
        for line in proc.stdout:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if "ready" in m:
                if m["ready"]:
                    self.ready, self.sr, self.fails, self.booting = True, int(m.get("sr") or 24000), 0, False
                    self.load_fails = 0
                    if self.load_started:
                        self.load_secs = round(time.monotonic() - self.load_started, 1)   # for the next reload's estimate
                        self.load_known = True
                    self.gb = float(m.get("gb") or 0)
                    out({"e": "engine", "name": "chatterbox", "ready": True, "gb": self.gb})
                else:
                    out({"e": "error", "message": f"chatterbox: {m.get('error')}"})
                    self.booting = False
                    self.load_fails += 1                    # ten minutes, then longer each time (CB_REST)
                    self.down(CB_REST[min(self.load_fails, len(CB_REST)) - 1])
            elif m.get("e") == "mtl":
                self.mtl, self.gb = bool(m.get("loaded")), float(m.get("gb") or 0)
                if self.mtl and self.mtl_started:
                    self.mtl_secs = min(30.0, max(3.0, time.monotonic() - self.mtl_started))
                self.mtl_started = 0.0
                out({"e": "engine", "name": "chatterbox-languages", "ready": self.mtl, "gb": self.gb})
            else:
                self.replies.put(m)
        if proc is self.proc:
            self.ready = False

    def send(self, obj):
        try:
            if self.proc and self.ready:
                self.proc.stdin.write(json.dumps(obj) + "\n")
                self.proc.stdin.flush()
        except (OSError, ValueError):
            pass

    def prepare(self, lang):
        """He just spoke another language: load its model now, so it is ready by the time the answer comes. Only
        then (24 Nov 2026, his choice): kept loaded around the clock it held 3.4 GB of the card for the lines
        that are not English. The worker lets it go ten minutes after its last line."""
        if lang != "en" and self.speaks(lang) and self.ready and not self.mtl:
            self.load_mtl()
            out({"e": "engine", "name": "chatterbox-languages-loading", "ready": False})

    def load_mtl(self):
        """Ask for the other-language model; returns how long it should still take to be ready."""
        now = time.monotonic()
        if not self.mtl_started or now - self.mtl_started > 60:      # (a load that never answered is asked again)
            self.mtl_started = now
        self.send({"op": "prepare"})
        return self.mtl_secs - (now - self.mtl_started)

    def key(self):
        """The voice cache's name for the current voice (each voice keeps its own stock phrases)."""
        return "chatterbox:" + os.path.basename(self.voice or "")

    def stop(self):
        p, self.proc, self.ready, self.mtl, self.mtl_started = self.proc, None, False, False, 0.0
        self.late = None
        if p and p.poll() is None:
            kill_tree(p)
        self.replies.put({"stopped": True})   # a line waiting on it goes to the twin now, not in 12 s as a "failure"


    def down(self, secs):
        self.down_until = time.monotonic() + secs
        self.stop()

    def set_idle(self, on):
        """Idle (he has not been used for a while): the natural voice stays loaded as long as nothing else wants its
        memory (a loaded model costs no processor or card time), so "Hey Assistant" is answered at once in his real
        voice. It is let go only when the card or the RAM gets tight while he is idle, and loads again on waking."""
        if on and not self.idle:
            self.idle = True
            self.adapt(self.snap)
            resources.trim_memory()                         # idle: the daemon's own untouched memory goes back
        elif not on and self.idle:
            self.idle = False
            if not self.proc and self.allowed():
                self.booting = True                         # (the first line waits for it only if it is nearly ready: make)
                self.start()

    def wanted_elsewhere(self, snap):
        """Idle, the natural voice is let go only when the PC is really tight (22 Nov 2026: with the other languages
        loaded, 4.1 GB free let it go and "Hey Assistant" was answered by the twin): they go first, at IDLE_KEEP_GB.
        With a game open it goes whatever is free (27 Dec 2026, their choice): the game has the card, and his screen shows
        him waking up."""
        if resources.the_games(snap):
            return True
        f, r = snap.get("gpu_free_gb"), snap.get("ram_free_gb")
        return (f is not None and f < IDLE_VOICE_GB) or (r is not None and r < resources.idle_ram_floor(snap, IDLE_VOICE_GB))

    def adapt(self, snap):
        """What the PC can spare right now (from the resource watcher)."""
        self.snap, self.game = snap or {}, bool((snap or {}).get("game"))
        if self.idle and self.proc and not (speaking or pending > 0 or self.making):
            f, r = self.snap.get("gpu_free_gb"), self.snap.get("ram_free_gb")
            if self.mtl and f is not None and f < IDLE_KEEP_GB:
                self.send({"op": "drop"})                   # idle and the card tight: the other languages go first
            elif self.wanted_elsewhere(self.snap):
                self.stop()                                 # still tight: the natural voice too
                out({"e": "engine", "name": "idle", "ready": True, "why": "idle, and the PC needed the memory"})
            return
        lv = snap.get("level")
        self.level = 0 if lv is None else int(lv)
        self.ram_short, self.ram_critical = bool(snap.get("ram_short")), bool(snap.get("ram_critical"))
        free = self.snap.get("gpu_free_gb")
        if self.mtl and (self.level >= 1 or self.ram_short or (self.game and free is not None and free < 4.0)):
            self.send({"op": "drop"})                       # the other-language model goes first (a game short of room: at once)
        if (self.level >= 2 or self.ram_critical) and self.proc:
            if (speaking or pending > 0 or self.making) and not self.urgent():
                return                                      # never change voice mid-reply (a mode he chose included)
            self.stop()                                     # then the natural voice itself: its twin speaks
            why = "the PC is short of memory" if self.ram_critical else snap.get("reason")
            out({"e": "engine", "name": "kokoro", "ready": True, "why": why})
        elif self.allowed() and not self.proc and self.voice is not None and not self.idle:
            self.start()                                    # room again: load it in the background

    def patience(self, words, lang):
        """How long a piece of so many words is waited for: three times what the last pieces in that language took
        here, by their length (the middle one of up to twenty). With fewer than three measured, WAIT as ever."""
        costs = self.costs[lang == "en"]
        if len(costs) < 3:
            return self.WAIT
        return min(self.WAIT, max(self.MIN_WAIT, 3 * sorted(costs)[len(costs) // 2] * (words + self.START_WORDS)))

    def fell_behind(self):
        """One more piece it could not keep up with: it came back slower than it plays, or not in time at all. After
        three in a row it steps aside for five minutes. (26 Dec 2026, review: a piece it was late for was not counted,
        so under a busy card every reply would have waited out its patience and begun in the twin, for as long as
        the load lasted.)"""
        self.slow += 1
        if self.slow >= 3:
            self.slow, self.slow_until = 0, time.monotonic() + 300
            out({"e": "engine", "name": "kokoro", "ready": True, "why": "the natural voice could not keep up (the card is busy)"})

    def behind(self):
        """Is it still at a piece its twin said in its place? Then nothing more is asked of it. Its answer, once it
        has come, is thrown away; and when that piece is WAIT seconds old it has hung: it rests and is started again."""
        if not self.late:
            return False
        n, f, sent = self.late
        while not self.replies.empty():
            if self.replies.get_nowait().get("id") == n:
                self.late = None
                try:
                    os.remove(f)
                except OSError:
                    pass
                return False
        if time.monotonic() - sent >= self.WAIT:
            out({"e": "error", "message": "chatterbox did not answer in time: restarting it"})
            self.down(120)
        return True

    def make(self, text, lang="en"):
        if not self.ready:
            self.start()
            # Still loading: a line waits for it only when it is nearly ready (it is usually there by the time a
            # reply is written); otherwise the twin says it now: never long silences, as few voice changes as possible.
            # 15 Dec 2026, a week of logs: after a start a line waited up to thirty seconds here (the first thing he
            # said came 30.9 s and 16.2 s after it was written), although the twin could have said it at once. So the
            # same rule after a start as after a mode or a busy spell; and when nobody knows how long the load will
            # still take (none was timed since the daemon started), the twin too. The reply that begins in the twin
            # ends in it (synth_loop); the next one gets the natural voice.
            left = self.load_secs - (time.monotonic() - self.load_started)     # how long loading should still take
            if not self.load_known or not self.load_started or left > RELOAD_WAIT:
                return None                                 # not nearly done: the twin says it now, no silent wait
            t = time.monotonic()
            while not self.ready and self.proc and self.proc.poll() is None and time.monotonic() - t < RELOAD_WAIT:
                time.sleep(0.1)
            if not self.ready:
                return None
        if lang != "en" and not self.mtl:
            # Its model is loading (since he spoke that language, or only now: a line in a language he did not
            # speak). A line waits for it only when it is nearly there; otherwise the twin says it at once and the
            # next lines get the natural voice (24 Nov 2026: such a line waited ten seconds in silence).
            left = self.load_mtl()
            if left > RELOAD_WAIT:
                return None
            t = time.monotonic()
            while not self.mtl and self.ready and time.monotonic() - t < min(MTL_WAIT, max(left, 0) + 2):
                time.sleep(0.1)
            if not self.mtl:
                return None                                 # still loading: this line in the twin, the next ones not
        with self.lock:
            if self.behind():
                return None
            self.making = True
            self.n += 1
            mine = self.proc
            f = P.data("voice-cache", f"cb-{os.getpid()}-{self.n}.npy")
            while not self.replies.empty():
                self.replies.get_nowait()                   # old answers and "stopped" markers
            words, sent = len(text.split()), time.monotonic()
            wait = self.patience(words, lang)
            try:
                self.proc.stdin.write(json.dumps({"id": self.n, "text": text, "out": f, "voice": self.voice or "", "lang": lang}) + "\n")
                self.proc.stdin.flush()
                while True:
                    r = self.replies.get(timeout=max(0.01, sent + wait - time.monotonic()))
                    if r.get("stopped") and self.proc is not mine:
                        return None                         # stopped on purpose (a mode, the card needed): not a failure
                    if r.get("id") == self.n:
                        break
            except (queue.Empty, OSError, ValueError, AttributeError) as exc:
                if self.proc is not mine:
                    return None                             # stopped on purpose while it worked: not a failure
                if isinstance(exc, queue.Empty) and wait < self.WAIT:
                    self.late = (self.n, f, sent)           # the twin says this piece now; whether it has hung: behind()
                    out({"e": "late", "words": words, "waited": round(wait, 1)})
                    self.fell_behind()
                    return None
                out({"e": "error", "message": "chatterbox did not answer in time: restarting it"})
                self.down(120)
                return None
            finally:
                self.making = False
            took = time.monotonic() - sent
            if not r.get("ok"):
                self.fails += 1
                out({"e": "error", "message": f"chatterbox: {r.get('error')}"})
                if self.fails >= 3:
                    self.down(300)
                return None
            try:
                s = np.load(f).astype(np.float32)
                os.remove(f)
            except (OSError, ValueError):
                return None
        self.fails = 0
        self.costs[lang == "en"] = (self.costs[lang == "en"] + [took / (words + self.START_WORDS)])[-20:]
        secs = len(s) / max(1, self.sr)
        if secs > 1.0 and lang == "en" and float(r.get("secs") or 0) > CB_SLOW * secs:
            self.fell_behind()                              # it can no longer keep up with what it plays
        else:
            self.slow = 0
        if self.sr != RATE:
            x = np.linspace(0, len(s) - 1, int(len(s) * RATE / self.sr))
            s = np.interp(x, np.arange(len(s)), s).astype(np.float32)
        s = trim(s)
        rms = float(np.sqrt(np.mean(s ** 2))) if len(s) else 0.0
        if rms > 1e-4:
            s = np.clip(s * (CB_RMS / rms), -1, 1).astype(np.float32)
        return s


CB = Chatterbox()
TWINS = os.path.join(P.CONFIG, "voice-twins.json")
# the model's own voice is the same everywhere, so its twin ships ready (found by engines/twin.py, 22 Nov 2026)
DEFAULT_TWINS = {"chatterbox:": {"blend": {"af_heart": 0.333, "af_jessica": 0.333, "af_sarah": 0.333}, "lang": "en-us", "speed": 1.0}}
_twins = {"mtime": None, "data": {}, "styles": {}}


def twin_of(key):
    """The Kokoro twin of the natural voice `key` (engines/twin.py), as a ready style, or None until it is found."""
    try:
        mt = os.path.getmtime(TWINS)
    except OSError:
        mt = 0
    if mt and mt != _twins["mtime"]:
        try:
            _twins.update(mtime=mt, data=json.load(open(TWINS, encoding="utf-8")), styles={})
        except (OSError, ValueError):
            return None
    own = kokoro_self(key)
    t = ({"blend": {own["voice"]: 1.0}, "lang": own.get("lang"), "speed": own.get("speed")} if own
         else _twins["data"].get(key) or DEFAULT_TWINS.get(key))
    if not t:
        return None
    if key not in _twins["styles"]:
        try:
            _twins["styles"][key] = sum(kokoro.get_voice_style(v) * float(w) for v, w in t["blend"].items())
        except Exception:
            return None
    return {"style": _twins["styles"][key], "lang": t.get("lang") or "en-us", "speed": float(t.get("speed") or 1.0)}


def kokoro_self(key):
    """A natural voice made from a Kokoro voice's sample (voices.py kokoro) has that voice as its twin, exactly."""
    name = key.split(":", 1)[-1]
    if not name.endswith(".wav"):
        return None
    try:
        own = json.load(open(os.path.join(P.CONFIG, "voices", name[:-4] + ".json"), encoding="utf-8")).get("kokoro")
    except (OSError, ValueError):
        return None
    return own if isinstance(own, dict) and own.get("voice") else None


def twin_current(key):
    """Found by the current search (engines/twin.py TWIN_VERSION): older twins are used meanwhile, then found again."""
    if kokoro_self(key):
        return True
    twin_of(key)
    return int((_twins["data"].get(key) or {}).get("v") or 0) >= 2


TWIN_TEXT = ("I had a look, and it's a quiet day, which is nice for a change. Your first meeting is at ten, and the "
             "weather looks dry until the evening. Honestly, I'd go for a walk at lunch. Want me to put some music on?")
_twin_busy = [False]


def ensure_twin():
    """Once per natural voice, between replies: it reads a passage, and twin.py finds its Kokoro twin (low priority)."""
    key = CB.key()
    if _twin_busy[0] or not CB.ready or CB.game or speaking or pending > 0 or twin_current(key):
        return
    _twin_busy[0] = True

    def run():
        try:
            s = CB.make(TWIN_TEXT, "en")
            if s is None or not len(s):
                return
            import wave
            f = P.data("voice-engines", "twin-sample.wav")
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with wave.open(f, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
                w.writeframes((np.clip(s, -1, 1) * 32767).astype(np.int16).tobytes())
            r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "engines", "twin.py"),
                                f, "--key", key, "--text", TWIN_TEXT], capture_output=True, text=True, encoding="utf-8",
                               timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | 0x00004000)  # below normal
            out({"e": "engine", "name": "kokoro-twin", "ready": r.returncode == 0, "detail": (r.stdout or r.stderr or "").strip()[-300:]})
        except Exception as exc:
            out({"e": "error", "message": f"voice twin: {exc}"})
        finally:
            time.sleep(600 if twin_of(key) is None else 0)   # a failure is not retried at once
            _twin_busy[0] = False
    threading.Thread(target=run, daemon=True).start()


def server_pid():
    """The root of all of Assistant: the server (its pid is in endpoint.json). Not this process's parent: a venv's
    python.exe is a launcher, so the parent is that launcher, and the tree would be the voice alone (22 Nov 2026)."""
    for _ in range(30):
        try:
            pid = int(json.load(open(P.data("endpoint.json"), encoding="utf-8")).get("pid") or 0)
            if pid:
                return pid
        except (OSError, ValueError, TypeError):
            pass
        time.sleep(1)                              # the server writes it as it starts
    return os.getppid()


def ear_pid():
    try:
        return int(open(P.data("run", "ear.pid"), encoding="utf-8").read().strip())
    except (OSError, ValueError):
        return -1


def watch_loop():
    """The PC's resources every 2 s (microseconds each): his models follow what the PC can spare, his processes keep
    out of a game's way, and his own use is counted apart so he never steps aside because of himself."""
    w, procs, n, mine, game, lowered = resources.Watcher(), resources.Procs(server_pid()), 0, [], None, False
    played = resources.Playing(procs._exe)
    while True:
        try:
            if n % 5 == 0:                                   # every 10 s: his processes and what they use
                if n % 30 == 0:
                    procs.root = server_pid()
                mine = procs.tree()
                ram, private, cpu, top = procs.usage(mine)
                w.assistant = {"ram_gb": ram, "private_gb": private, "cpu": cpu, "processes": len(mine), "top": top}
            front = procs.front(mine)
            g = resources.game_of(front, (w.snap or {}).get("gpu_busy"))    # (a browser, a player, his own windows: never)
            low = bool(g) or w.mode == "low"
            if g != game or low != lowered:
                game, lowered = g, low
                procs.lower(mine, low, keep_cpu={os.getpid(), ear_pid()})   # a game in front, or low power mode: Assistant yields
            w.game, w.playing = game, played.feed(game, procs.front_pid)
            snap, changed = w.tick(own_busy=CB.making)
            if changed:
                out({"e": "resources", "level": snap.get("level"), "reason": snap.get("reason"), "game": game, "playing": snap.get("playing"), "mode": snap.get("mode"),
                     "cpu_heavy": snap.get("cpu_heavy"), "ram_short": snap.get("ram_short"), "ram_critical": snap.get("ram_critical")})
            CB.adapt(snap)
            if not CB.idle:
                ensure_twin()
        except Exception as exc:
            out({"e": "error", "message": f"resource watch: {exc}"})
        n += 1
        time.sleep(2)


# Sounds with no vowel get spelled out by the voice ("hm" becomes "aitch em"): say them as the sound instead
_HUMS = [(re.compile(r"(?<!\d )(?<!\d)\b(?:h+m+|m{2,})\b(?!-)", re.I), "Hmmm"),   # not "5 mm": that is millimetres
         (re.compile(r"\b(?:m+h+m+|m+-h+m+)\b", re.I), "Uh-huh"),
         (re.compile(r"\bh+m+h+\b", re.I), "Hmmm")]


def speakable(text):
    for rx, rep_ in _HUMS:
        text = rx.sub(rep_, text)
    return text


made = {"by": "", "why": "", "cached": False}   # which engine made the last line, and why not the natural voice (for his health report)
# ("cached", 14 Dec 2026: the log could not tell a twin's line that was made from one that was found ready)


# his sounds (engine/settings/text.js TAGS): Chatterbox Turbo makes them; every other voice would read them out, so they go
TAGS_RX = re.compile(r"\s*\[(?:laugh|chuckle|sigh|groan|gasp|happy|surprised|sarcastic|clear throat|whispering)\]\s*", re.I)


def no_tags(text):
    return re.sub(r"\s+", " ", TAGS_RX.sub(" ", text)).strip()


_servers = {}                   # the "server:..." settings seen, read once each: what follows, or the reason it cannot be used
_server_told = {}


def by_server(engine, text, speed):
    """A line said by the server the person named ("voiceEngine": "server:ADDRESS#MODEL@VOICE", engine/plugs/engines.py),
    or None when it cannot: Kokoro then says the line, and why is told once a minute at most. 19 Dec 2026: the
    voice was two engines written here; another one is now a setting."""
    if engine not in _servers:
        try:
            _servers[engine] = (engines.resolve(engine, "voice"), engines.key("voice", kind=engines.parse(engine)[0]), "")
            srv = _servers[engine][0]
            out({"e": "engine", "name": "server", "ready": True, "why": f"{srv['model'] or 'its own model'} {'on' if srv['kind'] == 'added' else 'at'} {srv['host']}"})
        except engines.EngineError as exc:
            _servers[engine] = (None, "", str(exc))
    srv, k, why = _servers[engine]
    if srv is not None:
        ident = f"{srv['kind']}:{srv['base']}#{srv['model']}@{srv['voice']}"
        p = cache_key(text, ident, speed) if len(text.split()) <= CACHE_MAX_WORDS else None
        if p is not None and p.exists():
            try:
                s = np.load(p)
                os.utime(p)
                made["by"], made["cached"] = "server", True
                return s
            except Exception:
                pass
        try:
            pcm, r = engines.speak(srv, text, k, speed, timeout=12.0)
            s = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
            if r != RATE and len(s):
                x = np.linspace(0, len(s) - 1, int(len(s) * RATE / r))
                s = np.interp(x, np.arange(len(s)), s).astype(np.float32)
            s = trim(s)
            if len(s):
                made["by"] = "server"
                if p is not None:
                    try:
                        np.save(p, s)
                        prune_cache()
                    except OSError:
                        pass
                return s
            why = "the server sent no sound"
        except engines.EngineError as exc:
            why = str(exc)
    made["why"] = why
    if time.monotonic() - _server_told.get(engine, -1e9) > 60:
        _server_told[engine] = time.monotonic()
        out({"e": "engine", "name": "kokoro", "ready": True, "why": f"the voice server could not say it ({why})"})
    return None


def synth(text, voice, speed, engine="kokoro", hint=None, twin=False):
    """`twin`: the natural voice is not asked, its twin says the line (the rest of a reply that began in the twin,
    and the stock lines made ready for it)."""
    text = speakable(text)
    tagged, text = text, no_tags(text)
    lang = languages.of_line(text)
    if hint and hint != lang and len(text.split()) < 5:
        lang = hint                  # "Lisbonne." alone is too short to tell: the reply it is in says French
    if engine not in ("kokoro", "chatterbox") and engines.outside(engine, "voice"):     # a service, or an engine someone added (engine/plugs/engines.py)
        s = by_server(engine, text, speed)
        if s is not None:
            return s
        why, engine = made["why"], "kokoro"       # Kokoro says it, and the reason is kept for the report
    if engine == "chatterbox" and CB.speaks(lang) and CB.alive() and not twin:   # one voice in every language it was given
        said = tagged if lang == "en" else text        # the other-language model has no sounds
        key = cache_key(said, CB.key(), 1.0) if len(text.split()) <= CACHE_MAX_WORDS else None
        if key is not None and key.exists():
            try:
                s = np.load(key)
                os.utime(key)
                made["by"] = "chatterbox-cache"
                return s
            except Exception:
                pass
        s = CB.make(said, lang)
        if s is not None and len(s):
            made["by"] = "chatterbox"
            if key is not None:
                try:
                    np.save(key, s)
                    prune_cache()
                except OSError:
                    pass
            return s
    kv, klang, vname, speed = stand_in(voice, speed, engine)
    made["by"] = "twin" if str(vname).startswith("twin:") else "kokoro"
    if engine == "chatterbox":
        # (kept in the twin on purpose is not a failure of the natural voice: the health report counts the reasons)
        held = twin and CB.ready and CB.allowed() and (lang == "en" or CB.mtl)
        made["why"] = "the reply had begun in its twin" if held else CB.why_not(lang)
    words = len(text.split())
    p = cache_key(text, vname, speed) if words <= CACHE_MAX_WORDS else None
    if p is not None and p.exists():
        try:
            s = np.load(p)
            os.utime(p)              # most recently used, for pruning
            made["cached"] = True
            return s
        except Exception:
            pass
    own = lang_of(vname if klang is None else "a", text) if lang != "en" else (klang or lang_of(voice, text))
    try:
        s, r = kokoro.create(text, voice=kv, speed=speed, lang=own)
    except Exception:                # a language the phonemizer does not have: his usual accent
        s, r = kokoro.create(text, voice=kv, speed=speed, lang=klang or lang_of(voice))
    s = trim(np.asarray(s, dtype=np.float32))
    if r != RATE:                    # Kokoro is 24 kHz; resample just in case a future model is not
        x = np.linspace(0, len(s) - 1, int(len(s) * RATE / r))
        s = np.interp(x, np.arange(len(s)), s).astype(np.float32)
    if p is not None and len(s):
        try:
            np.save(p, s)
            prune_cache()
        except OSError:
            pass
    return s


def stand_in(voice, speed, engine):
    """Kokoro's voice for a line the natural voice does not say: (voice or style, its accent, its name in the cache,
    speed). With the natural voice chosen it is its twin, the same Assistant, only rougher; else the Kokoro voice itself."""
    if engine == "chatterbox":
        tw = twin_of(CB.key())
        if tw is not None:
            return (tw["style"], tw["lang"], "twin:" + CB.key(),
                    round(min(1.6, max(0.7, tw["speed"] * speed / max(0.5, CB.base_speed))), 2))
    return voice, None, voice, speed


def stand_in_key(text, voice, speed, engine):
    """Where the cache keeps that line (None: too long to be kept). The warm-up asks here, so it makes ready the
    very file synth() will look for."""
    text = no_tags(speakable(text))
    _, _, vname, speed = stand_in(voice, speed, engine)
    return cache_key(text, vname, speed) if len(text.split()) <= CACHE_MAX_WORDS else None


_pruned = [0.0]


def prune_cache():
    if time.monotonic() - _pruned[0] < 60:
        return
    _pruned[0] = time.monotonic()
    files = sorted(CACHE.glob("*.npy"), key=lambda f: f.stat().st_mtime)
    for f in files[:max(0, len(files) - CACHE_MAX_FILES)]:
        try:
            f.unlink()
        except OSError:
            pass


def pause_after(text):
    """Silence after a piece, like a breath: longer after a question or a full stop than after a comma."""
    t = text.rstrip()
    if t.endswith("?"):
        return 0.30
    if t.endswith(("...", "…", "—", "-")):
        return 0.34
    if t.endswith((".", "!")):
        return 0.22
    if t.endswith((",", ";", ":")):
        return 0.10
    return 0.18


# (the point in "Dr. Lamp" ends nothing: her name was said in two halves. The same as sentences() in phrasing.js)
SENTENCES = re.compile(r"(?<=[.!?])(?<!\b[DMSJ]r\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bProf\.)(?<!\bSt\.)\s+")


def pieces(text, first):
    """Sentences, with a long first sentence split at its first comma so speech can start sooner."""
    sents = [c.strip() for c in SENTENCES.split(text) if c.strip()]
    head = []
    if first and sents:
        s0 = sents[0]
        m = re.search(r",\s+", s0)
        quick = quick_head(s0) if len(s0.split()) > HEAD_OVER and languages.of_line(text) == "en" else None
        if quick:
            head, sents = [quick[0]], [quick[1]] + sents[1:]
        elif m and len(s0.split()) > 12 and 3 <= len(s0[:m.start()].split()) and len(s0[m.end():].split()) >= 3:
            head, sents = [s0[:m.start() + 1]], [s0[m.end():]] + sents[1:]
        else:
            head, sents = [s0], sents[1:]
    # other languages are made by the slower multilingual model: shorter pieces, so the next is ready in time
    # (22 Nov 2026: "Madrid." then a 2.5 s pause while 25 French words were made in one go)
    return head + flowing(sents, FLOW_WORDS if languages.of_line(text) == "en" else FLOW_WORDS_OTHER)


# 15 Dec 2026, a week of state/logs/voice.jsonl (572 replies): from the text to the first sound took 499 ms at the
# median and 959 ms for one in ten, and the making of the first piece is most of it (about 275 ms + 56 ms a word). A
# first piece had 6 words at the median, 32% had more than 8, and of the 85 starts of 880 ms or more, 58 had a first
# piece of ten words or more: the first sentence was only cut at a comma when it had more than twelve. Now a first
# sentence of more than eight words is cut at its first clause end (a comma, semicolon, colon or a dash between
# spaces) that leaves a start of three to seven words: "Right, so the build," is never a start of one or two words
# (worse to hear than a slower start), never inside a number, never after a word that needs what follows. English
# only, as the gap guard (the other languages already go in shorter pieces); the rest of the reply is not touched.
HEAD_OVER, HEAD_MIN, HEAD_MAX = 8, 3, 7
HEAD_CUT = re.compile(r"(?<=[,;:])\s+|(?<=\s[—–-])\s+")
DANGLING = {"and", "or", "but", "so", "nor", "yet", "because", "that", "which", "who", "if", "as", "than", "when",
            "while", "although", "though", "the", "a", "an", "to", "of", "with", "for"}


def quick_head(s0):
    """(a short start, the rest) of a reply's first sentence, cut at its first clause end that leaves a start of
    HEAD_MIN to HEAD_MAX words; None when there is no such place (the sentence is then voiced as before)."""
    for m in HEAD_CUT.finditer(s0):
        head, tail = s0[:m.start()], s0[m.end():]
        said = [w for w in TAGS_RX.sub(" ", head).split() if re.search(r"\w", w)]     # (a sound or a dash is no word)
        if len(said) > HEAD_MAX:
            break
        if len(said) < HEAD_MIN or not may_cut(head, tail, False):
            continue
        if re.sub(r"\W+$", "", said[-1]).lower() in DANGLING:
            continue
        if head[-1] in "—–-" and (said[-1][-1:].isdigit() and tail[:1].isdigit()):
            continue                 # "3 - 4 degrees"
        return head, tail
    return None


FLOW_WORDS = 32   # sentences are voiced together up to this many words, so the intonation carries across them
FLOW_WORDS_OTHER = 14   # the same for other languages (their model is slower: smaller pieces arrive in time)


def flowing(sents, limit=None):
    """Sentences voiced together in twos (one tune across a full stop, as people speak), never mixing languages
    and never longer than FLOW_WORDS, so the next part is ready before this one ends."""
    out_, cur, n = [], [], 0
    for s in sents:
        w = len(s.split())
        if cur and (len(cur) >= 2 or n + w > (limit or FLOW_WORDS) or languages.of_line(s) != languages.of_line(cur[0])):
            out_.append(" ".join(cur)); cur, n = [], 0
        cur.append(s); n += w
    if cur:
        out_.append(" ".join(cur))
    return out_


# 14 Dec 2026, a week of state/logs/voice.jsonl: 6% of the joins between two pieces of one answer had silence that was
# not meant (median 0.47 s, 15 of them over a second). The pattern: a short piece, then a long one, which takes longer
# to make than the short one takes to play. So before a piece is made, the time it should take is set against the
# sound still to play; when it would come late it is cut at a sentence end, else at a clause, and its start is made
# first (a short start is ready sooner, and its own sound covers the making of the rest).
# How long a piece takes to make, in ms: (to begin, per word). The natural voice: measured that week. Its twin and
# Kokoro: the same log, 240 lines of the twin (Kokoro is the same model on the processor).
SYNTH_MS = {"chatterbox": (322, 57), "twin": (354, 34), "kokoro": (354, 34)}
GAP_MIN_WORDS = 9        # shorter pieces are never cut (up to eight words they may come straight from the cache)
ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "prof", "st", "sr", "jr", "vs", "etc", "eg", "ie", "approx", "inc", "ltd", "co",
                 "mt", "fig", "vol", "gen", "col", "lt", "sgt", "capt", "rev", "hon", "no", "nr"}
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
CLAUSE_END = re.compile(r"(?<=[,;:])\s+")


def synth_secs(words, by):
    """About how long a piece of that many words takes to make, by the engine that will make it."""
    a, b = SYNTH_MS.get(by) or SYNTH_MS["chatterbox"]
    return (a + b * words) / 1000.0


def may_cut(head, tail, sentence):
    """A piece may be cut here: not inside a number ("1, 250", "3. 5"), not after an abbreviation or an initial
    ("Dr. Keller", "e.g. this", "J. Smith"), and never leaving a word or two on either side."""
    if len(head.split()) < 3 or len(tail.split()) < 3:
        return False
    if head[-2:-1].isdigit() and tail[:1].isdigit():
        return False
    last = head.split()[-1].rstrip(",;:").lower()
    if last.endswith("."):
        w = last.rstrip(".").lstrip("\"'(\u201c\u2018\u00ab")
        if w in ABBREVIATIONS or "." in w or len(w) == 1:
            return False
    return not (sentence and tail[:1].islower())     # a small letter after a full stop: that was no sentence end


def gap_split(text, by, buffered):
    """(the part to make now, the rest) when making all of `text` would take longer than the `buffered` seconds of
    sound still to play; (text, None) when it is ready in time, too short to cut, or nothing is playing (a reply's
    first piece: pieces() has already made that one short). The cut: the sentence end, else a clause; of several,
    the last whose start is ready in time, else the first (the smallest gap)."""
    words = len(text.split())
    if buffered <= 0 or words < GAP_MIN_WORDS or synth_secs(words, by) <= buffered:
        return text, None
    for rx in (SENTENCE_END, CLAUSE_END):
        cuts = [(text[:m.start()], text[m.end():]) for m in rx.finditer(text)]
        cuts = [c for c in cuts if may_cut(c[0], c[1], rx is SENTENCE_END)]
        if cuts:
            fit = [c for c in cuts if synth_secs(len(c[0].split()), by) <= buffered]
            return fit[-1] if fit else cuts[0]
    return text, None


def marks(chunk, samples):
    """Where each sentence of a chunk starts in its audio (by its share of the letters), so pop-ups still follow
    him sentence by sentence."""
    sents = [c.strip() for c in SENTENCES.split(chunk) if c.strip()]
    total = sum(len(s) for s in sents) or 1
    at, res = 0, []
    for s in sents:
        res.append((int(len(samples) * at / total), s))
        at += len(s)
    return res


# ---------------- playback: one continuous stream ----------------
jobs = queue.Queue()       # (gen, piece, voice, speed, volume, engine, the reply's language)
gen = 0
lock = threading.Lock()
buf = []                   # float32 arrays waiting to be played, in order
buf_pos = 0                # read position inside buf[0]
pending = 0                # pieces queued for synthesis this generation
speaking = False
level = [0.0]
bands = [0.0] * 8              # loudness in 8 frequency bands of what is playing, for the orb
_EDGES = None
_GAINS = (0.07, 0.125, 0.21, 0.75, 0.88, 1.7, 2.3, 3.5)   # balanced on Assistant's own voice: every band moves


def band_levels(x):
    """8 log-spaced bands, 120 Hz to 7 kHz, each 0..1."""
    global _EDGES
    n = len(x)
    if n < 64:
        return [0.0] * 8
    if _EDGES is None or _EDGES[0] != n:
        f = np.fft.rfftfreq(n, 1 / RATE)
        e = np.geomspace(120, 7000, 9)
        _EDGES = (n, [(int(np.searchsorted(f, e[i])), max(int(np.searchsorted(f, e[i])) + 1, int(np.searchsorted(f, e[i + 1])))) for i in range(8)])
    m = np.abs(np.fft.rfft(x * np.hanning(n)))
    out = []
    for i, (a, b) in enumerate(_EDGES[1]):
        v = float(m[a:b].mean()) if b > a else 0.0
        out.append(min(1.0, v * _GAINS[i]))
    return out
stream = {"s": None, "idle_since": 0.0, "hold": 0.0}   # "hold": not closed before then (open_ahead)
# 14 Dec 2026, for the log only (nothing here changes what is heard): the week's log could not say how long a "stop"
# took to be silence, nor how long he was silent in the middle of an answer.
reply = {"twin": False, "n": 0}   # this reply began in the twin, so it ends in it (see synth_loop); its pieces so far
under = {"n": 0}           # samples of silence played while a piece of the answer was still being made
halt = {"t": 0.0, "ms": None, "pieces": 0, "pipe": None}   # a stop that cut sound: when it arrived, and when silence began
duck = {"target": 1.0, "g": 1.0, "until": 0.0}   # playback gain: dipped while someone may be talking over him, like a person hesitating
HUSH_SECS = 4.0            # at 0 he waits in the middle of the word; the ears end it sooner, and should they be gone he goes on by himself


def set_speaking(on):
    global speaking
    if speaking != on:
        speaking = on
        out({"e": "speaking", "on": on})
        if not on:
            level[0] = 0.0
            try:
                LEVEL.write_text("0")
            except OSError:
                pass


def callback(outdata, frames, when, status):
    global buf_pos
    o = outdata[:, 0]
    o[:] = 0
    filled = 0
    if duck["target"] == 0 and time.monotonic() > duck["until"]:
        duck["target"] = 1.0
    waits = duck["target"] == duck["g"] == 0        # (nothing of what he was saying is lost)
    with lock:
        if halt["t"] and halt["ms"] is None:
            halt["ms"] = time.monotonic() - halt["t"]       # the first block after a stop: nothing of the old sound in it
        while filled < frames and buf and not waits:
            cur = buf[0]
            n = min(frames - filled, len(cur) - buf_pos)
            mk = piece_text.get(id(cur))
            while mk and mk[0][0] < buf_pos + n:
                playing.append(mk.pop(0)[1])
            if mk is not None and not mk:
                del piece_text[id(cur)]
            o[filled:filled + n] = cur[buf_pos:buf_pos + n]
            filled += n
            buf_pos += n
            if buf_pos >= len(cur):
                buf.pop(0)
                buf_pos = 0
        if filled < frames and pending > 0 and not first["t"] and not waits:
            under["n"] += frames - filled                   # mid-answer and nothing to play: the next piece is late
    g0, tgt = duck["g"], duck["target"]
    if g0 != tgt or tgt != 1.0:
        # glide towards the target over ~80 ms (fast down, a little slower back up), never a click
        step = (0.25 if tgt < g0 else 0.12) * frames / 480
        g1 = max(tgt, g0 - step) if tgt < g0 else min(tgt, g0 + step)
        o[:] *= np.linspace(g0, g1, frames, dtype=np.float32)
        duck["g"] = g1
    if (filled or waits) and ECHO["port"]:
        # what is being played, to the ears, so they can take his own voice out of the microphone (ears/echo.py)
        try:
            n16 = frames * 2 // 3
            ref = np.interp(np.arange(n16) * 1.5, ECHO["x"] if len(ECHO["x"]) == frames else np.arange(frames), o)
            ECHO["sock"].sendto((np.clip(ref, -1, 1) * 32767).astype(np.int16).tobytes(), ("127.0.0.1", ECHO["port"]))
        except Exception:
            pass
    level[0] = min(1.0, float(np.sqrt(np.mean(o[:filled] ** 2))) * 6) if filled else 0.0
    if filled:
        b = band_levels(o[:filled])
        for i in range(8):
            bands[i] += (b[i] - bands[i]) * 0.5


import socket as _socket
ECHO = {"port": 0, "sock": _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM), "x": np.arange(480), "at": 0.0}
ECHO["sock"].setblocking(False)


def echo_port():
    """Where the ears listen for what is played (they write the port when echo cancellation is on); looked up now and then."""
    now = time.monotonic()
    if now - ECHO["at"] < 3:
        return
    ECHO["at"] = now
    try:
        f = P.data("run", "echo.port")
        ECHO["port"] = int(open(f).read().strip()) if time.time() - os.path.getmtime(f) < 7 * 86400 else 0
    except (OSError, ValueError):
        ECHO["port"] = 0


def ensure_stream(quiet=False):
    """Open the output on the current default device. Closed after a quiet spell and reopened on the next reply,
    so plugging in headphones between replies is picked up. `quiet`: opened ahead of a reply (open_ahead): a device
    that is not there is not reported from here, the reply's own piece reports it as before."""
    echo_port()
    s = stream["s"]
    if s is not None and s.active:
        return True
    try:
        if s is not None:
            s.close()
    except Exception:
        pass
    try:
        try:
            sd._terminate()
            sd._initialize()
        except Exception:
            pass
        s = sd.OutputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=480, latency="low", callback=callback)
        s.start()
        stream["s"] = s
        return True
    except Exception as exc:
        stream["s"] = None
        if not quiet:
            out({"e": "error", "message": f"audio output unavailable: {exc}"})
        return False


# 15 Dec 2026, the same week of state/logs/voice.jsonl: 97 ms of every start is not the voice at all, and 31 ms of it
# is the sound system being started again for the device (ensure_stream), then the opening of the output, paid by the
# first line after every quiet spell: the line that answers "Hey Assistant". The app now says when he is being spoken
# to or is thinking (voice/speech.js, {"op": "open"}, every two seconds while that lasts): the output is opened then,
# seconds before there is anything to say, and kept for AHEAD_SECS after the last such word. Never for good: after
# that it is closed by the same rule as ever (monitor_loop: four seconds with nothing to play).
AHEAD_SECS = 6


def open_ahead():
    """He is being spoken to: the output is opened now, so his first line does not wait for it. Nothing happens
    when it is already open (he is speaking, or it was just asked for)."""
    stream["hold"] = time.monotonic() + AHEAD_SECS
    with lock:                       # (as the player opens it: never two of them at once)
        return ensure_stream(quiet=True)


def rest_stream(now):
    """With nothing to play: the output is closed after four seconds, unless it was opened ahead of a reply a
    moment ago (open_ahead), then when that moment is over."""
    if stream["s"] is None:
        return
    if not stream["idle_since"]:
        stream["idle_since"] = now
    elif now - stream["idle_since"] > 4 and now >= stream["hold"]:
        close_stream()


def close_stream():
    s = stream["s"]
    stream["s"] = None
    if s is not None:
        try:
            s.stop()
            s.close()
        except Exception:
            pass


def buffered_secs():
    """The sound still to play, in seconds (the pauses between pieces included)."""
    with lock:
        return max(0, sum(len(a) for a in buf) - buf_pos) / RATE


def synth_loop():
    global pending
    back = []                  # the rest of a piece that was cut: made next, before anything queued
    while True:
        g, text, voice, speed, volume, engine, hint, whole = back.pop(0) if back else jobs.get() + (False,)
        if g != gen:
            continue
        rest = None
        try:
            # the gap guard (see gap_split). English only: other languages already go in shorter pieces. A piece
            # is cut once: its rest is made whole, so the tune is broken no more often than the gap needs.
            if not whole and hint in (None, "en") and languages.of_line(text) == "en":
                natural = engine == "chatterbox" and not reply["twin"] and CB.ready and CB.alive()
                by = "chatterbox" if natural else "twin" if engine == "chatterbox" else "kokoro"
                text, rest = gap_split(text, by, buffered_secs())
        except Exception:
            rest = None
        try:
            made["by"], made["why"], made["cached"] = "", "", False
            t0 = time.monotonic()
            # 14 Dec 2026: 9 of the week's 576 replies changed voice half way, 5 of them from the twin back to the
            # natural voice when it was ready again (the 22 Nov guard in adapt() only keeps it from leaving). A
            # reply that began in the twin ends in it: until the sound has run out, a stop, or a new reply.
            s = synth(text, voice, speed, engine, hint, twin=reply["twin"])
            ev = {"e": "made", "by": made["by"], "why": made["why"], "words": len(text.split()),
                  "ms": int((time.monotonic() - t0) * 1000), "cached": made["cached"] or made["by"] == "chatterbox-cache"}
            if rest:
                ev["cut"] = True                             # the start of a piece the gap guard cut
            out(ev)
            if first["t"] and not first["by"]:
                first["by"] = made["by"]
        except Exception as exc:
            out({"e": "error", "message": f"synthesis failed: {exc}"})
            s = np.zeros(0, dtype=np.float32)
        s = np.clip(s * volume, -1, 1).astype(np.float32)
        gap = np.zeros(int(pause_after(text) * RATE), dtype=np.float32)
        late = 0
        with lock:
            if g != gen:
                continue
            if rest:
                back.append((g, rest, voice, speed, volume, engine, hint, True))   # (still one piece to come: pending stays)
            else:
                pending -= 1
            if engine == "chatterbox" and made["by"] == "twin" and (not reply["n"] or made["why"] == Chatterbox.SLOW):
                reply["twin"] = True                         # it began in the twin, or the natural voice was late for a piece of it
            reply["n"] += 1
            if len(s):
                late, under["n"] = under["n"], 0
                ensure_stream()
                piece_text[id(s)] = marks(text, s)
                buf.append(s)
                buf.append(gap)
        if late:                                             # he was silent this long before this piece, mid-answer
            out({"e": "gap", "ms": int(late * 1000 / RATE), "words": len(text.split()), "by": made["by"]})


first = {"t": 0.0, "by": ""}   # a reply's start, until its first sound
piece_text = {}          # id(audio array) -> [(sample offset, sentence)] still to report as they start playing
playing = []             # sentences that just started playing, for the monitor to report


def monitor_loop():
    """Speaking flag, the voice level for the orb (20 times a second) and closing the device when idle."""
    while True:
        time.sleep(0.05)
        while playing:
            out({"e": "piece", "text": playing.pop(0)})
            if first["t"]:                                   # how long the reply took to start sounding
                out({"e": "first", "ms": int((time.monotonic() - first["t"]) * 1000), "by": first["by"]})
                first["t"], first["by"] = 0.0, ""
        if halt["t"] and (halt["ms"] is not None or time.monotonic() - halt["t"] > 2):
            if halt["ms"] is not None:
                # "ms": from the stop being asked for (speech.js sends when) to the first silent block handed to the
                # sound card; "out_ms": what the card then still holds, so silence is heard about ms + out_ms later
                try:
                    lat = int(float(stream["s"].latency) * 1000)
                except Exception:
                    lat = None
                out({"e": "stop", "ms": int(halt["ms"] * 1000 + (halt["pipe"] or 0)), "pipe_ms": halt["pipe"],
                     "out_ms": lat, "pieces": halt["pieces"]})
            halt["t"] = 0.0
        with lock:
            busy = bool(buf) or pending > 0
        if busy:
            set_speaking(True)
            stream["idle_since"] = 0.0
            try:
                LEVEL.write_text(f"{level[0]:.3f} " + ",".join(f"{v:.2f}" for v in bands))
            except OSError:
                pass
        else:
            set_speaking(False)
            rest_stream(time.monotonic())


def stop_all(asked=None, why="stop"):
    """`asked`: (when the stop was read, ms it took to arrive), for a stop he asked for: timed when it cuts sound.
    `why`: "stop", or "interrupt" for a line that takes the place of what was being said.
    26 Dec 2026, a week of logs: "he got cut off" could not be checked, only a stop that cut sound he had asked to
    stop was written down (eight in the week). Whatever is thrown away here now leaves one record: the pieces not
    made yet, the ones made and not played out, and the seconds of those (the pause after his last word is nothing)."""
    global gen, pending, buf_pos
    lost = None
    with lock:
        if asked and buf:
            halt.update(t=asked[0], ms=None, pieces=pending, pipe=asked[1])
        sound = [a for a in buf if a.any()]
        if pending or sound:
            played = buf_pos if sound and buf[0] is sound[0] else 0
            lost = {"e": "dropped", "why": why, "unmade": pending, "waiting": len(sound),
                    "secs": round(max(0, sum(len(a) for a in sound) - played) / RATE, 1)}
        reply.update(twin=False, n=0)
        under["n"] = 0
        gen += 1
        pending = 0
        buf.clear()
        piece_text.clear()
        buf_pos = 0
        duck["target"] = duck["g"] = 1.0
    try:
        while True:
            jobs.get_nowait()
    except queue.Empty:
        pass
    set_speaking(False)
    if lost:
        out(lost)


warm_q = queue.Queue()


def warm_loop():
    """Pre-renders stock phrases into the cache in the background, between replies only."""
    while True:
        text, voice, speed, engine = warm_q.get()
        while speaking or pending > 0:
            time.sleep(0.5)
        try:
            warm_one(text, voice, speed, engine)
        except Exception:
            pass


def warm_one(text, voice, speed, engine):
    if engine == "chatterbox" and CB.alive() and CB.speaks(languages.of_line(text), live=False):
        while (not CB.ready and CB.proc and CB.proc.poll() is None) or CB.game:
            time.sleep(2)          # still loading, or a game is on: wait (never take the card from a game)
        if CB.ready and not cache_key(speakable(text), CB.key(), 1.0).exists():
            synth(text, voice, speed, engine)
    elif engine == "chatterbox":
        # 14 Dec 2026: the lines the natural voice is not warmed for (his French and Portuguese stock lines, 49 of
        # them) were made ready under Kokoro's own name, which the natural-voice mode never reads: it looks under
        # its twin's name and speed. So none was ever instant there. They are made by the twin (Kokoro, on the
        # processor: the card is not touched and no other-language model is loaded for it), kept where synth()
        # looks, and like the rest never during a game or while he speaks.
        while CB.game or speaking or pending > 0:
            time.sleep(2)
        p = stand_in_key(text, voice, speed, engine)
        if p is not None and not p.exists():
            synth(text, voice, speed, engine, twin=True)
    elif len(text.split()) <= CACHE_MAX_WORDS and not cache_key(text, voice, speed).exists():
        synth(text, voice, speed)


def warm_model():
    """The first synthesis after loading (or after the PC slept) is several times slower than the rest: do one now,
    silently, so his first real reply starts at full speed."""
    try:
        kokoro.create("Ready.", voice="bm_george", speed=1.0, lang="en-gb")
    except Exception:
        pass


for fn in (synth_loop, monitor_loop, warm_loop, watch_loop):
    threading.Thread(target=fn, daemon=True).start()
warm_model()
out({"e": "ready"})

for line in sys.stdin:
    try:
        m = json.loads(line)
    except ValueError:
        continue
    op = m.get("op")
    if op == "ping":
        out({"e": "pong"})
    elif op == "wake":
        threading.Thread(target=warm_model, daemon=True).start()
    elif op == "idle":
        CB.set_idle(bool(m.get("on")))
    elif op == "prepare":
        CB.prepare(str(m.get("lang") or "en"))
    elif op == "awake":                 # he is being spoken to or is thinking: the card must not doze (the worker says why)
        if CB.ready and not CB.game and not CB.making:
            CB.send({"op": "awake", "secs": 6})
    elif op == "open":                  # he is being spoken to: the output, ahead of his first line (open_ahead)
        threading.Thread(target=open_ahead, daemon=True).start()
    elif op == "stop":
        try:
            pipe = int(time.time() * 1000 - float(m["at"]))      # how long the stop took to get here (speech.js: when it was asked)
            pipe = pipe if 0 <= pipe < 5000 else None
        except (KeyError, TypeError, ValueError):
            pipe = None
        stop_all((time.monotonic(), pipe))
    elif op == "duck":
        duck["until"] = time.monotonic() + HUSH_SECS
        try:
            duck["target"] = min(1.0, max(0.0, float(m.get("gain", 1.0))))
        except (TypeError, ValueError):
            duck["target"] = 1.0
    elif op == "warm":
        if m.get("engine") == "chatterbox":
            CB.start(m.get("engine_voice") or "", m.get("engine_langs") or [])
        for it in m.get("items") or []:
            try:
                warm_q.put((str(it["text"]), str(it.get("voice") or "bm_george"), round(float(it.get("speed", 1.1)), 2),
                            str(m.get("engine") or "kokoro")))
            except (KeyError, TypeError, ValueError):
                pass
    elif op == "say":
        if m.get("interrupt"):
            stop_all(why="interrupt")
        text = (m.get("text") or "").strip()
        voice = m.get("voice") or "bm_george"
        speed, volume = round(float(m.get("speed", 1.1)), 2), float(m.get("volume", 1.0))
        engine = str(m.get("engine") or "kokoro")
        try:
            CB.base_speed = float(m.get("base_speed") or CB.base_speed)
        except (TypeError, ValueError):
            pass
        if engine == "chatterbox":
            CB.start(m.get("engine_voice") or "", m.get("engine_langs") or [])
        elif CB.proc:
            CB.stop()              # back to Kokoro: give the GPU memory back
        with lock:
            starting = not buf and pending == 0
            parts = pieces(text, starting)
            if starting:
                reply.update(twin=False, n=0)                    # a new reply: the natural voice again, if it is there
                under["n"] = 0
            if starting and parts:
                first["t"], first["by"] = time.monotonic(), ""
            pending += len(parts)
            g = gen
        hint = languages.of_line(text) if len(text.split()) >= 5 else None   # the whole reply's language
        for s in parts:
            jobs.put((g, s, voice, speed, volume, engine, hint))
        if parts:
            set_speaking(True)
