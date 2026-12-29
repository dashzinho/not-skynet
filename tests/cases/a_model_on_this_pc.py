"""23 Dec 2026: the ways to think with a model on this PC were offered and could not work. A provider here was refused
for its short key, though it needs none. A small helper's answer could go
into thinking nobody hears. And a model with a small context was given instructions longer than all it can read, so half
of them were cut without a word. Tried here against a stand-in for Ollama."""
import http.server, json, os, subprocess, sys, tempfile, threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const fs = require('fs');
const P = require('./app/core/engine/settings/paths'), PR = require('./app/features/models/claude-code/providers'), H = require('./app/core/mind/helpermodel');
fs.mkdirSync(P.CONFIG, { recursive: true });
const m = { sonnet: 'x' };
fs.writeFileSync(P.data('providers.json'), JSON.stringify({ here: { base: 'http://127.0.0.1:11434', key: 'ollama', models: m }, host: { base: 'http://localhost:9/v1', key: 'k', models: m },
  nokey: { base: 'http://127.0.0.1:11434', models: m }, far: { base: 'https://models.example.com', key: 'ollama', models: m }, trick: { base: 'https://127.0.0.1.example.com', key: 'ollama', models: m } }));
const out = { available: Object.fromEntries(PR.list({ P }).map((p) => [p.id, p.available])), token: PR.env(PR.get({ P }, 'nokey')).ANTHROPIC_AUTH_TOKEN, bodies: [] };
const ask = (value) => new Promise((done) => {
  const s = new H.HttpStream({ to: { ...H.resolve(value), base: process.env.STANDIN + '/v1' }, key: '', system: 'x', log: () => {}, onEvent: (e) => { if (e.k === 'end') done(); } });
  s.start(); s.send('hello');
});
(async () => { await ask('local:small'); await ask('openai:some-model'); console.log(JSON.stringify(out)); process.exit(0); })();
"""


def run(check):
    asked = []

    class Standin(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            asked.append((self.path, body))
            if self.path == "/api/show":
                params = {"small": "stop    \"<|end|>\"\nnum_ctx    16384", "large": "num_ctx 65536", "plain": ""}.get(body.get("model"))
                self.send_response(404 if params is None else 200); self.end_headers()
                self.wfile.write(json.dumps({"parameters": params}).encode())
                return
            self.send_response(200); self.end_headers()
            self.wfile.write(b'data: {"choices":[{"delta":{"content":"On it."}}]}\n\ndata: [DONE]\n\n')

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Standin)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    at = f"127.0.0.1:{srv.server_port}"
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), STANDIN=f"http://{at}", OLLAMA_HOST=at)
        env.pop("OLLAMA_CONTEXT_LENGTH", None)
        r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            check("the providers and a helper were tried", False, (r.stdout + r.stderr)[-400:])
            return
        check("a provider on this PC needs no key; anywhere else a short one is still no key",
              o["available"] == {"claude": True, "here": True, "host": True, "nokey": True, "far": False, "trick": False} and o["token"], str(o))
        said = [b for p, b in asked if p == "/v1/chat/completions"]
        check("a helper on a model of this PC is asked not to think first; another service is not sent what it may not know",
              [b.get("reasoning_effort") for b in said] == ["none", None], str(said))

        def doctor(model, chars=80000, **more):
            with open(os.path.join(home, "config", "settings.json"), "w", encoding="utf-8") as f:
                json.dump({"harness": "opencode", "opencode": {"model": model}}, f)
            d = os.path.join(home, "state", "marks")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "opencode.json"), "w", encoding="utf-8") as f:
                json.dump({"agents": {"assistant": {"system": "x" * chars}}}, f)
            r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "run", "doctor.py"), "--json", "--only", "harness"], capture_output=True, text=True, env={**env, **more}, encoding="utf-8", timeout=60)
            return [x for x in json.loads(r.stdout.strip().splitlines()[-1])["rows"] if "context" in x["what"] + x["why"] or "Ollama" in x["what"]]
        small, large, plain, none = doctor("ollama/small"), doctor("ollama/large"), doctor("ollama/plain"), doctor("opencode/some-free")
        check("instructions longer than the model's context are a problem, with both numbers and what to do",
              len(small) == 1 and small[0]["ok"] is False and "20,000" in small[0]["why"] and "16,384" in small[0]["why"] and "num_ctx" in small[0]["fix"], str(small))
        check("a model they fit in is well, and one that is not Ollama's is not looked at", [x["ok"] for x in large] == [True] and none == [], str([large, none]))
        check("a model that sets no context of its own is a note: what Ollama gives it depends on the card", [x["ok"] for x in plain] == [None] and "num_ctx" in plain[0]["why"], str(plain))
        check("...unless Ollama was told one for all", [x["ok"] for x in doctor("ollama/plain", OLLAMA_CONTEXT_LENGTH="8192")] == [False], "")
        check("Ollama not running, or without that model, is said, not taken for well", [x["ok"] for x in doctor("ollama/gone")] == [None] and [x["ok"] for x in doctor("ollama/small", OLLAMA_HOST="127.0.0.1:9")] == [None], "")
    srv.shutdown()
