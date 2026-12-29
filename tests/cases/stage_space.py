"""22 Nov 2026: "a full screen app for assistant where he has most control of the space"; "it should fully be a canvas for
assistant to create whatever"; "above all that he understands how the space works, what's on it, what I am clicking on".
With the stage up, pages go to its canvas (one page, an overview, a topic or a deep-dive beside it), the mind is told
what is on it and what he clicked, a click with data-ask asks it, and focus lights up what he names."""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OVER = ('<h1 data-view="small">Sunday briefing</h1><section data-overview data-say="A quiet Sunday.">'
        '<div class="stat" data-open="money" data-label="Money" data-value="CHF 12,480"></div></section>'
        '<section data-detail="money" data-title="Money" data-say="Friday brought fifty."><h2>Money</h2></section>'
        '<section data-detail="week" data-title="This week" data-say="Two concerts."><h2>This week</h2></section>')

JS = r"""
const fs = require('fs'), path = require('path'), DIR = process.argv[2], ROOT = process.argv[1];
const h = {}, sent = [], msgs = {}, submitted = [];
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: {}, say: () => true,
  P: { DISPLAY: DIR, person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0 }, log: () => {},
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, ...a) => (h[e] || []).forEach((f) => f(...a)), send: () => {}, sendTo: (r, m) => sent.push([r, m]),
  hasRole: () => true, hasMain: () => false, fullScreenNow: () => false, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0,
  route: (p, f) => { base.routes[p] = f; }, routes: {}, onMessage: (t, f) => { msgs[t] = f; }, clients: [], openMain: () => {}, healer: { incident: () => {} },
  brain: null, contextLine: () => '', submit: (t) => submitted.push(t), stage: { shown: () => true } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const fire = (e, ...a) => (h[e] || []).forEach((f) => f(...a));
const panes = () => { const s = {}; for (const [r, m] of sent) if (r === 'stage' && m.t === 'stage') s[m.pane] = m.open ? m.id : null; return s; };
const popups = () => sent.filter(([r, m]) => r === 'popup' && m.t === 'popup' && m.open).length;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const answer = async (name, html) => { J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); fire('request'); fs.writeFileSync(path.join(DIR, name), html); await wait(500); fire('reply:final'); J.s.turnOpen = false; fire('turn:end'); };
const out = {};
(async () => {
  await wait(300);
  await answer('brief.html', OVER);
  out.over = panes(); out.popups = popups();
  J.explore.claim('A quiet Sunday.');
  J.explore.hear('money'); out.topic = panes();
  let rq = { prefix: [] }; fire('request:compose', rq); out.ctx = rq.prefix.join(' ');
  msgs.stageclick({ pane: 'detail', text: 'ACME +4.0% Hold', kind: 'tr' });
  rq = { prefix: [] }; fire('request:compose', rq); out.click = rq.prefix.join(' ');
  msgs.stageask({ text: 'Why did ACME rise?' }); out.submitted = submitted.slice();
  await answer('acme.html', '<h1>Money: why Acme rose</h1><p>Up 4%</p>');
  out.deep = panes();
  await answer('vac.html', '<h1 data-view="popup" data-stage="wide">Robot vacuums</h1><div class="stat" data-label="Pick" data-value="Dreame L10s"></div>' + '<p>x</p>'.repeat(5));
  out.full = panes(); out.overview = J.explore.active();
  out.focus = J.displayCommand('focus', 'Dreame L10s'); out.spot = sent.filter(([r, m]) => r === 'stage' && m.t === 'spot').map(([, m]) => m.text).pop();
  let st = null; base.routes['/stagestate']({}, { writeHead: () => ({ end: (b) => { st = JSON.parse(b); } }) }); out.state = st;
  out.cleared = J.displayCommand('hide'); out.after = panes();
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""

# The screen itself (app/features/screen/os/web), whole, in a made-up browser: its own scripts, with a clock that is wound by hand
# (wait), a brain of two pages, and the assistant's app at the other end of the socket. on_screen() is used by other cases too.
#   tell(m) the app says it; sent what the page answered; words(id) what stands there; panes(name) one frame of the window
SCREEN = r"""
const fs = require('fs'), path = require('path'), { pathToFileURL } = require('url'), tick = setImmediate, W = globalThis;
const put = (k, v) => Object.defineProperty(W, k, { value: v, writable: true, configurable: true });
let clock = 1000, n = 0; const timers = new Map(), base = Date.now();
const later = (f, ms, every) => { timers.set(++n, { f, at: clock + (ms || 0), every }); return n; };
put('setTimeout', (f, ms) => later(f, ms)); put('setInterval', (f, ms) => later(f, ms, ms)); put('clearTimeout', (id) => timers.delete(id)); put('clearInterval', W.clearTimeout);
put('requestAnimationFrame', (f) => later(() => f(clock), 100)); performance.now = () => clock; Date.now = () => base + clock;
const breathe = async () => { for (let i = 0; i < 4; i++) await new Promise((ok) => tick(ok)); };
async function wait(ms) {
  const end = clock + ms; await breathe();
  for (;;) {
    const [id, t] = [...timers].filter(([, x]) => x.at <= end).sort((a, b) => a[1].at - b[1].at)[0] || []; if (!t) break;
    clock = Math.max(clock, t.at); if (t.every) t.at = clock + t.every; else timers.delete(id); t.f(); await breathe();
  }
  clock = end;
}
const heardBy = {}, listen = (k, f) => { (heardBy[k] = heardBy[k] || []).push(f); }, happens = (k, e) => (heardBy[k] || []).forEach((f) => f(e));
const pen = new Proxy({}, { get: (t, k) => (k in t ? t[k] : k === 'canvas' ? { width: 1, height: 1 } : k === 'measureText' ? () => ({ width: 9 }) : () => ({ addColorStop() {} })) });
class El {
  constructor(tag) { this.tagName = tag; this.className = ''; this.kids = []; this.dataset = {}; this.attrs = {}; this.on = {}; this.text = ''; this.style = { setProperty() {} }; this.offsetHeight = 0; this.clientHeight = 600;
    if (tag === 'iframe') { this.got = []; this.contentWindow = { postMessage: (m) => { this.got.push(m); if (m.t === 'page') later(() => from(this, { t: 'ready' }), 5); } }; } }
  get classList() { const all = () => this.className.split(' ').filter(Boolean), has = (c) => all().includes(c), set = (c, yes) => { this.className = [...all().filter((x) => x !== c), ...(yes ? [c] : [])].join(' '); };
    return { contains: has, add: (c) => set(c, true), remove: (c) => set(c, false), toggle: (c, yes = !has(c)) => set(c, yes) }; }
  append(...k) { for (const x of k) { if (x instanceof El) x.up = this; this.kids.push(x); } }
  replaceChildren(...k) { this.kids = []; this.text = ''; this.append(...k); }
  replaceWith(e) { const a = this.up.kids; a[a.indexOf(this)] = e; e.up = this.up; }
  remove() { if (this.up) this.up.kids = this.up.kids.filter((x) => x !== this); }
  get children() { return this.kids.filter((x) => x instanceof El); } get firstElementChild() { return this.children[0]; } get lastElementChild() { return this.children.at(-1); } get lastChild() { return this.kids.at(-1); }
  get textContent() { return this.text + this.kids.map((x) => (x instanceof El ? x.textContent : x)).join(''); } set textContent(t) { this.kids = []; this.text = String(t); }
  all(tag) { return this.children.flatMap((x) => [...(x.tagName === tag ? [x] : []), ...x.all(tag)]); } querySelector(tag) { return this.all(tag)[0]; }
  set src(u) { this.at = u; if (u.startsWith('/frame?')) later(() => from(this, { t: 'frame', n: u.slice(7) }), 5); } get src() { return this.at; }
  setAttribute(k, v) { this.attrs[k] = v; } addEventListener(k, f) { this.on[k] = f; } getContext(k) { return k === '2d' ? pen : null; } focus() {} closest() { return null; } setPointerCapture() {}
}
const from = (f, m) => happens('message', { source: f.contentWindow, data: m });
const ids = {}, $ = (id) => { if (!ids[id]) { ids[id] = new El('div'); if (id === 'time') ids[id].append(new El('b'), new El('span')); } return ids[id]; };
put('window', W); put('addEventListener', listen); put('innerWidth', 1920); put('innerHeight', 1080); put('localStorage', { getItem: () => null, setItem() {} });
put('location', { search: '?assistant', reload() {} }); put('document', { body: new El('body'), getElementById: $, createElement: (t) => new El(t), getElementsByTagName: () => [], hasFocus: () => true });
put('DOMParser', class { parseFromString(h) { return { querySelector: () => ({ textContent: (/<h[12][^>]*>([^<]*)/.exec(h) || ['', ''])[1] }) }; } });
if (!W.crypto) put('crypto', require('crypto').webcrypto);
const PAGE = (id, type, title) => ({ id, type, title, summary: `About ${title}`, updated: '2026-05-02', latest: '', points: 2, near: [] });
put('fetch', async (u) => { const same = u.includes('have=1'), body = u.startsWith('/api/brain') ? { version: '1', pages: [PAGE('robin', 'person', 'Robin'), PAGE('boat-shed', 'project', 'Boat shed')] }
  : u.startsWith('/api/terminals') ? { folders: [], assistant: 'Ada', url: 'ws://here', token: 't', build: 0 } : { blocks: [] };
  return { ok: true, status: same ? 204 : 200, headers: { get: () => '1' }, json: async () => body }; });
const sent = []; let line = null;
put('WebSocket', class { constructor() { line = this; this.readyState = 1; later(() => this.onopen(), 1); } send(t) { const m = JSON.parse(t); if (m.t === 'assistant') sent.push(m.m); } });
const tell = (m) => line.onmessage({ data: JSON.stringify({ t: 'assistant', m }) });
const words = (id) => $(id).textContent, panes = (name) => $('wins').all('div').filter((d) => d.dataset.p === name).map((d) => d.querySelector('iframe')).at(-1);
const shown = () => $('wins').children.filter((w) => !w.classList.contains('gone')).length, state = (d) => tell({ t: 'state', d: { ear: 'standby', ...d } });
const show = (pane, id, html, more) => tell({ t: 'stage', pane, id, html, open: true, v: 1, ...more }), close = (pane) => tell({ t: 'stage', pane, open: false });
const INERT = '<!--assistant-inert-->', out = {};
(async () => {
  const web = path.join(process.argv[1], 'app', 'features', 'screen', 'os', 'web'), here = process.argv[2];
  for (const f of fs.readdirSync(web)) fs.copyFileSync(path.join(web, f), path.join(here, f));
  fs.writeFileSync(path.join(here, 'xterm.mjs'), 'export class Terminal {}'); fs.writeFileSync(path.join(here, 'addon-fit.mjs'), 'export class FitAddon {}'); fs.copyFileSync(path.join(process.cwd(), 'app/features/writing/page.js'), path.join(here, 'writing.js'));
  await import(pathToFileURL(path.join(here, 'app.js')).href);
  for (let i = 0; i < 2000 && !line; i++) await new Promise((ok) => tick(ok));
  await wait(50); tell({ t: 'up', kit: { css: '/*kit*/', scss: '', js: 'kit()' } });
  //DO
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
"""


def on_screen(js):
    """What `js` put in `out`, run with the screen up; else {"error": why}."""
    with tempfile.TemporaryDirectory(prefix="assistant-screen-", ignore_cleanup_errors=True) as d:
        r = subprocess.run(["node", "-e", SCREEN.replace("//DO", js), ROOT, d], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout)[-500:]}


# what it draws of the pages it is sent, what a click on one becomes, and what a page may do
SPACE = r"""
  const over = '<h1>Briefing</h1><div data-open="money"></div>', click = (f) => { from(f, { t: 'clicked', text: 'ACME', kind: 'tr' }); from(f, { t: 'ask', text: 'Why did ACME rise?' }); };
  show('over', 'b#overview', over); await wait(100); out.over = [shown(), $('wins').all('div').find((d) => d.dataset.mode).dataset.mode];
  show('detail', 'b#money', '<h2>Money</h2>'); await wait(100); out.split = [shown(), $('wins').all('div').find((d) => d.dataset.mode).dataset.mode, panes('over').got.some((m) => m.t === 'bodyclass' && m.name === 'k-narrow' && m.on)];
  tell({ t: 'spot', text: 'Dreame' }); out.spot = panes('detail').got.at(-1);
  from(panes('over'), { t: 'open', key: 'money' }); click(panes('over')); out.up = sent.filter((m) => ['explore', 'stageclick', 'stageask'].includes(m.t));
  out.painted = sent.filter((m) => m.t === 'stagepainted').map((m) => m.pane);
  out.sandbox = ['full', 'over', 'detail'].map((p) => panes(p).attrs.sandbox);
  close('over'); close('detail'); await wait(1500); const { ui } = window.screenOf, col = () => ui.column; out.closed = shown();
  show('full', 'a', '<h1>A</h1>'); await wait(100); const usual = col(); show('full', 'b', '<h1 data-stage="wide">B</h1>'); await wait(100); out.wide = [usual, col()];
  // a worker's page: what is written into its frame, and what it can say
  sent.length = 0; const bad = '<script>evil()</script>'; show('full', 'w', INERT + bad); await wait(100); const f = panes('full'), page = () => f.got.filter((m) => m.t === 'page').at(-1).html; out.worker = page(); click(f);
  show('full', 'w', INERT + bad + '2'); await wait(100); out.worker2 = page(); out.workerUpdates = f.got.filter((m) => m.t === 'update').length;
  out.workerSaid = sent.map((m) => m.t); sent.length = 0;
  happens('message', { source: {}, data: { t: 'ask', text: 'from nowhere' } }); out.stranger = sent.length;
  const moods = [{ speaking: true }, { ear: 'listening' }, { thinking: true }, { muted: true }, {}]; out.moods = moods.map((d) => { state(d); return document.body.dataset.state; });
"""
# the frame's own policy, as the screen's server sends it
FRAME = """import http.client, sys, threading
sys.path.insert(0, sys.argv.pop()); import server
server.Handler.key = "made-up"; h = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler); port = h.server_address[1]; threading.Thread(target=h.serve_forever, daemon=True).start()
c = http.client.HTTPConnection("127.0.0.1", port, timeout=10); c.request("GET", "/frame?1", headers={"Cookie": f"screen{port}=made-up"}); r = c.getresponse(); r.read(); print(r.status, r.getheader("Content-Security-Policy"))"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-stage-")
    js = JS.replace("await answer('brief.html', OVER);", "await answer('brief.html', " + json.dumps(OVER) + ");")
    r = subprocess.run(["node", "-e", js, ROOT, d], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the stage ran", False, (r.stderr or r.stdout)[-400:]); return
    check("with the stage up, an overview goes to its canvas (no pop-ups)", o["over"].get("over") == "brief.html#overview" and o["popups"] == 0, str(o["over"]))
    check("a topic opens beside the overview on the stage", o["topic"].get("detail") == "brief.html#money" and o["topic"].get("over"), str(o["topic"]))
    check("the mind is told what is on its stage: each page and what it shows", "On your stage" in o["ctx"] and "Money CHF 12,480" in o["ctx"], o["ctx"][:300])
    check("and what he clicked on it", "clicked the tr \"ACME +4.0% Hold\" on your stage" in o["click"] and "tell me more" in o["click"], o["click"][:200])
    check("a click with data-ask asks it", o["submitted"] == ["Why did ACME rise?"], str(o["submitted"]))
    check("a deep-dive page (about the overview) goes beside it", o["deep"].get("detail") == "acme.html" and o["deep"].get("over"), str(o["deep"]))
    check("a page of its own takes the whole canvas (the overview goes)", o["full"].get("full") == "vac.html" and not o["full"].get("over") and o["overview"] is False, str(o["full"]))
    check("focus lights up what he names, on the stage", o["focus"] is True and o["spot"] == "Dreame L10s")
    check("pages.py state: what is on the stage (wide noted) and the last click",
          (o["state"] or {}).get("up") is True and o["state"]["panes"]["full"]["wide"] is True and o["state"]["lastClick"]["text"].startswith("ACME"), str(o["state"])[:300])
    check("'close it' clears the canvas back to the time", o["cleared"] is True and not any(o["after"].values()), str(o["after"]))

    rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    desk, kit = rd("app", "features", "screen", "desktop.js"), rd("app", "features", "screen", "web", "kit.js")
    s = on_screen(SPACE)
    if "error" in s:
        check("the screen ran", False, s["error"]); return
    check("the screen draws them in one window: an overview, then the topic beside it with the overview folded; closed, the window goes",
          s["over"] == [1, "over"] and s["split"] == [1, "split", True] and s["closed"] == 0, str([s["over"], s["split"], s["closed"]]))
    check("...tells the app what is painted, and lights up what he names in the topic", s["painted"] == ["over", "detail"] and s["spot"] == {"t": "spot", "text": "Dreame"}, str([s["painted"], s["spot"]]))
    check("...and passes on a topic opened, a click as the thing it is, and what a click asks",
          s["up"] == [{"t": "explore", "key": "money"}, {"t": "stageclick", "pane": "over", "text": "ACME", "kind": "tr", "id": ""}, {"t": "stageask", "pane": "over", "text": "Why did ACME rise?"}], str(s["up"]))
    check("a page may run its scripts and nothing else: it is of nobody's origin", s["sandbox"] == ["allow-scripts"] * 3, str(s["sandbox"]))
    r3 = subprocess.run([sys.executable, "-c", FRAME, os.path.join(ROOT, "app", "features", "screen", "os")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    check("...and the server says so for the frame too", r3.stdout.strip() == "200 sandbox allow-scripts; frame-ancestors 'self'", (r3.stdout + r3.stderr)[-300:])
    nonces = [re.findall(r"script-src 'nonce-(\w{24})'", s[k]) for k in ("worker", "worker2")]
    check("a worker's page is shown and never run: only the kit's script has the number, new for each painting, and it is never swapped into a frame",
          all(len(n) == 1 for n in nonces) and nonces[0] != nonces[1] and s["workerUpdates"] == 0 and "default-src 'none'" in s["worker"] and "form-action 'none'" in s["worker"]
          and s["worker"].index("Content-Security-Policy") < s["worker"].index("<script>evil()") and f'<script nonce="{nonces[0][0]}">kit()' in s["worker"], s["worker"][:400])
    check("...and asks nothing in their name; nor does a message from anywhere else", "stageclick" in s["workerSaid"] and "stageask" not in s["workerSaid"] and s["stranger"] == 0, str(s["workerSaid"]))
    check("the brain shows what he is doing", s["moods"] == ["speaking", "listening", "thinking", "muted", "idle"], str(s["moods"]))
    check("the desktop orb steps aside while the stage is up; 'give me the screen back' brings it back",
          "main: J.hasMain() || stageShown()" in desk and "J.stage = { up: stageUp, shown: stageShown, show: showStage" in desk)
    check("a click on the stage is told as the thing it is; the page can take the whole screen (data-stage=wide)",
          "t: 'clicked', text, kind" in kit and s["wide"][1] < s["wide"][0], str(s["wide"]))
    js2 = r"""const I = require('./app/core/mind/intents.js'); const f = I.localIntent || I;
console.log(JSON.stringify(['give me the screen back', 'i need my screen', 'take the screen', 'come back', 'show me the screen of my phone'].map((q) => f(q))));"""
    r2 = subprocess.run(["node", "-e", js2], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        q = json.loads(r2.stdout.strip().splitlines()[-1])
    except Exception:
        check("intents load", False, r2.stderr[-300:]); return
    check("'give me the screen back' / 'take the screen' by voice", q[0] == {"stage": False} and q[1] == {"stage": False} and q[2] == {"stage": True} and q[3] == {"stage": True} and (q[4] or {}).get("stage") is None, str(q))
