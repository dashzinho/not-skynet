"""15 Dec 2026, a week of state/logs/voice.jsonl (572 replies): from the text of a reply to its first sound took
499 ms at the median and 959 ms for one in ten. 97 ms of that is not the voice (the sound system started again for
the device, 31 ms, the output opened, a poll), the rest is the making of the first piece: about 275 ms + 56 ms a word.
First pieces had 6 words at the median, 32% had more than 8, and of the 85 starts of 880 ms or more, 58 had a first
piece of ten words or more.
- a reply's first sentence of more than eight words is cut at its first clause end that leaves a start of three to
  seven words (it was cut only above twelve words): never a start of one or two words, never inside a number, never
  after a word that needs what follows, English only; the rest of the reply as before
- the output is opened when he is being spoken to (the wake word, listening, thinking), not with the first line; it
  is still closed when idle, only not while that lasts
With a made-up device: no model, no speakers, and never his own log."""
import ast, json, os, re, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load(funcs, names, ns):
    """Some of the daemon's functions and values alone (importing it would load the voice model and open the speakers)."""
    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    keep = [n for n in ast.parse(src).body if (isinstance(n, ast.FunctionDef) and n.name in funcs)
            or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") in names or any(getattr(e, "id", "") in names for e in getattr(t, "elts", [])) for t in n.targets))]
    missing = set(funcs) - {n.name for n in keep if isinstance(n, ast.FunctionDef)}
    if missing:
        raise RuntimeError("not in the daemon: " + ", ".join(sorted(missing)))
    exec(compile(ast.Module(body=keep, type_ignores=[]), "tts_daemon", "exec"), ns)
    return ns, src


class FakeStream:
    def __init__(self):
        self.active, self.closed, self.latency = False, False, 0.03

    def start(self):
        self.active = True

    def stop(self):
        self.active = False

    def close(self):
        self.closed = True


class FakeSound:
    """Stands in for the sound system: counts how often it is started again and how often an output is opened."""
    def __init__(self):
        self.inits, self.opened, self.broken = 0, [], False

    def _terminate(self):
        pass

    def _initialize(self):
        self.inits += 1

    def OutputStream(self, **kw):
        if self.broken:
            raise RuntimeError("no device")
        self.opened.append(FakeStream())
        return self.opened[-1]


JS = r"""
const path = require('path'), fs = require('fs'), { EventEmitter } = require('events');
const root = process.argv[1], tmp = process.argv[2];
const cp = require('child_process');
let proc = null; const written = [];
cp.spawn = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.stdin = { write: (l) => { written.push(JSON.parse(l)); return true; } }; proc = p; return p; };
const bus = new EventEmitter();
const J = { L: { pace: () => 1, stockPhrases: () => [] }, settings: {}, log: () => {},
  P: { data: (...p) => path.join(tmp, ...p), STATE: tmp, CONFIG: tmp, PY: 'python', VOICE: tmp, profile: () => ({}) },
  on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a),
  onMessage: () => {}, route: () => {}, healer: { note: () => {}, incident: () => {}, resting: () => 0 },
  s: { earState: 'standby', lastOut: 0, thinking: false }, clients: new Set(), bootAt: Date.now(), tellEar: () => {}, hasMain: () => false, send: () => {} };
require(path.join(root, 'app', 'features', 'voice', 'speech.js'))(J);
J.startTts();
const opens = () => written.filter((m) => m.op === 'open').length;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const out = {};
  bus.emit('addressed', { barge: false });
  out.notUp = opens();                                   // the daemon is not up yet: nothing to tell
  proc.stdout.emit('data', '{"e":"ready"}\n');
  await wait(600);
  out.atRest = opens();                                  // nobody speaks to him: nothing is sent
  bus.emit('addressed', { barge: false });
  out.wake = opens();                                    // the wake word: at once
  J.s.earState = 'listening';
  await wait(700);
  out.listening = opens();                               // ...and not again within two seconds
  J.s.earState = 'standby'; J.s.thinking = true;
  await wait(2200);
  out.thinking = opens();                                // still at it two seconds on: once more
  J.s.thinking = false;
  await wait(400);
  const n = opens();
  fs.writeFileSync(path.join(tmp, 'muted'), '');
  bus.emit('addressed', { barge: false }); J.s.earState = 'listening';
  await wait(600);
  out.muted = opens() - n;                               // muted: nothing will be said, nothing is opened
  fs.unlinkSync(path.join(tmp, 'muted'));
  out.engines = written.filter((m) => m.op === 'open').every((m) => Object.keys(m).length === 1);
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import languages
    # ---- 1. a long first sentence starts with a short piece ----
    try:
        ns, src = load(("pieces", "flowing", "quick_head", "may_cut"),
                       ("FLOW_WORDS", "FLOW_WORDS_OTHER", "HEAD_OVER", "HEAD_MIN", "HEAD_MAX", "HEAD_CUT", "DANGLING", "ABBREVIATIONS", "SENTENCES", "TAGS_RX"),
                       {"re": re, "languages": languages})
    except Exception as e:
        check("the short start is there", False, repr(e)); return
    pieces = ns["pieces"]
    ten = "The disk is fine, it has forty gigabytes left today."
    p = pieces(ten, True)
    check("a first sentence of ten words with a comma after its fourth: he starts with those four, the rest follows whole",
          p == ["The disk is fine,", "it has forty gigabytes left today."], str(p))
    check("nothing of it is lost", " ".join(p) == ten, str(p))
    num = "It costs 1,200 euros today and tomorrow more than that"
    check("a number is never cut (\"1,200\")", pieces(num, True) == [num], str(pieces(num, True)))
    check("nor after an abbreviation that a quotation opens with", not ns["may_cut"]('His first words were "Mr.', 'Vale, come here at once."', True) and ns["may_cut"]("His first words were kind.", "Then he sat down.", True), "")
    num2 = "The total is now 1, 250 francs which is more than before"
    check("...nor one written with a space (\"1, 250\")", pieces(num2, True) == [num2], str(pieces(num2, True)))
    seven = "The disk is fine, it has room."
    dr = "Done. Ten o'clock with Dr. Lamp, then Mrs. Vale."
    check("the point in a title ends nothing: a name is never said in two halves", not [x for x in pieces(dr, True) if re.search(r"\b(?:Dr|Mrs)\.$", x)] and ns["SENTENCES"].split(dr) == ["Done.", "Ten o'clock with Dr. Lamp, then Mrs. Vale."], str(pieces(dr, True)))
    check("a sentence of seven words is not cut", pieces(seven, True) == [seven], str(pieces(seven, True)))
    eight = "The disk is fine, it has enough room."
    check("...nor one of eight", pieces(eight, True) == [eight], str(pieces(eight, True)))
    short = "Yes, the build is green and all of the tests pass now."
    check("never a start of one or two words (worse to hear than a slower start)", pieces(short, True) == [short], str(pieces(short, True)))
    second = "Yes, of course, the build is green and all the tests pass."
    check("...the next clause end is taken when the first is too early", pieces(second, True)[0] == "Yes, of course,", str(pieces(second, True)))
    far = "The build that ran this morning is green, and the tests pass."
    check("a clause end after the seventh word is not a short start: voiced as before", pieces(far, True) == [far], str(pieces(far, True)))
    tail = "The build that ran is green today, all good."
    check("the rest is never a word or two either", pieces(tail, True) == [tail], str(pieces(tail, True)))
    dang = "The tests pass but, as you said, the build is red."
    check("never after a word that needs what follows (\"but,\"): the next clause end", pieces(dang, True)[0] == "The tests pass but, as you said,", str(pieces(dang, True)))
    semi = "The build is green; the two slow tests still need a look."
    dash = "The build is green — the two slow tests still need a look."
    colon = "Here is what I found: the two slow tests still fail."
    check("a semicolon, a colon and a dash between spaces are clause ends too",
          pieces(semi, True)[0] == "The build is green;" and pieces(dash, True)[0] == "The build is green —" and pieces(colon, True)[0] == "Here is what I found:",
          str([pieces(semi, True), pieces(dash, True), pieces(colon, True)]))
    rng = "It will be 3 - 4 degrees colder tomorrow than it is today."
    check("a dash between two figures is a range, not a clause end", pieces(rng, True) == [rng], str(pieces(rng, True)))
    tag = "[chuckle] Well, that, I did not expect from the build today."
    check("a sound is not a word of the start", pieces(tag, True)[0] != "[chuckle] Well, that,", str(pieces(tag, True)))
    fr = "Le disque va bien, il reste quarante gigaoctets de libre aujourd'hui."
    check("English only, as the gap guard: another language is voiced as before", pieces(fr, True) == [fr], str(pieces(fr, True)))
    old = "This is a fairly long first sentence with quite a lot of words in it, to see the limit."
    check("the old rule still holds where there is no short start (over twelve words: its first comma)",
          pieces(old, True)[0].endswith("in it,"), str(pieces(old, True)))
    later = "Right. The disk is fine, it has forty gigabytes left today."
    check("only the first sentence of a reply: later ones are not touched", pieces(later, True) == ["Right.", "The disk is fine, it has forty gigabytes left today."], str(pieces(later, True)))
    check("...and nothing of a reply that is already being said", pieces(ten, False) == [ten], str(pieces(ten, False)))

    # ---- 2. the output is open before his first line ----
    sound, events = FakeSound(), []
    dn = {"sd": sound, "time": time, "threading": threading, "lock": threading.Lock(), "RATE": 24000, "callback": None,
          "out": events.append, "echo_port": lambda: None}
    try:
        load(("ensure_stream", "close_stream", "open_ahead", "rest_stream"), ("stream", "AHEAD_SECS"), dn)
    except Exception as e:
        check("the output can be opened ahead", False, repr(e)); return
    ensure, ahead, rest, stream = dn["ensure_stream"], dn["open_ahead"], dn["rest_stream"], dn["stream"]
    ensure()
    check("as it was: the first line after a quiet spell starts the sound system again and opens the output", sound.inits == 1 and len(sound.opened) == 1, f"{sound.inits} {len(sound.opened)}")
    dn["close_stream"](); sound.inits, sound.opened = 0, []
    ahead()
    check("he is being spoken to: the output is opened then", sound.inits == 1 and len(sound.opened) == 1 and stream["s"] is not None and stream["s"].active, f"{sound.inits} {len(sound.opened)}")
    ensure()
    check("...and his first line does not start the sound system again, nor open anything", sound.inits == 1 and len(sound.opened) == 1, f"{sound.inits} {len(sound.opened)}")
    ahead(); ahead()
    check("told again while it is open, or while he speaks: nothing happens", sound.inits == 1 and len(sound.opened) == 1, f"{sound.inits} {len(sound.opened)}")
    t0 = time.monotonic()
    stream["idle_since"] = 0.0
    rest(t0 + 0.1); rest(t0 + 4.5)
    check("it is not closed under him while he is still being listened to", stream["s"] is not None, "")
    rest(t0 + dn["AHEAD_SECS"] + 0.5)
    check("...and never kept for good: closed as ever once that is over", stream["s"] is None and sound.opened[0].closed, "")
    ensure(); stream["idle_since"], stream["hold"] = 0.0, 0.0
    t1 = time.monotonic()
    rest(t1); rest(t1 + 3.9)
    still = stream["s"] is not None
    rest(t1 + 4.1)
    check("with no word of that, the output closes after four seconds with nothing to play, as before", still and stream["s"] is None, "")
    sound.broken = True
    ok = ahead()
    check("no device when it is opened ahead: not reported from there (the reply's own piece reports it, as before)", ok is False and not events, str(events))
    ensure()
    check("...which it does", len(events) == 1 and "audio output unavailable" in events[0].get("message", ""), str(events))
    check("the daemon opens it on the app's word, off the thread that reads its orders (a stop is never kept waiting)",
          'elif op == "open":' in src and "threading.Thread(target=open_ahead" in src and "rest_stream(time.monotonic())" in src, "")

    tmp = tempfile.mkdtemp(prefix="assistant-firstsound-")
    r = subprocess.run(["node", "-e", JS, ROOT, tmp], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("speech.js tells the daemon", False, (r.stderr or r.stdout)[-400:]); return
    check("the app tells the daemon the moment he says the wake word", o["notUp"] == 0 and o["wake"] == 1, str(o))
    check("nothing is sent at rest", o["atRest"] == 0, str(o))
    check("while he is listened to and the answer is made: again every two seconds, no more", o["listening"] == 1 and o["thinking"] == 2, str(o))
    check("muted: nothing will be said, so nothing is opened", o["muted"] == 0, str(o))
    check("the word is the same with either voice: it carries nothing else", o["engines"] is True, str(o))
