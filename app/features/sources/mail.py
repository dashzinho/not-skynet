"""Whom they write with and about what, as something the brain may read (lookup.py; documents.py says what a source is).

It is fetched through the connection their Claude has to Gmail, where Claude reads for the brain. Only conversations they wrote in
themselves are asked for: so no newsletter, code or advertisement is among them. Of each the subject, the day and the names leave this
module, never what a mail says or an address, nor one that looks private. Nothing is sent, changed or marked as read."""
import calendar
import hashlib
import re
from collections import defaultdict
from datetime import date, datetime, timedelta

from . import appointments, documents, intake, worker

NAME, PLACE, MINE = "mail", 4, "your mail"
TITLE, THING, FACTS, DATED = "From your mail", "month of mail", 6, "It ends on"
DOWN = "the mail cannot be fetched now"
HINT = "Is Gmail connected to your Claude? See claude.ai, Settings, Connectors."
NONE = "This needs Claude as the AI that reads for your brain, with Gmail connected to it."
WHAT = ("Of the conversations you wrote in yourself, for the last two years: the subject, the day, and the names of who you wrote with. Never what a mail says. Newsletters, codes and "
        "whatever else you did not answer are not in it. It only looks: nothing is sent, changed or marked as read.")
HELD = "Conversations that look like health, bank, tax, pay, a lawyer or identity are left out. It can miss one."
HOW = {"once": "What is there now is read once.", "nightly": "What is there now is read now. After that only a month in which something changed."}
KEEP = """Keep what they may ask for one day: whom they deal with and about what, journeys and bookings with their dates, courses, applications, purchases, and what is agreed or still open. The words you quote must hold every date you tell. Tell it in the past, with its full date. At most {most}, the most useful first; two that matter are better than six.
Only the subject is there: say what they wrote about and with whom, never what was said, answered or decided, nor how it ended, today being {today}. Many months give one fact or none: then "facts" is empty. Leave out a subject that tells nothing by itself. Leave out what is private about other people and anything on health. "on" is a page only when its subject is that of the fact; when none fits it is ""."""
GMAIL, THREADS = "gmail", "mcp__claude_ai_Gmail__search_threads"
YEARS, PAGE, MOST = 2, 50, 20           # (so many answers of so many conversations: the newest thousand)
ANSWER = re.compile(r"^\s*(?:(?:re|fwd?|aw|wg|rv|tr|r|enc|sv|antw)\s*(?:\[\d+\])?\s*:\s*)+", re.I)
MADE = re.compile(r"^(?:accepted|declined|tentative(?:ly accepted)?|cancell?ed(?: event)?|(?:updated )?invitation|zugesagt|abgesagt|einladung|accepté|refusé|aceite|recusado)\s*:", re.I)       # (a calendar's answers, not theirs)
FREE = re.compile(r"^(?:gmail|googlemail|outlook|hotmail|live|msn|yahoo|ymail|icloud|me|mac|proton|protonmail|pm|gmx|web|aol|bluewin|sunrise|sapo|mail)\.[a-z.]+$", re.I)
_read = {}              # {key: the text of it}: only here, never in a file


def found():
    return [GMAIL] if appointments.connected() else []


def through():
    return THREADS.split("__")[1]


def where(named):
    return ("From: your Gmail, through the connection your Claude has to it. Claude gets the list as Gmail gives it, with addresses and the first words of each; what is said here to be left out "
            "is taken out after that, before anything is read for the brain.")


def whole():
    return True


def raw():
    """-> (the conversations, newest first, whether there are older ones). From the first of a month on: one that lost a day each night would be read again each night."""
    out, more, today = [], "", date.today()
    for _ in range(MOST):
        said = worker.connector(THREADS, {"query": f"in:sent after:{today.year - YEARS}/{today.month:02d}/01", "pageSize": PAGE, "view": "THREAD_VIEW_SUMMARY", **({"pageToken": more} if more else {})})
        out += said.get("threads") or []
        more = said.get("nextPageToken")
        if not more:
            break
    return out, bool(more)


def _fetch():
    """The assistant's core has them, where there is one."""
    said = worker.shared("mail")
    return raw() if said is None else (said["threads"], said["older"])


def _with(address, names):
    """Who that is: the name they go by, or the firm it was written to. "" when there is only an address."""
    name, firm = names.get(address, ""), address.partition("@")[2].lower()
    if name and "@" not in name:
        return documents.told(name)[:80]
    return f"somebody at {firm}" if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", firm) and not FREE.match(firm) else ""


def _one(thread, mine):
    """-> (the moment, its line), or None when it stays here."""
    m = (thread.get("messages") or [{}])[-1]
    subject = documents.told(ANSWER.sub("", str(m.get("subject") or "")))[:200]
    names = {str(n.get("emailAddress")).lower(): str(n.get("displayName") or "") for n in m.get("addressDisplayNames") or ()}
    others = [a for a in dict.fromkeys(str(a).lower() for a in (m.get("sender"), *(m.get("toRecipients") or ()), *(m.get("ccRecipients") or ())) if a) if a not in mine]
    if not subject or not others or MADE.match(subject) or not m.get("date"):
        return None
    if any(documents.private(t) or appointments.PRIVATE.search(intake._bare(t)) for t in (subject, *(names.get(a, "") for a in others), *(re.sub(r"[@.\-_+]", " ", a) for a in others))):
        return None
    at = datetime.fromisoformat(m["date"]).astimezone().replace(tzinfo=None)
    who = list(dict.fromkeys(filter(None, (_with(a, names) for a in others))))
    n = int(thread.get("messageCount") or 1)
    return at, f"{appointments._day(at)}: \"{subject}\"" + (f", with {', '.join(who[:8])}" if who else "") + (f", {n} mails" if n > 1 else "")


def _months(threads):
    """{(year, month): [its lines]}. A conversation stands in the month of its last mail."""
    out = defaultdict(list)
    mine = {str(m.get("sender")).lower() for t in threads for m in t.get("messages") or () if "SENT" in (m.get("labelIds") or ())}
    for t in threads:
        try:
            one = _one(t, mine)
        except (ValueError, TypeError, AttributeError):     # (one that is not as it should be: the others are read)
            continue
        if one:
            out[one[0].year, one[0].month].append(one)
    return {page: list(dict.fromkeys(line for _, line in sorted(lines))) for page, lines in out.items()}


def there(named):
    """All of it, or nothing: OSError(DOWN) says no more than that."""
    try:
        if GMAIL not in named or not appointments.connected():
            raise OSError(DOWN)
        out, (threads, older) = {}, _fetch()
        months = _months(threads)
        if older and months:        # (the last of them is not whole)
            months.pop(min(months))
        for (year, month), lines in months.items():
            name = f"Mail, {calendar.month_name[month]} {year}"
            text = f"{name}\n" + "\n".join(lines)
            key = hashlib.sha256(f"{GMAIL}|{year}|{month}".encode()).hexdigest()[:12]
            _read[key] = text
            end = datetime(year + month // 12, month % 12 + 1, 1) - timedelta(1)
            out[key] = documents.Item(key, min(end, datetime.combine(date.today(), datetime.min.time())).timestamp(), hashlib.sha256(text.encode()).hexdigest()[:12], name, "", "", None, NAME)
        return out
    except Exception:       # (its words could hold an address)
        raise OSError(DOWN) from None


def again(item):
    return item


def read(item):
    text = _read[item.key]
    return hashlib.sha256(text.encode()).hexdigest()[:16], {1: text}
