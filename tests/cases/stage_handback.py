"""22 Nov 2026 swarm test: with the screen given back, an answer goes to the pop-ups or the orb's card; on "take the
screen" it moves onto the stage and the pop-ups close (a research overview had stayed floating over the stage). A
chart's % change only where it means something (a temperature chart said "▼ 20%")."""
import json, os, subprocess, tempfile

from cases.stage_space import on_screen

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OVER = ('<h1 data-view="small">Headphones</h1><section data-overview data-say="The Sony wins."><div class="stat" data-open="best" data-label="Best" data-value="Sony XM5"></div></section>'
        '<section data-detail="best" data-title="Best overall" data-say="The XM5."><h2>Best</h2></section><section data-detail="cheap" data-title="Budget" data-say="The Space One."><h2>Budget</h2></section>')
JS = r"""
const fs = require('fs'), path = require('path'), DIR = process.argv[2], ROOT = process.argv[1];
const h = {}, sent = []; let shown = false;
const base = { G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: {}, say: () => true,
  P: { DISPLAY: DIR, person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0 }, log: () => {},
  on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, ...a) => (h[e] || []).forEach((f) => f(...a)), send: () => {}, sendTo: (r, m) => sent.push([r, m]),
  hasRole: () => true, hasMain: () => false, fullScreenNow: () => false, isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0,
  route: () => {}, onMessage: () => {}, clients: [], openMain: () => {}, healer: { incident: () => {} }, brain: null, contextLine: () => '', stage: { shown: () => shown } };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const fire = (e, ...a) => (h[e] || []).forEach((f) => f(...a));
const state = (role) => { const s = {}; for (const [r, m] of sent) { if (r !== role) continue; if (m.t === 'stage') s[m.pane] = m.open ? m.id : null; if (m.t === 'popup') s[m.slot] = m.open ? m.id : null; } return s; };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const out = {};
(async () => {
  await wait(300);
  J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); fire('request'); fs.writeFileSync(path.join(DIR, 'anc.html'), OVER_HTML); await wait(600); fire('reply:final'); J.s.turnOpen = false; fire('turn:end');
  out.hiddenPopups = Object.values(state('popup')).filter(Boolean);
  shown = true; fire('stage:shown');
  out.popupsAfter = Object.values(state('popup')).filter(Boolean); out.stage = state('stage'); out.overview = J.explore.active();
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-handback-")
    r = subprocess.run(["node", "-e", JS.replace("OVER_HTML", json.dumps(OVER)), ROOT, d], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the display ran", False, (r.stderr or r.stdout)[-400:]); return
    check("with the screen given back, an answer goes to the pop-ups", "anc.html#overview" in o["hiddenPopups"], str(o["hiddenPopups"]))
    check("'take the screen': it moves onto the stage and the pop-ups close",
          o["stage"].get("over") == "anc.html#overview" and not o["popupsAfter"] and o["overview"] is True, json.dumps(o)[:300])
    kit = open(os.path.join(ROOT, "app", "features", "screen", "web", "kit.js"), encoding="utf-8").read()
    check("a chart's % change only for prices and totals (not temperatures, rates, values around zero)", "const pctOk = series[0].values.every((v) => v == null || v > 0)" in kit)
    s = on_screen("""state({ speaking: true, cap: { said: 'It is done.' } }); out.said = words('said'); const quiet = async (ms) => { for (let i = 0; i < ms / 500; i++) { state({ level: i, cap: {} }); await wait(500); } };
      await quiet(6000); out.faded = [words('said'), $('said').classList.contains('old')]; await quiet(6500); out.gone = words('said');
      state({ cap: { said: 'One.' } }); await quiet(3000); state({ cap: { said: 'Two.' } }); await wait(20000); out.next = [words('said'), $('said').classList.contains('old')];""")
    check("his words fade once (not re-armed many times a second), and new ones are not taken away by it",
          [s.get("said"), s.get("faded"), s.get("gone"), s.get("next")] == ["It is done. ", ["It is done. ", True], "", ["Two. ", False]], str(s))
