"""One list of what he does by himself and what he asks first (engine/guard/trust.py; Settings, What it may do): three rows, kept
by the guard for every connector. It makes him ask more, never less, and only their own words or hand change it."""
import datetime as dt, json, os, subprocess, sys, time

import asking

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    with asking.App() as app:
        place = lambda *a: json.loads(subprocess.run([sys.executable, "-c", f"import json, notskynet_paths as P; print(json.dumps(P.data(*{a!r})))"], capture_output=True, text=True, env=app.env).stdout)
        pending, agenda, trust = place("ask-pending.json"), place("agenda.json"), place("tracking", "trust.json")
        day = (dt.date.today() + dt.timedelta(days=2)).isoformat()
        for f in (agenda, trust):
            os.makedirs(os.path.dirname(f), exist_ok=True)
        json.dump({"at": time.time(), "events": [{"id": "e1", "title": "Choir", "start": f"{day}T19:00"}, {"id": "e2", "title": "Lunch with Robin", "start": f"{day}T13:00", "guests": 2}]}, open(agenda, "w", encoding="utf-8"))

        def tool(name, inp, **env):
            """'' when it goes, else why not"""
            r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard_send.py")], capture_output=True, text=True, encoding="utf-8", timeout=60,
                               env={**app.env, **env}, input=json.dumps({"tool_name": name, "tool_input": inp, "tool_use_id": "t"}))
            app.asked = app.do("look")
            return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if r.stdout.strip() else ("" if not r.returncode else f"exit {r.returncode}: {r.stderr[-400:]}")

        def asks(name, inp):
            """what they are asked about it, '' when it goes unasked (the question is taken away again, neither yes nor no)"""
            got = "" if not tool(name, inp) else ((app.asked or {}).get("ask") or {}).get("text") or "nothing"
            if os.path.exists(pending):
                os.remove(pending)
            app.do("look")
            return got

        def rows(**r):
            json.dump({"rows": r}, open(trust, "w", encoding="utf-8"))

        def say(words):
            time.sleep(1.1)                                            # (the record keeps whole seconds)
            app.do("talk", text=words)
            time.sleep(.6)
        put, move = {"summary": "Kites", "startTime": f"{day}T10:00"}, {"eventId": "e1", "startTime": f"{day}T20:00", "notificationLevel": "NONE"}
        mail = {"to": "robin@example.com", "subject": "Lamps", "body": "They came."}
        own = {"an entry put in": ("mcp__cal__create_event", put), "an entry moved": ("mcp__cal__update_event", move), "a draft": ("mcp__mail__create_draft", mail),
               "a label": ("mcp__mail__label_thread", {"threadId": "1", "labelIds": ["a"]}), "the bin": ("mcp__mail__trash_message", {"id": "1"}), "by OpenCode's name": ("mcp__opencode__calendar_create_event", put)}

        got = {k: asks(*v) for k, v in own.items()}
        check("as it comes, what is theirs and can be put back is done and not asked about", not any(got.values()), str(got))
        check("...with an empty or an older file too", (json.dump({"kinds": {"mail: x": {"level": "ask"}}}, open(trust, "w")), asks(*own["a label"]))[1] == "", "")

        rows(calendar="ask", mail="ask")
        got = {k: asks(*v) for k, v in own.items()}
        check("on \"asks first\" each waits for their yes, in a question that says what it is", "Put Kites in your calendar?" == got["an entry put in"] == got["by OpenCode's name"] and got["an entry moved"].startswith("Change Choir ")
              and got["a draft"] == "Write drafts in your mail?" and got["a label"] == "Sort your mail with labels?" and got["the bin"] == "Move some of your mail to the bin?", str(got))
        check("...looking asks nothing", not tool("mcp__mail__search_threads", {"q": "x"}) and not tool("mcp__cal__list_events", {}), "")
        tool(*own["a label"]); app.hear("Yes.", score=0.6)
        check("...one yes does for the whole round of labels, and for nothing else of the mail", not tool(*own["a label"]) and not tool("mcp__mail__label_thread", {"threadId": "2", "labelIds": ["a"]}) and tool(*own["the bin"]) != "", "")
        why = tool(*own["an entry put in"], NOTSKYNET_UNATTENDED="1")
        check("...a run nobody attends leaves it and says so", "nobody attends" in why and "say in your result" in why, why)

        say("Put the kites in, and bin that mail.")
        got = {k: asks(*v) for k, v in own.items()}
        check("what they have just told him to is their order: not asked about", not any(got.values()), str(got))
        tool("mcp__cal__list_events", {})
        check("...also when he looked at the calendar for it", not asks(*own["an entry moved"]) and asks(*own["a draft"]) != "", "")
        tool("mcp__mail__get_thread", {"id": "1"})
        check("...but not once a mail was read, which may be what wants it", asks(*own["an entry moved"]) != "", "")

        rows(calendar="ask", mail="strange")
        say("What is the weather like?")
        cmd = lambda *a: app.run("app/core/engine/guard/trust.py", *a)
        now = lambda: json.load(open(trust, encoding="utf-8"))["rows"]
        out = app.run("app/core/engine/guard/trust.py", "set", "calendar", "act", NOTSKYNET_UNATTENDED="1")
        check("a run nobody attends changes nothing on the list", "Not changed" in out and now()["calendar"] == "ask", out)
        tool("mcp__mail__get_thread", {"id": "1"})
        check("...nor does a turn that read a mail since they spoke, in either direction", "Not changed" in cmd("set", "calendar", "act") and "Not changed" in cmd("set", "play", "ask") and now() == {"calendar": "ask", "mail": "strange"}, str(now()))
        say("Stop asking me about the calendar.")
        out = cmd("set", "calendar", "act")
        check("their own words do, at once, and it is said by its name", out.strip() == "From now on I change your calendar without asking, and tell you." and now() == {"mail": "ask"}, f"{out} {now()}")
        check("...and back", "I ask before I put something on" in cmd("set", "play", "ask") and now() == {"mail": "ask", "play": "ask"}, str(now()))
        json.dump({"later": 1, "rows": {"mail": "ask"}}, open(trust, "w"))
        check("...and what else the file holds stays", "I ask before I put" in cmd("set", "play", "ask") and json.load(open(trust)) == {"later": 1, "rows": {"mail": "ask", "play": "ask"}}, open(trust).read())
        open(trust, "w").write("{broken")
        check("...but a file that cannot be read is not begun anew, which would forget what was asked", "Not changed" in cmd("set", "play", "act") and open(trust).read() == "{broken", open(trust).read())
        json.dump({"rows": {"mail": "ask", "play": "ask"}}, open(trust, "w"))
        check("what always asks is no row of it", "always asked" in cmd("set", "messages", "act") and now() == {"mail": "ask", "play": "ask"}, "")
        check("\"what do you do without asking?\" is one sentence, and the rows", cmd("list").startswith("I ask first before I sort your mail or write drafts, or put something on, and before I write to somebody"), cmd("list"))
        open(trust, "w").write("{broken")
        tool("mcp__mail__get_thread", {"id": "1"})
        check("a file that cannot be read asks", asks(*own["the bin"]) != "" and "calendar: ask" in cmd("list"), "")
        for c in (f'echo x > "{trust}"', f"rm {trust}".replace("\\", "/"), f"mv {trust} D:/made-up/x".replace("\\", "/")):
            check(f"he cannot write, move or delete the list himself: {c.split()[0]}", app.guard(c) != "" and not (app.asked or {}).get("ask"), "")

        # ---------- a change made while they talk reaches him with their next request, once ----------
        js = """const P = require('./app/core/engine/settings/paths'), fs = require('fs'), hs = [], f = P.data('tracking', 'trust.json');
          const J = { P, settings: {}, on: (e, h) => e === 'request:compose' && hs.push(h), abilities: { list: () => [], promptBlock: () => '' } };
          const put = (rows) => fs.writeFileSync(f, JSON.stringify({ rows })), ask = () => { const r = { text: 'x', prefix: [] }; hs.forEach((h) => h(r)); return r.prefix.join(''); };
          put({}); require('./app/core/mind/prompt.js')(J); const out = [ask()]; put({ play: 'ask' }); out.push(ask(), ask()); put({}); out.push(ask(), ask()); fs.writeFileSync(f, '{broken'); out.push(ask()); console.log(JSON.stringify(out));"""
        r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=app.env)
        o = json.loads(r.stdout or "[]")
        check("a change of the list reaches a conversation that is running, once each way", len(o) == 6 and [bool(x) for x in o] == [False, True, False, True, False, True] and "calendar" in o[5] and "before you put something on" in o[1] and "Nothing stands on it" in o[3], f"{o} {r.stderr[-300:]}")

        # ---------- what reaches others is asked whatever the list says ----------
        rows()
        say("Thanks.")
        tool("mcp__mail__get_thread", {"id": "1"})
        lunch = {"eventId": "e2", "startTime": f"{day}T14:00"}
        got = [asks("mcp__cal__update_event", lunch), asks("mcp__cal__update_event", {**lunch, "notificationLevel": "NONE"})]
        check("an entry with other people on it is asked about, and the question says whether they are told", "Lunch with Robin" in got[0] and "are told" in got[0] and "are not told" in got[1], str(got))
        far = {"eventId": "zz", "summary": "Ferry", "startTime": f"{day}T14:00"}
        one, two = tool("mcp__cal__update_event", far), asks("mcp__cal__update_event", far)
        check("one nobody knows the guests of goes back once to be changed with nobody told, and is asked about else", "NONE" in one and "nothing was asked" in one and two == "Change Ferry, and tell whoever is on it?" and not tool("mcp__cal__update_event", {**far, "notificationLevel": "NONE"}), f"{one} {two}")
        got = [asks("mcp__cal__create_event", {**put, **x}) for x in ({"eventType": "OUT_OF_OFFICE"}, {"visibility": "public"}, {"attendeeEmails": ["sam@example.com"]})] + [asks(f"mcp__cal__{w}_event", {"eventId": "e1"}) for w in ("remove", "cancel", "delete")]
        check("...as are an out-of-office, a public entry, an invitation and an entry taken out, by any word for it", all(got) and "nothing" not in got, str(got))
        check("a rule that bins mail by itself is asked about where a mail may have wanted it, and not where they told him to", asks("mcp__mail__create_filter", {"criteria": {"from": "x@example.com"}, "action": {"addLabelIds": ["TRASH"]}}).startswith("Make a rule")
              and not (say("Make a rule that bins the choir mails"), asks("mcp__mail__create_filter", {"criteria": {"from": "x@example.com"}, "action": {"addLabelIds": ["TRASH"]}}))[1], "")
        one = tool("mcp__mail__send_message", {"draftId": "d1"}); two = asks("mcp__mail__send_message", {"draftId": "d1"})
        check("a draft sent by its number goes back to be written out, so that they hear who gets what", "written out" in one and two not in ("", "nothing"), f"{one} {two}")
        check("...written out it is asked with its receiver", "robin@example.com" in asks("mcp__mail__send_message", mail), "")
