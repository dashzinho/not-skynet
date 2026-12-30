"""Talking to him felt thin. Answers were cut to two sentences whatever was asked, and Assistant never waited for an answer
to his own questions. Now the spoken length follows the question (a command gets its result, a real question a real
answer) and a reply ending in a question keeps the microphone open longer, even with follow-up mode off."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ANSWER = ("Ferries ran late today because the wind jumped. Gusts hit a three month high after a cold front passed. "
          "The north pier led the delays, with boats down to one an hour. Your usual crossing is from there, so you felt it more than most. "
          "I would not worry: the cause is the weather, not the timetable. Want me to show the delays by pier?")
JS = r"""
const L = require('./app/core/engine/run/local'); const a = process.argv[1];
const n = (s) => s.split(/[.!?]\s/).length;
console.log(JSON.stringify({ q: L.shorten(a, 'why are the ferries late today?', 1400), cmd: L.shorten(a, 'open spotify', 1400),
  long: L.shorten(a + ' ' + a + ' ' + a, 'what do you think about my crossing?', 1400) }));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ANSWER], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-300:])
        return
    check("a real question gets the whole answer, question included", o["q"] == ANSWER, o["q"][-80:])
    check("a command gets a short result", len(o["cmd"].split()) <= 40 and o["cmd"].startswith("Ferries ran"), str(len(o["cmd"].split())))
    words = len(o["long"].split())
    check("very long answers stop at a sentence, about 120 words", 80 <= words <= 120 and o["long"].endswith(("." , "?", "!")), str(words))
    srv = __import__("source").app_source()
    lst = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("after his own question he listens longer, follow-up mode or not", "tellEar(asked ? 'listen 20' : J.listenFor && J.listenFor() ? `listen ${J.listenFor()}` : 'listen')" in srv and "(settings.follow || asked)" in srv and "if (asked || askedFor())" in srv, "")
    check("the listener takes the longer wait", 'cmd.startswith("listen ")' in lst and "follow_wait or CFG[\"follow\"]" in lst, "")
    vp = os.path.join(ROOT, "starter", "brain", "instructions.md")
    if os.path.exists(vp):
        t = open(vp, encoding="utf-8").read()
        check("his instructions no longer cap every reply at two sentences", "under about twenty-five words" not in t and "Ask when it matters" in t, "")
    clean_cuts(check)


# 15 Dec 2026, a week of 333 spoken replies: a cut for length fell in the middle of a sentence with a full stop put
# after it, nothing was written down, and the mind believed it had said what was never heard. A cut is now after a
# whole sentence, logged in numbers, and told to the mind with his next request. A caution left out is only counted.
CUT_JS = r"""
const L = require(path.join(root, 'app/features/voice/phrasing.js'));
const A = 'The first run failed on the cache step after two minutes. The second run got further and stopped in the tests with a timeout. The third run passed, but only because the slow test was skipped. Be careful, the skip is still in place and hides a real problem. Want me to remove it?';
const out = {};
const sents = L.sentences(A);
// (the length cap in characters falls inside the second sentence)
const i1 = {}; const cap = L.shorten(A, 'explain what happened to the build', 100, { info: i1 });
out.cap = [cap, sents.includes(L.sentences(cap).slice(-1)[0]), cap.length <= 100, i1.cut, i1.from, i1.to];
// (a real question, the cap falls inside the third sentence: the closing question is whole, and a sentence gives way)
const i2 = {}; const q = L.shorten(A, 'what happened to the build', 200, { info: i2 });
out.q = [q, L.sentences(q).every((s) => sents.includes(s)), q.length <= 200, q.endsWith('Want me to remove it?'), i2.cautions, i2.upTo];
// (a first sentence that is by itself over the limit is cut inside, as before)
const one = Array.from({ length: 90 }, (_, k) => `word${k}`).join(' ') + '. And more.';
out.first = L.shorten(one, 'what is it', 1400).split(/\s+/).length;
// (nothing cut: nothing reported)
const i3 = {}; L.shorten('All good. Nothing to do.', 'how is it', 1400, { info: i3 });
out.none = [i3.cut, i3.from, i3.to];
// ---- in the app: logged, and told to the mind once ----
const LONG = ['red', 'blue', 'green', 'grey', 'black', 'white', 'brown', 'pink', 'gold'].map((k) => `The ${k} part of the plan is to check that the cache holds the right file.`).join(' ') + ' Be careful, the blue part failed last time.';
let c = world();
c.ask('what is the plan for the build'); c.answer(LONG); c.end();
out.log = c.logs.filter((l) => /^shortened /.test(l));
out.said = c.said.join(' ');
c.J.s.lastUserText = 'and tomorrow';
out.note = [c.note('and tomorrow'), c.note('and after that')];
// (a scheduled request, or a note of the app's, is not told: it waits for his own words)
c = world();
c.ask('what is the plan for the build'); c.answer(LONG); c.end();
const quiet = { text: 'check the mail', prefix: [], quiet: true }; c.J.emit('request:compose', quiet);
out.waits = [quiet.prefix.join(' '), c.note('[An app note: something happened.]'), c.note('and tomorrow')];
// (an answer said whole: no note)
c = world();
c.ask('how is the build'); c.answer('All good. Nothing to do.'); c.end();
out.whole = [c.note('and tomorrow'), c.logs.filter((l) => /^shortened /.test(l)).length];
console.log(JSON.stringify(out)); process.exit(0);
"""


def clean_cuts(check):
    from replyworld import WORLD
    home = tempfile.mkdtemp(prefix="assistant-cuts-")
    r = subprocess.run(["node", "-e", WORLD + CUT_JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the cuts ran", False, (r.stderr or r.stdout)[-400:]); return
    check("a cut for length ends with a whole sentence, never inside one with a full stop added", o["cap"][1] is True and o["cap"][2] is True and o["cap"][0] == "The first run failed on the cache step after two minutes.", str(o["cap"]))
    check("...and says what it did, in numbers", o["cap"][3] is True and o["cap"][4] == 54 and o["cap"][5] == 11, str(o["cap"][3:]))
    check("the closing question is said whole: a sentence before it gives way", o["q"][1] is True and o["q"][2] is True and o["q"][3] is True, str(o["q"]))
    check("a caution among what was left out is counted (nothing is kept because of it yet)", o["q"][4] == 1 and o["q"][0].count("Be careful") == 0, str(o["q"]))
    check("a first sentence that is by itself over the limit is still cut inside", 70 <= o["first"] <= 75, str(o["first"]))
    check("an answer said whole reports no cut", o["none"] == [False, 5, 5], str(o["none"]))
    check("the app writes the cut down, in numbers only, with the caution it left out",
          len(o["log"]) == 1 and __import__("re").match(r"^shortened 152 to 64 words; 1 caution-shaped sentence among what was not said$", o["log"][0]) is not None, str(o["log"]))
    check("what was said ends with a whole sentence", o["said"].endswith("holds the right file.") and "Be careful" not in o["said"], o["said"][-80:])
    check("the mind is told with his next request that the end was not said, once, in a clause",
          o["note"][0].startswith("[Your last reply was cut for length: they heard it up to \"") and "NOT what came after" in o["note"][0] and len(o["note"][0]) < 220 and o["note"][1] == "", str(o["note"]))
    check("...with his own words only: a routine's request and a note of the app's leave it waiting", o["waits"][0] == "" and o["waits"][1] == "" and "cut for length" in o["waits"][2], str(o["waits"]))
    check("an answer said whole: no note, nothing logged", o["whole"] == ["", 0], str(o["whole"]))
    src = open(os.path.join(ROOT, "app", "features", "voice", "phrasing.js"), encoding="utf-8").read()
    check("the comment on the limits says the limits the code has", "a routine request 40 words, anything else 120" not in src and "a routine request 30 words, anything else 75" in src, "")
