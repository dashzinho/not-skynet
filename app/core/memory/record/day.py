"""One day of the conversation, whole, for the nightly brain upkeep (or "what did we talk about yesterday").

    PY memory/record/day.py [YYYY-MM-DD | today | yesterday]   (default: yesterday)
    PY memory/record/day.py DAY --json     {"turns", "last": when the last one was (epoch seconds), "pages": [...]}

"Assistant (news)": said while he brought them up to date. The pages are what the app hands the tidy (memory/record/index.js). 23 Dec 2026: the tidy used to run this command itself and
cut its answer short ("head -c 3000" of 111,622 characters), so most of a day never reached the notes."""
import datetime as dt, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import raw  # noqa: E402

PAGE = 24000            # characters: about 6,000 tokens. The longest day of the first month (74,000) is four of them
DAY = 5 * PAGE          # past this Assistant's own lines are shortened, never theirs


def turns(day):
    return [e for e in raw.on_day(day) if e.get("kind") == "turn" and e.get("via") != raw.BENCH]


def pages(said):
    for longest in (None, 300, 120):
        lines = []
        for t in said:
            text = " ".join(raw.short(t).split())
            if t.get("role") != "user" and longest and len(text) > longest:
                text = text[:longest] + "..."
            lines.append(f"{time.strftime('%H:%M', time.localtime(t.get('t', 0)))} {'He' if t.get('role') == 'user' else 'Assistant (news)' if t.get('news') else 'Assistant'}: {text}")
        if sum(map(len, lines)) <= DAY:
            break
    out, size = [], PAGE
    for line in lines:
        if size + len(line) > PAGE:
            out.append([]); size = 0
        out[-1].append(line); size += len(line) + 1
    return ["\n".join(p) for p in out]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = [x for x in sys.argv[1:] if x != "--json"]
    arg = (a[0] if a else "yesterday").lower()
    day = dt.date.today() if arg == "today" else dt.date.today() - dt.timedelta(days=1) if arg == "yesterday" else dt.date.fromisoformat(arg)
    said = turns(day)
    if "--json" in sys.argv:
        print(json.dumps({"turns": len(said), "last": max((t.get("t", 0) for t in said), default=0), "pages": pages(said)}, ensure_ascii=False))
    else:
        print("\n".join(pages(said)) or f"No conversation on {day.isoformat()}.")
