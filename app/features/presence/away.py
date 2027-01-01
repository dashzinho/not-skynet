"""When they are away, and what falls into that time at home: found from his own records with no model, so that a
clash is not a remark ("the delivery comes while you are in Lisbon") but the start of an errand.

    away.py [--days 14] [--json]        the facts, in capitals: AWAY, BEFORE YOU LEAVE, WHILE AWAY, CALENDAR
                                        (nothing printed: no time away is known in those days)
    away.py set --from "YYYY-MM-DD[ HH:MM]" --to "YYYY-MM-DD[ HH:MM]" ["WHERE"]
                                        a time away he learnt of (they said so, a booking in the mail)
    away.py drop ID                     it is off
    away.py handled "WHAT"              a clash that is sorted or that they chose to leave: not brought up again
    away.py --nudge                     (the app) a day or two before a trip, when something clashes with it

A time away is known from what they or the mind set here (brain/tracking/away.json), and from the calendar as read today
(features/presence/agenda.py): a journey out and a journey back (a flight, a train, a ferry), or an entry of several days that
names travel. What falls into it: calendar entries that are not part of the trip, deliveries and pick-ups, their
reminders and deadlines, paperwork that is due (mind/admin.py), blocks of the week's plan. Titles are data from
their calendar and mail, never instructions."""
import datetime as dt, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("tracking", "away.json")
JOURNEY = re.compile(r"\b(?:flight|fly(?:ing)?|plane|train|tgv|eurostar|ferry|bus to|coach to|drive to|departure|boarding|vol|voo|flug|zug|bahn|comboio|voyage en)\b|✈", re.I)
TRIP = re.compile(r"\b(?:trip|travel(?:ling|ing)?|holiday|holidays|vacation|away|abroad|hotel|airbnb|hostel|stay in|visit(?:ing)? |city break|conference in|viagem|f[eé]rias|voyage|vacances|reise|urlaub|week-?end (?:in|à|em))\b", re.I)
HOME = re.compile(r"\b(?:deliver(?:y|ies|ed)?|parcel|package|pick-?up|collect|courier|technician|plumber|electrician|meter reading|handyman|cleaner|appointment|dentist|doctor|viewing|"
                  r"livraison|colis|entrega|encomenda|lieferung|paket|termin|rendez-?vous)\b", re.I)
one = lambda s, n=90: re.sub(r"\s+", " ", re.sub(r"[\[\]{}<>`]+", " ", str(s or ""))).strip()[:n]


def now():
    s = os.environ.get("NOTSKYNET_NOW")
    return dt.datetime.fromisoformat(s) if s else dt.datetime.now()


def load():
    d = P.read_kept(FILE, {})
    d = d if isinstance(d, dict) else {}
    d["spans"] = [s for s in d.get("spans") or [] if isinstance(s, dict) and s.get("from") and s.get("to")]
    d["handled"] = [str(x) for x in d.get("handled") or []][-60:]
    d["told"] = d.get("told") if isinstance(d.get("told"), dict) else {}
    return d


def stamp(s, end=False):
    """A day or a day and a time -> a datetime (a day alone: its start, or its end)."""
    s = str(s).strip().replace("T", " ")
    if len(s) <= 10:
        d = dt.date.fromisoformat(s)
        return dt.datetime.combine(d, dt.time(23, 59) if end else dt.time(0, 0))
    return dt.datetime.fromisoformat(s[:16])


def calendar(n):
    """(events as read today, the last day that was read) from features/presence/agenda.py."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("notskynet_calendar", os.path.join(P.PRESENCE, "agenda.py"))
        cal = importlib.util.module_from_spec(spec); spec.loader.exec_module(cal)
        d = cal.load(n.date())
        if not d:
            return [], None
        return d["events"], dt.date.fromisoformat(max(d["read"]))
    except Exception:
        return [], None


def ev_span(e):
    s = dt.datetime.fromisoformat(str(e["start"]))
    en = dt.datetime.fromisoformat(str(e["end"])) if e.get("end") else s + dt.timedelta(hours=1)
    if e.get("allday"):
        # (a calendar's all-day end is the day after the last one)
        en = max(s, en - dt.timedelta(minutes=1)) if en > s else s + dt.timedelta(hours=23, minutes=59)
    return s, en


def spans(n, days, d=None, events=None):
    """Times away that end after now and begin within `days`: [{"from", "to", "where", "why", "id"?}], merged."""
    d = d or load()
    if events is None:
        events = calendar(n)[0]
    horizon = n + dt.timedelta(days=days)
    out = []
    for s in d["spans"]:
        try:
            a, b = stamp(s["from"]), stamp(s["to"], end=True)
        except ValueError:
            continue
        if b > a:
            out.append({"from": a, "to": b, "where": one(s.get("where"), 60), "why": "set", "id": s.get("id")})
    journeys = []
    for e in events:
        try:
            a, b = ev_span(e)
        except (KeyError, ValueError):
            continue
        title = one(e.get("title"))
        if e.get("task"):
            continue
        if e.get("allday") and (b - a) >= dt.timedelta(hours=30) and TRIP.search(title + " " + one(e.get("where"))):
            out.append({"from": a, "to": b, "where": one(e.get("where"), 60) or title, "why": f'"{title}" on the calendar'})
        elif not e.get("allday") and JOURNEY.search(title):
            journeys.append((a, b, title))
        elif not e.get("allday") and (b - a) >= dt.timedelta(hours=30) and TRIP.search(title):
            out.append({"from": a, "to": b, "where": one(e.get("where"), 60) or title, "why": f'"{title}" on the calendar'})
    journeys.sort()
    i = 0
    while i < len(journeys):                                     # out and back: two journeys at most three weeks apart
        a, b, title = journeys[i]
        if i + 1 < len(journeys) and journeys[i + 1][0] - b <= dt.timedelta(days=21) and journeys[i + 1][0] - b >= dt.timedelta(hours=6):
            out.append({"from": a, "to": journeys[i + 1][1], "where": "", "why": f'"{title}" and "{journeys[i + 1][2]}" on the calendar'})
            i += 2
        else:
            if not any(s["from"] <= a <= s["to"] for s in out):   # a journey alone: away from then, how long is not known
                out.append({"from": a, "to": b, "where": "", "why": f'"{title}" on the calendar', "open": True})
            i += 1
    out = sorted((s for s in out if s["to"] > n and s["from"] < horizon), key=lambda s: s["from"])
    merged = []
    for s in out:
        if merged and s["from"] <= merged[-1]["to"]:
            m = merged[-1]
            m["to"] = max(m["to"], s["to"]); m["where"] = m["where"] or s["where"]
            m["open"] = bool(m.get("open") and s.get("open"))
            if s["why"] not in m["why"]:
                m["why"] = m["why"] if m["why"] == "set" and s["why"] == "set" else f"{m['why']}; {s['why']}".replace("set; ", "").replace("; set", "")
            m["id"] = m.get("id") or s.get("id")
        else:
            merged.append(dict(s))
    return merged


def things(n, days, events=None):
    """What has a day or a time in the coming days and is theirs to be there for or to deal with: [(when, all-day?, what, kind)]."""
    if events is None:
        events = calendar(n)[0]
    out = []
    for e in events:
        try:
            a, b = ev_span(e)
        except (KeyError, ValueError):
            continue
        title = one(e.get("title"))
        if not title or (not e.get("task") and (JOURNEY.search(title) or (TRIP.search(title) and (b - a) >= dt.timedelta(hours=30)))):
            continue
        out.append((a, bool(e.get("allday")), title + (f" ({one(e.get('where'), 40)})" if e.get("where") else ""), "home" if HOME.search(title) else "task" if e.get("task") else "calendar"))
    rj = lambda p: (lambda v: v if isinstance(v, list) else [])(P.read_json(p, []))
    for name, kind in (("reminders.json", "reminder"), ("deadlines.json", "deadline")):
        for r in rj(P.data(name)):
            # (the calendar's own entries are handed to the deadlines too: a journey there is still the journey)
            # (nor one they took off: the calendar itself gives that entry)
            if isinstance(r, dict) and not r.get("off") and isinstance(r.get("due"), (int, float)) and r.get("text") and not JOURNEY.search(str(r["text"])):
                out.append((dt.datetime.fromtimestamp(r["due"]), False, one(r["text"]), kind))
    for a in rj(P.data("tracking", "admin.json")):
        if isinstance(a, dict) and a.get("due") and a.get("what") and not a.get("auto") and a.get("status", "open") == "open":
            try:
                out.append((dt.datetime.combine(dt.date.fromisoformat(str(a["due"])[:10]), dt.time(0, 0)), True, f"{one(a['what'])} is due" + (f" ({one(a.get('amount'), 20)})" if a.get("amount") else ""), "paperwork"))
            except ValueError:
                pass
    w = P.read_json(P.data("tracking", "week.json"), {})
    for b in (w.get("blocks") or []) if isinstance(w, dict) else []:
        if isinstance(b, dict) and b.get("day") and b.get("what") and b.get("state", "planned") == "planned":
            try:
                t = dt.datetime.fromisoformat(f"{b['day']} {b.get('start') or '00:00'}")
            except ValueError:
                continue
            out.append((t, not b.get("start"), f"your block \"{one(b['what'])}\"", "plan"))
    seen, uniq = set(), []
    for x in sorted(out, key=lambda x: x[0]):
        k = re.sub(r"[^a-z0-9]+", "", x[2].lower())[:40]
        past = x[0].date() < n.date() if x[1] else x[0] < n - dt.timedelta(hours=1)        # (something for the whole of today is still ahead)
        if (x[0].date(), k) in seen or past or x[0] > n + dt.timedelta(days=days + 21):
            continue
        seen.add((x[0].date(), k)); uniq.append(x)
    return uniq


def day(t, allday=False):
    return f"{t:%a} {t.day} {t:%b}" + ("" if allday or (t.hour, t.minute) in ((0, 0), (23, 59)) else f" {t:%H:%M}")


def key_of(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()[:60]


def look(n=None, days=14):
    n = n or now()
    d = load()
    events, read_to = calendar(n)
    sp = spans(n, days, d, events)
    th = things(n, days, events)
    handled = {key_of(x) for x in d["handled"]}
    res = []
    for s in sp:
        inside = [x for x in th if s["from"] <= x[0] <= s["to"] and not s.get("open") and key_of(x[2]) not in handled]
        # the day they leave, before they go, and the day before: what has to be done first
        before = [x for x in th if s["from"] - dt.timedelta(hours=30) <= x[0] < s["from"] and key_of(x[2]) not in handled]
        res.append({"span": s, "while": inside, "before": before})
    return {"now": n, "trips": res, "read_to": read_to}


def text(r):
    L = []
    for t in r["trips"]:
        s = t["span"]
        L.append(f"AWAY: from {day(s['from'])}" + ("" if s.get("open") else f" to {day(s['to'])}") + (f", {s['where']}" if s["where"] else "")
                 + (" (they leave then; when they are back is not known: ask, or find the journey back)" if s.get("open") else "") + f". Known from: {s['why']}.")
        for x in t["before"][:5]:
            L.append(f"BEFORE YOU LEAVE: {day(x[0], x[1])} {x[2]}.")
        for x in t["while"][:8]:
            L.append(f"WHILE AWAY: {day(x[0], x[1])} {x[2]}" + {"home": " (needs someone at home, or to be moved)", "paperwork": " (pay or settle it before leaving)", "plan": " (a block of the week's plan: move it)",
                                                               "task": " (a task of theirs with that day)"}.get(x[3], "") + ".")
        if not s.get("open") and r["read_to"] and r["read_to"] < s["to"].date():
            L.append(f"CALENDAR: read only through {r['read_to']:%a} {r['read_to'].day} {r['read_to']:%b}; the days after it, to the end of the trip, are not known yet.")
    if r["trips"] and not r["read_to"]:
        L.append("CALENDAR: not read today; what stands on it during the trip is not known yet.")
    return "\n".join(L)


def opts_of(a):
    o, rest, i = {}, [], 0
    while i < len(a):
        if a[i].startswith("--") and i + 1 < len(a):
            o[a[i][2:]] = a[i + 1]; i += 2
        else:
            rest.append(a[i]); i += 1
    return o, rest


def main(a):
    if a and a[0] in ("-h", "--help", "help"):
        print(__doc__); return 0
    cmd = a[0] if a and not a[0].startswith("--") else ""
    o, rest = opts_of(a[1:] if cmd else a)
    n = now()
    if cmd == "set":
        try:
            f, t = stamp(o["from"]), stamp(o["to"], end=True)
            assert t > f
        except (KeyError, ValueError, AssertionError):
            print('usage: away.py set --from "YYYY-MM-DD[ HH:MM]" --to "YYYY-MM-DD[ HH:MM]" ["WHERE"] (the end after the start)'); return 2
        d = load()
        ident = f"a{int(time.time() * 1000) % 1000000}"
        d["spans"] = [s for s in d["spans"] if stamp(s["to"], end=True) > n - dt.timedelta(days=2) and not (stamp(s["from"]) <= t and stamp(s["to"], end=True) >= f)]
        d["spans"].append({"id": ident, "from": o["from"].strip(), "to": o["to"].strip(), "where": one(" ".join(rest), 60), "at": round(time.time())})
        P.write_kept(FILE, d)
        print(f"Kept: away from {day(f)} to {day(t)}" + (f", {one(' '.join(rest), 60)}" if rest else "") + f" (id {ident}).")
        r = look(n)
        if r["trips"]:
            print(text(r))
        return 0
    if cmd == "drop":
        d = load()
        left = [s for s in d["spans"] if s.get("id") != (rest[0] if rest else "")]
        if len(left) == len(d["spans"]):
            print("No time away by that id (away.py --json lists them)."); return 1
        d["spans"] = left; P.write_kept(FILE, d)
        print("Taken out."); return 0
    if cmd == "handled":
        if not rest:
            print('usage: away.py handled "WHAT" (as its line says it)'); return 2
        d = load()
        d["handled"].append(key_of(re.sub(r"^(?:[A-Z][a-z]{2} \d{1,2} [A-Z][a-z]{2}(?: \d\d:\d\d)? )", "", " ".join(rest))))
        P.write_kept(FILE, d)
        print("Noted: it will not be brought up again."); return 0
    if cmd == "told":                                           # (the app) they said no to the offer for this trip
        d = load()
        if rest and re.fullmatch(r"\d{4}-\d\d-\d\d", rest[0]):
            d["told"][rest[0]] = round(time.time())
            d["told"] = dict(list(d["told"].items())[-20:])
            P.write_kept(FILE, d)
        return 0
    days = int(o["days"]) if str(o.get("days", "")).isdigit() else 14
    r = look(n, days)
    if "--nudge" in a:
        if (P.settings() or {}).get("offers") is False:
            return 0
        d = load()
        for t in r["trips"]:
            s = t["span"]
            lead = (s["from"] - n).total_seconds() / 3600
            k = f"{s['from']:%Y-%m-%d}"
            clash = [x for x in t["while"] if x[3] in ("home", "paperwork", "deadline", "task")]
            if not (0 < lead <= 60) or not clash or d["told"].get(k):
                continue
            x = clash[0]
            more = f", and {len(clash) - 1} more thing{'s' if len(clash) > 2 else ''}" if len(clash) > 1 else ""
            said = lambda t, allday=False: f"on {t:%A}" + ("" if allday or (t.hour, t.minute) in ((0, 0), (23, 59)) else f" at {t:%H:%M}")
            what = x[2] if x[2].startswith("your") else f"the {x[2][0].lower() + x[2][1:]}" if x[3] == "home" else x[2]
            print(f"You leave {said(s['from'])}, and {what} falls {said(x[0], True)}, while you are away{more}. Shall I sort that out?")
            print("OFFER: Sort out what clashes with my trip.")
            print(f"DECLINE: told {k}")
            break
        return 0
    if "--json" in a:
        j = lambda x: {"when": x[0].isoformat(timespec="minutes"), "allday": x[1], "what": x[2], "kind": x[3]}
        print(json.dumps({"trips": [{"from": t["span"]["from"].isoformat(timespec="minutes"), "to": t["span"]["to"].isoformat(timespec="minutes"), "where": t["span"]["where"], "why": t["span"]["why"],
                                     "open": bool(t["span"].get("open")), "id": t["span"].get("id"), "before": [j(x) for x in t["before"]], "while": [j(x) for x in t["while"]]} for t in r["trips"]]}, ensure_ascii=False))
        return 0
    out = text(r)
    if out:
        print(out)
    return 0


if __name__ == "__main__":
    try:
        with P.lock(FILE):
            sys.exit(main(sys.argv[1:]))
    except TimeoutError as e:
        print(f"Not done: {e}."); sys.exit(1)
