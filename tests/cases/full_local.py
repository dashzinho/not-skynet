"""23 Dec 2026: "I won't have Ollama running in the background all the time so it should turn it on himself. If someone
else wants to use the local setup different they should be able to. And I'd want a voice command, run full local."
One sentence moves the thinking, hearing, voice and helpers onto this PC, on the model the person chose, whatever server
it runs in; another puts everything back as it was. The server is started when needed, and only then stopped again."""
import json, os, socket, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# a stand-in for a model server: answers everything, knows one model as Ollama says it, and writes down what it was asked
SERVER = r"""
const fs = require('fs'), [,, port, log] = process.argv;
require('http').createServer((q, s) => { let b = ''; q.on('data', (d) => (b += d)); q.on('end', () => {
  if (q.method === 'POST') fs.appendFileSync(log, q.url + ' ' + b + '\n');
  const known = !b || /^(?:mine|away)$/.test(JSON.parse(b).model);
  s.statusCode = known ? 200 : 404; s.end(JSON.stringify(q.url === '/api/show' && b.includes('away') ? { remote_host: 'https://ollama.com' } : known ? { parameters: 'num_ctx 40000' } : {})); }); }).listen(+port, '127.0.0.1');
"""

JS = r"""
const { EventEmitter } = require('events'), path = require('path'), { spawn } = require('child_process');
process.env.NOTSKYNET_HUD_NO_TERM = '1'; delete process.env.NOTSKYNET_HARNESS;
const [FILE, LOG, A, B] = process.argv.slice(1);
process.env.OLLAMA_HOST = '127.0.0.1:' + A;
const P = require('./app/core/engine/settings/paths'), L = require('./app/core/engine/run/local'), LS = require('./app/features/models/localserver');
require('./app/features/models/opencode/server').findOpencode = () => 'opencode.exe';       // (a PC without it tests the same)
const sent = [], J = Object.assign(new EventEmitter(), { P, s: {}, log() {}, bootAt: Date.now(), send: (m) => sent.push(m), onConnect() {}, say() {}, save() {}, healer: { incident() {}, resting: () => 0 },
  require: (n) => require(path.join(P.APP, 'node_modules', n)), msg: {}, onMessage(k, f) { this.msg[k] = f; } });
const S = J.settings = { harness: 'claude-code', 'claude-code': {}, opencode: { model: 'opencode/some-free', helperModel: 'opencode/other' }, voiceEngine: 'openai:tts-1@alloy', hearingEngine: 'server:http://127.0.0.1:8000#w',
  frontModel: 'haiku', laneModel: 'local:tiny', lookModel: 'openrouter:a/b', pilotModel: 'local:big-cloud', pilotFallback: 'openrouter:a/b' };
J.of = (n) => (S[n] = S[n] || {});
require('./app/core/engine/plugs/models')(J);
require('./app/core/engine/plugs/harness')(J); require('./app/features/models/fulllocal')(J);
const first = JSON.stringify(S), now = () => JSON.parse(JSON.stringify(S)), set = (v) => new Promise((r) => J.fullLocal.set(v, r));
const up = async (port) => { try { await fetch('http://127.0.0.1:' + port); return true; } catch { return false; } };
const sorted = (o) => JSON.stringify(Object.fromEntries(Object.entries(typeof o === 'string' ? JSON.parse(o) : o).filter(([k]) => k !== 'local').sort()));
// another model of it asked for meanwhile, as engine/plugs/harness.js does it: the harness takes it, and the switch is said
const pick = (model) => { require('./app/features/models/opencode').choose(J, model); J.emit('harness:switched'); };
const r = {};
(async () => {
  r.none = await set(true);
  S.local = { model: 'x', url: 'https://models.example.com/v1' }; r.far = await set(true);
  S.local = { model: 'x', url: 'http://192.168.1.5:1234/v1' }; r.lan = await set(true);
  r.untouched = sorted(S) === sorted(first);
  // Ollama, running already: a model it does not have, then one it has
  const mine = spawn(process.execPath, [FILE, A, LOG], { stdio: 'ignore' }); while (!(await up(A))) await new Promise((f) => setTimeout(f, 50));
  S.local = { model: 'other' }; r.unknown = await set(true); S.local = { model: 'away' }; r.away = await set(true); r.still = sorted(S) === sorted(first);
  S.local = { model: 'mine' }; r.on = await set(true); r.moved = now(); r.line = J.fullLocal.line();
  r.back = await set(false); r.same = sorted(S) === sorted(first); r.kept = await up(A);
  // "back to Claude", or a model picked by hand, ends it as well
  await set(true); J.switchTo('claude'); delete S['claude-code'].provider; r.claude = sorted(S) === sorted(first);
  await set(true); pick('opencode/picked'); r.picked = [S.opencode.model, S.voiceEngine, !!S.localBefore, S.harness];
  // ...also when the local model was the one in use already
  S.opencode.model = 'ollama/mine'; await set(true); pick('opencode/picked'); r.again = !!S.localBefore;
  S.harness = 'claude-code'; S.opencode = { model: 'opencode/some-free', helperModel: 'opencode/other' };
  mine.kill();
  // any other server, with its own way to start: started for it, and ended with it, never a second one
  S.local = { model: 'x', url: 'http://127.0.0.1:' + B + '/v1', context: 32000, start: [process.execPath, FILE, B, LOG] };
  r.other = await set(true); r.ran = [await up(B), LS.started(), S.opencode.model];
  const OC = require('./app/features/models/opencode/server');
  const s = new OC.OpenCodeSession({ assistant: process.cwd(), log() {}, onEvent() {}, model: () => S.opencode.model, local: () => S.local, configPath: path.join(process.env.NOTSKYNET_HOME, 'oc.json') });
  r.chain = s.chain(); r.cfg = JSON.parse(require('fs').readFileSync(await s.server.configFile(), 'utf8')).providers; s.here = true; s.own = S.local; s.server.stop = () => {}; s.stop();
  await new Promise((f) => setTimeout(f, 1500)); r.ended = !(await up(B));
  // one more server while another is in use: the one in use is not touched, whatever comes of it
  await LS.ensure({ url: 'http://127.0.0.1:' + B, start: [process.execPath, FILE, B, LOG] });
  r.second = await LS.ensure({ url: 'http://127.0.0.1:' + A, start: [path.join(P.ROOT, 'no-such-program.exe')] }); r.first = await up(B);
  // one that died is started again for the next request
  const q = new OC.OpenCodeSession({ assistant: process.cwd(), log() {}, onEvent() {}, model: () => 'local/x' });
  q.here = true; q.model = 'local/x'; q.own = { url: 'http://127.0.0.1:' + A, start: [process.execPath, FILE, A, LOG] }; q.server.request = async () => null; q.server.stop = () => {};
  await q.send('hello'); r.again2 = await up(A); q.stop(); await new Promise((f) => setTimeout(f, 1200)); r.only = [await up(A), await up(B)]; LS.stop(); await new Promise((f) => setTimeout(f, 800));
  S.local.start = [path.join(P.ROOT, 'no-such-program.exe')]; r.cannot = await LS.ensure(S.local);
  const t0 = Date.now(); r.unwanted = await LS.ensure({ url: 'http://127.0.0.1:' + B, start: [process.execPath, FILE, B, LOG] }, () => {}, () => false); r.idle = !LS.started() && Date.now() - t0 < 5000;
  const fs = require('fs'), oc = path.join(process.env.NOTSKYNET_HOME, 'x', 'opencode'); fs.mkdirSync(oc, { recursive: true });
  fs.writeFileSync(path.join(oc, 'opencode.jsonc'), '{ "provider": { // mine\n "ollama": { "options": { "baseURL": "https://box/ollama/v1", }, /* x */ } } }');
  r.theirs = LS.ollamaAt({ XDG_CONFIG_HOME: path.join(process.env.NOTSKYNET_HOME, 'x'), OLLAMA_HOST: '0.0.0.0' });
  r.at = ['', '0.0.0.0', '192.168.1.5:9000', 'https://box.local', '[::]'].map((v) => LS.ollamaAt({ OLLAMA_HOST: v, XDG_CONFIG_HOME: P.ROOT }));
  r.heard = ['run full local', 'go local please', 'run on my pc', 'work offline', 'back online', 'turn off local mode', 'are you running locally?', 'local model', 'local only', 'work on my computer', 'find a local restaurant', 'run the local tests', 'what is the local time', 'back to claude'].map((t) => (L.localIntent(t) || {}).fullLocal || null);
  console.log(JSON.stringify(r)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ err: e.stack })); process.exit(1); });
"""


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return str(s.getsockname()[1])


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        f, log = os.path.join(d, "server.js"), os.path.join(d, "asked.txt")
        open(f, "w", encoding="utf-8").write(SERVER)
        r = subprocess.run(["node", "-e", JS, f, log, port(), port()], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=90, env=dict(os.environ, NOTSKYNET_HOME=d))
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            o = {"err": (r.stderr or r.stdout)[-400:]}
    if "err" in o:
        check("ran", False, o["err"])
        return
    check("with no model chosen he says where to name one", "settings file" in o["none"] and "window" not in o["none"], o["none"])
    check("an address that is not on this PC is refused", all("not on this PC" in o[k] for k in ("far", "lan")) and o["untouched"], str(o))
    check("a model Ollama does not have is said, and nothing has moved", "no model called other" in o["unknown"] and o["still"], o["unknown"])
    check("nor is one that Ollama runs on its own servers taken for local", "not on this PC" in o["away"], o["away"])
    m = o["moved"]
    check("the mind moves onto the model that was chosen", o["on"] == "" and m["harness"] == "opencode" and m["opencode"] == {"model": "ollama/mine"} and "mine" in o["line"], str(m))
    check("a voice and helpers set to a service or to Claude move here; what was on this PC stays",
          not {"voiceEngine", "frontModel", "lookModel", "pilotModel", "pilotFallback"} & set(m) and m["laneModel"] == "local:tiny" and m["hearingEngine"].startswith("server:http://127.0.0.1"), str(m))
    check("back online: everything as it was, and an Ollama that ran before still runs", o["back"] == "" and o["same"] and o["kept"], str(o))
    check("\"back to Claude\" ends it too", o["claude"], "")
    check("another model asked for meanwhile is kept, the rest comes back", o["picked"] == ["opencode/picked", "openai:tts-1@alloy", False, "opencode"] and not o["again"], str([o["picked"], o["again"]]))
    check("another server is started for it", o["other"] == "" and o["ran"] == [True, True, "local/x"], str([o["other"], o["ran"]]))
    check("...no online model is tried after it", o["chain"] == ["local/x"], str(o["chain"]))
    check("...OpenCode is told its address and what the model takes in", o["cfg"]["local"]["settings"]["baseURL"].endswith("/v1") and o["cfg"]["local"]["models"]["x"]["limit"]["context"] == 32000 and list(o["cfg"]) == ["local"], str(o["cfg"]))
    check("...and it ends with the session", o["ended"], "")
    check("a server that cannot be started is said", "did not start" in o["cannot"], o["cannot"])
    check("one nobody waits for any more is not started", "not needed" in o["unwanted"] and o["idle"], o["unwanted"])
    check("Ollama is asked where the person put it", o["at"] == ["http://127.0.0.1:11434", "http://127.0.0.1:11434", "http://192.168.1.5:9000", "https://box.local:443", "http://[::1]:11434"] and o["theirs"] == "https://box/ollama", str([o["at"], o["theirs"]]))
    check("trying another server leaves the one in use alone, and each ends by itself", "did not start" in o["second"] and o["first"] and o["only"] == [False, True], str([o["second"], o["first"], o["only"]]))
    check("a server that died is started again for the next request", o["again2"], "")
    check("the sentences are his, and other uses of the word are not", o["heard"] == ["on"] * 4 + ["off"] * 2 + ["which"] + [None] * 7, str(o["heard"]))
