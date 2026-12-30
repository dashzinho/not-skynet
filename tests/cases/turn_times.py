"""14 Dec 2026: he wants Assistant measured round after round against a modern voice assistant, and every review so far
had to work the waits out by hand from a log with whole seconds and no line per request. app/core/mind/timing.js writes
one line per request he made (state/logs/turns.jsonl). Here: the line and its fields for a tapped request with a tool,
a spoken one without, one he talked over and one he stopped; that a routine's request and the app's own notes get no
line; that not a word of what was asked, said or given to a tool is in the file; and that nothing it is handed can
make it throw into the turn.

23 Dec 2026: sound_ms was the moment a line was handed to the voice (its "speaking" flag goes up before anything is
made), 306 ms before anything was heard at the median, and 49 of 333 spoken requests had none: their line was written
as the turn ended, just before the voice began. SOUND_JS runs the real voice part of the app with a voice daemon of
the test's own."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), fs = require('fs'), { EventEmitter } = require('events');
const root = process.argv[1], dir = process.argv[2];
const bus = new EventEmitter();
const logs = [];
// a J that is not the app: the events go in as mind/requests.js, replies.js and the harness send them
const J = { P: { data: (...p) => path.join(dir, ...p) }, s: { lastUserText: '' }, log: (m) => logs.push(m), on: (e, fn) => bus.on(e, fn), emit: (e, ...a) => bus.emit(e, ...a),
  isMuted: () => true, sessionReady: () => true, harness: { id: 'claude-code' } };
fs.mkdirSync(path.join(dir, 'logs'), { recursive: true });
require(path.join(root, 'app', 'core', 'mind', 'timing.js'))(J);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const lines = () => { try { return fs.readFileSync(J.timing.file, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l)); } catch { return []; } };
const ask = async (text, o = {}) => {
  J.s.lastUserText = o.said || text;
  J.emit('request:compose', { text, prefix: [], wait: [], quiet: !!o.quiet });
  await wait(o.compose || 0);
  J.emit('request', { text: `[A note of the app's: ZEBRANOTE] ${text}`, quiet: !!o.quiet, raw: text });
  J.emit('harness', { k: 'user', text: `[A note of the app's: ZEBRANOTE] ${text}` });
};
(async () => {
  const out = {};
  // 1. tapped, the first word said, a sentence, a tool, the answer
  J.s.viaTap = Date.now();
  await ask('how much room is left on the ZEBRADISK drive', { compose: 30 });
  J.emit('front:said', { said: true, ms: 40, early: true, why: '' });
  await wait(15);
  J.emit('harness', { k: 'usage', tokens: 1000 });
  J.emit('harness', { k: 'text', text: 'Let me look at ZEBRAWORDS.', final: false, partial: true, id: 'a:0' });
  J.emit('reply', { text: 'Let me look at ZEBRAWORDS.', final: false });
  await wait(15);
  J.emit('harness', { k: 'tool', name: 'Bash', input: { command: 'dir ZEBRACOMMAND' }, id: 't1' });
  await wait(15);
  J.emit('harness', { k: 'usage', tokens: 2345 });
  J.emit('harness', { k: 'text', text: 'ZEBRAANSWER gigabytes.', final: true, id: 'b:0' });
  J.emit('reply', { text: 'ZEBRAANSWER gigabytes.', final: true });
  await wait(10);
  out.before = lines().length;
  J.emit('harness', { k: 'end' });
  out.tap = lines().slice(-1)[0];
  // 2. spoken, no tool
  J.emit('heard', 'what is the capital of ZEBRALAND');
  await ask('what is the capital of ZEBRALAND');
  J.emit('front:said', { said: false, ms: 30, early: false, why: 'none' });
  J.emit('harness', { k: 'usage', tokens: 900 });
  await wait(10);
  J.emit('reply', { text: 'ZEBRACITY.', final: true });
  J.emit('harness', { k: 'end' });
  out.voice = lines().slice(-1)[0];
  // 3. a routine's request, and a note of the app's own: no line
  const n3 = lines().length;
  await ask('[Scheduled task "ZEBRATASK": do it]', { quiet: true });
  J.emit('harness', { k: 'usage', tokens: 10 }); J.emit('harness', { k: 'tool', name: 'Read', input: {} }); J.emit('harness', { k: 'end' });
  J.emit('heard', 'stop'); J.s.lastUserText = 'stop';
  await ask('[He said stop. Silently stop any background agent. Reply with one word: Stopped.]', { said: 'stop' });
  J.emit('harness', { k: 'end' });
  out.notHis = lines().length - n3;
  // 4. he talks over an answer: that one is marked as cut, and his words over it are a request of their own
  await wait(5);
  J.s.viaApi = Date.now();
  await ask('tell me about ZEBRATOPIC at length');
  J.emit('harness', { k: 'usage', tokens: 500 });
  J.emit('reply', { text: 'ZEBRALONG one.', final: false });
  J.emit('addressed', { barge: true });
  await wait(10);
  J.emit('heard', 'no the other ZEBRAONE please');
  J.s.lastUserText = 'no the other ZEBRAONE please';
  const cut = '[He cut you off while you were saying: "ZEBRALONG one.". Don\'t finish or repeat that; respond to what he said: no the other ZEBRAONE please]';
  J.emit('request:compose', { text: cut, prefix: [], wait: [], quiet: false });
  J.emit('harness', { k: 'end' });                                   // (the turn he stopped by talking)
  out.cut = lines().slice(-1)[0];
  J.emit('request', { text: cut, quiet: false, raw: cut });
  J.emit('harness', { k: 'user', text: cut });
  J.emit('harness', { k: 'usage', tokens: 700 });
  J.emit('reply', { text: 'ZEBRAOTHER.', final: true });
  J.emit('harness', { k: 'end' });
  out.barge = lines().slice(-1)[0];
  // 5. "stop" while it works: its line is written then, and the end that follows writes no second one
  J.emit('heard', 'look up ZEBRAFLIGHTS for me');
  await ask('look up ZEBRAFLIGHTS for me');
  J.emit('harness', { k: 'tool', name: 'WebSearch', input: { query: 'ZEBRAQUERY' } });
  const n5 = lines().length;
  J.emit('cancelled');
  J.emit('harness', { k: 'end' });
  out.stopped = lines().slice(n5);
  // 5b. what the brain gave: pages that came along, and looks into it. Pages the session had already are not counted
  const brain = async (note, tools) => {
    J.s.lastUserText = 'where is the ZEBRABOAT';
    J.emit('request:compose', { text: 'where is the ZEBRABOAT', prefix: [], wait: [], quiet: false });
    J.emit('recalled', ['ZEBRAHARBOUR', 'boats']);
    J.emit('request', { text: `${note}where is the ZEBRABOAT`, quiet: false, raw: 'where is the ZEBRABOAT' });
    J.emit('harness', { k: 'user', text: `${note}where is the ZEBRABOAT` });
    for (const t of tools) J.emit('harness', { k: 'tool', ...t });
    J.emit('harness', { k: 'end' });
    const l = lines().slice(-1)[0]; return ['recalled' in l ? l.recalled : null, 'looked' in l ? l.looked : null, l.tools];
  };
  out.brain = [await brain('[Memory: pages this may be about: boats] ', [{ name: 'Read', input: { file_path: 'D:\\made-up\\wiki\\topics\\boats.md' } }, { name: 'Bash', input: { command: 'python recall.py ZEBRA' } }, { name: 'mcp__brain__search', input: {} }, { name: 'Bash', input: { command: 'dir' } }]),
    await brain('', [{ name: 'Read', input: { file_path: 'D:/made-up/notes/boats.md' } }])];
  // 6. nothing handed to it throws into the turn
  out.threw = '';
  try {
    for (const e of ['heard', 'recalled', 'request:compose', 'request', 'harness', 'reply', 'front:said', 'speech:sound', 'addressed', 'barge:false', 'cancelled', 'session:lost'])
      for (const v of [undefined, null, 7, 'x', {}, { k: 'user' }, { k: 'tool' }, { k: 'usage', tokens: 'many' }, { text: null, raw: null }]) J.emit(e, v);
    J.s = { lastUserText: null };
    J.emit('request', { text: 'one more', raw: 'one more' }); J.emit('harness', { k: 'user' }); J.emit('harness', { k: 'end' });
  } catch (e) { out.threw = String(e && e.stack || e).slice(0, 300); }
  out.file = fs.readFileSync(J.timing.file, 'utf8');
  out.open = J.timing.open();
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""

SOUND_JS = r"""
const path = require('path'), fs = require('fs'), { EventEmitter } = require('events');
const root = process.argv[1], tmp = process.argv[2], app = (...p) => path.join(root, 'app', ...p);
fs.mkdirSync(path.join(tmp, 'logs'), { recursive: true });
// nothing is started: every program is this one, and the voice daemon is played by the test
const made = [];
require('child_process').spawn = (exe) => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.exe = exe; p.stdin = { write: () => true, end: () => {} }; made.push(p); return p; };
const bus = new EventEmitter(), logs = [];
const J = { L: { pace: () => 1, stockPhrases: () => [] }, settings: {}, log: (m) => logs.push(String(m)), s: { earState: 'standby', lastOut: 0, lastUserText: '' },
  P: { data: (...p) => path.join(tmp, ...p), STATE: tmp, CONFIG: tmp, PY: 'python', VOICE: tmp, profile: () => ({}) },
  on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), onMessage() {}, route() {}, healer: { note() {}, incident() {}, resting: () => 0 },
  clients: new Set(), bootAt: 0, tellEar() {}, hasMain: () => false, send() {}, sessionReady: () => true, harness: { id: 'claude-code' } };
require(app('features', 'voice', 'speech.js'))(J); require(app('core', 'mind', 'timing.js'))(J); require(app('core', 'engine', 'run', 'meter.js'))(J);
J.startTts();
const daemon = made[0], tts = (m) => daemon.stdout.emit('data', JSON.stringify(m) + '\n');
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const rows = (f) => { try { return fs.readFileSync(f, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l)); } catch { return []; } };
const lines = () => rows(J.timing.file), last = () => lines().slice(-1)[0];
const ask = (text, waited) => {
  if (waited !== undefined) J.emit('heard', text, waited); else J.s.viaTap = Date.now();
  J.s.lastUserText = text;
  J.emit('request:compose', { text, prefix: [], wait: [] }); J.emit('request', { text, raw: text }); J.emit('harness', { k: 'user', text }); J.emit('harness', { k: 'usage', tokens: 9 });
};
const answer = (text) => { J.emit('reply', { text, final: true }); J.say(text); };
const end = () => { J.emit('harness', { k: 'end' }); J.emit('turn:end'); };
(async () => {
  const out = {};
  tts({ e: 'ready' });
  // the daemon says it is speaking as it takes the line; the sound is there 500 ms later, after the turn is over
  ask('what time is it', 0.9); answer('Nearly noon.'); tts({ e: 'speaking', on: true }); end();
  await wait(500);
  out.waiting = lines().length;
  tts({ e: 'piece', text: 'Nearly noon.' }); tts({ e: 'first', ms: 500, by: 'kokoro' });
  out.sound = last(); out.meter = rows(J.P.data('meter.jsonl')).slice(-1)[0];
  // a line said while the one before still sounds has its own moment (the daemon sends no "first" for it)
  await wait(300);
  ask('and in Lisbon'); answer('An hour earlier.'); await wait(300);
  tts({ e: 'piece', text: 'An hour earlier.' }); end();
  out.added = last();
  tts({ e: 'speaking', on: false });
  // the next request comes before the answer has sounded
  ask('one'); answer('First.'); end(); let n = lines().length;
  await wait(20); ask('two'); out.next = [lines().length - n, last()];
  tts({ e: 'piece', text: 'Something.' }); end(); out.after = last();
  // nothing to say; muted; the backup voice
  n = lines().length; ask('three'); end(); out.silent = lines().length - n;
  fs.writeFileSync(J.P.data('muted'), ''); n = lines().length; ask('four'); answer('Muted.'); end(); out.muted = [lines().length - n, last()]; fs.unlinkSync(J.P.data('muted'));
  J.tts.ready = false; ask('five'); answer('From the backup voice.'); end(); out.backup = [made[made.length - 1].exe, last()]; J.tts.ready = true;
  // a line that never sounds
  ask('six'); answer('Never heard.'); end(); await wait(4500); n = lines().length; await wait(900);
  out.never = [lines().length - n, last()];
  out.logs = logs.filter((l) => /^timing:/.test(l));
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def sound(check):
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(["node", "-e", SOUND_JS, ROOT, d], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the first sound is timed by the voice's own word", False, (r.stderr or r.stdout)[-400:])
        return
    s, m = o.get("sound") or {}, o.get("meter") or {}
    check("the first sound is when it is heard, not when the line is taken", 480 <= (s.get("sound_ms") or 0) <= 750, str(s))
    check("...also in the meter", 480 <= m.get("voice_ms", 0) <= 750, str(m))
    check("an answer whose turn ends before it sounds waits for its sound, and keeps its own end", o["waiting"] == 0 and s.get("end_ms", 999) < 100, str([o["waiting"], s]))
    check("from his last word to his words being known: the quiet that ended them, and writing them down", s.get("waited_ms") == 900 and s.get("v") == 2, str(s))
    a = o["added"]
    check("a line that had to wait for the one before it is timed at its own beginning", 290 <= (a["sound_ms"] or 0) <= 500, str(a))
    check("tapped: there is no last word", "waited_ms" in a and a["waited_ms"] is None, str(a))
    check("the next request comes first: written then, without a sound", o["next"][0] == 1 and o["next"][1]["speech_ms"] is not None and o["next"][1]["sound_ms"] is None, str(o["next"]))
    check("...and the sound that follows is the next one's", o["after"]["sound_ms"] is not None, str(o["after"]))
    check("nothing said, or muted: written at once", o["silent"] == 1 and o["muted"][0] == 1 and o["muted"][1]["sound_ms"] is None, str([o["silent"], o["muted"]]))
    check("the backup voice has a time too", "powershell" in o["backup"][0] and o["backup"][1]["sound_ms"] is not None, str(o["backup"]))
    n = o["never"]
    check("never heard: written after five seconds", n[0] == 1 and n[1]["sound_ms"] is None and n[1]["end_ms"] < 100, str(n))
    check("and nothing failed in it", o["logs"] == [], str(o["logs"]))


def run(check):
    if not os.path.exists(os.path.join(ROOT, "app", "core", "mind", "timing.js")):
        check("each request leaves a line with its times", False, "app/core/mind/timing.js is not there")
        return
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(["node", "-e", JS, ROOT, d], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("each request leaves a line with its times", False, (r.stderr or r.stdout)[-400:])
        return
    sound(check)
    t = o["tap"] or {}
    check("the line is written when the turn is over, not before", o["before"] == 0 and bool(t), str(o["before"]))
    check("a tap is a tap, and its words are counted", t.get("how") == "tap" and t.get("words") == 9, str(t))
    fields = ["t", "tms", "how", "words", "muted", "harness", "compose_ms", "session_ms", "first_word", "first_word_early", "first_word_ms", "sound_ms", "tool_ms", "tool",
              "speech_ms", "speech_kind", "answer_ms", "tools", "steps", "tokens", "end_ms", "cut", "cancelled"]
    check("every field is there", all(k in t for k in fields), str([k for k in fields if k not in t]))
    check("the wait for its notes", 25 <= (t.get("compose_ms") or 0) < 2000 and (t.get("session_ms") or 0) >= t.get("compose_ms", 0), str(t))
    check("the first word: said, got ready early, and when", t.get("first_word") is True and t.get("first_word_early") is True and isinstance(t.get("first_word_ms"), int), str(t))
    check("the first tool by name only", t.get("tool") == "Bash" and t.get("tools") == 1, str(t))
    check("a sentence before a tool is narration, and the answer has its own time",
          t.get("speech_kind") == "narration" and t.get("speech_ms", 0) <= t.get("tool_ms", -1) <= t.get("answer_ms", -1) <= t.get("end_ms", -1) and t.get("answer_ms", 0) > t.get("speech_ms", 0), str(t))
    check("steps of the model and the tokens of the last one", t.get("steps") == 2 and t.get("tokens") == 2345, str(t))
    check("muted is said, and no sound is claimed", t.get("muted") is True and t.get("sound_ms") is None, str(t))
    check("not cut, not stopped", t.get("cut") is False and t.get("cancelled") is False, str(t))
    v = o["voice"] or {}
    check("spoken, no tool: the first sentence is the answer", v.get("how") == "voice" and v.get("words") == 6 and v.get("tools") == 0 and v.get("tool") is None and v.get("tool_ms") is None
          and v.get("speech_kind") == "answer" and v.get("answer_ms") == v.get("speech_ms") and v.get("steps") == 1, str(v))
    check("no first word: said so, with why", v.get("first_word") is False and v.get("first_word_ms") is None and v.get("first_word_why") == "none", str(v))
    check("a routine's request and the app's own note leave no line", o["notHis"] == 0, str(o["notHis"]))
    c, b = o["cut"] or {}, o["barge"] or {}
    check("posted to the app, and talked over: marked as cut", c.get("how") == "api" and c.get("cut") is True and c.get("speech_kind") == "answer", str(c))
    check("what he said over it is a request of its own", b.get("how") == "barge" and b.get("words") == 5 and b.get("cut") is False and b.get("steps") == 1, str(b))
    s = o["stopped"]
    check("stopped: one line, marked", len(s) == 1 and s[0].get("cancelled") is True and s[0].get("tool") == "WebSearch", str(s))
    check("pages of the brain that came along and looks into it are counted; what the session had already, and any other tool, is not", o["brain"] == [[2, 3, 4], [None, None, 1]], str(o["brain"]))
    check("nothing handed to it throws into the turn", o["threw"] == "", o["threw"])
    check("nothing is left open", o["open"] == 0, str(o["open"]))
    check("not a word of what was asked, said or run is in the file", "ZEBRA" not in o["file"].upper() and "capital" not in o["file"] and "room" not in o["file"], o["file"][:300])
    check("one JSON object per line", all(isinstance(json.loads(l), dict) for l in o["file"].splitlines() if l.strip()))
    main = open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8").read()
    check("the app loads it, after the replies", "'../../mind/replies',\n  '../../mind/timing'," in main.replace("\r\n", "\n"))
    front = open(os.path.join(ROOT, "app", "core", "mind", "front.js"), encoding="utf-8").read()
    check("the first word says when it spoke, never what", "J.emit('front:said', { said, ms, early: got, why })" in front)
    req = open(os.path.join(ROOT, "app", "core", "mind", "requests.js"), encoding="utf-8").read()
    check("the note it knows a cut-in by is still what requests.js writes", "cut you off while you were saying" in req and "J.emit('request', { text: full, quiet: !!req.quiet, raw: req.text })" in req)
