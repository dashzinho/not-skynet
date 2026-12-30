"""Deadlines and appointments Assistant nudges about out loud (the server checks deadlines.json every minute).
  nudge.py add "Dentist" --at "2026-11-20 15:00" [--lead 60,10]    minutes before to nudge (default 60,10)
  nudge.py add "Hand in report" --in 3h|2d|45m        --at also takes 17:30 and 5pm (a time already past is tomorrow's)
  nudge.py list | clear
Use it to copy calendar events and deadlines into Assistant. A value it cannot read is answered with one line, and nothing is set."""
import sys, datetime as dt
import timedlist                # (16 Dec 2026: the reader of a time and the keeper of the list are remind.py's too)
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
F = P.data("deadlines.json")
USAGE = 'nudge.py add "text" --at "YYYY-MM-DD HH:MM"|17:30|5pm  or  --in 3h|2d|45m  [--lead 60,10]   |   list   |   clear'
T = timedlist.of(F, USAGE); load, save, no = T.load, T.save, T.no
a = sys.argv[1:]
if not a or a[0] not in ("add", "list", "clear"): print(__doc__); sys.exit(0)
L = load()
if a[0] == "list":
    for x in L: print(dt.datetime.fromtimestamp(x["due"]).strftime("%a %d %b %H:%M"), x["text"])
    if not L: print("nothing scheduled")
elif a[0] == "clear": save([]); print("cleared")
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
    if same and "--lead" in a: same["lead"] = lead; save(L)
    if not same: L.append({"text": a[1], "due": due, "lead": lead, "fired": []}); save(L)
    print("already set:" if same else "added:", a[1], dt.datetime.fromtimestamp(due).strftime("%a %d %b %H:%M"))
