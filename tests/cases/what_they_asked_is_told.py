"""What they asked was not told, in made-up conversations. The price was left out because it had been said
before; "never mind, too tired" was answered with a promise to take that in as well; two sentences with one word too many
lost the second; "Clara's train" was not found under Clara, nor what was said on a Tuesday about the Saturday to come."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path');
const root = process.argv[1];
// ---- a clock of the test's own: nothing here waits ----
let now = Date.parse('2027-01-15T10:00:00Z'), seq = 0; const timers = new Map();
Date.now = () => now;
global.setTimeout = (f, ms) => { const id = ++seq; timers.set(id, { at: now + Math.max(0, ms || 0), f }); return id; };
global.setInterval = (f, ms) => { const id = ++seq; timers.set(id, { at: now + ms, f, every: ms }); return id; };
global.clearTimeout = global.clearInterval = (id) => { timers.delete(id); };
function advance(ms) {
  const end = now + ms;
  for (;;) {
    let next = null, nid = 0;
    for (const [id, t] of timers) if (t.at <= end && (!next || t.at < next.at)) { next = t; nid = id; }
    if (!next) break;
    now = Math.max(now, next.at);
    if (next.every) next.at += next.every; else timers.delete(nid);
    next.f();
  }
  now = end;
}
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
function world(o = {}) {
  const hs = {};
  const c = { said: [], logs: [], sent: [], local: [], until: 0, lastSay: 0, t0: 0 };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push([Math.round((now - c.t0) / 100) / 10, t]); c.lastSay = now; c.until = now + 1200; return true; }, isSpeaking: () => now < c.until, isMuted: () => false,
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {}, send: () => {}, harness: { interrupt: () => { c.stops = (c.stops || 0) + 1; } }, hush: () => { c.until = 0; },
    sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => c.sent.push(t), catchUpWaits: () => o.waits && !c.stops, recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: (li) => c.local.push(li),
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, turn: { currentTool: () => null, silence: () => {}, takeCutOff: () => '', hushed: () => 'work' } };
  J.L.isQuiet = () => false;
  require(path.join(root, 'app/core/mind/requests.js'))(J);
  setInterval(() => { if (J.isSpeaking()) J.emit('speech:started'); }, 250);       // (as voice/speech.js reports it)
  c.J = J;
  c.ask = (opts) => { c.t0 = now; J.s.lastUserText = 'check the build for me please'; J.s.turnOpen = true; J.s.turnOpenAt = now; J.sendRequest('check the build for me please', opts || { heard: 'check the build for me please' }); };
  c.tool = () => J.emit('harness', { k: 'tool', name: 'Bash', input: { command: 'npm run build' } });
  c.at = () => c.said.map((x) => x[0]);
  return c;
}
const out = {};
const busy = (o) => { const c = world(o); c.ask(); advance(2000); c.sent.length = 0; c.stops = 0; return c; };
const sent = (c) => c.sent.map((x) => (typeof x === 'string' ? x : JSON.stringify(x)));
// "never mind" with more behind it: the answer stops, once, and the rest is not lost
let c = busy(); c.J.submit('Never mind, play some choir music.', {}); advance(3000);
out.rest = [c.stops, sent(c).length, /choir music/.test(sent(c)[0] || ''), /addition|also said/i.test(sent(c)[0] || '')];
c = busy(); c.J.submit('Hmm, never mind.', {}); advance(3000); out.bare = [c.stops >= 1, sent(c).length];
out.goesOn = ['Never mind, carry on.', 'No, leave it, just do the rest.', 'Never mind the hotel, only the flights'].map((t) => { const c = busy(); c.J.submit(t, {}); advance(3000); return c.stops; });
c = busy(); c.J.submit("Forget it's raining, does the ferry go to Bergen?", {}); advance(3000); out.other = c.stops;
// the catch-up was about to go on: their words come first, alone
c = busy({ waits: true }); c.J.submit('When does the kite market open?', {}); advance(3000); out.first = [c.stops, sent(c).length, /kite market/.test(sent(c)[0] || '')];
{ const c = busy({ waits: true }); let off = 0; c.J.on('cancelled', () => { off++; }); c.J.submit('Never mind, too tired.', {}); advance(3000); out.tired = [off, sent(c).length]; }
c = busy({ waits: true }); c.J.submit('Nice.', {}); advance(3000); out.nice = [c.stops, sent(c).length];
// how much of a reply is said
const V = c.J.L, W = (n, w) => Array.from({ length: n }, (_, i) => (i ? w : 'The')).join(' ') + '.';
const two = `${W(16, 'lamp')} ${W(16, 'kite')}`, far = `${W(16, 'lamp')} ${W(30, 'kite')}`;
out.near = [V.shorten(two, 'where is the lamp', 400, { unasked: 30 }) === two, V.shorten(far, 'where is the lamp', 400, { unasked: 30 }) === far, V.fits(V.sentences(two), 'where is the lamp', 400, { unasked: 30, growing: true })];
// beside the screen: his first paragraph with its question, up to sixty words, is said whole; while it is written the voice stops at forty
const para = (n) => `${W(18, 'lamp')} ${W(18, 'kite')} ${W(n - 40, 'ferry')} Shall I book it?`, S = { seen: true };
out.para = [V.shorten(para(58), 'where is the lamp', 1400, S) === para(58), V.wordsOf(V.shorten(para(70), 'where is the lamp', 1400, S)) <= 44, V.fits(V.sentences(para(58)), 'where is the lamp', 1400, { ...S, growing: true }), V.shorten(para(58), 'where is the lamp', 1400, { ...S, unasked: 45 }) === para(58)];
out.all = ['Give me the long version.', 'Tell me the whole story.', 'Tell me everything about the regatta.', 'Go on then.', 'Okay, keep going.', 'Give me the full list.'].map(V.wantsAll);
out.notAll = ['What is the full list of ferries?', 'Is everything alright?', 'Play the whole album.', 'Where is the lamp?', 'How much is the whole thing?', 'Is all of it paid?', 'Tell Clara everything is fine.', 'Have you missed me?', 'Can we go on Saturday?', 'Take your time.', 'Did the choir keep going?', "I can't see it working.", 'The lamp is not at the desk.'].map(V.wantsAll);
// where they are is remembered: until they are back, ask to be shown something, or touch the PC
const fs = require('fs'), IDLE = P.data('idle.txt'), touch = (s) => { fs.mkdirSync(path.dirname(IDLE), { recursive: true }); fs.writeFileSync(IDLE, String(s)); fs.utimesSync(IDLE, now / 1000, now / 1000); };
// ({ m }: what his mind marked before its answer to the words before it)
const where = (...l) => { const c = world(); try { fs.unlinkSync(IDLE); } catch {} for (const t of l) { if (typeof t === 'number') { now += 60e3; touch(t); } else if (t.m) c.J.understood(t.m); else { c.J.emit('turn:end', {}); c.J.s.turnOpen = c.J.s.thinking = false; c.J.submit(t, { trigger: 'followup' }); advance(3000); } } return c.J.awayFromScreen(); };
const NS = { m: 'no screen' };
out.away = ["I'm in the kitchen, what are the times?", 'My hands are in the sink.', 'I went upstairs.', 'The monitor is off.', "I'm lying on the sofa.", 'Driving now.', "I'm under the table with the lamp.", 'Nothing in front of me but the kettle.', "I'm out on the ferry.", 'Just read it to me, I walked off.'].map((t) => [where(t, NS, 'What is on this week?'), where(t, 'What is on this week?')]).concat([[where("I can't see the screen.", 'What is on?'), where("I'm not at my desk, what does it say?")]]);
out.atPc = [["I'm in the kitchen.", NS, "I'm back at my desk."], ["I'm in the kitchen.", NS, 'Show me the ferries.'], ["I'm in the kitchen.", NS, 'What is on?', 2], ["I can't see anything wrong with it."], ['The lamp is not at the desk.']].map((l) => where(...l));
out.stays = ['Let me know when it is done.', 'No need to show me, just say it.', "Don't show me, tell me.", 'I am back with the kettle.'].every((t) => where("I'm in the kitchen.", NS, 90, t));
// what holds of them goes to his mind as one line, while it holds: somebody else in the room, and no screen before them
{ const c = world(), say = (t, trigger = 'followup') => { c.sent.length = 0; c.J.emit('turn:end', {}); c.J.s.turnOpen = c.J.s.thinking = false; c.J.submit(t, { trigger }); advance(3000); return sent(c)[0] || ''; };
  const has = (t) => [/heard in the room/.test(t), /cannot see your screen/.test(t), (t.match(/^\[|\n\[/g) || []).length];
  c.J.company(true); advance(120e3); out.company = [has(say("I'm not at the screen, which lamp is best?")), /2 minutes ago/.test(c.sent[0])];
  out.company.push([has(say('When will they have left?')), (say("They've left now."), c.J.understood('alone'), has(say('And the ferry?'))), c.J.companyHere()]);
  const gone = (t, m) => { c.J.company(true); say(t); if (m) c.J.understood(m); return !c.J.companyHere(); };
  out.alone = ['The guests are on their way home.', "She's off.", 'Right, door is shut.'].flatMap((t) => [gone(t, 'alone'), !gone(t), !gone(t, 'away')]);
  // (a mark is for the words it answers: not after these are over, nor when nobody has said anything)
  c.J.company(true); say('She left.'); c.J.emit('turn:end', {}); c.J.understood('alone'); c.J.sendRequest('[The mail was read.]', { noWait: true }); c.J.understood('alone'); out.alone.push(c.J.companyHere());
  c.J.company(true); advance(14 * 60e3); const still = c.J.companyHere(); advance(2 * 60e3); out.alone.push(still && !c.J.companyHere()); c.J.company(true); c.J.company(false); out.alone.push(!c.J.companyHere()); }
// What holds his voice back: [away] until they speak again, a bare dash for minutes, a wait they asked for whatever friendly word he has for it.
// It ends by a question of his, by what he did for these words, and no order with a "wait" in front is one
const held = (w, o) => { const c = world(); c.J.submit(w, { trigger: 'followup', led: o.led }); advance(3000); if (o.m) c.J.understood(o.m); if (o.tool) c.J.emit('harness', { k: 'tool', name: 'Read', input: {} });
  if (o.t) { const s = o.t.split(/(?<=\.) /); s.forEach((text) => c.J.emit('reply', { text, final: false })); c.J.emit('reply', { text: s.pop(), final: true }); } else c.J.emit('reply:final', { silent: true });
  c.J.emit('turn:end', {}); const l = [c.J.toldToWait()]; advance(4 * 60e3); return [...l, c.J.toldToWait()].map(Number).join(''); };
const PH = 'Hang on, the phone.';
out.holds = [held('That one on the wall is lovely.', {}), held('The green one never tears.', { led: true }), held('Need to get this.', { m: 'away', t: 'Go. Say hi to Sam.' }), held('Can I take the blue one', { t: 'Go on, take it.' }), held("I'm on the sofa.", { m: 'no screen' }), held(PH, { t: 'Shall I read it again?' }), held(PH, { t: 'It is done.', tool: true }), held('Wait, I meant Friday.', { t: 'Friday then.' }), held('Wait, also find me a train.', { t: 'The nine fifteen.' })];
out.friendly = ['Take the call, the lamps are safe with me.', 'Okay.', 'Of course. The kite can hang about.', 'Say hello to Robin.', "Sure, I'm not going anywhere.", 'No stress at all.', 'Alright, later then.', 'Mm, go.', 'I have your place.', 'Ring them, the choir has time.'].map((t) => held(PH, { t }));
// a line about his tool only where they asked for something: told of a loss, he does not say "Searching the web."
out.line = ['Mum asked where dad was. He died six years ago.', 'She knows every word of that song.', 'I had a row with Robin today.', 'Sam died this morning.', 'So, my kite broke.', 'compare the three best lamps', 'any news about the ferry strike', 'and the ferry on Saturday', 'cheapest ferry to the island', 'Order the blue lamp from the lamp shop', 'I need the number of the lamp shop', 'Look up the ferry times.', 'is the lamp shop open', 'Can you find me a choir?', 'And how long does it take?', 'Yes, please.'].map((t) => { const c = world(); c.J.submit(t, { trigger: 'followup' }); c.J.s.turnOpen = true; advance(500); c.J.emit('harness', { k: 'tool', name: 'WebSearch', input: { query: 'x' } }); advance(3000); return c.said.length; });
// a note of the app's own takes the place of no question of theirs, and a short answer over it is heard
const NOTE = '[The mail was read. Nobody asked.]';
{ const c = world(); c.ask(); c.J.submit('What is the newest kite?', {}); advance(3000); const before = c.J.lastRequest().text; c.J.sendRequest(NOTE, { noWait: true }); out.noteLast = [/newest kite/.test(before), c.J.lastRequest().text === before]; }
const yes = (t, voice) => { const c = world(); c.J.sendRequest(NOTE, { noWait: true }); c.J.s.turnOpen = true; c.J.s.turnOpenAt = now; advance(500); c.sent.length = 0; c.J.submit(t, { trigger: 'followup', voice }); advance(3000); return sent(c).some((x) => x.includes(t)); };
out.yes = [yes('Yes.', 0.8), yes('Yes, sure.', 0.8), yes('Okay.', 0.8), yes('Hmm.', 0.8), yes('Yes.', 0.1)];
out.scrap = (() => { const c = busy(); c.J.submit('Yes.', { trigger: 'followup', voice: 0.8 }); advance(3000); return sent(c).length; })();
out.noteOwn = (() => { const c = world(); c.J.sendRequest(NOTE, { noWait: true }); return c.J.lastRequest().text; })();
out.cap = V.fits(Array.from({ length: 200 }, () => W(10, 'lamp')), 'Tell me the whole story.', 1000, {}) < 80;
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    env = {**os.environ, "PYTHONUTF8": "1", "NOTSKYNET_HOME": tempfile.mkdtemp(prefix="assistant-t-")}
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the conversation ran", False, (r.stderr or r.stdout)[-700:]); return
    check("\"never mind, ...\" stops the answer, and what else they said goes to him as their words", o["rest"] == [1, 1, True, False], str(o["rest"]))
    check("\"hmm, never mind\" alone stops it and nothing is sent", o["bare"] == [True, 0], str(o["bare"]))
    check("...and words that only begin like it do not", o["other"] == 0, str(o["other"]))
    check("the catch-up about to go on by itself waits for what they say", o["first"] == [1, 1, True], str(o["first"]))
    check("a reply with a few words too many is said whole, a longer one is not, and never on a guess while it is written", o["near"] == [True, False, 1], str(o["near"]))
    check("his first paragraph is not cut in half beside the screen, up to a limit, and what nobody asked for keeps its own", o["para"] == [True, True, 2, False], str(o["para"]))
    check("asked for the long version, all of it is said", o["all"] == [True] * 6, str(o["all"]))
    check("...and not by words that only sound like it", o["notAll"] == [False] * 13, str(o["notAll"]))
    check("...and even all of it ends somewhere", o["cap"] is True)
    check("not at the screen: his mind says so, in whatever words they did, and it holds for what they ask next too; the app itself knows the plainest only", o["away"] == [[True, False]] * 10 + [[True, True]], str(o["away"]))
    check("...until they are back, ask to see something or touch the PC; other words are not it", o["atPc"] == [False] * 5 and o["stays"] is True, str([o["atPc"], o["stays"]]))
    check("somebody else in the room, and no screen before them, go to his mind in one line while they hold", o["company"] == [[True, True, 1], True, [[True, True, 1], [False, True, 1], False]], str(o["company"]))
    check("...the company ends by his mind's mark to words of theirs, a quarter of an hour after the last other voice, or when the ears say so; never by another mark, or by one in a turn of the app's own", o["alone"] == [True] * 12, str(o["alone"]))
    check("a dash holds back what is finished for a few minutes only, the mark for longer; an answer, a dash to a guess, a question of his, work done for it, or a correction that begins with \"wait\" do not", o["holds"] == ["10", "00", "11", "00", "00", "00", "00", "00", "00"], str(o["holds"]))
    check("a wait they asked for holds whatever friendly word he has for it", o["friendly"] == ["11"] * 10, str(o["friendly"]))
    check("what he looks up is named at once to somebody who asked, in whatever words, never to somebody who told him something", o["line"] == [0] * 5 + [1] * 11, str(o["line"]))
    check("a note of the app's own is never what is asked again in place of their question", o["noteLast"] == [True, True] and o["noteOwn"] == "", str([o["noteLast"], o["noteOwn"]]))
    check("a short yes while only such a note is at his mind is heard; a hum, a voice that is not theirs, or a yes beside their own work is not", o["yes"] == [True, True, True, False, False] and o["scrap"] == 0, str([o["yes"], o["scrap"]]))
    check("words that let the work go on do not stop it", o["goesOn"] == [0, 0, 0], str(o["goesOn"]))
    check("\"never mind, too tired\" ends the catch-up as well", o["tired"] == [1, 1], str(o["tired"]))
    check("a \"nice\" stops nothing", o["nice"] == [0, 0], str(o["nice"]))
    code = """import sys, time
sys.path.insert(0, 'app/core/memory/record'); sys.path.insert(0, 'app/core/engine/settings')
import search as S, timeline, datetime as dt, json
now = time.time()
S.passages = lambda: [dict(source="conversation", title="t", ts=now - 60, end=now - 30, date="x", text="On Saturday I am driving to the regatta with Clara", where="w")]
old = S.passages()
S.passages = lambda: old + [dict(source="note", title="n", ts=now - 60, date="x", text="driving to the lamp shop", where="n")]
both = [h["where"] for h in S.search("driving Saturday", expand=False)]
S.passages = lambda: old
print(json.dumps([S.words("Clara's train") == S.words("Clara train"), S.words("Clara\\u2019s train") == S.words("Clara train"),
                  len(S._search("driving regatta last week", expand=False)), len(S.search("driving regatta Saturday", expand=False)), len(S.search("driving regatta last Saturday", expand=False)), "w" in both]))"""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", env={**env, "PYTHONPATH": os.path.join(ROOT, "app", "core") + os.pathsep + os.path.join(ROOT, "app", "core", "memory")})
    try:
        m = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the memory was searched", False, (r.stderr or r.stdout)[-700:]); return
    check("\"Clara's\" is found under Clara, with either apostrophe", m[:2] == [True, True], str(m))
    check("a day still to come is found by what was said of it earlier; \"last Saturday\" stays that day", m[2:] == [0, 1, 0, True], str(m))
