"""One football match as one line that changes only at kick-off, at a goal and at full time: the watch kind "match"
(watch.py add "NAME" match LEAGUE HOME AWAY [YYYYMMDD], e.g. match eng.1 "Fulham" "Burnley").
HOME and AWAY are how they are said; each must be part of the feed's name for that side (accents do not matter, nor which
of the two is named first).
- What was last told of the match is kept in state/match: the line names what changed, and a score that goes down (a goal
  ruled out, or a feed that is behind) is believed only when it is read twice running.
- Nothing is fetched between the first look and ten minutes before kick-off, nor after full time.
- It could not look (offline, no such match): the reason, and exit code 1, which a watch never takes for a change."""
import datetime as dt, os, re, sys, time, unicodedata
import notskynet_paths as P  # noqa: E402

EARLY = 10 * 60
AHEAD = 60 * 3600         # a watch lasts three days: a match further off would outlast it
ORDER = {"pre": 0, "in": 1, "post": 2}


def num(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return 0


def plain(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip() or str(s).lower().strip()


def matches(code, day):
    """The matches of a league on a day; one that cannot be read is left out."""
    data = P.fetch(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={day}&limit=300", as_json=True)
    out = []
    for e in data["events"]:
        try:
            side = {x["homeAway"]: x for x in e["competitions"][0]["competitors"]}
            st, h, a = e["status"]["type"], side["home"], side["away"]
            out.append({"home": h["team"]["displayName"], "away": a["team"]["displayName"], "score": [num(h.get("score")), num(a.get("score"))],
                        "state": st["state"], "status": str(st.get("shortDetail") or ""), "won": 0 if h.get("winner") else 1 if a.get("winner") else None,
                        "at": dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")).timestamp()})
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return out


def find(code, home, away, days):
    """(the match, its day), one that is not over first. LookupError with the reason when there is none."""
    h, a, over, others = plain(home), plain(away), None, []
    for day in days:
        for m in matches(code, day):
            x, y = plain(m["home"]), plain(m["away"])
            if h in y and a in x and not (h in x and a in y):             # (they named the away side first)
                m["score"].reverse()
                m["won"] = None if m["won"] is None else 1 - m["won"]
            elif not (h in x and a in y):
                others.append(f"{m['home']} v {m['away']}")
                continue
            if m["state"] != "post":
                return m, day
            over = over or (m, day)
    if over:
        return over
    raise LookupError(f"no {home} against {away} in {code}" + (f", only {', '.join(others[:6])}" if others else " on that day"))


def step(s, m, home, away):
    """What was told, and what the feed says now -> what to tell."""
    first, s["seen"], s["at"] = not s["seen"], True, m["at"]
    phase, was, now = m["state"], s["score"], m["score"]
    if ORDER.get(phase, 0) < ORDER[s["phase"]] or phase not in ("in", "post"):
        return s
    if phase == s["phase"] and was == now:
        s["doubt"] = None
        return s
    lower = now[0] < was[0] or now[1] < was[1]
    if lower and s["doubt"] != now:
        s["doubt"] = now
        return s
    score = f"{home} {now[0]}, {away} {now[1]}."
    if phase == "post" and re.search(r"postpon|abandon|cancel|suspend", m["status"], re.I):
        line = f"{home} against {away}: {m['status'].lower()}, so no full time."       # (the words that end the watch are in it)
    elif phase == "post":
        line = f"Full time: {score}" + (f" {(home, away)[m['won']]} won on penalties." if m["won"] is not None and re.search(r"\bpen", m["status"], re.I) else "")
    elif first or s["phase"] == "pre":
        line = f"Under way: {score}" if first or now != [0, 0] else f"Kick-off: {home} against {away}."
    elif lower:
        line = f"Score corrected: {score}"
    else:
        h, a = now[0] - was[0], now[1] - was[1]
        line = f"Goals at both ends: {score}" if h and a else f"Goal{'s' if h + a > 1 else ''} for {home if h else away}: {score}"
    s.update(phase=phase, score=now, doubt=None, line=line)
    return s


def main(a):
    if len(a) not in (3, 4) or not all(a) or not re.fullmatch(r"[\w.-]+", a[0]) or (len(a) == 4 and not re.fullmatch(r"\d{8}", a[3])):
        print("it takes LEAGUE HOME AWAY [YYYYMMDD], such as eng.1 \"Fulham\" \"Burnley\""); return 1
    code, home, away = a[:3]
    path = P.data("match", re.sub(r"\W+", "-", " ".join([*a[3:], code, plain(home), plain(away)])) + ".json")
    s = P.read_kept(path, {})
    if not s or time.time() > s["at"] + 86400:               # (without a day: the same two met before)
        s = {"phase": "pre", "score": [0, 0], "line": f"{home} against {away}: not started.", "seen": False, "doubt": None, "at": 0}
    if s["phase"] != "post" and time.time() >= s["at"] - EARLY:
        # the day is kept with the match: it may go on after midnight, and the feed's day is not everybody's
        days = a[3:] or ([s["day"]] if s.get("day") else [(dt.date.today() + dt.timedelta(days=n)).strftime("%Y%m%d") for n in (0, -1, 1)])
        try:
            m, s["day"] = find(code, home, away, days)
        except LookupError as e:
            print(e); return 1
        except Exception as e:
            print(f"the scores of {code} could not be read ({type(e).__name__})"); return 1
        if not s["seen"] and m["at"] - time.time() > AHEAD:
            print(f"that match is on {dt.datetime.fromtimestamp(m['at']):%d %B}, too far off: ask again when it is two days away"); return 1
        s = step(s, m, home, away)
        P.write_kept(path, s)
        for f in os.listdir(os.path.dirname(path)):          # (matches long over)
            f = os.path.join(os.path.dirname(path), f)
            if time.time() - os.path.getmtime(f) > 7 * 86400:
                os.remove(f)
    print(s["line"])
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
