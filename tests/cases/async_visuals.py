"""22 Nov 2026: he wants visuals to feel like natural pop-ups appearing while Assistant explains them, and async: no
silent wait while a page is built. A walkthrough a background helper finishes between requests is held until Assistant
starts explaining it (or shown on its own if nobody does), the pop-up lights up each sentence as it is spoken and glows
while he talks, and in the floater the steps build up instead of replacing each other."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PAGE = """<h1>Your week</h1><p class="muted">today</p>
<section data-step data-say="You slept better this week."><div class="stat" data-label="Sleep" data-value="7.4 h"></div></section>
<section data-step data-say="Training was down a session."><div class="stat" data-label="Sessions" data-value="3"></div></section>"""

JS = r"""
const fs = require('fs'), path = require('path'), DIR = process.argv[2], ROOT = process.argv[1];
const handlers = {}, sent = [], logs = [];
const base = {
  G: require(ROOT + '/app/features/screen/glance.js'), settings: {}, P: { DISPLAY: DIR }, s: { turnOpen: false, turnOpenAt: 0 },
  log: (m) => logs.push(m), on: (e, f) => { (handlers[e] = handlers[e] || []).push(f); }, emit: () => {},
  send: () => {}, sendTo: (role, m) => sent.push([role, m]), hasRole: () => true, hasMain: () => false, fullScreenNow: () => false,
  isSpeaking: () => speaking, speechEndedAt: () => 0, lastSayAt: () => 0, route: () => {}, onMessage: () => {},
  clients: [], openMain: () => {}, healer: { incident: () => {} }, brain: null,
};
let speaking = false;
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const fire = (e, ...a) => (handlers[e] || []).forEach((f) => f(...a));
const popups = () => sent.filter(([r, m]) => r === 'popup' && m.t === 'popup' && m.open);
const out = {};
setTimeout(() => {
  fs.writeFileSync(path.join(DIR, 'week.html'), PAGE_HTML);
  setTimeout(() => {
    out.heldAlone = logs.some((l) => /week\.html held for its narration/.test(l)) && popups().length === 0;
    J.s.turnOpen = true; J.s.turnOpenAt = Date.now();
    fire('reply:final');
    const p = popups();
    out.openedOnReply = p.length === 1 && p[0][1].id.startsWith('week.html');   // a deck: week.html#1, then #2
    out.size = p.length ? p[0][1].size : null;
    speaking = true; fire('speech:piece', 'Training was down a session.');
    out.spot = sent.some(([r, m]) => r === 'popup' && m.t === 'spot' && /Training/.test(m.text));
    out.step = sent.some(([r, m]) => m.t === 'popupstep' && m.step === 1) || logs.some((l) => /step 2 of 2/.test(l));
    setTimeout(() => {
      out.talking = sent.some(([r, m]) => r === 'popup' && m.t === 'talking' && m.on === true);
      console.log(JSON.stringify(out)); process.exit(0);
    }, 450);
  }, 700);
}, 300);
"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-async-")
    code = JS.replace("PAGE_HTML", json.dumps(PAGE))
    r = subprocess.run(["node", "-e", code, ROOT, d], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the display ran", False, (r.stderr or r.stdout)[-400:]); return
    check("a helper's walkthrough written between requests waits for Assistant to explain it", o["heldAlone"], str(o))
    check("...and pops up the moment his explanation starts, as a floater", o["openedOnReply"] and o["size"] == "small", str(o))
    check("each spoken sentence is sent to the pop-up to light up, and the steps follow his voice", o["spot"] and o["step"], str(o))
    check("the pop-up is told while he is talking about it", o["talking"], str(o))
    kit = open(os.path.join(ROOT, "app", "features", "screen", "web", "kit.js"), encoding="utf-8").read()
    css = open(os.path.join(ROOT, "app", "features", "screen", "web", "kit.css"), encoding="utf-8").read()
    pop = open(os.path.join(ROOT, "app", "features", "screen", "web", "popup.html"), encoding="utf-8").read()
    check("in the floater the steps build up (earlier ones stay, dimmed)", "k-build" in kit and "k-step-done { display: block" in css.replace(".k-step-done, body.k-steps.k-build article[data-step].k-step-done", ".k-step-done"), "")
    check("the pop-up passes sentences to the page and glows while he talks", "t: 'spot'" in pop and "classList.toggle('talking'" in pop, "")
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("his instructions: slow visuals go to a background helper, he answers at once", "Visuals that take work" in ins and "are built in the background. Answer at once" in ins, "")
