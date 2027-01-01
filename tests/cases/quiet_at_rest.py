"""24 Nov 2026: "memory and GPU and CPU usage optimisation is very important". Measured at rest, nobody using him:
the desktop orb asked the app for its state twenty times a second while it could not even be seen (the stage stands in
for it), and the app answered every one; the app built the stage's state sixteen times a second to find it unchanged;
a page closed on the stage kept its charts, timers and memory for as long as the stage ran; the other-language voice
model held 3.4 GB of the graphics card through every night. Each now costs what the moment needs."""
import ast, json, os, re, subprocess, types

from cases.stage_space import on_screen

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    orb = src("app", "features", "screen", "orb.pyw")
    fn = next(n for n in ast.parse(orb).body if isinstance(n, ast.FunctionDef) and n.name == "poll_wait")
    mod = types.ModuleType("m"); exec(compile(ast.Module(body=[fn], type_ignores=[]), "orb", "exec"), mod.__dict__)
    base = {"ok": True, "speaking": False, "thinking": False, "ear": "standby", "fx": None, "main": False, "card": None}
    w = lambda **k: mod.poll_wait({**base, **k})
    check("the desktop orb asks the app as often as there is something to see: twenty a second while he talks, listens or thinks",
          w(speaking=True) == 0.05 and w(ear="listening") == 0.05 and w(thinking=True) == 0.05 and w(fx={"k": "wake"}) == 0.05 and w(card={"x": 1}) == 0.05)
    check("...a few times a second at rest, twice a second while it cannot be seen (the stage or the window stands in), once a second while the app is away",
          w() == 0.15 and w(main=True) == 0.5 and w(ok=False) == 1.0 and w(main=True, ear="listening") == 0.05)
    dk = src("app", "features", "screen", "desktop.js")
    check("the app looks at the stage's state four times a second at rest, sixteen while something moves",
          "if (++stageTick % 4 && !stageBusy()) return;" in dk and "const stageBusy = () => J.isSpeaking() || J.s.thinking" in dk)
    check("a message for every window is not even built when no window takes it", "c.send(j || (j = JSON.stringify(msg)))" in src("app", "core", "engine", "run", "server.js"))
    s = on_screen("""const drawing = () => window.screenOf.drawing();
      state({}); await wait(30000); out.rest = drawing(); sent.length = 0; await wait(180000); out.said = sent.map((m) => m.t).filter((t) => t !== 'home' && t !== 'stagevitals'); out.asked = sent.length;
      state({ speaking: true, vlev: .5, cap: { said: 'Yes?' } }); await wait(500); out.busy = drawing(); state({ cap: {} }); await wait(30000);
      show('over', 'a', '<h1>A</h1>'); show('detail', 'b', '<h1>B</h1>'); await wait(1000); const f = panes('detail'); close('detail'); await wait(300); out.fading = f.src; await wait(1000); out.gone = f.src;
      show('detail', 'c', '<h1>C</h1>'); await wait(100); close('detail'); show('detail', 'd', '<h1>D</h1>'); await wait(2000); out.again = f.src;
      close('over'); close('detail'); await wait(2000); out.windows = $('wins').children.length; await wait(30000); out.restAgain = drawing();
      state({ muted: true }); await wait(30000); out.muted = drawing();
      const there = () => window.screenOf.there().map((v) => Math.round(v * 100) / 100), stands = () => window.screenOf.standing();
      state({}); await wait(5000); out.whole = there(); state({ sleeps: true, ready: false }); await wait(5000); out.fades = there(); await wait(30000); out.asleep = [...there(), stands()];
      state({ sleeps: true, ready: false, speaking: true, vlev: .5 }); await wait(250); out.speaks = drawing(); state({ sleeps: true, ready: false }); await wait(30000);
      state({ wakes: true, ready: false, back: .1 }); await wait(300); out.called = [...there(), drawing()]; await wait(3000); out.comes = there(); state({ wakes: true, ready: false, back: .6 }); await wait(4000); out.grows = there(); state({ wakes: true, ready: false, back: .98 }); await wait(9000); out.nearly = there(); state({}); await wait(2500); out.whole2 = there();
      state({ down: 'start', ready: false }); await wait(9000); out.starts = there();
      const is = (d) => { state(d); return [document.body.dataset.state, $('nohim').textContent]; };
      out.is = [is({}), is({ muted: true }), is({ down: 'voice' }), is({ muted: true, down: 'ears' }), is({ down: 'mind', speaking: true }), is({})];""")
    if "error" in s:
        check("the screen ran", False, s["error"]); return
    check("a page closed on the stage is let go once it has faded (its charts, timers and memory with it), not when another came in its place",
          s["fading"].startswith("/frame") and s["gone"] == "about:blank" and s["again"].startswith("/frame") and s["windows"] == 0, str(s))
    check("the brain only turns calmly when nothing happens (24 pictures a second, not all the screen can show), muted too, and again after a page was shown and closed",
          [s["rest"], s["busy"], s["restAgain"], s["muted"]] == [False, True, False, False], str(s))
    check("let go, the colour leaves the pages, then the core goes out: grey, whole, and never standing still", s["whole"] == [1, 1, 1] and s["fades"][0] == 1 and .3 < s["fades"][1] < .9 and s["fades"][2] == 1 and s["asleep"] == [1, 0, 0, False] and s["speaks"], str(s))
    check("called, it moves at once and is built from the inside out, as far as the load is: the core first, and no page before it stands",
          s["called"][0] == 1 and s["called"][1] == 0 and s["called"][3] and s["comes"][:2] == [1, 0] and .3 < s["comes"][2] < .5 and s["grows"][0] == 1 and .3 < s["grows"][1] < .5 and s["grows"][2] == .85, str(s))
    check("...it is whole only when he is ready, and then within two seconds: however far the load is said to be, the last pages wait for it", s["nearly"][1] < .81 and s["nearly"][2] == .85 and s["whole2"] == [1, 1, 1], str(s))
    check("while he starts it is not whole either", s["starts"][1] < 1 and s["starts"][2] < 1 and "process.uptime() / 25" in dk, str(s))
    lj = src("app", "features", "screen", "os", "web", "light.js")
    check("the pages and links stay where they are and as large as they are, asleep and awake: they go into grains and come back out of them",
          "const breath = (tone) => 1 + " in lj and "drawn(" not in lj and "crumbs(n, al, r, q, tiny);" in lj and "loose(l, al, sa, sb, q, tiny);" in lj)
    check("asleep it is drawn as sharp and as often as awake", "const D = 2;" in lj and "ui.small ? SMALL : CALMLY) - 8" in lj and "ASLEEP" not in lj)
    st = src("app", "features", "screen", "stage.pyw")
    check("started by itself (a restart, a repair) his screen comes up behind the windows open there; asked for, in front",
          'behind="--front" not in sys.argv' in st and st.count("form.SendToBack()") == 2 and "startStage(true)" in dk and "asked === true ? ['--front']" in dk)
    check("...and at rest it tells the app next to nothing (two things a minute)", s["said"] == [] and s["asked"] <= 8, str(s))
    names, lines = zip(*s["is"])
    check("the middle of the brain says how he is: ready, muted, something down (also while muted), and what he does comes first",
          list(names) == ["idle", "muted", "down", "down", "speaking", "idle"], str(s["is"]))
    check("...with a line for what is down, gone once it is back", not lines[0] and not lines[1] and "voice" in lines[2] and "hear" in lines[3] and "AI" in lines[4] and not lines[5], str(s["is"]))
    web = lambda n: src("app", "features", "screen", "os", "web", n)
    bow = "\n".join(re.findall(r"^export (const (?:dot|len|scale|unit|mix) .*)$", web("base.js"), re.M)) + re.search(r"export (function bow.*?\n\})", web("light.js"), re.S).group(1).join("\n;") + """
      let near = 9; for (let i = 0; i < 4000; i++) {
        const y = 1 - (i + .5) / 2000, w = Math.sqrt(1 - y * y), a = [Math.cos(i * 2.4) * w, y, Math.sin(i * 2.4) * w], b = unit(a.map((v, k) => -v + Math.sin(i * (k + 1)) * (i % 5) * .2)), c = bow(a, b);
        for (let u = 0; u <= 1; u += .05) near = Math.min(near, len(a.map((v, k) => (1 - u) ** 2 * v + 2 * (1 - u) * u * c[k] + u * u * b[k])));
      } console.log(near);"""
    r = subprocess.run(["node", "-e", bow], capture_output=True, text=True, encoding="utf-8", timeout=30)
    check("a link between opposite sides of the brain goes round it, not through its middle", r.returncode == 0 and float(r.stdout) > .8, r.stdout + r.stderr[-300:])
    fn = re.search(r"function orbFlags\(\) \{.*?\n  \}", dk, re.S).group(0)
    flags = """let up = 500, muted = false, voice = '', mind = 0, refused = false, ready = true; const L = { isQuiet: () => false }, jobsRunning = () => 0, fullScreenNow = () => false, process = { env: {}, uptime: () => up };
      const J = { s: { earState: 'standby' }, ear: { mic: 'x', ready: true, lost: false, error: '' }, isMuted: () => muted, voiceDown: () => voice, harnessDownFor: () => mind, mindRefused: () => refused, sessionReady: () => ready };
      """ + fn + """
      const out = {}, now = (name) => { const f = orbFlags(); out[name] = f.down + (f.nomic ? '+nomic' : ''); };
      now('well'); voice = 'voice'; now('voice'); muted = true; now('voice, muted'); J.ear.lost = true; now('unplugged'); J.ear.mic = ''; now('never one'); mind = 20000; now('mind'); mind = 0; refused = true; now('no login');
      refused = false; J.ear = { mic: 'x', ready: false, error: '' }; now('hearing loads'); J.ear.error = 'speech model failed to load: x'; now('hearing failed'); J.ear = { mic: 'x', ready: true, error: '' }; up = 20; ready = false; mind = 20000; now('starts'); console.log(JSON.stringify(out));"""
    r = subprocess.run(["node", "-e", flags], capture_output=True, text=True, encoding="utf-8", timeout=30)
    want = {"well": "", "voice": "voice", "voice, muted": "", "unplugged": "ears", "never one": "+nomic", "mind": "mind+nomic", "no login": "mind+nomic", "hearing loads": "start", "hearing failed": "ears", "starts": "start"}
    check("the app says what is down: his mind (no login too), his ears, his voice (not missed while muted); while he starts he is only getting ready, and a PC without a microphone is no fault",
          r.stdout.strip() and json.loads(r.stdout) == want, r.stdout + r.stderr[-300:])
    ear, hs, rp = src("app", "features", "ears", "ear.js"), src("app", "core", "engine", "plugs", "harness.js"), src("app", "core", "mind", "replies.js")
    check("...a microphone that is gone is known until it is back; a mind that keeps failing to start stays down until it is ready; a missing login until something is answered",
          "E.mic = m.name; E.lost = false;" in ear and "^microphone (unavailable|stopped)" in ear and "downSince ||= startedAt" in hs and "ready = true; downSince = 0;" in hs and rp.count("refused = false;") == 3)
    ls, ej = src("app", "features", "ears", "listener.py"), src("app", "features", "ears", "ear.js")
    check("a bare \"stop\" is listened for only while there is something of his to stop (with nothing running, a television's every short "
          "sentence was transcribed on the graphics card to see whether it said stop)",
          "and not speaking_now and stop_on:" in ls and 'cmd.startswith("stopwatch ")' in ls and "stop_on = True" in ls
          and "tellEar(`stopwatch ${on ? 1 : 0}`)" in ej and "J.s.thinking || J.s.turnOpen" in ej and "stopUntil = Date.now() + 12000" in ej)
    tts = src("app", "features", "voice", "tts_daemon.py")
    check("the graphics card is not asked how busy it is at all (a process was started every three seconds, day and night; then only "
          "while the old window showed its bars; the bars went with the old settings)", "nvidia-smi" not in dk and "os.cpus()" not in dk)
    rs = src("app", "core", "engine", "run", "resources.py")
    check("the memory loading a model leaves behind is handed back (his natural voice held 3.3 GB after loading and speaks "
          "from 0.12): the voice after loading, the ears after loading their model, the voice daemon when he goes idle",
          "def trim_memory()" in rs and "EmptyWorkingSet" in rs and "resources.trim_memory()" in ls and "resources.trim_memory()" in tts
          and "trim()\nwith torch.inference_mode():" in src("app", "features", "voice", "engines", "chatterbox_worker.py").replace("\r\n", "\n"))
    wk = src("app", "features", "voice", "engines", "chatterbox_worker.py")
    sp = src("app", "features", "voice", "speech.js")
    check("while he is being spoken to or is thinking the graphics card is kept from dozing (his first line came 130 to 160 ms "
          "late, a transcription 60 to 95 ms): 60 ms of work every 2.5 s, 45 s at most, never with a game in front, nothing at rest",
          "write({ op: 'awake' })" in sp and "now - awakeSince > 45000" in sp and "if (settings.voiceEngine !== 'chatterbox' || !busy) { awakeSince = 0; return; }" in sp
          and "if CB.ready and not CB.game and not CB.making:" in tts and "def awake_loop():" in wk
          and 'now >= AWAKE["until"] or AWAKE["busy"] or now - AWAKE["at"] < 2.5' in wk)
    check("...and the voice he uses is learnt before that, so his first reply waits for nothing; learnt in inference mode "
          "(without it each voice kept 0.26 GB of the card: everything computed to learn it)",
          "use_turbo(sys.argv[1])" in wk and 'CB_WORKER, self.voice or ""]' in tts
          and "with torch.inference_mode():     # (without it the voice keeps" in wk)
    check("his natural voice holds no more of the graphics card than speaking needs: the part that makes speech tokens in half "
          "precision, the part that only learns a voice from a recording off the card until a voice is learnt (2.7 GB became 1.4), "
          "and in full again if that ever fails",
          "turbo.t3.half().cuda()" in wk and "model.s3gen.tokenizer.cpu()" in wk and "learn(turbo, voice, norm_loudness=False)" in wk
          and "turbo.t3.float().cuda()" in wk and "off_card(m)" in wk)
    check("the other-language voice model is on the graphics card only around the lines that need it: loaded when he speaks "
          "another language, gone ten minutes after the last one (it held 3.4 GB around the clock)",
          "def preload" not in tts and "IDLE_DROP = 10 * 60" in wk and 'M["used"] = time.monotonic()         # he just spoke' in wk)
