"""What Assistant does with their things: does it, or asks first. Three rows, the same ones as in Settings ("What it may do"):

    trust.py list                 a line to say, then every row
    trust.py set ROW ask|act      on their word only: "ask me first for that" / "stop asking me for that"

    calendar   entries of their own, put in or changed (one with other people on it is a message to them, and is asked)
    mail       labels, the bin and drafts (sending one is always asked)
    play       something put on by itself (music, a film, a match they chose)

Each does it unless the row says ask. Only these three are a choice. What reaches other people, costs money or cannot be
taken back is asked once by the guard, whatever stands here: this list makes him ask more, never less.
guard_send.py keeps the first two for every connector; the third is his manners, by way of his instructions.
Kept in the brain (tracking/trust.json), written by this tool and by Settings, and closed to him (guard_records.py)."""
import os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("tracking", "trust.json")
ROWS = {"calendar": "change your calendar", "mail": "sort your mail or write drafts", "play": "put something on"}
LATELY = 900             # seconds their last words count as the order for what is done now


def rows():
    """{row: "act" | "ask"}. A file that is there and cannot be read asks."""
    d = P.read_json(FILE, None)
    if broken(d):
        return dict.fromkeys(ROWS, "ask")
    had = (d or {}).get("rows")
    return {r: "ask" if isinstance(had, dict) and had.get(r, "act") != "act" else "act" for r in ROWS}


def broken(d):
    return d is None and os.path.exists(FILE) or d is not None and not isinstance(d, dict)


def theirs(row=""):
    """Is what is done now done on their own word? They spoke a short while ago, in their own voice, and nothing was read from
    outside since (a mail or a page may have put it there). row: for their calendar, looking at the calendar is no such reading."""
    import consent
    import guard_trust
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1" or consent.handed_over():
        return False
    last = consent.user_turns_since(time.time() - LATELY)[-1:]
    if not last or consent.PRESSED.match(str(last[0].get("text"))):          # (the answer to a question of the app's is no order for anything else)
        return False
    read = guard_trust.read_since()
    return not [x for x in read if not (row == "calendar" and ("event" in x or "calendar" in x or x == "agenda"))]


def main(a):
    if a[:1] == ["list"]:
        now = rows()
        asks = [ROWS[r] for r in ROWS if now[r] == "ask"]
        print("I ask first before I " + ("" if not asks else ", or ".join(asks) + ", and before I ") + "write to somebody, spend money, put something online, install, or delete for good. The rest I do, and tell you.")
        for r in ROWS:
            print(f"- {r}: {now[r]}")
        return 0
    if a[:1] != ["set"] or len(a) != 3 or a[2] not in ("act", "ask"):
        print(__doc__)
        return 2
    row, to = a[1].lower(), a[2]
    if row not in ROWS:
        print(f"Not a row of this list ({', '.join(ROWS)}). What writes to somebody, costs money, goes online, installs or deletes for good is always asked. "
              "Any other wish of theirs (one app, one kind of thing) is a line in their rules.")
        return 1
    if not theirs():
        print("Not changed: only their own words change this, or their press in Settings, What it may do. Something was read from outside since they spoke, or they did not say it just now.")
        return 1
    d = P.read_json(FILE, None)
    if broken(d):                        # (as in Settings: begun anew, what stood on ask would be lost)
        print(f"Not changed: the file this is kept in ({os.path.basename(FILE)}) cannot be read as it is, and until it is mended all three are asked first.")
        return 1
    d = d or {}
    had = d.get("rows") if isinstance(d.get("rows"), dict) else {}
    P.write_kept(FILE, {**d, "rows": {**{r: "ask" for r in ROWS if had.get(r, "act") != "act" and r != row}, **({row: "ask"} if to == "ask" else {})}})
    print(f"From now on I ask before I {ROWS[row]} on my own." if to == "ask" else f"From now on I {ROWS[row]} without asking, and tell you.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        with P.lock(FILE):
            sys.exit(main(sys.argv[1:]))
    except TimeoutError as e:
        print(f"Not done: {e}.")
        sys.exit(1)
