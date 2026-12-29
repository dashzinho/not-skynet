"""26 Dec 2026, a week of his own logs: "sometimes he doesnt answer". Four times that week a spoken request for his own
screen (hide a page, show it again) was done at once and in silence, as designed on 16 Dec: no word, no sound, and
with the screen out of sight nothing told them it had been heard. Their decision: a short note when it is done, for
a request that was spoken; no words; and never while his voice is muted. Typed or tapped, it stays silent: they are
looking at the screen. The note is played by the listener, which plays his other chimes, at a word from the app."""
import importlib.util, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

JS = r"""
function world(o) {
  const c = { sent: [], said: [], ear: [] };
  const J = { L: {}, P: { PY: 'python' }, abilities: { tool: () => null }, brain: { logTurn() {} }, skynet: { on: () => false, closePage: () => false }, log() {},
    say: (t) => c.said.push(t), sendRequest: (t) => c.sent.push(t), tellEar: (cmd) => c.ear.push(cmd), isMuted: () => !!o.muted,
    displayCommand: (cmd) => (cmd === 'hide?' ? !!o.showing : true) };
  require('./app/core/mind/local-actions.js')(J); c.J = J; return c;
}
const run = (o, li, spoken) => { const c = world(o); c.J.runLocal(li, 'close the page', spoken); return { ear: c.ear, said: c.said, sent: c.sent }; };
const out = {
  spoken: run({ showing: true }, { display: 'hide' }, true),
  shown: run({ showing: true }, { display: 'show' }, true),
  typed: run({ showing: true }, { display: 'hide' }, false),
  old: run({ showing: true }, { display: 'hide' }),
  muted: run({ showing: true, muted: true }, { display: 'hide' }, true),
  nothing: run({ showing: false }, { display: 'hide' }, true),
  answer: run({ showing: true }, { speak: 'It is ten past four.' }, true),
};
console.log(JSON.stringify(out));
"""

# the listener's own loop (open_conversation.py has the made-up microphone, voice and recogniser)
LOOP = r'''
L.chime = lambda spec: out.append(("chime", {"spec": spec}))
class End(Exception): pass
def mic():
    for i in range(30):
        if i == 5: L.commands.put("chime done")
        time.sleep(0.004)
        yield np.zeros(1280, np.int16)
    raise End
m = mic()
L.get_chunk = lambda: next(m)
try: L.main()
except (End, StopIteration, RuntimeError): pass
done = getattr(L, "CHIME_DONE", None)
print("RESULT" + json.dumps({"played": [d["spec"] == done for e, d in out if e == "chime"], "own": done is not None and done not in (L.CHIME_WAKE, L.CHIME_CANCEL, L.CHIME_MUTED),
                             "states": [d.get("s") for e, d in out if e == "state"]}))
'''


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the instant actions run", False, (r.stderr or r.stdout)[-400:])
        return
    check("a page hidden or shown at a spoken word: the note, and no words", o["spoken"] == {"ear": ["chime done"], "said": [], "sent": []} and o["shown"]["ear"] == ["chime done"], str([o["spoken"], o["shown"]]))
    check("typed or tapped, it stays silent", o["typed"]["ear"] == [] and o["old"]["ear"] == [], str([o["typed"], o["old"]]))
    check("never while his voice is muted", o["muted"]["ear"] == [], str(o["muted"]))
    check("nothing of his to hide: no note, the conversation is asked as before", o["nothing"]["ear"] == [] and o["nothing"]["sent"] == ["close the page"], str(o["nothing"]))
    check("an answer that is spoken needs none", o["answer"] == {"ear": [], "said": ["It is ten past four."], "sent": []}, str(o["answer"]))
    src = open(os.path.join(ROOT, "app", "core", "mind", "requests.js"), encoding="utf-8").read()
    check("what was spoken is told apart from what was typed where the request is taken", "J.runLocal(li, text, !!opts.trigger)" in src, "")

    spec = importlib.util.spec_from_file_location("open_conversation_loop", os.path.join(HERE, "open_conversation.py"))
    world = importlib.util.module_from_spec(spec); spec.loader.exec_module(world)
    code = world.LOOP.split("class End(Exception)")[0].replace("%s", ROOT.replace("\\", "/")) + LOOP
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "loop.py")
        open(f, "w", encoding="utf-8").write(code)
        p = subprocess.run([sys.executable, f], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT")), None)
    x = json.loads(line[6:]) if line else None
    check("the listener's loop runs with it", x is not None, (p.stderr or p.stdout)[-600:])
    if x:
        check("at the app's word the listener plays the note, once, a sound of its own", x["played"] == [True] and x["own"], str(x))
        check("...and goes on listening for his name: no request is opened by it", x["states"] == ["standby"], str(x["states"]))
