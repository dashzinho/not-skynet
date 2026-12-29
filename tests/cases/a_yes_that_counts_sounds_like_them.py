"""20 Dec 2026: a short follow-up is judged at seven tenths of the voice bar, because their own quick answers score
low (ears/listener.py). That is right for a conversation, and it was also the bar for the "yes" that lets a send, a
purchase or a deletion go: a television or someone else in the room saying "yes" inside the minute could give it.
While something waits for their yes, a yes-shaped reply must reach the full bar, or it is not taken: nothing is
submitted, nothing is recorded as said, and he asks for a few more words. Their own key, a wake word plainly in
their voice, no voiceprint at all, and anything that is not a yes are as before.
And NVIDIA's service is in the one table of who can fill a helper, like the others that speak the same protocol."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const E = require('./app/features/ears/ear.js'), H = require('./app/core/mind/helpermodel.js'), C = require('./app/core/engine/plugs/catalogue');
const ask = { text: 'Send it?', what: 'send', source: 'mail', at: 1 };
const f = (o) => E.unsureYes({ ask, text: 'Yes.', voice: 0.36, bar: 0.45, trigger: 'followup', vouched: false, ...o });
const out = {};
out.held = [f({}), f({ text: 'yeah go ahead' }), f({ text: 'Okay, send it.' }), f({ voice: 0.44 }), f({ text: 'uh, yes please' })];
out.taken = [f({ voice: 0.45 }), f({ voice: 0.8 }), f({ trigger: 'key' }), f({ vouched: true }), f({ voice: null }), f({ ask: null }), f({ bar: 0 })];
out.notYes = [f({ text: 'What time is it?' }), f({ text: 'No, cancel that.' }), f({ text: 'Change the second line first.' })];
// every other way engine/guard/consent.py takes for a yes, and what only opens like one
out.more = ['Alright.', 'All right then', 'Fine.', 'Sounds good.', 'Of course.', 'Go on.', 'Go.', 'Proceed', 'That works.', 'Works for me', 'Definitely.', 'Exactly.', 'Mhm.', 'Uh huh.', 'Do that.', 'Just do it', 'Sure thing',
  "That's fine.", 'It is okay', 'I do.', 'Go for it', 'Run it.', 'Delete it.', 'Buy it', 'Post it.', 'You can.', 'You have my permission', 'I approve', 'Feel free.', 'Assistant, alright.', 'Assistant fine', 'Marlow, go on.', 'Uh, fine.', 'Claro.', 'Oui.', 'S\u00ed.', 'Genau',
  'yes yes yes go ahead and do it now'].filter((text) => !f({ text }));
out.other = ['Go to the next song.', 'Pause the music.', 'The fine print is long.', 'I do the dishes on Sunday.', 'Simple enough for me.', 'Fine, but later.'].filter((text) => f({ text }));
out.line = E.SAY_MORE;
out.nvidia = [H.remote('nvidia:meta/llama-3.1-8b-instruct'), H.resolve('nvidia:meta/llama-3.1-8b-instruct'), C.kinds('chat').includes('nvidia'), C.kinds('hear').includes('nvidia')];
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=ROOT)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the modules run", False, (r.stdout + r.stderr)[-400:])
        return
    check("while something waits for their yes, a yes under the full voice bar is not taken, however it is put", all(o["held"]), str(o["held"]))
    check("...in any of the words a yes is read from", o["more"] == [], str(o["more"]))
    check("...and not what only has such a word in it", o["other"] == [], str(o["other"]))
    check("at the bar or over it, by their key, after a wake word plainly theirs, with no voiceprint, with nothing waiting, or with the check off: as before",
          not any(o["taken"]), str(o["taken"]))
    check("what is not a yes is never held by this: a question, a no, a change", not any(o["notYes"]), str(o["notYes"]))
    check("he asks for a few more words, and says why", "tell" in o["line"] and "you" in o["line"] and len(o["line"].split()) <= 20, o["line"])
    src = open(os.path.join(ROOT, "app", "features", "ears", "ear.js"), encoding="utf-8").read()
    a, b = src.find("unsureYes({"), src.find("J.submit(m.text")
    check("it is decided before the words are heard by anything else or sent on", 0 < a < b and a < src.find("J.emit('heard', m.text"), str([a, b]))
    n = o["nvidia"]
    check("NVIDIA's service can fill a helper: its address, a bearer key, chat only",
          n[0] is True and n[1].get("base") == "https://integrate.api.nvidia.com/v1" and n[1].get("model") == "meta/llama-3.1-8b-instruct" and n[2] is True and n[3] is False, str(n))
