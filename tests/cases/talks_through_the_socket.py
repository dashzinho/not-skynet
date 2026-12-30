"""29 Dec 2026: voice is a feature that plugs into the engine, and so can another one (core/socket.js, docs/socket.md):
the app's own ears and voice, none, or another program over its own stdin and stdout. The real socket.js and speech.js,
with the smallest other voice there is (tests/fixtures/echo_voice.js)."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
const real = cp.spawn, started = [];
cp.spawn = (exe, args, o) => { started.push([exe, ...args].join(' ')); return real(exe, args, o); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const until = async (f) => { for (let i = 0; i < 100 && !f(); i++) await sleep(50); return !!f(); };
function make(voice, name) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-socket-')), hs = {}, msgs = {}, got = [], said = [], logs = [];
  const heard = path.join(dir, 'heard.txt'), spoken = path.join(dir, 'spoken.txt');
  const settings = voice === undefined ? {} : { features: { voice: voice === 'echo' ? { run: [process.execPath, './tests/fixtures/echo_voice.js', heard, spoken] } : voice } };
  const base = { L: require('./app/core/engine/run/local.js'), settings, log: (m) => logs.push(m), P: { data: (...p) => path.join(dir, ...p), STATE: dir, CONFIG: dir, PY: 'no-such-python', VOICE: dir, EARS: dir, profile: () => ({}), assistant: () => 'Nova' },
    on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).forEach((f) => f(a)), onMessage: (t, f) => { msgs[t] = f; }, route: () => {}, onConnect: () => {},
    healer: { note: () => {}, incident: () => {}, resting: () => 0 }, s: { earState: 'offline', lastOut: 0 }, clients: new Set(), bootAt: Date.now(), hasMain: () => false, send: () => {}, pendingAsk: () => null, asking: { typed: (t) => (J.pendingAsk() && /^yes/i.test(t) ? 'yes' : '') }, offerTests: { YES_ONLY: /^(?:yes|ok)\W*$/i }, submit: (t, o) => got.push([t, !!(J.s.viaTap && Date.now() - J.s.viaTap < 3000), (o || {}).trigger || '']), idleMode: null, turn: null, harness: null, running: null, tellEar: () => {} };
  const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
  J.on('said', (m) => said.push(m.text));
  require('./app/features/socket.js')(J); require('./app/features/voice/speech.js')(J);
  return { J, msgs, got, said, logs, heard, spoken, lines: () => { try { return fs.readFileSync(spoken, 'utf8').trim().split('\n').map((l) => JSON.parse(l)); } catch { return []; } } };
}
(async () => {
  const o = {};
  process.env.NOTSKYNET_KEY = 'a key'; process.env.NOTSKYNET_SIGN_PUB = 'another';
  let w = make(); w.J.socket.start(); const heard = (J) => { require('./app/core/engine/run/running.js')(J); return Object.keys(J.running.get()).join(); };
  o.parts = [heard(w.J)]; o.own = { voice: w.J.socket.voice, muted: w.J.isMuted(), started: started.length, ear: w.J.s.earState };
  w = make(false); w.J.socket.start(); o.parts.push(heard(w.J)); o.none = { muted: w.J.isMuted(), told: w.J.say('Good morning.'), said: w.said, down: w.J.voiceDown(), started: started.length, ear: w.J.s.earState };
  w = make('echo'); w.J.socket.start();
  o.say = w.J.say('Good morning.'); w.J.emit('request'); w.J.emit('turn:end'); w.J.hush();
  o.speaking = await until(() => w.J.isSpeaking()); o.quiet = await until(() => !w.J.isSpeaking());
  fs.writeFileSync(w.heard, 'What is on today?\n'); o.asked = await until(() => w.got.length); o.got = w.got.slice(); o.ear = await until(() => w.J.s.earState === 'standby');
  w.J.pendingAsk = () => ({ at: 12.5, what: 'send', text: 'Shall I send it?' }); w.J.emit('ask:waiting');
  fs.appendFileSync(w.heard, 'yes\n'); o.pressed = await until(() => w.said.length > 1); o.yes = w.got.length; o.words = w.said.slice(-1)[0];
  w.J.emit('ask:over', { at: 12.5 }); w.J.pendingAsk = () => null;
  w.msgs.typed({ text: 'from a page' }, { role: 'popup' }); w.msgs.typed({ text: 'show my week' }, { role: 'stage' }); o.typed = w.got.slice(1);
  await until(() => w.lines().some((l) => l.over)); o.lines = w.lines();
  const p = started.filter((s) => /echo_voice/.test(s)).length; o.muted = w.J.isMuted();
  w.J.socket.other.proc.kill(); o.back = await until(() => started.filter((s) => /echo_voice/.test(s)).length > p);
  w.J.emit('exit'); await sleep(200); const n = started.length; await sleep(1500); o.stays = started.length === n;
  const D = require('./app/core/engine/settings/settingsdesk.js'); o.desk = D.check ? D.check('features', { voice: false }, {}) : 'no check';
  fs.writeSync(1, '\n' + JSON.stringify(o) + '\n'); process.exit(0);
})();
"""


def run(check):
    env = {**os.environ, "NOTSKYNET_HOME": tempfile.mkdtemp(prefix="assistant-socket-home-"), "PYTHONUTF8": "1"}
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=70, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the socket was tried", False, (r.stderr or r.stdout)[-900:]); return
    check("with nothing in the settings his own ears and voice are as ever, and nothing is plugged in", o["own"] == {"voice": "own", "muted": False, "started": 0, "ear": "offline"}, str(o["own"]))
    check("...nor does he say that his hearing or voice is still starting, only of his own", o["parts"] == ["mind,hearing,voice", "mind"], str(o["parts"]))
    check("without a voice he answers in writing, and nothing counts as broken", o["none"] == {"muted": True, "told": False, "said": ["Good morning."], "down": "", "started": 0, "ear": "standby"}, str(o["none"]))
    kinds = [m["t"] for m in o["lines"]]
    check("another program speaks for him: what to say, when to be quiet, and what he is doing", o["say"] is True and {"t": "say", "text": "Good morning.", "interrupt": False} in o["lines"] and "hush" in kinds
          and [m["state"] for m in o["lines"] if m["t"] == "doing"][:2] == ["thinking", "idle"], str(o["lines"]))
    check("...and he knows when it is heard, and when it is over", o["speaking"] and o["quiet"] and not o["muted"], "")
    check("what it heard is a request, never signed as his own voice", o["asked"] and o["got"] == [["What is on today?", True, "socket"]] and o["ear"], str(o["got"]))
    check("a question that waits is told to it, and its end", {"t": "ask", "at": 12.5, "what": "send", "text": "Shall I send it?"} in o["lines"] and {"t": "ask", "over": 12.5} in o["lines"], str(o["lines"]))
    check("a yes heard by another program is no yes: the press on the card is asked for", o["pressed"] and o["yes"] == 1 and "press Yes" in o["words"], str(o.get("words")))
    check("words typed on his screen are a request, from that window only", o["typed"] == [["show my week", True, ""]], str(o["typed"]))
    check("it is given no key of the app", "it was given a key" not in kinds, "")
    check("one that ends is started again, and ends with him", o["back"] and o["stays"], str(o["back"]))
    check("which program that is stands in the settings file only, for their own hand", "own hand" in str(o["desk"]), str(o["desk"]))
