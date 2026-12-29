"""20 Nov 2026: "sometimes he opens a pane to show me info and it has previous info on it. He should work on info in the
background then only show it when the info is done and set. Plus clean previous info from the pane." A page written
during a request is now held until the spoken answer starts (or the request ends) and dropped on "stop"; the pop-up
draws a new page out of sight and appears only once it is ready, and wipes the old page when it hides."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    srv = __import__("source").app_source()
    pop = open(os.path.join(ROOT, "app", "features", "screen", "web", "popup.html"), encoding="utf-8").read()
    check("a page written while he works is held back", "held until the answer is ready" in srv and "held = held.filter((x) => x !== show).concat(show)" in srv, "")
    check("it is shown when the spoken answer starts", "J.on('reply:final', () => release('answer ready'))" in srv and "J.emit('reply:final')" in srv, "")
    check("or when the request ends", "J.on('turn:end', () => release('request done'))" in srv, "")
    check("and dropped when he says stop", "dropped (cancelled)" in srv, "")
    check("a stuck request still shows it after three minutes", "release('still working after three minutes')" in srv, "")
    check("the pop-up waits for the new page to draw before appearing", "showWhenReady(m.size)" in pop and "if (waitShow) {" in pop, "")
    check("the old page is wiped when the pop-up hides", "$('f').srcdoc = ''" in pop, "")
    check("it does not resize on screen while the new page is still loading", "if (cur.open && !waitShow)" in pop, "")
    vp = os.path.join(ROOT, "starter", "brain", "instructions.md")
    if os.path.exists(vp):
        t = open(vp, encoding="utf-8").read()
        check("he writes a reused page fresh, not on top of the old one", "write the whole page fresh with Write" in t, "")
