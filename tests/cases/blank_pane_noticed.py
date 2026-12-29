"""14 Dec 2026, a week of use reviewed: "shown" was logged before any pixel, so how long a page took from written to
painted was not known, and a pane that stayed blank went unnoticed. A failed in-place update left the old page up, and
the same page sent again was then taken for already shown. An error in the stage's own script was told to nobody.
Now the stage says when a page is painted (and how long it took); a page not painted in 4 s is painted once more, never
in a loop; a failed update is a full repaint; the stage's own errors are logged, a few a minute, without page text.
A worker's page is still painted afresh every time, under a policy with a number of its own (never swapped in place)."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ---- the server's side (screen/display.js): a throwaway display folder, a stage that is "up", timers by hand ----
DISPLAY = r"""
const fs = require('fs'), path = require('path'), DIR = process.argv[2], ROOT = process.argv[1];
const realST = setTimeout, realCT = clearTimeout, late = [];
global.setTimeout = (f, ms, ...a) => { if (ms === 4000) { const t = { f, off: false, unref() { return t; } }; late.push(t); return t; } return realST(f, ms, ...a); };
global.clearTimeout = (t) => { if (t && typeof t.f === 'function') t.off = true; else realCT(t); };
const fourSeconds = () => { for (const t of late.splice(0)) if (!t.off) t.f(); };
const h = {}, sent = [], logs = [], msgs = {}, incidents = [], painted = []; let stageThere = true;
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: {}, say: () => true,
  P: { DISPLAY: DIR, person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0 }, log: (l) => logs.push(String(l)),
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, ...a) => (h[e] || []).forEach((f) => f(...a)), send: () => {}, sendTo: (r, m) => sent.push([r, m]),
  hasRole: (r) => (r === 'stage' ? stageThere : true), hasMain: () => false, fullScreenNow: () => false, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0,
  route: () => {}, onMessage: (t, f) => { msgs[t] = f; }, clients: [], openMain: () => {}, healer: { incident: (...a) => incidents.push(a) }, brain: null, tray: null, contextLine: () => '', stage: { shown: () => true, up: () => true } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
J.on('display:painted', (p) => painted.push(p));
const wait = (ms) => new Promise((r) => realST(r, ms));
const pages = () => sent.filter(([r, m]) => r === 'stage' && m.t === 'stage' && m.open).map(([, m]) => m);
const STAGE = { role: 'stage' }, out = {};
(async () => {
  await wait(300);
  J.showNow('p.html', '<h1>Plan</h1><p>the words of the page</p>'); await wait(700);
  const first = pages(); out.sent = first.length; const m1 = first[0] || {};
  out.versioned = m1.v > 0;
  fourSeconds();                                           // nothing came back
  const again = pages().slice(first.length);
  out.again = again.map((m) => [m.pane === m1.pane, m.id, m.v === m1.v, m.again === true, m.html === m1.html]);
  out.againLog = logs.filter((l) => /not painted/i.test(l)).length; out.incidents = incidents.length;
  fourSeconds(); fourSeconds();                            // still nothing: not a second time
  out.loop = pages().length - first.length - again.length;
  if (msgs.stagepainted) msgs.stagepainted({ pane: m1.pane, v: m1.v, id: 'p.html', ms: 5120 }, STAGE);   // it came up after all
  out.lateAck = painted.length;
  // a new version of the page: painted in 212 ms, said by the stage
  J.showNow('p.html', '<h1>Plan</h1><p>other words, never in the log</p>'); await wait(700);
  const m2 = pages().pop() || {}; out.newVersion = m2.v > m1.v;
  const before = pages().length, logN = logs.length;
  if (msgs.stagepainted) {
    msgs.stagepainted({ pane: m2.pane, v: m2.v, id: 'never in the log <b>either</b>', ms: 212.4 }, { role: 'popup' });   // not from the stage
    msgs.stagepainted({ pane: m2.pane, v: m1.v, id: 'p.html', ms: 1 }, STAGE);                                           // an older version
    out.ignored = painted.length === out.lateAck;
    msgs.stagepainted({ pane: m2.pane, v: m2.v, id: 'never in the log <b>either</b>', ms: 212.4 }, STAGE);
    msgs.stagepainted({ pane: m2.pane, v: m2.v, id: 'p.html', ms: 300 }, STAGE);                                         // said twice: counted once
  }
  out.painted = painted.slice(out.lateAck);
  out.paintLog = logs.slice(logN).filter((l) => /painted \(212 ms\)/.test(l) && l.includes('p.html'));
  fourSeconds(); out.noRepaintAfterAck = pages().length === before;
  // the stage's own errors: logged, cut short, at most five a minute
  const eN = logs.length;
  if (msgs.stageerror) {
    msgs.stageerror({ kind: 'error', msg: 'x'.repeat(300) + '\nsecond line', len: 311, file: 'app.js', line: 212 }, { role: 'popup' });
    out.errNotStage = logs.length === eN;
    for (let i = 0; i < 9; i++) msgs.stageerror({ kind: 'error', msg: 'x'.repeat(300) + '\nsecond line', len: 311, file: 'app.js', line: 212 + i }, STAGE);
    msgs.stageerror({ kind: 'updatefailed', pane: m2.pane }, STAGE);
  }
  const errs = logs.slice(eN);
  out.errLines = errs.filter((l) => /app\.js:21\d/.test(l)).length; out.errLong = errs.some((l) => l.length > 240 || /[\r\n]/.test(l)); out.errAll = errs.length;
  out.leak = logs.some((l) => /words of the page|never in the log/.test(l));
  // no stage connected: nothing waits for an answer that cannot come
  stageThere = false; late.length = 0; J.showNow('q.html', '<h1>Other</h1><p>text</p>'); await wait(700);
  out.waitsWithoutStage = late.filter((t) => !t.off).length;
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""

# ---- the screen's side (screen/os/web): its own modules, whole, with a small made-up browser under them ----
# (other cases run the page this way too: a test() of their own, run after the assistant's app is up)
PAGE = r"""
const fs = require('fs'), path = require('path'), ROOT = process.argv[1], DIR = process.argv[2], WEB = path.join(ROOT, 'app/features/screen/os/web');
fs.cpSync(WEB, DIR, { recursive: true }); fs.writeFileSync(path.join(DIR, 'xterm.mjs'), 'export class Terminal {}'); fs.copyFileSync(path.join(WEB, '..', '..', '..', 'writing', 'page.js'), path.join(DIR, 'writing.js')); fs.writeFileSync(path.join(DIR, 'addon-fit.mjs'), 'export class FitAddon {}');
const FRAME = /<script>([\s\S]*)<\/script>/.exec(fs.readFileSync(path.join(WEB, 'frame.html'), 'utf8'))[1];
const nothing = new Proxy(function () {}, { get: (t, k) => (k === Symbol.toPrimitive ? () => 0 : nothing), set: () => true, apply: () => nothing });
const listeners = {}, F = {}, sent = [], known = {}; let clock = 1000, fronts = 0, socket = null;
const fire = (type, e) => (listeners[type] || []).forEach((f) => f(e)), parent = { postMessage() {} };
class El {
  constructor(tag) { Object.assign(this, { tag, kids: [], style: { setProperty() {} }, dataset: {}, attrs: {}, textContent: '', clientHeight: 800, offsetHeight: 0, posted: [], docs: [] });
    const on = new Set(); this.classList = { add: (c) => on.add(c), remove: (c) => on.delete(c), contains: (c) => on.has(c), toggle: (c, y = !on.has(c)) => (y ? on.add(c) : on.delete(c)) }; }
  get children() { return this.kids.filter((k) => k instanceof El); } get firstElementChild() { return this.kids[0] ||= new El('b'); } get lastElementChild() { return this.kids[1] ||= new El('span'); }
  append(...k) { this.kids.push(...k); } replaceChildren(...k) { this.kids = k; } replaceWith() {} remove() {} addEventListener() {} querySelector() { return this.firstElementChild; } getContext() { return this.tag === 'canvas' && nothing; }
  setAttribute(k, v) { this.attrs[k] = v; }
  // a frame: it is given an address, runs the real frame.html there, and what is written into it is kept
  set src(at) {
    F[this.title] = this; const hears = new Set(), send = (data) => fire('message', { source: this.contentWindow, data }); let doc = '';
    this.contentWindow = { postMessage: (m) => { if (hears.size) for (const f of [...hears]) f({ source: up, data: m }); else this.posted.push(m); } };
    const up = { postMessage: (m) => setImmediate(send, m) }; if (!at.startsWith('/frame')) return;
    new Function('location', 'parent', 'addEventListener', 'removeEventListener', 'document', FRAME)({ search: at.slice(at.indexOf('?')) }, up, (t, f) => hears.add(f), (t, f) => hears.delete(f), { open() { doc = ''; }, write(h) { doc += h; }, close: () => this.docs.push(doc) });
  }
}
const give = (o) => { for (const [k, value] of Object.entries(o)) Object.defineProperty(globalThis, k, { value, configurable: true, writable: true }); };
give({ window: globalThis, innerWidth: 1920, innerHeight: 1080, crypto: require('crypto').webcrypto, performance: { now: () => clock }, location: { search: '?assistant', origin: 'http://127.0.0.1:8950', reload() {} }, requestAnimationFrame() {},
  localStorage: { getItem: () => null, setItem() {} }, addEventListener: (t, f) => (listeners[t] ||= []).push(f), pywebview: { api: { front() { fronts++; } } }, DOMParser: class { parseFromString() { return { querySelector: () => null }; } },
  document: { getElementById: (id) => (known[id] ||= new El(id === 'brain' ? 'canvas' : 'div')), createElement: (t) => new El(t), body: new El('body'), getElementsByTagName: () => [], hasFocus: () => true },
  fetch: async (u) => ({ ok: true, status: 200, headers: { get: () => '1' }, json: async () => (u.startsWith('/api/terminals') ? { folders: [], assistant: 'Nova', build: 0, url: 'ws://here', token: 'spare' } : { pages: [], version: '1' }) }),
  WebSocket: class { constructor() { socket = this; this.readyState = 1; setImmediate(() => this.onopen()); } send(m) { m = JSON.parse(m); if (m.t === 'assistant') sent.push(m.m); } } });
const tick = async () => { for (let i = 0; i < 12; i++) await new Promise((r) => setImmediate(r)); };
const app = async (m) => { socket.onmessage({ data: JSON.stringify({ t: 'assistant', m }) }); await tick(); };              // the assistant's app says this
const stage = (pane, id, html, v, more) => app({ t: 'stage', pane, open: true, id, html, v, ...more });
const NAME = { full: 'Page', over: 'Overview', detail: 'Topic' }, from = async (pane, data) => { fire('message', { source: F[NAME[pane]].contentWindow, data }); await tick(); };       // the page in that frame says this
const told = (t) => sent.filter((m) => m.t === t), I = '<!--assistant-inert-->', out = {};
const nonce = (d) => (/script-src 'nonce-([0-9a-f]{24})'/.exec(d) || [])[1] || '', tagN = (d) => (/<script nonce="([0-9a-f]+)">KITJS/.exec(d) || [])[1] || '';
const policy = (d) => (/^<!doctype html><html><head><meta charset="utf-8"><base target="_blank">(<meta http-equiv="Content-Security-Policy"[^>]*>)/.exec(d) || [])[1] || '';       // (before anything of the page)
(async () => {
  await import(require('url').pathToFileURL(path.join(DIR, 'app.js'))); while (!socket) await tick(); await tick(); await app({ t: 'up', kit: { css: '', scss: '', js: 'KITJS();' } });
  await test(); console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
"""
TEST = r"""
async function test() {
  const acks = () => told('stagepainted'), last = () => acks().slice(-1)[0] || {}, full = () => F.Page;
  await stage('full', 'a.html', '<h1>A</h1>', 7);
  out.noAckBeforeReady = acks().length === 0 && full().docs.length === 1;
  clock += 180; await from('full', { t: 'ready' }); out.ack = last();
  // the same page again (the server came back): nothing repainted, and it says it is up
  await stage('full', 'a.html', '<h1>A</h1>', 8); out.same = [full().docs.length, last().v];
  // "again" (nothing came back in time): painted afresh, although it is the same page
  await stage('full', 'a.html', '<h1>A</h1>', 8, { again: true }); out.again = full().docs.length; await from('full', { t: 'ready' });
  // rewritten: in place; the page says the update failed: a full repaint with the new text
  await stage('full', 'a.html', '<h1>B</h1>', 9); out.inPlace = [full().docs.length, full().posted.filter((m) => m.t === 'update').length];
  const n = acks().length; await from('full', { t: 'updatefailed' });
  out.failed = [full().docs.length, /<h1>B<\/h1>/.test(full().docs[2]), acks().length === n, told('stageerror').some((m) => m.kind === 'updatefailed' && m.pane === 'full')];
  // ...and until that repaint is up, the same page sent again is not "already shown"
  await stage('full', 'a.html', '<h1>B</h1>', 10); out.notYet = acks().length === n; clock += 90; await from('full', { t: 'ready' }); out.then = last().v;
  await stage('full', 'a.html', '<h1>C</h1>', 11); clock += 40; await from('full', { t: 'updated' }); out.updated = last();
  await from('full', { t: 'ask', text: 'yes' }); const asks = told('stageask').length;
  await app({ t: 'stage', pane: 'full', open: false, id: null, html: '', v: 0 }); out.taken = told('stageclose').length === 0;
  // a worker's page: afresh every time, each under its own number; no entrance again; never in place, either way
  for (const [v, html] of [[12, I + '<h1>W1</h1>'], [13, I + '<h1>W2</h1>'], [14, '<h1>plain</h1>'], [15, I + '<h1>W3</h1>']]) { await stage('over', 'w.html#overview', html, v); await from('over', { t: 'ready' }); }
  const d = F.Overview.docs, own = [d[0], d[1], d[3]], pol = own.map((x) => policy(x).replace(/nonce-[0-9a-f]+/, 'nonce-N')), still = (x) => /<body class="[^"]*\bk-still\b/.test(x);
  out.inert = { docs: d.length, updates: F.Overview.posted.filter((m) => m.t === 'update').length, distinct: new Set(own.map(nonce).filter(Boolean)).size, tags: own.every((x) => nonce(x) && nonce(x) === tagN(x)),
    samePolicy: new Set(pol).size === 1 && ["default-src 'none'", "base-uri 'none'", "form-action 'none'"].every((x) => pol[0].includes(x)), still: [still(d[0]), still(d[1])] };
  await from('over', { t: 'ask', text: 'yes' }); out.asks = [asks, told('stageask').length];
  // the screen's own errors: what kind, the first 80 characters, the file and the line. Nothing else
  fire('error', { message: 'Uncaught TypeError: ' + 'y'.repeat(200), filename: 'http://127.0.0.1:8950/assistant.js', lineno: 301, colno: 9, error: { stack: 'STACK' } }); out.err = told('stageerror').slice(-1)[0];
}
"""


def _node(js, *args):
    r = subprocess.run(["node", "-e", js, ROOT, *args], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except Exception:
        return None, (r.stderr or r.stdout)[-500:]


def page(test):
    """What test() found on the page of the screen, or None and why."""
    with tempfile.TemporaryDirectory(prefix="assistant-page-", ignore_cleanup_errors=True) as d:
        return _node(PAGE + test, d)


def run(check):
    o, err = _node(DISPLAY, tempfile.mkdtemp(prefix="assistant-painted-"))
    if o is None:
        check("the display ran", False, err)
    else:
        check("a page sent to the stage carries its version", o["sent"] >= 1 and o["versioned"], json.dumps(o)[:200])
        check("not painted within 4 s: sent once more, as the same version, to be painted afresh", o["again"] == [[True, "p.html", True, True, True]], str(o["again"]))
        check("...and that is logged once, and is no incident (a hidden window may answer late)", o["againLog"] == 1 and o["incidents"] == 0, f'{o["againLog"]} {o["incidents"]}')
        check("...and never a second time for the same version (no loop)", o["loop"] == 0, str(o["loop"]))
        check("the stage says a page is painted: logged with the page's name and the time it took", len(o["paintLog"]) == 1, str(o["paintLog"]))
        check("...told to the rest of the app once (display:painted, the name and the milliseconds)", o["painted"] == [{"id": "p.html", "ms": 212}] and o["lateAck"] == 1, str(o["painted"]))
        check("...only from the stage, and only for the version that is up", o.get("ignored") is True, str(o.get("ignored")))
        check("a painted page is not painted again", o["newVersion"] and o["noRepaintAfterAck"], json.dumps(o)[:200])
        check("the stage's own errors are logged: short, on one line, at most five a minute", o.get("errNotStage") is True and o["errLines"] == 5 and not o["errLong"] and o["errAll"] <= 7, f'{o.get("errNotStage")} {o["errLines"]} {o["errLong"]} {o["errAll"]}')
        check("nothing of a page's text reaches the log", not o["leak"], "")
        check("no stage connected: nothing waits for an answer", o["waitsWithoutStage"] == 0, str(o["waitsWithoutStage"]))

    s, err = page(TEST)
    if s is None:
        check("the screen's page ran", False, err); return
    ack = s["ack"] or {}
    check("the stage says when a page's frame is ready, with the time from receiving it", s["noAckBeforeReady"] and ack.get("pane") == "full" and ack.get("id") == "a.html" and ack.get("v") == 7 and ack.get("ms") == 180, json.dumps(s["ack"]))
    check("the same page sent again is not repainted, and is said to be up", s["same"] == [1, 8], str(s["same"]))
    check("asked to paint again, it does, although the page is the same", s["again"] == 2, str(s["again"]))
    check("a failed in-place update is a full repaint with the new page, and is told", s["inPlace"] == [2, 1] and s["failed"] == [3, True, True, True], f'{s["inPlace"]} {s["failed"]}')
    check("...and the page is said to be up only once that repaint is", s["notYet"] and s["then"] == 10, f'{s["notYet"]} {s["then"]}')
    upd = s["updated"] or {}
    check("an update in place is said too", upd.get("v") == 11 and upd.get("ms") == 40, json.dumps(s["updated"]))
    i = s["inert"]
    check("a worker's page is painted afresh every time, never updated in place (nor across worker and own pages)", i["docs"] == 4 and i["updates"] == 0, json.dumps(i))
    check("...each painting under the same policy with a number of its own", i["distinct"] == 3 and i["tags"] and i["samePolicy"], json.dumps(i))
    check("...and a worker's page refreshed does not play its entrance again", i["still"] == [False, True], str(i["still"]))
    check("a tap in his own page is a request, and in a worker's page still not", s["asks"] == [1, 1], str(s["asks"]))
    check("a page he takes down is not said to be closed by them", s["taken"], "")
    e = s["err"] or {}
    check("an error in the screen's own script is told: kind, 80 characters, file and line, nothing else",
          e.get("kind") == "error" and len(e.get("msg", "")) == 80 and e.get("len") == 220 and e.get("file") == "assistant.js" and e.get("line") == 301 and set(e) <= {"t", "kind", "msg", "len", "file", "line"}, json.dumps(s["err"]))
