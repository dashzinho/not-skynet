"""26 Dec 2026, a week of his own logs: "His messages are very confusing." Within a second of a request the first
word (mind/front.js) said the thing was being opened, closed or started "now"; what followed was a question for their
yes, a "Did you say ...?", a failure, or nothing for half a minute. Of 90 first words in the week 41 said "now", more
than twenty named the action itself, nine came in an exchange where a question waited for their yes, four on words
heard unclearly and 31 after a line of his own that had ended in a question. The small model that writes it knows
none of that: it is asked for every request of three words or more, and its line was only refused for "done", "sent"
and the risky verbs. Now, with the real front.js and replies.js and a session of the test's own:
  - nothing is asked of it, and nothing said, while a question waits for their yes (read at that moment), when what
    they said answers a question he asked in the last minute, or when their words were heard unclearly;
  - a line that says the action itself is refused: only looking, checking and getting ready are said;
  - a sentence of the mind's that only announces ("Putting the list up now."), written before a tool right after the
    first word, is the same thing twice and is left out: in narration only, never in an answer."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1];
// the small session, replaced before front.js asks for it: nothing is started
let reply = 'Checking the garden lights.'; const asked = [];
class StreamSession {
  constructor(h) { this.h = h; this.busy = false; }
  start() {} stop() {} alive() { return true; }
  send(text) { asked.push(text); setTimeout(() => this.h.onEvent({ k: 'text', final: true, text: reply }), 20); return true; }
}
const put = (file, exports) => { const id = require.resolve(file); require.cache[id] = { id, filename: id, loaded: true, exports }; };
put(path.join(root, 'app', 'features', 'models', 'claude-code', 'stream.js'), { StreamSession });
put(path.join(root, 'app', 'features', 'models', 'claude-code', 'index.js'), { findClaude: () => 'x', mini: () => ({ id: 'claude:haiku', model: 'haiku', exe: 'x' }) });
const bus = new EventEmitter(), said = [], logs = [], told = [];
const st = { ask: null, looked: 0, end: '', ended: 0, speaking: false };
const J = { settings: {}, on: (e, f) => bus.on(e, f), emit: (e, a) => bus.emit(e, a), log: (m) => logs.push(String(m)), say: (t) => { said.push(t); },
  brain: { recentTurns: () => [] }, ear: { unsure: null },
  pendingAsk: Object.assign(() => st.ask, { look: () => { st.looked++; } }),
  isSpeaking: () => st.speaking, speechEndedAt: () => st.ended, lastSpokenEnd: () => st.end };
const F = require(path.join(root, 'app', 'core', 'mind', 'front.js'));
F(J);
bus.on('front:said', (m) => told.push(m));
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const Q = 'Are the garden lights still on outside?';
async function go(set, text = Q) {
  Object.assign(st, { ask: null, looked: 0, end: '', ended: 0, speaking: false }); J.ear.unsure = null; reply = 'Checking the garden lights.';
  bus.emit('turn:end');
  if (set) set();
  const n = said.length, t = told.length, a = asked.length, l = logs.length;
  const ret = J.front.bridge(text, Date.now(), () => true, () => {});
  bus.emit('request', { text });                                   // (the request goes on its way: mind/requests.js)
  await wait(70);
  return { said: said.slice(n), told: told.slice(t), asked: asked.length - a, ret: ret !== false, looked: st.looked, logs: logs.slice(l) };
}
(async () => {
  const out = {};
  out.plain = await go();
  out.waiting = await go(() => { st.ask = { text: '', what: 'switch the lights off', source: 'guard', at: Date.now() / 1000 }; });
  out.answer = await go(() => { st.end = 'Shall I switch the ones by the gate off as well?'; st.ended = Date.now() - 4000; }, 'only the ones by the shed please');
  out.somethingNew = await go(() => { st.end = 'Shall I switch the ones by the gate off as well?'; st.ended = Date.now() - 4000; }, 'okay, can you show me the garden plan');
  out.why = await go(() => { st.end = 'Shall I switch the ones by the gate off as well?'; st.ended = Date.now() - 4000; }, 'why that');
  out.oldQuestion = await go(() => { st.end = 'Shall I switch the ones by the gate off as well?'; st.ended = Date.now() - 90e3; });
  out.statement = await go(() => { st.end = 'The ones by the gate are off.'; st.ended = Date.now() - 4000; });
  out.unclear = await go(() => { J.ear.unsure = { text: Q, at: Date.now(), sure: -0.8 }; });
  out.unclearOld = await go(() => { J.ear.unsure = { text: Q, at: Date.now() - 20e3, sure: -0.8 }; });
  out.unclearOther = await go(() => { J.ear.unsure = { text: 'something said before this', at: Date.now(), sure: -0.8 }; });
  out.action = await go(() => { reply = 'Switching the garden lights off now.'; }, 'switch the garden lights off please');
  // his words so far, in a pause: not asked for either while a question waits
  st.ask = { text: '', what: 'x', source: 'guard', at: Date.now() / 1000 };
  let a = asked.length; J.front.prepare('switch the garden lights off please'); await wait(40); out.prepareWaiting = asked.length - a;
  st.ask = null;
  a = asked.length; J.front.prepare('switch the garden lights off please'); await wait(40); out.preparePlain = asked.length - a;
  // ---- what a line may say ----
  out.kept = ["Checking tomorrow's calendar.", 'Let me look at that build.', 'Getting that ready.', 'Getting the playlist ready now.', 'Pulling up the notes.', 'Having a look.',
    'Looking for the receipt now.', 'Searching the web.', "I'll take a look.", 'Working out the totals.', 'A verificar o calendário.', 'Je regarde le calendrier.', 'Ich schaue kurz nach.']
    .map((x) => [x, F.line(x)]);
  out.refused = ['Opening the editor now.', 'Starting the music.', 'Closing the window.', 'Playing it now.', 'Switching the dock over.', 'Typing that in now.', 'Saving the note.',
    'Getting the music going.', 'Applying the change now.', 'Launching the game.', 'Fechando a janela agora.', 'A tocar a música.', 'On it.']
    .map((x) => [x, F.line(x)]);
  // ---- the same thing twice ----
  await go();                                                       // (a first word was said a moment ago)
  const c = J.front.covers;
  out.covers = { narrow: c('Let me check the lights.'), tagged: c('[happy] Let me check the lights.'), wideInNarration: c('[happy] Putting the list on screen now.', true),
    wideInAnswer: c('Putting the list on screen now.', false), wideUnsaid: c('Putting the list on screen now.'), clause: c("Sorting them now, I'll say when it is done.", true),
    fact: c('Nothing is on now.', true), figure: c('Switching 3 lights off now.', true), question: c('Putting the list up now, shall I?', true),
    result: c('The lights are off now.', true), long: c('Putting the long list of every light in the house and the garden on the screen for you now.', true) };
  bus.emit('turn:end');
  out.coversLater = c('Putting the list on screen now.', true);
  out.system = F.SYSTEM;
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""

# the real replies.js: which of its sentences it asks the first word about, and as what
REPLIES = r"""const path = require('path');
const root = process.argv[1];
function make() {
  const h = {}, said = [], logs = [], seen = [];
  const J = { L: { ...require(path.join(root, 'app/core/engine/run/local.js')) }, settings: {}, s: { thinking: false, turnOpen: false, lastUserText: '', earState: 'standby', lastSubmit: Date.now() },
    P: { person: () => ({ He: 'They', he: 'they', him: 'them', his: 'their', s: '' }), data: (...p) => path.join(require('os').tmpdir(), 'assistant-first-word-none', ...p) },
    log: (m) => logs.push(m), send: () => {}, setStatus: () => {}, setThinking: () => {},
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).forEach((f) => f(a)); },
    say: (t) => { said.push(t); return true; }, isMuted: () => false, isSpeaking: () => false, speechEndedAt: () => 0, present: () => true,
    harness: { handleError: () => false }, lastRequest: () => ({}), isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null,
    healer: { incident: () => {} } };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  // (a first word that covers an announcement only where it is told that it is narration)
  J.front = { covers: (s, narration) => { seen.push([s, narration === true]); return narration === true; }, coveredBy: () => 'the first word' };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  const H = (ev) => h.harness.forEach((f) => f(ev));
  const asks = (text) => { J.s.lastUserText = text; h.request.forEach((f) => f({ text })); H({ k: 'user', text }); };
  return { J, H, said, logs, seen, asks };
}
const out = {};
const LINE = 'Putting the list on screen now.';
// written before a tool, whole: narration
let A = make(); A.asks('show me the list of lights');
A.H({ k: 'text', text: LINE, final: false, partial: true, whole: true, id: 'a:0' }); A.H({ k: 'text', text: LINE, final: false, id: 'a:0' }); A.H({ k: 'tool', name: 'Write', input: {} });
out.narration = { said: A.said, log: A.logs.filter((l) => /^not said twice/.test(l)) };
// the same words as the whole answer: said
let B = make(); B.asks('show me the list of lights');
B.H({ k: 'text', text: LINE, final: false, partial: true, whole: true, id: 'b:0' }); B.H({ k: 'text', text: LINE, final: true, id: 'b:0' }); B.H({ k: 'end' });
out.answer = B.said;
// the first sentence of a block that goes on, which may be the answer: asked as before, not as narration
let C = make(); C.asks('show me the list of lights');
C.H({ k: 'text', text: `${LINE} It has nine of them, and the two by the gate are new. Th`, final: false, partial: true, id: 'c:0' });
out.running = { said: C.said, asked: C.seen.filter((x) => x[0] === LINE) };
console.log(JSON.stringify(out));
process.exit(0);
"""


def node(js, check, what):
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check(what, False, (r.stderr or r.stdout)[-600:])
        return None


def run(check):
    o = node(JS, check, "the first word runs with a session of the test's own")
    if o is None:
        return
    line = ["Checking the garden lights."]
    check("an ordinary request: the first word is said, as before", o["plain"]["said"] == line and o["plain"]["ret"] and o["plain"]["asked"] == 1, str(o["plain"]))
    w = o["waiting"]
    check("a question waits for their yes: nothing is said, and the small session is not asked", w["said"] == [] and w["asked"] == 0, str(w))
    check("...the question is read at that moment, the record says why, and the request is told no first word comes",
          w["looked"] >= 1 and len(w["told"]) == 1 and w["told"][0]["said"] is False and w["told"][0]["why"] == "asking" and w["ret"] is False, str(w))
    check("...and so does the log, without their words", any("front: nothing said (a question waits for his yes)" in l for l in w["logs"]) and not any("garden" in l for l in w["logs"]), str(w["logs"]))
    a = o["answer"]
    check("what they say answers a question he asked a moment ago: nothing said, nothing asked", a["said"] == [] and a["asked"] == 0 and a["told"][0]["why"] == "answer" and a["ret"] is False, str(a))
    check("...but something new, plainly asked for, is no answer: its first word is said (a bare why still is one)", o["somethingNew"]["asked"] == 1 and o["somethingNew"]["ret"] and o["why"]["asked"] == 0, str((o["somethingNew"], o["why"])))
    check("a question he asked more than a minute ago is not what they answer: said", o["oldQuestion"]["said"] == line, str(o["oldQuestion"]))
    check("his last line was no question: said", o["statement"]["said"] == line, str(o["statement"]))
    u = o["unclear"]
    check("their words were heard unclearly: nothing said, nothing asked", u["said"] == [] and u["asked"] == 0 and u["told"][0]["why"] == "unclear" and u["ret"] is False, str(u))
    check("words heard unclearly a while ago, or other words, are not these: said", o["unclearOld"]["said"] == line and o["unclearOther"]["said"] == line, str([o["unclearOld"], o["unclearOther"]]))
    x = o["action"]
    check("a line that says the action itself is refused", x["said"] == [] and x["asked"] == 1 and x["told"][0]["why"] == "refused", str(x))
    check("their words so far, in a pause, are not asked about while a question waits", o["prepareWaiting"] == 0 and o["preparePlain"] == 1, str([o["prepareWaiting"], o["preparePlain"]]))
    check("looking, checking and getting ready are said, in his other languages too", all(got for _, got in o["kept"]), str([k for k, got in o["kept"] if not got]))
    check("opening, closing, starting, playing, typing, saving are never announced", not any(got for _, got in o["refused"]), str([k for k, got in o["refused"] if got]))
    c = o["covers"]
    check("the mind's own \"let me check\" after the first word is left out as before, with one of his sounds in front too", c["narrow"] and c["tagged"], str(c))
    check("an announcement written before a tool (\"Putting ... now.\") is the same thing twice", c["wideInNarration"] and c["clause"], str(c))
    check("...in narration only: the same words in an answer are said", not c["wideInAnswer"] and not c["wideUnsaid"], str(c))
    check("...and never a fact, a figure, a question, a result or a long sentence", not (c["fact"] or c["figure"] or c["question"] or c["result"] or c["long"]), str(c))
    check("...nor once the turn is over", o["coversLater"] is False, str(o["coversLater"]))
    s = o["system"]
    check("the small model is told so: never that the thing asked for is happening, nothing for an answer to a question, the language of what was said now",
          "never that the thing they asked for is happening" in s and "an answer to a question the assistant just asked" in s and "not of the assistant's line before" in s, "")

    r = node(REPLIES, check, "replies.js runs with a first word of the test's own")
    if r is None:
        return
    n = r["narration"]
    check("replies: an announcement before a tool is asked about as narration, and left out", n["said"] == [] and len(n["log"]) == 1, str(n))
    check("replies: the same words as the whole answer are said", r["answer"] == ["Putting the list on screen now."], str(r["answer"]))
    g = r["running"]
    check("replies: the first sentence of a block that goes on may be the answer: not asked about as narration, and said",
          g["said"][:1] == ["Putting the list on screen now."] and g["asked"] and not any(x[1] for x in g["asked"]), str(g))
