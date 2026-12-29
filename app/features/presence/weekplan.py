"""The week, planned together: a few blocks for their goals, the errands Assistant will run, and the evenings that stay
free. Made in a five-minute conversation on Sunday evening or Monday, kept here, and used all week: the homecoming
says what tonight was planned for, Assistant gets things ready before a block, and the next planning starts from how
this one went.

    weekplan.py facts              what the planning needs, from his own records: the days, their goals and next steps,
                                   what is due, what is on the desk and on his own plan, when they are usually at
                                   the PC, and how last week's plan went
    weekplan.py set                the plan agreed, as JSON on stdin:
                                   {"blocks": [{"day": "2026-12-08", "start": "19:30", "mins": 40, "what": "Spanish, lessons 3 and 4",
                                                "goal": "Learn Spanish", "kind": "goal"}],
                                    "free": ["2026-12-10"], "mine": ["compare the two tariffs by Wednesday"]}
                                   kind: goal | errand | chore | other. free: evenings kept clear. mine: what Assistant takes on.
    weekplan.py show               a line to say, then the plan, and a page (week.html)
    weekplan.py today [--json]     today's blocks
    weekplan.py done ID ["note"] | skip ID ["why"]
    weekplan.py --nudge            (the app) Sunday evening or Monday, with no plan yet: the sentence, and what accepts it

Kept in the brain (week.json). A plan is theirs: nothing here touches a calendar; putting a block in it is done with
them, in the conversation."""
import datetime as dt, html, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FILE = P.data("tracking", "week.json")
KINDS = ("goal", "errand", "chore", "other")
E = lambda s: html.escape(str(s), quote=True)


def now():
    s = os.environ.get("NOTSKYNET_NOW")
    return dt.datetime.fromisoformat(s) if s else dt.datetime.now()


def monday(d):
    return d - dt.timedelta(days=d.weekday())


def target_week(n=None):
    """The Monday of the week a planning now is for: the coming week from Saturday on, otherwise this one."""
    n = n or now()
    d = n.date()
    return monday(d) + dt.timedelta(days=7) if d.weekday() >= 5 else monday(d)


def load():
    """The plan that is running. A plan made ahead for the coming week waits beside it ("next") and takes its place
    when that week begins (2 Dec 2026 review: planning next week on a Saturday threw this week's plan away, with
    Saturday's and Sunday's blocks still open)."""
    d = P.read_kept(FILE, {})
    d = d if isinstance(d, dict) else {}
    nx = d.get("next")
    if isinstance(nx, dict) and nx.get("week") and str(nx["week"]) <= monday(now().date()).isoformat():
        d = nx
    d["blocks"] = [b for b in (d.get("blocks") or []) if isinstance(b, dict) and b.get("day") and b.get("what")]
    return d


def save(d):
    P.write_kept(FILE, d)


def current(d, n=None):
    """Is the kept plan for the week of today (or the coming one)?"""
    n = n or now()
    return d.get("week") in (monday(n.date()).isoformat(), target_week(n).isoformat())


def planned(d, mon):
    """Is there a plan for the week that begins on that Monday: the running one, or the one made ahead?"""
    return mon.isoformat() in (d.get("week"), (d.get("next") or {}).get("week") if isinstance(d.get("next"), dict) else None)


def blocks_on(d, day):
    return sorted((b for b in d["blocks"] if b.get("day") == day.isoformat()), key=lambda b: b.get("start") or "99")


def read(path, default):
    v = P.read_json(path, default)
    return v if isinstance(v, type(default)) else default


def usual_hours():
    """Per weekday, when they are usually at the PC in the evening (from the activity record): {0..6: (from, until)}."""
    try:
        import lifeweek
        w = lifeweek.week(28)
    except Exception:
        return {}
    by = {}
    for k, d in w.items():
        if not d.get("last") or not d.get("first"):
            continue
        wd = dt.date.fromisoformat(k).weekday()
        end = (d["last"].hour + 24 if d["last"].date().isoformat() > k else d["last"].hour) * 60 + d["last"].minute
        by.setdefault(wd, []).append((d["first"].hour * 60 + d["first"].minute, end, d["secs"] / 3600))
    out = {}
    for wd, rows in by.items():
        med = lambda xs: sorted(xs)[len(xs) // 2]
        out[wd] = (med([r[0] for r in rows]), med([r[1] for r in rows]), med([r[2] for r in rows]), len(rows))
    return out


def hm(m):
    m = int(m)
    return f"{m // 60 % 24:02d}:{m % 60:02d}"


def facts(n=None):
    n = n or now()
    mon = target_week(n)
    days = [mon + dt.timedelta(days=i) for i in range(7)]
    L = [f"WEEK: Monday {mon.day} {mon:%B} to Sunday {days[-1].day} {days[-1]:%B}. Today is {n:%A} {n.day} {n:%B}."]
    goals = [g for g in read(P.data("tracking", "goals.json"), []) if isinstance(g, dict) and g.get("status", "open") == "open"]
    for g in goals[:7]:
        log = [e.get("t", 0) for e in (g.get("log") or []) if isinstance(e, dict)]
        quiet = int((time.time() - max(log + [g.get("added") or time.time()])) / 86400)
        L.append(f"GOAL: {g.get('title')}" + (f" (target {g['target']}" + (f", by {g['by']}" if g.get("by") else "") + ")" if g.get("target") else "")
                 + (f"; next step: {g['next']}" if g.get("next") else "; no next step set") + (f"; nothing noted for {quiet} days" if quiet >= 7 else ""))
    if not goals:
        L.append("GOALS: none are set. A week can still be planned around what is due and what they want time for; offer the goals conversation another day.")
    try:
        sys.path.insert(0, P.MIND)
        import admin
        for k, x in admin.due_items(admin.load(), (days[-1] - n.date()).days):
            L.append(("OVERDUE: " if k < 0 else "DUE: ") + admin.phrase(x))
    except Exception:
        pass
    desk = [x for x in read(P.data("tracking", "desk.json"), []) if isinstance(x, dict) and x.get("status", "open") == "open"]
    if desk:
        L.append(f"DESK: {len(desk)} decision{'s' if len(desk) != 1 else ''} waiting; the first: {desk[0].get('q')}")
    plan = [a.get("what") for a in read(P.data("tracking", "agenda.json"), []) if isinstance(a, dict) and a.get("status") in ("planned", "intended")]
    if plan:
        L.append("YOUR OWN PLAN: " + "; ".join(str(p)[:90] for p in plan[:5]))
    hours = usual_hours()
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    usual = [f"{names[wd]} {hm(a)} to {hm(b)} ({h:.0f} h)" for wd, (a, b, h, cnt) in sorted(hours.items()) if cnt >= 2]
    if usual:
        L.append("USUALLY AT THE PC: " + "; ".join(usual))
    old = load()
    if old.get("blocks") and old.get("week") and old["week"] < mon.isoformat():
        done = sum(1 for b in old["blocks"] if b.get("state") == "done")
        skipped = [b for b in old["blocks"] if b.get("state") != "done"]
        L.append(f"LAST PLAN (week of {old['week']}): {done} of {len(old['blocks'])} blocks done" + ("; not done: " + "; ".join(f"{b['what']} ({dt.date.fromisoformat(b['day']):%a})" for b in skipped[:4]) if skipped else "")
                 + ". Plan fewer or shorter blocks if most were not done.")
    elif old.get("week") == mon.isoformat() and old.get("blocks"):
        L.append("THIS WEEK ALREADY HAS A PLAN (weekplan.py show): change it rather than start again.")
    return "\n".join(L)


def clean_time(s):
    """'19:30', '7.30', '19h30', '7pm', '7:30 pm' -> 'HH:MM'; '' for none; None when it is given and not a time."""
    s = str(s or "").strip().lower()
    if not s:
        return ""
    m = re.fullmatch(r"(\d{1,2})(?:[:.h](\d{2}))?\s*(am|pm)?", s)
    if not m or (m[2] is None and m[3] is None):
        return None
    h, mi = int(m[1]), int(m[2] or 0)
    if m[3]:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if m[3] == "pm" else 0)
    return f"{h:02d}:{mi:02d}" if h < 24 and mi < 60 else None


def as_list(v):
    """A list where one was meant ("mine": "call the bank" is one thing, not eleven letters)."""
    return [] if v is None else [v] if isinstance(v, (str, int, float)) else list(v) if isinstance(v, (list, tuple)) else []


def set_plan(data, n=None):
    n = n or now()
    if not isinstance(data, dict) or not isinstance(data.get("blocks"), list):
        return None, 'the plan is {"blocks": [...], "free": [...], "mine": [...]}'
    this, nxt = monday(n.date()), monday(n.date()) + dt.timedelta(days=7)
    old = load()
    blocks, days = [], []
    for i, b in enumerate(data["blocks"][:21]):
        if not isinstance(b, dict):
            return None, f"block {i + 1} is not an object"
        try:
            day = dt.date.fromisoformat(str(b.get("day")))
        except ValueError:
            return None, f"block {i + 1}: day is YYYY-MM-DD"
        what = re.sub(r"\s+", " ", str(b.get("what") or "")).strip()[:140]
        if not what:
            return None, f"block {i + 1} needs what it is for"
        mins = b.get("mins", 40)
        try:
            mins = int(float(mins))
        except (TypeError, ValueError):
            return None, f"block {i + 1}: mins is a number of minutes"
        if not 5 <= mins <= 480:
            return None, f"block {i + 1}: between 5 and 480 minutes"
        start = clean_time(b.get("start"))
        if start is None:
            return None, f"block {i + 1}: start is a time like 19:30 or 7pm"
        kind = str(b.get("kind") or "other").lower()
        nb = {"day": day.isoformat(), "start": start, "mins": mins, "what": what, "kind": kind if kind in KINDS else "other", "state": "planned"}
        if b.get("goal"):
            nb["goal"] = str(b["goal"])[:100]
        # a block kept from the plan it replaces keeps its id and what happened to it
        was = next((x for x in old.get("blocks", []) + ((old.get("next") or {}).get("blocks") or []) if x.get("day") == nb["day"] and x.get("what") == nb["what"]), None)
        if was:
            nb["id"] = was.get("id")
            if was.get("state") in ("done", "skipped"):
                nb["state"] = was["state"]
        blocks.append(nb); days.append(day)
    free = []
    for f in as_list(data.get("free"))[:7]:
        try:
            free.append(dt.date.fromisoformat(str(f)))
        except ValueError:
            return None, "free: days as YYYY-MM-DD"
    # one week at a time: this one, or (on any day) the coming one when everything named lies in it
    named = days + free
    if named and all(nxt <= x < nxt + dt.timedelta(days=7) for x in named):
        mon = nxt
    elif all(this <= x < this + dt.timedelta(days=7) for x in named):
        mon = this if named else target_week(n)
    else:
        bad = next(x for x in named if not this <= x < this + dt.timedelta(days=7))
        return None, f"{bad} is outside the week being planned: all of it in this week ({this} to {this + dt.timedelta(days=6)}) or all of it in the next"
    # ids are the block's own for as long as it is in the plan (never its place in the list)
    used = {b["id"] for b in blocks if b.get("id")}
    k = 1
    for b in blocks:
        if not b.get("id"):
            while f"b{k}" in used:
                k += 1
            b["id"] = f"b{k}"; used.add(b["id"])
    d = {"week": mon.isoformat(), "made": round(time.time()), "blocks": [{"id": b.pop("id"), **b} for b in blocks], "free": sorted({f.isoformat() for f in free}),
         "mine": [re.sub(r"\s+", " ", str(m)).strip()[:160] for m in as_list(data.get("mine"))[:8] if str(m).strip()]}
    if mon == nxt and old.get("week") == this.isoformat():       # this week's plan is still running: the new one waits beside it
        keep = {k: v for k, v in old.items() if k != "next"}
        keep["next"] = d
        save(keep)
    else:
        if isinstance(old.get("next"), dict) and old["next"].get("week") != d["week"] and old.get("week") == d["week"]:
            d["next"] = old["next"]                              # (this week re-planned: what was made ahead stays)
        save(d)
    return d, ""


def when(b):
    d = dt.date.fromisoformat(b["day"])
    return f"{d:%a}" + (f" {b['start']}" if b.get("start") else "")


def summary(d):
    if not d.get("blocks") and not d.get("free"):
        return "No plan is kept for this week."
    goal = [b for b in d["blocks"] if b.get("kind") == "goal"]
    mins = sum(b["mins"] for b in d["blocks"])
    done = sum(1 for b in d["blocks"] if b.get("state") == "done")
    nxt = next((b for b in sorted(d["blocks"], key=lambda b: (b["day"], b.get("start") or "99")) if b.get("state") == "planned" and b["day"] >= now().date().isoformat()), None)
    ahead = bool(d.get("week") and str(d["week"]) > monday(now().date()).isoformat())
    s = f"{'Next' if ahead else 'This'} week's plan: {len(d['blocks'])} block{'s' if len(d['blocks']) != 1 else ''}, about {mins / 60:.1f} hours" + (f", {len(goal)} for your goals" if goal else "")
    s += (f", {len(d['free'])} evening{'s' if len(d['free']) != 1 else ''} kept free" if d.get("free") else "") + (f"; {done} done" if done else "") + "."
    if nxt:
        s += f" Next: {nxt['what']}, {when(nxt)}."
    return s


def page(d):
    if not d.get("week"):
        P.page("week.html", "<h1>Your week</h1><div class='callout'>No plan yet. Say \"let's plan my week\".</div>", quiet=True); return
    mon = dt.date.fromisoformat(d["week"])
    mins = sum(b["mins"] for b in d["blocks"])
    done = sum(1 for b in d["blocks"] if b.get("state") == "done")
    h = [f"<h1>Your week</h1><p class='muted'>Week of {mon.day} {mon:%B}. Planned together; change it any time.</p>",
         f'<div class="stats"><div class="stat" data-label="Blocks" data-value="{len(d["blocks"])}" data-note="{done} done"></div><div class="stat" data-label="Planned" data-value="{mins / 60:.1f} h"></div>'
         f'<div class="stat" data-label="Evenings free" data-value="{len(d.get("free") or [])}" data-tone="good"></div><div class="stat" data-label="I take on" data-value="{len(d.get("mine") or [])}"></div></div>', "<table><tr><th>Day</th><th>When</th><th>What</th><th>For</th><th></th></tr>"]
    for i in range(7):
        day = mon + dt.timedelta(days=i)
        bs = blocks_on(d, day)
        if not bs:
            h.append(f"<tr><td>{day:%a %d}</td><td></td><td class='{'good' if day.isoformat() in (d.get('free') or []) else 'muted'}'>{'kept free' if day.isoformat() in (d.get('free') or []) else ''}</td><td></td><td></td></tr>")
        for b in bs:
            h.append(f"<tr><td>{day:%a %d}</td><td class='num'>{E(b.get('start') or '')} · {b['mins']} min</td><td><b>{E(b['what'])}</b></td><td>{E(b.get('goal') or b.get('kind') or '')}</td>"
                     f"<td class='{'good' if b.get('state') == 'done' else 'muted'}'>{E({'done': 'done', 'skipped': 'skipped'}.get(b.get('state'), ''))}</td></tr>")
    h.append("</table>")
    if d.get("mine"):
        h.append("<h2>What I take on</h2><ul>" + "".join(f"<li>{E(m)}</li>" for m in d["mine"]) + "</ul>")
    P.page("week.html", "".join(h), quiet=True)


def main(a):
    if not a or a[0] in ("-h", "--help", "help"):
        print(__doc__); return 0 if a else 2
    cmd, d, n = a[0], load(), now()
    if cmd == "facts":
        print(facts(n)); return 0
    if cmd == "--nudge":
        wd, mon = n.weekday(), target_week(n)
        # (a plan with only free evenings, or only what he takes on, is a plan)
        if cmd == "--nudge" and (P.settings() or {}).get("offers") is False:
            return 0
        if ((wd == 6 and n.hour >= 16) or wd == 0) and not planned(d, mon) and d.get("declined") != mon.isoformat():
            print(f"Shall we plan the week of {mon.day} {mon:%B}? Five minutes.")
            print("OFFER: Let's plan my week.")
            print("DECLINE: declined")
        return 0
    if cmd == "declined":                                       # (the app) not this week: it is not offered again until the next
        d["declined"] = target_week(n).isoformat()
        save(d)
        return 0
    if cmd == "set":
        try:
            data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        except ValueError as e:
            print(f"The plan on stdin is not JSON ({e})."); return 1
        nd, err = set_plan(data, n)
        if err:
            print(f"Not kept: {err}."); return 1
        page(nd)
        print(summary(nd)); print("Display page written: week.html")
        return 0
    if cmd == "show":
        if not current(d, n):
            print("No plan is kept for this week. Say \"let's plan my week\" and we make one in five minutes.")
            page({}); print("Display page written: week.html"); return 0
        print(summary(d))
        if isinstance(d.get("next"), dict) and d["next"].get("week"):
            nw = dt.date.fromisoformat(d["next"]["week"])
            print(f"(The week of {nw.day} {nw:%B} is planned too: {len(d['next'].get('blocks') or [])} blocks. It takes over on Monday.)")
        for b in sorted(d["blocks"], key=lambda b: (b["day"], b.get("start") or "99")):
            print(f"{b['id']}. {when(b)}, {b['mins']} min: {b['what']}" + (f" [{b['goal']}]" if b.get("goal") else "") + (f" ({b['state']})" if b.get("state") != "planned" else ""))
        for m in d.get("mine") or []:
            print(f"mine: {m}")
        page(d); print("Display page written: week.html")
        return 0
    if cmd == "today":
        bs = blocks_on(d, n.date()) if current(d, n) else []
        if "--json" in a:
            print(json.dumps({"blocks": bs, "free": n.date().isoformat() in (d.get("free") or []) if current(d, n) else False}, ensure_ascii=False)); return 0
        if not bs:
            print("This evening is kept free." if current(d, n) and n.date().isoformat() in (d.get("free") or []) else "Nothing is planned for today."); return 0
        print("Planned for today: " + "; ".join(f"{b['what']}" + (f" at {b['start']}" if b.get("start") else "") + f", {b['mins']} minutes" + (f" ({b['state']})" if b.get("state") != "planned" else "") for b in bs) + ".")
        return 0
    if cmd in ("done", "skip"):
        if len(a) < 2:
            print(f"usage: weekplan.py {cmd} ID"); return 2
        ref = a[1].strip().lower()
        if not ref:
            print(f"usage: weekplan.py {cmd} ID"); return 2
        b = next((x for x in d["blocks"] if x["id"] == ref), None) or next((x for x in blocks_on(d, n.date()) if len(ref) >= 3 and ref in x["what"].lower()), None)
        if not b:
            print("No block by that id in the plan (weekplan.py show lists them)."); return 1
        b["state"] = "done" if cmd == "done" else "skipped"
        if len(a) > 2:
            b["note"] = " ".join(a[2:])[:160]
        save(d); page(d)
        left = [x for x in d["blocks"] if x.get("state") == "planned"]
        print(f"{'Done' if cmd == 'done' else 'Skipped'}: {b['what']}. {len(left)} block{'s' if len(left) != 1 else ''} left this week.")
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    try:
        with P.lock(FILE):
            sys.exit(main(sys.argv[1:]))
    except TimeoutError as e:
        print(f"Not done: {e}."); sys.exit(1)
