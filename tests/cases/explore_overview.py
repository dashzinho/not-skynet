"""22 Nov 2026: "for this type of situation he should show the overall info, then ask me where to deep dive ... a nice
high-level visualisation where I could click on items to really go in detail" (before: a briefing ran five slides in
27 seconds and was gone, "dropping all the info like crazy and that's it"; a helper's half-built pages popped up big).
A page with an overview and topics stays by the orb; he says the headline and asks where to start; a topic opens beside
it when tapped or named, here and at once, with what he wrote for it; "next", "all of it" and "back" work; nothing
closes it on a timer; only a page an answer presents appears; a long page goes to the big pop-up."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# an old-style walkthrough: its first step is the overview, the others the topics
WEEK = ('<h1 data-view="small">Your week</h1>'
        + ''.join(f'<section data-step data-say="Step {w} is about {w}."><h2>{w.title()}</h2><div class="stat" data-label="{w}" data-value="{i}"></div></section>'
                  for i, w in enumerate(["sleep", "training", "food", "money"]))
        + '<section><h2>Appendix</h2><p>' + ' '.join(['word'] * 900) + '</p></section>')
# the new form: an overview with tiles that open details
BRIEF = ('<h1 data-view="small">Sunday briefing</h1><meta name="details" content="brief-full.html">'
         '<section data-overview data-say="Quiet evening, the account held at twelve thousand.">'
         '<div class="t" data-open="money">CHF 12,480</div><div class="t" data-open="parcels">2 parcels</div></section>'
         '<section data-detail="money" data-title="Money" data-say="Friday brought about fifty francs."><h2>Money</h2></section>'
         '<section data-detail="parcels" data-title="Parcels" data-say="The lamp arrives tomorrow."><h2>Parcels</h2></section>'
         '<section data-detail="football" data-title="Football" data-say="Benfica play tonight."><h2>Football</h2></section>')
LONG = '<h1 data-view="small">A long report</h1><p>' + ' '.join(['word'] * 600) + '</p>'

JS = r"""
const fs = require('fs'), path = require('path'), DIR = process.argv[2], ROOT = process.argv[1];
const handlers = {}, sent = [], logs = [], msgs = {};
let endedAt = 0;
const base = {
  G: require(ROOT + '/app/features/screen/glance.js'), L: require(ROOT + '/app/features/voice/phrasing.js'), settings: {}, said: [],
  say: (t) => { base.said.push(t); endedAt = Date.now() + 5; return true; },
  P: { DISPLAY: DIR, person: () => ({ he: 'he', his: 'his', s: 's', He: 'He' }) }, s: { turnOpen: false, turnOpenAt: 0 },
  log: (m) => logs.push(m), on: (e, f) => { (handlers[e] = handlers[e] || []).push(f); }, emit: (e, ...a) => (handlers[e] || []).forEach((f) => f(...a)),
  send: () => {}, sendTo: (role, m) => sent.push([role, m]), hasRole: () => true, hasMain: () => false, fullScreenNow: () => false,
  isSpeaking: () => false, speechEndedAt: () => endedAt, lastSayAt: () => 0, route: () => {}, onMessage: (t, f) => { msgs[t] = f; },
  clients: [], openMain: () => {}, healer: { incident: () => {} }, brain: null, contextLine: () => '',
};
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
const fire = (e, ...a) => (handlers[e] || []).forEach((f) => f(...a));
const shown = () => { const s = {}; for (const [r, m] of sent) if (r === 'popup' && m.t === 'popup') s[m.slot] = m.open ? { id: m.id, size: m.size, html: m.html } : null; return s; };
const up = () => Object.values(shown()).filter(Boolean).map((x) => x.id).sort();
const last = () => base.said[base.said.length - 1] || '';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const out = {};
(async () => {
  await wait(300);
  // a helper writes a page between answers: nothing pops up
  fs.writeFileSync(path.join(DIR, 'half-built.html'), '<h1>Football</h1><p>Some matches</p>');
  await wait(600);
  out.helperPage = up();
  // an answer presents the walkthrough
  J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); fire('request');
  fs.writeFileSync(path.join(DIR, 'week.html'), WEEK_HTML);
  await wait(600);
  fire('reply:final');
  out.first = up();
  out.onlyOverview = Object.values(shown()).filter(Boolean).every((x) => !/Appendix/.test(x.html) && /k-topics/.test(x.html));
  out.head = J.explore.claim('Step sleep is about sleep. Step training is about training. Step food is about food. Step money is about money. Want me to plan Monday?');
  out.claimedTwice = J.explore.claim('again');
  out.handled = J.explore.hear('food');
  out.afterFood = up(); out.saidFood = last();
  let req = { prefix: [] }; fire('request:compose', req); out.context = req.prefix.join(' ');
  msgs.explore({ key: 't1' }); out.tapped = up(); out.saidTap = last();
  out.next = J.explore.hear('yes please'); out.saidNext = last();
  out.back = J.explore.hear('back'); out.afterBack = up();
  out.notMine = J.explore.hear('what is the weather like in oslo tomorrow');
  out.stillUp = up();
  J.s.turnOpen = false; fire('turn:end');
  // the new form, with tiles that open details
  J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); fire('request');
  fs.writeFileSync(path.join(DIR, 'brief.html'), BRIEF_HTML);
  await wait(600);
  fire('reply:final');
  out.brief = up();
  out.briefHead = J.explore.claim('Quiet evening, the account held at twelve thousand. Friday brought about fifty francs, mostly Acme.');
  out.briefTile = J.explore.hear('the parcels'); out.saidParcel = last();
  out.money = J.explore.hear('tell me about money'); out.saidMoney = last();
  // all of it: the rest, one after another after a pause
  base.said.length = 0;
  J.explore.hear('all of it');
  await wait(3300);
  out.auto = base.said.slice();
  // a page of a deep-dive answer goes beside the overview, in the topic's place
  J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); fire('request');
  fs.writeFileSync(path.join(DIR, 'acme.html'), '<h1 data-view="small">Acme</h1><p>Up 4%</p>');
  await wait(600);
  fire('reply:final'); out.deep = up();
  J.s.turnOpen = false; fire('turn:end');
  // 22 Nov 2026 live test: "we did calendar already" re-presented the calendar; "another topic" went to the mind,
  // which said the calendar itself while the overview never showed it
  J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); fire('request');
  fs.writeFileSync(path.join(DIR, 'brief2.html'), BRIEF_HTML.replace(/brief-full/, 'b2-full'));
  await wait(600);
  fire('reply:final'); J.explore.claim('Quiet evening, the account held at twelve thousand.');
  J.s.turnOpen = false; fire('turn:end');
  out.notRequest = J.explore.hear('we did money already');
  out.another = J.explore.hear('another topic'); out.saidAnother = last();
  const n0 = base.said.length;
  out.follow = J.explore.follow("Benfica play tonight, kick-off at quarter to ten. Want a reminder?");
  out.followUp = up(); out.followSilent = base.said.length === n0;
  let rq = { prefix: [] }; fire('request:compose', rq); out.ctx2 = rq.prefix.join(' ');
  J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); fire('request');
  fs.writeFileSync(path.join(DIR, 'acme2.html'), '<h1 data-view="small">Acme</h1><p>Up 4%</p>');
  await wait(600); fire('reply:final'); J.s.turnOpen = false; fire('turn:end');
  // a long page with no topics, asking for a floater: the big pop-up (the overview goes)
  J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); fire('request');
  fs.writeFileSync(path.join(DIR, 'long.html'), LONG_HTML);
  await wait(600);
  fire('reply:final');
  out.long = Object.values(shown()).filter(Boolean).map((x) => `${x.id}:${x.size}`);
  out.overviewAfterBig = J.explore.active();
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-floaters-")
    code = JS.replace("WEEK_HTML", json.dumps(WEEK)).replace("BRIEF_HTML", json.dumps(BRIEF)).replace("LONG_HTML", json.dumps(LONG))
    r = subprocess.run(["node", "-e", code, ROOT, d], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the display ran", False, (r.stderr or r.stdout)[-400:]); return
    check("a page written outside an answer (a helper's work in progress) never pops up", o["helperPage"] == [], str(o["helperPage"]))
    check("a walkthrough opens as one overview by the orb, with a topic for each part", o["first"] == ["week.html#overview"] and o["onlyOverview"], str(o["first"]))
    check("he says only the headline, then asks where to dig in (naming the topics)",
          o["head"].startswith("Step sleep is about sleep.") and "training" in o["head"] and "money" in o["head"] and o["head"].endswith("?")
          and "Step food" not in o["head"], o["head"])
    check("...once per overview", o["claimedTwice"] is None)
    check("naming a topic opens it beside the overview, here, with what he wrote for it, and offers what is left",
          o["handled"] is True and o["afterFood"] == ["week.html#overview", "week.html#t2"] and o["saidFood"].startswith("Step food is about food.") and o["saidFood"].endswith("?"), str(o["afterFood"]) + o["saidFood"])
    check("the mind is told the overview, what is opened and what is open now",
          "Overview on his screen" in o["context"] and "Opened: Food" in o["context"] and "Open now: Food" in o["context"], o["context"][:300])
    check("tapping a tile opens its topic in the same place", o["tapped"] == ["week.html#overview", "week.html#t1"] and o["saidTap"].startswith("Step training"), str(o["tapped"]))
    check("'yes please' opens the next topic not seen yet, and the last one ends with his closing offer",
          o["next"] is True and o["saidNext"].startswith("Step money") and o["saidNext"].endswith("Want me to plan Monday?"), o["saidNext"])
    check("'back' closes the topic, the overview stays", o["back"] is True and o["afterBack"] == ["week.html#overview"], str(o["afterBack"]))
    check("anything else goes to the mind", o["notMine"] is False)
    check("nothing closes the overview on a timer", "week.html#overview" in o["stillUp"], str(o["stillUp"]))
    check("the new form: an overview with tiles that open details", o["brief"] == ["brief.html#overview"], str(o["brief"]))
    check("its headline is said and the topics offered", o["briefHead"].startswith("Quiet evening") and "parcels" in o["briefHead"] and "Friday brought" not in o["briefHead"], o["briefHead"])
    check("'the parcels' and 'tell me about money' open their details, with what he wrote for them",
          o["briefTile"] is True and o["saidParcel"].startswith("The lamp arrives tomorrow.") and o["money"] is True and o["saidMoney"].startswith("Friday brought about fifty francs, mostly Acme."), o["saidParcel"] + " | " + o["saidMoney"])
    check("'all of it' walks the rest with a pause, without asking each time", len(o["auto"]) >= 1 and o["auto"][0].startswith("Benfica play tonight.") and "?" not in o["auto"][0].replace("Anything you want to look at more closely?", ""), str(o["auto"]))
    check("a deep-dive answer's page goes beside the overview, in the topic's place", o["deep"] == ["acme.html", "brief.html#overview"], str(o["deep"]))
    check("a remark that names a topic ('we did money already') is not a request for it", o["notRequest"] is False)
    check("'another topic' opens the next one not seen", o["another"] is True and o["saidAnother"].startswith("Friday brought"), o["saidAnother"])
    check("when he talks about a topic himself, it opens beside the overview, quietly, and counts as seen",
          o["follow"] is True and "brief2.html#football" in o["followUp"] and o["followSilent"] and "Opened: Money, Football" in o["ctx2"], str(o["followUp"]) + o["ctx2"][:200])
    check("a long page with no topics goes to the big pop-up, even when it asks for a floater", o["long"] == ["long.html:big"] and o["overviewAfterBig"] is False, str(o["long"]))

    pyw = open(os.path.join(ROOT, "app", "features", "screen", "popup.pyw"), encoding="utf-8").read()
    pop = open(os.path.join(ROOT, "app", "features", "screen", "web", "popup.html"), encoding="utf-8").read()
    kit = open(os.path.join(ROOT, "app", "features", "screen", "web", "kit.js"), encoding="utf-8").read()
    check("the pop-up host runs three windows, laid out in columns beside the orb, flowing away from it", "SLOTS = 3" in pyw and "def layout()" in pyw and "def orb_box()" in pyw and "the next column, further from the orb" in pyw)
    check("each window knows its slot and ignores the others' messages", "const SLOT = +(" in pop and "if (m.slot != null && +m.slot !== SLOT) return;" in pop)
    check("a floater is as tall as its page; with less room the page scales down, it never scrolls",
          "function fitNow()" in pop and "t: 'zoom'" in pop and "m.t === 'zoom'" in kit)
    check("a tapped tile reaches Assistant (kit -> pop-up -> server)", "closest('[data-open]')" in kit and "t: 'explore', key:" in pop)

    hp = open(os.path.join(ROOT, "app", "core", "mind", "helpers.js"), encoding="utf-8").read()
    check("his session's helpers are followed (working, quiet, stopped, done), for the orb, his prompt and 'are you still on it?'",
          "J.helpers = { list, active, say, show, scan" in hp and "'quiet'" in hp and "'stopped'" in hp and "[Background:" in hp)
