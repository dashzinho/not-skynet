"""20 Nov 2026: "he is not using visualisations enough... he should show me facts instead of reading everything out
loud", and "he should also be proactive about closing those visualisations when the topic is done. He should ask tho".
The instructions make a display page the default whenever an answer carries facts, the app puts an answer on the screen by
itself (said_short_shown_in_full.py), and the context tells him which pop-up is open."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def run(check):
    srv = __import__("source").app_source()
    check("writing a display page this turn counts as showing it", "shown = true" in srv and "J.isDisplayPath(fp)" in srv, "")
    check("the context says which pop-up is open", "${p.size === 'big' ? 'big pop-up' : 'floater'}" in srv, "")
    vp = os.path.join(ROOT, "starter", "brain", "instructions.md")
    if os.path.exists(vp):
        t = open(vp, encoding="utf-8").read()
        check("showing facts is the default in a discussion", "Show, don't read out." in t and "Never read out a list or table that is on the screen" in t, "")
        check("a finished page is not asked about: it goes when another comes or they say so", "never ask whether to close it" in t, "")
