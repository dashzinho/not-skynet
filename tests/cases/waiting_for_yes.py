"""24 Nov 2026: "I've told him five times he can restart Discord". Three things lost his yes: he was asked while he was
talking and the question was dropped after 20 s, so he answered a question he never heard; nothing on his screen said
what was waiting; and a yes followed by any other sentence ("...and run the briefing again") no longer counted, while
every retry of the blocked command moved the clock past the yes he had just given. Now: the question waiting for his
yes is one record both askers write (the guard, an app CLI's Confirm), shown on his stage and said by the app; a
yes given as the answer holds for a few minutes of other talk unless he takes it back; a command tried again is the
same question. Also here: one tap on the stage is one request."""
import datetime as dt, json, os, subprocess, sys, tempfile, time

from cases.stage_space import on_screen

import asking, spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ASKS = r"""
const path = require('path'), fs = require('fs'), { EventEmitter } = require('events');
const home = process.argv[1], bus = new EventEmitter(), logs = [];
const said = [], J = { P: { data: (...p) => path.join(home, 'state', ...p), person: () => ({ He: 'He', his: 'his' }) }, log: (m) => logs.push(m), on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), s: {},
  say: (t) => { said.push(t); J.emit('spoken', { text: t }); }, hush: () => {}, sendRequest: () => {}, brain: { logTurn: () => {} } };
fs.mkdirSync(path.join(home, 'state'), { recursive: true });
const file = J.P.data('ask-pending.json');
fs.writeFileSync(file, JSON.stringify({ at: 1, until: 2, source: 'old', text: 'from before the restart' }));
require(path.join(process.argv[2], 'app', 'core', 'engine', 'guard', 'asks.js'))(J);
const out = { stale: J.pendingAsk() };
const now = Date.now() / 1000, me = { trigger: 'key' };
(async () => {
  fs.writeFileSync(file, JSON.stringify({ at: now, until: now + 900, source: 'guard', what: 'delete files', text: 'Delete letters for good?' }));
  await new Promise((r) => setTimeout(r, 1500));
  out.byItself = [said.slice(), J.pendingAsk() && J.pendingAsk().text];
  out.other = [J.asking.hear('What time is it?', me), !!J.pendingAsk()];
  out.no = [J.asking.hear('No, leave it.', me), J.pendingAsk(), fs.existsSync(file)];
  fs.writeFileSync(file, JSON.stringify({ at: now + 1, until: now + 600, source: 'letters', text: 'Send "hello" to Sam?' }));
  J.pendingAsk.look();
  out.fromCli = J.pendingAsk().text;
  fs.unlinkSync(file); J.pendingAsk.look();
  out.taken = J.pendingAsk();
  console.log(JSON.stringify(out)); process.exit();
})();
"""


@spoken.with_key()
def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import consent

    def answered(turns, now_after=0.0, job=False):
        """turns: (seconds after the question, words[, "yes" where they answered it])"""
        with tempfile.TemporaryDirectory() as d:
            state, raw, t0 = os.path.join(d, "state"), os.path.join(d, "raw"), time.time()
            os.makedirs(state); os.makedirs(raw)
            acts = [{"kind": "uninstall", "target": "kestrel", **({"job": True} if job else {})}]
            consent.note_ask("guard", state=state, key="k", acts=acts)
            for at, text, *how in turns:
                if how:
                    spoken.answer(state, raw, text, how[0], t=t0 + at)
                else:
                    with open(os.path.join(raw, dt.date.fromtimestamp(t0).isoformat() + ".jsonl"), "a", encoding="utf-8") as f:
                        f.write(json.dumps(spoken.line({"t": round(t0 + at), "kind": "turn", "role": "user", "text": text})) + "\n")
            return consent.given("k", acts, now=t0 + (now_after or turns[-1][0] + 5), raw_dir=raw, state=state) is not None

    yes = (5, "Yes, go ahead.", "yes")
    check("a yes given as the answer holds while he talks about something else", answered([yes, (20, "Third thing, can you run the daily brief again?")]))
    check("...but not once he takes it back", not answered([yes, (20, "Actually no, wait.")]))
    check("...not for ever: ten minutes, and an hour for a whole job", answered([yes], now_after=500) and not answered([yes], now_after=700) and answered([yes], now_after=3000, job=True) and not answered([yes], now_after=3700, job=True))
    check("...and other talk before it takes nothing from it", answered([(5, "What does it do exactly?"), (30, "Okay, yes.", "yes")]))
    check("other talk, no yes: not a yes; nor one that was not heard as the answer to it", not answered([(5, "What does it do exactly?"), (30, "And the weather tomorrow?")]) and not answered([(5, "Okay, yes.")]))
    check("nothing said yet: not a yes", not consent.answered_yes_since(time.time(), tempfile.gettempdir() + "/no-such-raw", mine=lambda k: True)[0])

    with asking.App() as app:
        cmd, ask = "git push origin main", lambda: consent.waiting(os.path.join(app.home, "state"))
        app.guard(cmd)
        d = ask() or {}
        check("a blocked command leaves the question waiting, for his stage and his voice", d.get("source") == "guard" and "push" in d.get("text", "").lower() and d.get("shown") == cmd and d.get("until", 0) > time.time(), str(d))
        again = app.guard(cmd)                                      # tried again before he answered: a second later
        check("tried again, it is the same question", again != "" and (ask() or {}).get("at") == d.get("at"))
        app.hear("Yes, you have my approval to push it.", score=0.6)
        check("his yes counts, and the wait is over", app.guard(cmd) == "" and ask() is None)

    with tempfile.TemporaryDirectory() as home:
        r = subprocess.run(["node", "-e", ASKS, home, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            o = {"error": (r.stderr or r.stdout)[-400:]}
        check("a question from before a restart is not waiting any more", "stale" in o and o["stale"] is None, str(o)[:300])
        check("the app finds a waiting question by itself (no event announces a file) and says it, once, in its own words",
              o.get("byItself") == [["Delete letters for good?"], "Delete letters for good?"], str(o)[:300])
        check("other talk leaves it waiting; a no ends it", o.get("other") == [False, True] and o.get("no") == [True, None, False], str(o)[:300])
        check("an app CLI's question comes with its own words, and goes when the yes was taken", o.get("fromCli") == 'Send "hello" to Sam?' and o.get("taken") is None, str(o)[:300])

    sp, dp, kit = src("app", "features", "voice", "speech.js"), src("app", "features", "screen", "display.js"), src("app", "features", "screen", "web", "kit.js")
    check("a spoken question is not dropped while one is waiting for his yes (three minutes, not twenty seconds)",
          "J.pendingAsk && J.pendingAsk() ? 180000 : 20000" in sp)
    s = on_screen("""state({ cap: { ask: { text: 'Shall I restart Discord?', mins: 3 } } }); await wait(300000); state({ cap: { ask: { text: 'Shall I restart Discord?', mins: 8 } } });
      out.waiting = words('doing'); show('full', 'a', '<h1>A</h1>'); await wait(1000); out.beside = words('doing'); state({ cap: {} }); out.answered = words('doing');""")
    check("the waiting question is shown by the brain on his screen until answered, beside a page too",
          "bg, ask" in dp and s.get("waiting") == s.get("beside") == "Needs your yes8 minShall I restart Discord?Say yes or no" and s.get("answered") == "" and "'../guard/asks'" in src("app", "core", "engine", "run", "main.js"), str(s))
    check("an app CLI's Confirm writes and clears the same record", "consent.note_ask(self.name, text=ask" in src("app", "features", "abilities", "apps", "appkit.py") and "consent.clear_ask(self.state)" in src("app", "features", "abilities", "apps", "appkit.py"))
    check("one tap on the stage is one request: the page rests after a tap, and the app takes the same tap once while it answers",
          "k-asked" in kit and "text === lastAsk.text && (now - lastAsk.at < 8000" in dp)
