"""30 Dec 2026, a review of the logs and a replay: to cut in, people had to raise their voice. He kept talking at full
volume while he judged whose voice it was, which covered that voice; each try that failed raised the bar for the
next one; and words he had said himself up to 90 seconds before did not count as theirs. With his own voice taken
out of the microphone (ears/echo.py) he now lowers his voice as soon as there is speech over it, the voice bars stay
where they are, and he remembers 30 seconds and the reply he is in. The dip stops nothing by itself: what may cut him
off (verdict, acted, theirs) is as it was. Each dip leaves one line in the log, numbers only."""
import json
import os
import tempfile
import threading
import time
import types


def the_wait(check):
    """What is played while he waits: nothing, and nothing of it is lost."""
    import ast
    import numpy as np
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    with open(os.path.join(root, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    now = [100.0]
    ns = {"np": np, "time": types.SimpleNamespace(monotonic=lambda: now[0]), "lock": threading.Lock(), "buf": [np.arange(1, 48001, dtype=np.float32)], "buf_pos": 0, "pending": 1,
          "halt": {"t": 0.0, "ms": None}, "piece_text": {}, "playing": [], "first": {"t": 0.0}, "under": {"n": 0}, "ECHO": {"port": 0}, "level": [0.0], "bands": [0.0] * 8, "band_levels": lambda x: [0.0] * 8}
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "callback" or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("duck", "HUSH_SECS")]
    exec(compile(ast.Module(body=keep, type_ignores=[]), "tts_daemon", "exec"), ns)
    duck, out = ns["duck"], np.zeros((480, 1), np.float32)

    def play(n):
        got = []
        for _ in range(n):
            ns["callback"](out, 480, None, None)
            got.append(out[:, 0].copy())
        return got
    play(10)
    duck.update(target=0.0, until=now[0] + ns["HUSH_SECS"])
    down = play(4)                                         # (it glides down, so nothing clicks)
    at, still = ns["buf_pos"], play(100)
    check("he waits: silence, and he stays at the same place in the word", not any(s.any() for s in still) and ns["buf_pos"] == at and down[0].any() and ns["under"]["n"] == 0, f"{at} {ns['buf_pos']}")
    duck["target"] = 1.0
    back = np.concatenate(play(20))
    check("...and goes on from there, with nothing left out", ns["buf_pos"] == at + 20 * 480 and back[-1] == at + 20 * 480, f"{at} {ns['buf_pos']} {back[-1]}")
    duck.update(target=0.0, until=now[0] + ns["HUSH_SECS"])
    play(6)
    now[0] += ns["HUSH_SECS"] + 0.1
    check("the ears gone while he waits: he goes on by himself", np.concatenate(play(10)).any() and duck["target"] == 1.0, str(duck))


def run(check):
    the_wait(check)
    import numpy as np
    import listener as L
    import speaker

    class Vad:                                   # speech is a chunk that is not all zeros
        def predict(self, chunk, frame_size=640):
            return 1.0 if chunk[0] else 0.0

    speech, quiet = np.full(L.BLOCK, 3000, np.int16), np.zeros(L.BLOCK, np.int16)
    HIS = "The ferry to Oslo leaves at nine and the crossing takes two hours."
    events, vad = [], Vad()

    def watcher(voice=0.1, heard=()):
        said = list(heard)
        L.transcribe = lambda samples, lang=None, fast=False: said.pop(0) if said else ""
        speaker.score = lambda samples: voice
        w = L.BargeWatcher()
        w.voice_on, w.echo = True, [0.44] * 10
        w.saying(HIS)
        events.clear()
        return w

    def feed(w, blocks):
        """-> (what feed() returned, the block of each "duck" event)"""
        hit, ducks = None, []
        for i, c in enumerate(blocks):
            n = len(events)
            hit = w.feed(vad, c)
            ducks += [(i + 1, d["on"]) for e, d in events[n:] if e == "duck"]
            end = time.monotonic() + 2
            while (w.busy or w.vbusy) and time.monotonic() < end:
                time.sleep(0.001)
            if hit:
                break
        return hit, ducks

    keep = L.transcribe, L.emit, L.whisper, L.save_echo, L.ECHO, L.ECHO_FILE, speaker.score
    L.whisper, L.save_echo = object(), lambda scores: None
    L.emit = lambda event, **data: events.append((event, data))
    on = L.ECHO = types.SimpleNamespace(ok=True, last_ref=time.monotonic() + 600)
    try:
        # the dip
        hit, ducks = feed(watcher(), [quiet] * 20 + [speech] * 25)
        check("speech over him: he lowers his voice within a third of a second, whoever it is", ducks == [(24, True)] and hit is None, str(ducks))
        w = watcher()
        hit, ducks = feed(w, [quiet] * 20 + [speech] * 200)
        check("...it is held for two and a half seconds, and speech without a pause makes one dip",
              [d[1] for d in ducks] == [True, False] and ducks[1][0] - ducks[0][0] >= 31 and hit is None, str(ducks))
        ducks = feed(w, [quiet] * 8 + [speech] * 6)[1]
        check("...and after a silence he is ready for the next", ducks == [(12, True)], str(ducks))
        ducks = feed(watcher(), [quiet] * 20 + [speech] * 4 + [quiet] * 10)[1]
        check("a cough: his voice is back within half a second", len(ducks) == 2 and ducks[1][0] - 24 <= 5, str(ducks))
        check("a door, a click (under a third of a second): nothing", feed(watcher(), [quiet] * 20 + [speech] * 3 + [quiet] * 10)[1] == [], "")
        ducks = feed(watcher(), [quiet] * 4 + [speech] * 10)[1]
        check("begun in his first second: he dips after half a second, not after a whole one", ducks == [(8, True)], str(ducks))
        # he waits, he does not only lower his voice
        w, waits = watcher(), lambda: [bool(d.get("wait")) for e, d in events if e == "duck" and d["on"]]
        feed(w, ([quiet] * 20 + [speech] * 6) * 4)
        check("he waits in the middle of the word; twice for nothing, and he only lowers his voice", waits() == [True, True, False, False], str(waits()))
        w.vain = [time.monotonic() - 31] * 2
        events.clear()
        feed(w, [quiet] * 10 + [speech] * 6)
        check("...half a minute later he waits again", waits() == [True], str(waits()))
        w = watcher()
        for _ in range(3):
            feed(w, [quiet] * 20 + [speech] * 6)
            w.reset()
        check("...and what they begin over his last word is not for nothing", waits() == [True] * 3, str(waits()))
        L.ECHO = None
        w = watcher()
        w.set_duck(True)
        check("without echo cancellation he lowers his voice, as before", waits() == [False], str(waits()))
        check("his own voice still in the microphone (no echo cancellation): no dip on speech alone",
              feed(watcher(), [quiet] * 20 + [speech] * 25)[1] == [], "")
        L.ECHO = types.SimpleNamespace(ok=True, last_ref=time.monotonic() - 60)
        check("...nor when the voice that speaks does not tell what it plays", feed(watcher(), [quiet] * 20 + [speech] * 25)[1] == [], "")

        # the bars
        def bars(w):
            return [min(s / 100 for s in range(20, 90) if near(w, s / 100)), max(L.BargeWatcher.VOICE_FIRM, w.echo_base() + 0.12)]

        def near(w, s):
            w.near_until = 0
            w.voice_hit(s)
            return w.near_until > 0
        L.ECHO = on
        w = watcher()
        for _ in range(10):
            w.voice_hit(0.46)
            w.set_duck(False, learn=True)
        check("ten tries that led nowhere do not raise the bars", bars(w) == [0.42, 0.5] and w.echo == [0.44] * 10, str(bars(w)))
        on.ok = False                            # (its library failed: the microphone is used as it is)
        check("echo cancellation gone in the middle of it: the learned bars again", abs(w.echo_base() - 0.44) < 0.001, str(w.echo_base()))
        w.voice_hit(-0.2)
        check("...and he learns again", w.echo[-1] == -0.2, str(w.echo[-2:]))
        on.ok = True
        L.ECHO_FILE = os.path.join(tempfile.mkdtemp(prefix="assistant-cutin-"), "echo-scores.json")
        with open(L.ECHO_FILE, "w", encoding="utf-8") as f:
            json.dump([-0.2, 0.1, 7], f)
        check("a score under 0 (plainly not them) is kept over a restart", L.load_echo() == [-0.2, 0.1], str(L.load_echo()))

        # who may stop him is as it was
        ROOM = ["The soup is nearly ready now.", "Bring those plates over here please.", "Nobody wants bread with this.", "Maybe pour some water first."]
        hit, _ = feed(watcher(0.3, ROOM), [quiet] * 20 + [speech] * 60)
        check("other people talking: he dips, and is not cut off", hit is None and [d for e, d in events if e == "duck"][:1] == [{"on": True, "wait": True}], str(hit and hit[:2]))
        hit, _ = feed(watcher(0.44, ROOM), [quiet] * 20 + [speech] * 60)
        check("the person at a normal voice (0.44): he stops", bool(hit) and hit[0] == "barge", str(hit and hit[:2]))

        # the line in the log
        w = watcher(0.44, ROOM)
        feed(w, [quiet] * 20 + [speech] * 60)
        w.reset()
        told = [d for e, d in events if e == "bargetry"]
        check("a cut-in leaves one line: that he stopped, and how long it took", len(told) == 1 and told[0]["stopped"] == 1 and 300 < told[0]["stop_ms"] < 3000, str(told))
        w = watcher(0.2, [""] * 9 + ["Wait, which harbour is it?"])
        hit, ducks = feed(w, [quiet] * 20 + [speech] * 60)
        hit_at = w.n
        w.reset()
        told = [d for e, d in events if e == "bargetry"]
        check("a stop after he had his full voice back is told as a stop, from where they began",
              bool(hit) and ducks[-1][1] is False and [d["stopped"] for d in told] == [0, 1] and told[1]["stop_ms"] == (hit_at - 20) * 80, str(told))
        check("...and each line counts its own speech only", sum(d["speech_ms"] for d in told) == (hit_at - 20) * 80, str(told))
        w = watcher(0.3, [HIS, ""])
        feed(w, [quiet] * 20 + [speech] * 15 + [quiet] * 10)
        told = [d for e, d in events if e == "bargetry"]
        check("...a try that led nowhere too, with what was missing: the voice, or the words",
              len(told) == 1 and told[0]["stopped"] == 0 and told[0]["voice"] == 0.3 and told[0]["his"] == 1 and told[0]["speech_ms"] == 1200, str(told))
        check("...in numbers only", all(isinstance(v, (int, float)) for v in told[0].values()), str(told))

        # what they began over his last word is kept for the listening after it, but only where a voice is enrolled to judge it by
        w = watcher()
        feed(w, [quiet] * 20 + [speech] * 8)
        kept, w.voice_on = len(w.over_his_end()), False
        check("nobody enrolled: his own last words are never kept as a request", kept == 10 and w.over_his_end() == [], str(kept))

        # what he remembers of his own lines
        now = [5000.0]
        real, L.time = L.time, types.SimpleNamespace(monotonic=lambda: now[0], time=time.time, sleep=time.sleep)
        try:
            w = L.BargeWatcher()
            w.talks(True); w.saying("The harbour market opens on Saturday."); now[0] += 5
            w.talks(False); now[0] += 40
            w.saying(HIS); now[0] += 8
            w.talks(True)
            check("a word from a reply 45 seconds ago is theirs again; the line he is saying is his, also when its sound came late",
                  not w.known("harbour") and w.known("ferry"), "")
            now[0] += 35
            w.talks(False); now[0] += 2; w.talks(True)
            now[0] += 25
            w.saying("That is all.")
            check("a long reply stays his to its end, a short gap in it included", w.known("ferry") and w.known("crossing"), "")
        finally:
            L.time = real
    finally:
        L.transcribe, L.emit, L.whisper, L.save_echo, L.ECHO, L.ECHO_FILE, speaker.score = keep
        for t in threading.enumerate():
            if t is not threading.current_thread() and t.daemon and getattr(t, "_target", None) and t._target.__name__ in ("_run", "_vrun"):
                t.join(2)
