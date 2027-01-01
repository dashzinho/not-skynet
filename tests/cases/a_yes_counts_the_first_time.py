"""25 Dec 2026: "his questions don't work the first time". He asked for a yes, the person said it, it was lost, and
they had to ask all over again. Since 30 Dec the app asks and hears the answer itself (engine/guard/asks.js; what a yes
is and whose: whose_yes_and_to_what.py). Here with the real requests.js behind it, as the ear hands words on:
  - only words passed on as a request count as "they moved on": not his own echo, nor a fragment said while he works;
  - a yes that is his own voice coming back is asked again, twice at most, and never written or sent;
  - a plain yes said while his turn is still open counts, but only to a question that was said: not to one kept back
    while they talk, waiting for the end of the turn, or put in the very moment they spoke;
  - the listening for an answer opens whenever a question waits, whatever his last sentence ended in."""
import importlib.util, json, os, subprocess, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# the real requests.js and asks.js (only_a_spoken_yes.py has the world around them)
JS = r"""
(async () => {
  const QUESTION = 'Empty the shed list, all nine entries?';
  const ECHO = 'Okay, empty the list.', SAID = 'Okay, empty the list. It has nine entries.';
  const now = () => Date.now() / 1000;
  const file = P.data('ask-pending.json'), tool = P.data('shed-pending.json');
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const mk = () => {
    const c = world(), say = c.J.say;
    c.J.recentSaid = () => [SAID];
    // (as voice/speech.js: a line kept back while they talk is not 'spoken')
    c.J.say = (t) => { if (c.held) return true; say(t); c.J.emit('spoken', { text: t }); return true; };
    require(path.join(root, 'app/core/engine/guard/asks.js'))(c.J);
    c.write = (o) => { fs.writeFileSync(file, JSON.stringify({ at: now(), until: now() + 900, h: '0123456789abcdef', source: 'shed', key: 'empty', text: QUESTION, acts: [{ kind: 'run', target: '' }], ...o })); fs.writeFileSync(tool, '{}'); };
    c.ask = (o) => { c.write(o); c.J.pendingAsk.look(); };
    // (as ears/ear.js does: the answer to the question goes no further, anything else is handed on)
    c.hear = (text, v = {}) => { if (c.J.asking.hear(text, { score: 0.6, bar: 0.45, enrolled: true, trigger: 'followup', after: 5, ...v })) return; c.J.emit('heard', text); c.J.submit(text, { trigger: 'followup', voice: v.score || 0.6, after: v.after || 5 }); };
    c.busy = (on) => { c.J.s.thinking = on; c.J.s.turnOpen = on; c.J.s.turnOpenAt = Date.now(); c.J.s.lastSubmit = on ? Date.now() : 0; };
    c.waits = () => !!c.J.pendingAsk() && fs.existsSync(file) && fs.existsSync(tool);
    return c;
  };
  const out = {};

  // 1. words that never reached the mind do not end the wait; two requests do
  let c = mk();
  c.ask();
  { const e = mk(); e.busy(true); e.ask(); e.hear('Yes, empty the shed list.', { score: 0.7 }); out.early = e.waits(); }
  { const d = mk(); d.busy(true); d.ask(); const n = [d.said.length]; d.busy(false); d.J.emit('turn:end'); n.push(d.said.length); d.J.emit('ear:unheard'); d.J.emit('ear:unheard'); d.J.emit('ear:unheard');
    d.hear('Yes.', { score: 0.55, after: 0.9 }); out.retried = d.waits();
    out.last = [n, d.said.slice(-2), d.said.length]; }
  c.ask();
  c.busy(true); c.hear('mm, the'); c.hear('hmm right'); c.hear('nine entries', { score: 0.3, after: 0.4 }); c.busy(false);
  out.unheard = { waits: c.waits(), sent: c.sent.length, mine: c.mine().length };
  c.hear('what is the weather like in Lisbon'); c.busy(false);
  out.one = c.waits();
  c.hear('and how long is the drive to Porto'); c.busy(false);
  out.two = { waits: !!c.J.pendingAsk(), file: fs.existsSync(file), tool: fs.existsSync(tool), told: /waiting for their yes is gone/.test(c.sent[c.sent.length - 1]) };
  // ...and so do two things the app took itself (a local action, an order to the overview): they were said to him
  c = mk(); c.ask();
  c.J.explore = { hear: (t) => /^next$/i.test(t), active: () => false, claim: () => null, follow: () => {} };
  out.local = !!c.J.L.localIntent('volume down');
  c.hear('volume down');
  out.appOne = c.waits();
  c.hear('next');
  out.appTwo = { waits: !!c.J.pendingAsk(), tool: fs.existsSync(tool) };

  // 2. his own voice coming back as a yes
  c = mk(); c.ask();
  const n = c.said.length; for (let i = 0; i < 3; i++) c.hear(ECHO, { score: 0.5, after: 0.4 });
  out.echo = { again: c.said.length - n, sent: c.sent.length, mine: c.mine().length, waits: c.waits() };

  // 3. a plain yes while his turn is still open
  const open = async (o = {}) => {
    const c = mk();
    c.busy(true);
    if (o.held) c.held = 1;
    if (!o.none) c.ask({ at: now() - 7, ...o.ask });      // (a turn that goes on is waited for six seconds)
    await sleep(15);
    if (o.before) o.before(c);
    const words = o.words || 'yes';
    if (o.tapped) { c.J.s.viaTap = Date.now(); c.J.submit(words); } else c.hear(words);
    await sleep(30);
    const r = { mine: c.mine().map((e) => [e.text, e.via || '']), sent: c.sent.slice(), waits: !!c.J.pendingAsk() };
    try { fs.unlinkSync(file); } catch {}
    return r;
  };
  out.yes = await open();
  out.two_words = await open({ words: 'Okay, yes.' });
  out.held = await open({ held: true });
  out.after = await open({ ask: { after: 'turn' } });
  out.another = await open({ before: (c) => { c.write({ at: now(), key: 'other', text: 'Empty the cellar list?' }); } });
  out.first = await open({ none: true, before: (c) => c.write() });
  out.none = await open({ none: true });
  out.tapped = await open({ tapped: true });
  out.fragment = await open({ words: 'mm, the' });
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
  if (name === 'r') { J.openTalk = () => told.push('open talk'); proc.stdout.emit('data', '{"e":"ready"}\n'); J.say(last, { interrupt: false, forThem: true }); }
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
  reminder: after('r', 'Just a reminder: water the ferns.', false, false),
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
        check("a yes said before the question was spoken is none, also when it names the act", o["early"] is True, str(o["early"]))
        check("a short yes after he asked again is not taken for his own echo", o["retried"] is False, str(o["retried"]))
        check("his question is the last thing of its turn, and something short he could not make out has it asked again, twice at most", o["last"][0] == [0, 1] and o["last"][1] == ["Sorry, I didn't catch that. Empty the shed list, all nine entries?"] * 2 and o["last"][2] == 3, str(o["last"]))
        x = o["unheard"]
        check("his echo and two fragments while he works: nothing reached the mind, and the question still waits, what was prepared with it",
              x == {"waits": True, "sent": 0, "mine": 0}, str(x))
        check("one request about something else: it still waits", o["one"] is True, str(o["one"]))
        x = o["two"]
        check("a second one: withdrawn, with what was prepared, and the mind is told with that request", x == {"waits": False, "file": False, "tool": False, "told": True}, str(x))
        check("two things the app took itself: withdrawn too, with what was prepared", o["local"] is True and o["appOne"] is True and o["appTwo"] == {"waits": False, "tool": False}, str([o["local"], o["appOne"], o["appTwo"]]))
        x = o["echo"]
        check("a yes that is his own voice coming back: asked again twice, then for a press on the card; nothing sent or written, and the question still waits", x == {"again": 3, "sent": 0, "mine": 0, "waits": True}, str(x))
        for k, words in (("yes", "yes"), ("two_words", "Okay, yes.")):
            x = o[k]
            check(f"\"{words}\" while his turn is still open, to a question that was said: written as the answer to it, and it reaches the mind",
                  len(x["mine"]) == 1 and x["mine"][0][0].startswith("[yes ") and x["mine"][0][0].endswith("] " + words) and not x["mine"][0][1] and len(x["sent"]) == 1 and "said yes to: Empty the shed list" in x["sent"][0] and not x["waits"], str(x))
        for k, why in (("held", "the question is kept back while they talk"), ("after", "the question waits for the end of the turn"), ("another", "another question took its place a moment ago, not yet heard by them"),
                       ("first", "the question was put in the very moment they spoke"), ("none", "no question waits"), ("tapped", "tapped, not said"), ("fragment", "not a yes"), ("not_plain", "not a plain yes")):
            x = o[k]
            check(f"{why}: no yes is written or sent, and the question stays", x["mine"] == [] and x["sent"] == [] and x["waits"] is (k != "none"), str(x))

    with tempfile.TemporaryDirectory() as td:
        w = node(WINDOW, ROOT, td)
    check("the voice runs", "error" not in w, str(w.get("error")))
    if "error" not in w:
        x = w["waiting"]
        check("a question waits and his last sentence is no question: the twenty seconds for an answer open all the same", x["told"].count("listen 20") == 1 and x["asked"] == 1, str(x))
        check("a line said while they talk is kept back and counted as such, with no word that it was said", x.get("kept") == [1, 0], str(x.get("kept")))
        check("nothing waits and it was no question: no listening (as before)", not [t for t in w["nothing"]["told"] if t.startswith("listen")] and w["nothing"]["asked"] == 0, str(w["nothing"]))
        check("...the short one, with follow-up on (as before)", [t for t in w["follow"]["told"] if t.startswith("listen")] == ["listen"], str(w["follow"]))
        x = w["reminder"]
        check("a reminder of theirs is answered like a question (\"five more minutes\"): the conversation is open, then the listening for an answer", [t for t in x["told"] if t in ("open talk", "listen 20")] == ["open talk", "listen 20"] and x["asked"] == 1, str(x))
        check("a question of his own: twenty seconds (as before)", w["question"]["told"].count("listen 20") == 1 and w["question"]["asked"] == 1, str(w["question"]))
