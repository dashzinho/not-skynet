"""27 Dec 2026: "I just want him telling me I am ready or awaken or something". Called by name from a rest he said "Yes?"
some seconds later, and asked whether he was awake, only that his voice was loading. He now says "I'm awake." as soon as
he can be used: once, only after a rest, only when they called him, and not over their words when they are already
talking (his answer says it then)."""
import importlib.util, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# the listener's own loop (open_conversation.py has the made-up microphone, voice and recogniser)
LOOP = r'''
at = {"n": 0, "wake": False}
class Named(Wake):
    def score(self, c):
        w, at["wake"] = at["wake"], False
        return 0.99 if w else 0.0
L.wakeengine.make = lambda **k: Named()
L.voice_of = lambda s: 0.9
L.called_by_them = lambda w: True
L.CALLED, L.WOKEN = 0.3, 0.05
L.CFG["start"] = 0.9
class End(Exception): pass
# name: asleep before?, block at which the hearing is there (None: it never left), blocks with their words
CASES = {"awake": (None, None, ()), "rested": ("asleep 1", None, ()), "loading": ("asleep 1", 60, ()), "talking": ("asleep 1", 60, range(12, 90)),
         "woken another way": ("asleep 0", None, ()), "again": (None, None, ())}
results = {}
def mic():
    for name, (cmd, back, words) in CASES.items():
        for _ in range(1500):              # the scene before is over once he is back at standby
            if [d.get("s") for e, d in out if e == "state"][-1:] in ([], ["standby"]): break
            time.sleep(0.003)
            yield np.zeros(1280, np.int16)
        out.clear()
        if cmd == "asleep 0": L.commands.put("asleep 1")
        if cmd: L.commands.put(cmd)
        L.BACK.set()
        say.update(text="What time is the match?")
        for i in range(420):
            at["n"] = i
            if i == 8:
                at["wake"] = True
                if back: L.BACK.clear()
            if back and i == back: L.BACK.set()
            time.sleep(0.003)
            if not any(e == "called" for e, d in out): at["called"] = i
            yield np.full(1280, 1000 if i in words else 0, np.int16)
        results[name] = {"called": [d.get("woken") for e, d in out if e == "called"], "texts": sum(e == "text" for e, d in out), "at": at["called"]}
    raise End
m_ = mic()
L.get_chunk = lambda: next(m_)
try: L.main()
except (End, StopIteration, RuntimeError): pass
print("RESULT" + json.dumps(results))
'''

IDLE = r"""const path = require('path'), hs = {}, ear = [];
const J = { settings: {}, s: {}, P: { data: () => path.join(require('os').tmpdir(), 'no-such-folder', 'x') }, log() {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { (hs[e] || []).forEach((f) => f(a)); }, tellEar: (c) => ear.push(c), ttsWrite() {}, isSpeaking: () => false };
require(path.join(process.argv[1], 'app/core/engine/run/idle.js'))(J);
J.idleMode.sleep(); setTimeout(() => { const slept = ear.splice(0); J.emit('request'); console.log(JSON.stringify([slept, ear])); process.exit(0); }, 900);"""


SAYS = r"""const said = (part) => { let line; const J = { L: { ack: () => 'HERE' }, P: { PY: '' }, abilities: { tool: () => null }, log() {}, say: (t) => { line = t; }, tellEar() {}, brain: { logTurn() {} },
  running: { waitingOn: () => part && { part }, say: () => (part ? part.toUpperCase() : '') } };
  require('./app/core/mind/local-actions.js')(J); J.runLocal({ presence: 'here' }, 'are you awake', true); return line; };
console.log(JSON.stringify([said('voice'), said('mind'), said('')])); process.exit(0);"""


def run(check):
    r = subprocess.run(["node", "-e", IDLE, ROOT], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=60)
    try:
        slept, woke = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        slept = woke = [(r.stderr or r.stdout)[-300:]]
    check("the listener is told when he rests and when he is up again", "asleep 2" in slept and "asleep 0" in woke, str([slept, woke]))

    spec = importlib.util.spec_from_file_location("open_conversation_loop", os.path.join(HERE, "open_conversation.py"))
    world = importlib.util.module_from_spec(spec); spec.loader.exec_module(world)
    code = world.LOOP.split("class End(Exception)")[0].replace("%s", ROOT.replace("\\", "/")) + LOOP
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "loop.py")
        open(f, "w", encoding="utf-8").write(code)
        p = subprocess.run([sys.executable, f], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT")), None)
    x = json.loads(line[6:]) if line else {}
    check("the listener's loop runs with it", len(x) == 6, (p.stderr or p.stdout)[-600:])
    if len(x) == 6:
        said = {k: v["called"] for k, v in x.items()}
        check("awake already, or up for another reason: his name is answered as ever", said["awake"] == said["again"] == said["woken another way"] == [False], str(said))
        check("called from a rest, he says that he is awake, once", said["rested"] == said["loading"] == [True], str(said))
        check("...and not before he can be used", x["loading"]["at"] >= 59, str(x["loading"]))
        check("they are already talking: nothing over their words, and those are taken", said["talking"] == [] and x["talking"]["texts"] == 1, str(x["talking"]))

    r = subprocess.run(["node", "-e", SAYS], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        o = [(r.stderr or r.stdout)[-300:]] * 3
    check("asked if he is there while only his voice loads: he is awake, and then the voice", o[0].startswith("I'm awake.") and "voice" in o[0], str(o))
    check("...his mind still starting: that, and not that he is awake", o[1] == "MIND", str(o))
    check("...nothing loading: as ever", o[2] == "HERE", str(o))
    ear = open(os.path.join(ROOT, "app", "features", "ears", "ear.js"), encoding="utf-8").read()
    check("the app says the line for a call that woke him", "J.say(m.woken ? AWAKE.now : hello()" in ear, "")
    js = "const L = require('./app/features/voice/phrasing.js'); console.log(JSON.stringify([L.greetings('Sam', 'boss'), L.greetings('Sam'), L.greetings()]));"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=60)
    both, name, none = json.loads(r.stdout)
    check("called by name and nothing more, he greets them, by their name or how they like to be addressed", all("Sam" in x or "boss" in x for x in both) and all("Sam" in x for x in name), str([both, name]))
    check("...in a few words (they speak next), and whole when neither is known", all(len(x.split()) <= 6 for x in both + name + none) and not any("  " in x or " ," in x or "undefined" in x for x in both + name + none), str(none))
    src = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("...soon enough to come before their request", "\nCALLED = 0.7 " in src, "")
