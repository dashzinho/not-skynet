"""22 Dec 2026: "one of the biggest limits is me having to say his name often". Of 220 requests that needed the name in
three weeks, 153 came within five minutes of the one before. Open conversation (app/features/ears/openconv.py) is a way of being
spoken to that people choose in Settings: for some minutes after an exchange he answers without his name, also while he
works, but only the enrolled voice, only words that sound meant for him, and never a yes. "By name" stays the default."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()

# the listener's own loop, with a microphone, a wake word, a recogniser and a voice made up here
LOOP = r'''
import sys, json, time, threading
sys.path[:0] = [r"%s/app/features/ears", r"%s/app/core/engine/settings"]
import numpy as np
import listener as L, speaker, wakename
wakename.current = lambda: "Nova"
wakename.heard_here = lambda: ()
out = []
L.emit = lambda e, **d: out.append((e, d))
class Wake:
    kind = "test"
    def score(self, c): return 0.0
    def reset(self): pass
L.wakeengine.make = lambda **k: Wake()
class Vad:
    def predict(self, c, frame_size=640): return 1.0 if abs(int(c[0])) > 100 else 0.0
    def reset_states(self): pass
L.VAD = Vad
say = {"text": "", "score": 0.9}
L.transcribe = lambda s, **k: say["text"]
speaker.enrolled = lambda: say["score"] is not None
speaker.score = lambda s: say["score"] or 0
speaker.score_enrolled = lambda s: say["score"] or 0
L.voiced_only = lambda s, floor=300.0: s[np.abs(s) > 100]
L.long_and_not_him = lambda s: False
L.mic_user = lambda: "a call" if say.get("call") else ""
L.pcaudio.from_speakers = lambda n: (say.get("pc", False), 0.9 if say.get("pc") else 0.0, 0.1)
L.save_clip = lambda *a, **k: out.append(("clip", {}))
L.turnend.prob = lambda s: None
for n in ("open_mic", "load_whisper", "game_watch", "device_watch", "sleep_watch", "warm_whisper", "start_echo", "chime", "set_idle", "read_commands", "drain"):
    if hasattr(L, n): setattr(L, n, (lambda *a, **k: True))
L.whisper = object()
L.CFG["silence"] = 0.8
class End(Exception): pass
script, results = [], {}
def step(name, text, score=0.9, before=(), pc=False, blocks=14, call=False):
    script.append((name, text, score, before, pc, blocks, call))
step("closed", "What time is the match?")
step("request", "What time is the match?", before=["open 300 live"])
step("chat", "I think the soup needs salt")
step("yes", "Yes, go ahead")
step("asked: answer", "The possession one mostly", score=0.35, before=["answer 60"])
step("asked: once", "Yeah it is the one")
step("asked: yes", "Yes, go ahead", before=["answer 60"])
step("asked: short", "The second", before=["answer 60"], blocks=5)
step("asked: someone else", "Yeah it is the one", score=0.25, before=["answer 60"])
step("asked: he spoke since", "Yeah it is the one", before=["answer 60", "speaking 1", "speaking 0"])
step("a short sentence of theirs", "What time is the match?", score=0.47)
step("named yes", "Nova, yes, go ahead")
step("someone else", "What time is the match?", score=0.3)
step("the PC", "What time is the match?", score=0.49, pc=True)
step("over the PC", "What time is the match?", score=0.5, pc=True)
step("over the PC: answer", "The possession one mostly", before=["answer 60"], pc=True)
step("no voiceprint", "What time is the match?", score=None, before=["answer 0"])
step("trial", "What time is the match?", before=["open 300 trial"])
step("soon: counted", "I think the soup needs salt", before=["open 300 live trial"])
step("soon: yes", "Yes, go ahead", before=["open 300 live soon"])
step("soon: taken", "I think the soup needs salt", before=["open 300 live soon"])
step("soon: to someone", "Babe, the soup needs salt", before=["open 300 live soon"])
step("soon: a call", "I think the soup needs salt", before=["open 300 live soon"], call=True)
step("a call", "What time is the match?", before=["open 300 live"], call=True)
step("soon: over the PC", "I think the soup needs salt", before=["open 300 live soon"], pc=True)
step("soon: a scrap", "The soup needs salt", before=["open 300 live soon"], blocks=11)
step("soon: later", "I think the soup needs salt", before=["open 300 live soon", "LATER"])
step("shut", "What time is the match?", before=["open 0"])
def mic():
    for name, text, score, before, pc, blocks, call in script:
        for c in before:
            if c == "LATER": L.openconv.SOON = -1
            else: L.commands.put(c)
        say.update(text=text, score=score, pc=pc, call=call)
        out.clear()
        for i in range(8 + blocks + 36):
            time.sleep(0.004)
            yield np.full(1280, 1000 if 8 <= i < 8 + blocks else 0, np.int16)
        results[name] = {"text": [d.get("trigger") for e, d in out if e == "text"], "bare": [bool(d.get("bareyes")) for e, d in out if e == "text"], "open": [[d["meant"], d["why"], d["live"]] for e, d in out if e == "open"], "figures": [d for e, d in out if e == "open"],
                         "said": text in json.dumps([x for x in out if x[0] != "text"]), "clip": any(e == "clip" for e, d in out)}
    raise End
m = mic()
L.get_chunk = lambda: next(m)
try: L.main()
except (End, StopIteration, RuntimeError): pass
print("RESULT" + json.dumps(results))
'''


def run(check):
    sys.path[:0] = [os.path.join(ROOT, "app", "features", "ears"), os.path.join(ROOT, "app", "core", "engine", "settings")]
    import openconv as O
    for t in ["Can you open Chrome?", "What time is the match?", "Open Spotify.", "Okay, so show me the plan.", "In the meantime, can you open the calendar?",
              "Once you're done with the update, launch the game.", "I told you to go through the mail.", "So I am playing, how do I check if it works?"]:
        check(f"sounds meant for him: {t!r}", O.meant(t) == (True, "meant"), str(O.meant(t)))
    for t in ["I'm so tired today, honestly.", "We are the champions, my friend.", "And I will always love you.", "No way, that was offside.", "Oh my god.",
              "Babe, can you bring me the charger?", "Mum, what time is dinner?", "I think the soup needs more salt.", "Peux-tu fermer la porte ?", "Thanks for watching.", "", "Play"]:
        check(f"does not: {t!r}", not O.meant(t)[0], str(O.meant(t)))
    for t in ["Yes.", "Yes, send it.", "Go ahead.", "Okay, do it.", "Sure.", "You can delete it."]:
        check(f"a yes is never taken without his name: {t!r}", not O.meant(t)[0], str(O.meant(t)))
    check("another language counts only when the conversation is in it", O.meant("Peux-tu ouvrir le calendrier ?", "fr")[0] and not O.meant("Peux-tu ouvrir le calendrier ?", "en")[0])
    check("English counts in any of them", all(O.meant(t, l)[0] for l in ("fr", "pt", "es", "de") for t in ("Open Spotify.", "What time is the match?")))

    code = LOOP.replace("%s", ROOT.replace("\\", "/"))
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "loop.py")
        open(f, "w", encoding="utf-8").write(code)
        p = subprocess.run([sys.executable, f], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT")), None)
    o = json.loads(line[6:]) if line else {}
    check("the listener's loop runs with it", len(o) == 28, (p.stderr or p.stdout)[-600:])
    if len(o) != 28:
        return
    check("a closed conversation hears nothing without the name", o["closed"]["text"] == [] and o["closed"]["open"] == [], str(o["closed"]))
    check("an open one takes a request, once", o["request"]["text"] == ["open"] and o["request"]["open"] == [[True, "meant", True]], str(o["request"]))
    check("not talk that is not for him", o["chat"]["text"] == [] and o["chat"]["open"] == [[False, "words", True]], str(o["chat"]))
    check("not a yes", o["yes"]["text"] == [] and o["yes"]["open"] == [[False, "yes", True]], str(o["yes"]))
    check("but a yes that comes with his name", o["named yes"]["text"] == ["open"], str(o["named yes"]))
    check("the answer to his question is taken, whatever its form, at the bar of short answers", o["asked: answer"]["text"] == ["open"] and o["asked: answer"]["open"] == [[True, "answer", True]] and o["asked: answer"]["bare"] == [False], str(o["asked: answer"]))
    check("one answer to one question", o["asked: once"]["text"] == [], str(o["asked: once"]))
    check("a yes to his question is taken and marked as no permission", o["asked: yes"]["text"] == ["open"] and o["asked: yes"]["bare"] == [True], str(o["asked: yes"]))
    check("a very short answer too", o["asked: short"]["text"] == ["open"], str(o["asked: short"]))
    check("not another voice's", o["asked: someone else"]["text"] == [] and o["asked: someone else"]["open"] == [[False, "voice", True]], str(o["asked: someone else"]))
    check("nor once he has said something else since", o["asked: he spoke since"]["text"] == [], str(o["asked: he spoke since"]))
    check("a request at the usual bar is theirs", o["a short sentence of theirs"]["text"] == ["open"], str(o["a short sentence of theirs"]))
    check("not another voice", o["someone else"]["text"] == [] and o["someone else"]["open"] == [[False, "voice", True]], str(o["someone else"]))
    check("not the PC's own sound", o["the PC"]["text"] == [] and o["the PC"]["open"] == [[False, "speakers", True]], str(o["the PC"]))
    check("but their own voice over it is heard, though it rises and falls with it", o["over the PC"]["text"] == ["open"], str(o["over the PC"]))
    check("only for words meant for him, also as an answer", o["over the PC: answer"]["text"] == [] and o["over the PC: answer"]["open"] == [[False, "words", True]], str(o["over the PC: answer"]))
    f = o["the PC"]["figures"][0]
    check("a refusal says the voice's score, the PC's sound and how long after him", f["voice"] == 0.49 and f["pc"] is True and f["after"] >= 0 and "soon" not in f, str(f))
    check("any words in the first minute: counted beside the live rule, and not taken", o["soon: counted"]["text"] == [] and [f["soon"] for f in o["soon: counted"]["figures"]] == [True], str(o["soon: counted"]))
    check("taken when it is chosen", o["soon: taken"]["text"] == ["open"] and o["soon: taken"]["open"] == [[True, "soon", True]], str(o["soon: taken"]))
    for k in ("yes", "to someone", "over the PC", "a scrap", "later"):
        check(f"...but not: {k}", o["soon: " + k]["text"] == [] and [f["soon"] for f in o["soon: " + k]["figures"]] == [False], str(o["soon: " + k]))
    check("while another app is recording (a call) nothing is taken without his name, a request neither", all(o[k]["text"] == [] and o[k]["open"] == [[False, "call", True]] for k in ("a call", "soon: a call")), str([o["a call"], o["soon: a call"]]))
    check("nobody at all until a voice is enrolled", o["no voiceprint"]["text"] == [] and o["no voiceprint"]["open"] == [[False, "no voice", True]], str(o["no voiceprint"]))
    check("the trial counts and answers nothing", o["trial"]["text"] == [] and o["trial"]["open"] == [[True, "meant", False]], str(o["trial"]))
    check("and it can be shut", o["shut"]["text"] == [] and o["shut"]["open"] == [], str(o["shut"]))
    check("what was not for him leaves no words and no recording", not any(o[k]["said"] or o[k]["clip"] for k in ("chat", "yes", "someone else", "the PC", "no voiceprint", "trial", "asked: someone else", "soon: counted", "soon: a call", "a call")), str(o))

    js = r"""
const L = require('./app/core/mind/intents.js'), S = require('./app/core/engine/settings/settings.js'), E = require('./app/features/ears/ear.js');
const t = (x) => { const r = L.localIntent(x); return r && r.talk || null; };
console.log(JSON.stringify({ open: ['Open conversation.', 'switch to open conversation', "Let's have an open conversation"].map(t), name: ['by name', 'Go back to by name', 'turn off open conversation', 'only listen when I say your name'].map(t),
  other: ['open the conversation with Sam', 'open Chrome', 'what is his name'].map(t), mins: S.TUNING.openMinutes,
  bye: ["Thanks, that's all.", 'Good night.', 'Goodbye'].map((x) => E.GOODBYE.test(x)), notbye: ["Is that all?", "That's all the files, now zip them", 'What a good night it was'].map((x) => E.GOODBYE.test(x)) }));"""
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    o = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {}
    check("it is turned on by saying so", o.get("open") == ["open"] * 3, str(o or p.stderr[-300:]))
    check("and off", o.get("name") == ["name"] * 4, str(o))
    check("other sentences with those words are left alone", o.get("other") == [None] * 3, str(o))
    check("a goodbye ends it", o.get("bye") == [True] * 3 and o.get("notbye") == [False] * 3, str(o))
    # which rules the listener is told to run
    js = r"""
const { EventEmitter } = require('events'), bus = new EventEmitter(), settings = {}, told = [];
const J = { settings, log() {}, on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), onMessage() {}, onConnect() {}, route() {}, send() {}, save() {}, s: {}, healer: {},
  P: { assistant: () => 'Nova', data: () => process.execPath, EARS: '', PY: '' } };
require('./app/features/ears/ear.js')(J);
J.ear.proc = { stdin: { writable: true, write: (l) => told.push(l.trim()) } };
for (const s of [{ talk: 'open' }, { talk: 'open', openTrial: true }, { talk: 'open', openTrial: true, openSoon: true }]) {
  for (const k in settings) delete settings[k];
  Object.assign(settings, s);
  J.setTalk('open');
}
console.log(JSON.stringify(told));
process.exit(0);"""
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    check("any words in the first minute is off, counted with openTrial, and taken only with openSoon", json.loads(p.stdout or "[]") == ["open 300 live", "open 300 live trial", "open 300 live soon"], p.stdout + p.stderr[-300:])
    # what the nightly review reads: each decision and what followed it
    import datetime as dt
    import selfreport
    t0, log = dt.datetime(2026, 12, 22, 20, 0, 0), []
    def ev(at, e, **d):
        log.append((t0 + dt.timedelta(seconds=at), "ear " + json.dumps({"e": e, **d})))
    ev(0, "open", meant=False, why="words", voice=0.6, pc=False, soon=True); ev(8, "wake", score=0.9); ev(10, "text", text="play the second one")
    ev(100, "open", meant=False, why="words", voice=0.5, pc=False, soon=False)
    ev(200, "open", meant=True, live=True, why="meant", voice=0.7, pc=False); ev(202, "text", text="play the second one"); ev(210, "bargein")
    ev(300, "open", meant=True, live=True, why="meant", voice=0.8, pc=True); ev(302, "text", text="play the second one"); ev(330, "text", text="louder")
    ev(400, "open", meant=True, live=True, why="answer", voice=0.7, pc=False); ev(402, "cancelled", why="open"); ev(406, "wake", score=0.9); ev(409, "text", text="play the second one")
    ev(500, "open", meant=True, live=False, why="meant", voice=0.7, pc=False); ev(505, "wake", score=0.9); ev(508, "text", text="play the second one")
    r = "\n".join(selfreport.open_lines(log))
    check("the review counts what was refused and then said with his name", "| refused: words | 2 | 0.55 | 0 | 1 | 0 | 0 | 1 |" in r, r)
    check("and what was taken and then cut in on, or came to nothing more", "| taken: meant | 2 | 0.75 | 1 | 0 | 1 | 0 | 1 |" in r, r)
    check("a take that came to nothing, and was then said with his name", "| taken: answer | 1 | 0.70 | 0 | 1 | 0 | 0 | 0 |" in r, r)
    check("the trial takes nothing, so the name that follows is counted", "| would have taken: meant | 1 | 0.70 | 0 | 1 | 0 | 0 | 0 |" in r, r)
    check("and what the other rule would have done", "would have taken 1 of 2 refused for their words, 1 of which" in r and "undercounted" in r, r)
    check("with none of their words", "second" not in r.lower(), r)
    # the record of a bare yes: written, and no yes to the one place that decides (engine/guard/consent.py)
    req, sp = src("app", "core", "mind", "requests.js"), src("app", "features", "voice", "speech.js")
    check("a bare yes is written as not said for a permission", "opts.noConsent ? 'app'" in req and "noConsent: !!m.bareyes" in src("app", "features", "ears", "ear.js"))
    import consent, spoken, time
    with tempfile.TemporaryDirectory() as td, spoken.with_key():
        import datetime
        f = os.path.join(td, datetime.date.today().isoformat() + ".jsonl")
        since = time.time() - 1; consent.note_ask("guard", key="k", acts=[{"kind": "send", "target": "Sam"}], state=td)
        q = consent._questions(td)[-1]
        for extra, want in (({"via": "api"}, False), ({}, True)):
            open(f, "w", encoding="utf-8").write(json.dumps(spoken.line({"kind": "turn", "role": "user", "text": f"[yes {q['at']:.3f} {consent.mark(q)}] Yes, go ahead", "t": round(time.time() + 1), **extra})) + "\n")
            check(f"the guard reads it as {'a yes' if want else 'no yes'}", consent.answered_yes_since(since, td, state=td, mine=lambda k: k == "k")[0] is want)
    ear0 = src("app", "features", "ears", "ear.js")
    check("while something waits for a yes, a bare one is not passed on", 0 < ear0.index("J.asking.hear(m.text") < ear0.index("J.submit(m.text, { barge"))
    check("the ears are told that he asked", "if (asked) J.emit('asked')" in sp and "tellEar('answer 60')" in ear0)
    st, ear, page, desk = src("app", "core", "engine", "settings", "settings.js"), src("app", "features", "ears", "ear.js"), src("app", "features", "screen", "os", "web", "settings.js"), src("app", "core", "engine", "settings", "settingsdesk.js")
    check("By name is what everyone has until they choose", "if (s.talk !== 'open') s.talk = 'name'" in st)
    check("without a voiceprint it is not turned on", "voiceprint.npy" in ear and "ok: false" in ear)
    check("both are in Settings, under their names, with how long it stays open; the desk asks the ears, and a refusal is said on the line",
          "pick('talk', " in page and "['name', 'By name each time'," in page and "['open', 'Open conversation'" in page and "measure('openMinutes', 'Stays open'" in page
          and "const r = J.setTalk(v === 'open' ? 'open' : 'name'); if (!r.ok) return 'It must know your voice first." in desk)
