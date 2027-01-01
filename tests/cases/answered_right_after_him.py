"""22 Dec 2026: what was said in the first second after he stopped speaking was thrown away. The app waits about a second
before it says "listen", and the listener dropped what the microphone had heard until then: in 9 of 52 saved follow-ups
the person was already talking as the recording began. And in Open conversation the pause that ended a request was
waited out twice (0.6 s more on each), with a log that showed it once. Speech that begins 0.2, 0.5 or 0.8 s after his
last word arrives whole, a word said wholly in that second counts, and his own tail or another voice does not.
30 Dec 2026: nor is what they began over his last word cut any more, when his own voice is taken out of the microphone."""
import importlib.util, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# the listener's own loop again (open_conversation.py has the made-up microphone, voice and recogniser)
LOOP = r'''
import types
L.CFG["silence"] = 1.5
real, at = L.emit, {"i": 0}
L.emit = lambda e, **d: out.append((e, {**d, "i": at["i"]}))
heard, asked = [], []
def transcribe(s, **k):
    heard.append(sorted(set(int(x) for x in np.unique(s)) - {0}))
    return say["text"]
L.transcribe = transcribe
L.turnend.prob = lambda s: asked.append(len(s)) or 0.95
class End(Exception): pass
script, results = [], {}
# (commands at their block; speech from a block to another; blocks in all)
def step(name, cmds, begins, ends, text="What time is the match?", score=0.9):
    script.append((name, cmds, begins, ends, text, score))
long = "Can you open the calendar and tell me what I have on this Friday afternoon?"
patient = "Open the calendar and tell me " + "what is on this week and then " * 4 + "stop."
for name, text, blocks in (("short", "What time is the match?", 14), ("sentence", long, 50), ("patient", patient, 80)):
    step("follow " + name, [(0, "listen 9")], 10, 10 + blocks, text)
    step("open " + name, [(0, "open 300 live")], 10, 10 + blocks, text)
for mode in ("name", "open"):
    he = [(0, "open 300 live" if mode == "open" else "open 0"), (0, "speaking 1"), (10, "speaking 0")]
    for ms in (200, 500, 800):
        begins = 10 + ms // 80
        step(f"{mode} {ms}", he + [(23, "listen 9")], begins, begins + 25)
    step(f"{mode} a word", he + [(23, "listen 0.05")], 13, 18, "The second one.")
    step(f"{mode} not theirs", he + [(23, "listen 0.05")], 13, 18, "of the match.", 0.2)
step("open, no listening after it", [(0, "open 300 live"), (0, "speaking 1"), (10, "speaking 0")], 12, 32)
after = [(0, "open 0"), (0, "speaking 1"), (10, "speaking 0")]
step("long after him", after + [(185, "listen 0.05")], 160, 180)
step("a click", after + [(23, "listen now"), (60, "cancel")], 13, 18)
step("a stop", after + [("stop", "listen 0.05")], 13, 19, "Stop.")          # (the listening begins just after it was acted on)
step("a word, nobody enrolled", after + [(23, "listen 0.05")], 13, 18, "The second one.", None)
step("he speaks as they begin", after + [(23, "listen 9"), (24, "speaking 1"), (50, "speaking 0")], 16, 40)
step("he speaks in the middle", [(0, "open 0"), (0, "listen 9"), (30, "speaking 1"), (60, "speaking 0")], 10, 45)
step("he speaks again", [(0, "open 0"), (0, "listen 9"), (30, "speaking 1"), (60, "speaking 0")], 70, 84)
over = [(0, "open 0"), (0, "speaking 1"), (40, "speaking 0"), (53, "listen 0.05")]
step("over his end", over, 36, 70)
step("over his end, a word", over, 36, 45, "The second one.")
step("over his end, not theirs", over, 36, 45, "of the match.", 0.2)
step("over his end, a yes", over, 27, 41, "Yes, okay.")
step("over his end, a yes with his name", over, 27, 41, "Assistant, yes, go ahead.")
step("after his end, a yes", over, 44, 49, "Yes, okay.")
step("over his end, still in the microphone", over, 36, 70)
early = [(0, "open 300 live"), (16, "speaking 1"), (60, "speaking 0")]
step("over, begun before him", early, 5, 30, "What time does the ferry leave?")
step("over, a yes before his question", early, 5, 14, "Yes, go ahead.")
step("over, telling somebody", early,      # (well after the last thing they asked him)
     5, 14, "I think the soup needs more salt.")
L.openconv.people = lambda: {"robin"}
for name, cmd in (("follow, a guest", "listen"), ("follow, his question", "listen 20"), ("follow, dictation", "listen dictation 20")):
    step(name, [(0, cmd)], 10, 25, "Robin, can you pass the salt?")
step("over, on a call", early, 5, 30, "What time does the ferry leave?")
def mic():
    for name, cmds, begins, ends, text, score in script:
        L.ECHO = types.SimpleNamespace(ok=not name.endswith("microphone"), last_ref=time.monotonic() + 600) if name.startswith("over") else None
        say.update(text=text, score=score, call=name.endswith("a call"))
        if name == "over, telling somebody": L.openconv.JUST_SECS = 0
        out.clear(); heard.clear(); asked.clear()
        for i in range(ends + 60):
            at["i"] = i
            for when, c in cmds:
                if when == i or when == "stop" and any(e == "stop" and d["i"] == i - 2 for e, d in out): L.commands.put(c)
            time.sleep(0.004)
            yield np.full(1280, 1000 + i if begins <= i < ends else 0, np.int16)
        texts = [d for e, d in out if e == "text"]
        results[name] = {"texts": len(texts), "bare": bool(texts and texts[0].get("bareyes")), "begun": bool(texts and texts[0].get("begun")), "wait": texts[0]["i"] - ends + 1 if texts else None, "waited": texts[0].get("waited") if texts else None,
                         "whole": bool(heard) and heard[-1] == list(range(1000 + begins, 1000 + ends)), "asked": asked[:], "stops": sum(e == "stop" for e, d in out),
                         "ended": [d["i"] for e, d in out if e in ("cancelled", "rejected")]}
    raise End
m = mic()
L.get_chunk = lambda: next(m)
try: L.main()
except (End, StopIteration, RuntimeError): pass
print("RESULT" + json.dumps(results))
'''

# the app's side: what the voice daemon says is passed on at once, not at the next look every quarter second
JS = r"""
const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1], tmp = process.argv[2], bus = new EventEmitter(), told = [];
let proc = null;
require('child_process').spawn = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.stdin = { write: () => true }; proc = p; return p; };
const J = { L: { pace: () => 1, stockPhrases: () => [] }, settings: {}, log: () => {},
  P: { data: (...p) => path.join(tmp, ...p), STATE: tmp, CONFIG: tmp, PY: 'python', VOICE: tmp, profile: () => ({}) },
  on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), onMessage: () => {}, route: () => {}, healer: { note: () => {}, incident: () => {}, resting: () => 0 },
  s: { earState: 'standby', lastOut: 0, thinking: false }, clients: new Set(), bootAt: Date.now(), tellEar: (c) => told.push(c), hasMain: () => false, send: () => {} };
require(path.join(root, 'app', 'features', 'voice', 'speech.js'))(J);
J.startTts();
proc.stdout.emit('data', '{"e":"speaking","on":true}\n');
const first = told.slice();
proc.stdout.emit('data', '{"e":"speaking","on":false}\n');
const second = told.slice();
setTimeout(() => { console.log(JSON.stringify({ first, second, later: told })); process.exit(0); }, 600);
"""


def run(check):
    spec = importlib.util.spec_from_file_location("open_conversation_loop", os.path.join(HERE, "open_conversation.py"))
    world = importlib.util.module_from_spec(spec); spec.loader.exec_module(world)
    code = world.LOOP.split("class End(Exception)")[0].replace("%s", ROOT.replace("\\", "/")) + LOOP
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "loop.py")
        open(f, "w", encoding="utf-8").write(code)
        p = subprocess.run([sys.executable, f], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
        line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT")), None)
        o = json.loads(line[6:]) if line else {}
        check("the listener's loop runs with it", len(o) == 38, (p.stderr or p.stdout)[-600:])
        j = subprocess.run(["node", "-e", JS, ROOT, td], capture_output=True, text=True, encoding="utf-8")
    if len(o) != 38:
        return
    for k in ("short", "sentence", "patient"):
        a, b = o["follow " + k], o["open " + k]
        check(f"a {k} request ends as soon without his name as after a reply", b["texts"] == 1 and abs(a["wait"] - b["wait"]) <= 2, str((a, b)))
        check(f"the wait it logs is the one there was ({k})", abs(b["waited"] - b["wait"] * 0.08) <= 0.1, str(b))
        check(f"the turn model is asked once ({k})", len(b["asked"]) == 1 and len(a["asked"]) == 1, str((a["asked"], b["asked"])))
    for mode in ("name", "open"):
        for ms in (200, 500, 800):
            check(f"begun {ms} ms after his last word, it arrives whole ({mode})", o[f"{mode} {ms}"]["texts"] == 1 and o[f"{mode} {ms}"]["whole"], str(o[f"{mode} {ms}"]))
        check(f"a word said before the listening began ({mode})", o[f"{mode} a word"]["texts"] == 1 and o[f"{mode} a word"]["whole"], str(o[f"{mode} a word"]))
        check(f"his own tail or another voice is dropped, and the listening goes on ({mode})", o[f"{mode} not theirs"]["texts"] == 0 and min(o[f"{mode} not theirs"]["ended"] or [0]) > 30, str(o[f"{mode} not theirs"]))
    x = o["open, no listening after it"]
    check("whole in Open conversation too when no listening follows", x["texts"] == 1 and x["whole"], str(x))
    check("a stop said in that second is acted on once, not taken as a request too", o["a stop"]["stops"] == 1 and o["a stop"]["texts"] == 0, str(o["a stop"]))
    x = o["a word, nobody enrolled"]
    check("before a voice is enrolled a word said before the listening began counts too", x["texts"] == 1 and x["whole"], str(x))
    for k in ("over his end", "over his end, a word"):
        check(f"begun before his last word was out, it arrives from its beginning: {k}", o[k]["texts"] == 1 and o[k]["whole"], str(o[k]))
    check("...another voice, or his own, is still dropped", o["over his end, not theirs"]["texts"] == 0, str(o["over his end, not theirs"]))
    # the question itself may not have been out when that yes began: it is marked, and ears/ear.js takes no marked yes for a permission
    for k in ("over his end, a yes", "over his end, a yes with his name"):
        check(f"a yes begun over him is passed on as an answer, never as a permission: {k}", o[k]["texts"] == 1 and o[k]["bare"], str(o[k]))
    x = o["after his end, a yes"]
    check("...one begun after his last word is a yes as ever, and other words carry no mark", x["texts"] == 1 and not x["bare"] and not o["over his end, a word"]["bare"], str(x))
    x = o["over his end, still in the microphone"]
    check("...and with his own voice in the microphone what was heard while he spoke stays out", x["texts"] == 1 and not x["whole"], str(x))
    x = o["over, begun before him"]
    check("begun before he starts: it cuts him off and is marked as older than what he says", x["texts"] == 1 and x["begun"], str(x))
    check("...not a yes to a question that had not been asked, nor what was told to somebody else, nor on a call",
          [o[k]["texts"] for k in ("over, a yes before his question", "over, telling somebody", "over, on a call")] == [0, 0, 0], str([o[k] for k in o if k.startswith("over, ")]))
    check("...nor, listened to after a line of his own, what they put to somebody else by name", o["follow, a guest"]["texts"] == 0, str(o["follow, a guest"]))
    check("...but what answers his question, or is dictated, may begin with a name", o["follow, his question"]["texts"] == o["follow, dictation"]["texts"] == 1, str((o["follow, his question"], o["follow, dictation"])))
    x = o["he speaks again"]
    check("the listening ends when he speaks again", x["texts"] == 0 and x["ended"] and 30 <= x["ended"][0] <= 32, str(x))
    for k in ("he speaks as they begin", "he speaks in the middle"):
        check(f"but nothing they are saying is thrown away: {k}", o[k]["texts"] == 1 and o[k]["whole"], str(o[k]))
    check("what was said ten seconds after him and more is not taken by a later listening", o["long after him"]["texts"] == 0, str(o["long after him"]))
    check("a click listens from the click", o["a click"]["texts"] == 0 and min(o["a click"]["ended"] or [0]) >= 60, str(o["a click"]))
    src = lambda *p: open(os.path.join(ROOT, "app", *p), encoding="utf-8").read()
    check("the page's click and the orb's say so", "tellEar('listen now')" in src("features", "ears", "ear.js") and "'listen key' : 'listen now'" in src("features", "screen", "desktop.js"))
    n = json.loads(j.stdout.strip().splitlines()[-1]) if j.stdout.strip() else {}
    check("the ears are told the moment he starts and stops, once", n.get("first") == ["speaking 1"] and n.get("second") == ["speaking 1", "speaking 0"] and n.get("later") == n.get("second"), str(n or j.stderr[-300:]))
