"""Dec 2026: the assistant rewrote the briefing page already up (same id) after closing a task. The overview restarted
("overview closed (another overview)"), forgot which topics were seen, and claimed the next reply for the headline and
topic menu, so his actual question was answered with the greeting again (twice in two minutes). A rewrite of the
overview already up now updates it quietly, keeps seen/current topics (the open topic refreshed) and leaves the reply
alone; a new presentation (another id, or the old one no longer up) starts as before."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const ROOT = process.argv[1];
const pages = {}, slots = {}; let n = 0; const logs = [], said = [];
const page = (v) => '<h1>Briefing</h1><section data-overview data-say="All quiet ' + v + '."><p>x</p></section>'
  + '<section data-detail="money" data-title="Money" data-say="Money ' + v + '."><h2>Money</h2><p>money ' + v + '</p></section>'
  + '<section data-detail="mail" data-title="Mail" data-say="Mail ' + v + '."><h2>Mail</h2></section>';
const J = { L: require(ROOT + '/app/features/voice/phrasing.js'), log: (m) => logs.push(m), say: (t) => said.push(t), on: () => {},
  isSpeaking: () => false, speechEndedAt: () => 0, s: {}, P: { person: () => ({ he: 'he', his: 'his' }) } };
const S = { G: require(ROOT + '/app/features/screen/glance.js'), page: (id) => pages[id], popupsOn: () => true,
  open: (p, size, o) => { const k = o && o.slot !== undefined ? o.slot : n++; slots[k] = { open: true, ...p }; return k; },
  close: (k) => { if (slots[k]) slots[k].open = false; }, isOpen: (k) => k >= 0 && !!slots[k] && slots[k].open };
require(ROOT + '/app/features/screen/explore.js')(J, S);
const out = {};
pages['b.html'] = { id: 'b.html', html: page('one') };
out.started = J.explore.start('b.html');
out.head = J.explore.claim('All quiet one. Money one.');
J.explore.open('money', 'test');
// the same page rewritten while it is up
pages['b.html'] = { id: 'b.html', html: page('two') };
out.again = J.explore.start('b.html', { own: false });
out.closedLogs = logs.filter((l) => /overview closed/.test(l)).length;
out.claimAfter = J.explore.claim('Here is the answer to what you asked.');
out.topicHtml = Object.values(slots).filter((s) => s.open && /#money$/.test(s.id)).map((s) => s.html).join('');
out.overHtml = Object.values(slots).filter((s) => s.open && /#overview$/.test(s.id)).map((s) => s.html).join('');
// another id: a new presentation
pages['c.html'] = { id: 'c.html', html: page('three') };
J.explore.start('c.html');
out.newClaim = J.explore.claim('All quiet three.');
console.log(JSON.stringify(out));
process.exit(0);   // (the overview's timers would keep node alive)
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the overview ran", False, (r.stderr or r.stdout)[-400:]); return
    check("a rewrite of the overview already up does not close and restart it", o["again"] and o["closedLogs"] == 0, str(o["closedLogs"]))
    check("the next reply after a rewrite is said as written (no headline/menu)", o["claimAfter"] is None, str(o["claimAfter"]))
    check("seen and current topic are kept", 'seen' in o["overHtml"] and ' on"' in o["overHtml"], o["overHtml"][:300])
    check("the open topic shows the new content", "money two" in o["topicHtml"], o["topicHtml"][:200])
    check("another page id is a new presentation and claims its headline", bool(o["newClaim"]), str(o["newClaim"]))
