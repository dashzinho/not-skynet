"""23 Dec 2026: a mail was waiting for its yes, they asked for the weather, Assistant answered "Sunny. Shall I put it on
screen?", and their yes to that let the mail go: only what was held was known as a question (engine/guard/consent.py note_ask),
not what was asked aloud. A small session now reads which question the yes was to (engine/guard/whichyes.js). Here its answers
are given: that a stray yes is held back, that the next one counts, that it is asked with the action and the whole talk,
that a no stays a no whatever it says, and that without the app, or without an answer in time, a yes counts as before."""
import datetime as dt, http.server, json, os, subprocess, tempfile, threading, time

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")

JS = r"""
const path = require('path'), root = process.argv[1], W = require(path.join(root, 'app/core/engine/guard/whichyes.js'));
const hs = {}, logs = [], asked = [], ends = []; let route = null, reply = '', starts = 0;
const J = { P: {}, settings: {}, log: (m) => logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, route: (p, f) => { route = f; }, readBody: (req, cb) => cb(req.body),
  harnessChosen: () => 'fake', harnesses: new Map([['fake', { mini: () => ({ id: J.harnessChosen(), model: 'small', make: (o) => { let up = false; return {
    start() { up = true; starts++; }, stop() { up = false; }, alive: () => up, busy: false,
    send(t) { asked.push(t); if (reply) setTimeout(() => { o.onEvent({ k: 'text', final: true, text: reply }); o.onEvent({ k: 'end' }); }, 5); return true; } }; } }) }]]) };
W(J);
const ask = (body) => new Promise((r) => route({ body }, { writeHead() { return this; }, end: (t) => r(JSON.parse(t).other) }));
const talk = [{ role: 'assistant', text: 'Shall I send it?' }, { role: 'user', text: 'yes' }];
(async () => {
  const out = { idle: starts };
  hs['ask:waiting'].forEach((f) => f()); out.waiting = starts;
  reply = 'Put the forecast on screen.\nELSE'; out.other = await ask({ about: 'send an e-mail', talk });
  reply = 'Send the mail, nothing else was asked.\nHELD'; out.held = await ask({ about: 'send an e-mail', talk });
  reply = 'I am not sure.'; out.unsure = await ask({ about: 'x', talk }); out.empty = await ask({});
  out.payload = asked[0];
  reply = 'Something else.\nELSE'; out.both = await Promise.all([ask({ about: 'one', talk }), ask({ about: 'two', talk })]);
  J.harnesses.set('opencode', J.harnesses.get('fake')); J.harnesses.delete('fake'); J.harnessChosen = () => 'opencode'; hs['session:start'].forEach((f) => f());
  const n = asked.length; out.opencode = [await ask({ about: 'x', talk }), asked.length - n];
  J.harnesses.clear(); hs['session:start'].forEach((f) => f()); out.none = await ask({ about: 'x', talk });
  console.log(JSON.stringify(out)); process.exit();
})();
"""


class App(http.server.BaseHTTPRequestHandler):
    """the running app, as far as the guard asks it"""
    def do_POST(self):
        self.server.asked.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        body = json.dumps({"other": self.server.other}).encode()
        self.send_response(200 if self.path.startswith("/whichyes?") else 404); self.end_headers(); self.wfile.write(body)

    def log_message(self, *a):
        pass


@spoken.with_key()
def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=30)
    o = json.loads(r.stdout or "{}")
    check("its session runs only once something waits for a yes", (o.get("idle"), o.get("waiting")) == (0, 1), r.stderr[-300:])
    check("ELSE holds the yes back; HELD, anything unclear, an empty request and no model to ask do not",
          [o.get(k) for k in ("other", "held", "unsure", "empty", "none")] == [True, False, False, False, False], str(o))
    check("it is given the action and who said what", o.get("payload") == "Held action: send an e-mail\n\nAssistant: Shall I send it?\nPerson: yes", str(o.get("payload")))

    check("two held actions tried again at once are both judged", o.get("both") == [True, True], str(o.get("both")))
    check("OpenCode's own server, which waits for the guard, is not asked", o.get("opencode") == [False, 0], str(o.get("opencode")))
    app = http.server.ThreadingHTTPServer(("127.0.0.1", 0), App); app.asked, app.other = [], False
    threading.Thread(target=app.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, ASSISTANT="1", NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
            env.pop("NOTSKYNET_UNATTENDED", None)
            raw = os.path.join(home, "brain", "raw"); os.makedirs(raw)
            where = subprocess.run([PY, "-c", "import notskynet_paths as P; print(P.ENDPOINT)"], capture_output=True, text=True, env=env).stdout.strip()
            os.makedirs(os.path.dirname(where), exist_ok=True)

            def running(on):
                if on:
                    with open(where, "w", encoding="utf-8") as fh:
                        json.dump({"port": app.server_address[1], "token": "t", "pid": os.getpid()}, fh)
                elif os.path.exists(where):
                    os.remove(where)

            def say(*lines):
                time.sleep(0.6)            # (the record keeps whole seconds)
                with open(os.path.join(raw, dt.date.today().isoformat() + ".jsonl"), "a", encoding="utf-8") as fh:
                    for line in lines:
                        role, text = line.split(" ", 1)
                        fh.write(json.dumps(spoken.line({"t": round(time.time() + 0.5), "kind": "turn", "role": {"A": "assistant", "U": "user"}[role], "text": text})) + "\n")

            def goes(cmd):
                r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}), capture_output=True, text=True, env=env)
                return "deny" not in r.stdout
            cmd, yes = "git push origin main", "  # assistant-confirmed"
            running(True); app.other = True
            goes(cmd); say("A Shall I push it?", "U what's on tonight", "A A new episode. Want me to play it?", "U yes")
            check("a push does not go on the yes to an episode", not goes(cmd + yes))
            got = app.asked[-1] if app.asked else {}
            check("...it was judged with the command and all that was said since", cmd in got.get("about", "") and [e["text"] for e in got.get("talk", [])][-3:] == ["what's on tonight", "A new episode. Want me to play it?", "yes"], str(got))
            time.sleep(1.8)
            check("...the same yes, tried again, still does not count", not goes(cmd + yes))
            app.other = False; time.sleep(1.2); say("A And the push to GitHub, shall I?", "U yes")
            check("...asked about once more, it goes", goes(cmd + yes))
            check("...and that yes was read without the talk of the first one", [e["text"] for e in app.asked[-1]["talk"]] == ["And the push to GitHub, shall I?", "yes"], str(app.asked[-1]))
            time.sleep(1.2); goes("npm publish"); n = len(app.asked); say("A Shall I publish it?", "U no, wait")
            check("a no is a no, and nobody is asked about it", not goes("npm publish" + yes) and len(app.asked) == n)
            with open(os.path.join(os.path.dirname(where), "live", "yes-questions.json"), encoding="utf-8") as fh:
                left = json.load(fh)
            check("what a question was about is not kept once its yes was taken", left and not any(q["about"] for q in left if q["key"] == cmd), str(left))
            running(False); app.other = True
            goes("git push --tags"); say("A Shall I push the tags?", "U yes")
            check("without the app a yes counts by the rules alone", goes("git push --tags" + yes))
    finally:
        app.shutdown()
