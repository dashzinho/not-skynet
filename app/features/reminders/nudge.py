"""Deadlines and appointments Assistant nudges about out loud (the server checks deadlines.json every minute).
  nudge.py add "Dentist" --at "2026-11-20 15:00" [--lead 60,10]    minutes before to nudge (default 60,10)
  nudge.py add "Hand in report" --in 3h|2d|45m        --at also takes 17:30 and 5pm (a time already past is tomorrow's)
  nudge.py remove "text" [--at 15:00] (which one, when two say the same; done "text" is the same): nothing more is said of it, also not
      by the calendar at that hour, and what stands only in the calendar can be named too; its entry stays where it is
      nudge.py move "text" --by 30m|-1d (later, sooner)
  nudge.py list | clear
Use it for a plan with a time that they tell you, and for deadlines. What stands in their calendar is announced by itself and moved there. A value it cannot read is answered with one line, and nothing is set."""
import re, sys, time, datetime as dt
import timedlist                # (16 Dec 2026: the reader of a time and the keeper of the list are remind.py's too)
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
F = P.data("deadlines.json")
USAGE = 'nudge.py add "text" --at "YYYY-MM-DD HH:MM"|17:30|5pm  or  --in 3h|2d|45m  [--lead 60,10]   |   remove "text"   |   move "text" --by 30m|-1d   |   list   |   clear'
T = timedlist.of(F, USAGE); load, save, no = T.load, T.save, T.no
def beside(text, due):
    """What else they have within two hours of it: seen when it is set, not when it is too late."""
    try:
        cal = T.calendar()
        l = [x for x in cal.ahead(cal.now(), dt.datetime.fromtimestamp(due + 7200)) if x["at"] >= due - 7200 and x["kind"] != "reminder" and not cal.same(x, {"at": due, "text": text})]
    except Exception: return
    if l: print("Near it: " + "; ".join(f'{T.said(x["at"])} {x["text"]}' + (" (in their calendar)" if x["kind"] == "calendar" else "") for x in l[:5]) + ". If the two get in each other's way, say so. What they decide goes in here at once: the one that gives way is moved or removed.")
def announced(lead, due):
    """The warnings of something set now: one whose time is past already would only say back what they have just said. With none left, one
    halfway ("half": it goes when the plan is moved). {lead, fired}, and what to say of it"""
    left = (due - time.time()) / 60
    past = [l for l in lead if l >= left]
    half = [int(left / 2)] if len(past) == len(lead) and left >= 4 else []
    lead = lead + half
    if past: print(f'Too late for the warning {mins(past)} minutes before; ' + (f'it comes {mins(l for l in lead if l not in past)} minutes before.' if len(past) < len(lead) else "there is none."))
    return {"lead": lead, "fired": past, **({"half": half[0]} if half else {})}
mins = lambda l: ", ".join(str(n) for n in sorted(l, reverse=True))
a = sys.argv[1:]
if a and a[0] == "done": a[0] = "remove"
if not a or a[0] not in ("add", "remove", "move", "list", "clear"): print(__doc__); sys.exit(0)
L = load()
if a[0] == "list":
    for x in L: print(dt.datetime.fromtimestamp(x["due"]).strftime("%a %d %b %H:%M"), x["text"], f'(warned {mins(x.get("lead") or [60, 10])} minutes before' + (f'; said, or past when it was set: {mins(x["fired"])})' if x.get("fired") else ")"))
    if not L: print("nothing scheduled")
elif a[0] == "clear": save([]); print("cleared")
elif a[0] in ("remove", "move"):
    by = T.by(a, days=True) if a[0] == "move" else None
    theirs = lambda x: isinstance(x, dict) and x.get("src") == "agenda"
    own = [x for x in L if isinstance(x, dict) and not theirs(x)]
    if by is None:
        # (what only the calendar says: a call was off, and its warning came all the same, for it could not be taken out here)
        q = " ".join(a[1:a.index("--at")] if "--at" in a else a[1:]).strip().lower()
        named = lambda l: any(re.search(rf"(?<!\w){re.escape(q)}(?!\w)", str(x.get("text", "")).lower()) for x in l)
        if q and not named(own):
            cal, seen = T.calendar(), {(x.get("text"), int(x.get("due") or 0)) for x in L if theirs(x)}
            more = [x for x in L if theirs(x) and x.get("due", 0) > time.time()] + [{"text": x["text"], "due": x["at"], "src": "agenda"} for x in cal.ahead(cal.now(), cal.now() + dt.timedelta(days=9))
                                                                                    if x["kind"] == "calendar" and (x["text"], int(x["at"])) not in seen]
            if named(more): own = more
    hit = T.pick(own, a, "removed" if by is None else "moved", "plan",
                 lambda q: " That one is in their calendar: change it there, then agenda.py refresh --now." if any(theirs(x) and q in str(x.get("text", "")).lower() for x in L) else "")
    if by is None:
        # (in their calendar too: it stays there, and that is not announced in its place at the next reading, presence/agenda.py sync_deadlines)
        there = [x["cal"] for x in hit if x.get("cal") and x["cal"][2] > time.time()] + [["", x["text"], x["due"]] for x in hit if theirs(x)]
        save([x for x in L if not any(x is h for h in hit)] + [{"text": c[1], "due": c[2], "lead": [15], "fired": [15], "src": "agenda", "off": True} for c in there])
        print("removed: " + "; ".join(f'{T.said(x["due"])} {x["text"]}' for x in hit) + (" (it still stands in their calendar, and nothing is said of it)" if there else ""))
        T.also([x for x in hit if x["due"] > time.time()])
    else:
        due = T.shifted(hit[0]["due"], by)
        half = [x.pop("half", None) for x in hit][0]
        print("moved:", hit[0]["text"], "is now", T.said(due)); new = announced([l for l in hit[0].get("lead") or [60, 10] if l != half], due)      # (announced anew, for the new time)
        save([{**x, "due": due, **new} if any(x is h for h in hit) else x for x in L]); beside(hit[0]["text"], due)
else:
    if len(a) < 2 or a[1].startswith("--") or not a[1].strip(): no("what it is comes first")
    if "--in" in a: due = T.when_in(T.value(a, "--in"), days=True)
    elif "--at" in a: due = T.when_at(T.value(a, "--at"))
    else: no("it needs --at or --in")
    lead = [60, 10]
    if "--lead" in a:
        try: lead = [int(x) for x in T.value(a, "--lead").split(",")]
        except ValueError: no('--lead takes minutes before, with commas (60,10)')
    # (both rounds of a day may arm the same thing: once is enough. Asked with other minutes, those count from now on)
    # (never the calendar's own entry: features/presence/agenda.py writes that anew, with its own minutes)
    same = next((x for x in L if isinstance(x, dict) and x.get("src") != "agenda" and str(x.get("text", "")).strip().lower() == a[1].strip().lower() and abs((x.get("due") or 0) - due) < 60), None)
    print("already set:" if same else "added:", a[1], dt.datetime.fromtimestamp(due).strftime("%a %d %b %H:%M"))
    if same and "--lead" in a: same.pop("half", None); same.update(announced(lead, due)); save(L)
    if not same: L.append({"text": a[1], "due": due, **announced(lead, due)}); save(L)
    beside(a[1], due)
