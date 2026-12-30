"""25 Dec 2026: "his questions don't work the first time". He asked for a yes, the person said it, it was lost, and
they had to ask all over again. Four ways it went, beside the echo after a silence (a_yes_after_a_silence.py):
  - the question was withdrawn as "he moved on to something else" on words that never reached the mind: the count
    was fed the moment anything was heard, so his own echo, a fragment said while he worked and "uh huh" each
    counted as something else. Now only words passed on as a request count (a no still ends the wait at once);
  - the twenty seconds of listening for an answer opened only when his last sentence ended in "?": "I am about to
    empty the list." with a question waiting opened nothing. Now they open whenever a question waits;
  - words taken out whole as his echo while a question waited were dropped without a word. Now he asks once, for
    that question, to hear it again (not after words said over him or while he speaks: those are his own);
  - a plain "yes" said while his turn was still open was dropped unwritten, as any fragment is. Now it is written
    as their words are and handed on, but only for a question that waits and that he has said to its end.
What stays: his own voice is never a yes, a tapped yes is no spoken one, and nothing here decides whether a yes
counts (engine/guard/consent.py and the guard do, from the record)."""
import datetime as dt
import importlib.util, json, os, subprocess, sys, tempfile

import spoken

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# the real requests.js and asks.js (only_a_spoken_yes.py has the world around them)
JS = r"""
(async () => {
  const QUESTION = 'Emptying the shed list removes all nine entries, so that needs a yes: shall I empty it?';
  const ECHO = 'So that needs a yes: shall I empty it?';
  const EARLY = 'Right, I will empty the shed list now.';
  const now = () => Date.now() / 1000;
  const file = P.data('ask-pending.json'), tool = P.data('shed-pending.json');
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const mk = () => {
    const c = world();
    c.ended = 0; c.J.speechEndedAt = () => c.ended; c.J.recentSaid = () => [QUESTION];
    require(path.join(root, 'app/core/engine/guard/asks.js'))(c.J);
    c.held = 0; c.J.heldSpeech = () => c.held;
    c.write = (at, what) => { fs.writeFileSync(file, JSON.stringify({ at, until: at + 900, source: 'guard', what: what || 'empty a list', text: QUESTION })); fs.writeFileSync(tool, '{}'); };
    c.ask = (at, what) => { c.write(at, what); c.J.pendingAsk.look(); };
    // a line of the mind's reply, and a line of the app's own, as the voice takes them (voice/speech.js: 'spoken')
    c.reply = (t) => { c.J.emit('reply', { text: t, final: false }); c.J.say(t); c.J.emit('spoken', { text: t }); };
    c.line = (t) => { c.J.say(t); c.J.emit('spoken', { text: t }); };
    // (the guard notes the question, then he says it to its end)
    c.asked = (what) => { c.ask(now() - 0.05, what); c.reply(QUESTION); c.ended = Date.now() + 1; };
    // (as the ear does: heard by all, then handed on)
    c.hear = (text, opts) => { c.J.emit('heard', text); c.J.submit(text, { trigger: 'followup', voice: 0.3, ...opts }); };
    c.busy = (on) => { c.J.s.thinking = on; c.J.s.turnOpen = on; c.J.s.turnOpenAt = Date.now(); c.J.s.lastSubmit = on ? Date.now() : 0; };
    c.waits = () => !!c.J.pendingAsk() && fs.existsSync(file) && fs.existsSync(tool);
    c.lines = () => c.said.filter((t) => t !== QUESTION && t !== EARLY);
    return c;
  };
  const out = {};

  // 1. words that never reached the mind do not end the wait; two requests that are no yes do, as before
  let c = mk();
  c.ask(now());
  c.hear(ECHO); c.hear(ECHO);
  c.busy(true); c.hear('uh huh'); c.hear('hmm right'); c.hear('mhm'); c.busy(false);
  out.unheard = { waits: c.waits(), sent: c.sent.length, mine: c.mine().length };
  c.hear('what is the weather like in Lisbon'); c.busy(false);
  out.one = c.waits();
  c.hear('and how long is the drive to Porto'); c.busy(false);
  out.two = { waits: !!c.J.pendingAsk(), file: fs.existsSync(file), tool: fs.existsSync(tool), why: c.logs.some((l) => /he moved on to something else/.test(l)), told: /waiting for their yes is gone/.test(c.sent[c.sent.length - 1]) };
  // ...and so do two things the app took itself (a local action, an order to the overview): they were said to him
  c = mk(); c.ask(now());
  c.J.explore = { hear: (t) => /^next$/i.test(t), active: () => false, claim: () => null, follow: () => {} };
  out.local = !!c.J.L.localIntent('volume down');
  c.hear('volume down');
  out.appOne = c.waits();
  c.hear('next');
  out.appTwo = { waits: !!c.J.pendingAsk(), tool: fs.existsSync(tool) };
  // ...but not a yes to an offer of the app's, whose words go on in place of theirs
  c = mk(); c.ask(now());
  c.hear('what is the weather like in Lisbon'); c.busy(false);
  c.J.offer('Shall we go through the garden notes now', 60000);
  c.hear('yes'); c.busy(false);
  out.offerYes = c.waits();
  // ...and a no ends it at once, heard is enough
  c = mk(); c.ask(now());
  c.J.emit('heard', 'No, leave the list alone.');
  out.no = { waits: !!c.J.pendingAsk(), tool: fs.existsSync(tool) };

  // 3. his words taken out whole while a question waits: he asks once to hear it again
  c = mk(); c.asked();
  c.hear(ECHO);
  out.again = { said: c.lines(), sent: c.sent.length, mine: c.mine().length };
  c.hear(ECHO);
  out.againOnce = c.lines().length;
  await sleep(5); c.asked(); c.hear(ECHO);                         // (the same command, held once more)
  out.sameAgain = c.lines().length;
  await sleep(5); c.asked('empty another list'); c.hear(ECHO);
  out.nextQuestion = c.lines().length;
  c = mk(); c.hear(ECHO);
  out.nothingWaits = c.lines();
  c = mk(); c.asked(); c.hear(ECHO, { trigger: 'barge', barge: true });
  out.overHim = c.lines();
  c = mk(); c.asked(); c.speaking = true; c.hear(ECHO);
  out.whileHeSpeaks = c.lines();
  // the question is noted and not yet said: what he was saying before it came back, and he asks for nothing
  c = mk(); c.reply(EARLY); await sleep(5); c.ask(now()); await sleep(5); c.ended = Date.now(); c.hear(ECHO);
  out.notAskedYet = c.lines();
  c = mk(); c.asked(); c.J.submit('');                             // (nothing said: typed or posted)
  out.notSaid = c.lines();

  // 4. a plain yes while his turn is still open
  // (as it goes: the guard notes the question, he says it to its end, they answer)
  const open = async (o = {}) => {
    const c = mk();
    if (o.early) { c.reply(EARLY); await sleep(15); }             // (the sentence before the command, still being said)
    c.at = now();
    if (!o.none) c.ask(c.at);
    await sleep(15);
    if (!o.early) c.reply(QUESTION);
    if (o.after) o.after(c);
    await sleep(15);
    c.ended = Date.now();
    await sleep(15);
    c.busy(true);
    if (o.before) o.before(c);
    const n = c.sent.length;
    if (o.tapped) { c.J.s.viaTap = Date.now(); c.J.emit('heard', o.words || 'yes'); c.J.submit(o.words || 'yes'); }
    else c.hear(o.words || 'yes', { voice: 0.8 });
    await sleep(30);
    return { at: c.at, rec: c.rec, mine: c.mine().map((e) => [e.text, e.via || '']), sent: c.sent.slice(n), waits: !!c.J.pendingAsk() };
  };
  out.yes = await open();
  out.two_words = await open({ words: 'Okay, yes.' });
  out.speaking = await open({ before: (c) => { c.speaking = true; } });
  out.unfinished = await open({ before: (c) => { c.ended = c.at * 1000 - 5000; } });   // (he last fell silent before the question was noted)
  out.more_coming = await open({ before: (c) => { c.lastSay = c.ended + 1; } });       // (a line of his is on its way out)
  out.not_asked = await open({ early: true });                                          // (noted, and he has not said it yet)
  out.held = await open({ early: true, after: (c) => { c.J.emit('reply', { text: QUESTION, final: false }); c.held = 1; } });   // (said into their talking: kept, not said)
  out.wait_line = await open({ early: true, after: (c) => { c.line('Still on it.'); } });
  out.waiting = await open({ before: (c) => { c.held = 1; } });                         // (said, and one more line is kept back)
  out.another = await open({ before: (c) => { c.write(now(), 'empty another list'); } });   // (a second command was held a moment ago, and its question is not said)
  out.none = await open({ none: true });
  out.tapped = await open({ tapped: true });
  out.fragment = await open({ words: 'uh huh' });
  out.not_plain = await open({ words: 'yes maybe' });
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""

# the voice: when the listening for an answer opens after he falls silent
WINDOW = r"""
const path = require('path'), fs = require('fs'), { EventEmitter } = require('events');
const root = process.argv[1], tmp = process.argv[2];
let proc = null;
require('child_process').spawn = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.stdin = { write: () => true }; proc = p; return p; };
function after(name, last, waiting, follow) {
  const dir = path.join(tmp, name), bus = new EventEmitter(), told = [], got = { asked: 0 };
  fs.mkdirSync(dir);
  fs.writeFileSync(path.join(dir, 'say.txt'), last);
  const J = { L: { pace: () => 1, stockPhrases: () => [] }, settings: { follow }, log: () => {},
    P: { data: (...p) => path.join(dir, ...p), STATE: dir, CONFIG: dir, PY: 'python', VOICE: dir, profile: () => ({}) },
    on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), onMessage: () => {}, route: () => {}, healer: { note: () => {}, incident: () => {}, resting: () => 0 },
    s: { earState: 'standby', lastOut: 0, thinking: false, lastSubmit: Date.now() }, clients: new Set(), bootAt: Date.now() - 60e3, tellEar: (c) => told.push(c), hasMain: () => false, send: () => {},
    pendingAsk: () => (waiting ? { text: 'x' } : null) };
  require(path.join(root, 'app', 'features', 'voice', 'speech.js'))(J);
  J.on('asked', () => { got.asked += 1; });
  J.startTts();
  // a line said into their talking is kept back, and no 'spoken' tells of it
  if (name === 'a') {
    let spoken = 0;
    J.on('spoken', () => { spoken += 1; });
    J.s.earState = 'listening'; J.say('The shed list has nine entries.'); J.s.earState = 'standby';
    got.kept = [J.heldSpeech(), spoken];
  }
  const mine = proc;
  mine.stdout.emit('data', '{"e":"speaking","on":true}\n');
  setTimeout(() => mine.stdout.emit('data', '{"e":"speaking","on":false}\n'), 300);
  got.told = told;
  return got;
}
const out = {
  waiting: after('a', 'I am about to empty the shed list.', true, false),
  nothing: after('b', 'I am about to empty the shed list.', false, false),
  follow: after('c', 'I am about to empty the shed list.', false, true),
  question: after('d', 'Shall I empty the shed list?', false, false),
};
setTimeout(() => { console.log(JSON.stringify(out)); process.exit(0); }, 2200);
"""


def node(js, *args, env=None):
    r = subprocess.run(["node", "-e", js, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120, env=env)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stdout + r.stderr)[-600:]}


def load(name):
    spec = importlib.util.spec_from_file_location("a_yes_counts_the_first_time_" + name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-first-time-")
    env = {k: v for k, v in os.environ.items() if k not in ("NOTSKYNET_SIGN_PUB", "NOTSKYNET_UNATTENDED")}
    o = node(load("only_a_spoken_yes").JS.split("const FLIGHTS")[0] + JS, ROOT, env={**env, "NOTSKYNET_HOME": home})
    check("the requests run", "error" not in o, str(o.get("error")))
    if "error" not in o:
        x = o["unheard"]
        check("his echo twice and three fragments while he works: nothing reached the mind, and the question still waits, what was prepared with it",
              x == {"waits": True, "sent": 0, "mine": 0}, str(x))
        check("one request about something else: it still waits (as before)", o["one"] is True, str(o["one"]))
        x = o["two"]
        check("a second one that is no yes: withdrawn, with what was prepared, and the mind is told with that request (as before)",
              x == {"waits": False, "file": False, "tool": False, "why": True, "told": True}, str(x))
        check("two things the app took itself, neither a yes: withdrawn too, with what was prepared (as before)",
              o["local"] is True and o["appOne"] is True and o["appTwo"] == {"waits": False, "tool": False}, str([o["local"], o["appOne"], o["appTwo"]]))
        check("a yes to an offer of the app's is their yes, not the offer's words: it withdraws nothing (as before)", o["offerYes"] is True, str(o["offerYes"]))
        check("a no ends the wait the moment it is heard (as before)", o["no"] == {"waits": False, "tool": False}, str(o["no"]))

        x = o["again"]
        check("words taken out whole as his echo while a question waits: he asks to hear it again, and nothing is sent or written",
              len(x["said"]) == 1 and "once more" in x["said"][0] and "?" not in x["said"][0] and x["sent"] == 0 and x["mine"] == 0, str(x))
        check("...once for that question", o["againOnce"] == 1, str(o["againOnce"]))
        check("...also when the same command is held once more", o["sameAgain"] == 1, str(o["sameAgain"]))
        check("...and once more for the next one", o["nextQuestion"] == 2, str(o["nextQuestion"]))
        check("the question is noted but he has not said it yet, or nothing was said at all: he asks for nothing", o["notAskedYet"] == [] and o["notSaid"] == [], str([o["notAskedYet"], o["notSaid"]]))
        check("no question waits: dropped without a word, as before", o["nothingWaits"] == [], str(o["nothingWaits"]))
        check("said over him, or while he speaks: his own voice, and he does not ask for it again", o["overHim"] == [] and o["whileHeSpeaks"] == [], str([o["overHim"], o["whileHeSpeaks"]]))

        sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
        import consent
        own = os.path.join(home, "state")

        def raw(rec):
            d = tempfile.mkdtemp(prefix="assistant-raw-")
            with open(os.path.join(d, f"{dt.date.today().isoformat()}.jsonl"), "w", encoding="utf-8") as fh:
                for e in rec:
                    fh.write(json.dumps(spoken.line(e)) + "\n")
            return d

        with spoken.with_key():
            for k, words in (("yes", "yes"), ("two_words", "Okay, yes.")):
                x = o[k]
                check(f"\"{words}\" while his turn is still open, to a question he has said to its end: written as their words, as said",
                      x["mine"] == [[words, ""]], str(x["mine"]))
                check("...and it reaches the mind, as the answer to that question only",
                      len(x["sent"]) == 1 and x["sent"][0].startswith("[") and words.strip(".") in x["sent"][0] and "question" in x["sent"][0] and x["waits"], str(x["sent"]))
                got = consent.answered_yes_since(x["at"], raw(x["rec"]), state=own)
                check("...where the guard finds it", got[0] is True, str(got))
            for k, why in (("speaking", "he is still speaking"), ("unfinished", "he has not said the question since it was noted"), ("more_coming", "a line of his is still to come"),
                           ("not_asked", "the sentence before the command ended after it was noted, the question is not said yet"), ("held", "the question is kept back while they talk"),
                           ("wait_line", "only a line of the app's own was said since"), ("waiting", "a line is still kept back"), ("another", "another command was held since, its question not said"),
                           ("none", "no question waits"), ("tapped", "tapped, not said"), ("fragment", "not a yes"), ("not_plain", "not a plain yes")):
                x = o[k]
                check(f"{why}: dropped unwritten, as before", x["mine"] == [] and x["sent"] == [], str([x["mine"], x["sent"]]))
                check("...so there is no yes in the record", consent.answered_yes_since(x["at"], raw(x["rec"]), state=own)[0] is False, k)

    with tempfile.TemporaryDirectory() as td:
        w = node(WINDOW, ROOT, td)
    check("the voice runs", "error" not in w, str(w.get("error")))
    if "error" not in w:
        x = w["waiting"]
        check("a question waits and his last sentence is no question: the twenty seconds for an answer open all the same", x["told"].count("listen 20") == 1 and x["asked"] == 1, str(x))
        check("a line said while they talk is kept back and counted as such, with no word that it was said", x.get("kept") == [1, 0], str(x.get("kept")))
        check("nothing waits and it was no question: no listening (as before)", not [t for t in w["nothing"]["told"] if t.startswith("listen")] and w["nothing"]["asked"] == 0, str(w["nothing"]))
        check("...the short one, with follow-up on (as before)", [t for t in w["follow"]["told"] if t.startswith("listen")] == ["listen"], str(w["follow"]))
        check("a question of his own: twenty seconds (as before)", w["question"]["told"].count("listen 20") == 1 and w["question"]["asked"] == 1, str(w["question"]))
