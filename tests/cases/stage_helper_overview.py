"""22 Nov 2026 live: a background helper wrote the briefing overview between answers; it was never shown ("why aren't
you showing anything?"), and shown by hand it went up whole, every topic's detail too, cut off. An overview written
between answers waits for his next answer; shown by hand, it opens as an overview."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OVER = ('<h1 data-view="small">Sunday briefing</h1><section data-overview data-say="A quiet Sunday."><div class="stat" data-open="money" data-label="Money" data-value="12k"></div></section>'
        '<section data-detail="money" data-title="Money" data-say="Friday cost two hundred."><h2>Money</h2></section>'
        '<section data-detail="week" data-title="Week" data-say="Two parcels."><h2>Week</h2></section>')
JS = r"""
const fs = require('fs'), path = require('path'), DIR = process.argv[2], ROOT = process.argv[1];
const h = {}, sent = [];
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: {}, say: () => true,
  P: { DISPLAY: DIR, person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0 }, log: () => {},
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, ...a) => (h[e] || []).forEach((f) => f(...a)), send: () => {}, sendTo: (r, m) => sent.push([r, m]),
  hasRole: () => true, hasMain: () => false, fullScreenNow: () => false, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0,
  route: () => {}, onMessage: () => {}, clients: [], openMain: () => {}, healer: { incident: () => {} }, brain: null, contextLine: () => '', stage: { shown: () => true } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const fire = (e, ...a) => (h[e] || []).forEach((f) => f(...a));
const panes = () => { const s = {}; for (const [r, m] of sent) if (r === 'stage' && m.t === 'stage') s[m.pane] = m.open ? m.id : null; return s; };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const out = {};
(async () => {
  await wait(300);
  fs.writeFileSync(path.join(DIR, 'briefing.html'), OVER_HTML);           // the helper, between answers
  await wait(600); out.before = panes();
  J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); fire('user'); fire('reply:final'); J.s.turnOpen = false; fire('turn:end');
  out.after = panes();
  J.displayCommand('hide'); out.cleared = panes();
  out.shown = J.showInWindow('briefing.html'); out.byHand = panes();
  // 22 Nov 2026 live: a page of another subject took the canvas (not beside the briefing), and the overview stopped
  // following the talk (an answer saying "francs" opened its Money topic over the comparison)
  J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); fire('request'); fs.writeFileSync(path.join(DIR, 'vac.html'), '<h1>Robot vacuums under 300</h1><p>x</p>'); await wait(600); fire('reply:final'); J.s.turnOpen = false; fire('turn:end');
  out.newSubject = panes();
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-stage2-")
    r = subprocess.run(["node", "-e", JS.replace("OVER_HTML", json.dumps(OVER)), ROOT, d], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the display ran", False, (r.stderr or r.stdout)[-400:]); return
    check("an overview a helper writes between answers waits (nothing pops up)", not any(o["before"].values()), str(o["before"]))
    check("...and appears with his next answer, as an overview", o["after"].get("over") == "briefing.html#overview", str(o["after"]))
    check("a page of a new subject takes the whole canvas, not the place beside an overview", o["newSubject"].get("full") == "vac.html" and not o["newSubject"].get("over"), str(o["newSubject"]))
    check("shown by hand, an overview opens as an overview (not the whole page cut off)",
          o["shown"] is True and o["byHand"].get("over") == "briefing.html#overview" and not o["byHand"].get("full"), str(o["byHand"]))
