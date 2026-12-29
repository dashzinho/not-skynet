"""26 Dec 2026, a week of his own logs: "sometimes he doesnt answer". He asked a question, they answered in a few
words, and nothing happened: no sound, no words. About twelve of the week's 41 recordings thrown away as "not their
voice" look like the person (short answers reading 0.13 to 0.31 against a bar of 0.32); five or six times they said
his name and began again. And when a short answer did pass, its two or three words read as unclear, so the mind was
told to ask back, and five times that week a "yes" to his own question was answered with "Did you say yes, ...?".
The voice bars are not lowered (a television reads inside those ranges). What changes:
  - in the listening opened for an answer to his question, words refused for their voice get the low note, and the
    listening opens once more, for as long; never a third time, never after an ordinary reply and never while
    they dictate (that listening opens again by itself), so talk in the room still gets no sound from him. And
    only for a short clip that read under the bar, which is what theirs were: what the listener has made out to be
    the PC's own sound, or a long stretch that is not their voice (someone in the room, the television), gets no
    note and no second listening, which would give that same sound a second go at being the answer;
  - a short answer that begins with a yes or a no, to a question he asked aloud in the last minute, is not sent with
    the "heard unclearly" note that makes him ask back. A no goes with nothing; a yes goes with one line that it is
    no yes to anything that needs their yes. With a question waiting for their yes the note stays, word for word,
    and so it does for a yes to a question about sending, deleting, restarting and the like, which waits nowhere
    (a mail through a connector is asked for in words, and the guard later reads the yes by its text alone);
  - their name said inside a request no longer wakes him a second time when the request ends (once that week: eight
    seconds of listening to nobody held the answer back)."""
import importlib.util, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# the listener's own loop (open_conversation.py has the made-up microphone, voice and recogniser)
LOOP = r'''
L.CFG["silence"] = 1.5
at = {"i": 0}
L.emit = lambda e, **d: out.append((e, {**d, "i": at["i"]})) or (e == "text" and taken.set())
L.chime = lambda spec: out.append(("chime", {"low": spec == L.CHIME_CANCEL, "i": at["i"]}))
taken = threading.Event()
def transcribe(s, lang=None, fast=False):
    if fast and lang == "en":          # the look at a near miss of his name: back only once the request is taken
        taken.wait(3)
        return "Nova!"
    return say["text"]
L.transcribe = transcribe
class End(Exception): pass
script, results, near = [], {}, {"at": None}
class Near:
    kind = "test"
    def score(self, c): return 0.2 if at["i"] == near["at"] else 0.0
    def reset(self): pass
L.wakeengine.make = lambda **k: Near()
# (commands at their block; (from, to, how much like their voice) for each stretch of speech; the block of a near miss of his name)
def step(name, cmds, spans, name_at=None, **room):
    script.append((name, cmds, spans, name_at, room))
L.long_and_not_him = lambda s: bool(say.get("long"))
he = [(0, "open 0"), (0, "speaking 1"), (10, "speaking 0")]
step("under the bar, then said again", he + [(23, "listen 20")], [(35, 49, 0.2), (110, 124, 0.9)])
step("someone else, twice", he + [(23, "listen 20")], [(35, 49, 0.2), (110, 124, 0.2), (190, 204, 0.9)])
step("after an ordinary reply", he + [(23, "listen")], [(35, 49, 0.2), (110, 124, 0.9)])
step("an answer in their voice", he + [(23, "listen 20")], [(35, 49, 0.9)])
step("the next question", he + [(23, "listen 20")], [(35, 49, 0.2), (110, 124, 0.9)])
step("while they dictate", he + [(23, "listen dictation 20")], [(35, 49, 0.2), (110, 124, 0.9)])
step("the PC's own sound", he + [(23, "listen 20")], [(35, 80, 0.2), (150, 164, 0.9)], pc=True)
step("a long stretch, not their voice", he + [(23, "listen 20")], [(35, 80, 0.2), (150, 164, 0.9)], long=True)
step("a long sentence under their bar", he + [(23, "listen 20")], [(35, 80, 0.4), (150, 164, 0.9)])
step("their name in a request", [(0, "open 300 live")], [(8, 22, 0.9)], name_at=10)
def mic():
    for name, cmds, spans, name_at, room in script:
        out.clear(); taken.clear()
        near["at"] = name_at
        say.update(pc=False, long=False); say.update(room)
        say.update(text="What time is the match?" if name_at else "Yes, the second one.")
        for i in range(spans[-1][1] + 140):
            at["i"] = i
            for when, c in cmds:
                if when == i: L.commands.put(c)
            now = [s for s in spans if s[0] <= i < s[1]]
            if now: say.update(score=now[0][2])
            time.sleep(0.004)
            yield np.full(1280, 1000 + i if now else 0, np.int16)
        results[name] = {"texts": [d.get("trigger") for e, d in out if e == "text"], "low": sum(d["low"] for e, d in out if e == "chime"),
                         "chimes": sum(e == "chime" for e, d in out), "again": [bool(d.get("again")) for e, d in out if e == "cancelled"],
                         "listening": sum(e == "state" and d.get("s") == "listening" for e, d in out), "wakes": sum(e == "wake" for e, d in out),
                         "names": [d.get("woke") for e, d in out if e == "namecheck"]}
    raise End
m = mic()
L.get_chunk = lambda: next(m)
try: L.main()
except (End, StopIteration, RuntimeError): pass
print("RESULT" + json.dumps(results))
'''

# the ear: the note that goes to the mind with words heard unclearly, and what the orb is told
EAR = r"""const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1];
const cp = require('child_process'); let proc = null;
cp.spawn = () => { proc = new EventEmitter(); proc.stdout = new EventEmitter(); proc.stderr = new EventEmitter(); proc.stdin = { writable: true, write() {} }; return proc; };
const EAR = require(path.join(root, 'app/features/ears/ear.js'));
const QUESTION = 'The ladder is back in the shed, so shall I cross it off?';
function world(o) {
  const hs = {}, logs = [], fx = [];
  const v = { end: QUESTION, ended: Date.now() - 8000, speaking: false, ask: null, looked: 0, ...o };
  const J = { settings: { wake: true }, s: {}, P: { PY: 'python', EARS: '.' }, EAR_KEYS: {}, TUNING: {}, log: (m) => logs.push(String(m)), send: () => {}, fx: (k) => fx.push(k), ttsWrite: () => {},
    on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { (hs[e] || []).forEach((f) => f(a)); }, onMessage: () => {}, onConnect: () => {}, route: () => {},
    healer: { incident: () => {}, note: () => {}, resting: () => 0 }, say: () => true, hush: () => {}, cancelJob: () => {}, submit: () => {},
    isSpeaking: () => v.speaking, lastSayAt: () => 0, speechEndedAt: () => v.ended, lastSpokenEnd: () => v.end };
  J.pendingAsk = () => v.ask; J.pendingAsk.look = () => { v.looked++; };
  EAR(J); J.startEar();
  const hear = (text, sure = -0.8) => proc.stdout.emit('data', JSON.stringify({ e: 'text', text, trigger: 'followup', waited: 0.9, written: 0.1, sure }) + '\n');
  const note = (text) => { const req = { text, prefix: [] }; J.emit('request:compose', req); return req.prefix.join(' '); };
  return { J, v, logs, fx, hear, note, said: (text, sure) => { hear(text, sure); return note(text); }, event: (m) => proc.stdout.emit('data', JSON.stringify(m) + '\n') };
}
const NOTE = /^\[Heard unclearly: .*Never take unclear words as a yes to something waiting for their yes\.\]$/;
const CAUTION = /^\[Heard unclearly, but it answers your question: .*Never take unclear words as a yes to something that needs their yes [^\]]*\]$/;
const out = {};
out.yes = ['Yes, fine.', 'Uh, yeah go on.', 'Err, yes then.', 'Okay, yeah, fine.', 'Ah yes.'].map((t) => { const n = world().said(t); return CAUTION.test(n) && !/Did you say/.test(n); });
out.no = ['No, leave it.', 'Nope.'].map((t) => world().said(t));
// asked in words, with nothing held: the yes to it is read later by its text alone, so the whole note stays
const SEND = 'The offer goes to Dana Reyes at Northfield. Shall I send it?';
out.send = ['Yes, send it.', 'Yeah, it is fine.', 'Yes then.'].map((t) => NOTE.test(world({ end: SEND }).said(t)));
out.sendNo = world({ end: SEND }).said('No, leave it.');
out.risky = ['The update is in. Shall I restart it now?', 'Shall I delete the old list?', 'It costs nine francs, shall I buy it?', 'Shall I install it?']
  .map((q) => NOTE.test(world({ end: q }).said('Yes, fine.')));
let w = world(); w.said('Yes, fine.');
out.logged = w.logs.filter((l) => /unclear/.test(l));
out.clear = world().said('Yes, fine.', -0.4);
out.noQuestion = NOTE.test(world({ end: 'The ladder is back in the shed.' }).said('Yes, fine.'));
out.oldQuestion = NOTE.test(world({ ended: Date.now() - 70e3 }).said('Yes, fine.'));
out.stillSpeaking = NOTE.test(world({ speaking: true }).said('Yes, fine.'));
out.notAnAnswer = ['Hang the washing out.', 'The second one maybe.', 'Yesterday was better.', 'Nothing like that.'].map((t) => NOTE.test(world().said(t)));
out.long = NOTE.test(world().said('Yes, but first tell me what else is on that day.'));
w = world({ ask: { text: 'Delete the list?', source: 'guard' } });
out.waiting = NOTE.test(w.said('Yes, fine.'));
out.lookedNow = w.v.looked > 0;
w = world(); w.hear('Yes, fine.'); w.v.ask = { text: 'Delete the list?', source: 'guard' };
out.waitingSince = NOTE.test(w.note('Yes, fine.'));
w = world(); w.hear('Yes, fine.');
out.frontSees = !!(w.J.ear.unsure && w.J.ear.unsure.text === 'Yes, fine.');      // (mind/front.js reads it before the request is put together)
w.note('Yes, fine.');
out.once = w.J.ear.unsure === null;
// the orb: a shake with the low note when an answer was not taken and the listening opens again
w = world(); w.event({ e: 'cancelled', why: 'voice', again: true });
out.shake = w.fx;
w = world(); w.event({ e: 'cancelled', why: 'voice' });
out.noShake = w.fx;
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    spec = importlib.util.spec_from_file_location("open_conversation_loop", os.path.join(HERE, "open_conversation.py"))
    world = importlib.util.module_from_spec(spec); spec.loader.exec_module(world)
    code = world.LOOP.split("class End(Exception)")[0].replace("%s", ROOT.replace("\\", "/")) + LOOP
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "loop.py")
        open(f, "w", encoding="utf-8").write(code)
        p = subprocess.run([sys.executable, f], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT")), None)
    o = json.loads(line[6:]) if line else {}
    check("the listener's loop runs with it", len(o) == 10, (p.stderr or p.stdout)[-600:])
    if len(o) != 10:
        return
    x = o["under the bar, then said again"]
    check("an answer to his question read under the voice bar: the low note, once", x["low"] == 1 and x["chimes"] == 1 and x["again"] == [True], str(x))
    check("...the listening opens again, and the answer said again is taken", x["listening"] == 2 and x["texts"] == ["followup"], str(x))
    x = o["someone else, twice"]
    check("someone else, twice: one note, two listenings, never a third, and nothing is taken", x["low"] == 1 and x["chimes"] == 1 and x["again"] == [True, False] and x["listening"] == 2 and x["texts"] == [], str(x))
    x = o["after an ordinary reply"]
    check("after an ordinary reply nothing changes: no sound, no second listening", x["chimes"] == 0 and x["again"] == [False] and x["listening"] == 1 and x["texts"] == [], str(x))
    x = o["an answer in their voice"]
    check("an answer in their voice is taken as ever, without a note", x["chimes"] == 0 and x["texts"] == ["followup"] and x["listening"] == 1, str(x))
    x = o["the next question"]
    check("his next question gets its second listening again", x["low"] == 1 and x["again"] == [True] and x["texts"] == ["followup"], str(x))
    x = o["while they dictate"]
    check("while they dictate (its listening opens again by itself): no sound, and the loop opens no second one",
          x["chimes"] == 0 and x["again"] == [False] and x["listening"] == 1 and x["texts"] == [], str(x))
    for name in ("the PC's own sound", "a long stretch, not their voice", "a long sentence under their bar"):
        x = o[name]
        check(name + ", after his question: no sound, no second listening, nothing taken",
              x["chimes"] == 0 and x["again"] == [False] and x["listening"] == 1 and x["texts"] == [], str(x))
    dj = open(os.path.join(ROOT, "app", "core", "mind", "dictation.js"), encoding="utf-8").read()
    check("...and dictation says so when it opens the listening", "J.tellEar('listen dictation 20')" in dj, "")
    x = o["their name in a request"]
    check("a request with their name in it is taken once", x["texts"] == ["open"], str(x))
    check("...and the name does not wake him again when it ends", x["wakes"] == 0 and x["names"] == [] and x["listening"] == 1, str(x))

    r = subprocess.run(["node", "-e", EAR, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        e = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the ear runs with a listener of the test's own", False, (r.stderr or r.stdout)[-600:])
        return
    check("a short no to a question he just asked goes to the mind with no note", e["no"] == [""] * 2, str(e["no"]))
    check("a short yes to it goes without the ask-back, and with the line that it is no yes to what needs one", e["yes"] == [True] * 5, str(e["yes"]))
    check("a yes to a spoken 'Shall I send it?' with nothing held: the note, word for word", e["send"] == [True] * 3, str(e["send"]))
    check("...a no to it lets nothing go, and has no note", e["sendNo"] == "", str(e["sendNo"]))
    check("a yes to a question about restarting, deleting, buying or installing: the note", e["risky"] == [True] * 4, str(e["risky"]))
    check("...the log still says it was unclear, and why no note went with it", len(e["logged"]) == 2 and "answer to his question" in e["logged"][1] and "fine" not in e["logged"][1], str(e["logged"]))
    check("words heard clearly never had a note", e["clear"] == "", str(e["clear"]))
    check("no question asked, one asked over a minute ago, or he is still speaking: the note, as before", e["noQuestion"] and e["oldQuestion"] and e["stillSpeaking"], str(e))
    check("words that do not begin with a yes or a no, and a long sentence: the note", e["notAnAnswer"] == [True] * 4 and e["long"], str(e))
    check("a question waiting for their yes: the note, word for word, read at that moment", e["waiting"] and e["lookedNow"] and e["waitingSince"], str(e))
    check("what the first word reads is there until the request is put together, then gone", e["frontSees"] and e["once"], str(e))
    check("the orb shakes with the low note, and only then", e["shake"] == ["miss"] and e["noShake"] == [], str(e))
