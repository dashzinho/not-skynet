"""What they still do by hand, day after day: the evidence for taking it over. habits.py reads what they ASK Assistant
again and again; this reads what they DO again and again at the PC, from the activity record (which program and
which site was in front, when), with no model.

    handwork.py [--days 21] [--json]

For each site or program they come back to on most days: on how many days, how many times a day, how many minutes a
day, at what time of day, and whether something Assistant already runs by itself covers it. A site looked at many
times a day for a moment each (an inbox, a parcel's tracking, a price, a score, a dashboard) is checked for its
state: that is work Assistant can do. A program they spend hours in is where they work: that is theirs.

Only the name of the site (the end of the window's title) or of the program is used and shown; never a page's title."""
import collections, datetime as dt, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BROWSERS = {"chrome": "Google Chrome", "msedge": "Microsoft Edge", "firefox": "Mozilla Firefox", "brave": "Brave", "opera": "Opera", "vivaldi": "Vivaldi"}
BROWSER_TAIL = re.compile(r"\s+[-–—]\s+(?:Google Chrome|Microsoft​? Edge|Mozilla Firefox|Brave|Opera|Vivaldi|Personal|Work|Profile \d+)\s*$", re.I)
GAP = 900
WORKPLACES = {"code", "devenv", "idea64", "pycharm64", "windowsterminal", "cmd", "powershell", "explorer", "excel", "winword", "powerpnt", "claude", "notepad", "notepad++", "obsidian", "photoshop", "blender"}
OWN = {"python", "pythonw", "assistant", "electron", "searchhost", "shellexperiencehost", "lockapp", "applicationframehost", "startmenuexperiencehost"}


# Sites whose name at the end of a title is taken at its word. Anything else must prove itself (seen_as_site).
KNOWN = {s.lower() for s in """Gmail|Outlook|Proton Mail|Yahoo Mail|Google Calendar|Google Drive|Google Docs|Google Sheets|Google Slides|Google Maps|Google Photos|Google Search|Google Keep|Google Meet|
YouTube|YouTube Music|Netflix|Prime Video|Disney+|Twitch|Spotify|SoundCloud|WhatsApp|Telegram|Messenger|Discord|Slack|Microsoft Teams|Zoom|Facebook|Instagram|X|Twitter|Reddit|LinkedIn|TikTok|Pinterest|
GitHub|GitLab|Stack Overflow|Wikipedia|ChatGPT|Claude|Notion|Trello|Jira|Confluence|Asana|Figma|Canva|Dropbox|OneDrive|iCloud|Amazon|Amazon.com|eBay|AliExpress|Zalando|Galaxus|Digitec|IKEA|
PayPal|Revolut|Wise|Interactive Brokers|TradingView|Yahoo Finance|Booking.com|Airbnb|Tripadvisor|Skyscanner|Uber|Duolingo|Coursera|Udemy|Strava|Fantasy Premier League|Premier League|ESPN|BBC|BBC News|
The Guardian|Hacker News|Medium|Substack|DeepL|Google Translate|WhatsApp Web|Outlook.com|Microsoft 365|Office|SharePoint|Calendly|Doodle|DHL|UPS|FedEx|Colissimo""".replace("\n", "").split("|")}
PRIVATE_LOOK = re.compile(r"[/\\@()\[\]{}:;,#]|\.\w{2,5}$|\d{4,}|\bat\b.*\.\w{2,}|^\d", re.I)


def tail_of(app, title):
    """(what precedes the last part, the last part) of a browser window's title, or None when it is no browser or the
    title has no parts."""
    a = str(app or "").lower().replace(".exe", "")
    if a not in BROWSERS:
        return None
    t = str(title or "")
    for _ in range(3):
        t2 = BROWSER_TAIL.sub("", t)
        if t2 == t:
            break
        t = t2
    parts = [p.strip() for p in re.split(r"\s+[-\u2013\u2014|\u00b7]\s+", t) if p.strip()]
    if len(parts) < 2:
        return None
    return " - ".join(parts[:-1]), parts[-1]


def seen_as_site(ev):
    """The last parts of titles that behave like a site's name in this record: the same words at the end of many
    different pages, on several days, and nothing about them that looks like a file, a path, an address or a number.
    A person's name ends the title of one chat or one profile; a site's name ends hundreds of pages.
    (2 Dec 2026 review: "Piano lesson notes - Robin Hale" gave "Robin Hale" as a site, and it was said aloud.)"""
    before, days = collections.defaultdict(set), collections.defaultdict(set)
    for e in ev:
        tp = tail_of(e.get("app"), e.get("title"))
        if not tp:
            continue
        before[tp[1].lower()].add(hash(tp[0]))
        days[tp[1].lower()].add(int(e.get("t", 0) // 86400))
    return {k for k in before if len(before[k]) >= 8 and len(days[k]) >= 3 and 1 <= len(k.split()) <= 3 and len(k) <= 24 and not PRIVATE_LOOK.search(k)}


def site_of(app, title, proven=frozenset()):
    """('Gmail', True) for a browser window whose title ends in a site's name: one that is known, or one this record
    has proven (seen_as_site); (the program, False) for other programs. Every other page is 'other pages': its title
    is never used, in part or whole."""
    a = str(app or "").lower().replace(".exe", "")
    if a in BROWSERS:
        tp = tail_of(app, title)
        if tp and (tp[1].lower() in KNOWN or tp[1].lower() in proven):
            return tp[1], True
        return "other pages", True
    return a, False


def read(days):
    since, out = time.time() - days * 86400, []
    try:
        with open(P.data("activity.jsonl"), encoding="utf-8", errors="replace") as f:
            for ln in f:
                try:
                    e = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(e, dict) and e.get("t", 0) >= since:
                    out.append(e)
    except OSError:
        pass
    return out


def covered():
    """What already runs by itself, by its NAME only: [(name, words of the name)]. (What a routine's instructions
    happen to mention is not what it looks after: a parcel check that sends a note by WhatsApp does not cover WhatsApp.)"""
    out = []
    rj = lambda p, d: P.read_json(p, d)
    for e in rj(os.path.join(P.CONFIG, "schedule.json"), []) or []:
        if isinstance(e, dict) and e.get("name"):
            out.append(str(e["name"]))
    for a in P.abilities():
        if a["on"] and a["manifest"].get("nudges"):
            out.append(f"the {a['name']} check")
        if a["on"] and a["manifest"].get("watch"):               # its unread chats are looked at for them (features/presence/msgwatch.py)
            out.append(f"the {a['name']} message watch")
    for w in rj(P.data("watches.json"), []) or []:
        if isinstance(w, dict) and w.get("name"):
            out.append(f"the watch on {w['name']}")
    try:
        for ln in open(P.data("tracking", "duties.md"), encoding="utf-8"):
            if ln.startswith("- ") and ":" in ln:
                out.append(ln[2:].split(":")[0].strip())
    except OSError:
        pass
    alias = {"inbox": {"mail", "gmail", "outlook", "email"}, "mail": {"gmail", "outlook", "inbox", "email"}, "parcel": {"tracking", "colissimo", "dhl", "ups", "post"}, "cart": {"basket", "shop"}}
    res = []
    for n in out:
        ws = {x for x in re.findall(r"[a-z]{3,}", n.lower())} - {"the", "check", "watch", "and", "for", "daily", "weekly"}
        for x in list(ws):
            ws |= alias.get(x, set())
        res.append((n, ws))
    return res


def nice(app):
    try:
        sys.path.append(P.PRESENCE)
        import lifeweek
        return lifeweek.nice(app)
    except Exception:
        return str(app)


def handwork(days=21):
    ev = read(days)
    proven = seen_as_site(ev)
    per = collections.defaultdict(lambda: {"days": collections.Counter(), "secs": 0.0, "visits": 0, "hours": collections.Counter(), "site": False})
    active_days, last = set(), None
    for a, b in zip(ev, ev[1:] + [None]):
        if a.get("idle"):
            last = None
            continue
        name, is_site = site_of(a.get("app"), a.get("title"), proven)
        if not name or name in OWN or name == "other pages":
            last = None
            continue
        dur = (b["t"] - a["t"]) if b else 30
        dur = 30 if dur > GAP else max(0, dur)
        t = dt.datetime.fromtimestamp(a["t"])
        day = (t - dt.timedelta(hours=5)).date().isoformat()
        active_days.add(day)
        p = per[name]
        p["site"] = is_site
        p["secs"] += dur
        if name != last:                                   # (a new look at it, not a change of page inside it)
            p["visits"] += 1
            p["days"][day] += 1
            p["hours"][t.hour] += 1
        last = name
    n_days = max(1, len(active_days))
    cover = covered()
    out = []
    for name, p in per.items():
        d = len(p["days"])
        if d < max(3, round(0.5 * n_days)):
            continue
        visits_day, mins_day = p["visits"] / d, p["secs"] / 60 / d
        per_visit = p["secs"] / 60 / max(1, p["visits"])
        workplace = (not p["site"] and name in WORKPLACES) or mins_day >= 90
        # looked at for its state: often, and briefly each time
        checked = not workplace and visits_day >= 3 and per_visit <= 6
        hour = p["hours"].most_common(1)[0][0]
        w = {x for x in re.findall(r"[a-z]{3,}", name.lower())}
        cov = list(dict.fromkeys(n for n, ws in cover if w & ws or any(x.rstrip("s") in ws for x in w)))
        out.append({"name": name if p["site"] else nice(name), "site": p["site"], "days": d, "of_days": n_days, "visits_a_day": round(visits_day, 1), "minutes_a_day": round(mins_day), "minutes_a_visit": round(per_visit, 1),
                    "mostly_at": hour, "kind": "workplace" if workplace else "checked" if checked else "used", "covered_by": cov[:3]})
    out.sort(key=lambda h: ({"checked": 0, "used": 1, "workplace": 2}[h["kind"]], bool(h["covered_by"]), -h["minutes_a_day"]))
    return out, n_days


def main(a):
    days = int(a[a.index("--days") + 1]) if "--days" in a and a.index("--days") + 1 < len(a) and a[a.index("--days") + 1].isdigit() else 21
    hs, n = handwork(days)
    if "--json" in a:
        print(json.dumps({"days_used": n, "handwork": hs}, ensure_ascii=False)); return 0
    cand = [h for h in hs if h["kind"] == "checked"]
    if not hs:
        print(f"Nothing comes back on most days yet ({n} days of record)."); return 0
    print(f"What they come back to on most of {n} days at the PC (sites and programs only, never a page):")
    for h in hs[:20]:
        what = {"checked": "LOOKED AT FOR ITS STATE (you could look for them and tell them only what changed)", "used": "used", "workplace": "where they work (theirs)"}[h["kind"]]
        cov = f"already covered by: {', '.join(h['covered_by'])}" if h["covered_by"] else "nothing of yours covers it" if h["kind"] == "checked" else ""
        print(f"- {h['name']}{' (site)' if h['site'] else ''}: {h['days']} of {h['of_days']} days, {h['visits_a_day']} times a day, {h['minutes_a_day']} min a day ({h['minutes_a_visit']} min a look), mostly around {h['mostly_at']}h. {what}" + (f"; {cov}" if cov else "") + ".")
    if cand:
        top = next((h for h in cand if not h["covered_by"]), cand[0])
        print(f"The biggest thing still checked by hand: {top['name']}, about {top['minutes_a_day']} minutes a day in {top['visits_a_day']} looks.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
