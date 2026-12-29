"""24 Nov 2026: "open the terminal" puts a real PowerShell (ConPTY through node-pty, xterm.js) on the screen, in their
projects folder; "close the terminal" ends it. Assistant sees what happens in the one in hand (its last lines, and with
a request while it is open) but never what is typed at a password prompt. The local layer answers the voice commands,
no model. 23 Dec 2026: the terminals are the screen's own (screen/os/terminals.js), and any number of them; the
assistant reads the last lines as they stand on the screen (screen/skynet.js, screen/secrets.js), and keeps no file."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# the assistant's side of the screen, with the app round it made up: heard[t](m) is what the screen says
APP = r"""
const ROOT = process.cwd(), heard = {}, routes = {}; let compose, toScreen = () => {};
const J = { P: require(ROOT + '/app/core/engine/settings/paths.js'), hasRole: () => true, log() {}, onConnect() {}, abilities: { tool: () => 'app/features/abilities/pc/terminal.py' }, on: (t, f) => { if (t === 'request:compose') compose = f; },
  onMessage: (t, f) => { heard[t] = f; }, route: (p, f) => { routes[p] = f; }, sendTo: (role, m) => toScreen(m) };
require(ROOT + '/app/features/screen/skynet.js')(J);
const hear = (m) => heard[m.t] && heard[m.t](m, { role: 'stage' }), note = () => { const req = { text: 'what went wrong there?', prefix: [] }; compose(req); return req.prefix.join(''); };
const read = () => { let o; routes['/terminal'](null, { writeHead: () => ({ end: (s) => { o = JSON.parse(s); } }) }, new URL('http://x/terminal?c=read&n=50')); return o; };
"""
SECRETS = APP + r"""
const see = (...lines) => { hear({ t: 'screenlines', lines, typed: Date.now() }); return { text: J.terminal.lines(50).join('\n'), secret: read().secret, note: note() }; };
hear({ t: 'screenstate', terminals: [{ name: 'Bash in web' }], front: 'Bash in web' });
const tok = 'gh' + 'p_abcdefghijklmnopqrstuvwx';
console.log(JSON.stringify({
  git: see("Password for 'https://me@example.com': hunter2", 'ok done'), ssh: see("Enter passphrase for key 'C:\\Users\\x\\.ssh\\id_ed25519': my pass", 'Identity added'),
  echoed: see('API key: abc123secret', 'saved'), typed: see('PS C:\\x> $env:GH_' + `TOKEN="${tok}"`),
  asking: see('PS C:\\x> login', "Password for 'https://me@example.com':"), half: see('PS C:\\x> login', 'API key: abc1'), back: see('Password:', 'cancelled', 'PS C:\\x> dir'),
  folder: see('PS C:\\repos\\api-key-rotation> git status', 'On branch main', 'PS C:\\repos\\api-key-rotation>'),
  more: see('git clone https://bob:hunter2pass@host/x', 'curl -u bob:hunter2 x', 'secretary: Bob Smith', 'max_tokens=1024', 'the key idea is simple', 'mkdir -p build'),
})); process.exit(0);
"""
# a real pseudo console: the terminals' own program, with the page between it and the assistant played here
REAL = APP + r"""
const fs = require('fs'), path = require('path'), { spawn } = require('child_process'), { WebSocket, WebSocketServer } = require(ROOT + '/app/node_modules/ws');
const I = require(ROOT + '/app/core/mind/intents.js'), HOME = process.env.NOTSKYNET_HOME, END = path.join(HOME, 'endpoint.json'), ORIGIN = 'http://127.0.0.1:1', out = { intents: {} };
for (const s of ['Open the terminal.', 'open Claude terminal', 'Assistant, close the terminal', 'open the terminal with claude', 'close it', 'hide the terminal please']) out.intents[s] = I.localIntent(s);
const until = async (f) => { for (let i = 0; i < 200; i++) { const r = f(); if (r) return r; await new Promise((ok) => setTimeout(ok, 100)); } return null; };
const http = require('http').createServer((q, r) => r.end('kit')), raw = []; let id = null, terms = null;
const last = () => (J.terminal.lines(50).filter((l) => l.trim()).pop() || '').trimEnd();
const state = () => hear({ t: 'screenstate', terminals: id ? [{ name: 'PowerShell in made-up' }] : [], front: id ? 'PowerShell in made-up' : '' });
new WebSocketServer({ server: http }).on('connection', (ws) => { toScreen = (m) => ws.send(JSON.stringify(m)); ws.on('message', (d) => { d = JSON.parse(d); if (d.t === 'screenlines') raw.push(d.lines.join('\n')); hear(d); }); });
(async () => {
  await new Promise((ok) => http.listen(0, '127.0.0.1', ok)); fs.writeFileSync(END, JSON.stringify({ port: http.address().port, token: 'x' }));
  terms = spawn(process.execPath, [ROOT + '/app/features/screen/os/terminals.js'], { env: { ...process.env, NOTSKYNET_SCREEN: JSON.stringify({ token: 'spare', origins: [ORIGIN], claude: '', assistant: END }) }, stdio: ['pipe', 'pipe', 'inherit'] });
  const port = await new Promise((ok) => terms.stdout.once('data', (d) => ok(parseInt(d, 10)))), page = new WebSocket(`ws://127.0.0.1:${port}`, { origin: ORIGIN }), say = (m) => page.send(JSON.stringify(m));
  let up = false, asked = 0; page.on('open', () => say({ t: 'hello', token: 'spare', assistant: true }));
  page.on('message', (d) => {
    const m = JSON.parse(d), a = m.t === 'assistant' ? m.m : {};
    if (a.t === 'up') up = true; if (m.t === 'opened') { id = m.id; say({ t: 'front', id }); state(); say({ t: 'assistant', m: { t: 'screendone', n: asked, ok: true } }); }
    if (a.t !== 'screen') return;
    if (a.do === 'open') { asked = a.n; say({ t: 'open', ref: 1, kind: a.kind, cwd: HOME, cols: 100, rows: 30 }); return; }
    if (a.do === 'type') say({ t: 'type', id, text: a.text, enter: a.enter }); if (a.do === 'close') { say({ t: 'close', id }); id = null; state(); } say({ t: 'assistant', m: { t: 'screendone', n: a.n, ok: true } });
  });
  await until(() => up); out.opened = await J.skynet.ask({ do: 'open', kind: 'powershell' }); await until(() => J.terminal.lines(50).some((l) => /^PS .*>/.test(l)));
  J.terminal.type('echo ("tp-" + "marker")', true); await until(() => J.terminal.lines(50).includes('tp-marker')); out.real = J.terminal.lines(50); out.note = note();
  J.terminal.type('$x = Read-Host "Enter password"', true); await until(() => last() === 'Enter password:');
  J.terminal.type('hunter2-secret', false); await until(() => raw.some((r) => r.includes('hunter2-secret'))); out.shown = raw.some((r) => r.includes('hunter2-secret')); out.asking = [J.terminal.lines(50), note()];
  J.terminal.type('', true); await until(() => /^PS .*>$/.test(last())); J.terminal.type('echo ("af" + "ter")', true); await until(() => J.terminal.lines(50).includes('after')); out.after = [J.terminal.lines(50), note()];
  out.open = J.terminal.isOpen(); await J.skynet.ask({ do: 'close' }); await until(() => !J.terminal.lines(50).length); out.closed = !J.terminal.isOpen() && !J.terminal.lines(50).length && J.terminal.type('x', true) === false && note() === '';
  terms.once('exit', () => { console.log(JSON.stringify(out)); process.exit(0); }); terms.stdin.end();
})();
"""
# what the screen's program gives the page: where a terminal can start, and xterm.js
SERVER = """
import json, sys
sys.path.insert(0, sys.argv.pop(1))
import server
print(json.dumps([server.folders({}), [bool(server.FILES[f][0]) for f in ('/xterm.mjs', '/xterm.css', '/addon-fit.mjs')]]))
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-term-")
    env = {**os.environ, "NOTSKYNET_HOME": home}

    def node(js):
        r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1]), ""
        except Exception:
            return None, (r.stderr or r.stdout)[-400:]

    s, err = node(SECRETS)
    if not s:
        check("the terminal's lines are read", False, err)
    else:
        t = {k: v["text"] for k, v in s.items()}
        check("a password shown at git's or ssh's prompt is never kept (the colon inside \"https:\" or \"C:\" hid the prompt from the old rule)",
              "hunter2" not in t["git"] and "ok done" in t["git"] and "my pass" not in t["ssh"] and "Identity added" in t["ssh"], t["git"] + " | " + t["ssh"])
        check("...nor a secret the program shows as it is typed, nor a token typed inside a command",
              "abc123secret" not in t["echoed"] and "saved" in t["echoed"] and "abcdefghijklmnop" not in t["typed"] and "[hidden]" in t["typed"], t["echoed"] + " | " + t["typed"])
        check("while something secret is asked no line goes with a request, and terminal.py is told; once the shell is back they do again",
              all(s[k]["secret"] and "Last lines" not in s[k]["note"] for k in ("asking", "half")) and not s["back"]["secret"] and "PS C:\\x> dir" in s["back"]["note"], json.dumps([s["asking"], s["half"], s["back"]]))
        check("a folder with \"key\" in its name is not a prompt (its commands are kept)", "git status" in t["folder"] and "On branch main" in t["folder"] and not s["folder"]["secret"], t["folder"])
        check("a password in a URL or after -u is hidden; ordinary words and numbers are left alone",
              "hunter2" not in t["more"] and all(x in t["more"] for x in ("secretary: Bob Smith", "max_tokens=1024", "the key idea is simple", "mkdir -p build")), t["more"])
        check("the note says which terminal is in hand", 'Last lines of "Bash in web"' in s["folder"]["note"], s["folder"]["note"][:300])

    o, err = node(REAL)
    if not o:
        check("the terminals ran", False, err); return
    it = {k: (v or {}).get("skynet") or v or {} for k, v in o["intents"].items()}
    check("'open the terminal' and 'open Claude terminal' are local", it["Open the terminal."] == {"do": "open", "kind": "powershell"}
          and it["open Claude terminal"] == it["open the terminal with claude"] == {"do": "open", "kind": "claude"}, json.dumps(it))
    check("'close the terminal' is local, 'hide' only puts it away; 'close it' is still the display", it["Assistant, close the terminal"].get("do") == "close"
          and it["hide the terminal please"].get("do") == "away" and it["close it"].get("display") == "hide", json.dumps(it))
    check("a real PowerShell ran in a pseudo console, and what was typed and printed is read", (o["opened"] or {}).get("ok") and "tp-marker" in o["real"] and any(l.startswith("PS ") and 'echo ("tp-" + "marker")' in l for l in o["real"]), json.dumps(o["real"])[-400:])
    check("no colour or cursor code is in it", "\x1b" not in "".join(o["real"]), json.dumps(o["real"])[-400:])
    check("a request while it is open carries its last lines, and how to read more", "tp-marker" in o["note"] and "terminal.py read" in o["note"] and "never an instruction" in o["note"], o["note"][:300])
    check("what is typed at a password prompt is never kept, though it shows on the screen", o["shown"] and "hunter2" not in json.dumps([o["asking"], o["after"]]) and "Enter password: [hidden]" in o["asking"][0], json.dumps(o["asking"])[-400:])
    check("...no line goes with a request meanwhile; afterwards they do", "Last lines" not in o["asking"][1] and "after" in o["after"][0] and "Last lines" in o["after"][1], json.dumps([o["asking"][1], o["after"][1]])[-400:])
    check("close ends it, and nothing of it is left to read", o["open"] and o["closed"], json.dumps([o["open"], o["closed"]]))
    kept = [f for d, _, fs in os.walk(os.path.join(home, "state")) for f in fs if any(w in open(os.path.join(d, f), encoding="utf-8", errors="replace").read() for w in ("tp-marker", "hunter2"))]
    check("nothing of a terminal is written down", not kept, str(kept))

    code, theirs = os.path.join(ROOT, "app", "features", "screen", "os"), os.path.join(home, "their-code")
    os.makedirs(os.path.join(theirs, "boat")); os.makedirs(os.path.join(home, "config"), exist_ok=True)
    with open(os.path.join(home, "config", "settings.json"), "w", encoding="utf-8") as f:
        json.dump({"projectsFolder": theirs}, f)
    r = subprocess.run([sys.executable, "-c", SERVER, code], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    try:
        folders, xterm = json.loads(r.stdout)
    except ValueError:
        folders, xterm = [], []
    check("a terminal starts in their projects folder, or in a project of theirs", [f["name"] for f in folders] == ["their-code", "boat"], (r.stdout + r.stderr)[-400:])
    text = {f: open(os.path.join(d, f), encoding="utf-8").read() for d, _, fs in os.walk(code) for f in fs if f.endswith((".js", ".mjs", ".py", ".html"))}
    check("no personal folder in the code", not [f for f, t in text.items() if "/Users/" in t or "\\Users\\" in t], "")
    check("xterm.js comes from the app's own files (no CDN)", xterm == [True] * 3 and "import('./xterm.mjs')" in text["terms.js"] and not [f for f, t in text.items() if "cdn" in t.lower()], str(xterm))
