"""(Not their calendar: that is features/presence/agenda.py and state/marks/agenda.json.)
Assistant's own agenda: what HE has decided to do for them, as opposed to what he was told to do. An assistant who
works with someone has a plan of his own: things he is looking into, preparing, or waiting to bring up. This is that plan,
kept where they can see it.

    agenda.py add "WHAT" [--why "the goal or reason"] [--when "YYYY-MM-DD HH:MM"]     something he is doing or will do himself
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
MAX_OPEN = 12
OPEN = ("planned",)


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


def page(items, quiet=True):
    E = lambda s: html.escape(str(s))
    live = [e for e in items if e["status"] in OPEN]
    h = ["<h1>My plan for you</h1><p class='muted'>What I have decided to do, not what I was told to. Say no to anything here and it goes.</p>"]
    doing = [e for e in live if e["status"] == "planned"]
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
            doing = [e for e in live if e["status"] == "planned"]
            bits = []
            if doing:
                bits.append(f"I am on {len(doing)} thing{'s' if len(doing) != 1 else ''} for you: " + "; ".join(e["what"] for e in doing[:3]) + ("..." if len(doing) > 3 else "") + ".")
            print(" ".join(bits))
            for i, e in enumerate(live, 1):
                print(f"{i}. [{e['status']}] {e['what']}" + (f" ({nice_when(e['when'])})" if e.get("when") else "") + (f" - {e['why']}" if e.get("why") else "") + f" [id {e['id']}]")
        # (28 Dec 2026: the daily round looked at its list while they had an app docked, and the page came up as that answer's)
        if os.environ.get("NOTSKYNET_UNATTENDED") != "1":
            page(items, quiet=False)
        return 0
    if cmd == "add":
        o, what = opts_of(rest)
        if len(what) < 6:
            print("Say what it is, in a few words."); return 1
        if len(live) >= MAX_OPEN:
            print(f"There are {MAX_OPEN} things on the plan already. Finish or drop one first: a plan, not a backlog."); return 1
        if any(e["what"].lower() == what.lower() for e in live):
            print("That is on the plan already."); return 1
        e = {"id": "p" + time.strftime("%m%d%H%M%S") + str(len(items) % 10), "what": what[:240], "why": (o.get("why") or "")[:200], "status": "planned", "added": round(time.time())}
        if o.get("when"):
            t = parse_when(o["when"])
            if t is None:
                print("The time must be YYYY-MM-DD HH:MM."); return 1
            e["when"] = t
        items.append(e); save(items); page(items)
        print(f"On my plan: {what}.")
        return 0
    if not rest:
        print(__doc__); return 1
    e = pick(items, rest[0])
    if not e:
        print(f"There is nothing on the plan called {rest[0]}."); return 1
    note = " ".join(rest[1:]).strip()[:300]
    if cmd in ("cancel", "drop"):
        e.update(status="dropped", closed=round(time.time()), result=note)
        save(items); page(items)
        print(f"Off the plan: {e['what']}." + (" It will not be done." if cmd == "cancel" else ""))
        return 0
    if cmd == "done":
        e.update(status="done", closed=round(time.time()), result=note)
        save(items); page(items)
        print(f"Done: {e['what']}.")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
