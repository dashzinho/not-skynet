"""26 Dec 2026: charts can stand in the room as solid bodies (app/features/screen/web/space.js). Only on a page that asks for it, and
only on his own screen: every other chart, and every pop-up, is as flat as it was. The page gets it before the kit that uses it."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const fs = require('fs'), ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : () => ({ addColorStop() {} })), set: (t, k, v) => { t[k] = v; return true; } });
const out = []; let stage = false, asks = false;
global.window = global; global.addEventListener = () => {}; global.requestAnimationFrame = () => 1; global.innerWidth = 1000; global.innerHeight = 800;
global.document = { body: { classList: { contains: (c) => c === 'k-stage' && stage }, style: { setProperty() {} } }, addEventListener() {}, createElement: () => ({ getContext: () => ctx, style: {} }), querySelector: () => (asks ? {} : null) };
(0, eval)(fs.readFileSync('app/features/screen/web/space.js', 'utf8'));
for ([stage, asks] of [[false, false], [false, true], [true, false], [true, true]]) out.push(kSpace.on());
console.log(JSON.stringify(out));"""


def run(check):
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
    check("depth is for a page on his screen that asks for it, and for no other", r.stdout.strip() and json.loads(r.stdout) == [False, False, False, True], r.stdout + r.stderr[-400:])
    rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()  # noqa: E731
    bridge, css, server = rd("app", "features", "screen", "os", "bridge.js"), rd("app", "features", "screen", "web", "stage-kit.css"), rd("app", "core", "engine", "run", "server.js")
    check("the screen gets it before the kit, a pop-up not at all", "`${space}\\n${js}`" in bridge and "'/space.js':" in server and "space.js" not in rd("app", "features", "screen", "web", "popup.html"))
    depth = css[css.index("---- depth"):]
    check("a page that does not ask keeps its tiles as they were", depth.count("body.k-stage") == depth.count("body.k-stage:has([data-3d])") > 5)
    check("he is told of it, and when not to use it", "data-3d" in rd("docs", "screen-kit.md"))
