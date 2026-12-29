"""The screen works with no assistant running, so it has its own tests (tests/screen): the program that serves it, its
terminals (a real PowerShell each) and the way to the assistant. They run here with everything else.

Other cases use page() from here: the real page (app/features/screen/os/web) in node, on a made-up document and clock."""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.join(ROOT, "tests", "screen")
WEB = os.path.join(ROOT, "app", "features", "screen", "os", "web")

# What the page finds in a browser, as small as it can be. For the script that is run on it:
#   app(m)       the assistant's app sends m to its screen      sent   what the page told the app, in order
#   pass(ms)     time goes by, with its timers and pictures     net.asked   what the page fetched, net.frames   pictures drawn
#   words(id)    what stands in that part of the page           pane(name), from(name, m)   a frame of what he shows, a message out of it
DOM = r"""
const fs = require('fs'), path = require('path'), { pathToFileURL } = require('url'), WEB = process.argv[1];
const sent = [], net = { asked: [], frames: 0, socket: null }, on = {}, set = (k, value) => Object.defineProperty(globalThis, k, { value, configurable: true, writable: true });
let now = 0, last = 0; const due = new Map(), later = (f, ms, every) => { due.set(++last, { f, at: now + (ms || 0), every }); return last; }, real = setImmediate, birth = Date.now();
set('setTimeout', (f, ms) => later(f, ms)); set('setInterval', (f, ms) => later(f, ms, ms)); set('clearTimeout', (n) => due.delete(n)); set('clearInterval', (n) => due.delete(n));
set('requestAnimationFrame', (f) => later(() => { net.frames++; f(now); }, 16)); set('performance', { now: () => now }); Date.now = () => birth + now;
const rest = async () => { for (let i = 0; i < 6; i++) await new Promise((ok) => real(ok)); };
const pass = async (ms) => { const end = now + ms; for (;;) {
  let n = 0; for (const [k, d] of due) if (d.at <= end && (!n || d.at < due.get(n).at)) n = k;
  if (!n) break; const d = due.get(n); now = Math.max(now, d.at); if (d.every) d.at = now + d.every; else due.delete(n); d.f(); await rest();
} now = end; };
class El {
  constructor(tag) { Object.assign(this, { tagName: tag.toUpperCase(), kids: [], dataset: {}, attrs: {}, on: {}, names: new Set(), up: null, scrollTop: 0, clientHeight: 800, offsetHeight: 100, style: { setProperty(k, v) { this[k] = v; } } });
    if (tag === 'iframe') this.contentWindow = { got: [], postMessage(m) { this.got.push(m); } };
    this.classList = { add: (...c) => c.forEach((x) => this.names.add(x)), remove: (...c) => c.forEach((x) => this.names.delete(x)), contains: (c) => this.names.has(c), toggle: (c, yes = !this.names.has(c)) => (yes ? this.names.add(c) : this.names.delete(c)) }; }
  get className() { return [...this.names].join(' '); } set className(v) { this.names = new Set(String(v).split(' ').filter(Boolean)); }
  get children() { return this.kids.filter((k) => k instanceof El); } get firstElementChild() { return this.children[0]; } get lastElementChild() { return this.children.at(-1); } get lastChild() { return this.kids.at(-1); }
  get textContent() { return this.kids.map((k) => (k instanceof El ? k.textContent : k)).join(''); } set textContent(t) { this.kids = [String(t)]; }
  append(...k) { for (const x of k) { if (x instanceof El) x.up = this; this.kids.push(x instanceof El ? x : String(x)); } } replaceChildren(...k) { this.kids = []; this.append(...k); }
  remove() { if (this.up) this.up.kids = this.up.kids.filter((k) => k !== this); } replaceWith(x) { this.up.kids[this.up.kids.indexOf(this)] = x; x.up = this.up; }
  all() { return this.children.flatMap((k) => [k, ...k.all()]); } querySelector(q) { return this.all().find((k) => k.tagName === q.toUpperCase()) || null; } querySelectorAll(q) { return this.all().filter((k) => k.tagName === q.toUpperCase()); }
  setAttribute(k, v) { this.attrs[k] = v; } addEventListener(t, f) { (this.on[t] = this.on[t] || []).push(f); } focus() {} setPointerCapture() {}
  getContext(kind) { return kind === '2d' ? new Proxy({ canvas: this }, { get: (t, k) => (k in t ? t[k] : () => ({ addColorStop() {}, width: 10 })), set: () => true }) : null; }
}
const ids = Object.fromEntries([...fs.readFileSync(path.join(WEB, 'index.html'), 'utf8').matchAll(/<(\w+)[^>]*? id="(\w+)"/g)].map(([, tag, id]) => [id, new El(tag)])); ids.time.append(new El('b'), new El('span'));
set('document', { getElementById: (id) => ids[id] || null, createElement: (t) => new El(t), body: new El('body'), getElementsByTagName: () => [], hasFocus: () => true, hidden: false });
set('window', globalThis); set('addEventListener', (t, f) => { (on[t] = on[t] || []).push(f); }); set('location', { search: '?assistant', reload() {} }); set('innerWidth', 1920); set('innerHeight', 1080);
set('localStorage', { getItem: () => null, setItem() {} }); set('crypto', require('crypto').webcrypto); set('parent', {});
set('DOMParser', class { parseFromString(html) { return { querySelector: () => { const m = /<(?:h1|h2|title)[^>]*>([^<]*)/.exec(html); return m && { textContent: m[1] }; } }; } });
const PAGES = [['harbour', 'project', ['mika']], ['mika', 'person', ['harbour']]].map(([id, type, near]) => ({ id, type, near, title: id, summary: 'About ' + id, latest: '', updated: '2026-05-02', points: 1 }));
set('fetch', async (u) => { net.asked.push(u); const p = u.split('?')[0], told = p === '/api/brain' && /have=v1/.test(u);
  const o = { '/api/brain': { version: 'v1', pages: PAGES }, '/api/plugs': { plugs: [{ name: 'Claude Code', says: 'learns from it', wrong: '' }, { name: 'Other', says: '', wrong: 'not heard' }], reads: 'Next at 22:00.', wrong: [] }, '/api/terminals': { folders: [], assistant: 'Nova', build: 0, url: 'ws://x', token: 'spare' } }[p]; return { ok: !!o, status: told ? 204 : o ? 200 : 404, headers: { get: () => '1' }, json: async () => o }; });
set('WebSocket', class { constructor() { this.readyState = 1; net.socket = this; later(() => this.onopen(), 1); } send(s) { const m = JSON.parse(s); if (m.t === 'assistant') sent.push(m.m); } });
const app = async (m) => { net.socket.onmessage({ data: JSON.stringify({ t: 'assistant', m }) }); await rest(); };
const words = (id) => ids[id].textContent.replace(/\s+/g, ' ').trim();
const pane = (name) => ids.wins.all().filter((e) => e.dataset.p === name).at(-1)?.children[0];
const from = async (name, m) => { for (const f of on.message) f({ source: pane(name).contentWindow, data: m }); await rest(); };
const show = async (name, html, id = 'page.html') => { await app({ t: 'stage', pane: name, open: true, id, html, v: 1 }); const got = pane(name).contentWindow.got; await from(name, { t: 'frame', n: pane(name).src.split('?')[1] }); await from(name, { t: 'ready' }); return got.filter((m) => m.t === 'page').at(-1)?.html; };
(async () => {
  await import(pathToFileURL(path.join(WEB, 'app.js'))); await rest(); await pass(50);
  if (!process.env.ALONE) await app({ t: 'up', kit: { css: '', scss: '', js: '/* the kit */' } });
"""


def page(js, **env):
    """What `js` puts in `out`, run on the page. -> (out, what went wrong)"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        web = os.path.join(d, "web")
        shutil.copytree(WEB, web)                          # (the terminals' own parts are installed apart: two that do nothing)
        open(os.path.join(web, "xterm.mjs"), "w").write("export class Terminal {}")
        open(os.path.join(web, "addon-fit.mjs"), "w").write("export class FitAddon {}")
        shutil.copyfile(os.path.join(ROOT, "app", "features", "writing", "page.js"), os.path.join(web, "writing.js"))
        open(os.path.join(d, "run.cjs"), "w", encoding="utf-8").write(DOM.replace("process.argv[1]", "process.argv[2]") + "const out = {};\n" + js
            + "\nconsole.log(JSON.stringify(out)); process.exit(0); })().catch((e) => { console.error(e); process.exit(1); });")
        r = subprocess.run(["node", os.path.join(d, "run.cjs"), web], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, **env}, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except (ValueError, IndexError):
        return None, (r.stderr or r.stdout)[-600:]


def run(check):
    def python():
        r = subprocess.run([sys.executable, os.path.join(HERE, "test_screen.py")], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"}, timeout=300)
        return r.returncode == 0 and re.search(r"Ran [1-9]", r.stderr), r.stderr

    def node(name):
        r = subprocess.run(["node", "--test", "--test-force-exit", os.path.join(HERE, name + ".test.js")], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=400)
        return r.returncode == 0 and re.search(r"\bpass [1-9]", r.stdout), r.stdout + r.stderr
    with ThreadPoolExecutor(3) as pool:
        at_work = {"its program": pool.submit(python)}
        for name, needs in (("bridge", "ws"), ("terminals", "node-pty")):
            if os.path.isdir(os.path.join(ROOT, "app", "node_modules", needs)):
                at_work[name] = pool.submit(node, name)
            else:
                check(f"SKIPPED, {needs} is not installed (npm ci in the app folder): tests/screen/{name}.test.js", True)
        for name, one in at_work.items():
            ok, said = one.result()
            check(f"the screen's own tests pass: {name}", ok, said[-900:])
    o, err = page("""
      out.lost = words('nobrain'); out.fresh = words('new'); const was = net.asked.length; await pass(60000);
      out.asked = net.asked.slice(was).filter((u) => !/^\\/api\\/(brain\\?have=v1|plugs)$/.test(u)); out.plugs = words('plugs');
      const doc = await show('full', '<h1>Boats</h1>'); out.kit = doc.includes('/* the kit */'); out.sandbox = pane('full').attrs.sandbox;""")
    check("the page itself runs: the brain's pages are there, and what is shown stands in a frame of nobody's", o and o["lost"] == "" and "harbour" in o["fresh"] and o["asked"] == [] and o["plugs"] == "Plugged inClaude Codelearns from itOthernot heardNext at 22:00.Hide the brainOnly the core staysGet to know meWhat the brain may read by itselfSettingsHow it talks, what it may do, how it stands" and o["kit"]
          and o["sandbox"] == "allow-scripts", err or str(o))
    o, err = page("""
      const body = document.body.classList, press = async (key) => { for (const f of on.keydown) f({ key, target: {}, preventDefault() {} }); await rest(); }, up = (id) => ids[id].classList.contains('fresh');
      const home = { t: 'home', h: { needs: [], doing: [], ahead: [{ when: '18:00', text: 'Dentist' }], weather: { now: '8', sky: 'rain' }, cards: [] } };
      await pass(45000); out.rest = [body.contains('glance'), up('home')]; await app(home); out.later = up('home');
      home.h = { ...home.h, needs: [{ text: 'Did you?', tag: 'I asked', loose: true }] }; await app(home); out.loose = up('home');
      await app({ t: 'state', d: { ear: 'standby', cap: { ready: [{ name: 'Old', mins: 643, parked: true, done: 1, left: 4 }, { name: 'Just', mins: 0 }], ask: { text: 'Send it?', mins: 2 } } } }); out.jobs = ids.doing.children.map((j) => j.className);
      home.h = { ...home.h, needs: [{ text: 'Send it?', tag: 'your yes' }] }; await app(home); out.needs = [up('home'), ids.home.children.filter((s) => s.classList.contains('fresh')).map((s) => s.children[0].textContent), body.contains('glance')];
      await pass(41000); await app(home); out.once = up('home'); home.h = { ...home.h, ahead: [{ when: '18:00', text: 'Dentist', soon: true }] }; await app(home); out.soon = up('home'); await pass(41000);
      const clock = Date.now; Date.now = () => clock() + 3 * 3600e3; await app(home); out.again = up('home'); await pass(41000);
      await press(' '); out.space = body.contains('glance'); await pass(61000); out.gone = body.contains('glance'); await press(' '); await press('Escape'); out.esc = body.contains('glance');
      await app({ t: 'screen', n: 1, do: 'glance' }); out.said = body.contains('glance'); await app({ t: 'screen', n: 2, do: 'brain' }); out.brain = body.contains('glance');
      const word = () => ids.plugs.all().filter((e) => e.tagName === 'BUTTON').map((e) => e.textContent).find((t) => /the brain/.test(t) && /core/.test(t)), told = () => sent.filter((m) => m.t === 'screendone').at(-1);
      out.bare = [word()]; await app({ t: 'screen', n: 3, do: 'brain', off: true }); out.bare.push(word(), told()?.ok); await app({ t: 'screen', n: 4, do: 'brain' }); out.bare.push(word());
      const ask = async (m) => { await app({ t: 'screen', n: 5, ...m }); await pass(30); const d = told(); return [d.ok, d.say || '', ids.wins.children.length]; };
      out.light = [await ask({ do: 'light', name: 'harbour' }), await ask({ do: 'light', name: 'harbour', to: 'mika' }), await ask({ do: 'light', name: 'harbour | mika' }), await ask({ do: 'light', name: 'zebra' }), await ask({ do: 'light', off: true })];
      await ask({ do: 'light', name: 'harbour' }); const { ui } = await import(pathToFileURL(path.join(WEB, 'base.js'))); out.lasts = [!!ui.focus]; await pass(61000); out.lasts.push(!!ui.focus);
      out.turn = [await ask({ do: 'turn', way: 'left' }), await ask({ do: 'turn', way: 'in' }), await ask({ do: 'used', name: 'mika' }), await ask({ do: 'used', name: 'nobody' })].map((x) => x[0]);
      const win = await import(pathToFileURL(path.join(WEB, 'windows.js'))), lies = () => ui.wins.map((w) => [+(w.turn * 180 / Math.PI).toFixed(1), w.el.classList.contains('facing')]);
      const w = win.open('Boats', '#fff'); win.show(w); const [x, y, bw, bh] = w.slot; out.stands = [lies()[0], w.box[0] === x, w.box[2] < bw];
      win.point((x + bw - 2) * ui.U, (y + bh / 2) * ui.U); await pass(40); out.stands.push(lies()[0][1]); win.point(); await pass(40); out.stands.push(lies()[0][1]); win.fill(w); out.stands.push(Math.abs(lies()[0][0])); win.shut(w);
      const at = () => ids.back.children.map((b) => b.textContent), order = async (o) => { await app({ t: 'screen', n: 9, ...o }); return told()?.ok; }, put = async (id, title) => app({ t: 'stage', pane: 'full', open: true, id, html: `<h1>${title}</h1>`, v: 1 });
      await put('a.html', 'Tides'); out.over = []; for (const on of [true, false]) { await from('full', { t: 'over', on }); await pass(40); out.over.push(ui.near.at(-1).el.classList.contains('facing')); }
      out.deep = [await order({ do: 'depth', back: true }), at(), ui.shown]; await put('b.html', 'Winds'); out.deep.push(at(), ui.near.map((x) => x.name));
      await order({ do: 'docked', names: [], back: [{ id: '7', name: 'Player', from: [.5, 0, 1, 1], pic: 'data:x' }] }); out.deep.push(at(), ids.stills.children.length); ids.back.children[1].onclick(); out.asked = sent.filter((m) => m.t === 'front');
      await order({ do: 'docked', names: ['Player'], back: [] }); out.deep.push(at()); out.named = [await order({ do: 'depth', back: false, name: 'nothing' }), await order({ do: 'depth', back: false, name: 'tides' }), at(), ui.near.length];
      out.every = [await order({ do: 'depth', back: true, all: true }), at(), await order({ do: 'depth', back: false, all: true }), at()];""")
    check("at rest there is only the brain: what needs them or is about to be comes by itself, for a moment, once in some hours", o and o["rest"] == [False, False] and not o["later"] and o["needs"] == [True, ["Needs you"], False]
          and not o["once"] and o["soon"] and o["again"], err or str(o))
    css = open(os.path.join(ROOT, "app", "features", "screen", "os", "web", "look.css"), encoding="utf-8").read()
    check("...no loose end of a talk, and nothing that lies there for later: only a question of his, and what has just become ready", o and not o["loose"] and o["jobs"] == ["job ask", "job ready", "job ready new"]
          and "body:not(.glance, .work) :is(#open, .job:not(.ask, .new)) { opacity: 0; display: none; transition: opacity .6s, display .6s allow-discrete }" in css and "#home .loose" in css, err or str(o))
    check("the pages can be hidden, by a word or the button, and come back the same way", o and o["bare"] == ["Hide the brainOnly the core stays", "Show the brainOnly the core is there now", True, "Hide the brainOnly the core stays"], err or str(o))
    check("a window stands turned toward the brain, within its place, faces who points at it, and is straight when it fills the screen", o and o["stands"] == [[-9, False], True, True, True, False, 0], err or str(o))
    check("...and so does what he shows, when the pointer is over his page", o and o["over"] == [True, False], err or str(o))
    check("what he shows can be sent to the back of the room, and something new then has the front while the first stays there", o and o["deep"][:5] == [True, ["Tides"], 0, ["Tides"], ["Winds"]], err or str(o))
    check("...an app of theirs that is at the back stands beside it, a press on it asks for that app, and it is gone from there when it is in front", o and o["deep"][5:] == [["Tides", "Player"], 1, ["Tides"]] and o["asked"] == [{"t": "front", "id": "7"}], err or str(o))
    check("...brought forward by its name, never something else for a name that is not there, and all of it at once", o and o["named"] == [False, True, [], 2] and [sorted(x) if isinstance(x, list) else x for x in o["every"]] == [True, ["Tides", "Winds"], True, []], err or str(o))
    check("it has a hand in its brain: a page, the way between two, or several are lit where they lie, nothing opens, and it goes by itself after a minute", o and o["lasts"] == [True, False] and o["light"] == [[True, "There it is: harbour, tied to 1 other.", 0],
          [True, "harbour and mika are tied directly.", 0], [True, "There: harbour, mika.", 0], [False, "I can't find zebra in the brain.", 0], [True, "", 0]] and o["turn"] == [True, True, True, False], err or str(o))
    check("and the rest when it is asked for, by a key or a word, and goes again", o and [o[k] for k in ("space", "gone", "esc", "said", "brain")] == [True, False, False, True, False], err or str(o))
