"""20 Nov 2026: "he is not using visualisations enough... he should show me facts instead of reading everything out
loud", and "he should also be proactive about closing those visualisations when the topic is done. He should ask tho".
The instructions now make a display page the default whenever an answer carries facts; a reply that reads out a pile
of figures with nothing on screen is noticed and the next request reminds him; the context tells him which pop-up is
open, and he asks before closing it when its topic is over."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOADS = ("Fair, it's less fussy than it sounds, and the numbers are safe. The books add up to about thirty-five kilos a shelf, "
         "the atlases' twenty-five plus the paperbacks' ten. The safe upper limit is a hundred, so you're at about a third of it. "
         "The boards come to roughly two hundred ten centimetres.")
CHAT = ("Right, winter's a good time for it. Start with technique, not recipes: learn to hold a knife properly, cook rice and pasta "
        "well, roast a chicken, and make one good pan sauce. Those few skills carry into almost everything else.")


def run(check):
    js = "const L=require('./app/core/engine/run/local');console.log(JSON.stringify([L.factHeavy(process.argv[1]),L.factHeavy(process.argv[2]),L.factHeavy('Done. It is 12 euros.')]))"
    r = subprocess.run(["node", "-e", js, LOADS, CHAT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-300:])
        return
    check("a reply full of figures counts as facts to show", o[0] is True, "")
    check("advice without figures does not", o[1] is False, "")
    check("a short result with one number does not", o[2] is False, "")
    srv = __import__("source").app_source()
    check("writing a display page this turn counts as showing it", "shown = true" in srv and "J.isDisplayPath(fp)" in srv, "")
    check("figures read out with nothing shown remind the next request", "L.factHeavy(t)" in srv and "nudge = true" in srv and "if (nudge)" in srv, "")
    check("the context says which pop-up is open", "${p.size === 'big' ? 'big pop-up' : 'floater'}" in srv, "")
    vp = os.path.join(ROOT, "starter", "brain", "instructions.md")
    if os.path.exists(vp):
        t = open(vp, encoding="utf-8").read()
        check("showing facts is the default in a discussion", "Show, don't read out." in t and "Never read out a list or a table that is on the screen" in t, "")
        check("a finished page is not asked about: it goes when another comes or they say so", "never ask whether to close it" in t, "")
