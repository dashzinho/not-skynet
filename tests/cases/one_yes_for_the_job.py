"""30 Dec 2026: a yes had to be said three and four times, and once for every step of one job. Now the app asks, in its own
words, about what a step does; the answer is judged once and signed; and it holds for that and for the rest of the same job.
The real guard, asks.js, judge.js, record and askctl.py."""
import asking

ASKCTL = "app/core/engine/guard/askctl.py"


def run(check):
    with asking.App() as app:
        # ---- one step, one question
        app.do("open")
        why = app.guard('rm -rf "D:/made-up/Old Photos"')
        a = app.asked
        check("a delete is held, and the app asks: what it is, by its name", a["said"] == ["Delete old photos for good?"] and "the app is asking them now" in why and "Do not ask yourself" in why, f"{a} {why}")
        check("the model's own question beside it is not said, and what else it says is", app.do("mind", text="Those are your old photos. Shall I delete them?")["said"] == ["Those are your old photos."], "")
        again = app.guard('rm -rf "D:/made-up/Old Photos"')
        check("tried again before the answer: the same question, not said twice", again and app.asked["said"] == [], str(app.asked))
        r = app.hear("Yes, delete them.", score=0.6)
        check("the yes is taken at once and the mind is told to do it", r["took"] and r["ask"] is None and "said yes to: Delete old photos for good?" in r["sent"][0], str(r))
        check("the step goes, written another way", app.guard("Remove-Item -Recurse -Force 'D:/made-up/Old Photos'", tool="PowerShell") == "", "")
        check("...once more if it failed, and one thing in that folder too", app.guard('rm -rf "D:/made-up/Old Photos"') == "" and app.guard('cd "D:/made-up/Old Photos" && rm a.jpg') == "", "")
        for what, cmd in (("another folder", 'rm -rf "D:/made-up/Photos"'), ("the folder above", "rm -rf D:/made-up"), ("a way out of it", 'rm -rf "D:/made-up/Old Photos/../New"'),
                          ("a second thing on the line", 'rm -rf "D:/made-up/Old Photos" && git push'), ("what cannot be read", 'rm -rf "D:/made-up/Old Photos" $X')):
            check(f"...but not {what}", app.guard(cmd) != "", cmd)
            app.do("press", yes=False)
        # ---- no
        app.guard("git push origin main", cwd=app.home)
        check("a push is asked by its folder's name", app.asked["said"][0].startswith("Push ") and app.asked["said"][0].endswith("to GitHub?"), str(app.asked["said"]))
        r = app.hear("No, leave it.", score=0.6)
        check("no is no: the mind is told so, and the step is not asked again", r["took"] and "said no to" in r["sent"][0] and "said no" in app.guard("git push origin main") and app.do("look")["ask"] is None, str(r))

    with asking.App() as app:
        # ---- a whole job
        out = app.run(ASKCTL, "job", "--act", "uninstall: Kestrel", "--act", "delete: D:/made-up/Kestrel Saves", "--act", "send: Robin")
        check("a job is one question that names all of it", app.asked["said"] == ["Uninstall kestrel, delete kestrel saves for good and send it to robin, all of it?"] and "one yes covers all of it" in out, f"{out} {app.asked}")
        app.hear("Yeah, go ahead, do all of it.", score=0.5)
        check("the steps go on that one yes", app.guard("winget uninstall --id Example.Kestrel --silent") == "" and app.guard('rm -rf "D:/made-up/Kestrel Saves"') == "", str(app.asked))
        check("...what follows from it too: the folder the removed program left", app.guard('rm -rf "C:/Program Files/Kestrel"') == "", "")
        helped = app.guard('rm "D:/made-up/Kestrel Saves/slot1.sav"', agent_id="h1")
        check("...and a helper's step of the same job", helped == "", helped)
        beyond = app.guard('rm -rf "D:/made-up/Letters"')
        check("what goes beyond it is asked", beyond and app.asked["said"] == ["Delete letters for good?"], str(app.asked))
        app.hear("no", score=0.5)
        check("a no to that is no no to the job", app.guard("winget uninstall --id Example.Kestrel") == "", "")
        app.do("talk", text="What's the weather tomorrow? No idea if I need a coat, to be honest.")
        check("...nor is other talk with a no in it", app.guard("winget uninstall --id Example.Kestrel") == "", "")
        app.do("talk", text="Stop, don't delete anything.")
        check("their stop ends it", app.guard("winget uninstall --id Example.Kestrel") != "", "")
        app.do("press", yes=False)
        for bad in (["--act", "delete: D:/"], ["--act", "delete: the old stuff"], ["--act", "pay: a lamp"], ["--act", "wipe: all"], []):
            check(f"a job that cannot be read is not asked: {bad}", "Not asked" in app.run(ASKCTL, "job", *bad) and app.asked["said"] == [], "")
        check("a run nobody attends has no job", "could not be put" in app.run(ASKCTL, "job", "--act", "uninstall: Kestrel", NOTSKYNET_UNATTENDED="1") and app.asked["ask"] is None, "")

    with asking.App() as app:
        # ---- a helper asks through the app
        why = app.guard("rm -rf D:/made-up/Tiles", agent_id="h1")
        check("a helper's step is put to them, and it is told how to wait", app.asked["said"] == ["Delete tiles for good?"] and "askctl.py wait" in why, why)
        r = app.hear("sure", score=0.5)
        check("...the mind is not told to do it as well", r["took"] and r["sent"] == [], str(r))
        check("...and the helper's step goes", app.guard("rm -rf D:/made-up/Tiles", agent_id="h1") == "", "")
        why = app.guard("rm -rf D:/made-up/Tiles", env={"NOTSKYNET_UNATTENDED": "1"})
        check("a run nobody attends never goes on a yes", why != "" and app.asked["ask"] is None, why)
        # ---- refusals come first
        product = asking.ROOT.replace("\\", "/")
        why = app.guard(f"rm -rf D:/made-up/Tiles && echo x > {product}/app/core/mind/front.js")
        check("what is never allowed is refused before anything is asked", why and app.asked["ask"] is None, why)
