"""30 Dec 2026: "go to sleep" and "mute yourself" failed too often (a yes, an "and" or a word heard a little wrong made them no command,
and his mind could only promise it), and once asleep he woke at his name said in passing. Now both are taken in one breath and
round small words, his mind has a way to do it, and asleep it takes "wake up" with his name, in any accent, or his name twice."""
import importlib.util, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SLEEP, MUTE, BOTH = {"pcmode": "idle"}, {"selfMute": True}, {"selfMute": True, "pcmode": "idle"}
SAID = {"Yes, mute yourself and go to sleep.": BOTH, "Go to sleep and mute yourself, please": BOTH, "Okay Nova, mute yourself, then go to sleep now": BOTH,
        "Yes, mute yourself.": MUTE, "Meet Yourself": MUTE, "Mute Nova": MUTE, "Can you mute yourself for now?": MUTE, "Yes, go to sleep": SLEEP, "All right, go to sleep": SLEEP,
        "Can you go to sleep for a while?": SLEEP, "Sleep mode.": SLEEP, "Go to sleep and don't wake up until I call you": SLEEP,
        "I want to go to sleep": None, "Mute yourself when the film starts": None, "Mute yourself and play some music": None, "Yes, don't mute yourself": None,
        "Why did you mute yourself and go to sleep?": None, "I go to sleep at eleven and wake at seven": None, "Go to sleep? No.": None, "Go to sleep, no": None, "Mute yourself? No, thanks.": None, "Computer, go to sleep": SLEEP, "No, I said go to sleep.": SLEEP, "We said mute yourself": MUTE,
        "I said don't go to sleep": None, "Yes": None, "Nice to meet you": None, "Don't go to sleep": None}
UP = ["They wake up Nova.", "The wake up, Nova.", "They Nova, wake up.", "Wake up, Nova.", "wake up nova", "Hey, wake up Nova!", "Week up Nova", "Wait up, Nova", "Way cup Nova.", "Nova, wake up", "Nova wake up please", "Okay Nova, can you wake up?", "Weck up Nova",
      "Wakey, Nova", "Good morning, Nova.", "Acorda, Nova", "Réveille-toi Nova", "Nova, Nova!", "Nova. Nova.", "Walkie-ope Nova.", "Wacky up Nova", "Walk your Nova", "Wacken up it Nova", "Nova, walk you up", "Nova Wacoup", "That is fine. Wake up, Nova.", "And wake up Nova", "Alright, wake up, Nova", "Well, wake up Nova", "Wake up Nova, is it late?"]
STAYS = ["They wake up Nova every morning.", "They wake up Nova, and then he talks.", "He woke up Nova.", "They come back, Nova.", "Did they wake up Nova?", "", "I told Nova that", "Did Nova say so?", "when I wake up Nova talks too much", "Don't wake up Nova", "Nova is asleep", "I think Nova is good at it", "wake up", "Come here", "So Nova and Nova again are names",
         "the way of Nova", "Nova, open Spotify", "I wake up early", "Walk with Nova", "Work on Nova", "We are done with Nova", "Welcome Nova", "What is Nova?", "Nova walked over to them yesterday", "Nova wakes me up.",
         "Nova walks the dog.", "Nova, weekend plans?", "Nova wake word is broken", "Wake up Nova is a nice line"]
JS = """const P = require(process.argv[1] + '/app/core/engine/settings/paths.js'); P.assistant = () => 'Nova';
const { localIntent } = require(process.argv[1] + '/app/core/mind/intents.js'); console.log(JSON.stringify(JSON.parse(process.argv[2]).map((t) => localIntent(t)))); process.exit(0);"""

# what he is told, and what wakes him (engine/run/idle.js), with files of its own
IDLE = r"""const fs = require('fs'), os = require('os'), path = require('path'), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'asleep-'));
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
function make() {
  const hs = {}, ear = [], mute = [], routes = {}; let muted = false;
  const J = { settings: {}, s: {}, P: { data: (f) => path.join(dir, f) }, log() {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { (hs[e] || []).forEach((f) => f(a)); },
    tellEar: (c) => ear.push(c), ttsWrite() {}, isSpeaking: () => false, isMuted: () => muted, setMuted: (on) => { muted = on; mute.push(on); }, closeTalk: () => ear.push('talk closed'), route: (p, f) => { routes[p] = f; } };
  require(path.join(process.argv[1], 'app/core/engine/run/idle.js'))(J);
  return { J, ear, mute, rest: (c) => { let o; routes['/rest']({}, { writeHead: () => ({ end: (t) => { o = t; } }) }, new URL('http://x/rest?c=' + c)); return o; } };
}
(async () => {
  const out = {}, a = make();
  out.unasked = a.rest('sleep');
  a.J.idleMode.sleep({ muted: true }); await wait(700);
  out.slept = [a.J.idleMode.told(), a.ear.splice(0), a.mute.slice()];
  a.J.emit('request', { raw: '[a round of his own]' }); a.J.emit('request', { raw: 'the inbox', quiet: true });
  out.own = [a.J.idleMode.told(), a.ear.splice(0)];
  const b = make(); b.J.emit('ear:event', { e: 'ready' });
  out.restarted = [b.J.idleMode.told(), b.ear.splice(0)];
  a.J.emit('addressed', {});
  out.woken = [a.J.idleMode.told(), a.ear.splice(0), a.mute.slice(), fs.existsSync(path.join(dir, 'asleep'))];
  const c = make(); c.J.emit('heard', 'I am off to bed');
  { const q = [], e = make(); e.J.L = { setQuiet: (on, m) => q.push(on ? m : 'off') }; const say = (t, m) => { if (t) e.J.emit('heard', t); return e.rest('quiet&m=' + m); };
    out.quiet = [say('no more news for ten minutes', '10'), say('', '0'), say('I am free again', '0'), say('Look over this page for me', 'off'), say("you don't have to be quiet anymore", '0'), say('silence is over', '0'), say('what does this page say', '0'), q]; }
  out.mind = [c.rest('sleep'), c.rest('unmute'), c.rest('wake')]; c.J.s.turnOpen = true; await wait(700);
  out.answers = c.J.idleMode.told(); c.J.s.turnOpen = false; await wait(700); out.then = c.J.idleMode.told();
  c.J.emit('ear:state', 'listening'); out.pressed = c.J.idleMode.told();
  c.J.idleMode.sleep(); await wait(700); c.J.emit('request', { raw: 'what is on today' }); out.typed = c.J.idleMode.told();
  // a round of his own while he is on his way there, a voice over his reminder, a word typed that the app answers itself
  const d = make(), asleep = path.join(dir, 'asleep');
  d.J.idleMode.sleep(); d.J.emit('request', { raw: 'the inbox', quiet: true }); await wait(700); out.round = d.J.idleMode.told();
  d.J.emit('addressed', { barge: true }); d.J.emit('ear:state', 'listening'); out.over = d.J.idleMode.told();
  d.J.emit('ear:event', { e: 'mic' }); out.mic = d.ear.includes('asleep 2');
  d.J.emit('typed'); out.byhand = [d.J.idleMode.told(), fs.existsSync(asleep)];
  // told twice, muted the first time; and a file that another program holds open
  d.J.idleMode.sleep({ muted: true }); await wait(700); d.J.idleMode.sleep(); await wait(700); out.twice = fs.readFileSync(asleep, 'utf8');
  const rm = fs.unlinkSync; fs.unlinkSync = () => { throw new Error('busy'); }; d.J.emit('typed'); fs.unlinkSync = rm;
  out.held = [make().J.idleMode.told(), fs.readFileSync(asleep, 'utf8'), d.J.isMuted()];
  fs.rmSync(dir, { recursive: true, force: true }); console.log(JSON.stringify(out)); process.exit(0);
})();"""

# the listener's own loop (open_conversation.py has the made-up microphone, voice and recogniser)
LOOP = r'''
at = {"wake": 0.0}
class Named(Wake):
    def score(self, c):
        w, at["wake"] = at["wake"], 0.0
        return w
L.wakeengine.make = lambda **k: Named()
L.voice_of = lambda s: 0.9
L.called_by_them = lambda w: True
L.CALLED, L.WOKEN = 0.3, 0.05
L.CFG["start"] = 0.9
hears = L.transcribe
def transcribe(*a, **k):
    if say["text"] is None: raise RuntimeError("the hearing server is away")
    return hears(*a, **k)
L.transcribe = transcribe
class End(Exception): pass
# name: (how he rests, [(block, wake score)], what is heard, blocks with words)
CASES = {"resting, his name": ("asleep 1", [(20, .9)], "Nova", (4, 20)), "asleep, his name": ("asleep 2", [(20, .9)], "Nova", (4, 20)), "asleep, talk of him": ("asleep 2", [(20, .9)], "I told Nova that", (4, 24)),
         "asleep, wake up": ("asleep 2", [(20, .9)], "Wake up, Nova.", (4, 20)), "asleep, wake up, faint": ("asleep 2", [(20, .1)], "Week up Nova", (4, 20)),
         "asleep, wake up and a request": ("asleep 2", [(20, .9)], "Wake up, Nova. What time is the match?", (4, 60)),
         "asleep, his name twice": ("asleep 2", [(20, .9), (60, .9)], "Nova", (4, 62)), "asleep, his name far apart": ("asleep 2", [(20, .9), (220, .9)], "Nova", (4, 222)),
         "asleep, unread": ("asleep 2", [(20, .9)], None, (4, 20)), "asleep, unread twice": ("asleep 2", [(20, .9), (60, .9)], None, (4, 62))}
wakename.TWICE = 0.45
results = {}
def mic():
    for name, (cmd, wakes, text, (a, b)) in CASES.items():
        L.commands.put("asleep 0")
        for _ in range(200):
            time.sleep(0.002); yield np.zeros(1280, np.int16)
        out.clear(); L.commands.put(cmd); say.update(text=text); wakename.GAP = 0.05
        for i in range(290):
            for n, sc in wakes:
                if i == n: at["wake"] = sc
            time.sleep(0.003)
            yield np.full(1280, 1000 if a <= i < b else 0, np.int16)
        results[name] = {"wake": sum(e == "wake" for e, d in out), "said": [d.get("woken") for e, d in out if e == "called"], "texts": [d["text"] for e, d in out if e == "text"]}
    raise End
m_ = mic()
L.get_chunk = lambda: next(m_)
try: L.main()
except (End, StopIteration, RuntimeError): pass
print("RESULT" + json.dumps(results))
'''


def last(r):
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None


def run(check):
    o = last(subprocess.run(["node", "-e", JS, ROOT, json.dumps(list(SAID))], capture_output=True, text=True, encoding="utf-8", timeout=30)) or []
    wrong = {t: g for (t, w), g in zip(SAID.items(), o) if (g != w if w else g and ("selfMute" in g or g.get("pcmode") == "idle"))}
    check("sleep and mute are taken however they are said, and only when nothing else is asked", len(o) == len(SAID) and not wrong, str(wrong or len(o)))

    sys.path.insert(0, os.path.join(ROOT, "app", "features", "ears"))
    import wakename as W
    miss, wakes = [t for t in UP if W.rouses(t, False, "Nova", [])[0] != "up"], [t for t in STAYS if W.rouses(t, False, "Nova", [])[0] == "up"]
    check("asleep, anything like \"wake up\" with his name wakes him, and his name twice", not miss, str(miss))
    check("...his name in passing does not, nor a wake up that is not for him", not wakes, str(wakes))
    check("...his name alone is known as that", W.rouses("Hey Nova.", True, "Nova", []) == ("name", "") and W.rouses("Wake up over.", True, "Nova", [])[0] == "up", "")
    check("...and what they ask after it is known from the call", W.rouses("Wake up, Nova. What time is it?", False, "Nova", []) == ("up", "What time is it?") and W.rouses("Nova, wake up.", False, "Nova", []) == ("up", ""), "")

    r = subprocess.run(["node", "-e", IDLE, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60)
    x = last(r) or {}
    check("the made-up app ran", len(x) == 17, (r.stderr or r.stdout)[-500:])
    if len(x) == 17:
        check("told to sleep: the listener knows it, nobody is heard without his name, and he is muted with it when that was asked", x["slept"][0] and "asleep 2" in x["slept"][1] and "talk closed" in x["slept"][1] and x["slept"][2] == [True], str(x["slept"]))
        check("a round of his own does not end it", x["own"][0] and "asleep 0" not in x["own"][1], str(x["own"]))
        check("nor does a restart, of him or of his hearing", x["restarted"][0] and "asleep 2" in x["restarted"][1], str(x["restarted"]))
        check("woken, he is up, and heard again", x["woken"][0] is False and "asleep 0" in x["woken"][1] and x["woken"][2] == [True, False] and not x["woken"][3], str(x["woken"]))
        check("quiet 0 ends the quiet, only on words of theirs about it (it was an hour of quiet)", x["quiet"] == ["ok", "no", "ok", "no", "ok", "ok", "no", [10, "off", "off", "off"]], str(x["quiet"]))
        check("his mind can put him to sleep, only when they have just spoken, and cannot wake or unmute him", x["unasked"] == "no" and x["mind"] == ["ok", "no", "no"], str([x["unasked"], x["mind"]]))
        check("...once his answer is out", x["answers"] is False and x["then"] is True, str([x["answers"], x["then"]]))
        check("a press on him, or a request they type, wakes him too", x["pressed"] is False and x["typed"] is False, str([x["pressed"], x["typed"]]))
        check("a round of his own on his way to sleep does not keep him up", x["round"] is True, str(x["round"]))
        check("a voice over what he says in his sleep only stops him", x["over"] is True, str(x["over"]))
        check("what they type wakes him also when the app answers it by itself", x["byhand"] == [False, False], str(x["byhand"]))
        check("a listener that starts knows it before it has its words", x["mic"] is True, "")
        check("told twice, what was asked the first time is kept", x["twice"] == "muted", str(x["twice"]))
        check("a file that could not be removed does not put him to sleep again", x["held"] == [False, "awake", False], str(x["held"]))

    spec = importlib.util.spec_from_file_location("open_conversation_loop", os.path.join(HERE, "open_conversation.py"))
    world = importlib.util.module_from_spec(spec); spec.loader.exec_module(world)
    code = world.LOOP.split("class End(Exception)")[0].replace("%s", ROOT.replace("\\", "/")) + LOOP
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "loop.py")
        open(f, "w", encoding="utf-8").write(code)
        p = subprocess.run([sys.executable, f], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT")), None)
    x = json.loads(line[6:]) if line else {}
    check("the listener's loop runs with it", len(x) == 10, (p.stderr or p.stdout)[-600:])
    if len(x) == 10:
        n = {k: v["wake"] for k, v in x.items()}
        check("only resting, his name is enough, as ever", n["resting, his name"] == 1, str(n))
        check("asleep, it is not, nor is talk of him", n["asleep, his name"] == n["asleep, talk of him"] == n["asleep, his name far apart"] == 0, str(n))
        check("\"wake up\" with it does, said plainly or not, and so does his name twice", n["asleep, wake up"] == n["asleep, wake up, faint"] == n["asleep, his name twice"] == 1, str(n))
        check("when no words can be read, his name twice still wakes him, and once does not", n["asleep, unread"] == 0 and n["asleep, unread twice"] == 1, str(n))
        check("...and he says that he is awake", x["asleep, wake up"]["said"] == [True], str(x["asleep, wake up"]))
        check("what they ask in the same breath is taken", len(x["asleep, wake up and a request"]["texts"]) == 1, str(x["asleep, wake up and a request"]))
