"""19 Dec 2026: the second lane, the screen pilot and the second look are each a small session, and that session
could only be Claude Code's. Someone who thinks with another harness, or has no Claude login, had none of the three.
Their model can now be any program or service that speaks the OpenAI chat protocol ("laneModel": "openai:...",
"openrouter:...", "local:...", "server:ADDRESS#MODEL": app/core/mind/helpermodel.js), with the session's own rules
unchanged. Tried here against a small server on this PC."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const http = require('http'), path = require('path'), fs = require('fs'), os = require('os');
const root = process.argv[2];
const H = require(path.join(root, 'app/core/mind/helpermodel.js'));
const { MiniSession } = require(path.join(root, 'app/features/models/claude-code/minisession.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const out = {}, seen = [];
  let mode = 'ok';
  const srv = http.createServer((q, r) => {
    let b = ''; q.on('data', (d) => b += d); q.on('end', () => {
      seen.push({ url: q.url, auth: q.headers.authorization || null, body: JSON.parse(b) });
      if (mode === 'down') { r.writeHead(500); r.end('no'); return; }
      r.writeHead(200, { 'content-type': 'text/event-stream' });
      const say = (t) => r.write('data: ' + JSON.stringify({ choices: [{ delta: { content: t } }] }) + '\n\n');
      if (mode === 'slow') { say('On '); return; }           // never finishes: it is interrupted
      say('On '); say('it.');
      r.write('data: ' + JSON.stringify({ choices: [], usage: { prompt_tokens: 40, completion_tokens: 3, total_tokens: 43 } }) + '\n\n');
      r.end('data: [DONE]\n\n');
    });
  });
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  const at = `http://127.0.0.1:${srv.address().port}`;
  // ---- how a model setting is read ----
  out.remote = [H.remote('haiku'), H.remote('sonnet'), H.remote(''), H.remote('openai:gpt-x'), H.remote('openrouter:a/b'), H.remote('local:qwen3:14b'), H.remote('server:' + at + '#m')];
  out.resolved = [H.resolve('openai:gpt-x'), H.resolve('openrouter:vendor/model-1'), H.resolve('local:qwen3:14b'), H.resolve('server:' + at + '/#m')];
  out.refused = ['server:http://models.example.com#m', 'server:localhost#m', 'server:http://me:pw@127.0.0.1:1#m', 'openai:', 'openai:bad name', 'server:' + at].map((v) => H.resolve(v).error || '');
  out.https = !H.resolve('server:https://models.example.com#m').error && !H.resolve('server:http://192.168.1.9:8080#m').error;
  const cfg = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-keys-'));
  fs.writeFileSync(path.join(cfg, 'keys.json'), JSON.stringify({ openrouter: 'or-key', helpers: '' }));
  out.keys = [H.key('openrouter', cfg, {}), H.key('openai', cfg, {}), H.key('server', cfg, {}), H.key('openai', cfg, { NOTSKYNET_HELPERS_KEY: 'env-key' })];
  // ---- a small session on such a model: the same session, no Claude Code ----
  const logs = [], deltas = [], rows = [];
  class S extends MiniSession { _event(ev) { if (ev.k === 'delta') { deltas.push(ev.text); return; } super._event(ev); } }
  const mk = (extra) => new S({ name: 'lane', model: 'server:' + at + '#tiny', system: 'Write one line.', renewAfter: 50, restRetryMs: 3600e3, log: (m) => logs.push(m), env: { NOTSKYNET_HELPERS_KEY: 'k-77', NOTSKYNET_KEY: 'app-secret' }, meter: (r) => rows.push(r), ...extra });
  let s = mk({ deltas: true });
  s.start();
  out.started = !!s.s && s.s.alive();
  const a = await s.asked('press the equals button', 3000);
  const b = await s.asked({ text: 'and now?', images: [{ type: 'image/jpeg', data: 'SlBH' }] }, 3000);
  out.first = a; out.second = b; out.deltas = deltas.slice();
  out.req1 = seen[0]; out.req2 = seen[1];
  out.noSecret = !JSON.stringify(seen).includes('app-secret');
  // interrupted on purpose: nothing said, and no failure counted
  mode = 'slow';
  const w = s.asked('take your time', 3000); await sleep(150); s.s.interrupt(); out.cut = await w; out.failsAfterCut = s.fails;
  // a server that cannot answer: never its answer, and off after three
  mode = 'down';
  out.down = []; for (let i = 0; i < 3; i++) { out.down.push((await s.asked('hello', 3000)).why); await sleep(20); }
  out.off = s.off; out.offAsk = (await s.asked('hello', 500)).why;
  s.stop(); s._meter(true);
  out.metered = rows.length > 0 && rows.every((r) => Object.values(r).every((v) => typeof v === 'number'));
  // a setting that cannot be used: said once, and nothing is started
  const bad = new S({ name: 'lane', model: 'server:http://models.example.com#m', system: 'x', renewAfter: 5, restRetryMs: 1e6, log: (m) => logs.push(m) });
  bad.start(); bad.start();
  out.bad = { started: !!bad.s, said: logs.filter((l) => l.includes('https')).length };
  // a Claude model with no Claude Code is still nothing (as before)
  const none = new S({ name: 'lane', model: 'haiku', system: 'x', renewAfter: 5, restRetryMs: 1e6, log: () => {} }); none.start(); out.none = !!none.s;
  out.logs = logs.join('|');
  srv.close();
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "t.js")
        open(f, "w", encoding="utf-8").write(JS)
        r = subprocess.run(["node", f, ROOT], capture_output=True, text=True, timeout=90, encoding="utf-8", errors="replace")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("a small session runs on a model that is not Claude Code's", False, (r.stderr or r.stdout)[-400:])
        return
    check("a Claude model's name is told from a model somewhere else", o["remote"] == [False, False, False, True, True, True, True], str(o["remote"]))
    rs = o["resolved"]
    check("OpenAI, OpenRouter, a model Ollama holds here and any server each have their address", rs[0]["base"] == "https://api.openai.com/v1" and rs[1]["base"] == "https://openrouter.ai/api/v1" and rs[1]["model"] == "vendor/model-1"
          and rs[2]["base"] == "http://127.0.0.1:11434/v1" and rs[2]["model"] == "qwen3:14b" and rs[3]["base"].endswith("/v1") and rs[3]["local"], str(rs))
    check("plain http off this PC and the home network, an address that is none, a password in it, no model: each refused in words", all(o["refused"]) and "https" in o["refused"][0] and o["https"], str(o["refused"]))
    check("the key is the person's: the service's own in keys.json, the environment first, none for a server that needs none", o["keys"] == ["or-key", "", "", "env-key"], str(o["keys"]))
    check("the session starts without Claude Code and answers", o["started"] and o["first"] == {"text": "On it.", "why": ""} and o["second"]["text"] == "On it.", str(o["first"]))
    q1, q2 = o["req1"], o["req2"]
    check("it is sent its instructions and the words, to that model, with the person's key and no tool to use",
          q1["url"] == "/v1/chat/completions" and q1["auth"] == "Bearer k-77" and q1["body"]["model"] == "tiny" and q1["body"]["stream"] is True and "tools" not in q1["body"]
          and q1["body"]["messages"] == [{"role": "system", "content": "Write one line."}, {"role": "user", "content": "press the equals button"}] and q1["body"]["max_tokens"] <= 600, str(q1)[:300])
    m2 = q2["body"]["messages"]
    check("the next request carries the conversation so far, and a picture goes as a picture", [m["role"] for m in m2] == ["system", "user", "assistant", "user"] and m2[2]["content"] == "On it."
          and m2[3]["content"][0]["type"] == "image_url" and m2[3]["content"][0]["image_url"]["url"] == "data:image/jpeg;base64,SlBH" and m2[3]["content"][1] == {"type": "text", "text": "and now?"}, str(m2)[:300])
    check("its words arrive piece by piece for a user that acts on lines (the pilot)", o["deltas"][:2] == ["On ", "it."], str(o["deltas"]))
    check("none of the app's own keys reach it", o["noSecret"], "")
    check("interrupted on purpose, it said nothing and that is not a failure", o["cut"]["text"] == "" and o["failsAfterCut"] == 0, str(o["cut"]))
    check("a server that cannot answer is never the answer, and after three it is off", o["down"][:2] == ["error", "error"] and o["down"][2] in ("error", "gone") and o["off"] is True and o["offAsk"] == "off", str(o["down"]))
    check("what it used is counted in numbers only", o["metered"], "")
    check("a setting that cannot be used is said once and starts nothing", o["bad"] == {"started": False, "said": 1}, str(o["bad"]))
    check("a Claude model without Claude Code is still nothing, as before", o["none"] is False, "")
    src = {n: open(os.path.join(ROOT, "app", "core", "mind", n), encoding="utf-8").read() for n in ("lane.js", "pilot.js", "secondlook.js")}
    check("the lane, the pilot and the second look start without Claude Code when their model is somewhere else", all("helper.fill(J, '" in s for s in src.values()), "")
