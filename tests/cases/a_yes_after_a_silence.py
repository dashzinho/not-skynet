"""25 Dec 2026: he asked "...so my safety check needs a yes: go ahead?" and stopped speaking. Thirteen seconds later the
person said "Uh yes, go ahead." It was thrown away as an echo of his own sentence (the words are his, the voice read
low), the question lapsed, and they had to ask all over again.
His voice cannot come back after a silence. The listener now says how long the microphone was quiet before their
first word (`lead`, counted in the audio and only when listening for an answer; 0 when they were already talking, when
he spoke during the recording, and after a wake word or the talk key, which can come while he still speaks),
the ear passes it on only while he has been silent since, and words that follow two seconds of such quiet are never
taken out as echo. Said while he speaks, or right after, they still are: he cannot answer his own question."""
import importlib.util, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# the listener's own loop (open_conversation.py has the made-up microphone, voice and recogniser)
LOOP = r'''
L.CFG["silence"] = 1.5
at = {"i": 0}
L.emit = lambda e, **d: out.append((e, {**d, "i": at["i"]}))
class End(Exception): pass
script, results, how, woke = [], {}, {}, {"at": None}
class Woken:
    kind = "test"
    def score(self, c): return 0.95 if at["i"] == woke["at"] else 0.0
    def reset(self): pass
L.wakeengine.make = lambda **k: Woken()
# (commands at their block; the blocks with speech in them; the block of a wake word)
def step(name, cmds, spans, wake=None):
    script.append((name, cmds, spans, wake))
he = [(0, "open 0"), (0, "speaking 1"), (10, "speaking 0")]
step("long after", he + [(23, "listen 20")], [(185, 199)])                  # 13 s after the listening began
step("right after", he + [(23, "listen 20")], [(13, 38)])                   # already talking as it began
step("soon", he + [(23, "listen 20")], [(35, 49)])                          # a second into it
step("he spoke meanwhile", [(0, "open 0"), (0, "listen 20"), (60, "speaking 1"), (90, "speaking 0")], [(50, 75)])
step("a click first", he + [(23, "listen 20")], [(60, 62), (100, 114)])     # a scrap of sound, a pause, then their words
# said over him, then three seconds of quiet, then words: his voice may be at the start of such a recording
step("the key over him", [(0, "open 0"), (0, "speaking 1"), (5, "listen key"), (9, "speaking 0")], [(45, 59)])
step("a wake word over him", [(0, "open 0"), (0, "speaking 1"), (9, "speaking 0")], [(45, 59)], wake=5)
def mic():
    for name, cmds, spans, wake in script:
        say.update(text="Um yes, go ahead.", score=0.9)
        out.clear()
        woke["at"] = wake
        for i in range(spans[-1][1] + 60):
            at["i"] = i
            for when, c in cmds:
                if when == i: L.commands.put(c)
            time.sleep(0.004)
            yield np.full(1280, 1000 + i if any(a <= i < b for a, b in spans) else 0, np.int16)
        results[name] = [d.get("lead") for e, d in out if e == "text"]
        how[name] = [d.get("trigger") for e, d in out if e == "text"]
    raise End
m = mic()
L.get_chunk = lambda: next(m)
try: L.main()
except (End, StopIteration, RuntimeError): pass
print("RESULT" + json.dumps({**results, "how": how}))
'''

# the words: the same ones kept after a silence, taken out without one
WORDS = r"""
const L = require('./app/core/engine/run/local');
const said = ['Sending it puts the file on the web, so that needs a yes: go ahead?'];
const yes = 'Um yes, go ahead.', his = 'So that needs a yes: go ahead?';
const out = {};
out.after = [13, 2].map((lead) => L.stripEcho(yes, said, 'followup', 0.03, lead));
out.his = L.stripEcho(his, said, 'followup', 0.03, 13);
out.near = [undefined, 0, 1.9, null, NaN].map((lead) => L.stripEcho(yes, said, 'followup', 0.03, lead));
out.barge = L.stripEcho(yes, said, 'barge', 0.03);
out.typed = L.stripEcho(yes, said, undefined, undefined);
console.log(JSON.stringify(out));
"""

# the ear: what it hands on with the words
EAR = r"""const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1];
const cp = require('child_process'); let proc = null;
cp.spawn = () => { proc = new EventEmitter(); proc.stdout = new EventEmitter(); proc.stderr = new EventEmitter(); proc.stdin = { writable: true, write() {} }; return proc; };
const EAR = require(path.join(root, 'app/features/ears/ear.js'));
function heard(o) {
  const hs = {}, got = [];
  const v = { speaking: false, sayAt: 1000, endedAt: 5000, ...o };
  const J = { settings: { wake: true }, s: {}, P: { PY: 'python', EARS: '.' }, EAR_KEYS: {}, TUNING: {}, log: () => {}, send: () => {}, fx: () => {}, ttsWrite: () => {},
    on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { (hs[e] || []).forEach((f) => f(a)); }, onMessage: () => {}, onConnect: () => {}, route: () => {},
    healer: { incident: () => {}, note: () => {}, resting: () => 0 }, say: () => true, hush: () => {}, cancelJob: () => {},
    isSpeaking: () => v.speaking, lastSayAt: () => v.sayAt, speechEndedAt: () => v.endedAt, submit: (t, opts) => got.push(opts) };
  // (a line of his that something says the moment the words are heard is said after them)
  if (v.answers) J.on('heard', () => { v.sayAt = v.endedAt + 1; });
  EAR(J); J.startEar();
  proc.stdout.emit('data', JSON.stringify({ e: 'text', text: 'Um yes, go ahead.', trigger: 'followup', waited: 0.6, written: 0.3, ...(v.none ? {} : { lead: 12.96 }) }) + '\n');
  return got.map((g) => g.lead || 0);
}
console.log(JSON.stringify({ quiet: heard({}), answered: heard({ answers: true }), speaking: heard({ speaking: true }), since: heard({ sayAt: 6000 }), old: heard({ none: true }) }));
process.exit(0);
"""

# the request itself, with the real requests.js (only_a_spoken_yes.py has the world around it)
ASK = r"""
(async () => {
  const said = ['Sending it puts the file on the web, so that needs a yes: go ahead?'];
  const go = (opts) => { const c = world(); c.J.recentSaid = () => said; c.J.submit('Um yes, go ahead.', opts); return { sent: c.sent.slice(), mine: c.mine().map((e) => e.text), dropped: c.logs.some((l) => /only his own speech/.test(l)) }; };
  const out = {};
  out.after = go({ trigger: 'followup', voice: 0.03, lead: 12.96 });
  out.near = go({ trigger: 'followup', voice: 0.03, lead: 0 });
  out.none = go({ trigger: 'followup', voice: 0.03 });
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def node(js, *args, env=None):
    r = subprocess.run(["node", "-e", js, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120, env=env)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stdout + r.stderr)[-400:]}


def load(name):
    spec = importlib.util.spec_from_file_location("a_yes_after_a_silence_" + name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def run(check):
    code = load("open_conversation").LOOP.split("class End(Exception)")[0].replace("%s", ROOT.replace("\\", "/")) + LOOP
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "loop.py")
        open(f, "w", encoding="utf-8").write(code)
        p = subprocess.run([sys.executable, f], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT")), None)
    o = json.loads(line[6:]) if line else {}
    check("the listener's loop runs with it", len(o) == 8, (p.stderr or p.stdout)[-600:])
    if len(o) == 8:
        x = o["long after"]
        check("thirteen seconds of quiet before their words: the listener says so", len(x) == 1 and x[0] is not None and 12.5 <= x[0] <= 13.2, str(x))
        check("already talking as the listening began: no quiet to speak of", o["right after"] == [0], str(o["right after"]))
        x = o["soon"]
        check("a second into the listening: a second, counted in the audio", len(x) == 1 and x[0] is not None and 0.7 <= x[0] <= 1.2, str(x))
        check("he spoke during the recording: none, whatever came before", o["he spoke meanwhile"] == [0], str(o["he spoke meanwhile"]))
        x = o["a click first"]
        check("a scrap of sound before them: the quiet counts from there", len(x) == 1 and x[0] is not None and 2.6 <= x[0] <= 3.3, str(x))
        for k, t in (("the key over him", "key"), ("a wake word over him", "wake")):
            check(f"{k}, then quiet, then words: no quiet is claimed, he may be in it", o[k] == [0] and o["how"][k] == [t], str(o[k]) + str(o["how"][k]))

    w = node(WORDS)
    check("the words run", "error" not in w, str(w.get("error")))
    if "error" not in w:
        check("a yes in his words after a silence is kept", w["after"] == ["Um yes, go ahead."] * 2, str(w["after"]))
        check("...as anything is then, his own sentence too: it cannot be his sound", w["his"] == "So that needs a yes: go ahead?", w["his"])
        check("with no silence, a short one, or none known, it is taken out as before", w["near"] == [""] * 5, str(w["near"]))
        check("said over him it is taken out as before", w["barge"] == "", w["barge"])
        check("typed requests are never touched", w["typed"] == "Um yes, go ahead.", w["typed"])

    e = node(EAR, ROOT)
    check("the ear runs", "error" not in e, str(e.get("error")))
    if "error" not in e:
        check("he has been silent since he last stopped: the quiet is passed on with the words", e["quiet"] == [12.96], str(e["quiet"]))
        check("...also when something answers the moment they are heard", e["answered"] == [12.96], str(e["answered"]))
        check("he is speaking as they arrive: not passed on", e["speaking"] == [0], str(e["speaking"]))
        check("he has said something since he last stopped: not passed on", e["since"] == [0], str(e["since"]))
        check("a listener that does not say: none", e["old"] == [0], str(e["old"]))

    home = tempfile.mkdtemp(prefix="assistant-yes-after-")
    env = {k: v for k, v in os.environ.items() if k not in ("NOTSKYNET_SIGN_PUB", "NOTSKYNET_UNATTENDED")}
    a = node(load("only_a_spoken_yes").JS.split("const FLIGHTS")[0] + ASK, ROOT, env={**env, "NOTSKYNET_HOME": home})
    check("the request runs", "error" not in a, str(a.get("error")))
    if "error" not in a:
        x = a["after"]
        check("the yes said 13 s after his question reaches the mind, as their words", x["sent"] == ["Um yes, go ahead."] and x["mine"] == ["Um yes, go ahead."] and not x["dropped"], str(x))
        for k in ("near", "none"):
            x = a[k]
            check(f"the same words with no silence before them are dropped as his own ({k})", x["sent"] == [] and x["mine"] == [] and x["dropped"], str(x))
