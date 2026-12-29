"""15 Dec 2026, a week of logs (18 starts): after a start the first thing he said came 30.9 s and 16.2 s after it was
written. The line waited up to thirty seconds for the natural voice to load (voice/tts_daemon.py, Chatterbox.make),
although its twin was there and could have said it at once. Now a line waits for the natural voice only when that is
nearly ready (three seconds); loading for longer, or for nobody knows how long, the twin says it now, and the reply
that began in the twin ends in it (14 Dec). And in the first seconds a line was thrown away without a word in the log
when the voice daemon was not up yet (voice/speech.js): it is written down now, by its kind and length, never its
words. The same file swallowed every error of whatever handled a message of the voice daemon, as if it were a line
that was not JSON: those are logged now (the message only, a few a minute)."""
import ast, json, os, queue, subprocess, tempfile, threading, time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Proc:
    """A worker that is running and never says it is ready."""
    pid = 0

    def poll(self):
        return None


def engine(tmp):
    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    keep = [n for n in ast.parse(src).body if isinstance(n, ast.ClassDef) and n.name == "Chatterbox"]

    class FakeP:
        STATE = tmp

        @staticmethod
        def data(*parts):
            return os.path.join(tmp, *parts)
    ns = {"os": os, "json": json, "time": time, "queue": queue, "threading": threading, "subprocess": subprocess, "np": np,
          "P": FakeP, "out": lambda o: None, "RATE": 24000, "CB_RMS": 0.075, "CB_LANGS": {"en"}, "CB_SLOW": 0.95,
          "MTL_WAIT": 10, "IDLE_KEEP_GB": 4.0, "IDLE_VOICE_GB": 2.5, "MTL_ROOM": 4.0, "RELOAD_WAIT": 3, "speaking": False,
          "pending": 0, "CB_REST": (600, 1800, 7200, 21600), "kill_tree": lambda p: None}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "tts_daemon", "exec"), ns)

    def loading(secs_left, known=True, booting=True, total=25.0):
        cb = ns["Chatterbox"]()
        cb.start = lambda *a, **k: None
        cb.proc, cb.booting = Proc(), booting
        cb.load_secs, cb.load_started = total, time.monotonic() - (total - secs_left)
        cb.load_known = known
        return cb
    return loading, src


JS = r"""
const path = require('path'), fs = require('fs'), { EventEmitter } = require('events');
const root = process.argv[1], tmp = process.argv[2];
const cp = require('child_process');
let proc = null; const written = [];
cp.spawn = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.stdin = { write: (l) => { written.push(l); return true; } }; proc = p; return p; };
const logs = [], bus = new EventEmitter(); let boom = false;
const J = { L: { pace: () => 1, stockPhrases: () => [] }, settings: {}, log: (m) => logs.push(String(m)),
  P: { data: (...p) => path.join(tmp, ...p), STATE: tmp, CONFIG: tmp, PY: 'python', VOICE: tmp, profile: () => ({}) },
  on: (e, f) => bus.on(e, f), emit: (e, ...a) => { if (boom && e === 'speech:piece') throw new Error('boom in a handler'); return bus.emit(e, ...a); },
  onMessage: () => {}, route: () => {}, healer: { note: () => {}, incident: () => {}, resting: () => 0 },
  s: { earState: 'standby', lastOut: 0 }, clients: new Set(), bootAt: Date.now(), tellEar: () => {}, hasMain: () => false, send: () => {} };
require(path.join(root, 'app', 'features', 'voice', 'speech.js'))(J);
J.startTts();
const out = {};
// the voice daemon is not up yet, in the first seconds after a start
out.early = J.say('The secret word is pineapple, twice.');
out.earlyLog = logs.filter((l) => /not said/i.test(l));
out.leak = logs.some((l) => /pineapple/i.test(l));
// muted: nothing said, and one line in the log that says so (26 Dec 2026: it left none), never the words
fs.writeFileSync(path.join(tmp, 'muted'), '');
const n0 = logs.length;
out.muted = J.say('Muted words stay unlogged.');
out.mutedLogged = logs.slice(n0);
fs.unlinkSync(path.join(tmp, 'muted'));
// a line that is not JSON: ignored, as before
const n1 = logs.length;
proc.stdout.emit('data', 'Traceback of something\n{"e":"ready"}\n');
out.badJson = logs.length - n1;
out.ready = J.tts.ready;
// whoever handles a message fails: said in the log (the message only), not thirty times, and the next message is handled
boom = true;
for (let i = 0; i < 30; i++) proc.stdout.emit('data', JSON.stringify({ e: 'piece', text: 'private words of the reply' }) + '\n');
boom = false;
out.handler = logs.filter((l) => /boom in a handler/.test(l)).length;
out.handlerLeak = logs.some((l) => /private words/.test(l));
proc.stdout.emit('data', '{"e":"speaking","on":true}\n');
out.after = J.tts.speaking;
// ready now: a line is handed to the daemon as ever
out.said = J.say('Good morning.');
out.sent = written.some((l) => /"op":"say"/.test(l) && /Good morning/.test(l));
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    tmp = tempfile.mkdtemp(prefix="assistant-firstline-")
    loading, src = engine(tmp)

    cb = loading(20)
    t = time.monotonic(); r = cb.make("Good morning."); took = time.monotonic() - t
    check("just started, the natural voice 20 s from ready: the line is not kept waiting (its twin says it at once)",
          r is None and took < 0.5, f"{r} after {took:.2f} s")
    cb = loading(20, known=False)
    t = time.monotonic(); r = cb.make("Good morning."); took = time.monotonic() - t
    check("...nor when nobody knows how long it will still take (the first load since the daemon started)",
          r is None and took < 0.5, f"{r} after {took:.2f} s")
    cb = loading(20, booting=False)
    t = time.monotonic(); r = cb.make("Good morning."); took = time.monotonic() - t
    check("...nor when it loads back after a mode or a busy spell, as before", r is None and took < 0.5, f"{r} after {took:.2f} s")
    cb = loading(1.0)
    t = time.monotonic(); r = cb.make("Good morning."); took = time.monotonic() - t
    check("nearly ready (a second away): the line waits for the natural voice, and never more than three seconds",
          r is None and 2.0 < took < 4.5, f"{r} after {took:.2f} s")
    check("a reply that began in the twin still ends in it (14 Dec)", 's = synth(text, voice, speed, engine, hint, twin=reply["twin"])' in src
          and "CB.alive() and not twin" in src, "")

    r = subprocess.run(["node", "-e", JS, ROOT, tmp], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the voice's side of the app runs with a daemon of the test's own", False, (r.stderr or r.stdout)[-400:])
        return
    check("a line thrown away because the voice daemon is not up yet is written in the log",
          o["early"] is False and len(o["earlyLog"]) == 1, str(o["earlyLog"]))
    check("...by its kind and length, never its words", not o["leak"] and bool(o["earlyLog"]) and "word" in o["earlyLog"][0], str(o["earlyLog"]))
    check("muted: nothing said, and the log says so by its kind and length, never its words",
          o["muted"] is False and len(o["mutedLogged"]) == 1 and "muted" in o["mutedLogged"][0] and "4 words" in o["mutedLogged"][0] and "unlogged" not in o["mutedLogged"][0], str(o["mutedLogged"]))
    check("a line of the voice daemon that is not JSON is ignored, as before", o["badJson"] == 0 and o["ready"] is True, str(o))
    check("an error in whatever handles a message of the voice daemon is logged, not swallowed; a few, not one per message",
          1 <= o["handler"] <= 3, str(o["handler"]))
    check("...the error's own words only, never what was being said", not o["handlerLeak"], "")
    check("...and the messages after it are handled", o["after"] is True and o["said"] is True and o["sent"], str(o))
