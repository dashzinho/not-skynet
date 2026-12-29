"""Reminders Assistant speaks aloud on time.
  remind.py add "text" --in 20m|2h|45s     remind.py add "text" --at 17:30|5pm|"2026-12-24 09:00"
  remind.py list      remind.py remove "text"      remind.py clear
--at 17:30 is the 24-hour clock (5:30 is half past five in the morning); a time already past today is tomorrow's, and
the answer says so. Anything it cannot read is answered with one line saying what it takes, and nothing is set."""
import re, sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import timedlist
F = P.data("reminders.json")
USAGE = 'remind.py add "text" --in 20m|2h|45s  or  --at 17:30|5pm|"YYYY-MM-DD HH:MM"   |   list   |   remove "text"   |   clear'
T = timedlist.of(F, USAGE); load, save, no, when_in, when_at, said, value = T.load, T.save, T.no, T.when_in, T.when_at, T.said, T.value
a = sys.argv[1:]
if not a: print(__doc__); sys.exit(0)
if a[0] == "--remove": a[0] = "remove"
if a[0] == "add":
    if len(a) < 2 or a[1].startswith("--") or not a[1].strip(): no("what to remind of comes first")
    text = a[1]
    if "--in" in a: due = when_in(value(a, "--in"))
    elif "--at" in a: due = when_at(value(a, "--at"))
    else: no("it needs --in or --at")
    r = load(); r.append({"due": due, "text": text}); save(r)
    print("set for", said(due))
elif a[0] == "list":
    for r in load(): print(said(r["due"]), r["text"])
elif a[0] == "remove":
    # by its words (the list has no numbers): the one called exactly that, else the only one that has them as whole words ("tea" is not
    # in "call the team"); one that only comes near is named, not removed
    q = " ".join(a[1:]).strip().lower()
    if not q: no("say which one, by its words")
    r = load()
    hit = [x for x in r if str(x.get("text", "")).strip().lower() == q] or [x for x in r if re.search(rf"(?<!\w){re.escape(q)}(?!\w)", str(x.get("text", "")).lower())]
    if not hit:
        near = [f'{said(x["due"])} {x["text"]}' for x in r if q in str(x.get("text", "")).lower()][:5]
        print(f'No reminder with "{q}"' + (", none removed. Near it: " + "; ".join(near) if near else ".")); sys.exit(1)
    if len(hit) > 1 and len({str(x.get("text", "")).strip().lower() for x in hit}) > 1:
        print(f'{len(hit)} reminders have "{q}", none removed: ' + "; ".join(f'{said(x["due"])} {x["text"]}' for x in hit[:5])); sys.exit(1)
    save([x for x in r if not any(x is h for h in hit)])
    print("removed: " + "; ".join(f'{said(x["due"])} {x["text"]}' for x in hit))
elif a[0] == "clear": save([])
else: no(f'"{a[0]}" is not something it does')
