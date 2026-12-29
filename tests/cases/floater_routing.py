"""22 Nov 2026: he wants pages as floaters (the panel in the corner, out of his way) unless they are really detailed,
with graphs. Before, almost every page (19 of 33 that week) took the big pop-up in the middle of the screen. Now a
tiny answer is a card, an ordinary list, table or comparison floats with all of its information, and only several
charts, a wide or very long table or a long report open the big pop-up on their own. "Make it bigger" and "make it
smaller" move the page between the two."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROWS = "".join(f"<tr><td>Item {i}</td><td class='num'>{i * 3} EUR</td></tr>" for i in range(12))
WIDE = "<table><tr>" + "".join(f"<th>c{i}</th>" for i in range(7)) + "</tr><tr>" + "".join(f"<td>{i}</td>" for i in range(7)) + "</tr></table>"
PAGES = {
    "tiny": ("<h1>Weather</h1><div class='stats'><div class='stat' data-label='Now' data-value='12°'></div></div>", "card"),
    "list": ("<h1>Sale picks</h1><p class='muted'>Zalando, today</p><table>" + ROWS + "</table>", "small"),
    "asked-popup-plain": ("<h1 data-view='popup'>Plan</h1><p>short</p>", "big"),
    "two-charts": ("<h1>Portfolio</h1><div class='chart' data-type='line'></div><div class='chart' data-type='bar'></div>", "big"),
    "wide-table": ("<h1>Specs</h1>" + WIDE, "big"),
    "long-report": ("<h1>Weekly review</h1><p>" + "word " * 700 + "</p>", "big"),
    "steps": ("<h1>Brief</h1><section data-step data-say='first'>a</section><section data-step data-say='second'>b</section>", "small"),
    "forced-small": ("<h1 data-view='small'>Specs</h1>" + WIDE, "small"),
}

CODE = r"""
const G = require(process.argv[1] + '/app/features/screen/glance.js'), I = require(process.argv[1] + '/app/core/mind/intents.js');
const pages = JSON.parse(process.argv[2]), out = {};
for (const [k, [h]] of Object.entries(pages)) {
  const g = G.extract(h), s = G.stepsOf(h).length;
  out[k] = g.view === 'small' ? 'small' : g.view === 'card' && !s ? 'card' : G.isHeavy(h, g) ? 'big' : (G.isLong(h, g) || s) ? 'small' : 'card';
}
out.intents = ['make it bigger', 'make it smaller', 'expand it'].map((t) => (I.localIntent(t) || {}).display);
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", CODE, ROOT, json.dumps(PAGES)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        got = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the routing ran", False, (r.stderr or r.stdout)[-300:]); return
    wrong = [f"{k}: {got.get(k)} (want {want})" for k, (_, want) in PAGES.items() if got.get(k) != want]
    check("tiny answers are cards, ordinary pages float, only detailed ones take the big pop-up", not wrong, "; ".join(wrong))
    check("'make it bigger' / 'make it smaller' move it, 'expand it' still opens the card", got["intents"] == ["big", "small", "more"], str(got["intents"]))
    src = open(os.path.join(ROOT, "app", "features", "screen", "display.js"), encoding="utf-8").read()
    check("the same rule is the one the display uses", "heavy ? pop('big') : (long || steps.length) ? pop('small') : 'card'" in src, "")
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("his instructions: pages go to the screen, which is the brain (pop-ups when the screen is given back), scaled to fit, never scrolled",
          "Your screen is the brain, full screen on a monitor of its own" in ins and "pages show as pop-ups beside it" in ins and "Nothing scrolls" in ins, "")
