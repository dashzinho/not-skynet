"""What Assistant is keeping an eye on for them, without being asked each time: "what are you keeping an eye on?",
"what do you check for me?". One list from everything that runs by itself:

    the checks abilities ask for (their "nudges": an FPL deadline, a budget inbox, a match starting)
    the schedule (config/schedule.json: an inbox looked at through the day, a nightly review, a message at ten)
    watches ("tell me when ...") still waiting, reminders and deadlines ahead

    lookouts.py            two sentences to say, then the list, and a page (lookouts.html)
    lookouts.py help       this text

A check of his own, for something that comes round again and has a date or a state (14 Dec 2026: this how-to was a
paragraph of his instructions, read on every step and used a few times a fortnight). It is a small tool in one of
his abilities that prints ONE line only when there is something worth telling, and nothing otherwise, registered in
that ability.json under
    "nudges": [{"name": "what it is", "run": ["tool.py", "--nudge"], "every": 30, "hours": [8, 22], "repeatHours": 8}]
Make the line say what needs them, not only that a date is near ("deadline Saturday at twelve, and you have made no
transfers yet"), and print nothing when all is in order. What a check prints reaches them aloud when they are at the
PC, and as a note on their phone when they are away or he is muted. Looking and telling needs no yes.
Before you call it done, run it on the very case that made them ask: it has to catch that one. What you built in that
they did not ask for (another kind of thing, a limit you chose) is said aloud with the result."""
import datetime as dt, html, json, os, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)


def read(path, default):
    try:
        return json.load(open(path, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def ability_checks():
    mine = read(P.data("settings.json"), {})
    out, runs, often = [], mine.get("runs") or {}, mine.get("runsEvery") or {}
    if mine.get("runsOff") is True:           # (everything off: Settings, Routines)
        return out
    for a in P.abilities():
        for g in a["manifest"].get("nudges") or [] if a["on"] else ():
            key = f"check:{a['name']}:{' '.join(map(str, g.get('run') or []))}"
            if runs.get(key):      # (off or erased in Settings, Routines)
                continue
            hrs = g.get("hours") or [8, 22]
            out.append((str(g.get("name") or a["name"]), f"every {often.get(key) or g.get('every', 60)} minutes between {hrs[0]} and {hrs[1]}"))
    return out


def main():
    if sys.argv[1:2] and sys.argv[1] in ("help", "--help", "-h"):
        print(__doc__)
        return 0
    checks = ability_checks()
    resting = read(P.data("settings.json"), {}).get("runsOff") is True
    sched = [e for e in read(os.path.join(P.CONFIG, "schedule.json"), []) if isinstance(e, dict) and e.get("name") and e.get("off") is not True and (e.get("on") or not resting)]
    watches = [w for w in read(P.data("watches.json"), []) if isinstance(w, dict)]
    now = time.time()
    rem = [r for r in read(P.data("reminders.json"), []) if isinstance(r, dict) and r.get("due", 0) > now]
    dead = [d for d in read(P.data("deadlines.json"), []) if isinstance(d, dict) and d.get("due", 0) > now and not d.get("off")]      # (off: they took its warning away)
    paper = []
    try:                                      # what has to be paid, renewed or replaced (mind/admin.py)
        sys.path.insert(0, P.MIND)
        import admin
        paper = admin.live(admin.load())
    except Exception:
        pass
    n = len(checks) + len(sched) + len(watches)
    names = [c[0] for c in checks] + [e["name"] for e in sched] + [w.get("name", "") for w in watches]
    if resting:
        print("Everything that runs by itself is switched off, in Settings under Routines.")
    if not n and not rem and not dead and not paper:
        print("Nothing yet. Tell me what to keep an eye on and I will.")
    else:
        if n:
            print(f"I keep an eye on {n} thing{'s' if n != 1 else ''} for you: " + ", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "") + ".")
        if rem or dead or paper:
            k = len(rem) + len(dead)
            print(("And " if n else "Nothing I check by myself, but there's ") + " and ".join(x for x in (f"{k} reminder{'s' if k != 1 else ''} or deadline{'s' if k != 1 else ''} ahead" if k else "", f"the days of {len(paper)} bill{'s' if len(paper) != 1 else ''} and renewal{'s' if len(paper) != 1 else ''}" if paper else "") if x) + ".")
    E = lambda s: html.escape(str(s))
    rows = [("Checked by itself", c[0], c[1]) for c in checks]
    for e in sched:
        at = ", ".join(e["at"]) if isinstance(e.get("at"), list) else str(e.get("at", ""))
        rows.append(("On a schedule", e["name"], f"{e.get('on') or e.get('days') or 'daily'} at {at}"))
    for w in watches:
        rows.append(("Watching for", w.get("name", ""), f"until {dt.datetime.fromtimestamp(w.get('until', now)):%a %H:%M}"))
    for r in rem:
        rows.append(("Reminder", r.get("text", ""), f"{dt.datetime.fromtimestamp(r['due']):%a %H:%M}"))
    for d in dead:
        rows.append(("Deadline", d.get("text", ""), f"{dt.datetime.fromtimestamp(d['due']):%a %d %b %H:%M}"))
    for x in paper:
        rows.append(("Paperwork", x.get("what", ""), f"{x.get('due', '')}" + (", paid by itself" if x.get("auto") else "")))
    page = "<h1>What I keep an eye on</h1><p class='muted'>Without being asked each time. What needs you reaches you aloud, or on your phone when you are away or I am muted.</p>"
    page += ("<table><tr><th>How</th><th>What</th><th>When</th></tr>" + "".join(f"<tr><td>{E(a)}</td><td>{E(b)}</td><td>{E(c)}</td></tr>" for a, b, c in rows) + "</table>") if rows else '<div class="callout">Nothing yet.</div>'
    P.page("lookouts.html", page)
    return 0


if __name__ == "__main__":
    sys.exit(main())
