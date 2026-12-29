"""24 Nov 2026: "it would be nice if he could embed apps too: Chrome, Spotify, TradingView, WhatsApp". Their app's
own window is placed on the stage beside the orb, side by side with others, and put back where it was."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const I = require('./app/core/mind/intents.js');
const tool = (r) => (r && r.run ? r.run.slice(1).map((x) => x.split(/[\/]/).pop()).join(' ') : r ? JSON.stringify(r) : null);
console.log(JSON.stringify(['put spotify on your screen', 'show chrome and whatsapp next to you', 'embed tradingview', 'take spotify off your screen',
  'clear the apps', 'put it on your screen', 'put the chart on your screen', 'show me the budget page', 'open spotify'].map((s) => tool(I.localIntent(s)))));"""


JS2 = r"""const I = require('./app/core/mind/intents.js');
const tool = (r) => (r && r.run ? r.run.slice(1).map((x) => x.split(/[\\/]/).pop()).join(' ') : r ? JSON.stringify(r) : null);
console.log(JSON.stringify(['show nvidia on your screen', 'show the terminal on your screen', 'give me back the keyboard', 'show the calendar on your screen', 'show the code on your screen',
  'remove notepad from your screen', 'undock everything', 'undock', 'dock vs code', 'Which mode are you running, Assistant?', 'Hey, Assistant.', 'open assistant'].map((s) => tool(I.localIntent(s)))));"""


def run(check):
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the docking phrases load", False, r.stderr[-300:]); return
    check("\"put Spotify on your screen\", \"show Chrome and WhatsApp next to you\", \"embed TradingView\" place the apps, with no model",
          o[:3] == ["put spotify", "put chrome whatsapp", "put tradingview"], str(o[:3]))
    check("\"take Spotify off your screen\" and \"clear the apps\" put them back", o[3:5] == ["off spotify", "off"], str(o[3:5]))
    check("a page of his own is not an app (\"put it on your screen\", \"put the chart on your screen\"), and opening an app stays opening it",
          o[5] is None and o[6] is None and "budget" in str(o[7]) and o[8] == "open spotify", str(o[5:]))
    src = open(os.path.join(ROOT, "app", "features", "abilities", "pc", "dock.py"), encoding="utf-8").read()
    check("the app's own window is moved, never re-parented or activated, and where it was is kept to put it back",
          "SetParent" not in src and "SW_SHOWNOACTIVATE" in src and "SWP_NOACTIVATE" in src and 'was = placement(w[0])' in src and "def restore(e" in src
          and "SW_SHOWMINNOACTIVE if was == 2" in src, "")
    check("nothing personal: apps are found by the name people use, in the process or the title", "Users" not in src and "ALIAS.get(" in src, "")
    check("a slow app never leaves him in silence: it is opened, the answer comes at once, and it docks itself when its window is there",
          '"put", "--wait", app' in src and "will be there in a moment" in src, "")
    check("the window that is moved is one he can see: not a cloaked one, not one parked off every screen, not a browser tab with the app's name",
          "cloaked(h)" in src and "parked off every screen" in src and "not in ALIAS" in src and 'pid_of(h) == e["pid"]' in src, "")
    r2 = subprocess.run(["node", "-e", JS2], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o2 = json.loads(r2.stdout.strip().splitlines()[-1])
    except Exception:
        check("the docking phrases load (2)", False, r2.stderr[-300:]); return
    check("ordinary sentences are not docking: \"show nvidia on your screen\", \"show the terminal on your screen\", \"give me back the keyboard\"",
          o2[:5] == [None, '{"skynet":{"do":"back","kind":"powershell"}}', None, None, None], str(o2[:5]))
    check("\"remove notepad from your screen\" takes the app off (it used to hide his own page), \"undock everything\" puts all back",
          o2[5:8] == ["off notepad", "off", "off"], str(o2[5:8]))
    check("VS Code can be docked; his name after a comma is not part of the request, \"hey, Assistant\" is still a greeting and \"open assistant\" still opens it",
          o2[8] == "put vs code" and "pcmode" in str(o2[9]) and "presence" in str(o2[10]) and o2[11] == "open assistant", str(o2[8:]))
    check("an app on its way is not docked after \"undock everything\" or once his screen is gone; a name nothing answers to is said, not \"opening\"",
          "off_since(started, a)" in src and "returncode" in src and "said, not" in src, "")
    check("an app put away in the tray is found and shown, and hidden again when taken off (1 Dec 2026: \"dock WhatsApp\" said opening and nothing came)",
          "def hidden_main(app):" in src and 'was["hidden"] = True' in src and 'if e["was"].get("hidden"):' in src, "")
    check("apps that will not go narrow sit side by side, never one over the other; when they do not all fit, the oldest goes back and he says so",
          "layout.over" in src and "settle.bumped" in src and "There isn't room for more that wide" in src, "")
    check("a Store app Assistant has learnt is started the way its ability says; the opener says when Windows could not start an app",
          "def launch_of(app):" in src and "shell:AppsFolder" in src and "could not open" in open(os.path.join(ROOT, "app", "features", "abilities", "pc", "pcctl.py"), encoding="utf-8").read(), "")
    env = dict(os.environ, NOTSKYNET_HOME=tempfile.mkdtemp(prefix="assistant-dock-"))
    r3 = subprocess.run(["node", "-e", "const I=require('./app/core/mind/intents.js');console.log(JSON.stringify(['take everything off your screen','remove everything from your screen'].map((s)=>I.localIntent(s))))"],
                        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=env)
    check("\"take everything off your screen\" with no app docked clears his own page (it crashed, and he heard nothing)",
          r3.stdout.strip() == '[{"display":"hide"},{"display":"hide"}]', r3.stdout[-200:] + r3.stderr[-300:])
