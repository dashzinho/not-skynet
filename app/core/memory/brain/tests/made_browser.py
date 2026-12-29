"""A browser's folder with made-up visits and bookmarks, for the tests and the bench of history.py."""
import json
import sqlite3
from datetime import date, datetime, timedelta

from brain import history

MONDAY = date.today() - timedelta(date.today().weekday())


def their(moment):
    return int((moment.timestamp() - history.SINCE * 86400) * 1_000_000)


def made(folder, visits=(), marks=None):
    """visits: [(address, title, day, how often, their code for how it was opened)]"""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "History").unlink(missing_ok=True)
    db = sqlite3.connect(folder / "History")
    db.executescript("CREATE TABLE urls(id INTEGER PRIMARY KEY, url TEXT, title TEXT, hidden INTEGER DEFAULT 0);"
                     "CREATE TABLE visits(id INTEGER PRIMARY KEY, url INTEGER, visit_time INTEGER, transition INTEGER);")
    for n, (address, title, day, often, how) in enumerate(visits, 1):
        db.execute("INSERT INTO urls VALUES (?, ?, ?, 0)", (n, address, title))
        for i in range(often):
            db.execute("INSERT INTO visits(url, visit_time, transition) VALUES (?, ?, ?)", (n, their(datetime(day.year, day.month, day.day, 12, i)), how))
    db.commit(), db.close()
    if marks is not None:
        def node(x):
            name, what, *year = x
            return {"type": "folder", "name": name, "children": [node(y) for y in what]} if isinstance(what, list) else \
                {"type": "url", "name": name, "url": what, "date_added": str(their(datetime(year[0] if year else 2025, 5, 5)))}
        (folder / "Bookmarks").write_text(json.dumps({"roots": {"bookmark_bar": {"type": "folder", "name": "Bookmarks bar", "children": [node(x) for x in marks]}}, "version": 1}), encoding="utf-8")
