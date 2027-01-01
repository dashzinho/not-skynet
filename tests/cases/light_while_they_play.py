"""27 Dec 2026, measured with a game open: with it in front the assistant took under one percent of the processor and
1.5 GB of the graphics card, but every look away from the game set his screen turning again (up to 0.7 GB more), and the
natural voice kept its 2 GB for five minutes after each word. A game now counts for as long as it is open (half an
hour without being in front ends that), the voice rests after one unused minute meanwhile, and while it comes back his
screen shows him waking up."""
import json, os, re, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDLE = r"""const path = require('path'), { mock } = require('node:test'), root = process.argv[1];
function world(idleAfter, res, due) {
  mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 11, 27, 10, 0).getTime() });
  const hs = {}, ear = [], voice = [], t0 = Date.now(), at = () => Math.round((Date.now() - t0) / 60e3);
  const J = { settings: { idleAfter }, s: {}, P: { data: (...p) => { if (due) require('fs').writeFileSync(process.argv[2], JSON.stringify([{ due: t0 / 1000 + due, text: 'x' }])); return due ? process.argv[2] : path.join(root, 'no-such-folder', ...p); } }, log: () => {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { (hs[e] || []).forEach((f) => f(a)); },
    tellEar: (c) => /^asleep/.test(c) || ear.push(`${at()}: ${c}`), ttsWrite: (o) => voice.push(`${at()}: ${o.op} ${o.on ? 1 : 0}`), isSpeaking: () => false };
  require(path.join(root, 'app/core/engine/run/idle.js'))(J); J.emit('pc:resources', res);
  for (let i = 0; i < 24; i++) mock.timers.tick(20e3);
  const before = voice.slice(); J.emit('addressed'); const r = { voice: before, ear, woken: voice.slice(before.length) }; mock.timers.reset(); return r;
}
console.log(JSON.stringify({ game: world(5, { mode: 'auto', playing: 'made-up.exe' }), none: world(5, { mode: 'auto', playing: null }), max: world(5, { mode: 'max', playing: 'made-up.exe' }), never: world(0, { mode: 'auto', playing: 'made-up.exe' }), late: world(5, { mode: 'auto', playing: null }, -600), soon: world(5, { mode: 'auto', playing: null }, 420) }));
process.exit(0);"""
FLAGS = r"""const fs = require('fs'), src = fs.readFileSync(process.argv[1] + '/app/features/screen/desktop.js', 'utf8'), fn = /function orbFlags\(\) \{[\s\S]*?\n  \}/.exec(src)[0];
let voice, muted = false; const L = { isQuiet: () => false }, jobsRunning = () => 0, fullScreenNow = () => false;
const J = { ear: { ready: true, mic: 'x', lost: false, error: '' }, s: { earState: 'standby' }, isMuted: () => muted, harnessDownFor: () => 0, mindRefused: () => false, sessionReady: () => true, voiceDown: () => '', running: { get: () => ({ voice }) } };
eval(fn + '; globalThis.f = orbFlags');
const out = []; for (const [state, ago, m, detail] of [['ready', 1, false], ['off', 1, false, 'idle, let go for the PC'], ['off', 1, false, 'the lighter twin is speaking'], ['off', 1, true, 'idle, let go for the PC'], ['loading', 30, false], ['loading', 80, false], ['loading', 120, false], ['loading', 3, true]]) { voice = { state, detail, took: 60000, since: Date.now() - ago * 1000 }; muted = m; const r = f(); out.push([r.wakes, r.sleeps, r.back, r.ready]); }
voice = undefined; muted = false; J.ear.rest = 'off'; { const r = f(); out.push([r.wakes, r.sleeps, r.back, r.ready]); } J.ear.rest = 'back'; J.ear.restAt = Date.now() - 2000; { const r = f(); out.push([r.wakes, r.sleeps, r.back, r.ready]); } J.ear.rest = ''; J.idleMode = { on: () => true }; { const r = f(); out.push([r.wakes, r.sleeps, r.back, r.ready]); } J.idleMode = null;
voice = undefined; muted = false; out.push([f().wakes, f().sleeps, f().back, f().ready]); console.log(JSON.stringify(out));"""


def node(js, *a):
    r = subprocess.run(["node", "-e", js, ROOT, *a], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except (ValueError, IndexError):
        return None, (r.stderr or r.stdout)[-400:]


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import resources
    t, open_ = [0.0], {7: "made-up.exe"}
    p = resources.Playing(lambda pid: open_.get(pid, ""), lambda: t[0])
    got = [p.feed(None, 0), p.feed("made-up.exe", 7)]
    t[0] = 600; got.append(p.feed(None, 9))
    t[0] = 1000; got += [p.feed("made-up.exe", 7)]
    t[0] = 2700; got.append(p.feed(None, 9))
    t[0] = 2900; got.append(p.feed(None, 9))
    check("a game counts while it is open, also when they look at something else, until half an hour without it",
          got == [None, "made-up.exe", "made-up.exe", "made-up.exe", "made-up.exe", None], str(got))
    p.feed("made-up.exe", 7); open_.clear()
    check("...and is over as soon as it is closed", p.feed(None, 9) is None, str(p.exe))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        o, err = node(IDLE, os.path.join(tmp, "reminders.json"))
    check("with a game open voice and hearing rest after one unused minute; without one as before",
          bool(o) and o["game"]["voice"] == ["1: idle 1"] and o["game"]["ear"][:1] == ["1: idle 1"] and o["none"]["ear"] == [] and o["none"]["voice"] == ["5: idle 1"], err or str(o))
    check("...at full power as set; never, when that is set", bool(o) and o["max"]["voice"] == ["5: idle 1"] and o["never"]["voice"] == [], err or str(o))
    check("a reminder about to come wakes the voice for it; one long past, not said yet, does not hold it",
          bool(o) and o["late"]["voice"] == ["5: idle 1"] and o["soon"]["voice"] == ["5: idle 1", "6: idle 0"], err or str((o["late"], o["soon"])))
    check("...and his name wakes both", bool(o) and o["game"]["woken"] == ["8: idle 0"] and o["game"]["ear"][1:] == ["8: idle 0"], err or str(o))
    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    fn = re.search(r"    def wanted_elsewhere\(self, snap\):.*?(?=\n    def )", src, re.S).group(0)
    ns = {"resources": resources, "IDLE_VOICE_GB": 2.5}
    exec("class V:\n" + fn, ns)
    room = {"gpu_free_gb": 9.0, "ram_free_gb": 20.0, "ram_total_gb": 32.0}
    f = lambda **k: ns["V"]().wanted_elsewhere({**room, **k})
    check("unused, it leaves the card to an open game however much is free, and without a game stays while there is room",
          [f(mode="auto", playing="made-up.exe"), f(mode="max", playing="made-up.exe"), f(mode="auto")] == [True, False, False], "")
    ears = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    pick = lambda name: re.search(rf"^def {name}\(.*?(?=^\S)", ears, re.S | re.M).group(0)
    said, slow = [], threading.Event()

    class Model:
        def __init__(self, kind): self.kind = kind
        def detect_language(self, pcm): return "en", 1.0, [("en", 1.0)]
        def transcribe(self, pcm, **k): return [type("S", (), {"text": self.kind, "no_speech_prob": 0.0, "avg_logprob": -0.1, "compression_ratio": 1.0})()], None
    loads = []
    def load(kind):
        loads.append(kind)
        if kind == "gpu": slow.wait(5)
        return Model(kind)
    e = {"threading": threading, "np": __import__("numpy"), "time": time, "HEAR_SERVER": None, "models": {"cpu": None, "gpu": Model("gpu")}, "on_gpu": True, "whisper": None, "moving": threading.RLock(),
         "BACK": threading.Event(), "BACK_MOST": 5, "_load": load, "emit": lambda *a, **k: said.append(a), "GPU_MODEL": "g", "WHISPER_MODEL": "c", "IDLE": False, "CFG": {"gpu": 1}, "gpu_busy": lambda: 0,
         "LANGS": ("en",), "LAST": {}, "SURE": threading.local(), "expect": lambda: None, "hotwords": lambda: None, "clean": lambda t: t}
    e["BACK"].set(); e["whisper"] = e["models"]["gpu"]
    for name in ("use", "_use", "memory_wanted", "set_idle", "_transcribe"):
        exec(pick(name), e)
    was = resources.snapshot, resources.gpu_level, resources.trim_memory
    snap = {"gpu_free_gb": 9.0, "ram_free_gb": 20.0, "ram_total_gb": 32.0, "mode": "auto", "playing": None}
    resources.snapshot, resources.gpu_level, resources.trim_memory = lambda: snap, lambda: 1, lambda: None
    try:
        e["set_idle"](True); kept = e["on_gpu"]; e["set_idle"](False); e["BACK"].wait(5)
        snap["playing"] = "made-up.exe"; e["set_idle"](True); left = not e["on_gpu"] and e["models"]["gpu"] is None
        e["set_idle"](False); pcm = e["np"].zeros(1600, dtype="int16")
        quick = e["_transcribe"](pcm, "en", True)
        threading.Timer(0.3, slow.set).start(); more = threading.Thread(target=e["use"], args=("gpu",)); more.start()
        asked = e["_transcribe"](pcm, "en"); more.join(5)
    finally:
        resources.snapshot, resources.gpu_level, resources.trim_memory = was
    check("at rest the hearing leaves the card to an open game however much is free, and without a game stays", kept and left, str((kept, left)))
    check("...called again, his request waits for the good model, which is loaded once; a quick check does not wait", (quick, asked, loads) == ("cpu", "gpu", ["cpu", "gpu"]), str((quick, asked, loads)))
    o, err = node(FLAGS)
    no, gone = [False, False, 0, True], [False, True, 0, False]
    check("his screen is told what is loaded: let go, on its way and how far (by how long it took last time), not for ever when that fails; a voice that is off for good is not asleep; idle is, with his models still there; and he is ready only with all of him there, his voice included",
          o == [no, gone, no, [False, True, 0, True], [True, False, .5, False], [True, False, .92, False], no, no, [False, True, 0, False], [True, False, .5, False], [False, True, 0, True], no], err or str(o))
    web = lambda n: open(os.path.join(ROOT, "app", "features", "screen", "os", "web", n), encoding="utf-8").read()
    check("...and shows it without a word, in a picture that never stands still",
          "Waking up" not in web("assistant.js") and "Getting ready" not in web("assistant.js") and "light.loaded(d.ready" in web("assistant.js") and "unseen" not in web("light.js") and "resting = (now) => !S.wakes" in web("light.js"), "")
