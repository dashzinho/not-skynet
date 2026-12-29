"""24 Nov 2026: "I've told him five times he can restart Discord". Three things lost his yes: he was asked while he was
talking and the question was dropped after 20 s, so he answered a question he never heard; nothing on his screen said
what was waiting; and a yes followed by any other sentence ("...and run the briefing again") no longer counted, while
every retry of the blocked command moved the clock past the yes he had just given. Now: the question waiting for his
yes is one record both askers write (the guard, an app CLI's Confirm), shown on his stage and kept for the voice; a
yes given as the answer holds for a few minutes of other talk unless he takes it back; the first block of a command
is what his yes is measured from. Also here: one tap on the stage is one request."""
import datetime as dt, json, os, subprocess, sys, tempfile, time

from cases.stage_space import on_screen

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
GUARD = os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")

ASKS = r"""
const path = require('path'), fs = require('fs'), { EventEmitter } = require('events');
const home = process.argv[1], bus = new EventEmitter(), logs = [];
const J = { P: { data: (...p) => path.join(home, 'state', ...p) }, log: (m) => logs.push(m), on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), s: {} };
fs.mkdirSync(path.join(home, 'state'), { recursive: true });
const file = J.P.data('ask-pending.json');
fs.writeFileSync(file, JSON.stringify({ at: 1, until: 2, source: 'old', text: 'from before the restart' }));
require(path.join(process.argv[2], 'app', 'core', 'engine', 'guard', 'asks.js'))(J);
const out = { stale: J.pendingAsk() };
const now = Date.now() / 1000;
fs.writeFileSync(file, JSON.stringify({ at: now, until: now + 900, source: 'guard', what: 'kill a program', text: '' }));
J.emit('request'); J.pendingAsk.look();
out.noWordsYet = J.pendingAsk() && J.pendingAsk().text;
J.emit('said', { text: 'I am about to close Discord and reopen it.' }); J.emit('said', { text: 'Shall I?' }); J.emit('turn:end');
out.words = J.pendingAsk().text;
J.emit('heard', 'What time is it?');
out.afterOtherTalk = !!J.pendingAsk();
J.emit('heard', 'No, leave it.');
out.afterNo = J.pendingAsk(); out.fileGone = !fs.existsSync(file);
fs.writeFileSync(file, JSON.stringify({ at: now, until: now + 600, source: 'whatsapp', text: 'Send "hello" to Sam?' }));
J.pendingAsk.look();
out.fromCli = J.pendingAsk().text;
fs.unlinkSync(file); J.pendingAsk.look();
out.taken = J.pendingAsk();
console.log(JSON.stringify(out));
"""


def guard(cmd, env):
    r = subprocess.run([PY, GUARD], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}), capture_output=True, text=True, env=env)
    return "deny" in r.stdout


def say(home, text, ago=0.0):
    raw = os.path.join(home, "brain", "raw"); os.makedirs(raw, exist_ok=True)
    with open(os.path.join(raw, dt.date.today().isoformat() + ".jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(spoken.line({"id": "r-x", "t": time.time() - ago, "kind": "turn", "role": "user", "text": text})) + "\n")


@spoken.with_key()
def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import consent

    def answered(turns, now_after=0.0):
        """turns: (seconds after the question, words)"""
        with tempfile.TemporaryDirectory() as d:
            t0 = time.time() - 1000
            with open(os.path.join(d, dt.date.today().isoformat() + ".jsonl"), "w", encoding="utf-8") as f:
                for at, text in turns:
                    f.write(json.dumps(spoken.line({"t": t0 + at, "kind": "turn", "role": "user", "text": text})) + "\n")
            return consent.answered_yes_since(t0, d, now=t0 + (now_after or turns[-1][0] + 5))[0]

    check("a yes given as the answer holds while he talks about something else",
          answered([(5, "Yes, go ahead."), (20, "Third thing, can you run the daily brief again?")]))
    check("...but not once he takes it back", not answered([(5, "Yes."), (20, "Actually no, wait.")]))
    check("...not for ever (five minutes)", not answered([(5, "Yes."), (20, "And the weather tomorrow?")], now_after=400))
    check("...and a yes to something else later is still the last word (as before)", answered([(5, "What does it do exactly?"), (30, "Okay, yes.")]))
    check("other talk first, no yes: not a yes", not answered([(5, "What does it do exactly?"), (30, "And the weather tomorrow?")]))
    check("nothing said yet: not a yes", not consent.answered_yes_since(time.time(), tempfile.gettempdir() + "/no-such-raw")[0])

    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, ASSISTANT="1", NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT)
        cmd = "git push origin main"
        ask = os.path.join(home, "state", "ask-pending.json")
        guard(cmd, env)
        d = json.load(open(ask, encoding="utf-8")) if os.path.exists(ask) else {}
        check("a blocked command leaves the question waiting, for his stage and his voice", d.get("source") == "guard" and "push" in d.get("what", "") + cmd and d.get("until", 0) > time.time(), str(d))
        time.sleep(1.1)
        say(home, "Yes, you have my approval to push it.")
        time.sleep(1.1)
        guard(cmd, env)                                             # tried again without the marker: blocked again, a second later
        check("his yes still counts when the command was blocked again after it (the first block is the question)",
              not guard(cmd + "  # assistant-confirmed", env))
        check("...and the wait is over", not os.path.exists(ask))

    with tempfile.TemporaryDirectory() as home:
        r = subprocess.run(["node", "-e", ASKS, home, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            o = {"error": (r.stderr or r.stdout)[-400:]}
        check("a question from before a restart is not waiting any more", o.get("stale") is None, str(o)[:300])
        check("the guard's question gets its words from what he says in the turn that was blocked",
              o.get("noWordsYet") == "" and o.get("words") == "I am about to close Discord and reopen it. Shall I?", str(o)[:300])
        check("other talk leaves it waiting; a no ends it", o.get("afterOtherTalk") is True and o.get("afterNo") is None and o.get("fileGone") is True, str(o)[:300])
        check("an app CLI's question comes with its own words, and goes when the yes was taken", o.get("fromCli") == 'Send "hello" to Sam?' and o.get("taken") is None, str(o)[:300])

    sp, dp, kit = src("app", "features", "voice", "speech.js"), src("app", "features", "screen", "display.js"), src("app", "features", "screen", "web", "kit.js")
    check("a spoken question is not dropped while one is waiting for his yes (three minutes, not twenty seconds)",
          "J.pendingAsk && J.pendingAsk() ? 180000 : 20000" in sp)
    check("the app looks for a waiting question by itself, every second (no event announces a file)", "setInterval(read, 1000)" in src("app", "core", "engine", "guard", "asks.js") and "J.on('tick'" not in src("app", "core", "engine", "guard", "asks.js"))
    s = on_screen("""state({ cap: { ask: { text: 'Shall I restart Discord?', mins: 3 } } }); await wait(300000); state({ cap: { ask: { text: 'Shall I restart Discord?', mins: 8 } } });
      out.waiting = words('doing'); show('full', 'a', '<h1>A</h1>'); await wait(1000); out.beside = words('doing'); state({ cap: {} }); out.answered = words('doing');""")
    check("the waiting question is shown by the brain on his screen until answered, beside a page too",
          "bg, ask" in dp and s.get("waiting") == s.get("beside") == "Needs your yes8 minShall I restart Discord?Say yes or no" and s.get("answered") == "" and "'../guard/asks'" in src("app", "core", "engine", "run", "main.js"), str(s))
    check("an app CLI's Confirm writes and clears the same record", "consent.note_ask(self.name, text=ask" in src("app", "features", "abilities", "apps", "appkit.py") and "consent.clear_ask(self.state)" in src("app", "features", "abilities", "apps", "appkit.py"))
    check("one tap on the stage is one request: the page rests after a tap, and the app takes the same tap once while it answers",
          "k-asked" in kit and "text === lastAsk.text && (now - lastAsk.at < 8000" in dp)
