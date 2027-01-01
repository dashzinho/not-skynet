"""26 Dec 2026, a week of his own logs: "sometimes he doesnt answer". Mostly he was muted, and muted was a trap. The
wake word got its usual chime, the answer was written and never said, and asking again gave the same. The mind was
told to say that "unmute" turns the voice back on, in an answer nobody could hear; a spoken "unmute" went to the
PC's volume; nothing they could say lifted it, and once the mind went through its own files to do it. Who had muted
him could not be told afterwards either: no change of it was written down. Here:
  - "mute yourself" mutes him and "unmute yourself" lifts it, at once and without a question; while he is muted a
    bare "unmute" means him (it stays the PC's sound when he is not, and whenever the PC is named), and so does a
    whole sentence that asks him to speak again (when he is not muted that is the mind's to hear);
  - only when they said it: the same words posted by a program, or by a page he shows (a page's script can post a
    "tap" with nobody there), change nothing. By touch there are the orb's menu and the switch;
  - every change is in the log with where it came from, also one made to the file from outside, and a start with
    the file already there;
  - spoken to while muted, he answers with a chime of his own (not the one that means "go on") and a line by the
    orb that says how to be heard again; no word is said;
  - the mind is told what works, and that the setting is theirs to change."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

INTENTS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js')), I = require(path.join(root, 'app/core/mind/intents.js'));
fs.mkdirSync(P.data(), { recursive: true });
const kept = ['quiet', 'asleep'].map((k) => { fs.mkdirSync(P.data(k), { recursive: true }); delete require.cache[require.resolve(path.join(root, 'app/core/engine/settings/paths.js'))]; require(path.join(root, 'app/core/engine/settings/paths.js')); const gone = !fs.existsSync(P.data(k)); if (k === 'quiet') { I.setQuiet(true, 5); const on = I.isQuiet(true); I.setQuiet(false); return gone && on && !I.isQuiet(true); } return gone; });
const what = (r) => (!r ? null : r.run ? r.run.map((x) => String(x).split(/[\\/]/).pop()).join(' ') : r.selfMute === true ? 'mutes him' : r.selfMute === false ? 'unmutes him' : 'other');
const WORDS = ['unmute', 'Unmute.', 'unmute yourself', 'Hey Assistant, unmute yourself please.', 'unmute your voice', 'turn your voice back on', 'mute yourself', 'mute your voice', 'turn your voice off',
  'mute', 'unmute the sound', 'unmute the pc', 'mute spotify', 'unmute spotify', 'talk', 'speak', 'mute yourself when the film starts',
  'I need you to speak again.', 'You can talk again now', "I'd like you to speak to me", 'I want you to speak to the plumber'];
const all = () => Object.fromEntries(WORDS.map((w) => [w, what(I.localIntent(w))]));
const out = { kept, free: all() };
fs.writeFileSync(P.data('muted'), '');
out.muted = all();
const named = ['Hey Assistant, you can talk again.', 'Assistant, you can speak.', 'Stop being quiet.', 'You can talk to the plumber.'];
const kind = (w) => { const r = I.localIntent(w); return !r ? null : r.selfMute === false ? 'unmuted' : r.quiet === undefined ? 'other' : r.quiet ? r.minutes : 'back'; };
out.named = named.map(kind);
fs.rmSync(P.data('muted')); I.setQuiet(true, 60);
out.quietNamed = named.map(kind); I.setQuiet(true); out.over = ['Hey Assistant, my call is over, you can talk.', 'The meeting is done.', "Okay, I'm off the phone.", 'My call is over at five, I think.', 'Robin says the film is over.', "When I'm done with this call, you can talk again.", 'In an hour you can talk again.', 'The meeting is done?'].map(kind); I.setQuiet(false); out.freeNamed = named.map(kind);
out.awhile = ['Be quiet for a while, I need to focus.', "Don't disturb me for half an hour.", 'Please be quiet for the next two hours.', 'Quiet please, for twenty minutes.', 'I need some peace and quiet for a bit.',
  'Be quiet.', 'The baby is quiet for a while.', "Don't bother me with that.", 'Be quiet for once.'].map(kind);
console.log(JSON.stringify(out));
"""

MUTE = r"""const path = require('path'), fs = require('fs'), os = require('os'), { EventEmitter } = require('events');
const { mock } = require('node:test');
const root = process.argv[1], cp = require('child_process');
// (no voice and no program is started: what would be said is read from 'spoken', voice/speech.js)
cp.spawn = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.stdin = { write: () => true, end: () => {} }; return p; };
cp.execFile = (...a) => { const cb = a[a.length - 1]; if (typeof cb === 'function') cb(null, '', ''); };
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 11, 26, 10, 0).getTime() });
function make(o = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-muted-')), file = path.join(dir, 'muted');
  if (o.muted) fs.writeFileSync(file, '');
  const h = {}, msgs = {}, logs = [], spoken = [], sent = [];
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), settings: {}, log: (m) => logs.push(m),
    P: { data: (...p) => path.join(dir, ...p), STATE: dir, CONFIG: dir, PY: 'python', VOICE: dir, profile: () => ({}) },
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).forEach((f) => f(a)); }, onMessage: (t, f) => { msgs[t] = f; }, route: () => {},
    healer: { note: () => {}, incident: () => {}, resting: () => 0 }, s: { earState: 'standby', lastOut: 0, thinking: false }, clients: new Set(), bootAt: Date.now() - 60e3,
    tellEar: () => {}, hasMain: () => false, send: () => {}, brain: { logTurn: () => {} }, sendRequest: (t) => sent.push(t), abilities: { tool: () => null, notifier: () => null } };
  require(path.join(root, 'app/features/voice/speech.js'))(J);
  require(path.join(root, 'app/core/mind/local-actions.js'))(J);
  require(path.join(root, 'app/features/presence/notify.js'))(J);
  J.on('spoken', (m) => spoken.push(m.text));
  const mutes = () => logs.filter((l) => /^mute: /.test(l));
  const told = () => { const req = { text: 'why are you so quiet', prefix: [] }; (h['request:compose'] || []).forEach((f) => f(req)); return req.prefix.join(' '); };
  return { J, msgs, logs, spoken, sent, mutes, told, file, is: () => fs.existsSync(file) };
}
const out = {};
// an answer held back while they talked, and the next one written before it was let out: the older is said first
{ const O = make(); O.J.s.earState = 'listening'; O.J.say('It could not be done.', { part: true }); O.J.s.earState = 'standby'; O.J.say('Checking that.', { interrupt: false }); O.J.say('Done now.', { part: true }); out.order = O.spoken.slice(); }
// muted when he starts: said so in the log; "unmute", said, lifts it and he says one word
let A = make({ muted: true });
out.start = A.mutes();
out.told = A.told();
A.J.runLocal({ selfMute: false }, 'unmute', true);
out.lifted = { muted: A.is(), spoken: A.spoken.slice(), log: A.mutes().slice(1) };
A.J.runLocal({ selfMute: true }, 'mute yourself', true);
out.again = { muted: A.is(), spoken: A.spoken.length, log: A.mutes().slice(2) };
A.J.setMuted(true, 'said');                                         // (already muted: no change, nothing written)
// the same words as a tap (what a page he shows can post by itself), muted and then not: nothing changes
A.J.s.viaTap = Date.now();
A.J.runLocal({ selfMute: false }, 'unmute');
out.tapped = { muted: A.is(), log: A.mutes().slice(3), spoken: A.spoken.length - 1 };
A.J.runLocal({ selfMute: false }, 'unmute', true);
A.J.runLocal({ selfMute: true }, 'mute yourself');
out.tappedMute = { muted: A.is(), log: A.mutes().slice(5) };
// the switch in a window, then the same words posted by a program, alone and just after a real tap: nothing changes
A.J.s.viaTap = 0;
A.msgs.mute({ on: true });
const n = A.mutes().length;
A.J.s.viaApi = Date.now();
A.J.runLocal({ selfMute: false }, 'unmute');
A.J.s.viaTap = Date.now();
A.J.runLocal({ selfMute: false }, 'unmute');
out.posted = { muted: A.is(), sw: A.mutes()[n - 1], log: A.mutes().slice(n), sent: A.sent.length, spoken: A.spoken.length - 2 };
// ...and said just after a program posted something, it is theirs all the same
A.J.runLocal({ selfMute: false }, 'unmute', true);
out.saidAfterPost = { muted: A.is(), log: A.mutes().slice(n + 2) };
A.J.runLocal({ selfMute: true }, 'mute yourself', true);
// the file taken away and put back by something else
A.J.s.viaApi = 0; A.J.s.viaTap = 0;
const k = A.mutes().length;
fs.unlinkSync(A.file); mock.timers.tick(300);
fs.writeFileSync(A.file, ''); mock.timers.tick(300);
out.outside = A.mutes().slice(k);
// not muted: nothing to lift, and he says so
let B = make();
out.clean = B.mutes();
B.J.runLocal({ selfMute: false }, 'unmute yourself', true);
out.notMuted = { spoken: B.spoken.slice(), log: B.mutes(), told: B.told() };
console.log(JSON.stringify(out));
process.exit(0);
"""

CAPTION = r"""const ROOT = process.argv[1], DIR = process.argv[2];
const h = {};
let muted = false;
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: {}, say: () => true,
  P: { DISPLAY: DIR, person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0, earState: 'standby', thinking: false }, log: () => {},
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, ...a) => (h[e] || []).forEach((f) => f(...a)), send: () => {}, sendTo: () => {},
  hasRole: () => true, hasMain: () => false, fullScreenNow: () => false, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0, lastSpoken: () => '', status: () => '',
  route: () => {}, onMessage: () => {}, clients: [], openMain: () => {}, healer: { incident: () => {} }, brain: null, helpers: null, workers: null,
  tray: { shown: () => [], pages: () => [] }, pendingAsk: () => null, contextLine: () => '', submit: () => {}, stage: { shown: () => false }, isMuted: () => muted };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const said = (ear, m) => { base.s.earState = ear; muted = m; return J.captions().said; };
const out = { listening: said('listening', true), writing: said('transcribing', true), rest: said('standby', true), free: said('listening', false) };
J.emit('reply', { text: 'The lamp in the hall is on.', final: true });
out.answer = said('standby', true);
out.next = said('listening', true);
console.log(JSON.stringify(out));
process.exit(0);
"""


def node(js, *args, env=None):
    r = subprocess.run(["node", "-e", js, ROOT, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120, env=env)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stdout + r.stderr)[-600:]}


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-muted-home-")
    o = node(INTENTS, env={**os.environ, "NOTSKYNET_HOME": home})
    check("the words run", "error" not in o, str(o.get("error")))
    if "error" not in o:
        f, m = o["free"], o["muted"]
        subprocess.run([sys.executable, "-c", "import notskynet_paths"], cwd=os.path.join(ROOT, "app", "core", "engine", "settings"), env={**os.environ, "NOTSKYNET_HOME": home}, timeout=60)
        live = os.path.join(home, "state", "live")
        check("...and the Python side makes none of them either", os.path.isdir(live) and not [n for n in ("quiet", "asleep", "skynet-window") if os.path.isdir(os.path.join(live, n))], str(os.path.isdir(live) and os.listdir(live)))
        check("quiet mode and his sleep are kept in files: a folder of that name, as every start made one, is taken away", o["kept"] == [True, True], str(o["kept"]))
        check("muted or quiet, \"you can talk again\" brings him back with his name in front too, and means nothing when he is neither",
              o["named"] == ["unmuted", "unmuted", "unmuted", None] and o["quietNamed"] == ["back", "back", "back", None] and o["freeNamed"] == [None] * 4, str([o["named"], o["quietNamed"], o["freeNamed"]]))
        check("...so does that what he was quiet for is over", o["over"] == ["back"] * 3 + [None] * 5, str(o["over"]))
        check("\"be quiet for a while\" is quiet for a while, and ends by itself", o["awhile"] == [60, 30, 120, 20, 60, None, None, None, None], str(o["awhile"]))
        him = ["unmute yourself", "Hey Assistant, unmute yourself please.", "unmute your voice", "turn your voice back on"]
        check("\"mute yourself\" mutes him and \"unmute yourself\" lifts it, muted or not: neither is the PC's sound",
              all(x[w] == "unmutes him" for x in (f, m) for w in him) and all(x[w] == "mutes him" for x in (f, m) for w in ("mute yourself", "mute your voice", "turn your voice off")), str(o))
        check("while he is muted a bare \"unmute\" means him; when he is not it is the PC's sound, as before",
              m["unmute"] == "unmutes him" and m["Unmute."] == "unmutes him" and f["unmute"] == "pcctl.py volume mute off" and f["Unmute."] == "pcctl.py volume mute off", str([m["unmute"], f["unmute"]]))
        check("the PC, when it is named, a program and a bare \"mute\" stay what they were, muted or not",
              all(x["unmute the sound"] == "pcctl.py volume mute off" and x["unmute the pc"] == "pcctl.py volume mute off" and x["mute"] == "pcctl.py volume mute on"
                  and x["mute spotify"] == "pcctl.py appvolume spotify mute" and x["unmute spotify"] == "pcctl.py appvolume spotify unmute" for x in (f, m)), str(o))
        check("a bare \"talk\" or \"speak\" lifts nothing, and a mute for later is the mind's to hear",
              all(x["talk"] is None and x["speak"] is None and x["mute yourself when the film starts"] is None for x in (f, m)), str(o))
        again = ["I need you to speak again.", "You can talk again now", "I'd like you to speak to me"]
        check("while he is muted a whole sentence asking him to speak again lifts it; not muted, or about someone else, it is the mind's",
              all(m[w] == "unmutes him" and f[w] is None for w in again) and m["I want you to speak to the plumber"] is None, str([m, f]))

    o = node(MUTE)
    check("the mute runs", "error" not in o, str(o.get("error")))
    if "error" not in o:
        check("what was held back while they talked is said before the answer that came after it", o["order"] == ["Checking that.", "It could not be done.", "Done now."], str(o["order"]))
        check("muted when he starts: the log says so, once", len(o["start"]) == 1 and o["start"][0].startswith("mute: on at the start"), str(o["start"]))
        x = o["lifted"]
        check("\"unmute\", said: his voice is back at once and he says one word; the log says who lifted it",
              x == {"muted": False, "spoken": ["Unmuted."], "log": ["mute: off (said)"]}, str(x))
        x = o["again"]
        check("\"mute yourself\": muted, without a word, and written down", x == {"muted": True, "spoken": 1, "log": ["mute: on (said)"]}, str(x))
        left = lambda w: 'mute: left as it is ("%s" was not said)' % w
        check("the same words as a tap, which a page he shows can post with nobody there, lift nothing: muted as he was, no word, and the log says why "
              "(muting him when he is muted already writes nothing)", o["tapped"] == {"muted": True, "log": [left("unmute")], "spoken": 0}, str(o["tapped"]))
        check("...and mute nothing either", o["tappedMute"] == {"muted": False, "log": [left("mute")]}, str(o["tappedMute"]))
        x = o["posted"]
        check("the same words posted by a program, also just after a real tap, change nothing: he stays as the switch left him, nothing is said or sent on",
              x == {"muted": True, "sw": "mute: on (the switch in a window)", "log": [left("unmute")] * 2, "sent": 0, "spoken": 0}, str(x))
        check("said just after a program posted something, the word is theirs all the same", o["saidAfterPost"] == {"muted": False, "log": ["mute: off (said)"]}, str(o["saidAfterPost"]))
        check("the file taken away and put back by something else is in the log as that",
              o["outside"] == ["mute: off (its file was taken away, not by the app)", "mute: on (its file was put there, not by the app)"], str(o["outside"]))
        x = o["notMuted"]
        check("not muted: nothing is written at the start, \"unmute yourself\" changes nothing and he says so, and the mind gets no note",
              o["clean"] == [] and x == {"spoken": ["I'm not muted."], "log": [], "told": ""}, str([o["clean"], x]))
        t = o["told"]
        check("muted, the mind is told what works and that the setting is theirs: saying \"unmute\", or the switch",
              t.startswith("[You are muted: nothing you say is heard") and 'saying "unmute"' in t and "never change it yourself" in t, t)

    o = node(CAPTION, tempfile.mkdtemp(prefix="assistant-muted-display-"))
    check("the orb's lines run", "error" not in o, str(o.get("error")))
    if "error" not in o:
        sign = o["listening"]
        check("spoken to while muted: a line by the orb says he is muted and how to be heard again, while he listens and writes down",
              "Muted" in sign and '"unmute"' in sign and o["writing"] == sign, str(o))
        check("...not at rest, not when he is not muted, and the answer takes its place once it is there (as before)",
              o["rest"] == "" and o["free"] == "" and o["answer"] == "The lamp in the hall is on." and o["next"] == "The lamp in the hall is on.", str(o))

    import listener as L
    path = L.P.data("muted")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    was = os.path.exists(path)
    try:
        if was: os.remove(path)
        free = L.wake_chime()
        open(path, "w").close()
        muted = L.wake_chime()
    finally:
        if os.path.exists(path): os.remove(path)
        if was: open(path, "w").close()
    src = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("the wake word gets a chime of its own while he is muted: falling, where the usual one rises, and not the one for \"nothing heard\"",
          free == L.CHIME_WAKE and muted == L.CHIME_MUTED and L.CHIME_MUTED not in (L.CHIME_WAKE, L.CHIME_CANCEL)
          and L.CHIME_MUTED[0][0] > L.CHIME_MUTED[0][-1] and L.CHIME_WAKE[0][0] < L.CHIME_WAKE[0][-1], str([free, muted]))
    check("...and that is the one chime the wake word plays", src.count("chime(wake_chime())") == 1 and "chime(CHIME_WAKE)" not in src, "")
    dj = open(os.path.join(ROOT, "app", "features", "screen", "desktop.js"), encoding="utf-8").read()
    check("the orb's menu says who it was too", "J.setMuted(on, 'the orb menu')" in dj, "")
