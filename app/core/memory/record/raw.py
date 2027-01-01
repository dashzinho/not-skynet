"""The raw record, for the Python parts (memory/record/raw.js is the same for the app): brain/raw/YYYY-MM-DD.jsonl,
append-only, one line per thing that happened: {"id", "at", "t", "kind", ...}. kinds: turn (role, text), feedback,
page, event, research, unheard (text: what they cut off and never heard).

    import raw
    for e in raw.entries(days=2, kinds=["turn"]): ...
    for t in raw.turns(): ...            # {"id", "t", "role", "text"}"""
import json, os

import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

DIR = P.RAW
BENCH = "bench"         # "via" of a turn of the live benchmarks (tests/live), the request and its answer: not their day


def short(e, most=700):
    """What a turn says, as it is searched and handed on: the record keeps 4,000 characters of it (memory/record/index.js)."""
    return str(e.get("text") or "")[:most]


def files(days=None):
    try:
        fs = sorted(f for f in os.listdir(DIR) if len(f) == 16 and f.endswith(".jsonl"))
    except OSError:
        return []
    return fs[-days:] if days else fs


def _read(path):
    """The entries of one file. A line that cannot be read (cut by a crash) hides only itself."""
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    yield json.loads(line)
                except ValueError:
                    continue
    except OSError:
        return


def entries(days=None, kinds=None):
    for f in files(days):
        for e in _read(os.path.join(DIR, f)):
            if not kinds or e.get("kind") in kinds:
                yield e


def turns(days=None):
    for e in entries(days, ["turn"]):
        if e.get("via") != BENCH:
            yield {"id": e.get("id"), "t": e.get("t", 0), "role": e.get("role"), "text": short(e)}


def on_day(day):
    """The entries of one day (a date)."""
    return list(_read(os.path.join(DIR, day.isoformat() + ".jsonl")))
