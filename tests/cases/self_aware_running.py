"""22 Nov 2026: he wants Assistant aware of what is running and to say it like a person: "I'm waiting on my mind to
start", "my voice is still loading", "I'm loading my French". engine/run/running.js follows his parts' own events (mind,
hearing, voice, other languages, display), tells him in a [Running: ...] line whenever one is not ready, names what a
waiting request is waiting on in the stall line he says, and status.py answers "what's running?"."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const os = require('os'), path = require('path'), fs = require('fs');
const dir = process.argv[1];
const ev = {}, logs = [];
global.setInterval = () => 0;
const J = { on: (e, f) => { (ev[e] = ev[e] || []).push(f); }, emit: (e, x) => (ev[e] || []).forEach((f) => f(x)),
  log: (l) => logs.push(l), settings: { voiceEngine: 'chatterbox' }, hasRole: () => true,
  P: { data: (...p) => path.join(dir, ...p) } };
require('./app/core/engine/run/running.js')(J);
const out = {};
const compose = () => { const r = { prefix: [] }; J.emit('request:compose', r); return r.prefix.join(' '); };
out.atStart = { line: compose(), say: J.running.say() };
// (15 Dec 2026: the line was picked at random with no memory, so the same one came twice running)
{ const real = Date.now; let t = real(); Date.now = () => (t += 20000);          // (a line every twenty seconds, as while he waits)
  out.vary = Array.from({ length: 14 }, () => J.running.say()); Date.now = real; }
J.emit('session:ready');
J.emit('ear:event', { e: 'model', device: 'gpu' }); J.emit('ear:event', { e: 'ready' });
J.emit('pc:engine', { name: 'chatterbox-loading' });
out.voiceLoading = { line: compose(), say: J.running.say() };
J.emit('pc:engine', { name: 'chatterbox', ready: true });
out.allReady = { line: compose(), say: J.running.say() };
J.emit('ear:event', { e: 'mic', name: 'another' });
out.otherMic = { line: compose(), say: J.running.say() };
J.emit('ear:exit'); J.emit('ear:event', { e: 'mic', name: 'another' }); out.earAgain = compose();
J.emit('ear:event', { e: 'model', device: 'gpu' }); J.emit('ear:event', { e: 'ready' });
J.emit('pc:engine', { name: 'chatterbox-languages-loading' });
out.french = { say: J.running.say() };
J.emit('pc:engine', { name: 'chatterbox-languages', ready: true });
J.emit('pc:engine', { name: 'kokoro', why: 'low mode' });
out.low = { line: compose() };
J.emit('session:lost');
out.lost = { say: J.running.say() };
out.parts = J.running.get();
setTimeout(() => { console.log(JSON.stringify(out)); }, 300);
"""


def run(check):
    tmp = tempfile.mkdtemp(prefix="assistant-running-")
    r = subprocess.run(["node", "-e", JS, tmp], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the running registry ran", False, (r.stderr or r.stdout)[-400:])
        return
    check("at start he knows his parts are still starting, and says what he is waiting on",
          "my mind is starting" in o["atStart"]["line"] and "mind" in o["atStart"]["say"].lower(), str(o["atStart"]))
    check("what he says while waiting is never the same line twice running", all(a != b for a, b in zip(o["vary"], o["vary"][1:])) and len(set(o["vary"])) == 2, str(o["vary"][:4]))
    check("with only the voice left his mind knows it, and nothing they ask is held up with a line about it: the lighter one speaks (27 Dec 2026)",
          "my natural voice is loading" in o["voiceLoading"]["line"] and o["voiceLoading"]["say"] == "", str(o["voiceLoading"]))
    check("all ready: nothing added to his prompt (no noise), nothing to say", o["allReady"]["line"] == "" and o["allReady"]["say"] == "", str(o["allReady"]))
    check("another microphone is taken while he hears: his hearing is not loading, and he does not say so", o["otherMic"] == {"line": "", "say": ""}, str(o["otherMic"]))
    check("...but it is when the ears are started anew", "my hearing is loading" in o["earAgain"], o["earAgain"])
    check("loading another language: he says so", "language" in o["french"]["say"].lower(), str(o["french"]))
    check("his voice handed to the twin: he knows it and why", "is off (the lighter twin is speaking: low mode)" in o["low"]["line"], o["low"]["line"])
    check("his mind restarting: he says he is waiting on it", "mind" in o["lost"]["say"].lower(), str(o["lost"]))
    # status.py from the file the registry wrote
    env = {**os.environ, "NOTSKYNET_HOME": tmp, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")}
    os.makedirs(os.path.join(tmp, "state", "live"), exist_ok=True)
    src = os.path.join(tmp, "running.json")
    if os.path.exists(src):
        os.replace(src, os.path.join(tmp, "state", "live", "running.json"))
    with open(os.path.join(tmp, "state", "live", "resources.json"), "w", encoding="utf-8") as fh:
        json.dump({"at": time.time(), "mode": "auto", "assistant": {"ram_gb": 1.7, "private_gb": 9.5, "cpu": 3}}, fh)
    s = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "run", "status.py")], capture_output=True, text=True, env=env, encoding="utf-8")
    try:
        say = json.loads(s.stdout)["say"]
    except Exception:
        say = (s.stderr or s.stdout)[-300:]
    check("\"what's running?\" is answered in a sentence (status.py)", "my mind is still starting" in say.lower() and "my hearing" in say.lower(), say)
    check("...with the memory he uses and the memory he only keeps reserved", "I'm using 1.7 GB of memory, with 9.5 GB reserved, and 3% of the processor." in say, say)
    req = open(os.path.join(ROOT, "app", "core", "mind", "requests.js"), encoding="utf-8").read()
    check("the stall line while a request waits names what it waits on", "J.running && J.running.say()" in req, "")
