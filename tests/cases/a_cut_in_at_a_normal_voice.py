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


def ago_by(w, secs):
    """what he has said so far, and his turn, began that much earlier"""
    w.since_talk -= secs; w.spoken = [(at - secs, *rest) for at, *rest in w.spoken]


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
        # ---- a short sentence, heard the same each time, partly in words he is saying too ----
        L.ECHO = on
        short = ["The ferry takes two hours, salmon."] * 8
        hit, _ = feed(watcher(voice=0.7, heard=short), [speech] * 45)
        check("the same new word heard twice in a voice that is surely theirs cuts him off", hit is not None and hit[0] == "barge", str(hit and hit[:2]))
        hit, _ = feed(watcher(voice=0.7, heard=["And the fairy takes our boat."] * 8), [speech] * 45)
        check("...also when it only sounds like his words", hit is not None and hit[0] == "barge", str(hit and hit[:2]))
        hit, _ = feed(watcher(voice=0.7, heard=["The ferry to Oslo leaves at nine."] * 8), [speech] * 45)
        check("...but not his very words", hit is None, str(hit and hit[:2]))
        w = watcher(); w.saying("The ferry leaves.")
        check("...nor is it judged his at the end, when the voice is surely theirs", w.all_his("Fairy, crossings.") and not w.all_his("Fairy, crossings.", True) and w.all_his("The ferry leaves.", True), "")
        w = watcher(voice=0.7, heard=short); w.words_off_until = time.monotonic() + 60
        hit, _ = feed(w, [speech] * 45)
        check("after a false cut-in their own voice still cuts him off", hit is not None, "")
        w = watcher(heard=["", ""] + ["The fairy to Oslo leaves at nine."] * 4); scores = [0.6, 0.6]
        speaker.score = lambda samples: scores.pop(0) if scores else 0.1
        hit, _ = feed(w, [speech] * 45)
        check("...nor his own line, misheard, right after their voice", hit is None, str(hit and hit[:2]))
        # nothing they say is lost while he makes up his mind
        w = watcher(voice=0.7); go = threading.Event()
        L.transcribe = lambda samples, lang=None, fast=False: go.wait(5) and "Wait, which salmon is it, the cotton one?"
        hit, blocks = None, []
        for i in range(60):
            c = np.full(1280, 1000 + i, np.int16); blocks.append(1000 + i)
            if w.busy and w.since == 6:
                go.set()
                while w.busy:
                    time.sleep(0.001)
            vad.on = True
            hit = w.feed(vad, c)
            if hit:
                break
        got = [int(b[0]) for b in w.so_far()]
        check("what they say while he reads the first words is kept", hit is not None and got and got == blocks[-len(got):] and len(got) > 12, str((hit and hit[:2], got[-3:], blocks[-3:])))
        for line, want in (("Mhm.", False), ("Right.", False), ("Oh, nice.", False), ("Yeah, okay.", False), ("Got it, then what?", True), ("Next one.", True)):
            hit, _ = feed(watcher(voice=0.7, heard=[line] * 8), [speech] * 45)
            check(f"{line} {'stops him' if want else 'is only listening, and he talks on'}", (hit is not None) == want, str(hit and hit[:2]))
        # one word, by how sure the ears are of it: a hum is written down as anything
        def one(line, sure, his=HIS, told=()):
            w = watcher(voice=0.7); w.expecting = lambda: told; w.talks(True); w.spoken = []; w.saying(his)
            def hears(samples, lang=None, fast=False):
                L.SURE.of = sure
                return line
            L.transcribe = hears
            return feed(w, [speech] * 45)[0] is not None, w.n
        hums = [one(x, -0.85)[0] for x in ("Aufbeil.", "MM Hum.", "M.M. Hum.", "Yaviya.")]
        check("a hum written down as some word, of which the ears are not sure, does not cost him his sentence", hums == [False] * 4, str(hums))
        plain = ("Stop.", "Wait.", "No, no.", "No, not that.", "Nope.", "Assistant.", "Wrong.", "Skip.", "Louder?", "Kites, lamps.", "Too slow.", "Shorter, shorter.")
        unsure, known = [one(x, -0.95) for x in plain], [one(x, None) for x in plain]
        check("...an order, an objection, his name, a question or a second word stops him, and as fast as before", unsure == known and all(h for h, _ in unsure), str((unsure, known)))
        check("...and the word he told them to say", [one("Golden.", -0.95, told=t)[0] for t in ((), ("next", "golden"))] == [False, True], "")
        check("...so does any single word they say plainly, and an answer to what he asks", [one("Shorter.", -0.76)[0], one("Shorter.", None)[0], one("Kites.", -0.9, "Lamps or something else?")[0]] == [True] * 3, "")
        got = []
        for line, ago, voice in (("No at one.", 3, 0.7), ("No at one.", 30, 0.7), ("No at one.", 3, 0.3), ("Oh, nice.", 3, 0.7)):
            w = watcher(voice=voice, heard=[line, line.replace("one", "1")] * 4); w.asked = time.monotonic() - ago
            got.append(feed(w, [speech] * 45)[0] is not None)
        check("a few small words over his first line, just after they asked, are for him; not later, not in another voice, not \"oh, nice\"", got == [True, False, False, False], str(got))
        got = []
        for ago, voice in ((3, 0.7), (30, 0.7), (3, 0.3)):               # said and over within the first second of his line
            w = watcher(voice=voice, heard=["And butter."] * 6); w.asked = time.monotonic() - ago
            got.append(feed(w, [speech] * 9 + [quiet] * 12)[0] is not None)
        check("...also when it is over before his first second is", got == [True, False, False], str(got))
        w = watcher(voice=0.7, heard=["Yeah."] * 8); w.spoken = []; w.saying("Shall I book the ferry?")
        hit, _ = feed(w, [speech] * 45)
        check("...but it is an answer when he asks something", hit is not None, "")
        w = watcher(); w.saying("How the ferry works: you book the crossing first.")
        check("a word he used too is not cut from the start of theirs", w.strip_echo("How long did it take?") == "How long did it take?" and w.strip_echo("you book the crossing wait a moment") == "wait a moment", str((w.strip_echo("How long did it take?"), w.strip_echo("you book the crossing wait a moment"))))
        check("a question that holds a word of his is theirs, in their voice", not w.all_his("And what about the crossing?", True) and w.all_his("you book the crossing", True), "")
        for voice, kept in ((0.7, 6), (0.1, 0)):
            w = watcher(voice=voice, heard=["Cancel it"]); w.carry([speech] * 6)
            end = time.monotonic() + 3
            while w.whole is None and time.monotonic() < end:
                time.sleep(0.001)
            check(f"what was begun before him is kept in front only when it is their voice ({voice})", len(w.before) == kept, str(len(w.before)))
        w = watcher(); w.saying("The bus will stop at nine or ten.")
        check("a word or two is never taken for his echo: a stop is a stop", not any(w.all_his(x, True) for x in ("Stop.", "Ten.", "At nine.")) and w.strip_echo("What about the ferry? Can I book it?") == "What about the ferry? Can I book it?", "")
        w = watcher(voice=0.4, heard=["Stop."] * 4)
        hit, _ = feed(w, [quiet] * 14 + [speech] * 4 + [quiet] * 10)
        check("a \"Stop.\" of a third of a second is heard", hit is not None and hit[0] == "stop", str(hit and hit[:2]))
        got = []
        for voice, text in ((0.45, "Stop."), (0.2, "Stop."), (0.45, "Which cotton one?")):
            w = watcher(voice=voice, heard=[text] * 8); w.words_off_until = time.monotonic() + 60
            got.append(feed(w, [quiet] * 14 + [speech] * 6 + [quiet] * 10)[0] is not None)
        check("just after a false cut-in a \"Stop.\" in something like their voice still counts, nothing else does", got == [True, False, False], str(got))
        marks = speaker.enrolled, L.transcribe, L.save_clip, L.voiced_only; got = []
        try:
            speaker.enrolled, L.save_clip, L.voiced_only = (lambda: True), (lambda *a, **k: None), (lambda s, **k: s)
            for sc, text in ((0.34, "Stop."), (0.2, "Stop."), (0.34, "Book the ferry.")):
                speaker.score, L.transcribe = (lambda s, sc=sc: sc), (lambda *a, text=text, **k: text)
                got.append(L.speaker_ok(np.zeros(L.RATE, np.int16), "barge"))
        finally:
            speaker.enrolled, L.transcribe, L.save_clip, L.voiced_only = marks
        check("a bare \"Stop.\" needs less of their voice than anything else", got == [True, False, False], str(got))
        w = watcher(); w.saying("The story of the tower goes on for years with paint."); w.vhits = 3
        got = [w.verdict(x)[0] for x in ("Okay, go on with the story.", "Yeah, go on.", "the story of the tower goes")]; w.vhits = 1
        check("a whole sentence of theirs made of his words is theirs, once it is surely their voice", got == ["barge!", None, None] and w.verdict("Okay, go on with the story.")[0] is None, str(got))
        w = watcher(voice=0.7, heard=["Okay."] * 8); w.talks(True); w.spoken = []; w.saying("Shall I book the ferry?"); w.saying("It leaves at nine.")
        hit, _ = feed(w, [speech] * 45)
        check("...an answer still when he has gone on since", hit is not None, "")
        # a hum is an answer only once he has finished asking: a question mark somewhere in what he says made it stop him
        def hum(line, *said):
            w = watcher(voice=0.7, heard=[line] * 8); w.talks(True); w.spoken = []
            for s in said:
                w.saying(s)
            return feed(w, [speech] * 45)[0] is not None
        HUMMED = ("Mmh.", "MMHM.", "Mm-hm.", "Uh-huh.", "Hm.", "Amen.", "Mm, mm.", "Aha.", "Oh.", "Huh.")
        ASKED = "Robin writes: are you still coming to the kites?"
        gone_on = [(ASKED, "The choir sings at six, and the ferry goes back at nine."), (ASKED + " The choir sings at six.",), ("The lamps are all packed and the kites are in the hall by the door now.", "Shall I book the ferry?"),
                   ("The lamps are packed, the kites are in the hall by the door, and the choir sings at six. Shall I book the ferry?",)]
        got = [(h, i) for h in HUMMED for i, said in enumerate(gone_on) if hum(h, *said)]
        check("a hum does not stop him for a question he read out, one he has gone on from, or one he has not come to", not got, str(got))
        check("...nor does \"yeah\", once he is well past it", not hum("Yeah.", ASKED, "The choir sings at six, and the ferry goes back at nine."), "")
        check("...but it is the answer to the question he ends on", all(hum(h, "Shall I book the ferry?") for h in ("MMHM.", "Uh-huh.")), "")
        keep_x = (speaker.enrolled, L.voiced_only, L.long_and_not_him, L.pcaudio.from_speakers)
        speaker.enrolled, L.voiced_only, L.long_and_not_him, L.pcaudio.from_speakers = lambda: True, lambda s, **k: s, lambda s: False, lambda n: (False, 0, 0)
        try:
            speaker.score = lambda samples: 0.34
            brief_ = [L.not_theirs(np.ones(int(L.RATE * secs), np.int16), how)[0] for secs, how in ((0.4, "one"), (0.4, "just"), (0.4, False), (1.4, "one"), (0.2, "one"))]
            speaker.score = lambda samples: 0.2
            brief_.append(L.not_theirs(np.ones(int(L.RATE * 0.4), np.int16), "one")[0])
        finally:
            speaker.enrolled, L.voiced_only, L.long_and_not_him, L.pcaudio.from_speakers = keep_x
        check("under a second said right after they asked is theirs at the bar of a short answer; later, longer or another voice is not", brief_ == ["", "voice", "voice", "voice", "voice", "voice"], str(brief_))
        def number(text, voice=0.7, ago=9):
            w = watcher(voice=voice, heard=[text] * 8); w.talks(True); w.saying("Gym's on the books, forty euros on the first of February."); ago_by(w, 5); w.asked = time.monotonic() - ago
            return feed(w, [speech] * 14 + [quiet] * 12)[0] is not None
        got = [number("45."), number("Forty five."), number("Forty."), number("forty euros"), number("45.", 0.3), number("45.", ago=60), number("40 euros.")]
        def brief(voice, them):         # (over before their voice was judged twice)
            w = watcher(voice=voice, heard=["Forty five."] * 8); w.talks(True); w.saying("Forty euros on the first."); ago_by(w, 5); w.asked = time.monotonic() - 9; w.is_them = lambda b: them
            return feed(w, [speech] * 14 + [quiet] * 12)[0] is not None
        check("...also when their voice was never judged twice, asked about once more", [brief(0.3, True), brief(0.3, False)] == [True, False], "")
        def at_ten(text, score, ago=2, line="Sorting the reminder.", on=5):
            w = watcher(voice=0.3, heard=[text] * 8); w.talks(True); w.saying(line); ago_by(w, on); w.asked = time.monotonic() - ago; w.is_them = lambda b, bar=0.45: score >= bar
            return feed(w, [speech] * 14 + [quiet] * 24)[0] is not None
        ten = [at_ten("At 10.", 0.34), at_ten("At 10.", 0.2), at_ten("At 10.", 0.34, ago=30), at_ten("Lovely.", 0.34), at_ten("At 10.", 0.34, line="It rings at ten.")]
        w = watcher(voice=0.7, heard=["35 euros."] * 8); w.talks(True); w.saying("On it."); ago_by(w, 5); w.saying("Still at it."); ago_by(w, 2)
        w.saying("Gas, thirty euros on the tenth, monthly."); w.saying("I took that as the tenth, and updated your old thirty-five euro entry."); w.asked = time.monotonic() - 9; w.is_them = lambda b, bar=0.45: True
        early = w.new_number("35 euros."); ago_by(w, 9); check("a number that comes later in his line is theirs, however long ago his first line was; once he has said it, it is his", early and not w.new_number("35 euros."))
        def twice(texts, score, ago=2, line="Getting that reminder ready."):
            w = watcher(voice=0.3, heard=texts * 6); w.talks(True); w.saying(line); ago_by(w, 5); w.asked = time.monotonic() - ago; w.is_them = lambda b, bar=0.45: score >= bar
            return feed(w, [speech] * 14 + [quiet] * 24)[0] is not None
        six = [twice(["At 6,", "Add 6."], 0.27), twice(["At 6,", "Add 6."], 0.18), twice(["At 6,", "Add 7."], 0.27), twice(["At 6,", "Add 6."], 0.27, ago=20), twice(["At 6,", "Add 6."], 0.27, line="It rings at six.")]
        check("a bare number heard twice right after they asked is theirs, the small word before it heard either way", six == [True, False, False, False, False], str(six))
        later = [at_ten("Ten.", 0.5, line="Eight minutes, running. I'll call it at quarter to ten.", on=on) for on in (0.5, 5)]
        check("a number that comes only later in his line is theirs, not his echo", later == [True, False], str(later))
        check("a word or two right after they asked need no more of their voice than a short answer does", ten == [True, False, False, False, False], str(ten))
        same = {t: L.numbers_in(t) for t in ("forty five", "45.", "1,200 euros", "one thousand two hundred", "two hundred and fifty", "that one", "twenty twenty seven", "five six", "3000", "a hundred percent", "ten and five")}
        check("numbers are compared by value", list(same.values()) == [[45], [45], [1200], [1200], [250], [], [20, 27], [5, 6], [3000], [100], [10, 5]], str(same))
        check("a number he has not said is theirs, in digits or words; one he has said, or another voice, is not", got == [True, True, False, False, False, False, False], str(got))
        def after(voice, asked):
            w = watcher(voice=voice, heard=["Half past nine."] * 8); w.talks(True); w.saying("The market opens at half past nine.")
            w.said = [(s[0] - 12, *s[1:]) for s in w.said]; w.asked = time.monotonic() - 2 if asked else -99.0
            w.saying("Looking."); return feed(w, [speech] * 14 + [quiet] * 12)[0] is not None
        got = [after(0.6, True), after(0.3, True), after(0.6, False)]
        check("a line from before their last request is no longer his echo: the same words are theirs, in their voice", got == [True, False, False], str(got))
        W = L.better_whole
        got = [W("Get in the mud is ready.", "Thursday.", False, True), W("Stop.", "Top.", False, True), W("Not Monday.", "Monday.", False, True), W("At eight.", "Eight.", False, True), W("No, not that one.", "Yes.", False, True), W("Which one?", "Ready.", False, False), W("Add the", "Add the rice.", False, False)]
        check("one word heard in the whole recording beats a garbled first look, not a right one", got == [True, False, False, False, False, False, True], str(got))
        def mine(text, voice=0.7):
            w = watcher(voice=voice, heard=[text] * 8); w.talks(True); w.saying("Drop that lamp one?"); w.saying("Next is the plumber at five, then your letter at noon."); w.asked = -99.0
            return feed(w, [speech] * 14 + [quiet] * 12)[0] is not None
        got = [mine("Drop the plumber one."), mine("the plumber at five"), mine("Drop the plumber one.", 0.3)]
        check("a request made of words from his last lines is theirs; a piece of his line, or another voice, is not", got == [True, False, False], str(got))
        keep_s, keep_e = L.not_theirs, speaker.enrolled
        speaker.enrolled, L.not_theirs = lambda: True, lambda s, *a: ("voice", None, False)
        try:
            got = []
            for v, blocks in ((0.35, [speech] * 5), (0.1, [speech] * 5), (0.35, [speech])):
                speaker.score = lambda samples, v=v: v
                got.append((L.said_in_the_gap(vad, blocks + [quiet] * 6, 0), L.GAP_LOST[0]))
        finally:
            L.not_theirs, speaker.enrolled = keep_s, keep_e
        L.not_theirs, speaker.enrolled = lambda s, *a: ("voice", 0.3, False), lambda: True
        try:
            speaker.score = lambda samples: 0.44
            near = [L.said_in_the_gap(vad, [speech] * 3 + [quiet] * 6, 0, a) is not None for a in (True, False)]
            speaker.score = lambda samples: 0.28
            speaker.score = lambda samples: 0.4
            L.not_theirs = lambda s, *a: ("speakers", 0.3, True)
            tv = [L.said_in_the_gap(vad, [speech] * n + [quiet] * 6, 0, True) for n in (3, 6)]
            L.not_theirs = lambda s, *a: ("voice", 0.4, False)
            tv.append(L.said_in_the_gap(vad, [speech] * 9 + [quiet] * 6, 0, True))
            speaker.score = lambda samples: 0.28
            near.append((L.said_in_the_gap(vad, [speech] * 3 + [quiet] * 6, 0, True), L.GAP_LOST[0]))
        finally:
            L.not_theirs, speaker.enrolled = keep_s, keep_e
        check("...never what the PC itself plays, nor a longer clip that was refused", tv == [None] * 3, str(tv))
        check("a short yes to his question is taken when it is near their voice; less near, he asks again", near == [True, False, (None, True)], str(near))
        check("a yes over the last word of his question, too short to be sure of: not taken, and he asks for it again; not for a stranger or a click", got == [(None, True), (None, False), (None, False)], str(got))
        w = watcher(); w.voice_on = False; w.before = [quiet] * 3
        for _ in range(10):
            w.feed(vad, speech)
        check("what they had begun before he spoke stands in front of the rest", len(w.so_far()) == 13, str(len(w.so_far())))
        for _ in range(20):
            w.feed(vad, speech)
        check("...and not once the recording begins later than that", (setattr(w, "since", 2), len(w.so_far()))[1] == 21, str(len(w.so_far())))
        said = {"t": ""}; L.transcribe = lambda samples, lang=None, fast=False: said["t"]
        got = []
        for said["t"] in ("Alright, thanks, Assistant.", "Good night.", "Did you have a good night, Assistant?", "No thanks, I'm full. Assistant?"):
            got.append(L.thanked([speech]))
        check("\"thanks\" before his name is no call", got == [{"thanks": True}, {"night": True}, {}, {}] and L.thanked(None) == {}, str(got))
        w = watcher(voice=0.3, heard=["Wait, which salmon is it, the cotton one?"] * 8); w.words_off_until = time.monotonic() + 60
        hit, _ = feed(w, [speech] * 45)
        check("...and words alone do not", hit is None, str(hit and hit[:2]))
        hit, _ = feed(watcher(voice=0.45, heard=short), [speech] * 45)
        check("...not in a voice that may be his own or somebody else's", hit is None, str(hit and hit[:2]))
        hit, _ = feed(watcher(voice=0.7, heard=["The ferry takes two hours, salmon.", "The ferry leaves at nine.", "The crossing takes two hours, cotton.", "The ferry leaves at nine."]), [speech] * 45)
        check("...nor a word heard once: that is how he is misheard", hit is None, str(hit and hit[:2]))
    finally:
        L.transcribe, L.emit, L.whisper, L.save_echo, L.ECHO, L.ECHO_FILE, speaker.score = keep
        for t in threading.enumerate():
            if t is not threading.current_thread() and t.daemon and getattr(t, "_target", None) and t._target.__name__ in ("_run", "_vrun"):
                t.join(2)
