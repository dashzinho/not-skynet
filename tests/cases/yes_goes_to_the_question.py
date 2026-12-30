"""1 Dec 2026, his evening with the briefing on screen: "Shall I send it?" "Yeah, go ahead." opened the Money topic
and the message was never sent; a helper's football page came up with the answer to a stray sentence; fifteen words
of French from the room were answered in French; and after every answer he was offered the next briefing topic."""
import json, os, subprocess, sys

import asking

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const Pn = require('./app/features/screen/pointing.js');
console.log(JSON.stringify(['this sort of stuff you should just send without my authorization', 'keep doing the thing where you go through my emails',
  'summarise this', 'why is this failing'].map((s) => Pn.pointed(s))));"""


def run(check):
    ex = open(os.path.join(ROOT, "app", "features", "screen", "explore.js"), encoding="utf-8").read()
    check("a bare yes while a question of his waits for it, or right after the mind asked something, is not \"next topic\"",
          "AFFIRM_RX.test(t)" in ex and "J.pendingAsk && J.pendingAsk()) return false" in ex and "mindSpokeLast" in ex
          and ex.index("AFFIRM_RX.test(t)") < ex.index("if (ALL_RX.test(t))"), "")
    check("an answer opens a briefing topic only by its name or most of its line, not on two shared words",
          "(hit >= 3 && sc >= 0.5)" in ex and "hit >= 2 ||" not in ex, "")
    check("the mind offers the next topic only while he is going through the overview, and leaves it alone when he asked for something else",
          "do not mention the overview or its topics" in ex and "offer the next one by name.]" not in ex, "")
    ds = open(os.path.join(ROOT, "app", "features", "screen", "display.js"), encoding="utf-8").read()
    check("a page a helper wrote while he answered something else without a tool is not that answer's page",
          "written by a helper (not shown: this answer did not make it)" in ds and "mainToolAt < J.s.turnOpenAt" in ds
          and ds.index("let mainToolAt = 0;") < ds.index("function scan()"), "")
    ls = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("a long follow-up sentence must sound like him at his full bar (his short answers keep the gentle one)",
          'if trigger == "followup" and len(voiced) >= RATE * 2.5:\n            need = CFG["speaker"]' in ls.replace("\r\n", "\n"), "")
    pr = open(os.path.join(ROOT, "app", "features", "presence", "presence.js"), encoding="utf-8").read()
    check("he does not bring up something of his own mid-conversation or while a helper works for him", "J.helpers.active().length" in pr and "lastSubmit" in pr, "")
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("pointing loads", False, r.stderr[-300:]); return
    check("\"this sort of stuff\", \"the thing where you ...\" point at nothing on his screen; \"summarise this\" still does",
          o == ["", "", "copy", "look"], str(o))
    with asking.App() as app:
        left = []
        for do in (lambda: app.hear("No, do not send that one to her, I will call her myself this evening.", score=0.6),
                   lambda: (app.do("passed"), app.do("passed")), lambda: app.hear("Not now.", score=0.6), lambda: app.hear("Tomorrow.", score=0.6)):
            r = subprocess.run([sys.executable, "-c", "import appkit as K; K.Confirm('letters').prepare({'chat': 'Sam', 'text': 'hello'}, ask='Send \"hello\" to Sam?')"], capture_output=True, text=True, encoding="utf-8", timeout=60,
                               env={**app.env, "PYTHONPATH": os.pathsep.join(os.path.join(ROOT, "app", *p) for p in (("core", "engine", "settings"), ("features", "abilities", "apps")))})
            f = [os.path.join(d, x) for d, _, fs in os.walk(app.home) for x in fs if x == "letters-pending.json"]
            put = app.do("look")["ask"]
            do()
            left.append([bool(put), len(f), any(map(os.path.exists, f)), app.do("look")["ask"]])
        check("a no ends the wait however long the sentence, and so does moving on or putting it off; what was prepared goes with it", left == [[True, 1, False, None]] * 4, str(left) + r.stderr[-300:])
    ak = open(os.path.join(ROOT, "app", "core", "engine", "guard", "asks.js"), encoding="utf-8").read()
    check("...and the mind is told", "is gone (${tellMind}), and nothing was done. Do not bring it up again unless they do." in ak, "")
    check("the mind can take a waiting question away itself (it tried to delete state files by hand, which needed another yes)",
          os.path.exists(os.path.join(ROOT, "app", "core", "engine", "guard", "askctl.py")) and "askctl.py drop" in open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read(), "")
    # 1 Dec 2026, later: "it is talking too much ... info on top of info, misses stuff and then repeats stuff"
    JS2 = r"""const L = require('./app/features/voice/phrasing.js');
const long = 'One two three four five six seven eight nine ten. '.repeat(14);
const n = (t) => t.split(/\s+/).length;
console.log(JSON.stringify([n(L.shorten(long, 'what should I do about the parcels', 1400)), n(L.shorten(long, 'open spotify', 1400)), n(L.shorten(long, 'what about it', 1400, { unasked: true })),
  n(L.shorten(long, 'what about it', 1400, { page: true })), n(L.shorten(long, 'explain how it works', 1400))]));"""
    r = subprocess.run(["node", "-e", JS2], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        n = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the length limits load", False, r.stderr[-300:]); return
    check("an answer is at most 75 words, 50 beside a page, 30 for a routine action or anything not asked for just now; \"explain\" still gets the whole of it",
          n[0] <= 75 and n[1] <= 30 and n[2] <= 30 and n[3] <= 50 and n[4] == 140, str(n))
    rp = open(os.path.join(ROOT, "app", "core", "mind", "replies.js"), encoding="utf-8").read()
    check("a turn that comes by itself (a helper reporting) is told apart from one he asked for, and a point made in the last ten minutes is not made again in other words",
          "not asked for just now" in rp and "function madeBefore(s)" in rp and "not said again (he made that point already)" in rp and "AGAIN.test" in rp, "")
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("he is told: one thing at a time, their request first and alone, a helper's report in one sentence, never the same point twice",
          "One thing at a time." in ins and "Never two full answers back to back" in ins and "Go the extra mile" not in ins, "")
    check("what comes by itself while he is mid-conversation (a helper's report, the briefing it built) waits for a pause, whole, and is then said short",
          "held until a pause (he is mid-conversation)" in rp and "const MID_TALK = 25e3" in rp and "said now (the pause came)" in rp and "(unasked || !!ev._unasked || catching)" in rp, "")
    sp = open(os.path.join(ROOT, "app", "features", "voice", "speech.js"), encoding="utf-8").read()
    check("a line that was waiting while he talked is not said after his sentence and before its answer: the mind gets it with his request (a question waiting for his yes is still said)",
          "not said (he spoke first), given to the mind instead" in sp and "they did NOT hear it" in sp and "(J.pendingAsk && J.pendingAsk())) return;" in sp
          and sp.index("they did NOT hear it") < sp.index("function flushHeld()"), "")
