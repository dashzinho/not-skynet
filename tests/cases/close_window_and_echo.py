"""After looking at charts in the Assistant window a person asked to close it, and Assistant seemed to stop
working. Two causes, both reproduced here:
1. His own requests were thrown away as echo of Assistant's voice because they reused Assistant's words in another order
   ("Chrome should be open now" after "please open Chrome"; "Can you close the window?" after "To close the window...").
2. "Close the window" only worked word for word; his natural phrasings went to Claude, which had no way to close it."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const L = require('./app/core/engine/run/local');
const said = ["I can't reach your library favourites. The Chrome extension isn't connected, so please open Chrome and make sure the Claude extension is signed in.",
  "Spotify is playing Paper Boats by The Lanterns. To close the window I'd send \"close it\" to Assistant's own local server on this PC.",
  "Paused. The window is still open, so say the word and I'll close it, or just say \"close it\" yourself."];
const out = {};
out.kept = ['Chrome should be open now.', 'I said Chrome should be open now.', 'Can you close the window?'].map((t) => L.stripEcho(t, said, 'wake'));
out.keptFollowup = L.stripEcho('Can you close the window?', said, 'followup');
// a real echo: his own sentence coming back through the microphone while listening for a follow-up
out.echo = L.stripEcho("The Chrome extension isn't connected, so please open Chrome. What about the atlas?", said, 'followup');
out.typed = L.stripEcho("The Chrome extension isn't connected", said, undefined);
const I = (t) => { const r = L.localIntent(t); return r ? (r.display || 'local') : 'claude'; };
out.close = ['Okay, so can you close the tab now, like the Assistant app that you open? Close it, please.',
  'Okay, still, can you close now the Assistant window that you opened, so you go back just to the orb on my desktop?',
  'Close the window.', 'Can you close the window?', 'I have seen the charts, you can close them now', 'Go back to the orb'].map(I);
out.notClose = ['close chrome', 'Close the window and play a random song on Spotify', 'close my ticket in the tracker', 'can you close my spotify'].map(I);
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-300:])
        return
    check("his requests reusing Assistant's words are kept", o["kept"] == ["Chrome should be open now.", "I said Chrome should be open now.", "Can you close the window?"], str(o["kept"]))
    check("kept in follow-up listening too", o["keptFollowup"] == "Can you close the window?", o["keptFollowup"])
    check("a real echo is still removed", o["echo"] == "What about the atlas?", o["echo"])
    check("typed requests are never touched", o["typed"] == "The Chrome extension isn't connected", o["typed"])
    check("his ways of saying close", o["close"] == ["hide"] * 6, str(o["close"]))
    check("other closes are not the window", o["notClose"] == ["claude"] * 4, str(o["notClose"]))
    r = subprocess.run([os.path.join(ROOT, "venv", "Scripts", "python.exe"), os.path.join(ROOT, "app", "features", "screen", "pages.py")], capture_output=True, text=True)
    check("display tool explains itself", "Usage" in (r.stdout + r.stderr), (r.stdout + r.stderr)[-200:])
