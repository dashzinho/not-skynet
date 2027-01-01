"""20 Dec 2026: a short follow-up is judged at seven tenths of the voice bar, because their own quick answers score
low (ears/listener.py). That is right for a conversation, and it was also the bar for the "yes" that lets a send, a
purchase or a deletion go: a television or someone else in the room saying "yes" inside the minute could give it.
While something waits for their yes, a yes must reach the full bar, or it is not taken: nothing is done, nothing is
recorded as a yes, and the question is asked again. Their own key, a wake word plainly in their voice, no voiceprint at
all, and anything that is not a yes are as before. (Whose yes and to what: whose_yes_and_to_what.py.)
And NVIDIA's service is in the one table of who can fill a helper, like the others that speak the same protocol."""
import json, os, subprocess, time

import asking

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const { permits, refuses } = require('./app/features/ears/ear.js'), H = require('./app/core/mind/helpermodel.js'), C = require('./app/core/engine/plugs/catalogue'), out = {};
out.nvidia = [H.remote('nvidia:meta/llama-3.1-8b-instruct'), H.resolve('nvidia:meta/llama-3.1-8b-instruct'), C.kinds('chat').includes('nvidia'), C.kinds('hear').includes('nvidia')];
const his = 'Shall I take the lunch off?';
out.voice = [permits('Yes.', ''), permits('That one can go.', his), permits('That one can go.', 'The soup is ready.'), refuses('Okay, keep it.'), refuses('Yes, go on.')];
console.log(JSON.stringify(out));
"""

# every way a yes is put (engine/guard/judge.js), and what only has such a word in it
YES = ['Yes.', 'Yes, go on.', 'Sure, go on then.', 'yeah go ahead', 'Okay, send it.', 'uh, yes please', 'Alright.', 'All right then', 'Fine.', 'Sounds good.', 'Of course.', 'Go on.', 'Go.', 'Proceed', 'That works.', 'Works for me', 'Definitely.', 'Exactly.', 'Mhm.', 'Uh huh.', 'Do that.', 'Just do it', 'Sure thing',
       "That's fine.", 'It is okay', 'I do.', 'Go for it', 'Run it.', 'Delete it.', 'You can.', 'You have my permission', 'I approve', 'Feel free.', 'Assistant, alright.', 'Assistant fine', 'Uh, fine.', 'Claro.', 'Oui.', 'S\u00ed.', 'Genau', 'yes yes yes go ahead and do it now']
OTHER = ['Go to the next song.', 'Pause the music.', 'The fine print is long.', 'I do the dishes on Sunday.', 'Simple enough for me.', 'What time is it?', 'Change the second line first.']


def run(check):
    import consent
    with asking.App() as app:
        state = os.path.join(app.home, "state")
        os.makedirs(state, exist_ok=True)

        def answer(text, **voice):
            """they are asked, and this is heard: 'yes' or 'no' when it was taken for one, 'asked again', or 'passed on'"""
            app.do("look")
            consent.clear_ask(state); app.do("look")
            at = consent.note_ask("guard", state=state, key=f"{text} {time.time()}", acts=[{"kind": "delete", "target": "d:/made-up/letters"}])
            app.do("look")
            r = app.hear(text, **voice)
            if r["ask"] is None:
                return "yes" if any("said yes" in x for x in r["sent"]) else "no"
            return "asked again" if r["took"] and r["said"] and r["ask"]["at"] == at and not r["sent"] else "passed on"

        got = {t: answer(t, score=0.36) for t in YES}
        check("while something waits for their yes, a yes under the full voice bar is not taken, however it is put", "yes" not in got.values() and got["Yes."] == got["yeah go ahead"] == "asked again", str(got))
        got = [answer("Yes.", **v) for v in (dict(score=0.44), dict(score=0.36, plainAt=(time.time() - 300) * 1000), dict(score=0.4, bareyes=True, vouched=True, plainAt=time.time() * 1000))]
        check("...nor just under it, long after they were last plainly heard, or as a bare yes to an open microphone", got == ["asked again"] * 3, str(got))
        got = [answer("Yes.", **v) for v in (dict(score=0.45), dict(score=0.8), dict(score=0.1, trigger="key"), dict(score=0.1, vouched=True), dict(enrolled=False), dict(score=0.1, bar=0))]
        check("at the bar or over it, by their key, after a wake word plainly theirs, with no voiceprint, or with the check off, it is", got == ["yes"] * 6, str(got))
        got = {t: answer(t, score=0.36) for t in OTHER}
        check("what is not a yes is never held by this: another request goes on, a no is a no", set(got.values()) == {"passed on"} and answer("No, cancel that.", score=0.36) == "no", str(got))
    with asking.App() as app:
        # the question said once more after other talk, and a voice that is not theirs keeps saying yes to it
        cmd = "rm -rf D:/made-up/letters"
        app.guard(cmd); time.sleep(1.1)
        app.do("talk", text="What's the weather?"); time.sleep(1.1)
        app.do("passed"); app.do("close")
        took = [app.hear("Yes.", score=0.36)["took"] for _ in range(4)]
        if not all(took):
            app.do("talk", text="Yes.")                             # (what the app does with words that are no answer: mind/requests.js)
        check("...however often it is said: a third quiet yes does not go on as an ordinary one that lets it out", app.guard(cmd) != "", str(took))
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=ROOT)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the modules run", False, (r.stdout + r.stderr)[-400:])
        return
    src = open(os.path.join(ROOT, "app", "features", "ears", "ear.js"), encoding="utf-8").read()
    a, b = src.find("J.asking.hear(m.text"), src.find("J.submit(m.text")
    check("it is decided before the words are heard by anything else or sent on", 0 < a < b and a < src.find("J.emit('heard', m.text"), str([a, b]))
    check("a doubtful voice gives no yes, nor any answer to his own offer to delete; what it takes back is signed", o["voice"] == [True, True, False, True, False], str(o["voice"]))
    n = o["nvidia"]
    check("NVIDIA's service can fill a helper: its address, a bearer key, chat only",
          n[0] is True and n[1].get("base") == "https://integrate.api.nvidia.com/v1" and n[1].get("model") == "meta/llama-3.1-8b-instruct" and n[2] is True and n[3] is False, str(n))
