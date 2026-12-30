"""He must not answer a call, or a talk between two people in the room. A call was never seen (Windows' list of
who uses the microphone stood still), and after every line of his own the next words of anyone were a request.
And three waits of the ears: early transcripts out of date were all written in full before the one that counted, a line
ready at once was held as if they still talked, and "stop" without his name was not listened for after a recording had
thrown away the word to do so."""
import json, os, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# the real ear.js and speech.js on one bus; the listener and the voice are stand-ins that note what they are told
JS = r"""
const path = require('path'), fs = require('fs'), { EventEmitter } = require('events');
const root = process.argv[1], tmp = process.argv[2], sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let last = null;
require('child_process').spawn = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.lines = []; p.stdin = { writable: true, write: (l) => p.lines.push(l.trim()) }; last = p; return p; };
let n = 0;
function world(o = {}) {
  const dir = path.join(tmp, String(++n)), bus = new EventEmitter(); fs.mkdirSync(dir);
  const c = { sent: [] }, now = Date.now();
  const J = { L: { pace: () => 1, stockPhrases: () => [], recentActivity: () => (o.mic ? [{ t: now / 1000 - (o.old || 0), mic: o.mic }] : [{ t: now / 1000 }]) }, log() {}, save() {},
    settings: { follow: true, wake: true, talk: o.talk || 'name', openMinutes: 5, volume: 1 }, EAR_KEYS: {}, TUNING: {},
    P: { data: (...p) => path.join(dir, ...p), STATE: dir, CONFIG: dir, PY: 'python', VOICE: dir, EARS: dir, profile: () => ({}), assistant: () => 'Nova' },
    on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), onMessage() {}, onConnect() {}, route() {}, fx() {}, send() {}, hasMain: () => false,
    healer: { note() {}, incident() {}, resting: () => 0 }, s: { earState: 'standby', lastOut: 0, thinking: false, lastSubmit: o.ago === undefined ? 0 : now - o.ago },
    clients: new Set(), bootAt: now - 60e3, pendingAsk: () => (o.waits ? { text: 'x' } : null), submit: (t) => { c.sent.push(t); if (c.onSubmit) c.onSubmit(t); } };
  require(path.join(root, 'app/features/voice/speech.js'))(J);
  require(path.join(root, 'app/features/ears/ear.js'))(J);
  J.startTts(); c.voice = last; J.startEar(); c.ear = last;
  c.voice.stdout.emit('data', '{"e":"ready"}\n');
  c.J = J; c.hear = (m) => c.ear.stdout.emit('data', JSON.stringify(m) + '\n');
  c.said = () => c.voice.lines.map((l) => JSON.parse(l)).filter((l) => l.op === 'say').map((l) => [l.text, l.interrupt]);
  c.speak = (on) => c.voice.stdout.emit('data', JSON.stringify({ e: 'speaking', on }) + '\n');
  if (o.before) o.before(c);
  return c;
}
const spoken = (o, text, opts) => { const c = world(o); c.J.say(text, opts); c.speak(true); setTimeout(() => c.speak(false), 300); return c; };
(async () => {
  const LINE = 'The shed list is done.', long = { ago: 600e3 };
  const theirs = (quiet) => (c) => { const at = c.J.s.lastSubmit; c.J.s.lastSubmit = Date.now(); c.J.emit('request', { quiet }); c.J.s.lastSubmit = at; };
  const w = {
    recent: spoken({ ago: 30e3 }, LINE), unasked: spoken(long, LINE), unasked_open: spoken({ ...long, talk: 'open' }, LINE), unasked_question: spoken(long, 'Shall we go through the shed list?'),
    long_work: spoken({ ...long, before: theirs(false) }, LINE, { part: true }), app_line_since: spoken({ ...long, before: theirs(false) }, LINE), routine: spoken({ ...long, before: theirs(true) }, LINE, { part: true }),
    local: spoken({ ...long, before: (c) => c.J.emit('heard:passed', 'volume down') }, LINE, { interrupt: true }),
    call: spoken({ ago: 30e3, mic: 'Phone' }, LINE), call_question: spoken({ ago: 30e3, mic: 'Phone' }, 'Shall I go on?'), call_open: spoken({ ...long, talk: 'open', mic: 'Phone' }, LINE),
    call_yes: spoken({ ago: 30e3, mic: 'Phone', waits: true }, 'I am about to empty the list.'), call_old: spoken({ ago: 30e3, mic: 'Phone', old: 7 * 3600 }, LINE),
  };
  await sleep(2100);
  const out = { opens: Object.fromEntries(Object.entries(w).map(([k, c]) => [k, c.ear.lines.filter((l) => /^(?:listen|open)\b/.test(l))])) };

  // a line held while they talked, then their request, answered at once
  const c = world({ ago: 30e3 });
  c.hear({ e: 'ready' }); c.hear({ e: 'state', s: 'listening' });
  c.J.say('An old line.', { interrupt: true });
  c.hear({ e: 'state', s: 'transcribing' });
  c.onSubmit = () => { c.J.say('Checking that.', { interrupt: false }); out.atOnce = [c.said(), c.J.heldSpeech()]; };
  c.hear({ e: 'text', text: 'What is on the shed list?', trigger: 'wake', waited: 1, written: 0 });
  c.hear({ e: 'state', s: 'standby' });
  await sleep(600);
  out.after = c.said();
  // ...and a request that goes to the mind takes the old line with it
  const d = world({ ago: 30e3 }), req = { text: 'What is on the shed list?', prefix: [] };
  d.hear({ e: 'state', s: 'listening' }); d.J.say('An old line.');
  d.onSubmit = () => { d.J.emit('request:compose', req); d.J.say('Checking that.', { interrupt: false }); };
  d.hear({ e: 'state', s: 'transcribing' }); d.hear({ e: 'text', text: req.text, trigger: 'wake', waited: 1, written: 0 }); d.hear({ e: 'state', s: 'standby' });
  await sleep(600);
  out.mind = [d.said(), req.prefix.join(' ').includes('An old line.')];

  // what to listen for is told again after a recording
  const watch = () => c.ear.lines.filter((l) => l.startsWith('stopwatch'));
  c.J.s.thinking = true; await sleep(700);
  const before = watch().length; await sleep(700); const still = watch().length;
  c.hear({ e: 'state', s: 'listening' }); c.hear({ e: 'state', s: 'standby' }); await sleep(700);
  out.watch = [still - before, watch().slice(still)];
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def calls(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "ears"))
    import micuser as M
    names = {1: "python.exe", 2: "steam.exe", 3: "AMDNoiseSuppression.exe", 4: "msedgewebview2.exe", 5: "Phone.EXE", 0: "System Idle Process", 6: "nvcontainer.exe", 7: "obs64.exe"}

    class Process:
        def __init__(self, pid):
            if pid not in names:
                raise M.psutil.NoSuchProcess(pid)
            self.pid = pid

        def name(self):
            return names[self.pid]
    keep, given, threads = (M._sessions, M.psutil.Process), [], []

    def user(*sessions):
        M._sessions = lambda: list(sessions)
        return M.mic_user()
    try:
        M.psutil.Process = Process
        check("on a call: the app that is recording now, whatever Windows calls it", [user((1, 1), (0, 2), (1, 5)), user((1, 4))] == ["Phone", "msedgewebview2"], "")
        check("no call: he himself, a launcher at rest, a noise filter, one that is gone, nobody", [user((1, 1)), user((0, 2), (0, 5)), user((1, 3)), user((1, 99)), user((1, 0)), user((1, 6)), user((1, 7)), user()] == [""] * 8, "")

        def broken():
            raise OSError("no sound service")
        M._sessions = broken
        check("when it cannot be known, it is no call", M.mic_user() == "", "")
        M._sessions, M.psutil.Process = keep
        given.append(M.mic_user())
        t = threading.Thread(target=lambda: threads.append(M.mic_user())); t.start(); t.join(10)
        check("asked for real, on this thread and on another, it answers with a name or none", all(isinstance(x, str) for x in given + threads) and len(threads) == 1, str((given, threads)))
    finally:
        M._sessions, M.psutil.Process = keep


def early(check):
    """A slow recogniser and a request with pauses: 0.1 s for a block, 1.2 s for a transcript."""
    import numpy as np
    import listener as L

    class Vad:
        def predict(self, c, frame_size=640): return 1.0 if c[0] else 0.0
    keep, last = (L.get_chunk, L.emit, L.transcribe, L.whisper, L.CFG["silence"], L.EARLY_WAIT), dict(L.LAST)
    lead = "s" * 8
    script, done, order = [], [], []

    def chunk():
        time.sleep(0.02)
        return np.full(L.BLOCK, 3000 if script.pop(0) == "s" else 0, np.int16)

    def slow(samples, lang=None, fast=False):
        n = int((samples != 0).sum()) // L.BLOCK
        order.append(("begins", n)); time.sleep(slow.takes); done.append(n); order.append(("ends", n))
        return "and so on, with the list of the"          # (reads as unfinished: the longest wait)
    L.get_chunk, L.transcribe, L.whisper, L.CFG["silence"] = chunk, slow, object(), 0.8
    L.emit = lambda e, **d: order.append((e, d.get("s"))) if e == "state" else None
    try:
        slow.takes = 1.2
        script[:] = lead + ("q" * 7 + "s" * 5) * 4 + "q" * 60
        text = L.record(Vad(), 8.0)[1]
        check("early transcripts that are out of date are never begun, and the last one is used, once", text is not None and done == [8, 28], str(done))
        check("...and the app is told he is transcribing before that wait (it restarts a listener that is silent while it listens)",
              ("state", "transcribing") in order and order.index(("state", "transcribing")) < order.index(("ends", 28)), str(order))
        done.clear(); order.clear()
        L.EARLY_WAIT, slow.takes = 0.3, 1.5
        script[:] = lead + "q" * 60
        t0 = time.monotonic()
        r = L.record(Vad(), 8.0)
        check("a card that hangs: the wait ends, with no text, and what was said is kept for another try", r is not None and r[1] is None and len(r[0]) > 0 and time.monotonic() - t0 < 1.4, str(time.monotonic() - t0))
        script[:] = lead + "q" * 60
        r = L.record(Vad(), 8.0)                          # (the first one still holds the turn)
        time.sleep(1.4)
        check("...and those behind it give up as well", r[1] is None and len(done) == 1, str(done))
    finally:
        L.get_chunk, L.emit, L.transcribe, L.whisper, L.CFG["silence"], L.EARLY_WAIT = keep
        L.LAST.clear(); L.LAST.update(last)


def run(check):
    calls(check)
    early(check)
    with tempfile.TemporaryDirectory() as td:
        r = subprocess.run(["node", "-e", JS, ROOT, td], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        o = {"error": (r.stdout + r.stderr)[-500:]}
    check("the ears and the voice run", "error" not in o, str(o.get("error")))
    if "error" in o:
        return
    w = o["opens"]
    check("after an answer he listens on: to a request just now, to one that took ten minutes, to a command the app did itself", [w[k] for k in ("recent", "long_work", "local")] == [["listen"]] * 3, str(w))
    check("after a line nobody asked for he does not: his own, one since their request, a routine's", [w[k] for k in ("unasked", "app_line_since", "routine")] == [[]] * 3, str(w))
    check("...in Open conversation only for words meant for him", w["unasked_open"] == ["open 300 live"], str(w))
    check("...and a question of his is one, asked for or not", w["unasked_question"] == ["listen 20"], str(w))
    check("on a call he listens to nobody, not after a question either", [w[k] for k in ("call", "call_question", "call_open")] == [[]] * 3, str(w))
    check("...but for a yes something waits for", w["call_yes"] == ["listen 20"], str(w))
    check("a call noted hours ago is none", w["call_old"] == ["listen"], str(w))
    check("a line that is ready as their words arrive is said at once; one held before stays held", o["atOnce"] == [[["Checking that.", False]], 1], str(o["atOnce"]))
    check("...comes after it, and does not cut it off", o["after"] == [["Checking that.", False], ["An old line.", False]], str(o["after"]))
    check("...or goes to the mind with the request, and is not said", o["mind"] == [[["Checking that.", False]], True], str(o["mind"]))
    check("whether to listen for \"stop\" is told once, and again after a recording, which throws away what it is told", o["watch"] == [0, ["stopwatch 1"]], str(o["watch"]))
