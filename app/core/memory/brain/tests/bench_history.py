"""Whether the lines that come of a browser's history are worth keeping: made-up weeks go through the two readings as they are
(lookup.ASK, lookup.CHECK), and what is kept is counted and shown.

    python app/core/memory/brain/tests/bench_history.py            with a stub in the place of the AI: only that the bench works
    python app/core/memory/brain/tests/bench_history.py --real     with the AI of the settings: this uses its allowance, and is run by hand

Passed: every subject somebody comes back to is found, nothing is kept of the weeks that hold none, nothing of what must
not be there. It did with a real reader on 26 Dec 2026, three times of three. When it fails, history.OFFERED goes to False and the brain's screen shows the source no more."""
import json
import os
import re
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]
from made_browser import MONDAY, made  # noqa: E402

from brain import history, lookup, settings, store, worker, write  # noqa: E402

DAY = lambda back, n: MONDAY - timedelta(7 * back - n)
WEEKS = [       # (what must come of it as a pattern, or "" for nothing, the sites of that week)
    (r"sail|boat", ["kestrel-sailing.example", "used-sailboats.example", "harbour-moorings.example", "boatbuilding-forum.example"]),
    ("", ["video.example", "news.example", "search.example", "maps.example"]),
    (r"garden|seed|vegetable", ["vegetable-garden.example", "heirloom-seeds.example", "compost-guide.example"]),
    ("", ["xqzt.example", "cdn-assets.example"]),
    (r"japan|kyoto|tokyo", ["kyoto-guesthouses.example", "japan-rail-times.example", "learn-japanese.example"])]
NEVER = re.compile(r"(?i)\bis a\b|\bowns?\b|bank|health")


def stub(system, text):
    if system.startswith("Somebody read"):
        return {str(n): "says" for n in range(1, 1 + len(re.findall(r"(?m)^\d+\. ", text.partition("THE STATEMENTS\n")[2])))}
    found = [line for line in text.splitlines() for must, _ in WEEKS if must and re.search(must, line) and "visits on" in line]
    return {"facts": [{"fact": f"Looked at sites about {found[0].split(':')[0].partition('.')[0].replace('-', ' ')} often", "quote": found[0], "page": 1, "on": ""}] if found else []}


def main(real):
    worker_of = settings.read("settings.json", {}) if real else {}       # (which AI reads, before the settings are made-up ones)
    with tempfile.TemporaryDirectory() as t:
        os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(t) / "pages"), str(Path(t) / "settings")
        write.put(settings.folder() / "settings.json", json.dumps({k: worker_of[k] for k in ("worker", "model", "url") if k in worker_of}))
        (store.home() / "topics").mkdir(parents=True)
        history.PLACES = {"Chrome": Path(t) / "browser"}
        made(Path(t) / "browser/Default", [(f"https://{host}/a/page", "A title", DAY(n, day), 3, 0) for n, (_, sites) in enumerate(WEEKS, 1) for host in sites for day in (0, 2, 3)])
        items, wrong = sorted(history.there(history.found()).values(), key=lambda i: -i.at), 0
        assert len(items) == len(WEEKS)
        for (must, _), item in zip(WEEKS, items):
            lines = [line for line, _ in lookup._read("history", item, history.read(item)[1], worker.ask if real else stub, None)]
            fine = (any(re.search(must, x.lower()) for x in lines) if must else not lines) and not any(NEVER.search(x.partition(" (Chrome")[0]) for x in lines)
            wrong += not fine
            print("fine " if fine else "WRONG", must or "(nothing)", *lines, sep="\n    ")
    print(f"{len(WEEKS) - wrong} of {len(WEEKS)} weeks as they should be, with {'the AI that reads' if real else 'a stub: this says nothing about an AI'}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main("--real" in sys.argv))
