"""What he told them stands in one place, the record, and it holds what was voiced: not a line that waited and was dropped, not a
wait line, a muted reminder once and not at every try, and beside a line they cut off what of it they never heard. Everything that
asks "what did he tell them" reads that (memory/record/index.js, told). The real speech.js, place.js and record; the voice is made up."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const path = require('path'), fs = require('fs'), EV = require('events'), root = process.argv[1], need = (p) => require(path.join(root, 'app', p));
const P = need('core/engine/settings/paths'), raw = need('core/memory/record/raw'), out = {}, wait = (ms) => new Promise((r) => setTimeout(r, ms));
P.firstName = () => 'Sam';
function world(o = {}) {
  const J = new EV(); J.setMaxListeners(0);
  const other = { speaking: false, send: (m) => { if (m.t === 'say') other.lines.push(m.text); }, lines: [] };
  Object.assign(J, { P, L: { ...need('features/voice/phrasing'), isQuiet: () => false }, settings: {}, s: { earState: 'standby', lastSubmit: Date.now() }, log: () => {}, healer: { incident() {}, note() {} }, clients: new Set(), socket: o.starting ? null : { voice: 'x', other },
    bootAt: Date.now() - (o.starting ? 0 : 60e3), route() {}, onMessage() {}, tellEar() {}, hasMain: () => false, send() {}, idle: () => false, other });
  need('features/voice/speech')(J); need('core/mind/place')(J); need('core/memory/record')(J);
  J.compose = (text) => { const r = { text, prefix: [], wait: [] }; J.emit('request:compose', r); return r.prefix.filter((x) => /^\[The app itself/.test(x)).join('|'); };
  return J;
}
const turns = () => raw.recent(1, ['turn']).map((e) => e.text), count = (t) => turns().filter((x) => x === t).length, texts = (J, o) => J.brain.told(o).map((x) => x.text);
(async () => {
  let J = world(); J.compose('hey');
  // held while they talk: dropped, it was never said; voiced, it was, once
  J.s.earState = 'listening'; J.say('The lamps are packed and ready to go.', { interrupt: false }); const early = turns().length; J.compose('What about the kites?');
  J.say('The kites are still at the harbour.', { interrupt: false }); J.s.earState = 'standby'; J.emit('ear:state', 'standby'); await wait(500);
  out.held = [early, count('The lamps are packed and ready to go.'), count('The kites are still at the harbour.'), J.other.lines.length];
  J.say('On it, one moment please, Sam.', { interrupt: false, wait: true }); out.wait = [J.other.lines.length, turns().length];
  // muted: a reminder tried again and again is one line; asked twice, they are answered twice
  fs.writeFileSync(P.data('muted'), ''); for (let i = 0; i < 10; i++) J.say('Just a reminder: water the ferns.', { interrupt: false });
  for (let i = 0; i < 2; i++) { J.emit('typed'); J.say('It is nine.', { interrupt: true }); }
  J.say('Shall I send it to Robin?', { interrupt: false, question: true }); fs.unlinkSync(P.data('muted')); out.muted = [count('Just a reminder: water the ferns.'), count('It is nine.'), count('Shall I send it to Robin?')];
  // three of the app's own in a row, then "what countdown?": all of them, in order, once; a line of his own in between hides none
  J.compose('x'); for (const t of ['The countdown', 'The soup', 'Call Clara']) J.say(`Just a reminder: ${t}.`, { interrupt: false });
  J.say('On it.', { wait: true }); const a = J.compose('What countdown?'); out.own = [/countdown\." \(just now\); "[^"]*soup\." \(just now\); "[^"]*Clara\."/.test(a), /about the last of them/.test(a), /On it/.test(a), J.compose('Which one?')];
  J.say('Just a reminder: the ferry.', { interrupt: false }); J.say('The ferry is at nine.', { mind: true }); const b = J.compose('Oh?'); out.between = [/the ferry/.test(b), /about the last of them/.test(b)];
  // cut off in the second sentence
  const FIRST = 'The ferry leaves at nine tomorrow.', REST = 'The choir starts an hour later than usual.';
  const cutIn = (after) => { J.emit('heard'); if (after) { J.say(FIRST, { part: true }); J.say(REST, { part: true }); } else J.say(`${FIRST} ${REST}`, { mind: true }); J.other.speaking = true; J.emit('speech:piece', FIRST); J.emit('speech:piece', REST); J.emit('addressed', { barge: true }); if (after) J.emit('said', { text: `${FIRST} ${REST}` }); J.other.speaking = false; };
  cutIn(); const cut = texts(J).at(-1); J.emit('barge:false'); out.cut = [cut, texts(J).at(-1), raw.recent(1, ['unheard']).length];
  const c = J.brain.told().length; J.brain.logTurn('user', 'Fine, and the mail?'); cutIn(true); J.brain.logTurn('user', 'Thanks, I know that one'); const l = J.brain.told().at(-1);
  out.after = [l.text, l.then, raw.recent(1, ['unheard']).map((e) => e.text)];
  // part of bringing them up to date
  J.catchUpTurn = () => true; J.say('The Kestrel is back in stock, finally.', { mind: true }); J.catchUpTurn = () => false; J.say('It is quarter past four.', { mind: true });
  out.news = texts(J, { news: true });
  const was = JSON.stringify(J.brain.told()); J = world(); out.restart = JSON.stringify(J.brain.told()) === was;
  J.removeAllListeners(); J = world({ starting: true }); const n = turns().length; J.say('Good to see you again, Sam.', {}); J.say('Shall I book the ferry for two?', { question: true }); out.starting = turns().slice(n);
  // a line that was cut and is said again a little later was heard then; and what was cut is known as such after a restart
  J.removeAllListeners(); J = world(); cutIn(); J.brain.logTurn('user', 'Hang on a moment'); await wait(1100); J.say(REST, { mind: true }); out.again = texts(J).slice(-2);
  const T = global.setTimeout; global.setTimeout = (f, ms, ...a) => T(f, ms === 20e3 ? 5 : ms, ...a); J.say('The lamp shop shuts at noon on Friday.', { mind: true }); J.other.speaking = true; J.emit('speech:piece', 'The lamp shop shuts at noon on Friday.'); J.emit('addressed', { barge: true }); J.other.speaking = false; await wait(60); global.setTimeout = T;
  J.removeAllListeners(); J = world(); out.cutKept = texts(J).some((x) => /lamp shop shuts/.test(x));
  // what is forgotten while he runs is no longer handed to his mind either
  J.say('The kiln costs forty euros an hour.', { mind: true }); const had = texts(J).some((x) => /kiln costs/.test(x));
  require('child_process').execFileSync(process.argv[2], [path.join(root, 'app/core/memory/record/forget.py'), 'kiln costs', '--yes']); out.forgot = [had, texts(J).some((x) => /kiln costs/.test(x)), J.brain.recentTurns(40).some((x) => /kiln costs/.test(x.text)), J.brain.recapBlock().includes('kiln costs')];
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(String(e && e.stack)); process.exit(1); });
"""


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"}
        r = subprocess.run(["node", "-e", JS, ROOT, sys.executable], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=90, env=env)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            check("the parts run", False, (r.stdout + r.stderr)[-900:]); return
        day = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "memory", "record", "day.py"), "today"], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60).stdout
        gone = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "memory", "record", "forget.py"), "choir starts an hour", "--yes"], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        left = "".join(open(os.path.join(d, f), encoding="utf-8").read() for d, _, fs in os.walk(home) for f in fs if f.endswith(".jsonl") and os.path.basename(d) == "raw")
    check("a line that waited and was dropped is not in the record; one that waited and was voiced is there once", o["held"] == [0, 0, 1, 1], str(o["held"]))
    check("a wait line is said and is not in it", o["wait"] == [2, 1], str(o["wait"]))
    check("muted: a reminder tried ten times is one line, an answer asked for twice is two, a question on the card is there", o["muted"] == [1, 2, 1], str(o["muted"]))
    check("what the app said by itself goes to his mind in order, all of it, once, and no wait line with it", o["own"] == [True, True, False, ""], str(o["own"]))
    check("...also when he has said something since; then \"that\" is not about it", o["between"] == [True, False], str(o["between"]))
    check("cut off, only what they heard counts as told; after a noise the whole of it does", o["cut"] == ["The ferry leaves at nine tomorrow.", "The ferry leaves at nine tomorrow. The choir starts an hour later than usual.", 0], str(o["cut"]))
    check("...the same when the line is recorded after the cut, with what they answered", o["after"] == ["The ferry leaves at nine tomorrow.", "Thanks, I know that one", ["The choir starts an hour later than usual."]], str(o["after"]))
    check("what was part of bringing them up to date is marked, here and in the day he reads at night", o["news"] == ["The Kestrel is back in stock, finally."] and "Assistant (news): The Kestrel" in day and "Assistant: It is quarter past four" in day, str(o["news"]) + day[-300:])
    check("all of it holds over a restart", o["restart"] is True, "")
    check("before the voice is up only a question is remembered: it stands on its card", o["starting"] == ["Shall I book the ferry for two?"], str(o["starting"]))
    check("said again after a cut, it was heard", o["again"] == ["The ferry leaves at nine tomorrow.", "The choir starts an hour later than usual."], str(o["again"]))
    check("what was cut off stays untold over a restart, also when they said nothing after it", o["cutKept"] is False, str(o["cutKept"]))
    check("something forgotten is gone from what the running app hands him, at once", o["forgot"] == [True, False, False, False], str(o["forgot"]))
    check("what they never heard can be forgotten like the rest", "Kestrel" in left and "choir starts" not in left, (gone.stdout + gone.stderr)[-400:])
