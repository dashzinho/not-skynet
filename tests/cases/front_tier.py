"""15 Dec 2026, a week of logs/voice.jsonl: its lines are new sentences of four to eight words (six at the median), never
found ready, so every word is about 56 ms before the first sound: six words at most, asked for and checked.

14 Dec 2026: from the end of his words to the first word of the answer took 4.0 s at the median, and 14.1 s on the
30% of turns that ran two or more tools before saying anything. The first word (app/core/mind/front.js) is a small session
with no tools that says one line about what he asked within a second. Here: what it may say and what it may not, that
a slow, failing or absent one changes nothing, that it is given no tool and none of the app's keys, and that the
session's own "let me check" is not said a second time after it."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1];
const F = require(path.join(root, 'app', 'core', 'mind', 'front.js'));
const out = {};
out.lines = ['Checking tomorrow\'s calendar.', 'Let me look at that build', 'PASS', 'pass.', 'You have 2 meetings tomorrow.', 'Shall I check the calendar?',
  'I have sent the message.', 'Checking the calendar. It looks busy.', 'Sorry, I cannot do that.', '', 'Checking the calendar for tomorrow and the day after and the one after that too.', '**Checking** the build.', 'The message is sent.']
  .map((t) => F.line(t));
// (14 Dec 2026, security review: "Deleting those files now." passed, before anything was asked of him or done)
out.risky = ['Deleting those files now.', 'Sending that to Bob.', 'Send it now.', 'Removing the old backups.', 'Paying the invoice.', 'Buying the tickets now.', 'Ordering it now.', "I'll order that for you.",
  'Booking the table.', 'Installing the update.', 'Posting it to the channel.', 'Publishing the page now.', 'Transferring the money.', 'Cancelling your subscription.', 'Wiping the folder.', 'Formatting the drive.',
  'Emailing Bob now.', "I'll email him.", 'Messaging your mother.', 'Calling the restaurant.', 'Let me call them.', 'Getting it ready to send.', 'Je supprime ces fichiers.', 'Envoyando el correo.', 'A enviar a mensagem.']
  .map((t) => F.line(t));
out.safe = ['Checking your email.', 'Looking at that order.', 'Let me look at the message.', 'Checking the call log.', 'Looking at the booking page.', 'Having a look at the invoice.', 'Getting that ready.', 'Pulling up the calendar.']
  .map((t) => F.line(t));
// (26 Dec 2026: that the thing asked for is happening is not for the first word to say, risky or not)
out.claims = ['Opening the calendar.', 'Starting the playlist now.', 'Closing that window.'].map((t) => F.line(t));
// (15 Dec 2026: every word of it is about 56 ms of making before the first sound; six at most)
out.six = ['Let me look at that build.', 'Checking the free space on that drive.', "Let me have a look at tomorrow's calendar.", 'Let me have a good look at the calendar now.'].map((t) => F.line(t));
out.asked = /at most six words/.test(F.SYSTEM) && !/ten words/.test(F.SYSTEM);
out.shaped = ['Let me check the calendar.', 'Okay, checking that now.', "I'll have a look at the build.", 'You have two meetings tomorrow.', "I'm fine, thanks.", 'Checking 3 accounts now.', "I'll remind you at five.", 'One moment.']
  .map((t) => F.bridgeShaped(t));
// a session that is not the real one: it records what it was started with and answers what the test tells it to
function fake(reply, delay) {
  const made = [];
  const spawn = (exe, args, o) => {
    const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0;
    p.stdin = { writable: true, destroyed: false, end() {}, write(l) {
      const m = JSON.parse(l); made[made.length - 1].sent.push(m.message.content);
      const r = reply(m.message.content);
      if (r === null) return true;                                   // never answers
      setTimeout(() => {
        const msg = typeof r === 'object' ? r : { type: 'assistant', message: { id: 'm1', content: [{ type: 'text', text: r }] } };
        p.stdout.emit('data', JSON.stringify(msg) + '\n' + JSON.stringify({ type: 'result', subtype: 'success' }) + '\n');
      }, delay || 5);
      return true; } };
    made.push({ args, env: o.env, sent: [] });
    return p;
  };
  return { spawn, made };
}
(async () => {
  const logs = [];
  const a = fake((t) => (/calendar/.test(t) ? 'Checking tomorrow\'s calendar.' : /thanks/.test(t) ? 'PASS' : /groceries/.test(t) ? 'You spent 412 francs.' : 'Looking into it.'));
  const f = new F.Front({ exe: 'x', env: { A: '1' }, cwd: '.', log: (m) => logs.push(m), spawn: a.spawn });
  f.start();
  out.calendar = await f.ask('What is on my calendar tomorrow?', 'Good morning.');
  await new Promise((r) => setTimeout(r, 20));
  out.thanks = await f.ask('thanks a lot', '');
  await new Promise((r) => setTimeout(r, 20));
  out.fact = await f.ask('How much did I spend on groceries?', '');
  out.args = a.made[0].args; out.sent = a.made[0].sent[0];
  // slow: nothing, and the next one is not asked while it is still at it
  const b = fake(() => 'Checking it.', 300);
  const g = new F.Front({ exe: 'x', env: {}, cwd: '.', log: () => {}, spawn: b.spawn }); g.start();
  out.slow = await g.ask('check the build please', '', 60);
  out.busy = await g.ask('check the build again', '', 60);
  // a turn it could not make (its login ran out): no line, never the error as words
  const c = fake(() => ({ type: 'assistant', error: 'authentication_failed', message: { id: 'e', content: [{ type: 'text', text: 'Failed to authenticate. Run claude auth login.' }] } }));
  const h = new F.Front({ exe: 'x', env: {}, cwd: '.', log: () => {}, spawn: c.spawn }); h.start();
  out.failed = await h.ask('check the build please', '', 200);
  // no program at all
  const n = new F.Front({ exe: null, env: {}, cwd: '.', log: () => {} }); n.start();
  out.none = await n.ask('check the build please', '', 50);
  // 22 Dec 2026: why a line was not said, in one word (mind/timing.js keeps it with each request)
  const w = fake((t) => (/thanks/.test(t) ? 'PASS' : /long/.test(t) ? 'Let me have a good long look at all of that now.' : /spent/.test(t) ? 'You spent 412 francs.' : 'Checking it.'));
  const k = new F.Front({ exe: 'x', env: {}, cwd: '.', log: () => {}, spawn: w.spawn }); k.start();
  out.why = [];
  for (const q of ['thanks a lot', 'a long one please', 'what I spent', 'check the build']) { out.why.push(await k.askFull(q, '')); await new Promise((r) => setTimeout(r, 20)); }
  out.why.push(await n.askFull('check the build please', '', 50));
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the first word runs", False, (r.stderr or r.stdout)[-400:])
        return
    L = o["lines"]
    check("a short line about looking is said", L[0] == "Checking tomorrow's calendar." and L[1] == "Let me look at that build.", str(L[:2]))
    check("PASS is silence", L[2] == "" and L[3] == "", str(L[2:4]))
    check("a fact, a number or a question is never said", L[4] == "" and L[5] == "", str(L[4:6]))
    check("a claim that something is done is never said", L[6] == "" and L[12] == "", str([L[6], L[12]]))
    check("two sentences, an apology, nothing, a long line, markdown: not said", L[7:12] == ["", "", "", "", ""], str(L[7:12]))
    # 22 Dec 2026: replayed on 270 of his requests, 35 of its 129 lines were thrown away, 25 of them for having 7 or 8
    # words: a silence of about 2.6 s instead of a line 0.1 s slower. Still asked for six; eight are said.
    check("asked for six words, eight at most are said: a line of nine or more is not",
          o["six"] == ["Let me look at that build.", "Checking the free space on that drive.", "Let me have a look at tomorrow's calendar.", ""] and o["asked"] is True, str([o["six"], o["asked"]]))
    W = o.get("why") or []
    check("why a line was not said is told in a word: it passed, it was too long, it was refused, it was off",
          [x.get("why") for x in W] == ["pass", "long", "refused", "", "off"] and W[3].get("line") == "Checking it.", str(W))
    check("a risky action is never announced, in any form of the verb: nothing is said before he is asked",
          o["risky"] == [""] * len(o["risky"]) and len(o["risky"]) == 25, str([i for i, x in enumerate(o["risky"]) if x]))
    check("...while looking at a mail, an order, a message or a call is still said",
          o["safe"] == ["Checking your email.", "Looking at that order.", "Let me look at the message.", "Checking the call log.", "Looking at the booking page.", "Having a look at the invoice.", "Getting that ready.", "Pulling up the calendar."], str(o["safe"]))
    check("...and that the thing asked for is being done is never said, risky or not", o["claims"] == ["", "", ""], str(o["claims"]))
    S = o["shaped"]
    check("the session's own 'let me check' is known for what it is", S[0] and S[1] and S[2] and S[7], str(S))
    check("an answer is never taken for one", not (S[3] or S[4] or S[5] or S[6]), str(S))
    check("asked about the calendar, it says so", o["calendar"] == "Checking tomorrow's calendar.", o["calendar"])
    check("thanks: nothing", o["thanks"] == "", o["thanks"])
    check("a figure it made up is not said", o["fact"] == "", o["fact"])
    a = o["args"]
    check("it is given no tool, no settings and no record", a[a.index("--tools") + 1] == "" and a[a.index("--setting-sources") + 1] == "" and "--no-session-persistence" in a and "--strict-mcp-config" in a and "--dangerously-skip-permissions" not in a, str(a[:12]))
    check("it is told what was said, and the line before", "Said now: \"What is on my calendar tomorrow?\"" in o["sent"] and "Good morning." in o["sent"], o["sent"])
    check("slow: nothing is said", o["slow"] == "", o["slow"])
    check("still at the last one: not asked again", o["busy"] == "", o["busy"])
    check("a turn it could not make is not a line", o["failed"] == "", o["failed"])
    check("no program: nothing, and no error", o["none"] == "", o["none"])
    src = open(os.path.join(ROOT, "app", "core", "mind", "front.js"), encoding="utf-8").read()
    # (15 Dec 2026: its session is the one class it shares with the second lane; small_sessions_share_their_limits.py runs it)
    mini = open(os.path.join(ROOT, "app", "features", "models", "claude-code", "minisession.js"), encoding="utf-8").read()
    check("the app's keys are not in its environment", "NOTSKYNET_KEY|NOTSKYNET_SIGN_PUB" in mini and "extends MiniSession" in src and "cleanEnv(this.h.env)" in mini)
    req = open(os.path.join(ROOT, "app", "core", "mind", "requests.js"), encoding="utf-8").read()
    check("only his own words, never a scheduled request, are given to it", "!opts.quiet && opts.heard && J.front" in req)
    check("the 'working on it' line is still there behind it", "L.ack('working', J.s.lastUserText, toolNow)" in req)
    rep = open(os.path.join(ROOT, "app", "core", "mind", "replies.js"), encoding="utf-8").read()
    # (15 Dec 2026: a third place asks, to leave a line the first word may have covered to the block's own event)
    check("the same thing is not said twice", rep.count("J.front.covers(") == 3)
    stock_line_covers(check)
    early_answer_is_used(check)


# 15 Dec 2026, a week of logs: fifteen times the plain line ("Checking.", "Working on it.") was followed by the
# session's own "Let me check ...": covers() only knew the first word. The plain line said for this request counts the
# same, for the same sentences only: an announcement, never an answer.
COVER_JS = r"""
const out = {};
let c = world({ front: true });
const F = c.J.front;
c.ask('what is on my calendar tomorrow');
out.before = F.covers('Let me check the calendar.');
if (F.acked) F.acked();                                    // (mind/requests.js has just said "Checking.")
out.after = [F.covers('Let me check the calendar.'), F.covers('You have two meetings tomorrow.'), F.covers('Let me check: it is at 3.'), F.covers('Shall I check the calendar?')];
c.narrate('Let me check the calendar.');
out.narr = [c.said.slice(), c.logs.filter((l) => /^not said twice/.test(l))];
c.answer('You have two meetings tomorrow, both in the morning.'); c.end();
out.answer = c.said.slice();
out.ended = F.covers('Let me check the calendar.');
// (a narration that is an answer is said, stock line or not)
c = world({ front: true });
c.ask('what is on my calendar tomorrow'); if (c.J.front.acked) c.J.front.acked();
c.narrate('You have two meetings tomorrow.');
out.fact = c.said.slice();
// (the line said for the request before is not this one's)
c = world({ front: true });
c.ask('check the build'); if (c.J.front.acked) c.J.front.acked();
c.ask('and the calendar');
out.next = c.J.front.covers('Let me check the calendar.');
// (long ago: said)
c = world({ front: true });
c.ask('check the build'); if (c.J.front.acked) c.J.front.acked();
const real = Date.now; Date.now = () => real() + 10000;
out.late = c.J.front.covers('Let me check the build.');
Date.now = real;
console.log(JSON.stringify(out)); process.exit(0);
"""


def stock_line_covers(check):
    from replyworld import WORLD
    home = tempfile.mkdtemp(prefix="assistant-covers-")
    r = subprocess.run(["node", "-e", WORLD + COVER_JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the stock line's cover ran", False, (r.stderr or r.stdout)[-400:]); return
    check("with nothing said, the session's own announcement is said", o["before"] is False, "")
    check("after the plain line, its 'let me check' is the same thing twice; an answer, a figure or a question never is", o["after"] == [True, False, False, False], str(o["after"]))
    check("...so it is not said, and that is logged", o["narr"][0] == [] and len(o["narr"][1]) == 1 and "the stock line covered it" in o["narr"][1][0], str(o["narr"]))
    check("the answer is said", o["answer"] == ["You have two meetings tomorrow, both in the morning."], str(o["answer"]))
    check("a narration with the answer in it is said", o["fact"] == ["You have two meetings tomorrow."], str(o["fact"]))
    check("it holds for that request and those few seconds only", o["ended"] is False and o["next"] is False and o["late"] is False, str([o["ended"], o["next"], o["late"]]))
    req = open(os.path.join(ROOT, "app", "core", "mind", "requests.js"), encoding="utf-8").read()
    check("the plain line tells the first word's rule when it is said", "J.front.acked()" in req and "sayWait(L.ack('working', J.s.lastUserText, toolNow)) !== false" in req, "")


# 23 Dec 2026, a day of logs/turns.jsonl: 21 spoken requests had no first word because its session was "busy", all of
# those that could be matched with the words it had been asked about in the pause before. Its answer to them had no
# line, so the same question was asked a second time, of a session still ending the first: the reason was lost, or the
# question was paid for twice. Here a session whose answer comes `writes` ms after it is asked and ends 30 ms later.
EARLY_JS = r"""
const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1], app = (...p) => path.join(root, 'app', ...p);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const WORDS = 'what is on my calendar tomorrow';
async function once(answers, { pause = 20, writes = 5, words = WORDS } = {}) {
  const bus = new EventEmitter(), said = [], told = [];
  let asks = 0;
  const session = (o) => ({ busy: false, alive: () => true, start() {}, stop() {}, send() {
    const a = answers[asks++]; this.busy = true;
    if (a === 'GONE') { this.busy = false; return false; }
    setTimeout(() => o.onEvent({ k: 'text', final: true, text: a }), writes);
    setTimeout(() => { this.busy = false; o.onEvent({ k: 'end' }); }, writes + 30);
    return true; } });
  require(app('core', 'mind', 'helpermodel.js')).fill = () => ({ id: 'fake', model: 'fake', make: session });
  const J = { settings: {}, brain: { recentTurns: () => [] }, log() {}, on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), say: (t) => said.push(t) };
  require(app('core', 'mind', 'front.js'))(J);
  J.on('front:said', (m) => told.push([m.said, m.why, m.early]));
  J.front.prepare(words); await wait(pause);
  J.front.bridge(WORDS, Date.now(), () => true);
  await wait(200);
  return { asks, said, told };
}
(async () => {
  const LONG = 'Let me have a good long look at all of that now.', LINE = "Checking tomorrow's calendar.";
  const out = {};
  out.passWriting = await once(['PASS', LINE], { pause: 0, writes: 40 });
  out.passReady = await once(['PASS', LINE], { pause: 80 });
  out.long = await once([LONG, LINE]);
  out.good = await once([LINE]);
  out.gone = await once(['GONE', LINE]);
  out.other = await once(['PASS', LINE], { pause: 80, words: 'what is on my' });
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def early_answer_is_used(check):
    r = subprocess.run(["node", "-e", EARLY_JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the early answer ran", False, (r.stderr or r.stdout)[-400:]); return
    line = "Checking tomorrow's calendar."
    check("asked in the pause and answered PASS: the same words are not asked again, and that is the reason told",
          all(o[k] == {"asks": 1, "said": [], "told": [[False, "pass", False]]} for k in ("passWriting", "passReady")), str([o["passWriting"], o["passReady"]]))
    check("...nor when its line was too long to be said", o["long"] == {"asks": 1, "said": [], "told": [[False, "long", False]]}, str(o["long"]))
    check("a line got ready in the pause is said", o["good"] == {"asks": 1, "said": [line], "told": [[True, "", True]]}, str(o["good"]))
    check("its session was not there for the early question: asked again", o["gone"] == {"asks": 2, "said": [line], "told": [[True, "", False]]}, str(o["gone"]))
    check("he went on after the pause: asked for the whole of it", o["other"] == {"asks": 2, "said": [line], "told": [[True, "", False]]}, str(o["other"]))
