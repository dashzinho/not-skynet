"""1 Dec 2026: four reviewers read the day's work ("challenge everything ... swarm test them"). What they found and
what was changed, each as a check: ordinary sentences are not taken for commands, a finished answer is really cut to
its length, a closing question is kept (once) and heard at the end of a long answer, and a point is "already made"
only when its figures say the same."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const I = require('./app/core/mind/intents.js');
const Ph = require('./app/features/voice/phrasing.js');
const tool = (r) => (r && r.run ? r.run.map((x) => String(x).split(/[\\/]/).pop()).join(' ') : null);
const li = (t) => tool(I.localIntent(t.toLowerCase()));
const out = {};
out.plain = ['what do i do', "what's open", 'what did you do', 'what have you done', 'what are you going to do', 'show me your list', 'remember this as important', 'stop watching the video'].map(li);
out.kept = ['what is still open', 'what did you do today', "what's your plan", 'save these windows as trading', 'save this as my trading workspace', 'cancel the watch on the build', 'what did i forget'].map(li);
const w = (n) => Array(n).fill('word').join(' ');
out.oneLong = Ph.shorten(w(80) + '?', 'is it going to rain').split(/\s+/).length;
out.routine = Ph.shorten('Chrome will not start because the profile is locked by another process on this machine right now and I checked it twice already in the list of things. It is stuck there. Want me to fix it?', 'open chrome');
out.longQ = Ph.shorten(w(70) + '. ' + w(60) + '?', 'is it going to rain').split(/\s+/).length;
console.log(JSON.stringify(out));"""


def run(check):
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the intents and phrasing load", False, (r.stderr or r.stdout)[-400:]); return
    check("ordinary sentences go to his mind, not to a built-in command (\"what do I do?\", \"what did you do?\", \"remember this as important\", \"stop watching the video\")",
          o["plain"] == [None] * 8, str(o["plain"]))
    check("the commands themselves still answer at once", all(o["kept"]), str(o["kept"]))
    check("a closing question survives a short limit (so he listens for the answer); one long question is not said twice, and a long last question is not added on top",
          o["routine"].endswith("Want me to fix it?") and o["oneLong"] <= 80 and o["longQ"] <= 75, str([o["oneLong"], o["longQ"], o["routine"][-40:]]))
    rj = open(os.path.join(ROOT, "app", "core", "mind", "replies.js"), encoding="utf-8").read()
    sj = open(os.path.join(ROOT, "app", "features", "voice", "speech.js"), encoding="utf-8").read()
    check("a finished answer is cut to its length (it was only ever cut while being written), and what comes without a request is known as unasked",
          "if (!head && ev.final && !J.walkthroughActive()) t = L.shorten(" in rj and "unasked = true;" in rj and "if (quiet && !ev._late)" in rj, "")
    check("a point is \"already made\" only when its figures and its yes-or-no are the same, and an answer is never left with nothing to say",
          "if (e.f !== f) return false;" in rj and "function unsaid(text, base = said, must = false)" in rj, "")
    check("whether he ended on a question is read from the END of what he said, and his own cut-in also takes the line that was waiting",
          "lastSpokenEnd()" in sj and "cut you off|added this" in sj, "")
    ak = open(os.path.join(ROOT, "app", "core", "engine", "guard", "asks.js"), encoding="utf-8").read()
    judged = lambda said: subprocess.run(["node", "-e", "const { judge } = require('./app/core/engine/guard/judge.js'); console.log(judge(process.argv[1], { kinds: ['send'], names: ['Sam'], text: 'Send it to Sam?' }))", said],
                                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30).stdout.strip()
    ls = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("\"no wait, yes, send it\" keeps the question; dictated words neither answer it nor become a thread", "J.dictation.on()" in ak and judged("no wait, yes, send it") == "yes", "")
    check("the talk key is its own trigger (listens while he talks and over a video); a wake word in his voice vouches for the request over music; a cut-in is not judged as a long stranger",
          'cmd == "listen key"' in ls and 'his_wake = trigger == "wake" and ws >= 0.5' in ls and 'if trigger != "barge" and not his_wake and long_and_not_him(samples):' in ls, "")
