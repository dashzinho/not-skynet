"""Reminders Assistant speaks aloud on time.
  remind.py add "text" --in 20m|2h|45s     remind.py add "text" --at 17:30|5pm|"2026-12-24 09:00"
  --anyone: anybody may hear it (the oven, the bins). Without it, and with somebody else in the room, only that there is one is said
  a repeating one: --at 10:00 --every mon|mon,thu|daily|weekdays|weekends
  remind.py done "text" [--at 22:00] (which one, when two say the same): done or not needed this time; one that repeats comes back the next time
      (one that was just said has moved on already and stays as it is; to leave out the next one too, name its day: --at "2026-12-24 09:00")
  remind.py list      remind.py remove "text" [--at 22:00] (one that repeats: --all, gone for good)      remind.py clear
  remind.py move "text" --by 1m|-5m (later, sooner)
--at 17:30 is the 24-hour clock (5:30 is half past five in the morning); a time already past today is tomorrow's, and
the answer says so. Anything it cannot read is answered with one line saying what it takes, and nothing is set."""
import datetime as dt, json, re, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import timedlist
F = P.data("reminders.json")
USAGE = 'remind.py add "text" --in 20m|2h|45s  or  --at 17:30|5pm|"YYYY-MM-DD HH:MM"  [--every mon,thu|daily|weekdays|weekends] [--anyone]   |   list   |   done "text"   |   remove "text" [--all]   |   move "text" --by 1m|-5m   |   clear'
T = timedlist.of(F, USAGE); load, save, no, when_in, when_at, said, value = T.load, T.save, T.no, T.when_in, T.when_at, T.said, T.value
often = lambda r: ", and every " + ("day" if len(r["every"]) == 7 else ", ".join(r["every"])) if r.get("every") else ""
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
PLAN = P.data("schedule.json")
def after(r):
    """when a repeating one comes next, this time left out (as nextOf in reminders.js counts it, once it was said)"""
    d = dt.datetime.fromtimestamp(r.get("from") or r["due"]); h, m = r.get("clock") or (d.hour, d.minute)
    while True:
        d = (d + dt.timedelta(days=1)).replace(hour=h, minute=m)
        if d.timestamp() > time.time() and DAYS[d.weekday()] in r["every"]: return d.timestamp()
def planned():
    """the entries of the schedule that are on, and not past: some of them remind too"""
    try:
        with open(PLAN, encoding="utf-8-sig") as f: v = json.load(f)
        return [f'{e["name"]} ({e.get("on") or e.get("days") or "daily"} {e["at"] if isinstance(e["at"], str) else ", ".join(e["at"])})' for e in v
                if e.get("name") and e.get("at") and not e.get("off") and str(e.get("on") or "9") >= str(dt.date.today())]
    except FileNotFoundError: return []
    except (OSError, ValueError, TypeError, AttributeError): return ["it cannot be read just now"]
a = sys.argv[1:]
if not a: print(__doc__); sys.exit(0)
if a[0] == "--remove": a[0] = "remove"
if a[0] == "add":
    if len(a) < 2 or a[1].startswith("--") or not a[1].strip(): no("what to remind of comes first")
    text = a[1]
    if "--in" in a: due = when_in(value(a, "--in"))
    elif "--at" in a: due = when_at(value(a, "--at"))
    else: no("it needs --in or --at")
    new = {"due": due, "text": text, **({"anyone": True} if "--anyone" in a else {})}
    if "--every" in a:
        # (it comes back by itself: features/reminders/reminders.js moves it on to the next of its days once it is said)
        v = value(a, "--every").strip().lower().replace(" ", "")
        days = {"daily": DAYS, "day": DAYS, "weekdays": DAYS[:5], "weekends": DAYS[5:]}.get(v) or [x[:3] if re.fullmatch(r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?", x) else x for x in v.split(",")]
        if "--in" in a or not re.fullmatch(r"\s*\d{1,2}(?:[:.]\d\d)?\s*(?:[ap]\.?m\.?)?\s*", value(a, "--at").lower()) or not set(days) <= set(DAYS):
            no(f'--every takes days (mon,thu), daily, weekdays or weekends, with a time in --at (10:00), not "{v}"')
        new["every"] = [x for x in DAYS if x in days]
        d = dt.datetime.fromtimestamp(due)
        while DAYS[d.weekday()] not in days or d.timestamp() < dt.datetime.now().timestamp(): d += dt.timedelta(days=1)
        new["due"] = due = d.timestamp(); new["clock"] = [d.hour, d.minute]
    r = load(); r.append(new); save(r)
    # (asked for as a length, said back as one: a quarter of an hour was answered with a time on the clock)
    print("set for", f'{T.lasts(due - time.time())} from now ({said(due)}): say the length, not the clock' if "--in" in a else said(due) + often(new))
    if "--anyone" not in a: print("(With somebody else in the room it is said without its words. One that anybody may hear, like the oven: --anyone, from the next one on. Nothing to do or say now.)", file=sys.stderr)
elif a[0] == "list":
    for r in load(): print(said(r["due"]), r["text"] + often(r) + (f', in {T.lasts(r["due"] - time.time())}' if 0 < r["due"] - time.time() < 3600 else ""))
    if planned(): print("And on the schedule (" + PLAN + "; changed there), reminders among it: " + "; ".join(planned()))
    # (one they called by a name none of these has was taken for another, and that one was removed)
    if load(): print("(Remove or move only one that their words name. None does: change nothing, and say which ones there are.)")
    # (one that had been said was taken for lost, and set again)
    print("(One that is not here has been said or was removed: never set it again unasked.)")
elif a[0] in ("done", "remove", "move"):
    by = T.by(a) if a[0] == "move" else None
    gone = "--all" in a; a = [x for x in a if x != "--all"]; named = "--at" in a and "-" in value(a, "--at")
    r = load()
    hit = T.pick(r, a, {"done": "taken off", "remove": "removed", "move": "moved"}[a[0]], "reminder", lambda q: " On the schedule (" + PLAN + "; changed there): " + "; ".join(on) if (on := [x for x in planned() if q in x.lower()]) else "")
    if by is not None:
        due = T.shifted(max(hit[0]["due"], time.time()) if by > 0 else hit[0]["due"], by)      # (one that waits to be said: from now)
        save([{**x, "due": due, **({"from": x.get("from") or x["due"]} if x.get("every") else {})} if any(x is h for h in hit) else x for x in r])      # (a repeating one keeps its "clock" and its day: only this once)
        print(f'moved: {hit[0]["text"]}, now in {T.lasts(due - time.time())} ({said(due)})'); sys.exit(0)
    often_ = [x for x in hit if x.get("every")]
    # (one that repeats moves on the moment it is said, so "done, I took it" after it took off the next one, and a day of the pill was
    # missed. Once too often does no harm: one said or taken off in the last sixteen hours stays, unless the day of the next is named; its
    # hour alone may be that of the one just said)
    if often_ and a[0] == "done" and not named and (next_ := often_[0]["due"]) > time.time() and time.time() - (often_[0].get("said") or 0) < 16 * 3600:
        print(f'Nothing changed, and nothing had to be if they mean the last one: {often_[0]["text"]} has been said or taken off already and comes next {said(next_)}{often(often_[0])}. If they mean that next one is not needed: done "{often_[0]["text"]}" --at "{dt.datetime.fromtimestamp(next_):%Y-%m-%d %H:%M}"'); sys.exit(0)
    if often_ and a[0] == "done":
        save([{**{k: v for k, v in x.items() if k != "from"}, "due": after(x), "said": time.time()} if any(x is h for h in often_) else x for x in r])
        print("done for this time: " + "; ".join(f'{x["text"]}, next {said(after(x))}{often(x)}' for x in often_)); sys.exit(0)
    if often_ and not gone:
        print("Nothing removed: " + "; ".join(x["text"] + often(x) for x in often_) + '. Done or not needed this time: done "text". Never again: remove "text" --all'); sys.exit(1)
    save([x for x in r if not any(x is h for h in hit)])
    print("removed: " + "; ".join(f'{said(x["due"])} {x["text"]}' for x in hit))
    if a[0] == "remove": T.also([x for x in hit if x["due"] > time.time() and not x.get("every")])
elif a[0] == "clear": save([])
else: no(f'"{a[0]}" is not something it does')
