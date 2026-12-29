"""22 Nov 2026: Kokoro sounded robotic, so English can be spoken by Chatterbox (more natural, on the GPU, in its own
Python). It must never cost him a reply: until it is ready, when it errors, hangs or is missing, the line is said by
Kokoro at once. Other languages stay Kokoro (Chatterbox Turbo is English only). Tested with a fake worker."""
import ast, json, os, queue, re, subprocess, sys, tempfile, threading, time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FAKE = r'''
import json, sys, time, numpy as np
mode = sys.argv[1] if len(sys.argv) > 1 else "ok"
if mode == "nogpu":
    print(json.dumps({"ready": False, "error": "no CUDA GPU"}), flush=True); sys.exit(1)
if mode == "slowstart":
    time.sleep(3)
print(json.dumps({"ready": True, "sr": 48000}), flush=True)
for line in sys.stdin:
    r = json.loads(line)
    if mode == "hang":
        time.sleep(60)
    if mode == "err":
        print(json.dumps({"id": r["id"], "error": "CUDA out of memory"}), flush=True); continue
    np.save(r["out"], (np.sin(np.arange(48000) / 8) * 0.5).astype(np.float32))
    print(json.dumps({"id": r["id"], "ok": True}), flush=True)
'''


def load(tmp):
    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    keep = [n for n in tree.body if (isinstance(n, ast.ClassDef) and n.name == "Chatterbox")
            or (isinstance(n, ast.FunctionDef) and n.name in ("trim", "kill_tree"))]
    events = []

    class FakeP:
        STATE = tmp
        @staticmethod
        def data(*parts):
            f = os.path.join(tmp, *parts); os.makedirs(os.path.dirname(f), exist_ok=True); return f
    ns = {"os": os, "json": json, "time": time, "queue": queue, "threading": threading, "subprocess": subprocess,
          "np": np, "P": FakeP, "out": events.append, "RATE": 24000, "CB_RMS": 0.075, "CB_LANGS": {"en", "fr"}, "CB_SLOW": 0.95, "MTL_WAIT": 10,
          "IDLE_KEEP_GB": 4.0, "IDLE_VOICE_GB": 2.5, "MTL_ROOM": 4.0, "RELOAD_WAIT": 3, "speaking": False, "pending": 0,
          "CB_REST": (600, 1800, 7200, 21600)}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "tts_daemon", "exec"), ns)
    return ns, events, src


def run(check):
    tmp = tempfile.mkdtemp(prefix="assistant-engine-")
    fake = os.path.join(tmp, "fake_worker.py")
    open(fake, "w", encoding="utf-8").write(FAKE)
    ns, events, src = load(tmp)

    def engine(mode):
        ns["CB_PY"], ns["CB_WORKER"] = sys.executable, fake
        cb = ns["Chatterbox"]()
        # the mode travels as the "voice" argument of the fake worker
        def start(voice_file=None, _cb=cb):
            if _cb.proc and _cb.proc.poll() is None or time.monotonic() < _cb.down_until:
                return
            _cb.proc = subprocess.Popen([sys.executable, "-u", fake, mode], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
            _cb.ready = False
            threading.Thread(target=_cb.read, args=(_cb.proc,), daemon=True).start()
        cb.start = start
        start()
        return cb

    def wait_ready(cb, secs=8):
        t = time.time()
        while not cb.ready and time.time() - t < secs:
            time.sleep(0.05)
        return cb.ready

    # (15 Dec 2026: until then a line waited here for the load, up to thirty seconds after a start; now it waits only
    # when the natural voice is nearly ready, else the twin says it at once: tests/cases/first_line_not_kept_waiting.py)
    cb = engine("slowstart")
    t = time.time(); s = cb.make("Hello there.")
    check("while it is still loading and not nearly ready, the line is not kept waiting (the twin says it at once)",
          s is None and time.time() - t < 0.5, f"{time.time() - t:.2f}s")
    wait_ready(cb)
    s = cb.make("Hello there.")
    ok = cb.ready
    check("once ready it speaks, resampled to the player's rate and brought to Kokoro's loudness",
          ok and s is not None and abs(len(s) - 24000) < 2000 and abs(float(np.sqrt(np.mean(s ** 2))) - 0.075) < 0.01,
          f"{None if s is None else (len(s), round(float(np.sqrt(np.mean(s ** 2))), 3))}")
    cb.stop()

    cb = engine("err"); wait_ready(cb)
    r = [cb.make("One."), cb.make("Two."), cb.make("Three.")]
    check("an error on a line: that line is Kokoro's; after three in a row it rests for a few minutes",
          r == [None, None, None] and cb.down_until > time.monotonic() + 200, str(events[-1:]))
    cb.stop()

    cb = engine("hang"); wait_ready(cb)
    ns_t = time.time(); r = cb.make("Are you there?")
    check("if it hangs, the line is Kokoro's after at most 12 seconds and it is restarted later",
          r is None and time.time() - ns_t < 20 and cb.proc is None, f"{time.time() - ns_t:.1f}s")

    # (as long as the process takes to start and say so: on a slow PC that is more than a second and a half)
    cb = engine("nogpu"); t = time.time()
    while time.time() - t < 15 and not any("no CUDA GPU" in str(e) for e in events):
        time.sleep(0.1)
    # (the figure is 500, not the 600 it was until round 7, and for a reason: a load that fails used to rest the engine
    # for six hours, and now rests it ten minutes the first time, longer each time after: tts_daemon.py, CB_REST =
    # (600, 1800, 7200, 21600). down_until is set to "now + 600" before this line runs, so "more than 600 from now" can
    # never hold for a first failure; 500 says "about ten minutes, not the two to five of a line that failed". Read
    # 15 Dec 2026, when the change of figure was found without its reason.)
    check("no GPU: it says why once and stays off (Kokoro for everything)",
          not cb.ready and cb.down_until > time.monotonic() + 500 and any("no CUDA GPU" in str(e) for e in events), str(events[-1:]))

    check("one voice in every language: all his languages go to it (22 Nov: two voices in one conversation felt weird); "
          "only a missing or broken install falls back to Kokoro",
          'engine == "chatterbox" and CB.speaks(lang) and CB.alive()' in src
          and "return self.mtl or free is None or free >= MTL_ROOM" in src and '"lang": lang' in src
          and "os.path.exists(CB_PY)" in src, "")
    check("after a restart a reply waits for the natural voice only when it is nearly ready (15 Dec 2026: up to 30 s of silence)",
          "CB_WAIT" not in src and "if not self.load_known or not self.load_started or left > RELOAD_WAIT:" in src and "while not self.ready and self.proc" in src, "")
    sp = open(os.path.join(ROOT, "app", "features", "voice", "speech.js"), encoding="utf-8").read()
    check("among the voices, choosing one of Kokoro's voices (George...) switches back to Kokoro, choosing Chatterbox "
          "switches to it, and Chatterbox is only offered once it is installed",
          "settings.voiceEngine = 'kokoro'" in sp and "settings.voiceEngine = 'chatterbox'" in sp
          and "(hasChatterbox() ? ['chatterbox', ...Object.keys(library())] : VOICES)" in sp, "")
    check("back on Kokoro, the GPU memory Chatterbox held is given back", "CB.stop()              # back to Kokoro" in src, "")
    check("only one natural-voice worker ever runs (22 Nov: the reply, the warm-up and the watcher started two, 6 GB "
          "twice), and stopping it ends its whole process tree (a venv's python is a launcher)",
          "with self.start_lock:" in src and '"taskkill", "/T", "/F"' in src, "")

    # 22 Nov 2026: low power stopped the natural voice while a line was being made; that line waited 12 s for the
    # killed worker, was counted as a failure, and the voice was rested 2 minutes after he went back to automatic
    cb = engine("hang"); wait_ready(cb)
    res = {}
    th = threading.Thread(target=lambda: res.setdefault("r", cb.make("A line being made.")))
    th.start(); time.sleep(0.5)
    t0 = time.time(); cb.stop(); th.join(14)
    check("a natural voice stopped on purpose (a mode he chose, the card needed) is not a failure: the line goes to "
          "the twin at once and the voice is not rested", res.get("r") is None and time.time() - t0 < 3
          and cb.down_until < time.monotonic(), f"{time.time() - t0:.1f}s, rested {cb.down_until > time.monotonic()}")
    check("loading back after a mode, a line waits only if it is nearly ready (22 Nov: an 8 s silence, then the twin "
          "anyway); otherwise the twin says it at once", "left > RELOAD_WAIT" in src and "self.load_secs = round(" in src, "")
    sp = open(os.path.join(ROOT, "app", "features", "voice", "speech.js"), encoding="utf-8").read()
    check("lines held while he talks, said together after, never cut each other off (22 Nov: a mode's interrupt ended "
          "the time answer held before it)", "interrupt: i === 0 && !!h.opts.interrupt" in sp, "")
    check("a mode he chose never changes the voice mid-reply (only a real emergency does)",
          'return self.ram_critical or (self.level >= 3 and (self.snap or {}).get("mode") != "low")' in src
          and "or (self.ready and self.proc is not None and not self.urgent())" in src, "")
    check("his status says when the natural voice is loading back (22 Nov: it still said low mode after automatic)",
          "chatterbox-loading" in src and "loading back" in open(os.path.join(ROOT, "app", "core", "engine", "run", "pcmode.js"), encoding="utf-8").read(), "")
    check("twins from an older search are found again by the better one (each voice he picks gets its own)",
          "def twin_current" in src and "TWIN_VERSION" in open(os.path.join(ROOT, "app", "features", "voice", "engines", "twin.py"), encoding="utf-8").read(), "")
    check("his other languages' model is loaded when he speaks one (24 Nov, his choice: around the clock it held 3.4 GB "
          "of the card), and goes when a game or anything else needs the memory", "def preload(self)" not in src
          and "def prepare(self, lang)" in src and "self.game and free is not None and free < 4.0" in src, "")
    check("a short sentence takes the reply's language (22 Nov: \"Lisbonne.\" alone was said with an English accent)",
          "lang = hint" in src and "hint = languages.of_line(text) if len(text.split()) >= 5" in src, "")
    check("idle, the other languages go first when the card is tight, the natural voice only when really tight "
          "(22 Nov: 4.1 GB free let it go and \"Hey Assistant\" got the twin)", "IDLE_VOICE_GB = 2.5" in src
          and "idle and the card tight: the other languages go first" in src, "")
    check("a line in the twin because he chose low power says so, not that the card was full (22 Nov: the report sent "
          "the nightly review after a memory problem that was not there)", '"low power mode (his choice)"' in src, "")

    # 24 Nov 2026: a line in a language he did not speak waited ten seconds in silence for its model
    cb = ns["Chatterbox"](); sent = []
    cb.ready, cb.send = True, sent.append
    t = time.monotonic(); r = cb.make("Bonjour.", "fr"); took = time.monotonic() - t
    check("a line in another language whose model is not nearly loaded goes to the twin at once, and the model loads for the next ones",
          r is None and took < 0.5 and sent == [{"op": "prepare"}] and cb.mtl_started > 0, f"{r} {took:.2f} {sent}")
    cb.mtl_started = time.monotonic() - 9.5
    t = time.monotonic(); r = cb.make("Bonjour.", "fr"); took = time.monotonic() - t
    check("...and waits for it when it is nearly there (no change of voice for a second or two), never past its limit",
          r is None and 2.0 < took < 4.0, f"{r} {took:.2f}")
    cb.mtl_started = time.monotonic() - 120
    check("...a load that never answered is asked for again", cb.load_mtl() > 9 and time.monotonic() - cb.mtl_started < 1, "")
