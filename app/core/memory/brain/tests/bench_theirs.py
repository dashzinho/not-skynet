"""A made-up year with the AI that is set, to see whether the brain follows how a person sees their own things: nobody tells
it what a project is. Run by hand: python app/core/memory/brain/tests/bench_theirs.py [silent]
With "silent" the person never speaks of their things as one: what an AI proposes by itself then has to go again."""
import os
import sys
import tempfile
import time
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(tmp.name) / "Brain"), str(Path(tmp.name) / "set")
from brain import feed, measure, shape, start, store, theirs, write  # noqa: E402

SUBJECTS = {"money": [("me", "Savings", "What is put aside and for what"), ("project", "Trading bot", "A program that trades on its own, in Python"), ("project", "Budget app", "A small web app that shows what was spent")],
            "football": [("me", "Football", "The clubs they follow"), ("project", "Team finder", "A program that ranks players for the fantasy league"), ("topic", "Fantasy league", "Rules and the state of the team")],
            "home": [("me", "Home", "The flat and who lives there"), ("person", "Robin", "Their partner, lives with them"), ("topic", "Ovens", "Steam ovens compared")],
            "health": [("me", "Knee", "The torn meniscus and the training"), ("person", "Dr. Lindt", "Orthopaedic surgeon"), ("topic", "Protein", "Which one, and how much")]}
NEW = {5: [("home", "project", "House purchase", "Buying a house in the hills, the loan and the visits"), ("home", "project", "Garden shed", "Building a shed out of old oak"), ("health", "project", "Home gym", "Building a small gym in the cellar")]}
SAID = {2: "How are my projects going? I mean the trading bot, the budget app and the team finder. Which one did I leave the longest?", 3: "Good morning. Give me a short overview of my projects please.",
        5: "My projects are getting out of hand: next to the programs there is now the house purchase, the garden shed and the home gym.",
        6: "I need to look at my code projects tonight, so the trading bot, the budget app and the team finder. The things I build with my hands can wait for the weekend.",
        8: "I do not like the word projects any more. To me it is all future building, call it that."}


def main():
    silent, now = "silent" in sys.argv, [0.0]
    start.start()
    there = {}

    class Day(date):
        @classmethod
        def today(cls):
            return cls.fromtimestamp(now[0])

    with mock.patch.object(theirs, "date", Day), mock.patch.object(measure.time, "time", lambda: now[0]):
        for month in range(1, 10):
            now[0] = time.mktime((2026, month, 10, 12, 0, 0, 0, 0, -1))
            for subject, kind, title, about in [(s, *p) for s, ps in SUBJECTS.items() for p in ps] if month == 1 else NEW.get(month, []):
                near = there.get(subject, [])[:2]
                write.create(kind, title, about, [f"Has to do with [[{p}]]." for p in near] or ["Noted."], "made up", "a talk")
                there.setdefault(subject, []).append(write.slug(title))
            for i in range(12):
                own = there[list(there)[i % 4]]
                measure.used([own[(i + k) % len(own)] for k in range(3)], f"talk {month} {i}")
            if month in SAID and not silent:
                feed.learn("some-ai", [{"who": "person", "text": SAID[month], "at": now[0]}, {"who": "ai", "text": "All right.", "at": now[0] + 9}])
            did = shape.night(tell=lambda x: None)
            groups = store.groups(store.pages())
            print(f"month {month}: {'; '.join(did) or 'nothing changed'}", flush=True)
            for above, name in store.nested(groups):
                if "view" in groups[name] or month in (1, 9):
                    print(f"    {'  ' * len(above)}{'across: ' if 'view' in groups[name] else ''}{name}: {', '.join(sorted(groups[name]['pages']))}", flush=True)


if __name__ == "__main__":
    main()
