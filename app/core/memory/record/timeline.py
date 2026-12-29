"""Timeline: "what happened when". Finds a time in a question ("yesterday", "last week", "in March", "on Tuesday",
"three days ago", "2026-11-20") and turns it into a range, so recall only looks there, and a question that is only a
time ("what did we do yesterday") gets that stretch in order.

    when("what did we decide last week about the car")  ->  (since_ts, until_ts, "what did we decide about the car")"""
import datetime as dt, re, time

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september",
                                      "october", "november", "december"], 1)}
DAYS = {d: i for i, d in enumerate(["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"])}
NUMS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "a": 1, "an": 1, "couple of": 2, "few": 3}


def _ts(d):
    return time.mktime(d.timetuple())


def when(query, today=None):
    """(since, until, rest of the query) or (None, None, query) when it names no time."""
    q = " " + str(query).lower() + " "
    today = today or dt.date.today()
    day = dt.timedelta(days=1)
    rng = None
    pats = [
        (r"\b(?:on |from )?(\d{4})-(\d{2})-(\d{2})\b", lambda m: (dt.date(int(m[1]), int(m[2]), int(m[3])),) * 2),
        (r"\btoday\b|\bthis morning\b|\bthis afternoon\b|\btonight\b", lambda m: (today, today)),
        (r"\b(?:the )?day before yesterday\b", lambda m: (today - 2 * day, today - 2 * day)),     # (before "yesterday", which it holds)
        (r"\byesterday\b", lambda m: (today - day, today - day)),
        (r"\blast night\b", lambda m: (dt.datetime.combine(today - day, dt.time(17)), dt.datetime.combine(today, dt.time(6)))),     # (what was said at 00:40 too)
        (r"\b(\d+|one|two|three|four|five|six|seven|a|an|couple of|few) days? ago\b",
         lambda m: (today - int(NUMS.get(m[1], m[1] if m[1].isdigit() else 1)) * day,) * 2),
        (r"\b(?:in the )?last (\d+|two|three|four|five|six|seven|few|couple of) days\b",
         lambda m: (today - int(NUMS.get(m[1], m[1] if m[1].isdigit() else 3)) * day, today)),
        (r"\bthis week\b", lambda m: (today - dt.timedelta(days=today.weekday()), today)),
        (r"\blast week\b", lambda m: (today - dt.timedelta(days=today.weekday() + 7), today - dt.timedelta(days=today.weekday() + 1))),
        (r"\bthis month\b", lambda m: (today.replace(day=1), today)),
        (r"\blast month\b", lambda m: ((today.replace(day=1) - day).replace(day=1), today.replace(day=1) - day)),
        (r"\b(?:on |last )?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
         lambda m: ((today - dt.timedelta(days=(today.weekday() - DAYS[m[1]]) % 7 or 7)),) * 2),
        (r"\b(?:in |during |back in )(january|february|march|april|may|june|july|august|september|october|november|december)\b",
         lambda m: _month(MONTHS[m[1]], today)),
    ]
    rest = q
    for pat, f in pats:
        m = re.search(pat, q)
        if m:
            rng = f(m)
            rest = q[:m.start()] + " " + q[m.end():]
            break
    if not rng:
        return None, None, str(query)
    a, b = rng
    rest = re.sub(r"\s+", " ", rest).strip(" ?.!,")
    return _ts(a), _ts(b) + (0 if isinstance(b, dt.datetime) else 86400), rest


def _month(n, today):
    y = today.year if n <= today.month else today.year - 1
    a = dt.date(y, n, 1)
    b = (dt.date(y + (n == 12), n % 12 + 1, 1) - dt.timedelta(days=1))
    return a, b




def only_time(rest):
    """the question names a time and nothing else ("what did we talk about yesterday")"""
    words = [w for w in re.findall(r"[a-z']+", rest.lower()) if w not in {"what", "did", "we", "i", "you", "the", "about", "do", "talk", "talked", "happen", "happened", "say", "said", "discuss", "discussed", "up", "to", "decide", "decided", "have", "has", "assistant", "on", "in"}]
    return not words
