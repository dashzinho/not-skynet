"""What they are working towards, so that Assistant works towards it too: a few goals, each with why it matters, how
progress is told, what comes next, and what Assistant does for it on his own. He judges his suggestions by them, brings
the next step up at the right moment, and looks at them once a week.

    goals.py add "TITLE" [--why "..."] [--area money|health|work|learning|home|people|fun] [--measure "what is counted"]
                         [--target "..."] [--by YYYY-MM-DD] [--check "a command that prints where it stands"]
                         [--mine "what Assistant does for it on his own"] [--next "their next step"]
    goals.py list                  a line to say, then each goal, and a page (goals.html)
    goals.py log ID "what happened" [--value N]     progress, a setback, a decision
    goals.py next ID "the next step"                what they do next (one thing)
    goals.py set ID FIELD "VALUE"                   why, area, measure, target, by, check, mine, title
    goals.py done|pause|resume|drop ID
    goals.py review                for the weekly look: where each stands, what its check prints, what has gone quiet
    goals.py json                  (the app)

ID: its number in the list or its id. Kept in the brain (goals.json): theirs, never in the product. At most seven
open at once: more than that is a wish list, not a direction."""
import datetime as dt, html, json, os, subprocess, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("tracking", "goals.json")
AREAS = ("money", "health", "work", "learning", "home", "people", "fun")
FIELDS = ("title", "why", "area", "measure", "target", "by", "check", "mine", "next")
MAX_OPEN = 7


def load():
    try:
        d = json.load(open(FILE, encoding="utf-8"))
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def save(items):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    json.dump(items, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def open_goals(items):
    return [g for g in items if g.get("status", "open") == "open"]


def pick(items, ref):
    ref, live = str(ref).strip(), open_goals(items)
    if ref.isdigit() and 1 <= int(ref) <= len(live):
        return live[int(ref) - 1]
    hit = next((g for g in items if g["id"] == ref), None)
    if hit:
        return hit
    hits = [g for g in live if ref.lower() in g["title"].lower()]
    return hits[0] if len(hits) == 1 else None


def opts_of(a):
    o, rest, i = {}, [], 0
    while i < len(a):
        if a[i].startswith("--") and a[i][2:] in FIELDS + ("value",) and i + 1 < len(a):
            o[a[i][2:]] = a[i + 1]; i += 2
        else:
            rest.append(a[i]); i += 1
    return o, rest


def days_since(t):
    return max(0, int((time.time() - t) // 86400))


def last_entry(g):
    log = g.get("log") or []
    return log[-1] if log else None


def when(t):
    d = days_since(t)
    return "today" if d == 0 else "yesterday" if d == 1 else f"{d} days ago" if d < 14 else f"{d // 7} weeks ago"


def days_left(g):
    try:
        return (dt.date.fromisoformat(g["by"]) - dt.date.today()).days
    except (KeyError, ValueError, TypeError):
        return None


def run_check(cmd):
    """What a goal's own check prints (a read-only command: a tool of his that prints a figure or a state)."""
    argv = P.own_tool_argv(cmd)
    if not argv:
        return "(not run: a check must be one of your own Python tools, as PY path/tool.py args)"
    try:
        r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=45, creationflags=0x08000000)
        out = [l.strip() for l in (r.stdout or "").splitlines() if l.strip() and not l.startswith("Display page written")]
        return out[0][:240] if out else ""
    except Exception:
        return ""


def line_for(g, i=None):
    bits = [f"{i}. " if i else "", g["title"]]
    if g.get("target"):
        bits.append(f" (target: {g['target']}" + (f", by {g['by']}" if g.get("by") else "") + ")")
    elif g.get("by"):
        bits.append(f" (by {g['by']})")
    e = last_entry(g)
    bits.append(f": last, {when(e['t'])}: {e['text']}" if e else ": nothing noted yet")
    if g.get("next"):
        bits.append(f". Next: {g['next']}")
    return "".join(bits) + f" [id {g['id']}]"


def page(items, quiet=True):
    E = lambda s: html.escape(str(s))
    live = open_goals(items)
    h = ["<h1>What you are working towards</h1><p class='muted'>I judge what I suggest by these, bring the next step up when it fits, and look at them with you once a week.</p>"]
    if not live:
        h.append('<div class="callout">Nothing yet. Tell me the two or three things you most want to move, and we will set them up.</div>')
    for g in live:
        left, e = days_left(g), last_entry(g)
        tags = (f"<span class='tag'>{E(g['area'])}</span> " if g.get("area") else "") + (f"<span class='tag'>{left} days left</span>" if left is not None and left >= 0 else
                                                                                         "<span class='tag'>past its date</span>" if left is not None else "")
        h.append(f"<h2>{E(g['title'])}</h2><p>{tags}</p>")
        rows = []
        for k, label in (("why", "Why"), ("target", "Target"), ("measure", "Told by"), ("next", "Your next step"), ("mine", "What I do for it")):
            if g.get(k):
                rows.append(f"<tr><td class='muted'>{label}</td><td>{E(g[k])}</td></tr>")
        if e:
            rows.append(f"<tr><td class='muted'>Latest</td><td>{E(e['text'])} <span class='muted'>({when(e['t'])})</span></td></tr>")
        h.append("<table>" + "".join(rows) + "</table>")
        vals = [(x["t"], x["value"]) for x in (g.get("log") or []) if isinstance(x.get("value"), (int, float))][-12:]
        if len(vals) >= 3:
            labels = ",".join(dt.datetime.fromtimestamp(t).strftime("%d %b") for t, _ in vals)
            h.append(f'<div class="chart" data-type="line" data-height="220" data-title="{E(g.get("measure") or "Progress")}" data-labels="{labels}" data-values="{",".join(str(v) for _, v in vals)}"></div>')
    done = [g for g in items if g.get("status") == "done"][-5:]
    if done:
        h.append("<h2>Done</h2><ul>" + "".join(f"<li>{E(g['title'])}</li>" for g in done) + "</ul>")
    P.page("goals.html", "".join(h), quiet=quiet)


def main(a):
    if not a:
        print(__doc__); return 0
    cmd, rest = a[0], a[1:]
    items = load()
    if cmd == "json":
        print(json.dumps(open_goals(items), ensure_ascii=False)); return 0
    if cmd == "list":
        live = open_goals(items)
        if not live:
            print("You have not told me what you are working towards yet. Tell me the two or three things you most want to move, and I will work on them with you.")
        else:
            quiet = [g for g in live if (last_entry(g) and days_since(last_entry(g)["t"]) >= 14) or (not last_entry(g) and days_since(g["added"]) >= 7)]
            print((f"One thing: {live[0]['title'][:1].lower() + live[0]['title'][1:]}." if len(live) == 1 else f"You are working towards {len(live)} thing{'s' if len(live) != 1 else ''}: " + ", ".join(g["title"] for g in live) + ".")
                  + (f" {quiet[0]['title']} has gone quiet." if quiet else ""))
            for i, g in enumerate(live, 1):
                print(line_for(g, i))
        page(items, quiet=False)
        return 0
    if cmd == "add":
        o, r = opts_of(rest)
        title = " ".join(r).strip()
        if len(title) < 4:
            print("A goal needs a few words: what do they want to move?"); return 1
        if len(open_goals(items)) >= MAX_OPEN:
            print(f"There are {MAX_OPEN} open already, which is the most: more is a wish list. Finish, pause or drop one first."); return 1
        if any(g["title"].lower() == title.lower() for g in open_goals(items)):
            print("That one is already there."); return 1
        if o.get("area") and o["area"] not in AREAS:
            print(f"Areas: {', '.join(AREAS)}."); return 1
        g = {"id": "g" + time.strftime("%m%d%H%M%S") + str(len(items) % 10), "title": title, "status": "open", "added": round(time.time()), "log": []}
        g.update({k: v for k, v in o.items() if k in FIELDS})
        if g.get("check") and not P.own_tool_argv(g["check"]):
            print("The check must be one of your own Python tools that only reads (PY path/tool.py args): nothing else is run unseen. Add the goal without it, or with such a tool."); return 1
        items.append(g); save(items); page(items)
        print(f"Noted as a goal: {title}." + ("" if g.get("measure") or g.get("check") else " Still to settle: how we will tell it is moving."))
        return 0
    if cmd == "review":
        live = open_goals(items)
        if not live:
            print("No goals are set yet."); return 0
        print(f"Goals, {dt.date.today():%A %d %B}: {len(live)} open.")
        for i, g in enumerate(live, 1):
            e, left = last_entry(g), days_left(g)
            state = []
            if g.get("check"):
                out = run_check(g["check"])
                state.append(f"its check says: {out}" if out else "its check printed nothing")
            state.append(f"last noted {when(e['t'])}: {e['text']}" if e else f"nothing noted since it was set {when(g['added'])}")
            vals = [x["value"] for x in (g.get("log") or []) if isinstance(x.get("value"), (int, float))]
            if len(vals) >= 2:
                state.append(f"figure {vals[-2]:g} then {vals[-1]:g}")
            if left is not None:
                state.append(f"{left} days left" if left >= 0 else f"{-left} days past its date")
            quiet = (e and days_since(e["t"]) >= 14) or (not e and days_since(g["added"]) >= 7)
            print(f"{i}. {g['title']}" + (f" (target: {g['target']})" if g.get("target") else "") + ": " + "; ".join(state) + "."
                  + (f" Next step was: {g['next']}." if g.get("next") else " No next step is set.") + (" QUIET: nothing has moved for two weeks." if quiet else "")
                  + (f" You do for it: {g['mine']}." if g.get("mine") else " You do nothing for it on your own yet.") + f" [id {g['id']}]")
        page(items, quiet=False)
        return 0
    if not rest:
        print(__doc__); return 1
    g = pick(items, rest[0])
    if not g:
        print(f"I do not know a goal {rest[0]}: goals.py list shows them."); return 1
    if cmd == "log":
        o, r = opts_of(rest[1:])
        text = " ".join(r).strip()
        if not text:
            print("Log what?"); return 1
        e = {"t": round(time.time()), "text": text[:400]}
        if o.get("value") is not None:
            try:
                e["value"] = float(str(o["value"]).replace(",", ""))
            except ValueError:
                pass
        g.setdefault("log", []).append(e); g["log"] = g["log"][-200:]
        save(items); page(items); print(f"Noted for {g['title']}."); return 0
    if cmd == "next":
        g["next"] = " ".join(rest[1:]).strip()[:300]
        save(items); page(items); print(f"Next for {g['title']}: {g['next']}"); return 0
    if cmd == "set" and len(rest) >= 3 and rest[1] in FIELDS:
        if rest[1] == "check" and not P.own_tool_argv(" ".join(rest[2:])):
            print("The check must be one of your own Python tools that only reads (PY path/tool.py args): nothing else is run unseen."); return 1
        g[rest[1]] = " ".join(rest[2:]).strip()[:400]
        save(items); page(items); print("Changed."); return 0
    if cmd in ("done", "pause", "resume", "drop"):
        g["status"] = {"done": "done", "pause": "paused", "resume": "open", "drop": "dropped"}[cmd]
        g["closed"] = round(time.time())
        save(items); page(items)
        print({"done": f"Done: {g['title']}. Well earned.", "pause": f"Paused: {g['title']}.", "resume": f"Back on: {g['title']}.", "drop": f"Dropped: {g['title']}."}[cmd])
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
