"""Answered from his own last look, at once: "any new mail that needs me?", "any news on my parcels?". A routine
looked a while ago and what it came to is kept (state/logs/unattended.jsonl); when that look is recent enough, its result
is the answer, with the hour it was taken, and no model is asked.

    lastlook.py inbox|parcels|carts|round      the line to say; exit code 3 when no look is recent enough (the
                                               mind then looks now)
    lastlook.py all                            everything looked at in the last hours, one line each

Recent enough: four hours for the inbox and the round, twelve for parcels and baskets. What is waiting on their
desk from it is counted in the same sentence."""
import datetime as dt, json, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

KINDS = {"inbox": (r"inbox|mail", 4, "your inbox"), "parcels": (r"parcel|deliver|track|package", 12, "your parcels"), "carts": (r"cart|basket|price", 12, "your baskets"),
         "round": (r"round|daily", 4, "your day")}
STALE = 3
# what he says to himself in a quiet run, which is not part of the answer
SELF = re.compile(r"\b(?:stay(?:ing)? (?:silent|quiet)|no note|not (?:worth|telling)|nothing to tell|i(?:'m| am) done|no TELL)\b", re.I)


def rows(since):
    return [e for e in P.read_jsonl(P.data("unattended.jsonl"), since) if e.get("name") and e.get("text")]


def hour(t):
    d = dt.datetime.fromtimestamp(t)
    h12 = d.hour % 12 or 12
    part = "this morning" if d.hour < 12 else "this afternoon" if d.hour < 18 else "this evening"
    if d.date() != dt.date.today():
        part = "yesterday"
    if d.minute < 8:
        return f"{h12} {part}"
    if 22 <= d.minute <= 38:
        return f"half past {h12} {part}"
    return f"{h12}:{d.minute:02d} {part}"


def said(text):
    """The result, without what he tells himself about staying silent."""
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", str(text)).strip()) if s.strip()]
    keep = []
    for s in parts:
        if SELF.search(s):
            s = re.sub(r",?\s*(?:so|and)?\s*I(?:'m| am| will|'ll)? (?:stay(?:ing)?|keep(?:ing)?) (?:silent|quiet)\.?$", ".", s, flags=re.I)
            if SELF.search(s) or len(s) < 12:
                continue
        keep.append(s)
    return " ".join(keep)[:360]


def desk_from(word):
    try:
        items = P.read_json(P.data("tracking", "desk.json"), [])
        return sum(1 for x in items if isinstance(x, dict) and x.get("status", "open") == "open" and re.search(word, str(x.get("source") or ""), re.I))
    except Exception:
        return 0


def main(a):
    if not a or a[0] in ("-h", "--help", "help"):
        print(__doc__); return 0 if a else 2
    now = time.time()
    if a[0] == "all":
        seen = {}
        for e in rows(now - 12 * 3600):
            seen[e["name"]] = e
        if not seen:
            return STALE
        for e in sorted(seen.values(), key=lambda e: -e["t"]):
            print(f"{e['name']}, {hour(e['t'])}: {said(e['text']) or 'nothing that needs you'}")
        return 0
    k = KINDS.get(a[0])
    if not k:
        print(__doc__); return 2
    rx, hours, what = k
    got = [e for e in rows(now - hours * 3600) if re.search(rx, e["name"], re.I)]
    if not got:
        return STALE
    e = got[-1]
    text = said(e["text"])
    n = desk_from(r"mail" if a[0] == "inbox" else rx)
    line = f"As of {hour(e['t'])}: {text}" if text else f"As of {hour(e['t'])}, nothing in {what} needs you."
    if n:
        line += f" {n} thing{'s' if n != 1 else ''} from it {'are' if n != 1 else 'is'} waiting on your desk."
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
