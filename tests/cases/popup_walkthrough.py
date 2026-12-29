"""19 Nov 2026: visual answers pop up over whatever he is doing (not the Assistant window), and a walkthrough shows one
step at a time, moving on as Assistant starts saying each step's sentence. Also: the pop-up window must start hidden
(it once came up as a blank white window on his main screen) and never take the keyboard."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PAGE = """<h1 data-view="popup">Briefing</h1>
<section data-step data-say="First, the markets were weak today."><div class="stat" data-label="S&amp;P" data-value="7,324"></div></section>
<section data-step data-say='Second, your split is still mostly tech.'><div class="chart" data-type="radial" data-values="1,2"></div></section>
<section data-step><h2>Hearing</h2><p>Three wake-ups out of four worked.</p></section>"""

JS = r"""
const G = require('./app/features/screen/glance'), L = require('./app/core/engine/run/local');
const page = process.argv[1];
const st = G.stepsOf(page);
const out = { n: st.length, says: st.map((s) => s.say), view: G.extract(page).view };
out.follow = ['First, the markets were weak today.', 'Second, your split', 'is still mostly tech.', 'And three wake-ups out of four worked.', 'Good evening.'].map((t) => G.stepFor(st, t, 0));
out.noBack = G.stepFor(st, 'First, the markets were weak today.', 1);
const I = (t) => { const r = L.localIntent(t); return r ? (r.display || 'other') : 'claude'; };
out.cmds = ['next step', 'previous step', 'open the assistant window', 'show it in the assistant app', 'close it'].map(I);
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, PAGE], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-300:])
        return
    check("three steps read, both quote styles", o["n"] == 3 and o["says"][:2] == ["First, the markets were weak today.", "Second, your split is still mostly tech."], str(o["says"]))
    check("the page asks for the pop-up", o["view"] == "popup", o["view"])
    check("steps follow what he says (also half sentences, and steps without data-say)", o["follow"] == [0, 1, 1, 2, -1], str(o["follow"]))
    check("never goes back on its own", o["noBack"] == -1, str(o["noBack"]))
    check("step commands; 'open the Assistant window' is the settings now (22 Nov 2026)", o["cmds"] == ["next", "prev", "other", "other", "hide"], str(o["cmds"]))
    src = open(os.path.join(ROOT, "app", "features", "screen", "popup.pyw"), encoding="utf-8").read()
    check("pop-up starts hidden, no see-through mode (it showed a white window)", "hidden=True" in src and "transparent=False" in src, "")
    check("pop-up never takes the keyboard", "focus=False" in src and "win.show()" not in src and "SWP_NOACTIVATE" in src, "")
    check("pop-up waits for its page before parking the window (WebView2 E_ABORT)", "events.loaded.wait" in src, "")
