"""30 Dec 2026: a yes had to be said three and four times, and once for every step of one job. Now the app asks, in its own
words, about what a step does; the answer is judged once and signed; and it holds for that and for the rest of the same job.
The real guard, asks.js, judge.js, record and askctl.py."""
import datetime as dt, json, os, subprocess, sys, time

import asking

ASKCTL = "app/core/engine/guard/askctl.py"


def run(check):
    with asking.App() as app:
        # ---- one step, one question
        app.do("open")
        why = app.guard('rm -rf "D:/made-up/Old Photos"')
        early = app.asked["said"]
        a = app.do("close")
        check("a delete is held, and the app asks: what it is, by its name", early == [] and a["said"] == ["Delete old photos for good?"] and "the app is asking them now" in why and "Do not ask yourself" in why, f"{a} {why}")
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
        # ---- a line that hides what it deletes
        line = 'cd "D:/made-up/Old Photos" && cat a.txt; echo; rm a.txt && ls -A'
        why = app.guard(line)
        check("a delete whose name cannot be read is not asked as \"Delete files?\": it is to be written plainly", "nothing else on the line" in why and app.do("look")["ask"] is None, why)
        check("...and is not let through either: written plainly the question names it", app.guard('rm "D:/made-up/Old Photos/a.txt"') != "" and "a.txt" in (app.do("look")["ask"] or {}).get("text", ""), str(app.do("look")))
        app.do("press", yes=False)
        app.guard('rm "$F"')
        check("...what can be written no other way is asked as it is, the second time", app.guard('rm "$F"') != "" and (app.do("look")["ask"] or {}).get("text") == "Delete files I can't name?", str(app.do("look")))
        app.do("press", yes=False)
        turns = [app.guard(c) for c in ('rm "$G"', 'rm "$H"', 'rm "$G"')]
        check("...also when two of them are tried in turn", "hides it" in turns[0] and "hides it" in turns[1] and (app.do("look")["ask"] or {}).get("text") == "Delete files I can't name?", str(turns))
        app.do("press", yes=False)

    if os.name == "nt":
        import consent
        act = lambda name: [{"kind": "delete", "target": os.path.join(asking.ROOT, name).replace("\\", "/").lower()}]
        got = [consent.unclear(k, act(n)) for k, n in (("k1", "tests/case s/none.py"), ("k1", "tests/case s/none.py"), ("k2", "tests/asking.py"))]
        check("no yes is asked for what is not there: he is to look for its real name, said once; what is there is asked", "there is nothing at" in got[0] and got[1:] == ["", ""], str(got))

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
        # ---- an entry of their calendar: the call has only its id, the question says which one it is and when
        day = dt.date.today() + dt.timedelta(days=3)
        ev = lambda i, title, h: {"id": i, "title": title, "start": f"{day}T{h:02d}:00", "end": None, "allday": False, "task": False, "where": ""}
        f = app.run("app/core/engine/settings/notskynet_paths.py") and os.path.join(json.loads(subprocess.run([sys.executable, "-c", "import json, notskynet_paths as P; print(json.dumps(P.data('agenda.json')))"], capture_output=True, text=True, env=app.env).stdout))
        os.makedirs(os.path.dirname(f), exist_ok=True)
        json.dump({"read": {}, "events": [ev("e1", "Lunch with Robin", 13), ev("e2", "Lamp check", 10), ev("e3_20270109T1", "Choir", 19), ev("e4", "Kites", 9), ev("e5", "Kites", 11)]}, open(f, "w", encoding="utf-8"))

        def drop(i, tool="mcp__cal__delete_event", **more):
            r = subprocess.run([sys.executable, os.path.join(asking.ROOT, "app", "core", "engine", "guard", "guard_send.py")], cwd=app.home, capture_output=True, text=True, encoding="utf-8", timeout=60, env=app.env,
                               input=json.dumps({"tool_name": tool, "tool_input": {"eventId": i, **more}, "tool_use_id": "t", "cwd": app.home}))
            app.asked = app.do("look")
            return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if r.stdout.strip() else ""
        app.do("talk", text="Delete the lunch with Robin")
        drop("e1"); why = drop("e1")
        check("taken out of the calendar: the question names the entry, its day and its hour, and an order is not the yes where others may be told of it", app.asked["said"] == [f"Delete Lunch with Robin on {day:%A} at 13:00 from your calendar?"] and "needs their yes" in why, f"{app.asked} {why}")
        app.hear("Oh for god's sake yes.", score=0.6)
        check("...a yes lets that one go, and no other", drop("e1") == "" and drop("e2") != "" and app.asked["said"] == [f"Delete Lamp check on {day:%A} at 10:00 from your calendar?"], str(app.asked))
        app.do("press", yes=False)
        drop("e3")
        check("...all the days of one that comes back are said to be that", app.asked["said"] == ["Delete every Choir, the whole series, from your calendar?"], str(app.asked))
        app.do("press", yes=True)
        drop("zz")
        check("...one that is not known is said to be that, never just \"this\"", app.asked["said"] == ["Delete an entry of your calendar that I can't name?"], str(app.asked))
        app.do("press", yes=False)
        drop("e4", notificationLevel="NONE")
        app.do("press", yes=True)
        check("a yes to one the guests hear nothing of is none to one they are told of", drop("e4", notificationLevel="NONE") == "" and drop("e4") != "", str(app.asked))
        app.do("press", yes=False)
        drop("e1", tool="mcp__cal__update_event", addedAttendees=[{"email": "clara@example.org"}])
        asked = app.asked["said"]
        app.hear("Send it.", score=0.6)
        check("somebody invited to an entry that is known: a sending to them, never filed as a delete", len(asked) == 1 and "clara@example.org" in asked[0] and drop("e1", tool="mcp__cal__update_event", addedAttendees=[{"email": "clara@example.org"}]) == "", str(asked))
        out = app.run(ASKCTL, "job", "--act", "delete: calendar e2", "--act", "delete: calendar Lunch with Robin", "--act", "delete: D:/made-up/Menu")
        check("several of one order are one question, by id or by title, beside anything else of the job", app.asked["said"] == [f"Delete Lamp check on {day:%A} at 10:00 and Lunch with Robin on {day:%A} at 13:00 from your calendar and delete menu for good, all of it?"], f"{out} {app.asked}")
        app.hear("Yes, obviously, I just told you to.", score=0.6)
        check("...and all of them go on the one yes", [drop("e2"), drop("e1", notificationLevel="NONE"), app.guard('rm -rf "D:/made-up/Menu"')] == ["", "", ""] and drop("e5") != "", str(app.asked))
        app.do("press", yes=False)
        check("...a title that two have, or none, is not guessed", all("Not asked" in app.run(ASKCTL, "job", "--act", f"delete: calendar {x}") and app.asked["said"] == [] for x in ("Kites", "Regatta")), str(app.asked))

    with asking.App() as app:
        # ---- an entry, answered in their own words; two of one order; his own offer
        from concurrent.futures import ThreadPoolExecutor
        days = [dt.date.today() + dt.timedelta(days=n) for n in range(7)]
        ev = lambda i, title, n, h: {"id": i, "title": title, "start": f"{days[n]}T{h:02d}:00", "end": None, "allday": False, "task": False, "where": ""}
        def entries():
            f = json.loads(subprocess.run([sys.executable, "-c", "import json, notskynet_paths as P; print(json.dumps(P.data('agenda.json')))"], capture_output=True, text=True, env=app.env).stdout)
            os.makedirs(os.path.dirname(f), exist_ok=True)
            json.dump({"read": {}, "events": [ev("e1", "Lunch with Robin", 3, 13), ev("e2", "Choir practice", 4, 10), ev("e3", "Kites", 2, 9), ev("e4", "Kites", 5, 9), ev("e5", "Clara's ferry", 3, 17)]}, open(f, "w", encoding="utf-8"))
        entries()

        def step(i, **more):
            r = subprocess.run([sys.executable, os.path.join(asking.ROOT, "app", "core", "engine", "guard", "guard_send.py")], cwd=app.home, capture_output=True, text=True, encoding="utf-8", timeout=60, env=app.env,
                               input=json.dumps({"tool_name": "mcp__cal__delete_event", "tool_input": {"eventId": i, **more}, "tool_use_id": "t", "cwd": app.home}))
            return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if r.stdout.strip() else ""

        def drop(i, **more):
            out = step(i, **more)
            app.asked = app.do("look")
            return out

        def fresh():                                                  # (a yes from before holds for ten minutes, unless they take it back)
            app.do("press", yes=False); app.do("talk", text="Stop, don't delete it.")

        def answer(words, *ids, **v):
            """the question for these, their answer, and which of them then go"""
            fresh(); app.do("talk", text="Take them out of my calendar"); app.do("open")
            with ThreadPoolExecutor(3) as pool:
                list(pool.map(step, ids))
            app.do("look"); said = app.do("close")["said"]
            r = app.hear(words, **{"score": 0.6, **v})
            return said, r, [drop(i) == "" for i in ids]
        both = ("e1", "e2")
        for silent in ({}, {"notificationLevel": "NONE"}):
            fresh(); app.do("talk", text="Take them both out"); app.do("open")
            with ThreadPoolExecutor(2) as pool:
                list(pool.map(lambda i: step(i, **silent), both))
            app.do("look")
            again = step("e1", **silent)
            said = app.do("close")["said"]
            check("two entries of one turn are one question, tried side by side, and once more", len(said) == 1 and "Lunch with Robin" in said[0] and "Choir practice" in said[0] and "Choir practice" in again, f"{said} {again}")
            app.hear("Yep, like I said, both of them.", score=0.6)
            check("...and one yes lets both go", [drop(i, **silent) for i in both] == ["", ""], str(app.asked))
        for words, want in (("Leave the choir in, I'm off. Robin's one, yeah, bin it.", [True, False]), ("Leave the choir, bin Robin's.", [True, False]), ("Robin's yes, the choir stays.", [True, False]), ("Not Robin's, just the choir.", [False, True]),
                            ("Yeah, they're both cancelled.", [True, True]), ("Nah, keep the choir. The lunch, yeah, that can go.", [True, False]), ("Yes to the lunch but leave the choir.", [True, False]), ("The choir, yes, but not if Robin is coming.", [False, False]), ("Yes, only the lunch, no wait, only the choir.", [False, True]), ("Keep both.", [False, False]), ("Yeah, if Robin calls off the choir.", [False, False]),
                            ("Yeah, bin the lunch.", [True, False]), ("Yes, take the lunch off.", [True, False]), ("Yep, lose Robin's.", [True, False]), ("Yes, the choir, I'm keeping Robin's.", [False, True]),
                            ("Yes, bin the lunch, choir's fine.", [True, False]), ("Yeah Robin's, the choir's fine.", [True, False]), ("Choir's okay, bin Robin's.", [True, False]), ("Choir's still on, yeah, delete lunch.", [True, False]), ("Lunch is on. Yeah, bin the other.", [False, True]),
                            ("Choir's okay, yes delete.", [True, False])):
            said, r, got = answer(words, *both)
            check(f"asked about two, \"{words}\" is for just what it says", got == want, f"{got} {said} {r}")
        for words, want in (("Yeah, bin the lunch.", [True, False]), ("Yes, take the lunch off.", [True, False]), ("Okay, throw the lunch out.", [True, False]), ("Yeah, Robin's is cancelled.", [True, False]), ("Yes, both, Robin's fine with it.", [True, True]), ("Yes, delete both, I told Robin.", [True, True]), ("Yes, both, but not the choir.", [True, False]), ("Just the first one, leave the choir.", [True, False]), ("Only the first, leave the others.", [True, False])):
            fresh(); app.do("talk", text="Take them both out")
            app.run(ASKCTL, "job", "--act", "delete: calendar e1", "--act", "delete: calendar e2")
            app.hear(words, score=0.6)
            got = [drop(i) == "" for i in both]
            check(f"...also when the two were put as one job: {words}", got == want, str(got))
        for words in ("Robin's one, yeah, get shot of it.", "Hmm wait, actually leave the choir in. Robin's one yeah, chuck it.", "Yeah, Robin called that off anyway.", "Yes, I want that gone.", "I literally just said yes. Go on.", "I literally just said yes to the lunch.", "Yes. And stop asking me twice.",
                      "Ugh, rain again. Yes.", "Nice. And yes please to the lunch, and don't ask me again for these.", "That one can go.", "I'm not going anyway, so bin it.",
                      "Yes, it's been postponed, take it out.", "Yeah, plans changed, chuck it."):
            said, r, got = answer(words, "e1")
            check(f"a yes in their own words, and the mind's very step goes: {words}", r["took"] and got == [True], f"{got} {r}")
            check("...and no other entry", drop("e5") != "", str(app.asked))
        # whatever refuses nothing is the mind's to read, with the question, and nothing waits for a later yes: the app neither settles it nor says it did not catch it
        for words in ("Yes I did sleep alright by the way.", "Yeah, we finished eating.", "Okay, put it on the table.", "Yes, I'll be there for that.", "Yeah, I love that one."):
            fresh(); app.do("talk", text="Take it out"); drop("e1"); r = app.hear(words, score=0.6)
            check(f"a remark goes to the mind, and the question is over: {words}", r["took"] and not r["ask"] and r["said"] == [] and len(r["sent"]) == 1 and "own words" in r["sent"][0] and "said yes to" not in r["sent"][0], str(r))
        app.do("app", text="Nice, it stays then."); app.hear("Yes.", score=0.6); app.do("talk", text="Yes.")
        check("...so a yes to what he says next does not go back to it", drop("e1") != "", str(app.asked))
        for words in ("Tell Clara I love it.", "Put it on the big screen for me.", "Add milk to it.", "Delete the lamps."):
            said, r, got = answer(words, "e1")
            check(f"an order about something else is no answer, and the question waits on: {words}", not r["took"] and r["ask"] and got == [False], f"{got} {r}")
        for words in ("Yes, can you delete it please?", "Yes, delete it, do I have to say it twice?", "Yes, but ask Robin first."):
            said, r, got = answer(words, "e1")
            check(f"what the guard will not go by is not told to the mind as a no: {words}", got == [False] and not any("said no" in x or "nothing is deleted" in x for x in r["sent"]), str(r))
        for title, words, want in (("Lamp check", "Yes, the lamp check.", True), ("Lamp check", "Yeah, the lamp check can go.", True), ("First aid course", "Yeah, the first aid one can go.", True), ("After-school club", "Yes, the after-school club.", True), ("Lamp check", "Yes, but check it first.", False)):
            got = consent._left(words, [{"kind": "delete", "target": f"calendar:{day}/{title}"}])
            check(f"a name that holds a word of doubt is still a name: {words}", got == ({0} if want else set()), str(got))
        got = [consent._left(x, [{"kind": "delete", "target": f"calendar:{day}/Lunch with Robin"}], "Delete Lunch with Robin tomorrow at 13:00 from your calendar?") for x in ("Yes, the lunch tomorrow.", "Yes, delete it tomorrow.")]
        check("its day says which one it is, unless it says when", got == [{0}, set()], str(got))
        for words in ("Can you take the ferry with Clara off too.", "And the ferry, that's off as well, delete it."):
            said, r, got = answer(words, "e1")
            check(f"another entry is no answer to this one: {words}", not r["took"] and got == [False], f"{got} {r}")
        for words in ("Yeah, maybe.", "Yeah, if he calls it off.", "Yeah, later.", "Okay, keep Robin's.", "Yeah, I'm still going to that.", "Yeah, move it to the evening.", "Okay, I still need it.",
                      "No, leave it.", "Hm, not sure about that, yeah.", "Yeah, don't bother.", "Is that the one on the ferry?", "Yes... no, wait.", "Bin it. Actually no.", "Actually, leave it in.", "Nah keep the lunch.",
                      "I did say yes to him.", "I just said yes to the lunch, I'm going.", "Yes, lunch sounds good.", "Yeah, lunch works for me.", "Mm, I literally just said yes to Robin.", "Yeah, Robin's good.", "Robin's fine."):
            said, r, got = answer(words, "e1")
            check(f"no yes, whatever the mind then tries: {words}", got == [False], f"{got} {r}")
        said, r, got = answer("Robin's one, yeah, get shot of it.", "e1", score=0.3)
        check("...nor one in a voice that is not plainly theirs", got == [False], str(r))
        fresh(); app.do("talk", text="Take it out"); drop("e1"); app.hear("Robin's one, yeah, get shot of it.", score=0.6)
        app.do("talk", text="And what is the weather like?")
        check("their own words count in that turn only", drop("e1") != "", str(app.asked))
        fresh(); app.do("talk", text="Take them both out"); app.do("open")
        for i in both:
            step(i)
        app.do("look"); app.do("close"); app.hear("Yes, bin the lunch, choir's fine.", score=0.6)
        app.do("talk", text="And what is the weather like?")
        check("...also when two were asked about", drop("e1") != "", str(app.asked))
        fresh(); app.do("talk", text="Take them both out"); app.do("open")
        for i in both:
            step(i)
        app.do("look"); app.do("close"); app.hear("Yes, all but the choir.", score=0.6)
        app.do("talk", text="Thanks. What is the weather like?")
        check("...nor does one that leaves one out outlast their next words", [drop(i) == "" for i in both] == [False, False], str(app.asked))
        for words in ("Yes, delete it, Robin's okay with that.", "Yes, Robin's fine with it, delete it."):
            said, r, got = answer(words, "e1")
            check(f"a yes that says the act is one, whoever is fine with it: {words}", got == [True], f"{got} {r}")

    with asking.App() as app:                                          # (a record of its own: every line of theirs is checked at each step)
        entries()
        # ---- one entry, and something else was said since
        def aside(his, words, i="e1"):
            fresh(); app.do("talk", text="Take it out"); drop(i); app.do("passed"); app.do("app", text=his)
            r = app.hear(words, score=0.6)
            return r["took"] and drop(i) == ""
        got = [aside("It is ten past four.", x) for x in ("Yeah.", "Yes, please.", "Yes, I'm sure, don't ask me again.", "I said yes, just do it.")]
        check("one entry of the calendar: a yes behind a small detour is not asked for again", got == [True] * 4, str(got))
        # What it was to, only the mind can tell: it is given what he said last, and its step goes in that turn alone
        for his in ("Then it stays where it is.", "I can book you a taxi for nine.", "Moved to Saturday at one.", "If you want it gone, say so.", "It is at nine. Shall I delete it?", "I can move the choir if you like."):
            fresh(); app.do("talk", text="Take it out"); drop("e1"); app.do("passed"); app.do("app", text=his)
            r = app.hear("Yes, please.", score=0.6)
            check(f"...the mind decides which it is to: {his}", r["took"] and len(r["sent"]) == 1 and "own words" in r["sent"][0] and his in r["sent"][0] and "said yes to" not in r["sent"][0], str(r))
        app.do("talk", text="And what is the weather like?")
        check("...and with their next words it is over", drop("e1") != "", str(app.asked))
        got = [(x, y) for x, y in (("It is ten past four.", "Okay."), ("Sunny. Shall I show it?", "Yes."), ("Shall I show it? It is sunny.", "Yes."),
                                   ("It is ten past four.", "Yeah, Robin's fine.")) if aside(x, y)]
        check("...not where he asked something else meanwhile, nor a word that only closes what he told them", not got, str(got))
        app.do("press", yes=False); app.guard("rm -rf D:/made-up/Lamps"); app.hear("I did say yes to him.", score=0.6)
        check("a yes they gave to somebody is none to a file's end", app.guard("rm -rf D:/made-up/Lamps") != "", "")
        # (files are not taken so: what is deleted there is gone)
        app.do("press", yes=False); app.guard("rm -rf D:/made-up/Lamps"); app.hear("The lamps, yeah, get shot of it.", score=0.6)
        check("...and never for files", app.guard("rm -rf D:/made-up/Lamps") != "", "")

    with asking.App() as app:                                          # (a record of its own: every line of theirs is checked at each step)
        entries()
        def offer(his, words, i="e1", **more):
            more = more or {"notificationLevel": "NONE"}
            fresh(); app.do("talk", text="I can't make it on that day."); app.do("app", text=his); app.do("talk", text=words)
            return drop(i, **more) == ""
        got = [offer("That is the day of the ferry. Shall I take the lunch off?", x) for x in ("Yeah, take the lunch off.", "Yes please.", "Okay, do it.", "Yeah, go on then.", "Yeah, Robin called that off anyway.", "Yes, and don't ask me again.")]
        got += [offer(f"Shall I delete {days[3]:%A}'s lunch with Robin?", "Yes."), offer(f"Want me to remove the kites on {days[5]:%A}?", "Sure.", "e4")]
        check("he offers to take it out, by its name, and they say yes: it goes, and is not asked again", got == [True] * 8, str(got))
        check("...one yes is for one of them", drop("e3") != "", "")
        got = [(x, y) for x, y, i in (("Shall I take the lunch off?", "Yes.", "e5"), ("Shall I take it off?", "Yes.", "e1"), ("Shall I remove the kites?", "Yes.", "e3"), (f"Shall I take the lunch off on {days[2]:%A}?", "Yes.", "e1"), ("Shall I remove the reminder for the lunch?", "Yes.", "e1"),
                                      ("Shall I take Robin off the lunch?", "Yes.", "e5"), ("Shall I take the lunch off, or leave it in?", "Yes.", "e1"), ("Shall I move the lunch and remove the kites?", "Yes.", "e1"), ("Lunch with Robin is still in. Shall I close the page?", "Yes.", "e1"),
                                      ("Shall I take the lunch off?", "Yes, when he calls.", "e1"), ("Shall I take the lunch off?", "No.", "e1"), ("I took the lunch off.", "Yes.", "e1"),
                                      ("Shall I take the lunch off?", "Delete the kites.", "e1"), *(("Want me to take the lunch off your calendar?", x, "e1") for x in ("Yes, lunch sounds good.", "Yeah, maybe.", "No wait.", "Yes, if he calls it off.", "Actually, keep it.")),
                                      ("Did Robin take the lunch off?", "Yes.", "e1")) if offer(x, y, i)]
        check("...for that entry alone, and not where their words refuse it, doubt it or hang it on something", not got, str(got))
        got = [(x, y) for x, y in ((f"Shall I take Robin off the lunch on {days[3]:%A}?", "Yes."), ("Shall I remove Robin from the lunch?", "Yes."), ("Shall I take Robin off?", "Yes."), ("Shall I remove Robin for the lunch?", "Yes."), ("Do I take it you want the lunch off?", "Yes.")) if offer(x, y)]
        check("an offer to take a guest off is no yes to the end of the entry", not got and not offer("Shall I take the lunch off?", "Yes.", sendUpdates="all"), str(got))

    with asking.App() as app:                                          # (a record of its own: every line of theirs is checked at each step)
        entries()
        # ---- a plain order to take out one entry, by its name, is the yes as well
        def told(words, i="e1", his="", **more):
            time.sleep(1.1); fresh()                                 # (the record keeps whole seconds: two orders in one are one)
            if his:
                app.do("app", text=his)
            app.do("talk", text=words)
            return drop(i, **(more or {"notificationLevel": "NONE"})) == ""
        got = [told(x) for x in ("Delete the lunch.", "Can you take the lunch with Robin out of my calendar, please?", f"Delete the lunch on {days[3]:%A}.", "I'm not going, so take the lunch out.")] + [told(f"Remove the kites on {days[5]:%A}", "e4"), told("Delete it.", his="Lunch with Robin is at one.")]
        time.sleep(1.1); fresh(); app.do("talk", text="When is the lunch with Robin?"); app.do("app", text="At one."); app.do("talk", text="Delete it."); got.append(drop("e1", notificationLevel="NONE") == "")
        check("a plain order for one entry is the yes: it goes, and is not asked about", got == [True] * 7, str(got))
        check("...one order is for one of them, once", drop("e1", notificationLevel="NONE") != "" and drop("e2", notificationLevel="NONE") != "", str(app.asked))
        got = [(x, i) for x, i, his in (("Delete the lunch.", "e2", ""), ("Remove the kites.", "e3", ""), ("Delete the lunch if he calls.", "e1", ""), ("Delete the lunch, no wait.", "e1", ""), ("Delete the lunch later.", "e1", ""), ("How do I delete the lunch", "e1", ""),
                                        ("Should I delete the lunch?", "e1", ""), ("Robin said delete the lunch.", "e1", ""), ("Delete the photos of the lunch.", "e1", ""), ("Take Robin off the lunch.", "e1", ""), ("Don't delete the lunch.", "e1", ""), ("Move the lunch.", "e1", ""),
                                        ("Delete it.", "e1", "Sunny all day."), ("Delete it.", "e1", "Lunch with Robin is at one, and the ferry at five."), (f"Delete the lunch on {days[2]:%A}.", "e1", "")) if told(x, i, his)]
        check("...not for another one, nor where the words ask, doubt, put it off, hang it on something or are about something else", not got, str(got))
        check("...and not where the others on it would be told", not told("Delete the lunch.", sendUpdates="all"), "")
        f = json.loads(subprocess.run([sys.executable, "-c", "import json, notskynet_paths as P; print(json.dumps(P.data('agenda.json')))"], capture_output=True, text=True, env=app.env).stdout)
        held = open(f, encoding="utf-8").read(); a = json.loads(held); a["events"][0]["guests"] = 2
        json.dump(a, open(f, "w", encoding="utf-8"))
        check("...nor where somebody else is on it at all", not told("Delete the lunch."), "")
        open(f, "w", encoding="utf-8").write(held)
        # ---- one of two is tried again, later
        fresh(); app.do("talk", text="Take them both out"); app.do("open")
        for i in both:
            step(i)
        app.do("look"); app.do("close"); app.do("passed")
        time.sleep(5.5)                                                # (longer ago than what still joins a question: consent.py, JOINS)
        why = drop("e1"); said = app.do("close")["said"]
        check("one of two asked about is tried again: it is that question, and it is said once more", "Another question" not in why and len(said) == 1 and "Choir" in said[0], f"{why} {said}")

    with asking.App() as app:
        # ---- put twice and let go both times: the yes they then say by themselves brings the question back, it is never refused for an hour
        line, on = 'rm "D:/made-up/Ferry/Timetable.txt"', lambda: [app.do("tick"), app.do("passed"), app.do("passed")]
        for _ in range(2):
            app.guard(line); on(); app.do("look")
        app.do("talk", text="Yes, do it.")
        why = app.guard(line)
        check("let go twice, and then \"yes, do it\": it is not done on that, and it is asked", "needs their yes" in why and len(app.asked["said"]) == 1, f"{why} {app.asked}")
        app.hear("Yes.", score=0.6)
        check("...and the yes to it counts", app.guard(line) == "", str(app.asked))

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
        why = app.guard(f"rm -rf D:/made-up/Tiles && echo x > {product}/app/core/mind/lane.js")
        check("what is never allowed is refused before anything is asked", why and app.asked["ask"] is None, why)
