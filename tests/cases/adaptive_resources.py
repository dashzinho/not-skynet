"""22 Nov 2026: he wants Assistant working without managing it, and without feeling it while he plays a game. So one
watcher (app/core/engine/run/resources.py) reads the graphics card, processor and memory every 2 s (microseconds each), counts
Assistant's own share apart, and his models follow it: other-language voice first, then the natural voice (Kokoro, its
twin, speaks), then the ears move to the processor. A game in front lowers all his processes' priority at once. And
when he is not used for a while he goes idle: nearly off, waking on the wake word, a request or a reminder."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    tmp = tempfile.mkdtemp(prefix="assistant-res-")
    os.environ["NOTSKYNET_HOME"] = tmp
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import importlib
    import notskynet_paths
    importlib.reload(notskynet_paths)
    import resources as R
    importlib.reload(R)

    clock = [0.0]
    g = R.Governor(now=lambda: clock[0])

    def feed(busy, free, n=10, own=False):
        for _ in range(n):
            clock[0] += 2
            g.feed(busy, free, own)
        return g.level

    check("a quiet card is level 0", feed(5, 8) == 0, str(g.level))
    check("a game keeping the card 99% busy with memory to spare keeps the natural voice (22 Nov: Chatterbox as much "
          "as possible; busy only lowers his priority)", feed(99, 5) == 0, g.reason)
    check("the card's memory nearly full (0.6 GB free): the natural voice goes, its twin speaks (level 2)", feed(90, 0.6) == 2, g.reason)
    check("one spike is not enough (a median over 20 s)", R.Governor(now=lambda: 0).feed(5, 0.1) == 0, "")
    feed(10, 8, n=20)
    check("room again for 40 s is not enough to come back (60 s needed, no flapping)", g.level == 2, str(g.level))
    feed(10, 8, n=15)
    check("after 60 seconds with room it steps down one level at a time", g.level == 1, str(g.level))
    g2 = R.Governor(now=lambda: clock[0])
    for _ in range(10):
        clock[0] += 2
        g2.feed(10, 0.6)
    for _ in range(40):
        clock[0] += 2
        g2.feed(10, 2.6)        # letting the voice go freed 1.8 GB: that must not bring it straight back
    stays = g2.level
    for _ in range(40):
        clock[0] += 2
        g2.feed(10, 3.4)
    check("letting the voice go (1.8 GB back) does not bring it straight back: it needs 3.2 GB free, and then it comes",
          stays == 2 and g2.level == 1, f"{stays} {g2.level}")
    g5 = R.Governor(now=lambda: clock[0])
    for _ in range(10):
        clock[0] += 2
        g5.feed(90, 1.2, game=True)
    lv_game = g5.level
    g6 = R.Governor(now=lambda: clock[0])
    for _ in range(10):
        clock[0] += 2
        g6.feed(90, 1.2)
    for _ in range(40):
        clock[0] += 2
        g5.feed(90, 3.4, game=True)
    check("with a game in front he lets go sooner (24 Nov: a game short of card memory stutters before the card reads full): "
          "1.2 GB free, the voice goes for the game and only the other languages otherwise; it comes back at 4 GB, not 3.2",
          lv_game == 2 and g6.level == 1 and g5.level == 2, f"{lv_game} {g6.level} {g5.level}")
    def gaming(*readings):
        g = R.Governor(now=lambda: clock[0])
        for busy, free, n in readings:
            for _ in range(n):
                clock[0] += 2
                g.feed(busy, free, game=True)
        return g.level
    check("a game that leaves most of the card idle does not take his voice (1.3 GB free, 35% busy)", gaming((35, 1.3, 15)) < 2, "")
    check("...a full card does, whatever the game", gaming((35, 0.6, 15)) == 2, "")
    check("...so does a game that begins to need the card, and one halfway busy again changes nothing", gaming((35, 1.3, 15), (95, 1.3, 15)) == 2 and gaming((35, 1.3, 15), (70, 1.3, 30)) < 2, "")
    check("...and his voice, let go, is back in such a game at 3.3 GB free", gaming((95, 1.3, 15), (35, 3.3, 60)) == 1, str(gaming((95, 1.3, 15), (35, 3.3, 60))))
    g4 = R.Governor(now=lambda: clock[0])
    for _ in range(10):
        clock[0] += 2
        g4.feed(20, 0.3)
    check("the card full (0.3 GB free): the ears leave it too (level 3)", g4.level == 3, g4.reason)

    w = R.Watcher()
    reads = iter([(1.0,), ])
    w.card.read = lambda: (5.0, 8.0, 12.0)
    ram = [8.0]
    w.machine.read = lambda: (10.0, ram[0])
    for _ in range(6):
        snap, _ = w.tick()
    ok0 = not snap["ram_short"] and not snap["ram_critical"]
    w.machine.commit = (45.12, 52.9)
    snap, _ = w.tick()
    check("what the PC has promised away is in the snapshot, beside what is free", snap.get("commit_gb") == 45.1 and snap.get("commit_limit_gb") == 52.9, str(snap))
    ram[0] = 1.2
    for _ in range(6):
        snap, _ = w.tick()
    short = snap["ram_short"] and not snap["ram_critical"]
    ram[0] = 0.5
    for _ in range(6):
        snap, _ = w.tick()
    crit = snap["ram_critical"]
    ram[0] = 2.0
    for _ in range(6):
        snap, _ = w.tick()
    held = snap["ram_short"] and snap["ram_critical"]
    ram[0] = 4.0
    for _ in range(6):
        snap, changed = w.tick()
    check("RAM is tracked: short (no extra model), critical (the natural voice goes), back only once 3 GB are free",
          ok0 and short and crit and held and not snap["ram_short"] and not snap["ram_critical"], str(snap))
    w.game = "eldenring.exe"
    snap, changed = w.tick()
    check("a game in front: his voice stays whole (22 Nov: game mode had sent French to Kokoro), only his priority drops "
          "and heavy work waits", snap["level"] == 0 and snap["cpu_heavy"] and changed, str(snap))
    s2 = R.snapshot()
    check("the watcher's state is shared through state/live/resources.json (the ears and the routines read it)",
          s2 is not None and s2.get("game") == "eldenring.exe", str(s2)[:120])

    if os.name == "nt":
        pr = R.Procs(os.getpid())
        mine = pr.tree()
        ram_gb, _, cpu, top = pr.usage(mine)
        t = time.perf_counter()
        for _ in range(20):
            pr.tree()
        per = (time.perf_counter() - t) / 20 * 1000
        check("Assistant's own processes are found and measured (memory, processor), cheaply",
              any(p == os.getpid() for p, _ in mine) and ram_gb > 0 and per < 50, f"{len(mine)} procs, {ram_gb} GB, tree {per:.1f} ms")
        # 23 Dec 2026: he said "1.7 GB" while his processes had 13.5 GB reserved: a helper hands back what it holds in
        # memory once its model is loaded (trim_memory), and only what was left there was counted
        kept = bytearray(300 * 1024 * 1024)
        R.trim_memory()
        held, private, _, _ = pr.usage([(os.getpid(), "python.exe")])
        del kept
        check("what is handed back but still reserved is counted apart", private - held > 0.25, f"{held} GB held, {private} GB reserved")
        m = R.Machine(); m.read()
        check("and what the whole PC has promised away, of what it can", 1 < m.commit[0] < m.commit[1], str(m.commit))
        import parts
        one = parts.sample(os.getpid(), 0.1)
        check("each part's reserved memory goes to the log with it, and the PC's", one["parts"]["app"]["private_mb"] > 0 and 1 < one["commit_gb"] < one["commit_limit_gb"], str(one)[:300])
        c = R.Card()
        t = time.perf_counter()
        for _ in range(100):
            c.read()
        check("a graphics card reading costs well under a millisecond (no process started)",
              (time.perf_counter() - t) / 100 < 0.002, f"{(time.perf_counter() - t) / 100 * 1000:.3f} ms")

    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    lst = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("other languages load only when the card can fit them without pushing English out (4.5 GB free)",
          "free >= MTL_ROOM" in src, "")
    check("the voice follows it: other languages dropped at level 1 or short RAM, the natural voice at 2 or critical RAM",
          'self.mtl and (self.level >= 1 or self.ram_short' in src and '(self.level >= 2 or self.ram_critical) and self.proc' in src, "")
    check("a game in front lowers all his processes' priority, and it is restored after", "procs.lower(mine, low," in src, "")
    check("all of Assistant is the server's tree (22 Nov: the daemon's parent is the venv launcher, so only the voice was "
          "counted and lowered)", "resources.Procs(server_pid())" in src and 'P.data("endpoint.json")' in src, "")
    check("the ears follow the same watcher and leave the card last (level 3); idle, only if the memory is wanted",
          "lv >= 3 and on_gpu" in lst and "if on_gpu and memory_wanted():" in lst, "")
    check("the natural voice that truly cannot keep up (three lines running) hands over to its twin by itself",
          "CB_SLOW * secs" in src and "self.slow >= 3" in src, "")
    import importlib.util
    spec = importlib.util.spec_from_file_location("intents_probe", os.path.join(ROOT, "tests", "cases", "adaptive_resources.py"))
    js2 = "const I=require('./app/core/mind/intents.js'); const f=Object.values(I).find(x=>typeof x==='function'); console.log(JSON.stringify(['game mode','low power mode','full power','automatic mode','go to sleep','i am playing now'].map(t=>(f(t)||{}).pcmode)))"
    r2 = subprocess.run(["node", "-e", js2], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    check("the modes by voice, answered at once: game mode, low power, full power, automatic, go to sleep",
          r2.stdout.strip() == json.dumps(["game", "low", "max", "auto", "idle", "game"]).replace(" ", ""), r2.stdout + r2.stderr[-200:])
    pm = open(os.path.join(ROOT, "app", "core", "engine", "run", "pcmode.js"), encoding="utf-8").read()
    check("he is told his state whenever it is not the plain normal (a game, the twin speaking, a mode), so he can explain it",
          "J.on('request:compose'" in pm and "[PC: " in pm, "")
    check("when Kokoro speaks in its place, it is its twin (the same Assistant, rougher), found once per voice",
          'tw = twin_of(CB.key())' in src and "def ensure_twin" in src, "")

    # idle mode, with a fake Assistant
    js = r"""
    const fs = require('fs'), os = require('os'), path = require('path');
    const ev = {}, sent = [], ear = [];
    const J = { settings: { idleAfter: 0.001 }, on: (e, f) => { (ev[e] = ev[e] || []).push(f); }, emit: (e, x) => (ev[e] || []).forEach((f) => f(x)),
      log() {}, tellEar: (c) => ear.push(c), ttsWrite: (o) => sent.push(o), isSpeaking: () => false, s: {},
      P: { data: (x) => path.join(os.tmpdir(), 'assistant-idle-test-' + x) } };
    const real = setInterval; let tick; global.setInterval = (f) => { tick = f; return 0; };
    require('./app/core/engine/run/idle.js')(J);
    setTimeout(() => {
      // (set shorter than fifteen minutes only the natural voice rests then: slow_after_five_idle_minutes.py has the hearing)
      tick(); const wentIdle = J.idleMode.on() && !ear.some((c) => /^idle/.test(c)) && sent.some((o) => o.op === 'idle' && o.on);
      J.emit('addressed'); const woke = !J.idleMode.on() && sent.some((o) => o.op === 'idle' && !o.on);
      console.log(JSON.stringify({ wentIdle, woke }));
    }, 120);
    """
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = {}
    check("unused for a while he goes idle, and the wake word wakes him",
          o.get("wentIdle") and o.get("woke"), (r.stderr or r.stdout)[-200:])
    idl = open(os.path.join(ROOT, "app", "core", "engine", "run", "idle.js"), encoding="utf-8").read()
    check("\"go to sleep\" stays asleep: the line confirming it does not wake him (22 Nov: it did, at once)",
          "Date.now() - asked > 8000" in idl and "function sleep(" in idl, "")
    check("a reminder due within a minute wakes the voice first, so it is said in his real voice",
          "reminderSoon()" in open(os.path.join(ROOT, "app", "core", "engine", "run", "idle.js"), encoding="utf-8").read(), "")
