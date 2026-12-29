"""30 Nov 2026: the briefing's topics get subsections (Money: Investments, Budget, Savings; Mail: Mail, Parcels), each
with its own short summary inside the topic, each opening on its own when tapped or named."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BRIEF = ('<h1 data-view="small">Monday briefing</h1>'
         '<section data-overview data-say="Calm start, the account is steady.">'
         '<div data-open="money">CHF 12,480</div><div data-open="mail">1 parcel</div></section>'
         '<section data-detail="money" data-title="Money" data-say="Money is fine overall."><h2>Money</h2>'
         '<section data-sub="investments" data-title="Investments" data-say="The account is up two percent."><p>NAV</p></section>'
         '<section data-sub="budget" data-title="Budget" data-say="You spent about eighty this month."><p>Spend</p></section>'
         '<section data-sub="savings" data-title="Savings" data-say="Fifty went to savings."><p>Saved</p></section></section>'
         '<section data-detail="mail" data-title="Mail" data-say="One thing needs you."><h2>Mail</h2>'
         '<section data-sub="mail" data-title="Mail" data-say="The landlord wants an answer."><p>Landlord</p></section>'
         '<section data-sub="parcels" data-title="Parcels" data-say="A parcel arrives tomorrow."><p>Lamp</p></section></section>')

JS = r"""
const ROOT = process.argv[1], handlers = {}, said = [], opened = [];
const J = { L: require(ROOT + '/app/features/voice/phrasing.js'), log: () => {}, on: (e, f) => { (handlers[e] = handlers[e] || []).push(f); },
  say: (t) => said.push(t), isSpeaking: () => false, speechEndedAt: () => 0, s: {}, P: { person: () => ({ he: 'he', his: 'his' }) } };
let n = 0; const slots = {};
const lastTopic = () => opened.filter((i) => !i.endsWith('#overview')).pop();
const S = { G: require(ROOT + '/app/features/screen/glance.js'), page: () => ({ html: BRIEF_HTML }),
  open: (p, size, o) => { const s = o && o.slot != null ? o.slot : n++; slots[s] = p; opened.push(p.id); return s; },
  close: (s) => { delete slots[s]; }, isOpen: (s) => s in slots };
require(ROOT + '/app/features/screen/explore.js')(J, S);
const out = {};
out.started = J.explore.start('brief.html');
out.chips = (slots[0].html.match(/k-topic[^"]*" data-open="[^"]+"/g) || []).length;
out.money = J.explore.hear('money'); out.moneyHtml = Object.values(slots).map((p) => p.html).join('');
out.budget = J.explore.hear('budget'); out.budgetSaid = said[said.length - 1]; out.budgetId = lastTopic();
out.budgetHtml = slots[1] ? slots[1].html : '';
out.tap = J.explore.open('mail-parcels', 'tapped'); out.parcelSaid = said[said.length - 1];
out.mailName = J.explore.hear('mail'); out.mailId = lastTopic();
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    code = JS.replace("BRIEF_HTML", json.dumps(BRIEF))
    r = subprocess.run(["node", "-e", code, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the overview ran", False, (r.stderr or r.stdout)[-400:]); return
    check("nested subsections do not break the topics: two topics on the overview", o["started"] is True and o["chips"] == 2, str(o["chips"]))
    h = o["moneyHtml"]
    check("a topic shows a tile per subsection with its own short summary",
          all(f'data-open="money-{k}"' in h for k in ("investments", "budget", "savings")) and "about eighty this month" in h and "<p>Spend</p>" not in h, h[-400:])
    check("naming a subsection opens it on its own, with its line",
          o["budget"] is True and o["budgetId"] == "brief.html#money-budget" and o["budgetSaid"].startswith("You spent about eighty")
          and "<p>Spend</p>" in o["budgetHtml"] and "Money · Budget" in o["budgetHtml"], o["budgetId"] + " " + o["budgetSaid"])
    check("tapping a subsection tile opens it", o["tap"] is True and o["parcelSaid"].startswith("A parcel arrives tomorrow."), o["parcelSaid"])
    check("a name shared by a topic and its subsection opens the topic", o["mailName"] is True and o["mailId"] == "brief.html#mail", o["mailId"])
    sk = open(os.path.join(ROOT, "starter", "brain", "skills", "arrival-briefing", "SKILL.md"), encoding="utf-8").read()
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    # (14 Dec 2026: how a page is written left the instructions for the page kit, which they send him to before a first page)
    kit = open(os.path.join(ROOT, "docs", "screen-kit.md"), encoding="utf-8").read()
    check("the briefing skill and the screen rules describe subsections", "data-sub=" in sk and "data-sub=" in kit and "{PRODUCT}/docs/screen-kit.md" in ins)
