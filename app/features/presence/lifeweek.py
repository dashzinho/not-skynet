"""How their week at the PC really went, from what Assistant already records (the activity log: which window was in
front, when, and when they were away). No model, nothing new recorded. For the weekly look at their goals: hours at
the PC a day, when the day started and ended, late nights, where the time went.

    lifeweek.py [days=7]        a few lines to say, then the figures, and a page (life-week.html)

It counts time with a window in front and input in the last minutes; a film or a game in full screen counts as that.
Titles are never shown, only the programs."""
import collections, datetime as dt, html, json, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

GAP = 900                 # an entry counts until the next one. The watcher writes on every change and at least every ten
                          # minutes: a longer silence means the PC was off or asleep, and counts as a minute
LATE = 0.5                # a day that ends after half past midnight is a late night
NICE = {"chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "code": "VS Code", "windowsterminal": "Terminal", "explorer": "File Explorer", "claude": "Claude",
        "whatsapp.root": "WhatsApp", "whatsapp": "WhatsApp", "spotify": "Spotify", "discord": "Discord", "excel": "Excel", "winword": "Word", "outlook": "Outlook", "teams": "Teams",
        "ms-teams": "Teams", "tradingview": "TradingView", "stremio": "Stremio", "steam": "Steam", "steamwebhelper": "Steam"}


def nice(app):
    a = str(app or "").lower().replace(".exe", "")
    return NICE.get(a) or (a[:1].upper() + a[1:] if a else "Other")


def read(days):
    # whole days: from five in the morning, so that "the last 7 days" is never eight
    start = dt.datetime.now() - dt.timedelta(hours=5)
    since, out = (dt.datetime.combine(start.date(), dt.time(5)) - dt.timedelta(days=days - 1)).timestamp(), []
    try:
        with open(P.data("activity.jsonl"), encoding="utf-8", errors="replace") as f:
            for ln in f:
                try:
                    e = json.loads(ln)
                except ValueError:
                    continue
                if e.get("t", 0) >= since:
                    out.append(e)
    except OSError:
        pass
    return out


def week(days=7):
    ev = read(days)
    per_day = collections.defaultdict(lambda: {"secs": 0.0, "first": None, "last": None, "apps": collections.Counter(), "full": 0.0})
    last_input = 0
    for a, b in zip(ev, ev[1:] + [None]):
        if not a.get("idle"):
            last_input = a["t"]
        # no input, but a film in full screen: that is still time at the PC, for three hours. After that nobody is
        # watching (2 Dec 2026 review: a film left on overnight made "a long day" and "a short night" of an ordinary one)
        if a.get("idle") and (not a.get("fs") or a["t"] - last_input > 3 * 3600):
            continue
        dur = (b["t"] - a["t"]) if b else 60
        if dur > GAP:
            dur = 60
        elif b and b.get("idle") and not a.get("idle"):
            dur -= 180                               # "idle" is noticed three minutes after the last key
        if dur <= 0:
            continue
        t = dt.datetime.fromtimestamp(a["t"])
        # a night that runs past midnight belongs to the day it started on (until five in the morning)
        day = (t - dt.timedelta(hours=5)).date().isoformat()
        d = per_day[day]
        d["secs"] += dur
        d["first"] = d["first"] or t
        d["last"] = t + dt.timedelta(seconds=dur)
        d["apps"][nice(a.get("app"))] += dur
        if a.get("fs"):
            d["full"] += dur
    return dict(sorted(per_day.items()))


def hm(t):
    return t.strftime("%H:%M") if t else "-"


def main(a):
    days = int(a[0]) if a and a[0].isdigit() else 7
    w = week(days)
    if not w:
        print("There is no record of this week at the PC yet."); return 0
    n = len(w)
    total = sum(d["secs"] for d in w.values())
    apps = collections.Counter()
    for d in w.values():
        apps.update(d["apps"])
    late = [k for k, d in w.items() if d["last"] and d["last"].date().isoformat() > k and (d["last"].hour + d["last"].minute / 60) >= LATE]
    today = (dt.datetime.now() - dt.timedelta(hours=5)).date().isoformat()          # (today has not ended yet)
    ends = [((d["last"].hour + 24 if d["last"].date().isoformat() > k else d["last"].hour) * 60 + d["last"].minute) for k, d in w.items() if d["last"] and (k != today or len(w) == 1)]
    avg_end = sum(ends) / len(ends) if ends else 0
    top = apps.most_common(4)
    full = sum(d["full"] for d in w.values())
    print(f"The last {days} days (while I was running): at the PC on {n} of them, about {total / 3600 / n:.1f} hours a day when you were ({total / 3600:.0f} hours in all).")
    print(f"Most of it in {', '.join(f'{k} ({v / 3600:.0f} h)' for k, v in top[:3])}." + (f" {full / 3600:.0f} hours in full screen (games, films)." if full >= 3600 else ""))
    print(f"Your day at the PC ends around {int(avg_end // 60) % 24:02d}:{int(avg_end % 60):02d} on average" + (f", and {len(late)} night{'s' if len(late) != 1 else ''} went past half past midnight." if late else "."))
    E = lambda s: html.escape(str(s))
    labels = ",".join(dt.date.fromisoformat(k).strftime("%a") for k in w)
    h = [f"<h1>Your week at the PC</h1><p class='muted'>The last {days} days, from what I see of the window in front. Programs only, never what was in them.</p>",
         '<div class="stats">'
         + f'<div class="stat" data-label="Hours a day" data-value="{total / 3600 / n:.1f}" data-note="on {n} days"></div>'
         + f'<div class="stat" data-label="Day ends" data-value="{int(avg_end // 60) % 24:02d}:{int(avg_end % 60):02d}" data-note="on average"></div>'
         + f'<div class="stat" data-label="Late nights" data-value="{len(late)}" data-note="past 00:30" data-tone="{"warn" if len(late) >= 3 else "good"}"></div>'
         + f'<div class="stat" data-label="Full screen" data-value="{full / 3600:.0f} h" data-note="games, films"></div></div>',
         f'<div class="chart" data-type="bar" data-unit="h" data-height="260" data-title="Hours at the PC" data-labels="{labels}" data-values="{",".join(f"{d["secs"] / 3600:.1f}" for d in w.values())}" data-avg="true"></div>',
         "<table><tr><th>Day</th><th>From</th><th>Until</th><th>Hours</th><th>Mostly</th></tr>" + "".join(
             f"<tr><td>{E(dt.date.fromisoformat(k).strftime('%a %d'))}</td><td class='num'>{hm(d['first'])}</td><td class='num'>{hm(d['last'])}</td><td class='num'>{d['secs'] / 3600:.1f}</td>"
             f"<td>{E(', '.join(x for x, _ in d['apps'].most_common(2)))}</td></tr>" for k, d in w.items()) + "</table>",
         "<h2>Where the time went</h2><table>" + "".join(f"<tr><td>{E(k)}</td><td class='num'>{v / 3600:.1f} h</td></tr>" for k, v in apps.most_common(8)) + "</table>"]
    P.page("life-week.html", "".join(h))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
