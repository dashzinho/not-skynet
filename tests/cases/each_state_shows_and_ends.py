"""27 Dec 2026: "there is still room for improvement in terms of state transitions, modes, visual and audio cues". Two hours of
the log, followed change by change: told to go idle he said so, and then listened for an answer for twelve seconds; "go idol"
was understood and answered with how to say it; "can you awake?" went to his mind for three seconds; a request was told only
that his voice was loading, though the lighter one was speaking. And the screen showed neither that his listening was about to
end, nor that he was about to fall idle, nor the mode chosen for him, nor which way things went: a request in, an answer back."""
import json, os, re, subprocess, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()

IDLE = r"""const path = require('path'), { mock } = require('node:test'), root = process.argv[1];
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 11, 27, 10, 0).getTime() });
function world(idleAfter) {
  const hs = {}; let speaking = false;
  const J = { settings: { idleAfter }, s: {}, P: { data: () => 'no-such-file' }, log() {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { (hs[e] || []).forEach((f) => f(a)); }, tellEar() {}, ttsWrite() {}, isSpeaking: () => speaking };
  require(path.join(root, 'app/core/engine/run/idle.js'))(J); return { J, I: J.idleMode, speak: (v) => { speaking = v; } };
}
const s = (n) => { for (let i = 0; i < n; i++) mock.timers.tick(1000); }, out = {};
let w = world(5); s(200); out.early = w.I.tired(); s(70); out.coming = w.I.tired(); s(25); out.near = w.I.tired(); w.J.emit('request'); out.used = w.I.tired(); s(330); out.idle = [w.I.on(), w.I.tired()];
w = world(0); s(4000); out.never = w.I.tired();
w = world(15); w.speak(true); w.I.sleep(); out.told = [w.I.on(), w.I.off()]; s(2); w.speak(false); s(1); out.slept = [w.I.on(), w.I.off()];
w = world(15); w.speak(true); w.I.sleep(); s(1); w.J.emit('addressed'); w.speak(false); s(5); out.stays = [w.I.on(), w.I.off()];
console.log(JSON.stringify(out)); process.exit(0);"""

SAID = r"""const { localIntent } = require('./app/core/mind/intents.js'), out = {};
for (const t of ['Go Idol.', 'Can you go idle?', 'Can you awake?', 'Are you ready yet?', 'Can you do stuff already?', 'Wake up', 'Who is your favourite pop idol?', 'Wake me up at seven', 'Can you do stuff with this file?']) out[t] = localIntent(t);
console.log(JSON.stringify(out)); process.exit(0);"""


CUES = r"""const { mock } = require('node:test'), root = process.argv[1]; mock.timers.enable({ apis: ['setInterval', 'Date'], now: 1e12 });
function world(o = {}) {
  const hs = {}, said = [], w = { said, voice: 'loading', ear: { ready: false }, up: false };
  w.J = { startedAfter: o.after || 'boot', L: { isQuiet: () => !!o.quiet }, isMuted: () => !!o.muted, isSpeaking: () => false, s: {}, log() {}, say: (t) => said.push(t), sessionReady: () => w.up, ear: w.ear, running: { get: () => ({ voice: { state: w.voice } }) },
    idleMode: { off: () => !!o.idle }, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { (hs[e] || []).forEach((f) => f(a)); } };
  require(root + '/app/features/presence/cues.js')(w.J); return w;
}
const s = (n) => { for (let i = 0; i < n * 2; i++) mock.timers.tick(500); }, out = {};
let w = world({ after: 'update' }); s(5); out.notYet = w.said.length; w.up = true; w.ear.ready = true; s(5); out.voiceLoads = w.said.length; w.voice = 'ready'; s(20); out.back = w.said;
w = world({ after: 'update' }); w.up = w.ear.ready = true; s(60); out.late = w.said;
w = world(); w.up = w.ear.ready = true; w.voice = 'ready'; s(60); out.boot = w.said;
w = world({ after: 'restart', muted: true }); w.up = w.ear.ready = true; w.voice = 'ready'; s(60); out.muted = w.said;
const play = (o, ...list) => { const w = world(o); for (const p of list) w.J.emit('pc:resources', { playing: p, mode: o.mode || 'auto' }); return w.said; };
out.game = play({}, null, 'a.exe', 'a.exe', null); out.games = play({}, null, 'a.exe', null, 'a.exe', 'b.exe', 'a.exe'); out.open = play({}, 'a.exe', 'a.exe'); out.idle = play({ idle: true }, null, 'a.exe'); out.max = play({ mode: 'max' }, null, 'a.exe'); out.quiet = play({ quiet: true }, null, 'a.exe');
w = world(); w.J.emit('ear:unheard'); out.again = w.said;
console.log(JSON.stringify(out)); process.exit(0);"""


def node(js):
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except (ValueError, IndexError):
        return None, (r.stderr or r.stdout)[-400:]


def run(check):
    o, err = node(IDLE)
    check("the idle mode runs with a clock of the test's own", bool(o), err)
    if o:
        check("falling idle shows in the last minute before it, more and more", o["early"] == 0 and 0 < o["coming"] < o["near"] <= 1, str(o))
        check("...a word to him ends it, idle it is over, and never idle there is none", o["used"] == 0 and o["idle"] == [True, 0] and o["never"] == 0, str(o))
        check("told to go idle he is on his way from that moment (nothing is listened for after his line)", o["told"] == [False, True] and o["slept"] == [True, True], str(o))
        check("...and called before he is, he stays", o["stays"] == [False, False], str(o))
    check("after his last line before idle the microphone is not opened for an answer", "J.s.earState === 'standby' && !(J.idleMode && J.idleMode.off())" in src("app", "features", "voice", "speech.js"), "")
    o, err = node(SAID)
    check("the words are tried", bool(o), err)
    if o:
        idle, here = {"pcmode": "idle"}, {"presence": "here"}
        check("\"go idol\" is go idle", o["Go Idol."] == idle and o["Can you go idle?"] == idle, str(o))
        check("asked in any of these ways whether he is up, he says so at once", all(o[k] == here for k in ("Can you awake?", "Are you ready yet?", "Can you do stuff already?", "Wake up")), str(o))
        check("...and what only sounds like it goes to his mind", all(o[k] not in (idle, here) for k in ("Who is your favourite pop idol?", "Wake me up at seven", "Can you do stuff with this file?")), str(o))

    o, err = node(CUES)
    check("what he says about himself is tried", bool(o), err)
    if o:
        check("a restart over, he says he is back once he hears, can answer and has his voice, once", (o["notYet"], o["voiceLoads"], o["back"]) == (0, 0, ["I'm back. I'm fully awake."]), str(o))
        check("...in the lighter voice when his own takes too long, and not after Windows starts or while muted", o["late"] == ["I'm back."] and o["boot"] == o["muted"] == [], str(o))
        check("a game opens: once, that he stays light", len(o["game"]) == 1 and "light" in o["game"][0], str(o))
        check("...and not again when the same game is opened again; for another one it is", len(o["games"]) == 2, str(o["games"]))
        check("...not for one already open, nor idle, at full power or in quiet mode", o["open"] == o["idle"] == o["max"] == o["quiet"] == [], str(o))
        check("called and not understood, he asks, and a question is listened to", len(o["again"]) == 1 and o["again"][0].endswith("?"), str(o))
    li = src("app", "features", "ears", "listener.py")
    check("words after his name that came to nothing are told to the app, where he was plainly called by them; a beep is left only for the rest",
          li.count('{"unheard": True} if') == 2 and 'unheard = trigger == "wake" and called_by_them(woke_by)' in li and 'if trigger == "wake" and not unheard:' in li, "")

    import numpy as np
    import listener as L

    class Clock:
        t = 1000.0
        def monotonic(self): return self.t
        def __getattr__(self, name): return getattr(time, name)

    class Vad:
        def predict(self, chunk, frame_size=640): return 1.0 if chunk[0] >= 2000 else 0.0
    clock, n, left = Clock(), [0], []

    def chunk():
        n[0] += 1; clock.t += 0.0801
        return np.full(L.BLOCK, 3000 if 60 <= n[0] < 75 else 0, np.int16)
    keep = L.get_chunk, L.time, L.emit, L.whisper
    L.get_chunk, L.time, L.whisper, L.emit = chunk, clock, None, lambda e, **d: left.append(d["left"]) if e == "level" else None
    try:
        L.record(Vad(), 8.0)
    finally:
        L.get_chunk, L.time, L.emit, L.whisper = keep
    check("while he waits for their words he says how much of that time is left, and once they talk it is all theirs", left[0] == 1 and left[55] < 0.5 and left[56:58] == sorted(left[56:58], reverse=True) and left[70] == 1, str(left[:80]))

    a, l = src("app", "features", "screen", "os", "web", "assistant.js"), src("app", "features", "screen", "os", "web", "light.js")
    check("a request heard, an answer begun and a listening that brought nothing each move the brain in a way of their own",
          "d.fx.k === 'heard' ? light.heard : d.fx.k === 'miss' ? light.miss : light.pulse" in a and "name === 'speaking' && wasNow === 'thinking') light.answer()" in a and all(f"export function {f}(" in l for f in ("heard", "answer", "miss", "mind")), "")
    d = src("app", "features", "screen", "desktop.js")
    check("the screen is told how near he is to idle, the mode, and the time left", all(re.search(p, d) for p in (r"tired: J\.idleMode", r"mode: J\.settings", r"left: J\.s\.earState")), "")
