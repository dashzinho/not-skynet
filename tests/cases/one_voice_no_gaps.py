"""14 Dec 2026, from a week of state/logs/voice.jsonl (576 replies):
- 6% of the joins between two pieces of one answer had silence that was not meant (median 0.47 s, 15 over a second):
  a short piece, then a long one that took longer to make (the natural voice: about 322 ms + 57 ms a word) than the
  short one took to play. The long one is now cut at a sentence end, else at a clause, and its start is made first.
- 9 replies changed voice half way, 5 of them from the twin back to the natural voice. A reply that began in the twin
  now ends in it.
- his French and Portuguese stock lines were made ready under a name the natural-voice mode never reads, so none of
  the 49 was ever instant there. They are now kept where that mode looks for them.
- the log could not say how long a "stop" took, how long a gap was, or whether the twin's line came from the cache.
All with a made-up voice: no model, no speakers, and never his own log."""
import ast, hashlib, json, os, re, subprocess, sys, tempfile, threading
from pathlib import Path

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load(funcs, names, ns):
    """Some of the daemon's functions and values alone (importing it would load the voice model and open the speakers)."""
    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    keep = [n for n in ast.parse(src).body if (isinstance(n, ast.FunctionDef) and n.name in funcs)
            or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") in names for t in n.targets))]
    missing = set(funcs) - {n.name for n in keep if isinstance(n, ast.FunctionDef)}
    if missing:
        raise RuntimeError("not in the daemon: " + ", ".join(sorted(missing)))
    exec(compile(ast.Module(body=keep, type_ignores=[]), "tts_daemon", "exec"), ns)
    return ns, src


class FakeKokoro:
    """Stands in for the model: counts what it is asked to make."""
    def __init__(self):
        self.made = []

    def create(self, text, voice=None, speed=1.0, lang=None):
        self.made.append((text, speed, lang))
        return np.full(2400, 0.1, dtype=np.float32), 24000


class FakeCB:
    """The natural voice, as the daemon sees it."""
    SLOW = "it was slow on a line"

    def __init__(self):
        self.ready, self.is_alive, self.game, self.mtl, self.base_speed, self.asked, self.other = True, True, False, False, 1.05, [], False

    def key(self):
        return "chatterbox:"

    def alive(self):
        return self.is_alive

    def allowed(self):
        return self.is_alive

    def speaks(self, lang, live=True):
        return lang == "en" or (self.other and live)

    def why_not(self, lang):
        return "it failed on that line"

    def make(self, text, lang="en"):
        self.asked.append(text)
        return np.full(2400, 0.2, dtype=np.float32)


def voice(tmp):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import languages
    k, cb = FakeKokoro(), FakeCB()
    ns = {"re": re, "os": os, "np": np, "hashlib": hashlib, "languages": languages, "kokoro": k, "CB": cb, "CACHE": Path(tmp),
          "RATE": 24000, "trim": lambda s: s, "prune_cache": lambda: None, "speaking": False, "pending": 0,
          "twin_of": lambda key: {"style": "the twin", "lang": "en-us", "speed": 1.0}}
    load(("synth", "stand_in", "stand_in_key", "warm_one", "cache_key", "speakable", "no_tags", "lang_of"),
         ("_HUMS", "TAGS_RX", "made", "CACHE_MAX_WORDS", "ACCENT"), ns)
    return ns, k, cb


def run(check):
    # ---- 1. no silence between a short piece and a long one ----
    try:
        ns, src = load(("synth_secs", "gap_split", "may_cut"), ("SYNTH_MS", "GAP_MIN_WORDS", "ABBREVIATIONS", "SENTENCE_END", "CLAUSE_END"), {"re": re})
    except Exception as e:
        check("the gap guard is there", False, repr(e)); return
    secs, split = ns["synth_secs"], ns["gap_split"]
    check("how long a piece takes to make, as measured: the natural voice 322 ms + 57 ms a word",
          abs(secs(10, "chatterbox") - 0.892) < 1e-6 and abs(secs(30, "chatterbox") - 2.032) < 1e-6 and secs(10, "twin") < secs(10, "chatterbox"),
          f'{secs(10, "chatterbox")} {secs(30, "chatterbox")} {secs(10, "twin")}')
    two = ("The meeting moved to three because the room was double booked by the other team. "
           "I have told everyone who was invited and nobody has objected so far.")
    check("a reply's first piece is left as it is (nothing is playing yet)", split(two, "chatterbox", 0.0) == (two, None), str(split(two, "chatterbox", 0.0)))
    check("a piece that is made before the sound runs out is left whole (one tune across the full stop)", split(two, "chatterbox", 3.0) == (two, None))
    h, t = split(two, "chatterbox", 0.8)
    check("a long piece after a short one is cut at the sentence end: its start is made first",
          h == "The meeting moved to three because the room was double booked by the other team." and t.startswith("I have told"), str((h, t)))
    check("nothing of it is lost", f"{h} {t}" == two, str((h, t)))
    one = "If you leave before five, which I would, you will miss the worst of the traffic on the bridge and be home well before the match starts."
    h, t = split(one, "chatterbox", 0.8)
    check("one long sentence is cut at a clause, the last one that is ready in time",
          h == "If you leave before five, which I would," and t.startswith("you will miss") and secs(len(h.split()), "chatterbox") <= 0.8, str((h, t)))
    h, t = split(one, "chatterbox", 0.4)
    check("when no start would be ready in time, the shortest one is taken (the smallest gap)", h == "If you leave before five,", str((h, t)))
    check("a short piece is never cut", split("It moved to three, so you have time.", "chatterbox", 0.1)[1] is None)
    num = "The total for the month came to 1, 250 francs which is a little more than the month before that"
    check("never inside a number", split(num, "chatterbox", 0.5)[1] is None, str(split(num, "chatterbox", 0.5)))
    abbr = "You are seeing the new dentist Dr. Keller on Thursday morning and the old one e.g. never again I would hope"
    check("never after an abbreviation", split(abbr, "chatterbox", 0.5)[1] is None, str(split(abbr, "chatterbox", 0.5)))
    edge = "Yes. That works for everyone on the list and the room is free for the whole afternoon as well."
    check("neither half is left with a word or two", split(edge, "chatterbox", 0.3)[1] is None, str(split(edge, "chatterbox", 0.3)))
    loop = src[src.index("def synth_loop("):src.index("def monitor_loop(")]
    check("the player asks before making each piece, in English only, and the rest goes next, before anything queued",
          "gap_split(" in loop and '== "en"' in loop and "back.append(" in loop and "buffered_secs()" in loop, "")
    check("a piece is cut once: its rest is not cut again (the tune is kept where it can be)", "whole" in loop, "")

    # the player itself, with a made-up voice: half a second of sound a piece, the natural voice not ready at first
    import queue, time as _t
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import languages
    events, calls, cbx = [], [], FakeCB()
    cbx.ready = False

    def fake_synth(text, voice, speed, engine="kokoro", hint=None, twin=False):
        calls.append((text, twin))
        lns["made"]["by"] = "chatterbox" if cbx.ready and not twin else "twin"
        return np.full(12000, 0.1, dtype=np.float32)
    lns = {"re": re, "np": np, "time": _t, "queue": queue, "languages": languages, "CB": cbx, "Chatterbox": FakeCB, "jobs": queue.Queue(), "gen": 0, "lock": threading.Lock(),
           "buf": [], "buf_pos": 0, "pending": 3, "RATE": 24000, "out": events.append, "ensure_stream": lambda: True, "piece_text": {}, "synth": fake_synth}
    try:
        load(("synth_loop", "buffered_secs", "gap_split", "synth_secs", "may_cut", "pause_after", "marks"),
             ("SYNTH_MS", "GAP_MIN_WORDS", "ABBREVIATIONS", "SENTENCES", "SENTENCE_END", "CLAUSE_END", "made", "first", "reply", "under"), lns)
    except Exception as e:
        check("the player loads", False, repr(e)); return
    threading.Thread(target=lns["synth_loop"], daemon=True).start()
    lns["jobs"].put((0, "Right.", "v", 1.0, 1.0, "chatterbox", None))
    t0 = _t.time()
    while len(calls) < 1 and _t.time() - t0 < 5:
        _t.sleep(0.01)
    cbx.ready = True                                   # the natural voice is back after the reply's first piece
    lns["jobs"].put((0, two, "v", 1.0, 1.0, "chatterbox", None))
    lns["jobs"].put((0, "And that is all.", "v", 1.0, 1.0, "chatterbox", None))
    while (len(calls) < 4 or lns["pending"] > 0) and _t.time() - t0 < 5:
        _t.sleep(0.01)
    check("in the player: the long piece after the short one is made in two parts, in order, before what was queued behind it",
          [c[0] for c in calls] == ["Right.", two.split(". ")[0] + ".", two.split(". ")[1], "And that is all."], str(calls))
    check("and he is still counted as speaking until the last part is in (nothing is lost or counted twice)",
          lns["pending"] == 0 and len(lns["buf"]) == 8, f'{lns["pending"]} {len(lns["buf"])}')
    mades = [e for e in events if e.get("e") == "made"]
    check("the log shows which piece was cut", [bool(e.get("cut")) for e in mades] == [False, True, False, False], str(mades))
    check("in the player: the reply began in the twin, so every later piece is asked of the twin",
          [c[1] for c in calls] == [False, True, True, True] and all(e["by"] == "twin" for e in mades), str(calls))
    lns["reply"].update(twin=False, n=0); lns["buf"].clear(); calls.clear(); lns["pending"] = 2
    lns["jobs"].put((0, "Right.", "v", 1.0, 1.0, "chatterbox", None))
    lns["jobs"].put((0, "Je regarde ça tout de suite, et je te dis ce que je trouve dans une minute ou deux.", "v", 1.0, 1.0, "chatterbox", None))
    while (len(calls) < 2 or lns["pending"] > 0) and _t.time() - t0 < 10:
        _t.sleep(0.01)
    check("a reply that began in the natural voice is not held to the twin, and another language is cut as before (not here)",
          len(calls) == 2 and [c[1] for c in calls] == [False, False], str(calls))

    # ---- 2. one voice per reply, and 3. the stock lines of other languages where the mode looks for them ----
    tmp = tempfile.mkdtemp(prefix="assistant-voice-")
    try:
        ns, k, cb = voice(tmp)
    except Exception as e:
        check("the voice's functions load", False, repr(e)); return
    synth, made = ns["synth"], ns["made"]
    long_line = "This one is long enough that it is never kept in the cache of short lines at all."
    synth(long_line, "bm_george", 1.2, "chatterbox")
    check("the natural voice says a line when it can", made["by"] == "chatterbox" and len(cb.asked) == 1, str(made))
    synth(long_line, "bm_george", 1.2, "chatterbox", None, twin=True)
    check("a reply that began in the twin stays in it, though the natural voice is ready again",
          made["by"] == "twin" and len(cb.asked) == 1 and len(k.made) == 1, f"{made} {cb.asked}")
    check("and the log says that is why", "twin" in made["why"] and made["why"] != "it failed on that line", made["why"])
    check("the twin's line was made, not found", made.get("cached") is False, str(made))
    check("the player keeps the twin for the rest of the reply; a stop or a new reply lets the natural voice back",
          'reply["twin"] = True' in loop and 'twin=reply["twin"]' in loop
          and "reply.update(twin=False, n=0)" in src[src.index("def stop_all("):src.index("def warm_loop(")]
          and "reply.update(twin=False, n=0)" in src[src.index('elif op == "say"'):], "")

    fr = "Je m'en occupe tout de suite."
    k.made.clear()
    plain, kept = ns["cache_key"](fr, "bm_george", 1.2), ns["stand_in_key"](fr, "bm_george", 1.2, "chatterbox")
    check("the natural-voice mode keeps its twin's lines under its own name and speed, not Kokoro's",
          kept == ns["cache_key"](fr, "twin:chatterbox:", round(1.0 * 1.2 / 1.05, 2)) and kept != plain, f"{kept} {plain}")
    check("with Kokoro chosen, the name is Kokoro's, as before", ns["stand_in_key"](fr, "bm_george", 1.2, "kokoro") == plain)
    ns["warm_one"](fr, "bm_george", 1.2, "chatterbox")
    check("a French stock line is made ready where the natural-voice mode will look for it", kept.exists() and not plain.exists() and len(k.made) == 1,
          f"{kept.exists()} {plain.exists()} {k.made}")
    check("without asking the natural voice for it (its other-language model is not loaded for a warm-up)", len(cb.asked) == 1, str(cb.asked))
    synth(fr, "bm_george", 1.2, "chatterbox")
    check("so it plays at once when he says it: nothing is made", made["by"] == "twin" and made.get("cached") is True and len(k.made) == 1, f"{made} {k.made}")
    ns["warm_one"](fr, "bm_george", 1.2, "chatterbox")
    check("and it is not made twice", len(k.made) == 1, str(k.made))
    ns["warm_one"]("Bom dia.", "bm_george", 1.2, "kokoro")
    check("with Kokoro chosen, warming is as it was", ns["cache_key"]("Bom dia.", "bm_george", 1.2).exists())

    class Clock:                                   # a game is on: the warm-up waits; here the wait ends the game
        waits = 0

        @staticmethod
        def sleep(s):
            Clock.waits += 1
            cb.game = False
    ns["time"], cb.game = Clock, True
    n = len(k.made)
    ns["warm_one"]("Je regarde ça tout de suite.", "bm_george", 1.2, "chatterbox")
    check("never during a game: it waits for the game to end", Clock.waits == 1 and len(k.made) == n + 1, f"{Clock.waits} {len(k.made) - n}")

    # ---- 4. what the log can now say ----
    import time as _time
    lock = threading.Lock()
    pns = {"np": np, "time": _time, "lock": lock, "buf": [], "buf_pos": 0, "piece_text": {}, "playing": [], "pending": 1, "RATE": 24000,
           "duck": {"target": 1.0, "g": 1.0}, "ECHO": {"port": 0}, "level": [0.0], "bands": [0.0] * 8, "band_levels": lambda x: [0.0] * 8,
           "first": {"t": 0.0, "by": ""}, "under": {"n": 0}, "halt": {"t": 0.0, "ms": None, "pieces": 0, "pipe": None}}
    try:
        load(("callback",), (), pns)
    except Exception as e:
        check("the player loads", False, repr(e)); return
    block = np.zeros((480, 1), dtype=np.float32)
    pns["callback"](block, 480, None, None)
    check("silence while a piece is still being made is counted", pns["under"]["n"] == 480, str(pns["under"]))
    pns["first"]["t"] = 5.0
    pns["callback"](block, 480, None, None)
    check("not before a reply's first sound (that wait is measured apart)", pns["under"]["n"] == 480, str(pns["under"]))
    pns["first"]["t"], pns["pending"] = 0.0, 0
    pns["callback"](block, 480, None, None)
    check("and not once he has finished", pns["under"]["n"] == 480, str(pns["under"]))
    pns["buf"].append(np.full(480, 0.5, dtype=np.float32)); pns["pending"] = 1
    pns["callback"](block, 480, None, None)
    check("sound still plays as before", abs(float(block[:, 0].mean()) - 0.5) < 1e-6 and pns["under"]["n"] == 480 and not pns["buf"], str(pns["under"]))
    pns["halt"].update(t=_time.monotonic() - 0.03, ms=None)
    pns["callback"](block, 480, None, None)
    check("after a stop, the first block of silence is timed", pns["halt"]["ms"] is not None and 0.02 < pns["halt"]["ms"] < 1, str(pns["halt"]))
    check("the daemon reports the stop, the gap and the cache", '"e": "stop"' in src and '"e": "gap"' in src and '"cached": made["cached"]' in src, "")

    js = r"""
const path = require('path'), fs = require('fs'), os = require('os'), { EventEmitter } = require('events');
const cp = require('child_process');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-speech-')); fs.mkdirSync(path.join(tmp, 'logs'));
const sent = [];
cp.spawn = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.stdin = { write: (l) => sent.push(JSON.parse(l)) }; return p; };
cp.execFile = () => {};
const J = new EventEmitter();
Object.assign(J, { L: { pace: () => 1, stockPhrases: () => [] }, settings: {}, s: {}, clients: new Set(), bootAt: 0, healer: { note() {}, incident() {}, resting: () => 0 },
  P: { data: (...a) => path.join(tmp, ...a), STATE: tmp, CONFIG: tmp, PY: 'python', VOICE: tmp, profile: () => ({}) },
  log() {}, onMessage() {}, route() {}, tellEar() {}, hasMain: () => false, send() {}, save() {} });
require(path.join(process.argv[1], 'app', 'features', 'voice', 'speech.js'))(J);
J.startTts();
const before = Date.now();
J.tts.proc.stdout.emit('data', JSON.stringify({ e: 'made', by: 'twin', why: 'it was loading', words: 7, ms: 412, cached: true }) + '\n'
  + JSON.stringify({ e: 'gap', ms: 480, words: 21, by: 'chatterbox' }) + '\n' + JSON.stringify({ e: 'stop', ms: 61, out_ms: 40, pieces: 2 }) + '\n'
  + JSON.stringify({ e: 'first', ms: 900, by: 'chatterbox' }) + '\n' + JSON.stringify({ e: 'piece', text: 'not for the log' }) + '\n');
J.hush();
const rows = fs.readFileSync(path.join(tmp, 'logs', 'voice.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l));
console.log(JSON.stringify({ rows, before, after: Date.now(), stop: sent.find((m) => m.op === 'stop') }));
process.exit(0);
"""
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("speech.js writes the log", False, (r.stderr or r.stdout)[-400:]); return
    rows = o["rows"]
    check("every line of the log has the time to the millisecond, beside the second it always had",
          len(rows) == 4 and all(o["before"] <= x.get("tms", 0) <= o["after"] and x["t"] == round(x["tms"] / 1000) for x in rows), str(rows))
    m = rows[0]
    check("what was there stays as it was (the health report reads it)", m["e"] == "made" and m["by"] == "twin" and m["why"] == "it was loading"
          and m["words"] == 7 and m["ms"] == 412 and rows[3]["e"] == "first" and rows[3]["ms"] == 900, str(rows))
    check("whether the twin's line came from the cache, each gap and each stop are written down",
          m.get("cached") is True and rows[1]["e"] == "gap" and rows[1]["ms"] == 480 and rows[2]["e"] == "stop" and rows[2]["ms"] == 61, str(rows))
    check("a stop carries the moment it was asked for, so the daemon can time it from there",
          bool(o["stop"]) and o["before"] <= o["stop"].get("at", 0) <= o["after"], str(o["stop"]))
