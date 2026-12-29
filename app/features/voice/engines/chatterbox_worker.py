"""Chatterbox (Resemble AI, MIT), Assistant's natural voice: run by the voice daemon (tts_daemon.py) in its own Python
(downloads/voice-engines/chatterbox, made by setup_chatterbox.py), because it needs PyTorch and a GPU, which Assistant's own
Python does not have. One voice in every language: English through Chatterbox Turbo (fast, always loaded), other
languages through Chatterbox Multilingual given the same voice, loaded only when needed and let go when idle, so the
graphics card memory it holds (2.8 GB more) is only taken while it is used. The daemon decides when (resources.py).

  in:  {"id": 1, "text": "...", "out": "C:/.../x.npy", "voice": "", "lang": "en"}      a line to say
       {"op": "prepare"}        load the other-language model now (he just spoke another language: ready by the answer)
       {"op": "drop"}           let it go now (the card is needed elsewhere)
       {"op": "awake", "secs": 6}   he is being spoken to or is thinking: keep the card from dozing for this long
  out: {"ready": true, "sr": 24000, "gb": 1.5}  then  {"id": 1, "ok": true, "secs": 0.4} / {"id": 1, "error": "..."}
       {"e": "mtl", "loaded": true|false, "gb": 4.2}       the other-language model came or went (GPU memory now held)
Voice: "" is the model's own voice; otherwise a recording of a real person who agreed (5+ seconds, from the voice
library: config/voices, see voices.py). Each voice is prepared once, so switching is instant afterwards.
Audio is float32 at the model's rate, written to the given .npy file."""
import gc, json, os, sys, threading, time, warnings

warnings.filterwarnings("ignore")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
# (15 Dec 2026: the progress bars drawn for every line made were nearly all of a 2.9 MB chatterbox.log; the daemon
# sets these too, where it starts this worker)
os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # before numpy, which reserves 32 MB for each (tests/cases/helpers_reserve_only_what_they_use.py)
sys.stdout.reconfigure(encoding="utf-8")
sys.stdin.reconfigure(encoding="utf-8")
real_out = sys.stdout
sys.stdout = sys.stderr          # the libraries print banners: only our JSON goes to the daemon
out_lock = threading.Lock()
IDLE_DROP = 10 * 60              # unused this long, the other-language model goes (the daemon lets it go sooner when
                                 # the card or the RAM is needed): it is loaded when he speaks another language


def say(o):
    with out_lock:
        real_out.write(json.dumps(o) + "\n"); real_out.flush()


# the model's own voice as a recording, so the multilingual model can speak in it too (made once, from Turbo itself)
OWN = os.path.join(sys.prefix, "own-voice.wav")
OWN_TEXT = ("Good morning. I had a look at your calendar, and it's a quiet day, which is nice for a change. "
            "Your first meeting is at ten, and the weather looks dry until the evening. Want me to put some music on?")

# ---- no more of the graphics card than speaking needs (24 Nov 2026: "find ways to reduce GPU memory usage") ----
# Measured on Turbo: 2.68 GB held, of which 1.59 is the part that turns text into speech tokens (t3) and 0.46 the
# part that only ever listens to a voice recording to learn it (s3gen.tokenizer). So: t3 in half precision (same
# transcripts on 21 test lines, several the same sample for sample, and not slower), and the listener kept in
# ordinary memory, on the card only for the second a new voice is learnt. 1.41 GB held instead of 2.68.
# The other-language model: only the listener leaves (half precision made it a seventh slower).
SLIM = {"turbo": False}


# 15 Dec 2026, a week of logs: every load asked the model's website first (238 "Fetching files" lines), although the
# files have been on the disk since the day it was installed: slower, and no natural voice at all with the connection
# down. So a model whose files are here is loaded from them, the library told to stay offline for that load only;
# online as before when they are missing (a first run) or will not load (a file gone).
def have_model(repo, cache=None):
    """The Hub's cache on this disk already holds a copy of this model (a snapshot with files in it)."""
    root = cache or os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    snaps = os.path.join(root, "models--" + repo.replace("/", "--"), "snapshots")
    try:
        return any(os.listdir(os.path.join(snaps, d)) for d in os.listdir(snaps))
    except OSError:
        return False


def go_offline(on):
    """Tell the Hub library to use only what is on the disk, or the network again (it reads the setting when it is
    first imported, so the value it keeps is set as well)."""
    os.environ["HF_HUB_OFFLINE"] = "1" if on else "0"
    try:
        import huggingface_hub.constants as c
        c.HF_HUB_OFFLINE = bool(on)
    except Exception:
        pass


def local_first(load, repo, have=None, offline=None):
    """load() with the network left alone when the model's files are already here; online when they are missing, or
    when they would not load from the disk. A failure online is the caller's, as before."""
    have, offline = have or have_model, offline or go_offline
    if have(repo):
        offline(True)
        try:
            return load()
        except Exception as e:
            print(f"local files of {repo} did not load ({type(e).__name__}: {e}): asking online", file=sys.stderr)
        finally:
            offline(False)
    return load()


def pin(lib, revision):
    """The library fetches its model as it is on that day; this one is known to speak (23 Dec 2026: the project is no
    longer maintained, so nobody would put right what changed under it)."""
    fetch = lib.snapshot_download
    lib.snapshot_download = lambda **kw: fetch(**{**kw, "revision": revision})


def trim():
    """Hand back the ordinary memory loading left behind and speaking never touches again (measured: 3.3 GB held
    after loading, 0.12 GB used to speak). What is needed comes straight back. Windows only."""
    if os.name != "nt":
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        ctypes.windll.psapi.EmptyWorkingSet(ctypes.c_void_p(k.GetCurrentProcess()))
    except Exception:
        pass


def halve(conds):
    """A voice's conditioning for t3 in half precision, like t3 itself."""
    for k, v in vars(conds.t3).items():
        if torch.is_tensor(v) and v.is_floating_point():
            setattr(conds.t3, k, v.half())
    return conds


def off_card(model):
    """The part that learns a voice from a recording leaves the card; the model then says where it is by the part
    that speaks (the library asks the listener)."""
    cls = type(model.s3gen)
    if not getattr(cls, "_by_flow", False):
        cls.device = property(lambda self: next(self.flow.parameters()).device)
        cls._by_flow = True
    model.s3gen.tokenizer.cpu()


def learn(model, ref, **kw):
    """Learn a voice from its recording: the listener comes to the card for the moment."""
    tk = model.s3gen.tokenizer
    tk.to(next(model.s3gen.flow.parameters()).device)
    try:
        with torch.inference_mode():     # (without it the voice keeps everything that was computed to learn it:
            model.prepare_conditionals(ref, **kw)        # 0.26 GB of the card per voice, measured)
    finally:
        if getattr(type(model.s3gen), "_by_flow", False):
            tk.cpu()
            torch.cuda.empty_cache()
    if model is turbo and SLIM["turbo"]:
        halve(model.conds)


def slim_turbo():
    try:
        turbo.t3.cpu()                   # by way of ordinary memory, so the card's room is given back whole
        torch.cuda.empty_cache()
        turbo.t3.half().cuda()
        halve(turbo.conds)
        off_card(turbo)
        SLIM["turbo"] = True
        with torch.inference_mode():
            w = turbo.generate("Ready.")
        if not torch.isfinite(w).all():
            raise ValueError("half precision gave no sound")
    except Exception as e:               # this card or this version cannot: as before, in full
        print(f"slim: {type(e).__name__}: {e}", file=sys.stderr)
        SLIM["turbo"] = False
        turbo.t3.float().cuda()
        turbo.s3gen.tokenizer.cuda()
        for k, v in vars(turbo.conds.t3).items():
            if torch.is_tensor(v) and v.is_floating_point():
                setattr(turbo.conds.t3, k, v.float())
    gc.collect()
    torch.cuda.empty_cache()


try:
    import numpy as np, torch
    import chatterbox.tts_turbo as _turbo_lib
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    pin(_turbo_lib, "749d1c1a46eb10492095d68fbcf55691ccf137cd")
    TURBO_REPO = getattr(_turbo_lib, "REPO_ID", "ResembleAI/chatterbox-turbo")     # (where the library gets it from)
    if not torch.cuda.is_available():
        say({"ready": False, "error": "no CUDA GPU: Chatterbox would be too slow"}); sys.exit(1)
    turbo = local_first(lambda: ChatterboxTurboTTS.from_pretrained(device="cuda"), TURBO_REPO)
    slim_turbo()
    with torch.inference_mode():
        turbo.generate("Ready.")     # the first generation is slow: do it now, not on his first reply
    if not os.path.exists(OWN):
        import soundfile as sf
        w = turbo.generate(OWN_TEXT)
        sf.write(OWN, w.squeeze(0).float().cpu().numpy(), turbo.sr)
except SystemExit:
    raise
except Exception as e:
    say({"ready": False, "error": f"{type(e).__name__}: {e}"[:300]}); sys.exit(1)

gb = lambda: round(torch.cuda.memory_reserved() / 1024 ** 3, 2)
turbo_voices = {"": turbo.conds}     # voice file -> Turbo's conditioning for it
cur = {"turbo": "", "mtl": None}
M = {"model": None, "voices": {}, "used": 0.0, "error": None}
mtl_lock = threading.Lock()          # loading / generating / dropping the other-language model
loading = threading.Event()


def load_mtl():
    with mtl_lock:
        if M["model"] is not None:
            return
        loading.set()
        try:
            import chatterbox.mtl_tts as _mtl_lib
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS
            pin(_mtl_lib, "5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18")
            m = local_first(lambda: ChatterboxMultilingualTTS.from_pretrained(device=torch.device("cuda")),
                            getattr(_mtl_lib, "REPO_ID", "ResembleAI/chatterbox"))
            if os.path.exists(OWN):
                with torch.inference_mode():
                    m.prepare_conditionals(OWN, exaggeration=0.5)
                M["voices"][""] = m.conds
                cur["mtl"] = ""
            off_card(m)
            torch.cuda.empty_cache()
            trim()                                            # (before its first line, which brings back what it needs)
            with torch.inference_mode():
                m.generate("Bonjour.", language_id="fr")      # its first generation is slow: now, not on his reply
            M["model"], M["error"], M["used"] = m, None, time.monotonic()
            say({"e": "mtl", "loaded": True, "gb": gb()})
        except Exception as e:
            M["error"] = f"{type(e).__name__}: {e}"[:300]
        finally:
            loading.clear()


def drop_mtl():
    with mtl_lock:
        if M["model"] is None:
            return
        M["model"], M["voices"], cur["mtl"] = None, {}, None
        gc.collect()
        torch.cuda.empty_cache()
        say({"e": "mtl", "loaded": False, "gb": gb()})
    if r_idle():
        trim()


last_line = [time.monotonic()]
r_idle = lambda: time.monotonic() - last_line[0] > 20      # no line just now: nothing to slow down


def idle_loop():
    while True:
        time.sleep(30)
        if M["model"] is not None and time.monotonic() - M["used"] > IDLE_DROP:
            drop_mtl()


# The graphics card dozes after about five seconds without work, and what is asked of it next is slower while it
# wakes (24 Nov 2026, measured: his first line of a reply 130 to 160 ms late, a transcription 60 to 95 ms). So while
# he is being spoken to or is thinking, 60 ms of work every 2.5 s keeps it awake (measured: the delay is gone); the
# rest of the day it dozes as before.
AWAKE = {"until": 0.0, "at": 0.0, "busy": False, "x": None}


def awake_loop():
    while True:
        time.sleep(0.2)
        now = time.monotonic()
        if now >= AWAKE["until"] or AWAKE["busy"] or now - AWAKE["at"] < 2.5:
            continue
        AWAKE["at"] = now
        try:
            if AWAKE["x"] is None:
                AWAKE["x"] = torch.randn(2048, 2048, device="cuda", dtype=torch.half)
            x = AWAKE["x"]
            while time.monotonic() - now < 0.06 and not AWAKE["busy"]:
                (x @ x).sum().item()
        except Exception:
            AWAKE["until"] = 0.0


def stamp(voice):
    """A recording and when it last changed: a voice cleaned or remade (voices.py) is learnt again, not the old one."""
    try:
        return f"{voice}@{os.path.getmtime(voice)}" if voice else ""
    except OSError:
        return voice


def use_turbo(voice):
    k = stamp(voice)
    if k == cur["turbo"]:
        return
    if k not in turbo_voices:
        if not os.path.exists(voice):
            raise FileNotFoundError(f"voice recording not found: {voice}")
        learn(turbo, voice, norm_loudness=False)
        turbo_voices[k] = turbo.conds
    turbo.conds, cur["turbo"] = turbo_voices[k], k


def say_mtl(text, voice, lang):
    if M["model"] is None:
        load_mtl()
    with mtl_lock:
        m = M["model"]
        if m is None:
            raise RuntimeError(M["error"] or "the other-language voice is not loaded")
        k = stamp(voice)
        if k != cur["mtl"]:
            if k not in M["voices"]:
                ref = voice or OWN           # his own voice: the recording Turbo made of itself
                if not os.path.exists(ref):
                    raise FileNotFoundError(f"voice recording not found: {ref}")
                learn(m, ref, exaggeration=0.5)
                M["voices"][k] = m.conds
            m.conds, cur["mtl"] = M["voices"][k], k
        M["used"] = time.monotonic()
        w = m.generate(text, language_id=lang, exaggeration=0.5, cfg_weight=0.5)
        return w, m.sr


# The voice he uses is learnt now (the daemon names it), then the memory loading left behind is handed back, then
# two lines are made so that what speaking needs is in memory again: his first reply waits for none of it.
try:
    if len(sys.argv) > 1 and sys.argv[1] and os.path.exists(sys.argv[1]):
        use_turbo(sys.argv[1])
except Exception as e:
    print(f"voice at start: {type(e).__name__}: {e}", file=sys.stderr)
trim()
with torch.inference_mode():
    turbo.generate(OWN_TEXT)         # (a long one: a first long reply was 0.27 s late after two short ones)
    turbo.generate("Ready.")

threading.Thread(target=idle_loop, daemon=True).start()
threading.Thread(target=awake_loop, daemon=True).start()
say({"ready": True, "sr": int(turbo.sr), "device": "cuda", "gb": gb()})

for line in sys.stdin:
    try:
        r = json.loads(line)
    except ValueError:
        continue
    if r.get("op") == "prepare":
        M["used"] = time.monotonic()         # he just spoke another language: the ten minutes count from now
        if M["model"] is None and not loading.is_set():
            threading.Thread(target=load_mtl, daemon=True).start()
        continue
    if r.get("op") == "drop":
        threading.Thread(target=drop_mtl, daemon=True).start()
        continue
    if r.get("op") == "awake":
        AWAKE["until"] = time.monotonic() + max(0.0, min(10.0, float(r.get("secs") or 6)))
        continue
    AWAKE["busy"] = True
    try:
        t0 = last_line[0] = time.monotonic()
        voice, lang = r.get("voice") or "", (r.get("lang") or "en").lower()
        with torch.inference_mode():
            if lang == "en":
                use_turbo(voice)
                w, sr = turbo.generate(str(r["text"])), turbo.sr
            else:
                w, sr = say_mtl(str(r["text"]), voice, lang)
        y = w.squeeze(0).float().cpu().numpy().astype(np.float32)
        if sr != turbo.sr:
            y = np.interp(np.linspace(0, len(y) - 1, int(len(y) * turbo.sr / sr)), np.arange(len(y)), y).astype(np.float32)
        np.save(r["out"], y)
        say({"id": r.get("id"), "ok": True, "secs": round(time.monotonic() - t0, 3)})
    except Exception as e:
        say({"id": r.get("id"), "error": f"{type(e).__name__}: {e}"[:300]})
    finally:
        AWAKE["busy"], AWAKE["at"] = False, time.monotonic()     # (a line just made: the card is awake)
