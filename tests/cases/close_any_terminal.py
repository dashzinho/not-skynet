"""24 Dec 2026: terminal.py close always asked the screen for a PowerShell terminal, so a Claude terminal could not be
closed with it, and the no it got was printed as "Not opened". Now: the one in front whatever runs in it, one of a kind,
or all. The real terminal.py and the app's real route run here; the app round them and the screen are made up."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUSY = "Claude is still working in boat. Say close it anyway to end it."
APP = r"""
const fs = require('fs'), path = require('path'), ROOT = process.cwd(), heard = {}, routes = {}, BUSY = process.argv[1]; let asked = [];
const answer = (m) => (m.do === 'close' && m.kind === 'claude' ? { ok: false, say: BUSY } : { ok: true, say: m.do !== 'close' ? '' : m.all ? 'Terminals closed.' : 'Terminal closed.' });
const J = { P: require(ROOT + '/app/core/engine/settings/paths.js'), hasRole: () => true, log() {}, onConnect() {}, on() {}, abilities: { tool: () => '' }, onMessage: (t, f) => { heard[t] = f; }, route: (p, f) => { routes[p] = f; },
  sendTo: (role, m) => { const { t, n, ...rest } = m; asked.push(rest); setImmediate(() => heard.screendone({ t: 'screendone', n, ...answer(m) }, { role: 'stage' })); } };
require(ROOT + '/app/features/screen/skynet.js')(J);
const http = require('http').createServer((q, r) => {
  const url = new URL(q.url, 'http://x');
  if (url.pathname === '/asked') { r.end(JSON.stringify(asked)); asked = []; return; }
  if (routes[url.pathname]) routes[url.pathname](q, r, url); else r.writeHead(404).end();
});
http.listen(0, '127.0.0.1', () => { fs.writeFileSync(path.join(process.env.NOTSKYNET_HOME, 'state', 'endpoint.json'),JSON.stringify({ port: http.address().port, token: 'x' })); console.log(http.address().port); });
process.stdin.on('end', () => process.exit(0)).resume();
"""


def run(check):
    import urllib.request
    home = tempfile.mkdtemp(prefix="assistant-close-")
    os.makedirs(os.path.join(home, "state"))
    env = {**os.environ, "NOTSKYNET_HOME": home, "NOTSKYNET_ROOT": ROOT, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")}
    for k in ("NOTSKYNET_UNATTENDED", "NOTSKYNET_STATE", "NOTSKYNET_KEY"):
        env.pop(k, None)
    app = subprocess.Popen(["node", "-e", APP, BUSY], cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        port = app.stdout.readline().strip()
        if not port.isdigit():
            check("the made-up app started", False, port); return

        def term(*a):
            """What terminal.py says and ends with, and what the screen was asked."""
            r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "abilities", "pc", "terminal.py"), *a], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/asked", timeout=10) as f:
                return (r.stdout + r.stderr).strip(), r.returncode, json.loads(f.read())

        got = term("close")
        check("close, with no word, is the one in front whatever runs in it: no kind is sent", got == ("Terminal closed.", 0, [{"do": "close"}]), str(got))
        got = term("close", "Bash")
        check("close bash closes one of that kind", got == ("Terminal closed.", 0, [{"do": "close", "kind": "bash"}]), str(got))
        got = term("close", "all")
        check("close all closes them all", got == ("Terminals closed.", 0, [{"do": "close", "all": True}]), str(got))
        got = term("close", "claude")
        check("a Claude still working is not closed: a no, with its reason, and never \"Not opened\"",
              got == ("Not closed: " + BUSY, 1, [{"do": "close", "kind": "claude"}]), str(got))
        got = term("close", "everything")
        check("a word it does not know closes nothing, and says what it can close", got[1:] == (1, []) and got[0].startswith("Close which?"), str(got))
        got = [term("open"), term("open", "bash"), term("claude")]
        check("opening is as before", got == [("Terminal open.", 0, [{"do": "open", "kind": k}]) for k in ("powershell", "bash", "claude")], str(got))
    finally:
        app.stdin.close()
        try:
            app.wait(timeout=10)
        except subprocess.TimeoutExpired:
            app.kill()
