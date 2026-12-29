"""26 Dec 2026, a week of his own logs: "sometimes he ... gets cut off". Once that week he stopped dead in the middle
of a sentence for eight seconds: the natural voice did not answer for one piece, and the wait for it was twelve
seconds whatever the piece (fifteen words take it about a second). The person began to answer into the silence, and
the late half was stopped a quarter of a second after it began.
Now a piece is waited for three times as long as this PC takes for a piece of that length (three seconds at least,
twelve at most, and twelve while nothing has been measured here yet); then its twin says it, and the rest of that
reply. The natural voice is not restarted for that: it rests only once the piece it never answered is twelve seconds
old, as before, and a late answer is thrown away. A piece it was late for counts as one it could not keep up with:
after three in a row it steps aside for five minutes, as it does for pieces that came back slowly, or every reply
of a busy spell would begin with that wait.
And "he got cut off" could not be checked in the log: a stop wrote a record only when it cut sound he had asked to
stop, a line that interrupted another wrote none, and a line refused because he was muted, at volume 0 or in quiet
mode left nothing. Each stop that drops something now leaves one record (why, the pieces not made, the pieces not
played out, the seconds of them), and each refusal one line: what kind of line and how long, never its words."""
import ast, json, os, queue, subprocess, sys, tempfile, threading, time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# a natural voice of the test's own: a piece takes a tenth of a second, and one that says how long to sleep takes that
FAKE = r'''
import json, re, sys, time, numpy as np
print(json.dumps({"ready": True, "sr": 24000}), flush=True)
for line in sys.stdin:
    r = json.loads(line)
    m = re.search(r"sleep (\d+)", r["text"])
    time.sleep(float(m.group(1)) if m else 0.1)
    np.save(r["out"], (np.sin(np.arange(24000) / 8) * 0.5).astype(np.float32))
    print(json.dumps({"id": r["id"], "ok": True}), flush=True)
'''


def load(tmp):
    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    keep = [n for n in tree.body if (isinstance(n, ast.ClassDef) and n.name == "Chatterbox")
            or (isinstance(n, ast.FunctionDef) and n.name in ("trim", "kill_tree", "stop_all"))]
    events = []

    class FakeP:
        STATE = tmp

        @staticmethod
        def data(*parts):
            f = os.path.join(tmp, *parts); os.makedirs(os.path.dirname(f), exist_ok=True); return f
    ns = {"os": os, "json": json, "time": time, "queue": queue, "threading": threading, "subprocess": subprocess,
          "np": np, "P": FakeP, "out": events.append, "RATE": 24000, "CB_RMS": 0.075, "CB_LANGS": {"en"}, "CB_SLOW": 0.95, "MTL_WAIT": 10,
          "IDLE_KEEP_GB": 4.0, "IDLE_VOICE_GB": 2.5, "MTL_ROOM": 4.0, "RELOAD_WAIT": 3, "speaking": False, "pending": 0,
          "CB_REST": (600, 1800, 7200, 21600)}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "tts_daemon", "exec"), ns)
    return ns, events, src


JS = r"""
const path = require('path'), fs = require('fs'), { EventEmitter } = require('events');
const root = process.argv[1], tmp = process.argv[2];
const cp = require('child_process');
let proc = null;
cp.spawn = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.stdin = { write: () => true }; proc = p; return p; };
const logs = [], bus = new EventEmitter();
const J = { L: { pace: () => 1, stockPhrases: () => [] }, settings: {}, log: (m) => logs.push(String(m)),
  P: { data: (...p) => path.join(tmp, ...p), STATE: tmp, CONFIG: tmp, PY: 'python', VOICE: tmp, profile: () => ({}) },
  on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), onMessage: () => {}, route: () => {}, healer: { note: () => {}, incident: () => {}, resting: () => 0 },
  s: { earState: 'standby', lastOut: 0 }, clients: new Set(), bootAt: Date.now() - 60e3, tellEar: () => {}, hasMain: () => false, send: () => {} };
fs.mkdirSync(path.join(tmp, 'logs'), { recursive: true });
require(path.join(root, 'app', 'features', 'voice', 'speech.js'))(J);
J.startTts();
proc.stdout.emit('data', '{"e":"ready"}\n');
const out = {}, since = (n) => logs.slice(n);
const SECRET = 'The parcel with the garden hose is at the pickup point.';
let n = logs.length;
out.said = J.say(SECRET);
out.saidLogged = since(n).filter((l) => /not said/.test(l)).length;
fs.writeFileSync(path.join(tmp, 'muted'), '');
n = logs.length;
out.muted = [J.say(SECRET), J.say('And a second sentence of it.', { part: true })];
out.mutedLog = since(n).filter((l) => /not said/.test(l));
fs.unlinkSync(path.join(tmp, 'muted'));
J.settings.volume = 0;
n = logs.length;
out.silent = J.say(SECRET, { interrupt: true });
out.silentLog = since(n).filter((l) => /not said/.test(l));
J.settings.volume = 1;
// what the voice daemon reports of a stop, and of a piece the natural voice was late for
n = logs.length;
proc.stdout.emit('data', JSON.stringify({ e: 'dropped', why: 'interrupt', unmade: 2, waiting: 1, secs: 3.4 }) + '\n');
proc.stdout.emit('data', JSON.stringify({ e: 'late', words: 15, waited: 3.5 }) + '\n');
out.daemonLog = since(n);
out.leak = logs.some((l) => /garden hose|second sentence/.test(l));
let lines = []; try { lines = fs.readFileSync(path.join(tmp, 'logs', 'voice.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l)); } catch {}
out.recorded = lines.map((l) => l.e);
console.log(JSON.stringify(out));
process.exit(0);
"""

# a narration that is not said (quiet mode): one line, by its length
REPLIES = r"""const path = require('path'), fs = require('fs'), os = require('os');
const root = process.argv[1];
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-narration-'));
const h = {}, said = [], logs = [];
const quiet = { on: false };
const J = { L: { ...require(path.join(root, 'app/core/engine/run/local.js')) }, settings: {}, s: { thinking: false, turnOpen: false, lastUserText: '', earState: 'standby', lastSubmit: Date.now() },
  P: { person: () => ({ He: 'They', he: 'they', him: 'them', his: 'their', s: '' }), data: (...p) => path.join(dir, ...p), PRESENCE: path.join(root, 'app', 'features', 'presence'), REMINDERS: path.join(root, 'app', 'features', 'presence'), RUNS: path.join(root, 'app', 'features', 'presence'), EVOLVE: path.join(root, 'app', 'features', 'presence'), PY: 'python' },
  log: (m) => logs.push(String(m)), send: () => {}, setStatus: () => {}, setThinking: () => {},
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).forEach((f) => f(a)); },
  say: (t) => { said.push(t); return true; }, isMuted: () => false, isSpeaking: () => false, speechEndedAt: () => 0, present: () => true,
  harness: { handleError: () => false }, lastRequest: () => ({}), isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null,
  healer: { incident: () => {} } };
J.L.isQuiet = () => quiet.on; J.L.busyNow = () => '';
require(path.join(root, 'app/core/engine/guard/asks.js'))(J);
require(path.join(root, 'app/core/mind/replies.js'))(J);
const asks = (text) => { J.s.lastUserText = text; h.request.forEach((f) => f({ text })); };
const narrates = (text) => h.harness.forEach((f) => f({ k: 'text', text, final: false }));
const out = {};
asks('sort the photos of the garden by month');
narrates('Sorting the garden photos into twelve folders by month.');
out.said = said.slice();
quiet.on = true;
asks('and the ones of the harbour too');
const n = logs.length;
narrates('The harbour photos go into the same twelve folders.');
out.quietSaid = said.length - out.said.length;
out.quietLog = logs.slice(n);
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    tmp = tempfile.mkdtemp(prefix="assistant-stall-")
    fake = os.path.join(tmp, "fake_worker.py")
    open(fake, "w", encoding="utf-8").write(FAKE)
    ns, events, src = load(tmp)
    ns["CB_PY"], ns["CB_WORKER"] = sys.executable, fake

    def engine():
        cb = ns["Chatterbox"]()

        def start(voice_file=None, _cb=cb):
            if _cb.proc and _cb.proc.poll() is None or time.monotonic() < _cb.down_until:
                return
            _cb.proc = subprocess.Popen([sys.executable, "-u", fake], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
            _cb.ready = False
            threading.Thread(target=_cb.read, args=(_cb.proc,), daemon=True).start()
        cb.start = start
        start()
        t = time.time()
        while not cb.ready and time.time() - t < 15:
            time.sleep(0.05)
        return cb

    def timed(cb, text):
        t = time.monotonic(); s = cb.make(text)
        return s, time.monotonic() - t

    cb = engine()
    check("on a PC where nothing has been measured yet a piece is waited for as before, twelve seconds",
          getattr(cb, "WAIT", None) == 12 and hasattr(cb, "patience") and cb.patience(15, "en") == 12, str(getattr(cb, "WAIT", None)))
    if not hasattr(cb, "patience"):
        cb.stop()
        return
    made = [cb.make(t) for t in ("Good morning to you.", "The kettle is on.", "Bread is in the oven now.")]
    check("the natural voice says its pieces, and how long they took here is kept", all(s is not None and len(s) for s in made) and len(cb.costs[True]) == 3, str(cb.costs))
    # (what the week's log measured: a third of a second to begin and 57 ms a word, so fifteen words in 1.2 s)
    cb.costs[True] = [0.057] * 5
    check("fifteen words are waited for 3.6 s, four words three seconds, and nothing more than twelve",
          abs(cb.patience(15, "en") - 3.59) < 0.05 and cb.patience(4, "en") == 3.0 and cb.patience(400, "en") == 12, str([cb.patience(n, "en") for n in (15, 4, 400)]))
    check("another language has its own measure: none yet, so twelve seconds", cb.patience(15, "fr") == 12, str(cb.patience(15, "fr")))

    n0 = len(events)
    s, took = timed(cb, "This one takes its time, sleep 5 seconds.")
    check("a piece the natural voice does not answer is given to its twin after three seconds, not twelve", s is None and 2.8 <= took <= 4.0, f"{took:.1f} s")
    check("...it is not restarted for that, and the log has the wait and the length, never the words",
          cb.proc is not None and cb.proc.poll() is None and [e for e in events[n0:] if e.get("e") == "late"] == [{"e": "late", "words": 8, "waited": 3.0}], str(events[n0:]))
    check("...the reason for the twin is that, and the reply ends in the twin for it",
          cb.why_not("en") == cb.SLOW and 'made["why"] == Chatterbox.SLOW' in src, cb.why_not("en"))
    s, took = timed(cb, "The next piece.")
    check("while it is still at that piece the next one goes to the twin at once", s is None and took < 0.5, f"{took:.2f} s")
    time.sleep(3.0)
    s, took = timed(cb, "And it is back.")
    left = [f for f in os.listdir(os.path.join(tmp, "voice-cache")) if f.startswith("cb-")]
    check("once its late answer has come it speaks again, and the late piece is thrown away", s is not None and len(s) and cb.late is None and left == [], f"{took:.1f} s {left}")
    check("...and one late piece with a good one after it is not held against it", cb.slow == 0 and cb.allowed(), str(cb.slow))
    n0, counted = len(events), []
    for i in range(3):
        s, took = timed(cb, "Slow once more, sleep 4 seconds.")
        counted.append((s is None, cb.slow, cb.allowed()))
        time.sleep(1.6)
        cb.behind()                              # (its late answer has come: read and thrown away, as the next piece would)
    aside = [e for e in events[n0:] if e.get("e") == "engine"]
    check("late for three pieces in a row, it steps aside for five minutes: the next reply is not asked of it, and the reason is that it could not keep up",
          counted == [(True, 1, True), (True, 2, True), (True, 0, False)] and 290 < cb.slow_until - time.monotonic() <= 300 and cb.late is None
          and cb.why_not("en") == "it could not keep up" and len(aside) == 1 and "could not keep up" in aside[0].get("why", ""), str([counted, aside]))
    cb.stop()

    cb = engine()
    cb.costs[True] = [0.057] * 5
    cb.WAIT = 5                                  # (twelve in the product: the test does not wait that long)
    n0 = len(events)
    s, took = timed(cb, "This one never comes, sleep 60 seconds.")
    check("a piece that never comes: the twin after three seconds", s is None and took < 4.0 and cb.proc is not None, f"{took:.1f} s")
    time.sleep(2.2)
    s, took = timed(cb, "Is anybody there?")
    errs = [e for e in events[n0:] if e.get("e") == "error"]
    check("...and the natural voice rests once that piece is as old as the longest wait, as before",
          s is None and cb.proc is None and cb.down_until > time.monotonic() + 60 and len(errs) == 1 and "did not answer in time" in errs[0]["message"], f"{errs} {cb.proc}")
    cb.stop()

    # ---- a stop leaves a record ----
    def stopped(buf, pos, pending, **kw):
        got = []
        ns.update(lock=threading.Lock(), buf=list(buf), buf_pos=pos, pending=pending, gen=0, halt={"t": 0.0, "ms": None, "pieces": 0, "pipe": None},
                  reply={"twin": False, "n": 0}, under={"n": 0}, piece_text={}, duck={"target": 1.0, "g": 1.0}, jobs=queue.Queue(),
                  set_speaking=lambda on: None, out=got.append)
        ns["jobs"].put(("a piece",))
        ns["stop_all"](**kw)
        return got, ns["buf"], ns["pending"], ns["jobs"].empty()
    sound = lambda secs: np.full(int(24000 * secs), 0.2, np.float32)
    gap = np.zeros(4800, np.float32)
    got, buf, pending, empty = stopped([sound(1.0), gap, sound(2.0), gap], 12000, 2)
    check("a stop with sound and pieces still to come leaves one record: why, the pieces, the seconds",
          got == [{"e": "dropped", "why": "stop", "unmade": 2, "waiting": 2, "secs": 2.5}], str(got))
    check("...and stops it all, as before", buf == [] and pending == 0 and empty, str((len(buf), pending, empty)))
    got = stopped([sound(1.0), gap], 0, 0, why="interrupt")[0]
    check("a line that takes the place of another says so", got == [{"e": "dropped", "why": "interrupt", "unmade": 0, "waiting": 1, "secs": 1.0}]
          and 'stop_all(why="interrupt")' in src, str(got))
    check("a stop with nothing to drop, or only the pause after his last word, leaves none", stopped([], 0, 0)[0] == [] and stopped([gap], 100, 0)[0] == [], "")

    # ---- the app's side ----
    r = subprocess.run(["node", "-e", JS, ROOT, tmp], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the voice's side of the app runs with a daemon of the test's own", False, (r.stderr or r.stdout)[-400:])
        return
    check("a line that is said leaves no such line", o["said"] is True and o["saidLogged"] == 0, str(o))
    check("muted: each line refused is in the log, by its kind and length",
          o["muted"] == [False, False] and len(o["mutedLog"]) == 2 and "muted" in o["mutedLog"][0] and "11 words" in o["mutedLog"][0] and "part of a reply" in o["mutedLog"][1], str(o["mutedLog"]))
    check("at volume 0 too", o["silent"] is False and len(o["silentLog"]) == 1 and "volume 0" in o["silentLog"][0] and "interrupts" in o["silentLog"][0], str(o["silentLog"]))
    check("a stop that dropped something and a piece the natural voice was late for are in his log and in the voice's record",
          len(o["daemonLog"]) == 2 and "2 not made" in o["daemonLog"][0] and "3.4 s" in o["daemonLog"][0] and "another line took its place" in o["daemonLog"][0]
          and "15 words" in o["daemonLog"][1] and o["recorded"] == ["dropped", "late"], str([o["daemonLog"], o["recorded"]]))
    check("never the words", not o["leak"], "")

    r = subprocess.run(["node", "-e", REPLIES, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the replies run with a session of the test's own", False, (r.stderr or r.stdout)[-400:])
        return
    check("what he says he is doing is said", len(o["said"]) == 1, str(o["said"]))
    hit = [l for l in o["quietLog"] if "not said" in l]
    check("in quiet mode it is not, and one line says so: its length, never its words",
          o["quietSaid"] == 0 and len(hit) == 1 and "quiet mode" in hit[0] and "9 words" in hit[0] and "harbour" not in hit[0], str(o["quietLog"]))
