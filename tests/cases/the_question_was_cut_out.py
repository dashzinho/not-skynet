"""26 Dec 2026, a week of his own logs: "His messages are very confusing, sometimes he doesnt answer or gets cut
off." One exchange held four of the faults. They asked for something to be played; the command was held for their yes;
the reply was cut for length two seconds later, to its first sentence, and the question that asked for the yes was
what the cut took. Seven seconds on, what a routine had found was read out, into the moment they were answering. Their
yes went nowhere and they asked again from the start. Since 25 Dec a yes counts once a line of the reply was said
after the question was noted (mind/requests.js, askSpoken): after a reply cut like that, a yes could have been taken
for a question nobody heard. Here, with the real replies.js, asks.js, watch.js and phrasing.js:
  - a reply is cut for length also while a question waits for their yes (the app puts that one itself), and the log says so;
  - a closing question survives a cut up to thirty words (it was fifteen; his safety questions ran 19 to 27);
  - nothing is said unasked while a question waits, while he speaks, or in the five seconds after he stops: what a
    routine found is kept for a pause, a watch that came true is said later;
  - what was noticed or kept is not handed to the mind with a request at all (since later that day: handed over "to be
    told after the answer" it was still said first; tests/cases/the_request_comes_first.py);
  - a piece that is only one of his sounds ("[happy].", written by itself after the answer) is not sent to the voice:
    it became the last thing he had said, in place of his closing question."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const { mock } = require('node:test');
const root = process.argv[1];
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 11, 26, 10, 0).getTime() });
const flush = async () => { for (let i = 0; i < 6; i++) await Promise.resolve(); };
const { unheard } = require(path.join(root, 'app/core/mind/replies.js'));
const ASKED = 'Switch the kitchen speaker on?';                     // (the app says it, asks.js: not counted among what he said)
function make(o = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-question-'));
  const h = {}, said = [], logs = [], shown = [], st = { speaking: false, ended: 0 };
  const J = { L: { ...require(path.join(root, 'app/core/engine/run/local.js')) }, settings: {}, s: { thinking: false, turnOpen: false, lastUserText: '', earState: 'standby', lastSubmit: Date.now() },
    P: { person: () => ({ He: 'They', he: 'they', him: 'them', his: 'their', s: '' }), data: (...p) => path.join(dir, ...p), PRESENCE: path.join(root, 'app', 'features', 'presence'), REMINDERS: path.join(root, 'app', 'features', 'presence'), RUNS: path.join(root, 'app', 'features', 'presence'), EVOLVE: path.join(root, 'app', 'features', 'presence'), PY: 'python' },
    log: (m) => logs.push(m), send: () => {}, setStatus: () => {}, setThinking: () => {},
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).forEach((f) => f(a)); },
    say: (t) => { if (t !== ASKED) said.push(t); return true; }, isMuted: () => false, isSpeaking: () => st.speaking, speechEndedAt: () => st.ended, present: () => true,
    harness: { handleError: () => false }, lastRequest: () => ({}), isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null,
    healer: { incident: () => {} } };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  J.on('reply', (r) => shown.push(r.text));
  require(path.join(root, 'app/core/engine/guard/asks.js'))(J);
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  if (o.watch) require(path.join(root, 'app/features/presence/watch.js'))(J);
  const file = J.P.data('ask-pending.json');
  // (as engine/guard/consent.py writes it when a command is held; not looked at here: whoever needs to know has to look)
  const held = () => fs.writeFileSync(file, JSON.stringify({ at: Date.now() / 1000, until: Date.now() / 1000 + 900, source: 'guard', what: 'switch a speaker on', text: ASKED }));
  const settled = () => { fs.unlinkSync(file); J.pendingAsk.look(); };
  const asks = (text) => { J.s.lastUserText = text; h.request.forEach((f) => f({ text })); };
  const answer = (text) => { h.harness.forEach((f) => f({ k: 'text', text, final: true })); h.harness.forEach((f) => f({ k: 'end' })); };
  const routine = (name, text) => { h.request.forEach((f) => f({ text: `[Scheduled task "${name}", not asked just now.] ...`, quiet: true })); h.harness.forEach((f) => f({ k: 'text', text, final: true })); h.harness.forEach((f) => f({ k: 'end' })); };
  const next = (text) => { const req = { text: text || 'what time is it', prefix: [] }; (h['request:compose'] || []).forEach((f) => f(req)); return req.prefix.join(' '); };
  return { J, h, st, said, logs, shown, held, settled, asks, answer, routine, next };
}
const FIRST = 'The harbour playlist is on the speaker in the kitchen, which is switched off at the wall right now.';
const SECOND = 'I can switch that speaker on from here and start it at a low volume.';
const QUESTION = 'Switching it on changes a device in the house, so that needs your yes: shall I switch the kitchen speaker on and play it?';
const LONG = 'Shall I switch the kitchen speaker on, wait until it has found the network again, set it to a low volume, start the harbour playlist from its first song, and then switch the speaker in the hall off so that only one of them plays?';
const TELL = 'TELL: The parcel with the garden hose is at the pickup point until Thursday.';
const out = {};
(async () => {
  // ---- the cut for length ----
  let A = make();
  A.asks('play the harbour playlist');
  A.held();                                                          // (the command is held; the one-second look has not come round)
  A.answer(`${FIRST} ${SECOND} ${QUESTION}`);
  out.waiting = { said: A.said.join(' '), log: A.logs.filter((l) => /^not shortened/.test(l)), cutNote: /cut for length/.test(A.next()) };
  let B = make();
  B.asks('play the harbour playlist');
  B.answer(`${FIRST} ${SECOND} ${QUESTION}`);
  out.plain = { said: B.said.join(' '), log: B.logs.filter((l) => /^shortened/.test(l)), cutNote: B.next() };
  let C = make();
  C.asks('play the harbour playlist');
  C.answer(`${FIRST} ${SECOND} ${LONG}`);
  out.long = C.said.join(' ');
  // ---- nothing unasked on top of a question, of his voice, or of the moment after it ----
  const tell = (set) => { const c = make(); set(c); c.routine('Parcel tracking', TELL); return c; };
  let D = tell((c) => { c.held(); });
  out.asking = { said: D.said.length, kept: D.J.turn.kept().length, why: D.logs.filter((l) => /^kept for a pause/.test(l)), handed: /pickup point/.test(D.next('yes')), still: D.J.turn.kept().length };
  D.settled();
  out.settled = [D.next(), D.J.turn.takeKept().join(' ')];
  out.speaking = tell((c) => { c.st.speaking = true; }).said.length;
  out.justEnded = tell((c) => { c.st.ended = Date.now() - 2000; }).said.length;
  out.quietAgain = tell((c) => { c.st.ended = Date.now() - 8000; }).said;
  const u = make();
  out.words = [unheard(u.J), (u.st.speaking = true, unheard(u.J)), (u.st.speaking = false, u.st.ended = Date.now() - 4000, unheard(u.J)), (u.st.ended = Date.now() - 6000, unheard(u.J)), (u.held(), unheard(u.J))];
  // ---- a watch that came true ----
  let W = make({ watch: true });
  W.held();
  W.J.announce('The download of the atlas has finished.');
  const w0 = W.said.length, w1 = /atlas/.test(W.next('yes'));
  W.settled();
  mock.timers.tick(11e3); await flush();
  out.watch = { atOnce: w0, handed: w1, later: W.said };
  let X = make({ watch: true });
  X.J.s.earState = 'listening';
  X.J.announce('The download of the atlas has finished.');
  out.noticed = [X.next(), X.J.watch.pending().join(' ')];
  // (a notice that waits, then a command is held: their yes to that is read before the one-second look comes round)
  let Y = make({ watch: true });
  Y.J.s.earState = 'listening';
  Y.J.announce('The kettle in the hall has boiled.');
  Y.held();
  out.noticedOverYes = /kettle/.test(Y.next('yes'));
  // ---- a line for a moment that passes: not kept, so said a moment later when he was only talking ----
  const ready = (set) => { const c = make(); set(c); c.routine('Getting ready: the match', TELL); const at = c.said.length; mock.timers.tick(6500); const once = c.said.length; mock.timers.tick(6500); return [at, once, c.said.length, c.J.turn.kept().length]; };
  out.ready = { justEnded: ready((c) => { c.st.ended = Date.now() - 2000; }), speaking: ready((c) => { c.st.speaking = true; }), asking: ready((c) => { c.held(); }), free: ready(() => {}) };
  // (they are on the phone: tried until they are back, for ten minutes)
  out.onPhone = [60e3, 11 * 60e3].map((ms) => { const c = make(); let on = true; c.J.toldToWait = () => on; c.routine('Getting ready: the match', TELL); mock.timers.tick(ms); const n = c.said.length; on = false; mock.timers.tick(31e3); return [n, c.said]; });
  // ---- a piece that is only a sound ----
  let T = make();
  T.asks('is the lamp in the hall on');
  T.h.harness.forEach((f) => f({ k: 'text', text: 'Yes, it has been on since six. Shall I switch it off?', final: true, id: 1 }));
  T.h.harness.forEach((f) => f({ k: 'text', text: '[happy]', partial: true, whole: true, id: 2 }));
  T.h.harness.forEach((f) => f({ k: 'text', text: '[happy]', final: true, id: 2 }));
  T.h.harness.forEach((f) => f({ k: 'end' }));
  out.sound = { said: T.said, shown: T.shown };
  let S = make();
  S.asks('is the lamp in the hall on');
  S.answer('[chuckle] Yes, it has been on since six.');
  out.withWords = S.said;
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""

PHRASING = r"""const L = require(require('path').join(process.argv[1], 'app/features/voice/phrasing.js'));
const q = (n) => `Shall I ${Array.from({ length: n - 3 }, (_, i) => `word${i}`).join(' ')} now?`;
const lead = 'The first of them is the one that matters here. ' + 'And this one is only here to be longer than a routine answer may be, by a good many words more. '.repeat(2);
const kept = (n) => { const info = {}; const t = L.shorten(lead + q(n), 'open the shed list', 0, { info }); return [t.endsWith(q(n)), info.asked === true]; };
console.log(JSON.stringify({ at15: kept(15), at27: kept(27), at30: kept(30), at31: kept(31), alone: L.shorten(q(80), 'open the shed list', 0).split(/\s+/).length }));
"""


def node(js):
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stdout + r.stderr)[-600:]}


def run(check):
    first = "The harbour playlist is on the speaker in the kitchen, which is switched off at the wall right now."
    question = "shall I switch the kitchen speaker on and play it?"
    p = node(PHRASING)
    check("the closing questions run", "error" not in p, str(p.get("error")))
    if "error" not in p:
        check("a closing question survives a cut for length up to thirty words (it was fifteen), and no longer one does",
              p["at15"] == [True, True] and p["at27"] == [True, True] and p["at30"] == [True, True] and p["at31"] == [False, False], str(p))
        check("a reply that is one long question is still cut inside (as before)", p["alone"] <= 30, str(p["alone"]))
    o = node(JS)
    check("the replies run", "error" not in o, str(o.get("error")))
    if "error" in o:
        return
    x = o["waiting"]
    check("a reply is cut for length also while a question waits for their yes: the closing question is still said, to its end",
          x["said"].startswith(first) and x["said"].endswith(question) and len(x["said"].split()) < 58 and x["log"] == [], x["said"])
    x = o["plain"]
    check("with nothing waiting the reply is cut to its length as before, and its closing question of 24 words is kept",
          x["said"].startswith(first) and x["said"].endswith(question) and "low volume" not in x["said"] and x["log"] == ["shortened 58 to 43 words"], str([x["said"], x["log"]]))
    check("...and the mind is told of that cut, and that the question was said (as before)", "Of your last reply they heard up to" in x["cutNote"] and "and its closing question" in x["cutNote"], x["cutNote"])
    check("a closing question of forty words is not kept by the cut (as before)", o["long"] == first, o["long"])

    x = o["asking"]
    check("what a routine found is not said while a question waits for their yes: kept for their next request, and the log says why",
          x["said"] == 0 and x["kept"] == 1 and len(x["why"]) == 1 and "talking" in x["why"][0], str(x))
    check("...and it is not handed to the mind with their answer to that question: it stays kept", x["handed"] is False and x["still"] == 1, str(x))
    check("once the question is settled it still goes with no request: the queue takes it, for a pause",
          o["settled"][0] == "" and "pickup point" in o["settled"][1], str(o["settled"]))
    check("nor is it said while he is speaking, or in the five seconds after he stopped", o["speaking"] == 0 and o["justEnded"] == 0, str([o["speaking"], o["justEnded"]]))
    check("eight seconds after he stopped, with nothing waiting, it is said (as before)", len(o["quietAgain"]) == 1 and "pickup point" in o["quietAgain"][0], str(o["quietAgain"]))
    check("the one rule says so: nothing in the way, he speaks, he stopped four seconds ago, six seconds ago, a question waits",
          o["words"] == ["", "talking", "talking", "", "talking"], str(o["words"]))
    x = o["watch"]
    check("a watch that came true is not said on top of a waiting question, nor handed over with the yes; it is said once the question is settled",
          x["atOnce"] == 0 and x["handed"] is False and x["later"] == ["The download of the atlas has finished."], str(x))
    check("what was noticed for them is not put beside a request: it goes on waiting to be said",
          o["noticed"] == ["", "The download of the atlas has finished."], str(o["noticed"]))

    check("...and never with their yes to a command held a moment ago, before the one-second look has come round", o["noticedOverYes"] is False, str(o["noticedOverYes"]))
    x = o["ready"]
    check("a line for a moment that passes (never kept) that came as he stopped speaking is said once he has been quiet, not thrown away",
          x["justEnded"] == [0, 1, 1, 0] and x["free"] == [1, 1, 1, 0], str(x))
    check("...and one that falls into a call is said when they are back, without the minutes it counted, unless that is too late for it", o["onPhone"] == [[0, ["What you need for the match is ready."]], [0, []]], str(o["onPhone"]))
    check("...still speaking, or a question waiting: it is not said over that", x["speaking"] == [0, 0, 0, 0] and x["asking"] == [0, 0, 0, 0], str(x))

    x = o["sound"]
    check("a piece that is only one of his sounds is not sent to the voice or shown: his closing question stays the last thing he said",
          x["said"] == ["Yes, it has been on since six. Shall I switch it off?"] and x["shown"] == x["said"], str(x))
    check("a sound in front of words is said with them (as before)", o["withWords"] == ["[chuckle] Yes, it has been on since six."], str(o["withWords"]))
