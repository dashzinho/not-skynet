"""(Not their calendar: that is features/presence/agenda.py and state/marks/agenda.json.)
Assistant's own agenda: what HE has decided to do for them, as opposed to what he was told to do. An assistant who
works with someone has a plan of his own: things he is looking into, things he will do at a certain time unless told
not to, things he is waiting to bring up. This is that plan, kept where they can see it.

    agenda.py add "WHAT" [--why "the goal or reason"] [--when "YYYY-MM-DD HH:MM"]     something he is doing or will do himself
    agenda.py intend "WHAT" --at "YYYY-MM-DD HH:MM" [--why "..."] --prompt "what to do then, in full"
          "Unless you say no, at six I will ...": said to them now; done by himself at that time if nobody objected
          (it becomes a one-time entry in the schedule). For what can be put back and stays inside their own things:
          a block in the calendar, a reminder, a draft, a tidy-up of his own notes. Never for sending to others,
          spending, deleting or anything that needs a yes: at that hour nobody is there to give one, and it fails.
          Tell them now, in one sentence that ends "unless you say no". Give them real time to refuse (hours, never
          minutes) and make sure they have heard it (when he is muted or they are away: a note on their phone).
    agenda.py cancel ID ["why"]        they said no, or it no longer makes sense: it will not be done
    agenda.py done ID ["what came of it"]
    agenda.py drop ID
    agenda.py list                     a line to say, then the items, and a page (my-plan.html)
    agenda.py json                     (the app)

What only looks or prepares needs no permission: add it, do it, then `done` with what came of it, and tell them the
result in a sentence when it matters. (14 Dec 2026: this how-to was in his instructions, read on every step.)

Kept in the brain (agenda.json). Twelve open items at most, each tied to something they care about: a plan, not a backlog. Done and dropped ones go after a week."""
import datetime as dt, html, json, os, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("tracking", "agenda.json")
SCHEDULE = os.path.join(P.CONFIG, "schedule.json")
MAX_OPEN = 12
OPEN = ("planned", "intended")


def load():
    try:
        d = json.load(open(FILE, encoding="utf-8"))
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def save(items):
    now = time.time()
    items = [e for e in items if e["status"] in OPEN or now - e.get("closed", now) < 7 * 86400]
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    json.dump(items, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def schedule_read():
    try:
        d = json.loads(open(SCHEDULE, encoding="utf-8-sig").read())
        return d if isinstance(d, list) else None
    except FileNotFoundError:
        return []
    except (OSError, ValueError):                  # (a file another program holds open is not an empty schedule)
        return None                                # unreadable: never rewritten from here


def schedule_write(entries):
    os.makedirs(os.path.dirname(SCHEDULE), exist_ok=True)
    tmp = SCHEDULE + ".tmp"
    open(tmp, "w", encoding="utf-8").write(json.dumps(entries, ensure_ascii=False, indent=1))
    os.replace(tmp, SCHEDULE)


def sched_name(e):
    return f"My plan {e['id']}"


def opts_of(a):
    o, rest, i = {}, [], 0
    while i < len(a):
        if a[i] in ("--why", "--when", "--at", "--prompt") and i + 1 < len(a):
            o[a[i][2:]] = a[i + 1]; i += 2
        else:
            rest.append(a[i]); i += 1
    return o, " ".join(rest).strip()


def parse_when(s):
    try:
        return time.mktime(time.strptime(str(s).strip(), "%Y-%m-%d %H:%M"))
    except (ValueError, TypeError):
        return None


def nice_when(t):
    d = dt.datetime.fromtimestamp(t)
    days = (d.date() - dt.date.today()).days
    day = "today" if days == 0 else "tomorrow" if days == 1 else d.strftime("%A") if 1 < days < 7 else f"{d.day} {d:%b}"
    return f"{day} at {d:%H:%M}"


def pick(items, ref):
    ref, live = str(ref).strip(), [e for e in items if e["status"] in OPEN]
    if ref.isdigit() and 1 <= int(ref) <= len(live):
        return live[int(ref) - 1]
    hit = next((e for e in items if e["id"] == ref), None)
    if hit:
        return hit
    hits = [e for e in live if ref.lower() in e["what"].lower()]
    return hits[0] if len(hits) == 1 else None


def unschedule(e):
    """False when the schedule could not be read: the entry may still be in it."""
    entries = schedule_read()
    if entries is None:
        return False
    keep = [x for x in entries if not (isinstance(x, dict) and x.get("name") == sched_name(e))]
    if len(keep) != len(entries):
        schedule_write(keep)
    return True


def page(items, quiet=True):
    E = lambda s: html.escape(str(s))
    live = [e for e in items if e["status"] in OPEN]
    h = ["<h1>My plan for you</h1><p class='muted'>What I have decided to do, not what I was told to. Say no to anything here and it goes.</p>"]
    will = [e for e in live if e["status"] == "intended"]
    doing = [e for e in live if e["status"] == "planned"]
    if will:
        h.append("<h2>Unless you say no</h2><table>" + "".join(
            f"<tr><td class='num'>{E(nice_when(e['at']))}</td><td>{E(e['what'])}" + (f"<br><span class='muted'>{E(e['why'])}</span>" if e.get("why") else "") + "</td></tr>" for e in sorted(will, key=lambda x: x["at"])) + "</table>")
    if doing:
        h.append("<h2>On my list</h2><table>" + "".join(
            f"<tr><td class='num'>{E(nice_when(e['when'])) if e.get('when') else ''}</td><td>{E(e['what'])}" + (f"<br><span class='muted'>{E(e['why'])}</span>" if e.get("why") else "") + "</td></tr>" for e in doing) + "</table>")
    if not live:
        h.append('<div class="callout">Nothing planned right now.</div>')
    done = [e for e in items if e["status"] == "done"][-6:]
    if done:
        h.append("<h2>Done lately</h2><ul>" + "".join(f"<li>{E(e['what'])}" + (f" <span class='muted'>{E(e['result'])}</span>" if e.get("result") else "") + "</li>" for e in done[::-1]) + "</ul>")
    P.page("my-plan.html", "".join(h), quiet=quiet)


def main(a):
    if not a:
        print(__doc__); return 0
    cmd, rest = a[0], a[1:]
    items = load()
    live = [e for e in items if e["status"] in OPEN]
    if cmd == "json":
        print(json.dumps(live, ensure_ascii=False)); return 0
    if cmd == "list":
        if not live:
            print("I have nothing of my own planned for you right now.")
        else:
            will = sorted((e for e in live if e["status"] == "intended"), key=lambda x: x["at"])
            doing = [e for e in live if e["status"] == "planned"]
            bits = []
            if doing:
                bits.append(f"I am on {len(doing)} thing{'s' if len(doing) != 1 else ''} for you: " + "; ".join(e["what"] for e in doing[:3]) + ("..." if len(doing) > 3 else "") + ".")
            if will:
                bits.append("Unless you say no: " + "; ".join(f"{nice_when(e['at'])}, {e['what']}" for e in will[:3]) + ".")
            print(" ".join(bits))
            for i, e in enumerate(live, 1):
                print(f"{i}. [{e['status']}] {e['what']}" + (f" ({nice_when(e['at'])})" if e.get("at") else f" ({nice_when(e['when'])})" if e.get("when") else "") + (f" - {e['why']}" if e.get("why") else "") + f" [id {e['id']}]")
        # (28 Dec 2026: the daily round looked at its list while they had an app docked, and the page came up as that answer's)
        if os.environ.get("NOTSKYNET_UNATTENDED") != "1":
            page(items, quiet=False)
        return 0
    if cmd in ("add", "intend"):
        o, what = opts_of(rest)
        if len(what) < 6:
            print("Say what it is, in a few words."); return 1
        if len(live) >= MAX_OPEN:
            print(f"There are {MAX_OPEN} things on the plan already. Finish or drop one first: a plan, not a backlog."); return 1
        if any(e["what"].lower() == what.lower() for e in live):
            print("That is on the plan already."); return 1
        e = {"id": "p" + time.strftime("%m%d%H%M%S") + str(len(items) % 10), "what": what[:240], "why": (o.get("why") or "")[:200], "status": "planned", "added": round(time.time())}
        if cmd == "add":
            if o.get("when"):
                t = parse_when(o["when"])
                if t is None:
                    print("The time must be YYYY-MM-DD HH:MM."); return 1
                e["when"] = t
            items.append(e); save(items); page(items)
            print(f"On my plan: {what}.")
            return 0
        t = parse_when(o.get("at"))
        if t is None or not o.get("prompt"):
            print("An intention needs --at \"YYYY-MM-DD HH:MM\" and --prompt \"what to do then\"."); return 1
        if t < time.time() + 10 * 60:
            print("That is too soon to be refused: give them at least ten minutes, or just ask them now."); return 1
        if t > time.time() + 14 * 86400:
            print("More than two weeks ahead is a plan, not an intention: use add."); return 1
        entries = schedule_read()
        if entries is None:
            print("The schedule file cannot be read, so nothing was planned."); return 1
        e.update(status="intended", at=t, prompt=o["prompt"][:1500])
        d = dt.datetime.fromtimestamp(t)
        entries.append({"name": sched_name(e), "at": d.strftime("%H:%M"), "on": d.strftime("%Y-%m-%d"),
                        "prompt": f"You told them you would do this unless they said no. First: PY {os.path.abspath(__file__).replace(os.sep, '/')} json. "
                                  f"If id {e['id']} is not in it any more, they said no or it is done: do nothing at all. If it is there, nobody said no: {e['what']}. Do it now: {e['prompt']} "
                                  f"If it needs a yes, do not do it: say so with TELL:. When it is done: PY {os.path.abspath(__file__).replace(os.sep, '/')} done {e['id']} \"what came of it\", "
                                  "then TELL: one short sentence that it is done and how to undo it."})
        schedule_write(entries)
        items.append(e); save(items); page(items)
        print(f"Planned for {nice_when(t)} unless they say no: {what}. Tell them now, in one sentence, ending \"unless you say no\".")
        return 0
    if not rest:
        print(__doc__); return 1
    e = pick(items, rest[0])
    if not e:
        print(f"There is nothing on the plan called {rest[0]}."); return 1
    note = " ".join(rest[1:]).strip()[:300]
    if cmd in ("cancel", "drop"):
        if not unschedule(e) and e["status"] == "intended":
            # still off the plan below, and the scheduled prompt checks the plan before it acts: it will not be done
            print("(The schedule file could not be read just now; the plan itself says no, and that is what counts.)")
        e.update(status="dropped", closed=round(time.time()), result=note)
        save(items); page(items)
        print(f"Off the plan: {e['what']}." + (" It will not be done." if cmd == "cancel" else ""))
        return 0
    if cmd == "done":
        unschedule(e)
        e.update(status="done", closed=round(time.time()), result=note)
        save(items); page(items)
        print(f"Done: {e['what']}.")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
