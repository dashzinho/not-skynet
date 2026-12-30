"""25 Dec 2026: "the settings tab need an entirely full rework it is completely outdated". Settings is one window on
the brain's screen now (settings_window.py, settings_on_the_brain_screen.py). This is the other half: what it replaced
is gone, and not left beside it. The small settings window (its page, its address, its place among the windows), the
drawer of the old full window, the box a key was pasted in, the Models rows, the bars of the PC's load, and the
messages only those two sent. What is left of the old full window is the conversation's terminal and the display."""
import json, os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SERVER = r"""
(async () => {
const path = require('path'), http = require('http'), ROOT = process.argv[1];
const { WebSocket } = require(path.join(ROOT, 'app/node_modules/ws'));
const { EventEmitter } = require('events');
const J = Object.assign(new EventEmitter(), { P: { APP: path.join(ROOT, 'app'), WEB: path.join(ROOT, 'app/features/screen/web'), DESKTOP: path.join(ROOT, 'app/features/screen'), assistant: () => 'Mira' }, log() {} });
require(path.join(ROOT, 'app/core/engine/run/server.js'))(J);
await new Promise((r) => J.server.listen(0, '127.0.0.1', r));
const port = J.server.address().port, wait = (ms) => new Promise((r) => setTimeout(r, ms));
const get = (page) => new Promise((r) => http.get(`http://127.0.0.1:${port}${page}?t=${J.TOKEN}`, (res) => { let b = ''; res.on('data', (d) => { b += d; }); res.on('end', () => r([res.statusCode, b])); }));
const out = { settings: (await get('/settings'))[0], file: (await get('/settings.html'))[0] };
const [code, page] = await get('/'); out.main = [code, page.includes('Mira'), page.includes('%ASSISTANT%')];
// a window that still asks for the old place among the windows is one of the main kind, and is told nothing of settings
const ws = new WebSocket(`ws://127.0.0.1:${port}/?t=${J.TOKEN}&role=settings`, { origin: `http://127.0.0.1:${port}` });
await new Promise((r) => ws.on('open', r)); await wait(50);
out.role = [...J.clients].map((c) => c.role); out.has = [J.hasRole('settings'), J.hasMain()];
ws.close();
// what changes a setting is made by a part of the app only (the desk, once its list has said yes): a window that sends it changes nothing
const got = [], INNER = ['set', 'tune', 'mute', 'pcmode', 'dictationtidy', 'hush'];
for (const t of INNER) J.onMessage(t, (m, w) => got.push(`${t} from ${w ? w.role : 'the app'}`), 'inner');
J.onMessage('restart', (m, w) => got.push(`restart from ${w ? w.role : 'the app'}`));
for (const role of ['main', 'popup', 'orb']) {
  const w = new WebSocket(`ws://127.0.0.1:${port}/?t=${J.TOKEN}&role=${role}`, { origin: `http://127.0.0.1:${port}` });
  await new Promise((r) => w.on('open', r));
  for (const m of [{ t: 'set', key: 'stage', value: false }, { t: 'tune', key: 'volume', value: 0 }, { t: 'mute', on: true }, { t: 'pcmode', mode: 'max' }, { t: 'dictationtidy', value: 'model' }, { t: 'hush' }]) w.send(JSON.stringify(m));
  await wait(200); w.close();
}
out.fromWindows = got.slice(); got.length = 0;
for (const t of INNER) J.handle({ t }); J.handle({ t: 'restart' }); out.fromTheApp = got.slice();
console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    app = {}
    for d, dirs, files in os.walk(os.path.join(ROOT, "app")):
        dirs[:] = [x for x in dirs if x not in ("node_modules", "__pycache__")]
        for f in files:
            if f.endswith((".js", ".html", ".py", ".pyw", ".css", ".json", ".ps1", ".md")):
                p = os.path.join(d, f)
                app[os.path.relpath(p, ROOT).replace("\\", "/")] = open(p, encoding="utf-8", errors="replace").read()
    web = os.path.join(ROOT, "app", "features", "screen", "web")
    check("the small settings window's page is gone, and nothing in the app names it or its address", not os.path.exists(os.path.join(web, "settings.html"))
          and not [f for f, t in app.items() if "settings.html" in t or "'/settings'" in t or "role=settings" in t], str([f for f, t in app.items() if "settings.html" in t or "'/settings'" in t]))

    r = subprocess.run(["node", "-e", SERVER, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=ROOT)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the app's server runs", False, (r.stderr or r.stdout)[-400:]); o = None
    if o:
        check("the app's server has no such page any more, while the old full window is still served with the name they gave", o["settings"] == 404 and o["file"] == 404 and o["main"] == [200, True, False], str(o))
        check("there is no settings kind of window: one that asks for it is a main window like any other", o["role"] == ["main"] and o["has"] == [False, True], str(o))
        check("a window that sends what changes a setting (set, tune, mute, the PC's mode, dictation, hush) changes nothing, whatever kind it says it is", o["fromWindows"] == [], str(o["fromWindows"]))
        check("...a part of the app still hands each of them to the part that takes it, and a new session too", o["fromTheApp"] == [f"{t} from the app" for t in ("set", "tune", "mute", "pcmode", "dictationtidy", "hush", "restart")], str(o["fromTheApp"]))

    # the messages only the old window and the drawer sent: nobody takes them any more
    gone = ["model", "key", "keysfile", "agent", "local", "localmodel", "name", "signin", "doctor", "voice"]
    taken = sorted({(f, m) for f, t in app.items() for m in re.findall(r"onMessage\('(\w+)'", t) if m in gone})
    check("the messages only they sent are taken by no part: a model, a key, the keys file, the harness, full local and its model, the name, the sign-in, the health check, a voice", taken == [], str(taken))
    kept = {m for t in app.values() for m in re.findall(r"onMessage\('(\w+)'", t)}
    check("what the desk of Settings hands on is still taken where it always was", {"set", "tune", "mute", "dictationtidy", "pcmode", "hush", "restart", "settingsopen", "setting"} <= kept, str(sorted(kept)))
    inner = {m for t in app.values() for m in re.findall(r"onMessage\('(\w+)',[^\n]*?, 'inner'\);", t)} | {m for t in app.values() for m in re.findall(r"(?s)onMessage\('(\w+)', \(m\) => \{(?:(?!onMessage).)*?\}, 'inner'\);", t)}
    check("...and each of those that changes a setting is one no window can send", inner == {"set", "tune", "mute", "dictationtidy", "pcmode", "hush"}, str(sorted(inner)))

    idx = src("app", "features", "screen", "web", "index.html")
    check("the old full window has no drawer, no gear, no light or slider of a setting, no picker and no bars",
          not re.search(r"drawer|gear|scrim|class=\"tog\"|type=\"range\"|<select|t: '(?:set|tune|mute|agent|voice|hush)'|m-cpu|p-status|Headroom", idx), str(re.findall(r"drawer|gear|scrim|<select|t: '(?:set|tune|mute|agent|voice|hush)'", idx))[:200])
    check("...and what it is for is still there: the terminal of the conversation, a new session, the display, the hint of the pause that ends a request",
          all(x in idx for x in ('id="term"', "$('b-new').onclick = restart;", 'id="dframe"', "s of silence`", "silence = m.silence")), "")
    for f in ("index.html", "popup.html"):
        check(f"no page of the app has a place to type a password or a key ({f})", 'type="password"' not in src("app", "features", "screen", "web", f), "")
    main, dk = src("app", "core", "engine", "run", "main.js"), src("app", "features", "screen", "desktop.js")
    hello = re.search(r"const hello = \(\) => \(\{(.*?)\}\);", main)
    check("a window that connects is told how the app hears and the pause, and no longer the settings, the voices, the harnesses and the parts",
          bool(hello) and sorted(re.findall(r"(\w+):", hello.group(1))) == ["earReady", "earState", "silence", "t"] and "J.on('voice:changed', () => J.send(hello()))" not in main, hello.group(1) if hello else "")
    check("the PC's load is measured for no window: no bars, so no reading of the processor and no question to the graphics card", "os.cpus()" not in dk and "nvidia-smi" not in dk and "cpuPercent" not in dk
          and "J.sendTo('main', { t: 'sys', model:" in dk, "")
    check("Settings opens in one place, the brain's screen, and no browser window is started for it", "J.skynet.ask({ do: 'settings', raised, at: " in dk and "--window-size=460,860" not in dk, "")

    # a key: found or not, never taken
    models = src("app", "core", "engine", "plugs", "models.js")
    check("no part of the app puts a key into the keys file, and none opens it", "setKey" not in models and "writeFile" not in models and not [f for f, t in app.items() if "notepad" in t.lower() and "keys.json" in t], "")

    # the setting nothing read
    docs = {f: src(*f.split("/")) for f in ("README.md", "docs/DETAILS.md", "docs/ARCHITECTURE.md", "docs/PRIVACY.md", "docs/shots.js")}
    check("\"orbStyle\" is named nowhere: no code read it", not [f for f, t in {**app, **docs}.items() if "orbstyle" in t.lower() or "orb style" in t.lower()], str([f for f, t in {**app, **docs}.items() if "orbstyle" in t.lower() or "orb style" in t.lower()]))
    old = re.compile(r"settings window|settings drawer|Settings drawer|under \*\*Models\*\*|settings-models\.png|settings\.html|Models panel|Models part")
    check("the documents describe Settings as it is: no small window, no drawer, no Models panel, no picture of one", not [f for f, t in docs.items() if old.search(t)] and not os.path.exists(os.path.join(ROOT, "docs", "settings-models.png")),
          str({f: old.findall(t)[:3] for f, t in docs.items() if old.search(t)}))
    check("...and they say where it is and what it is", all(x in docs["docs/DETAILS.md"] for x in ("on the brain's screen", "**Talking**", "**Thinking**", "**By itself**", "**Routines**", "Your brain", "Apps", "Safety", "This PC")) and "open your settings" in docs["README.md"], "")
    said = [f for f, t in app.items() if f.endswith((".js", ".py", ".pyw")) and re.search(r"['\"`][^'\"`\n]*\b(?:the|his|your) settings window\b", t)]
    check("no line the app says or shows names \"the settings window\"", said == [], str(said))
