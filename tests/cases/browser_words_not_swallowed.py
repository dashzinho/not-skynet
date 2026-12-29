"""16 Dec 2026, the clean-up review: "next tab", "page down" and "scroll down" are words for the display (his own
page), read before the screen pilot is asked. With no page of his showing they opened an old page of his, or did
nothing at all, in silence: the browser in front never got them. The same fault as "close the tab" (0.21.1).

Now: with nothing of his showing the display does not take them, and the words go on: to the screen pilot when it
takes them, else to the conversation."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const out = {};
function world(ok, pilot) {
  const c = { sent: [], cmds: [], said: [], piloted: [] };
  const J = { L: {}, P: { PY: 'python' }, abilities: { tool: () => null }, brain: { logTurn() {} }, log() {}, say: (t) => c.said.push(t), sendRequest: (t) => c.sent.push(t),
    displayCommand: (cmd) => { c.cmds.push(cmd); return ok; } };
  if (pilot) J.pilot = { fits: (t) => pilot === 'fits', start: (t) => { c.piloted.push(t); return true; } };
  require('./app/core/mind/local-actions.js')(J); c.J = J; return c;
}
const run = (ok, pilot, li, text) => { const c = world(ok, pilot); c.J.runLocal(li, text); return { sent: c.sent, cmds: c.cmds, piloted: c.piloted, said: c.said }; };
out.shown = run(true, 'fits', { display: 'scroll', arg: 'down' }, 'scroll down');
out.pilot = [[{ display: 'scroll', arg: 'down' }, 'scroll down'], [{ display: 'next' }, 'next tab'], [{ display: 'prev' }, 'previous tab']].map(([li, t]) => run(false, 'fits', li, t));
out.mind = run(false, 'no', { display: 'next' }, 'next page');
out.nopilot = run(false, null, { display: 'scroll', arg: 'up' }, 'page up');
out.show = run(false, 'fits', { display: 'show' }, 'show me');
const PL = require('./app/core/mind/pilot.js');
out.real = ['scroll down in the page', 'scroll to the top in the page', 'next tab', 'previous tab'].map((t) => PL.fits(t));
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-500:]); return
    check("with a page of his showing it is scrolled, and nothing goes on", o["shown"] == {"sent": [], "cmds": ["scroll"], "piloted": [], "said": []}, str(o["shown"]))
    check("with nothing of his showing, scroll, next and previous go to the screen pilot", [x["piloted"] for x in o["pilot"]] == [["scroll down in the page"], ["next tab"], ["previous tab"]] and all(not x["sent"] and not x["said"] for x in o["pilot"]), str(o["pilot"]))
    check("words the pilot does not take go to the conversation", o["mind"]["sent"] == ["next page"] and o["mind"]["piloted"] == [], str(o["mind"]))
    check("and so they do with the pilot switched off", o["nopilot"]["sent"] == ["page up"], str(o["nopilot"]))
    check("\"show me\" with nothing to show is still answered at once", o["show"]["said"] == ["There is nothing to show yet."] and not o["show"]["sent"], str(o["show"]))
    check("the real pilot takes those words (a scroll in the page, the next and the previous tab)", o["real"] == [True] * 4, str(o["real"]))
    src = open(os.path.join(ROOT, "app", "features", "screen", "display.js"), encoding="utf-8").read()
    check("the display takes scroll, next and previous only while something of his is showing", "&& showing() ? showInWindow() : false" in src, "")
