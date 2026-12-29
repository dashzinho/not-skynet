"""28 Dec 2026: "the entire vibe of everything that happens is that it is made of millions of particles: something moves, particles
move, something appears, particles appear, something disappears, particles disappear"; they come out of the brain and go back into it.
app/features/screen/os/web/wind.js carries whatever changes on the screen as grains, drawn by the graphics card; between two gusts it keeps no
picture and draws nothing; without a graphics card (as in the other tests here) everything comes and goes as it did."""
import json, os, re, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEB = os.path.join(ROOT, "app", "features", "screen", "os", "web")

JS = r"""
const out = {}, body = new Set(), frames = []; let made = 0, drawn = 0, freed = 0, clock = 1000;
performance.now = () => clock; const uniform = {};
const gl = new Proxy({}, { get: (_, k) => (k === 'createBuffer' ? () => ({ n: ++made }) : k === 'deleteBuffer' ? () => { freed++; } : k === 'drawArrays' ? (a, b, n) => { drawn += n; } : k === 'getUniformLocation' ? (p, n) => n : k === 'getAttribLocation' ? () => 0 : /^uniform/.test(String(k)) ? (n, ...v) => { uniform[n] = v; } : /^[A-Z_]+$/.test(String(k)) ? 1 : () => ({})) });
const cv = { style: {}, width: 1, height: 1, getContext: () => gl, addEventListener() {} };
globalThis.innerWidth = 1920; globalThis.innerHeight = 1080; globalThis.devicePixelRatio = 1; globalThis.requestAnimationFrame = (f) => frames.push(f);
globalThis.document = { hidden: false, createElement: () => ({}), getElementById: () => cv, createTreeWalker() {}, body: { checkVisibility() {}, classList: { add: (c) => body.add(c), remove: (c) => body.delete(c) } } };
const wind = await import(process.argv[1]), home = () => ({ x: 960, y: 500, r: 100, ink: [1, 2, 3] });
out.before = [wind.blows(), wind.come({}), wind.shape({}), wind.plain([[0, 0, 100, 100]])];           // no graphics card yet: whoever asks does it the old way
let done = 0; wind.stir([], () => { done++; }); wind.move(null, null); out.old = [done, made];
wind.begin(home); out.on = [wind.blows(), body.has('wind')];
const a = wind.plain([[100, 100, 200, 100]]), b = wind.plain([[900, 400, 100, 100, 2, [255, 0, 0]]]);
out.shape = [a.n, a.box, a.p.every((v, i) => (i % 6 === 0 ? v >= 100 && v <= 300 : i % 6 === 1 ? v >= 100 && v <= 200 : true)), [...b.p.slice(2, 5)]];
wind.move(null, a, { ms: 1000 }); wind.move(b, null, { ms: 1000 }); wind.move(a, b, { ms: 1000 }); out.ways = wind.gusts();
const tick = (t) => { clock = t; for (const f of frames.splice(0)) f(t); };
tick(1100); out.live = [cv.width, cv.style.display, drawn, uniform.home];
tick(2100); out.rest = [cv.width, cv.style.display, wind.gusts(), frames.length, freed === made];
// the same thing sent off again while it is on its way: only the new way counts
const e = {}; wind.move(null, a, { of: e }); wind.move(null, b, { of: e }); out.again = wind.gusts().length; for (let i = 0; i < 40; i++) wind.move(null, b); out.most = wind.gusts().length; tick(9000);
wind.few(true); out.few = wind.plain([[0, 0, 1900, 1000]]).n; wind.few(false); out.many = wind.plain([[0, 0, 1900, 1000]]).n;
document.hidden = true; out.hidden = wind.blows();
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    web = tempfile.mkdtemp(prefix="wind-")
    for name in ("wind.js",):
        with open(os.path.join(WEB, name), encoding="utf-8") as f, open(os.path.join(web, "wind.mjs"), "w", encoding="utf-8") as to:
            to.write(f.read())
    r = subprocess.run(["node", "--input-type=module", "-e", JS, "file:///" + web.replace("\\", "/") + "/wind.mjs"], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the wind runs", False, (r.stdout + r.stderr)[-600:])
        return
    check("without a graphics card nothing is carried, and what was to change changes all the same", o["before"] == [False, False, None, None] and o["old"] == [1, 0], str([o["before"], o["old"]]))
    check("with one, the screen is told", o["on"] == [True, True], str(o["on"]))
    check("a shape is points inside what it is the shape of, in its colour", o["shape"][0] > 5000 and o["shape"][1] == [100, 100, 200, 100] and o["shape"][2] and o["shape"][3] == [1, 0, 0], str(o["shape"]))
    check("what appears comes, what goes goes, what moves moves", [w[0] for w in o["ways"]] == ["come", "go", "move"], str(o["ways"]))
    check("it is drawn over the whole screen while it blows, from where the brain is", o["live"][0] == 1920 and o["live"][1] == "block" and o["live"][2] > 0 and o["live"][3] == [960, 500], str(o["live"]))
    check("then there is no picture kept, nothing drawn and nothing left on the graphics card", o["rest"] == [1, "none", [], 0, True], str(o["rest"]))
    check("a thing sent off again has one way, and there are never more than twelve", o["again"] == 1 and o["most"] == 12, str([o["again"], o["most"]]))
    check("fewer grains in the light mode, and none while nobody can see the screen", o["few"] == 14000 and o["many"] == 60000 and o["hidden"] is False, str([o["few"], o["many"], o["hidden"]]))
    # what a shown page runs to tell where its words are is written inside a text: its own backslashes must survive that
    text = open(os.path.join(WEB, "assistant.js"), encoding="utf-8").read()
    m = re.search(r"const SHAPE = (`[\s\S]*?`);", text)
    r = subprocess.run(["node", "-e", "const s = eval(process.argv[1]); new Function(s); console.log(s.includes('matchAll(/\\\\S+/g)'), !/<\\/script/i.test(s))", m.group(1) if m else "''"], capture_output=True, text=True, timeout=30)
    check("the piece a shown page tells its words with is whole", r.stdout.split() == ["true", "true"], (r.stdout + r.stderr)[-300:])
