"""How fast Assistant answers and what his work costs, from the meter (state/logs/meter.jsonl, one line per request, written
by engine/run/meter.js). No model.

    meter.py speed [days=7]     how long from their words to his first word: the middle, the slow tenth, how many were
                                answered at once without the mind, and where the wait goes (gathering what the
                                request needs, the mind, his voice)
    meter.py cost [days=7]      what each kind of work cost a day (dollars at list price where the harness says so,
                                otherwise tokens read): what they asked, each routine, what he started himself; and
                                the day's budget for unasked work
    meter.py json [days]        (the app, the nightly review)

A page each (speed.html, cost.html); the first lines printed are the ones to say."""
import collections, datetime as dt, html, json, statistics, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

E = lambda s: html.escape(str(s), quote=True)


def rows(days):
    return P.read_jsonl(P.data("meter.jsonl"), time.time() - days * 86400)


def day_of(t):
    return (dt.datetime.fromtimestamp(t) - dt.timedelta(hours=5)).date().isoformat()


def pct(xs, p):
    """The value that p of them are at or under (the ninth of ten, not the slowest one)."""
    import math
    xs = sorted(xs)
    return xs[max(0, math.ceil(p * len(xs)) - 1)] if xs else 0


def secs(ms):
    return f"{ms / 1000:.1f} seconds" if ms < 9500 else f"{ms / 1000:.0f} seconds"


def waited(r):
    """What they waited for an answer of the mind: to his voice where that was caught, else to the mind's first words."""
    v = r.get("said_ms") if isinstance(r.get("said_ms"), (int, float)) else r.get("first_ms")
    return v if r.get("src") == "asked" and isinstance(v, (int, float)) and 0 < v < 300000 else None


def speed(R):
    asked = [waited(r) for r in R if waited(r) is not None]
    inst = [r["first_ms"] for r in R if r.get("src") == "instant" and isinstance(r.get("first_ms"), (int, float))]
    parts = [r for r in R if waited(r) is not None and all(isinstance(r.get(k), (int, float)) for k in ("wait_ms", "mind_ms", "voice_ms"))]
    mid = lambda k: statistics.median(r[k] for r in parts) if len(parts) >= 3 else 0
    return {"asked": len(asked), "instant": len(inst), "median": statistics.median(asked) if asked else 0, "p90": pct(asked, 0.9), "instant_median": statistics.median(inst) if inst else 0,
            "slow": sum(1 for x in asked if x > 6000), "by_day": {d: statistics.median(v) for d, v in sorted(collections.defaultdict(list, _group(R)).items())},
            "parts": {"n": len(parts), "wait": mid("wait_ms"), "mind": mid("mind_ms"), "voice": mid("voice_ms")}}


def _group(R):
    g = collections.defaultdict(list)
    for r in R:
        if waited(r) is not None:
            g[day_of(r["t"])].append(waited(r))
    return g


def cost(R):
    """{source name: {"usd", "tokens", "n"}} and the per-day dollars of unasked work."""
    by, unasked = collections.OrderedDict(), collections.defaultdict(float)
    for r in R:
        src = r.get("src")
        if src == "instant":
            continue
        # (15 Dec 2026: a worker they asked for, and the small session that answers them sooner, mind/lane.js
        # (front: one of before 31 Dec 2026, in old rows), are work for what they asked; any other worker is unasked, and counts in the budget as
        # the app counts it: engine/run/meter.js, unaskedRow)
        theirs = src in ("asked", "front", "lane") or (src == "worker" and r.get("for") == "asked")
        name = "What you asked" if theirs else (r.get("name") or "Scheduled work") if src == "scheduled" else "Started by himself"
        b = by.setdefault(name, {"usd": 0.0, "tokens": 0, "n": 0, "has_usd": False})
        b["n"] += 0 if src in ("front", "lane") else 1          # (their turns are part of requests already counted)
        b["tokens"] += r.get("tokens") or 0
        if isinstance(r.get("usd"), (int, float)):
            b["usd"] += r["usd"]; b["has_usd"] = True
            if src in ("scheduled", "auto") or (src == "worker" and not theirs):
                unasked[day_of(r["t"])] += r["usd"]
    return by, dict(unasked)


def budget(unasked):
    s = (P.settings() or {}).get("dailyBudget")
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        return max(0.0, float(s)), ("set by you" if s > 0 else "no limit, as you set")
    # the same rule as the app enforces (engine/run/meter.js budgetOf): the last seven other days on record, four needed
    today = day_of(time.time())
    days = sorted(unasked[d] for d in sorted(d for d in unasked if d != today)[-7:])
    if len(days) < 4:
        return 0.0, "none yet (four days of record are needed)"
    return max(0.5, 1.5 * days[len(days) // 2]), "one and a half times a usual day"


def main(a):
    cmd = a[0] if a else "speed"
    days = int(a[1]) if len(a) > 1 and a[1].isdigit() else 7
    if cmd not in ("speed", "cost", "json"):
        print(__doc__); return 2
    R = rows(days)
    s = speed(R)
    by, unasked = cost(R)
    b, why = budget(cost(rows(400))[1])
    if cmd == "json":
        print(json.dumps({"days": days, "speed": s, "cost": by, "unasked_by_day": unasked, "budget": b}, ensure_ascii=False)); return 0
    stat = lambda label, value, note="", tone="": f'<div class="stat" data-label="{E(label)}" data-value="{E(value)}"' + (f' data-note="{E(note)}"' if note else "") + (f' data-tone="{tone}"' if tone else "") + "></div>"
    if cmd == "speed":
        if not s["asked"] and not s["instant"]:
            print("I have not timed any answers yet. Ask me again tomorrow."); return 0
        total = s["asked"] + s["instant"]
        line = f"In the last {days} days my first word came after {secs(s['median'])} in the middle case" if s["asked"] else f"In the last {days} days everything was answered at once"
        if s["asked"] >= 10:                                 # (with a handful of answers there is no "one in ten")
            line += f", and the slowest tenth took {secs(s['p90'])} or more"
        print(line + ".")
        print(f"{s['instant']} of {total} request{'s' if total != 1 else ''} I answered at once, without thinking." + (f" {s['slow']} took more than six seconds." if s["slow"] else ""))
        p = s["parts"]
        if p["n"] >= 3:
            names = {"wait": "gathering what the request needs", "mind": "thinking", "voice": "finding my voice"}
            worst = max(names, key=lambda k: p[k])
            print(f"Where the wait goes: {secs(p['wait'])} {names['wait']}, {secs(p['mind'])} {names['mind']}, {secs(p['voice'])} {names['voice']}. Most of it is {names[worst]}.")
        labels = ",".join(dt.date.fromisoformat(d).strftime("%a") for d in s["by_day"])
        P.page("speed.html", f"<h1>How fast I answer</h1><p class='muted'>The last {days} days: from your words being understood to my first word.</p>"
               '<div class="stats">' + stat("Middle case", f"{s['median'] / 1000:.1f} s", "", "good" if s["median"] < 3000 else "warn") + stat("Slow tenth", f"{s['p90'] / 1000:.1f} s", "", "warn" if s["p90"] > 8000 else "")
               + stat("At once", f"{round(100 * s['instant'] / total)}%", f"{s['instant']} of {total}") + stat("Over 6 s", s["slow"], "", "bad" if s["slow"] > total / 5 else "") + "</div>"
               + (f'<div class="chart" data-type="bar" data-unit="s" data-height="200" data-title="Where the wait goes (middle case)" data-labels="Gathering,Thinking,Voice" data-values="{p["wait"] / 1000:.1f},{p["mind"] / 1000:.1f},{p["voice"] / 1000:.1f}"></div>' if p["n"] >= 3 else "")
               + (f'<div class="chart" data-type="bar" data-unit="s" data-height="240" data-title="Middle case by day" data-labels="{labels}" data-values="{",".join(f"{v / 1000:.1f}" for v in s["by_day"].values())}"></div>' if s["by_day"] else ""))
        return 0
    if not by:
        print("Nothing has been metered yet. Ask me again tomorrow."); return 0
    has_usd = any(v["has_usd"] for v in by.values())
    tot = sum(v["usd"] for v in by.values())
    mine = sum(v["usd"] for k, v in by.items() if k != "What you asked")
    today = unasked.get(day_of(time.time()), 0.0)
    if has_usd:
        top = sorted(((k, v) for k, v in by.items() if k != "What you asked"), key=lambda kv: -kv[1]["usd"])
        print(f"In the last {days} days my work came to about {tot:.2f} dollars at list price: {tot - mine:.2f} for what you asked and {mine:.2f} for what I do unasked"
              + (f", most of it {top[0][0]} ({top[0][1]['usd']:.2f})" if top and top[0][1]["usd"] > 0 else "") + ".")
        print((f"Today's unasked work is at {today:.2f} of a budget of {b:.2f} dollars ({why})." if b else f"Unasked work has no daily budget: {why}."))
    else:
        tk = sum(v["tokens"] for v in by.values())
        print(f"In the last {days} days my work read about {tk / 1e6:.1f} million tokens. This harness does not report a price, so there is no budget in dollars.")
    P.page("cost.html", f"<h1>What my work costs</h1><p class='muted'>The last {days} days, at list price (a subscription is not billed this way: it is the measure of how much I use).</p>"
           '<div class="stats">' + stat("All of it", f"${tot:.2f}" if has_usd else f"{sum(v['tokens'] for v in by.values()) / 1e6:.1f}M tokens") + stat("Unasked", f"${mine:.2f}", "routines and what I start")
           + stat("Today, unasked", f"${today:.2f}", f"budget ${b:.2f}" if b else "no budget yet", "bad" if b and today >= b else "good") + "</div>"
           "<table><tr><th>What</th><th>Times</th><th>Dollars</th><th>A time</th><th>Tokens read</th></tr>" + "".join(
               f"<tr><td>{E(k)}</td><td class='num'>{v['n']}</td><td class='num'>{v['usd']:.2f}</td><td class='num'>{v['usd'] / max(1, v['n']):.2f}</td><td class='num'>{v['tokens'] / 1000:.0f}k</td></tr>"
               for k, v in sorted(by.items(), key=lambda kv: (-kv[1]["usd"], -kv[1]["tokens"]))) + "</table>")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
