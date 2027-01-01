"""The app's side of a question that waits for a yes, for a test: the real asks.js, judge.js and record, with a voice that is
written down and ears that are told what they heard. The guard, an app's Confirm or askctl.py put the question from their own
processes, with `app.env`.

    with asking.App() as app:
        app.guard("rm -rf D:/x")          # '' (let through) or why not
        app.hear("yes, do it", score=0.6) # {"took": True, "said": [...], "sent": [...], "ask": {...} | None}"""
import json, os, subprocess, sys, tempfile

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

JS = spoken.JS + r"""const P = require('./app/core/engine/settings/paths');
const hs = {}, sent = [], said = [], real = setInterval; let t0 = 0;
const ticks = []; global.setInterval = (f) => { ticks.push(f); return { unref() {} }; };
const base = { P, settings: {}, s: { earState: 'standby', lastSubmit: 0 }, L: require('./app/core/engine/run/local.js'), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).forEach((f) => f(a)),
  signTurn, isSpeaking: () => false, sessionUp: () => true, sessionReady: () => true, sendRequest: (t) => sent.push(t), recentSaid: () => said.slice(-6), pilot: null, dictation: null, setThinking: () => {}, log: () => {}, hush: () => {},
  say: (text) => { if (base.off) return false; text = J.part === true ? J.asking.muffle(text) : text; if (!text) return false; said.push(text); J.emit('spoken', { text }); J.emit('said', { text }); return true; } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require('./app/core/memory/record')(J); require('./app/core/engine/guard/asks.js')(J);
const DO = {
  look: () => J.pendingAsk.look(),
  typed: (m) => J.asking.typed(m.text),
  behind: (m) => { base.voicePieces = () => m.on; base.isSpeaking = () => m.on; },      // (he is in the middle of another sentence)
  away: (m) => { base.calledAway = () => m.on; },
  muted: (m) => { base.off = m.on; base.isMuted = () => m.on; },
  compose: (m) => { const r = { text: m.text, prefix: [] }; J.emit('request:compose', r); return r.prefix.join(' '); },
  piece: (m) => J.emit('speech:piece', m.text),
  addressed: () => J.emit('addressed', { barge: true }),
  hushed: () => J.emit('voice:hushed'),
  noise: () => J.emit('barge:false'),                           // (the cut-in was none)
  tick: (m) => { const now = Date.now; Date.now = () => now() + (m.ms || 0); try { ticks.forEach((f) => f()); } finally { Date.now = now; } },
  whose: (m) => J.pendingAsk.by(m.name),
  hear: (m) => J.asking.hear(m.text, { bar: 0.45, enrolled: true, trigger: 'followup', after: 5, score: null, ...m }),
  press: (m) => J.pressed(m.at || (J.pendingAsk() || {}).at, m.yes),
  mind: (m) => { J.part = true; try { return J.say(m.text); } finally { J.part = false; } },      // (a sentence of the model's reply)
  app: (m) => J.say(m.text),
  open: () => { J.s.turnOpen = true; J.emit('request', {}); },
  close: () => { J.s.turnOpen = false; J.emit('turn:end'); },
  passed: () => J.emit('heard:passed'),
  talk: (m) => { if (m.via) J.s.viaTap = Date.now(); J.brain.logTurn('user', m.text); J.s.viaTap = 0; },
};
let buf = '', a = 0, b = 0;
process.stdin.on('data', (d) => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); const took = DO[m.do](m);
  process.stdout.write('@' + JSON.stringify({ took, said: said.slice(a), sent: sent.slice(b), ask: J.pendingAsk() }) + '\n'); a = said.length; b = sent.length; } });
"""


class App:
    def __enter__(self):
        self.key = spoken.with_key()
        self.key.__enter__()
        self.home = tempfile.mkdtemp(prefix="assistant-asking-")
        self.env = {**os.environ, "NOTSKYNET_HOME": self.home, "PYTHONUTF8": "1", "ASSISTANT": "1", "NOTSKYNET_NO_GAME": "1"}
        for k in ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_WORKER"):
            self.env.pop(k, None)
        self.p = subprocess.Popen(["node", "-e", JS], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", env=self.env)
        self.do("look")
        return self

    def __exit__(self, *a):
        self.p.kill()
        self.p.wait()
        self.key.__exit__(None, None, None)

    def do(self, what, **m):
        self.p.stdin.write(json.dumps({"do": what, **m}) + "\n")
        self.p.stdin.flush()
        for line in self.p.stdout:
            if line.startswith("@"):
                return json.loads(line[1:])
        raise RuntimeError("the app's side ended")

    def hear(self, text, **m):
        return self.do("hear", text=text, **m)

    def guard(self, cmd, cwd=None, tool="Bash", env=None, **event):
        """'' when the guard lets it through, else why not; the app has looked at what it asked"""
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], cwd=cwd or self.home, capture_output=True, text=True, encoding="utf-8", timeout=60,
                           env={**self.env, **(env or {})}, input=json.dumps({"tool_name": tool, "tool_input": {"command": cmd}, "tool_use_id": "t", "cwd": cwd or self.home, **event}))
        self.asked = self.do("look")
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if r.stdout.strip() else ("" if not r.returncode else f"exit {r.returncode}: {r.stderr[-400:]}")

    def run(self, script, *args, **env):
        r = subprocess.run([sys.executable, os.path.join(ROOT, *script.split("/")), *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120, env={**self.env, **env})
        self.asked = self.do("look")
        return r.stdout + r.stderr[-400:]
