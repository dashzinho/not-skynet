"""Which sites they come back to, and their bookmarks, as something the brain may read (lookup.py; documents.py says what a source is).

Chrome's own files are read as they are, into memory: nothing of them is written anywhere, and the browser is not touched. Of a
visit only the name of the site leaves this module, never an address, a title or what was searched for; of a bookmark also the
title it has. Sites that look private are left out here, before any AI."""
import hashlib
import json
import os
import re
import sqlite3
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from . import documents

NAME, PLACE, MINE = "history", 2, "your browser history"
TITLE, THING, FACTS, DATED = "From your browser", "list", 3, "It ends on"
DOWN = "the browser's history cannot be read now"
NONE = "No history of Chrome or Edge was found on this PC."
# (shown on the brain's screen since its bench passed with a real reader, 26 Dec 2026; run it again when KEEP changes: app/core/memory/brain/tests/bench_history.py)
OFFERED = True
WHAT = ("The names of the sites you open and how often, week by week, for the last 90 days, and your bookmarks with their titles. Never a whole address, a page's title or "
        "what you searched for. Private windows are not in it. What the browser brought here from your other devices is.")
HELD = "Sites that look private (bank, tax, pay, health, identity, mail, chats, dating, sign-in pages) are left out. It can miss one."
HOW = {"once": "What is there now is read once.", "nightly": "What is there now is read now. After that each week once it is over, and a year of bookmarks when it changed."}
KEEP = """Keep what they come back to: a subject, a tool, a shop, a place or an interest that several sites or many days show, or a bookmark says by itself. Each fact is about one site or one bookmark, the one its quote names, and says no more than that line: that it was visited, and on how many days ("visited the site kestrel-sailing.example on 3 days"). When several show one subject, take the site whose name says the subject best. Never what was looked at or done there, never an interest it points to, never what they are, own or think, and never write the week or the year into it: that is noted beside it. At most {most}, the most useful first; one that matters is better than three.
Most lists give one or two facts, and many none: then "facts" is empty. Leave out what everybody uses (search, video, news, maps), what a site is when you do not know it, and one visit alone. Leave out anything on health, money, faith, politics or love, and everything about other people. What is of no use any more today, {today}, goes too. "on" is a page only when its subject is that of the fact; when none fits it is ""."""
_local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
PLACES = {"Chrome": _local / "Google/Chrome/User Data", "Edge": _local / "Microsoft/Edge/User Data"}
LARGEST, DAYS, SITES, MARKS = 500_000_000, 90, 60, 200
SINCE = datetime(1601, 1, 1).toordinal() - datetime(1970, 1, 1).toordinal()        # (their clock counts from then, in millionths of a second)
QUERY = """SELECT u.url, v.visit_time FROM visits v JOIN urls u ON u.id = v.url
           WHERE u.hidden = 0 AND (v.transition & 255) NOT IN (3, 4, 8) AND v.visit_time > ?"""        # (not what a page loads by itself, nor a reload)
# (anywhere in the name: mybank, paypal. A site too many left out costs less than one too few.)
PRIVATE = re.compile(r"bank|pay|tax|steuer|impot|fisc|financ|credit|kredit|loan|mortgage|hypothek|invest|broker|trading|crypto|coin|binance|kraken|wallet|revolut|wise\.com|chase\.com|raiffeisen|sparkasse|twint|klarna"
                     r"|health|gesund|sante\b|salud|doctor|doctolib|onedoc|arzt|clini|klini|medic|medi[zs]in|hospital|spital|pharma|apothe|drug|nhs|therap|psych|cancer|krebs|hiv|depress|pregnan|schwanger|abort|fertil|addict|sucht|insur|versicher|assur|krankenkasse"
                     r"|mail|outlook|proton|whatsapp|messenger|telegram|signal\.|discord|slack|teams\.|threema|(^|\.)chat"
                     r"|(^|\.)(accounts?|login|signin|signup|auth|oauth|sso|id|my|secure|identity|admin|vpn|passwords?)\.|1password|bitwarden|lastpass|okta|passport|visa"
                     r"|tinder|bumble|hinge|grindr|okcupid|badoo|parship|dating|match\.com|porn|xvideo|xhamster|xnxx|xxx|sex|onlyfans|escort|redtube|chaturbate|erotic|nude|hentai|casino|betting|bet\d|poker|lotter"
                     r"|divorce|scheidung|lawyer|anwalt|avocat|immigra|asylum|jobcenter|unemploy|(^|\.)gou?v\.|\.gou?v$|\.mil$|church|kirche|mosque|synagog")
LOOKS = re.compile(r"(^|/)(search|results?|find|suche|recherche)(/|$)|[?&](q|query|search\w*|text|p|wd)=", re.I)
_read = {}              # {key: the text of it}: only here, never in a file


def found():
    """The profiles there are, "Chrome/Default": seen from outside, nothing is opened."""
    return [f"{browser}/{d.name}" for browser, top in PLACES.items() if top.is_dir()
            for d in sorted(top.iterdir()) if re.fullmatch(r"Default|Profile \d+", d.name) and (d / "History").is_file()]


def where(named):
    return "From: " + ", ".join(n.replace("/", " (") + ")" for n in named)


def whole():
    return True


def site(address):
    """The name of the site, or "" when it is none, or looks private."""
    parts = urlsplit(address)
    host = (parts.hostname or "").lower().removeprefix("www.")
    fine = parts.scheme in ("http", "https") and re.fullmatch(r"[a-z0-9.-]+\.[a-z][a-z0-9-]+", host) and not re.search(r"\.(local|lan|home|internal|intranet|test|localhost)$", host)
    return host if fine and not PRIVATE.search(host) and not documents.private(host) else ""


def _when(their):
    return datetime.fromtimestamp(their / 1_000_000 + SINCE * 86400)


def _item(name, at, text, *of, version=""):
    key = hashlib.sha256("|".join(map(str, of)).encode()).hexdigest()[:12]
    _read[key] = f"{name}\n{text}"
    return documents.Item(key, at, version or key, name, "", "", None, NAME)


def _weeks(profile, folder):
    """A week that is over is one thing, and read once: what the browser drops of it later changes nothing."""
    path = folder / "History"
    if path.stat().st_size > LARGEST:
        raise OSError(DOWN)
    data = bytearray(path.read_bytes())
    data[18:20] = b"\1\1"           # (one with a journal beside it cannot be opened from memory otherwise)
    db = sqlite3.connect(":memory:")
    try:
        db.deserialize(bytes(data))
        oldest, today = date.today() - timedelta(DAYS), date.today()
        visits = db.execute(QUERY, (int((time.time() - (DAYS + 1) * 86400 - SINCE * 86400) * 1_000_000),)).fetchall()
    finally:
        db.close()
    weeks, known = defaultdict(lambda: defaultdict(Counter)), {}
    for address, at in visits:
        day = _when(at).date()
        monday = day - timedelta(day.weekday())
        if monday >= oldest and monday + timedelta(7) <= today:
            if address not in known:
                known[address] = site(address)
            if known[address]:
                weeks[monday][known[address]][day] += 1
    for monday, sites in weeks.items():
        often = sorted(((sum(days.values()), len(days), host) for host, days in sites.items()), key=lambda x: (-x[0], x[2]))
        lines = [f"{host}: {n} visits on {days} day{'s' * (days > 1)}" for n, days, host in often if days > 1 or n >= 5][:SITES]
        if lines:
            end = datetime.combine(monday + timedelta(6), datetime.max.time()).timestamp()
            yield _item(f"{profile}, sites in the week from {monday.day} {monday:%B %Y}", end, "\n".join(lines), profile, monday)


def _marks(profile, folder):
    """The bookmarks of one year are one thing: a new one has only its own year read again."""
    years = defaultdict(dict)

    def walk(node, names):
        for x in node.get("children") or ():
            name = documents.told(str(x.get("name") or ""))[:120]
            if x.get("type") == "folder":
                if not documents.private(name) and not PRIVATE.search(name.lower()):
                    walk(x, [*names, name])
            elif x.get("type") == "url" and not LOOKS.search(x["url"]) and (host := site(x["url"])) and not documents.private(name) and not PRIVATE.search(name.lower()):
                at = int(x.get("date_added") or 0)
                years[_when(at).year if at else 0].setdefault((name, host), (at, f"{name} ({host})" + (f", in the folder {' / '.join(names)}" if names else "")))
    for file in ("Bookmarks", "AccountBookmarks"):
        if (folder / file).is_file():
            for root in json.loads((folder / file).read_text(encoding="utf-8"))["roots"].values():
                if isinstance(root, dict):
                    walk(root, [])
    for year, marks in years.items():
        text = "\n".join(line for _, line in sorted(marks.values(), reverse=True)[:MARKS])
        at = min(time.time(), datetime(year + 1, 1, 1).timestamp()) if year else 0
        yield _item(f"{profile}, bookmarks" + (f" added in {year}" if year else ""), at, text, profile, "bookmarks", year, version=hashlib.sha256(f"{profile}{year}{text}".encode()).hexdigest()[:12])


def there(named):
    """All of what they said yes to, or nothing: OSError(DOWN) says no more than that."""
    try:
        out = []
        for profile in (n for n in found() if n in named):
            folder = PLACES[profile.partition("/")[0]] / profile.partition("/")[2]
            shown = profile.replace("/", " (") + ")"
            out += [*_weeks(shown, folder), *_marks(shown, folder)]
        return {i.key: i for i in out}
    except Exception:       # (its words could hold an address)
        raise OSError(DOWN) from None


def again(item):
    return item


def read(item):
    text = _read[item.key]
    return hashlib.sha256(text.encode()).hexdigest()[:16], {1: text}
