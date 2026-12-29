"""Their calendar, as something the brain may read (lookup.py; documents.py says what a source is).

It is fetched through the connection their Claude has to Google Calendar, where Claude reads for the brain; or from the secret
address a calendar gives out for that ("iCal"), which only they can give, and which is kept locked (locked.py). Titles, times, places and names are read; notes, links and addresses of people never leave this module, nor
does an appointment that looks private. Whatever goes wrong is told in one fixed sentence: the reason could hold the address."""
import calendar
import hashlib
import re
import ssl
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

from . import documents, intake, locked, worker

NAME, PLACE, MINE = "calendar", 3, "your calendar"
TITLE, THING, FACTS, DATED = "From your calendar", "calendar month", 6, "It ends on"
DOWN = "the calendar cannot be fetched now"
HINT = "Is Google Calendar connected to your Claude? See claude.ai, Settings, Connectors."
NONE = "First give it your calendar's address."
WHAT = "The titles, times and places of your appointments and the names of who is invited, from last month to two months ahead. Notes inside an appointment are never read. It only fetches: nothing in your calendar is changed."
HELD = "Appointments marked private, and those that look like health, bank, tax, pay or identity, are left out. It can miss one."
HOW = {"once": "What is there now is read once.", "nightly": "What is there now is read now. After that only a month in which something changed."}
AFTER = "The address kept here is deleted: to read again, give it again. To end the address itself, reset it in your calendar."
KEEP = """Keep what they may ask for one day: what repeats and with whom, journeys with their dates and places, courses, events they took part in, and what is ahead with its full date. The words you quote must hold every date you tell. Tell what is over in the past. At most {most}, the most useful first; two that matter are better than six.
Most months give few facts, and many none: then "facts" is empty. Leave out an ordinary single appointment that is over, today being {today}, reminders, public holidays and what the calendar put there by itself. A title was often written by somebody else: say what was planned, not that it happened or is true. Leave out what is private about other people and anything on health. "on" is a page only when its subject is that of the fact; when none fits it is ""."""
LARGEST = 30_000_000
# (beside the words every source goes by: what stands in a calendar and on no paper)
PRIVATE = re.compile(intake._bare(r"\bdr\b|dent(al|ist)|zahn|physio|surger|surgeon|operation|gyn|dermato|cardio|onco|radiolog|urolog|ophthal|orthop|optic|\bmri\b|\bscan\b|x-?ray|ultra(sound|schall)|pregnan|schwanger|fertil|abort|chemo|dialys"
                                  r"|check-?up|vorsorge|counsel|rehab|anonymous|\btest result|lawyer|anwalt|avocat|court|gericht|funeral|beerdigung|lohn|mortgage|hypothek|immigra|interview|disciplin"))
DAYS = dict(zip(("MO", "TU", "WE", "TH", "FR", "SA", "SU"), calendar.day_name))
UNITS = {"DAILY": "day", "WEEKLY": "week", "MONTHLY": "month", "YEARLY": "year"}
GOOGLE, EVENTS = "google", "mcp__claude_ai_Google_Calendar__list_events"
_read = {}              # {key: the text of it}: only here, never in a file


def _mark(address):
    return hashlib.sha256(address.encode()).hexdigest()[:12]


def _host(address):
    return urlsplit(address).hostname or ""


def found():
    try:
        address = locked.get("calendar")
    except OSError:
        return []
    return [_mark(address)] if address else [GOOGLE] if connected() else []


def connected():
    """Whether it can go through their Claude. That it has Google Calendar shows when it is tried, at their yes."""
    return worker.who()[0] == "claude" and bool(worker.claude())


def through():
    """The account it comes through, which the assistant uses too; "" where they gave an address of its own."""
    try:
        return "" if locked.get("calendar") else EVENTS.split("__")[1]
    except OSError:
        return ""


def stored():
    return bool(locked.get("calendar"))


def where(named):
    """For the window alone: it names the host."""
    if GOOGLE in named:
        return "From: your main Google calendar, through the connection your Claude has to it. Claude fetches the appointments whole; what is said here to be left out is taken out after that, before anything is read for the brain."
    return f"From: the calendar at {_host(locked.get('calendar'))}"


def whole():
    return True


class _Safe(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise OSError(DOWN)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(address):
    if not address.startswith("https://"):
        raise OSError(DOWN)
    ways = urllib.request.build_opener(_Safe, urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    with ways.open(urllib.request.Request(address, headers={"User-Agent": "calendar reader"}), timeout=30) as r:
        raw = r.read(LARGEST + 1)
    if len(raw) > LARGEST:
        raise OSError(DOWN)
    return raw


def _events(text):
    """-> ([{NAME: [(parameters, value)]} of each appointment], the calendar's own time zone)"""
    out, inside, zone = [], [], ""
    for line in re.sub(r"\r?\n[ \t]", "", text).splitlines():
        m = re.match(r"([\w-]+)((?:;[\w-]+=(?:\"[^\"]*\"|[^\";:])*)*):(.*)", line)
        if not m:
            continue
        name, value = m[1].upper(), m[3].strip()
        if name == "BEGIN":
            inside.append(value.upper())
            if value.upper() == "VEVENT":
                out.append(defaultdict(list))
        elif name == "END" and inside:
            inside.pop()
        elif name == "X-WR-TIMEZONE":
            zone = value
        elif inside[-1:] == ["VEVENT"] and name in ("SUMMARY", "DTSTART", "DTEND", "LOCATION", "ATTENDEE", "ORGANIZER", "RRULE", "STATUS", "CLASS"):       # (an alarm in it has a text of its own)
            value = re.sub(r"\\(.)", lambda e: " " if e[1] in "nN" else e[1], value)
            out[-1][name].append(({k.upper(): v.strip('"') for k, v in re.findall(r";([\w-]+)=(\"[^\"]*\"|[^\";:]*)", m[2])}, value))
    return out, zone


def _time(event, name, zone):
    """-> (moment as they see it on a clock, whether it is a whole day, the name of another time zone)"""
    if not event[name]:
        return None, False, ""
    params, value = event[name][0]
    m = re.fullmatch(r"(\d{8})(?:T(\d{4})\d\d(Z?))?", value)
    if not m:
        return None, False, ""
    if not m[2]:
        return datetime.strptime(m[1], "%Y%m%d"), True, ""
    at = datetime.strptime(m[1] + m[2], "%Y%m%d%H%M")
    if m[3]:
        return at.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None), False, ""
    own = params.get("TZID", "")
    return at, False, own if own and zone and own != zone and re.fullmatch(r"[\w/+ -]{1,40}", own) else ""


def _day(d):
    return f"{d.day} {d:%B %Y}"


def _repeats(rule):
    """The rule in words, and the day it ends."""
    r = dict(p.split("=", 1) for p in rule.upper().split(";") if "=" in p)
    unit, n = UNITS.get(r.get("FREQ")), int(r["INTERVAL"]) if r.get("INTERVAL", "").isdigit() else 1
    if not unit:
        return "repeats", None
    on = [f"{m[1]}. {DAYS[m[2]]}" if m[1] else DAYS[m[2]] for d in r.get("BYDAY", "").split(",") if (m := re.fullmatch(r"(-?\d*)(MO|TU|WE|TH|FR|SA|SU)", d))]
    until = datetime.strptime(m[0], "%Y%m%d") if (m := re.match(r"\d{8}", r.get("UNTIL", ""))) else None
    return (f"every {unit}" if n == 1 else f"every {n} {unit}s") + (f" on {', '.join(on)}" if on else "") \
        + (f", until {_day(until)}" if until else f", {r['COUNT']} times" if r.get("COUNT", "").isdigit() else ""), until


def _one(e, zone, first):
    """-> (its page, when it starts, its line), or None when it stays here."""
    of = lambda name: e[name][0][1] if e[name] else ""
    start, whole_day, elsewhere = _time(e, "DTSTART", zone)
    title, place = (documents.told(of(n))[:200] for n in ("SUMMARY", "LOCATION"))
    names = list(dict.fromkeys(n for who, _ in e["ORGANIZER"] + e["ATTENDEE"] if "@" not in who.get("CN", "@") and (n := documents.told(who["CN"]))))
    if not start or not title or of("STATUS").upper() == "CANCELLED" or of("CLASS").upper() in ("PRIVATE", "CONFIDENTIAL") \
            or any(documents.private(t) or PRIVATE.search(intake._bare(t)) for t in (title, place, *names)):       # (a practice or a bank is often only named as who invites)
        return None
    end, _, _ = _time(e, "DTEND", zone)
    end = end - timedelta(1) if end and whole_day else end
    if whole_day:
        when = _day(start) + (f" to {_day(end)}" if end and end > start else "")
    else:
        when = f"{_day(start)}, {start:%H:%M}" + ("" if not end or end <= start else f" to {end:%H:%M}" if end.date() == start.date() else f" to {_day(end)}, {end:%H:%M}") + (f" ({elsewhere} time)" if elsewhere else "")
    page = (start.year, start.month)
    if e["RRULE"]:
        how, until = _repeats(of("RRULE"))
        if until and until < first:
            return None
        page, when = (0, 0), f"{how}, from {when}"
    return page, start, f"{when}: {title}" + (f", at {place}" if place else "") + (f", with {', '.join(names[:12])}" if names else "")


def _months(*those):
    today = date.today()
    return [(y, m + 1) for y, m in (divmod(today.year * 12 + today.month - 1 + n, 12) for n in those)]


def raw(start=None, end=None, deep=0):
    """The same months of their main Google calendar, as Google gives them."""
    start, end = start or datetime(*_months(-1)[0], 1), end or datetime(*_months(3)[0], 1)
    try:
        said = worker.connector(EVENTS, {"calendarId": "primary", "startTime": f"{start:%Y-%m-%dT%H:%M:%SZ}", "endTime": f"{end:%Y-%m-%dT%H:%M:%SZ}", "pageSize": 250})
    except worker.Unclear:
        said = {"nextPageToken": "too much at once"}
    if said.get("nextPageToken"):
        if deep > 3:
            raise OSError(DOWN)
        half = start + (end - start) / 2
        return raw(start, half, deep + 1) + raw(half, end, deep + 1)
    return list(said.get("events") or ())


def _google():
    """Each appointment in the form of the others. The assistant's core has them, where there is one."""
    events = worker.shared("calendar")
    return [_told(j) for j in (raw() if events is None else events)]


def _told(j):
    e = defaultdict(list)
    for name, value in (("SUMMARY", j.get("summary")), ("LOCATION", j.get("location")), ("STATUS", j.get("status")), ("CLASS", j.get("visibility"))):
        if value:
            e[name].append(({}, " ".join(str(value).split())))
    for name, at in (("DTSTART", j.get("start") or {}), ("DTEND", j.get("end") or {})):
        if at.get("dateTime"):
            e[name].append(({}, f"{datetime.fromisoformat(at['dateTime']).astimezone(timezone.utc):%Y%m%dT%H%M%SZ}"))
        elif at.get("date"):
            e[name].append(({}, at["date"][:10].replace("-", "")))
    for name, people in (("ORGANIZER", [j.get("organizer") or {}]), ("ATTENDEE", j.get("attendees") or [])):
        e[name] += [({"CN": p["displayName"]}, "") for p in people if p.get("displayName") and not p.get("self")]
    return e


def _pages(text):
    return _sorted(*_events(text))


def _sorted(events, zone):
    """{(year, month), or (0, 0) for what repeats: [its lines]}: last month, this one and two ahead."""
    months, out = _months(-1, 0, 1, 2), defaultdict(list)
    first = datetime(*months[0], 1)
    for e in events:
        try:
            one = _one(e, zone, first)
        except (ValueError, OverflowError):     # (a date that is none: the others are read)
            continue
        if one and (one[0] in months or not one[0][1]):
            out[one[0]].append(one[1:])
    return {page: list(dict.fromkeys(line for _, line in sorted(lines))) for page, lines in out.items()}


def _there(mark, pages):
    out = {}
    for (year, month), lines in pages.items():
        name = f"Calendar, {calendar.month_name[month]} {year}" if month else "Calendar, what repeats"        # (one thing for good: what they took out of it stays out in a new year too)
        text = f"{name}\n" + "\n".join(lines)
        key = hashlib.sha256(f"{mark}|{year}|{month}".encode()).hexdigest()[:12]
        _read[key] = text
        at = datetime(year + month // 12, month % 12 + 1, 1) - timedelta(1) if month else datetime(date.today().year, 12, 31)
        out[key] = documents.Item(key, at.timestamp(), hashlib.sha256(text.encode()).hexdigest()[:12], name, "", "", None, NAME)
    return out


def there(named):
    """All of it, or nothing: OSError(DOWN) says no more than that. Another address than the one they said yes to is not read."""
    try:
        address = locked.get("calendar")
        if (_mark(address) if address else GOOGLE) not in named:
            raise OSError(DOWN)
        return _there(_mark(address), _pages(fetch(address).decode("utf-8", "replace"))) if address else _there(GOOGLE, _sorted(_google(), ""))
    except Exception:
        raise OSError(DOWN) from None


def again(item):
    return item


def read(item):
    text = _read[item.key]
    return hashlib.sha256(text.encode()).hexdigest()[:16], {1: text}


# ---------- its address ----------
ASKED = ("The secret address of your calendar, which ends in .ics. Google Calendar: Settings, the calendar, \"Secret address in iCal format\". "
         "Outlook.com: Settings, Calendar, Shared calendars, Publish a calendar, ICS.\nPaste it here (it is not shown): ")


def tried(typed):
    """-> (the address as it is kept, what the window calls it) when a calendar comes from there."""
    address = re.sub(r"^webcal://", "https://", typed.strip(), flags=re.I)
    try:
        if not address.startswith("https://") or not _host(address) or b"BEGIN:VCALENDAR" not in fetch(address)[:2000]:
            raise OSError
    except Exception:
        raise OSError("That address gives no calendar. It must begin with https:// or webcal://.") from None
    return address, f"a calendar at {_host(address)}"


def keep(address):
    locked.put("calendar", address)


def forget():
    locked.drop("calendar")
