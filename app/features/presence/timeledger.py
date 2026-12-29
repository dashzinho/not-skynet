"""The score Assistant is kept to: time given back. Once a week, and whenever they ask: about how much he took off
their hands, where their time at the PC still goes, and the one thing he proposes to take over next.

    timeledger.py [days=7]                a few lines to say, then the figures, and a page (time.html)
    timeledger.py log MINUTES "WHAT"      something he did that they would otherwise have done themselves (an errand
                                          run to the last click, a comparison, a form): about how long it would have
                                          taken them. Logged by the mind when it finishes one.
    timeledger.py json [days]             (the app)
    timeledger.py took "WHAT"             he took something over that they used to check by hand (a watch, a routine):
                                          how often they looked at it until now is kept, so that a week later the
                                          difference can be told. Logged by the mind when the watch is set up.
    timeledger.py --nudge                 (the app) once a week: the costliest thing they still check by hand,
                                          offered to be taken over; or, a week after a takeover, what it changed
    timeledger.py declined                (the app) they said no to that offer: not offered again for two months

What is counted, and how (estimates, said as "about", never as a measurement):
  - each look a routine took for them (state/logs/unattended.jsonl): the minutes the same look takes a person
    (an inbox 4, parcels 3, a round of the day 5, a basket or a price 4, a briefing 10, getting something ready 3)
  - what they asked and got at once, without opening anything (state/logs/meter.jsonl): a third of a minute each
  - what he typed for them (the log): at forty words a minute
  - what the mind logged (state/logs/time-saved.jsonl)
Where the time still goes comes from handwork.py (what they check by hand) and lifeweek.py (hours at the PC)."""
import collections, datetime as dt, html, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
LOG = P.data("time-saved.jsonl")
TAKEN = P.data("tracking", "takeovers.json")       # {"taken": [...], "declined": {name: day}, "offered": {"name", "day"}, "last": day}
WEEK, QUIET_DAYS, WORTH = 7, 60, 4                     # an offer a week at most; a no holds two months; under four minutes a day is not worth an offer
# minutes a person needs for the same look; the first match wins; 0: his own upkeep, nothing of theirs
LOOKS = ((r"self-?review|carry on missions|upkeep|tidy", 0), (r"brief", 10), (r"message watch|chat", 2), (r"inbox|mail", 4), (r"round|today", 5), (r"parcel|delivery|track", 3), (r"cart|basket|price|deal", 4),
         (r"goal|week", 5), (r"getting ready|ready:", 3), (r"", 3))
E = lambda s: html.escape(str(s), quote=True)


jsonl = P.read_jsonl      # (16 Dec 2026: the one reader, notskynet_paths.read_jsonl)


def look_minutes(name):
    for rx, m in LOOKS:
        if re.search(rx, str(name), re.I):
            return m
    return 3


def ledger(days=7):
    since = time.time() - days * 86400
    by = collections.OrderedDict()
    add = lambda what, mins, n=1: by.__setitem__(what, (by.get(what, (0, 0))[0] + mins, by.get(what, (0, 0))[1] + n)) if mins > 0 else None
    seen = {}
    for e in jsonl(P.data("unattended.jsonl"), since):
        name = str(e.get("name") or "")
        if abs(e.get("t", 0) - seen.get(name, -1e9)) < 180:       # (a finding kept and then sent to their phone is two lines of one look)
            continue
        seen[name] = e.get("t", 0)
        add(name, look_minutes(name))
    instant = sum(1 for e in jsonl(P.data("meter.jsonl"), since) if e.get("src") == "instant")
    add("Answered at once", instant / 3, instant)
    typed = 0
    try:
        import dayreport
        d = dt.date.today()
        for i in range(days):
            for ln in dayreport.day_lines((d - dt.timedelta(days=i)).isoformat()):
                m = re.match(r"dictation: typed (\d+)", ln[9:])
                if m:
                    typed += int(m.group(1))
    except Exception:
        pass
    add("Typed for you", typed / 200, 1 if typed else 0)             # 200 characters a minute, about forty words
    for e in jsonl(LOG, since):
        if isinstance(e.get("mins"), (int, float)):
            add(str(e.get("what") or "An errand")[:60], float(e["mins"]))
    return by


def leaks(days):
    out = {"hand": [], "week": ""}
    try:
        import handwork
        hs, n = handwork.handwork(max(days, 14))
        out["hand"] = [h for h in hs if h["kind"] == "checked" and not h["covered_by"]][:4]
    except Exception:
        pass
    try:
        import lifeweek
        w = lifeweek.week(days)
        if w:
            tot = sum(d["secs"] for d in w.values())
            out["week"] = f"{tot / 3600 / len(w):.1f} hours a day at the PC on {len(w)} days"
            out["hours"] = tot / 3600
    except Exception:
        pass
    return out


def taken():
    d = P.read_kept(TAKEN, {})
    d = d if isinstance(d, dict) else {}
    d["taken"] = [x for x in d.get("taken") or [] if isinstance(x, dict) and x.get("name")]
    d["declined"] = d.get("declined") if isinstance(d.get("declined"), dict) else {}
    return d


def by_hand(name, days):
    """How they look at it now: its line from handwork.py over the last days (None: it no longer comes back)."""
    try:
        import handwork
        hs, _ = handwork.handwork(days)
    except Exception:
        return None
    k = re.sub(r"[^a-z0-9]+", "", str(name).lower())
    return next((h for h in hs if re.sub(r"[^a-z0-9]+", "", h["name"].lower()) == k), None)


def today():
    s = os.environ.get("NOTSKYNET_NOW")
    return (dt.datetime.fromisoformat(s) if s else dt.datetime.now()).date()


def days_since(day):
    try:
        return (today() - dt.date.fromisoformat(str(day))).days
    except ValueError:
        return 10 ** 6


def nudge():
    """One sentence a week at most: what a takeover changed (a week after it), or the next thing worth taking over."""
    if (P.settings() or {}).get("offers") is False:
        return 0
    d = taken()
    for x in d["taken"]:
        if x.get("told") or days_since(x.get("day")) < WEEK:
            continue
        h = by_hand(x["name"], WEEK)
        now_v, was_v = (h["visits_a_day"] if h else 0), x.get("visits_a_day") or 0
        x["told"] = today().isoformat(); x["now_visits_a_day"] = now_v
        P.write_kept(TAKEN, d)
        if was_v and now_v <= 0.7 * was_v:
            print(f"Since I took over {x['name']} a week ago, you look at it {'hardly at all' if now_v < 0.5 else f'about {now_v:g} times a day'}, down from {was_v:g}.")
        elif was_v:
            print(f"A week after I took over {x['name']}, you still look at it about {now_v:g} times a day, as before. Tell me what I am missing there.")
        return 0
    if days_since(d.get("last") or "1970-01-01") < WEEK:
        return 0
    took = {re.sub(r"[^a-z0-9]+", "", x["name"].lower()) for x in d["taken"]}
    for h in leaks(14)["hand"]:
        k = re.sub(r"[^a-z0-9]+", "", h["name"].lower())
        if h["minutes_a_day"] < WORTH or k in took or days_since(d["declined"].get(h["name"]) or "1970-01-01") < QUIET_DAYS:
            continue
        print(f"You look at {h['name']} about {h['visits_a_day']:g} times a day, around {h['minutes_a_day']} minutes. Shall I watch it for you and tell you only what changes?")
        print(f"OFFER: Take over {h['name']} for me: watch it and tell me only what changes.")
        print("DECLINE: declined")
        d["offered"] = {"name": h["name"], "day": today().isoformat()}
        P.write_kept(TAKEN, d)
        return 0
    return 0


def span(mins):
    if mins < 90:
        return f"{int(round(mins))} minutes"
    h = mins / 60
    return f"{h:.0f} hours" if h >= 10 or abs(h - round(h)) < 0.15 else f"{h:.1f} hours"


def main(a):
    if a and a[0] == "--nudge":
        return nudge()
    if a and a[0] == "declined":                                 # a no to the offer last made
        d = taken()
        o = d.get("offered") if isinstance(d.get("offered"), dict) else {}
        if o.get("name"):
            d["declined"][o["name"]] = today().isoformat()
        d["last"] = today().isoformat(); d.pop("offered", None)
        P.write_kept(TAKEN, d)
        return 0
    if a and a[0] == "took":
        name = re.sub(r"\s+", " ", " ".join(a[1:])).strip()[:60]
        if not name:
            print('usage: timeledger.py took "WHAT" (the site or program, as handwork.py names it)'); return 2
        d = taken()
        h = by_hand(name, 14)
        name = h["name"] if h else name
        d["taken"] = [x for x in d["taken"] if x["name"].lower() != name.lower()] + [
            {"name": name, "day": today().isoformat(), "visits_a_day": h["visits_a_day"] if h else 0, "minutes_a_day": h["minutes_a_day"] if h else 0}]
        d["last"] = today().isoformat(); d.pop("offered", None)
        P.write_kept(TAKEN, d)
        print(f"Noted: {name} is yours to watch from today" + (f" (until now they looked at it about {h['visits_a_day']:g} times a day, {h['minutes_a_day']} minutes)." if h else " (they did not come back to it often enough to measure).")
              + " In a week you tell them what it changed.")
        return 0
    if a and a[0] == "log":
        try:
            mins = float(a[1])
            what = re.sub(r"\s+", " ", " ".join(a[2:])).strip()[:120]
            assert 0 < mins <= 600 and what
        except (IndexError, ValueError, AssertionError):
            print('usage: timeledger.py log MINUTES "what you did for them" (the time it would have taken them, at most 600)'); return 2
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time()), "mins": mins, "what": what}, ensure_ascii=False) + "\n")
        print(f"Logged: about {span(mins)} taken off their hands ({what}).")
        return 0
    as_json = bool(a and a[0] == "json")
    rest = a[1:] if as_json else a
    days = int(rest[0]) if rest and rest[0].isdigit() else 7
    by = ledger(days)
    total = sum(m for m, _ in by.values())
    lk = leaks(days)
    if as_json:
        print(json.dumps({"days": days, "minutes": round(total), "by": {k: [round(m), n] for k, (m, n) in by.items()}, "hand": lk["hand"], "week": lk["week"]}, ensure_ascii=False)); return 0
    top = sorted(by.items(), key=lambda kv: -kv[1][0])
    if total < 1:
        print(f"In the last {days} days I have not taken anything measurable off your hands yet.")
    else:
        print(f"In the last {days} days I took about {span(total)} off your hands: mostly " + ", ".join(f"{k.lower()} ({span(m)})" for k, (m, n) in top[:3]) + ". These are estimates.")
    hand = lk["hand"]
    if hand:
        h = hand[0]
        print(f"What you still check by hand most: {h['name']}, about {h['minutes_a_day']} minutes a day in {h['visits_a_day']} looks. I could watch it and tell you only what changes.")
    elif lk["week"]:
        print(f"You were {lk['week']}.")
    stat = lambda label, value, note="", tone="": f'<div class="stat" data-label="{E(label)}" data-value="{E(value)}"' + (f' data-note="{E(note)}"' if note else "") + (f' data-tone="{tone}"' if tone else "") + "></div>"
    hpage = [f"<h1>Time given back</h1><p class='muted'>The last {days} days. Estimates: what the same look or errand takes a person.</p>",
             '<div class="stats">' + stat("Taken off you", span(total), "about", "good" if total >= 30 else "") + stat("A day", span(total / days) if total else "0", "on average")
             + (stat("At the PC", f"{lk.get('hours', 0) / max(1, days):.1f} h", "a day") if lk.get("hours") else "")
             + stat("Still by hand", f"{sum(h['minutes_a_day'] for h in hand)} min" if hand else "nothing found", "a day, checked for its state", "warn" if hand else "good") + "</div>"]
    if top:
        hpage.append("<h2>What I did instead of you</h2><table><tr><th>What</th><th>Times</th><th>About</th></tr>" + "".join(
            f"<tr><td>{E(k)}</td><td class='num'>{n}</td><td class='num'>{E(span(m))}</td></tr>" for k, (m, n) in top[:12]) + "</table>")
    if hand:
        hpage.append("<h2>What you still check by hand</h2><table><tr><th>What</th><th>Days</th><th>Looks a day</th><th>Minutes a day</th></tr>" + "".join(
            f"<tr><td>{E(h['name'])}</td><td class='num'>{h['days']} of {h['of_days']}</td><td class='num'>{h['visits_a_day']}</td><td class='num'>{h['minutes_a_day']}</td></tr>" for h in hand) + "</table>"
            "<p class='muted'>Say \"take that over\" and I watch it for you and tell you only what changes.</p>")
    tk = taken()["taken"]
    if tk:
        hpage.append("<h2>What I took over</h2><table><tr><th>What</th><th>Since</th><th>Looks a day before</th><th>A week later</th></tr>" + "".join(
            f"<tr><td>{E(x['name'])}</td><td class='num'>{E(x.get('day') or '')}</td><td class='num'>{x.get('visits_a_day') or 0:g}</td><td class='num'>{(format(x['now_visits_a_day'], 'g') if 'now_visits_a_day' in x else 'not yet')}</td></tr>" for x in tk[-8:]) + "</table>")
    P.page("time.html", "".join(hpage))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
