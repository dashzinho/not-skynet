"""The paperwork of a life, kept so that nobody has to remember it: what must be paid, renewed or replaced, and by
when. A bill, the rent, an insurance, a subscription, a tax return, a passport or a permit that runs out, a contract
with a notice period, the car's inspection. Each has a day, most come round again, and each is told in good time.

    admin.py add "WHAT" --due YYYY-MM-DD [--every month|quarter|year|"2 weeks"|"6 months"|"90 days"]
                        [--kind bill|subscription|insurance|tax|document|contract|appointment|other]
                        [--amount "CHF 89"] [--lead 14,3] [--how "where or how it is paid or renewed"]
                        [--auto] [--source "where it is known from"]
          --auto: it is paid by itself (a direct debit, a card on file): listed and counted, never warned about, and
          it moves on to its next day by itself. --lead: how many days before it is told (by kind when left out).
    admin.py list                  a line to say, then each one, and a page (admin.html)
    admin.py due [--days 14] [--json]     what is overdue or due within those days (for the round and the homecoming)
    admin.py done ID ["note"] [--amount "CHF 91"] [--next YYYY-MM-DD]
          paid, renewed, handed in: one that comes round again moves on to its next day, another is closed
    admin.py set ID FIELD "VALUE"  what, due, every, kind, amount, lead, how, auto (yes/no), source,
                                   elsewhere (yes: it is used on a phone or a television, so "not opened on this PC" says nothing)
    admin.py drop ID               it no longer exists (a subscription cancelled, a contract ended)
    admin.py review                the money watch: what comes round again and what it costs a year, what went up
                                   since last time, and which subscriptions were not opened on this PC in a month
    admin.py json                  (the app)
    admin.py --nudge               (the app) one sentence when one has reached a day it is told on, else nothing

ID: its number in the list, its id, or a word of its name. Kept in the brain (admin.json): theirs, never in the
product. Nothing here pays, renews or cancels anything: it remembers, and says so in time."""
import calendar, datetime as dt, html, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("tracking", "admin.json")
KINDS = ("bill", "subscription", "insurance", "tax", "document", "contract", "appointment", "other")
LEADS = {"bill": [5, 1], "subscription": [3], "insurance": [30, 7], "tax": [21, 5], "document": [60, 14], "contract": [45, 10], "appointment": [7, 1], "other": [7, 1]}
FIELDS = ("what", "due", "every", "kind", "amount", "lead", "how", "auto", "source", "elsewhere")
E = lambda s: html.escape(str(s), quote=True)


def today():
    """The day (NOTSKYNET_ADMIN_TODAY, an ISO date, stands in for it in the tests)."""
    s = os.environ.get("NOTSKYNET_ADMIN_TODAY")
    return dt.date.fromisoformat(s) if s else dt.date.today()


def load():
    return [x for x in P.read_kept(FILE, []) if isinstance(x, dict) and x.get("id") and x.get("what")]


def save(items):
    P.write_kept(FILE, items)


def parse_day(s):
    s = str(s or "").strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def parse_every(s):
    """'month', 'monthly', 'year', 'quarter', '2 weeks', '6 months', '90 days' -> (n, unit) with unit day|week|month|year; None when it is not one."""
    s = str(s or "").strip().lower()
    if not s or s in ("no", "none", "once", "never"):
        return None
    one = {"daily": (1, "day"), "weekly": (1, "week"), "monthly": (1, "month"), "quarterly": (3, "month"), "quarter": (3, "month"), "yearly": (1, "year"),
           "annually": (1, "year"), "annual": (1, "year"), "fortnight": (2, "week"), "fortnightly": (2, "week"), "half year": (6, "month"), "half-yearly": (6, "month")}
    if s in one:
        return one[s]
    m = re.fullmatch(r"(?:every )?(\d+)?\s*(day|week|month|year)s?", s)
    if not m:
        return None
    n = int(m.group(1) or 1)
    return (n, m.group(2)) if 1 <= n <= 120 else None


def every_text(ev):
    if not ev:
        return ""
    n, u = ev
    if (n, u) == (3, "month"):
        return "every quarter"
    return f"every {u}" if n == 1 else f"every {n} {u}s"


def step(day, ev, anchor=None):
    """The day after `day` that it comes round again. anchor: the day of the month it really falls on (the 31st, the
    29th of February), so that a short month shortens one occurrence and not all that follow."""
    n, u = ev
    if u == "day":
        return day + dt.timedelta(days=n)
    if u == "week":
        return day + dt.timedelta(weeks=n)
    months = n if u == "month" else 12 * n
    y, m = divmod(day.month - 1 + months, 12)
    y, m = day.year + y, m + 1
    return dt.date(y, m, min(anchor if isinstance(anchor, int) and 1 <= anchor <= 31 else day.day, calendar.monthrange(y, m)[1]))


def per_year(ev):
    if not ev:
        return 0
    n, u = ev
    return {"day": 365, "week": 52, "month": 12, "year": 1}[u] / n


def amount_of(s):
    """(number, currency) from 'CHF 89.50', '89,50 EUR', '1'200 francs'; (None, '') when there is none."""
    s = str(s or "")
    cur = re.search(r"\b(CHF|EUR|USD|GBP|BRL|SEK|NOK|DKK|PLN|CAD|AUD|JPY)\b|R\$|[€$£]|\bS?Fr\.?(?=\s|\d|$)|\bfrancs?\b|\beuros?\b|\bdollars?\b|\bpounds?\b", s, re.I)
    c = (cur.group(0) if cur else "").upper().rstrip(".")
    c = {"€": "EUR", "$": "USD", "£": "GBP", "R$": "BRL", "FR": "CHF", "SFR": "CHF", "FRANC": "CHF", "FRANCS": "CHF", "EURO": "EUR", "EUROS": "EUR", "DOLLAR": "USD", "DOLLARS": "USD", "POUND": "GBP", "POUNDS": "GBP"}.get(c, c)
    # a separator followed by exactly three digits groups thousands (1'850, 1,850, 1.850, 1 850); one or two digits
    # after the last separator are the cents
    nums = list(re.finditer(r"\d{1,3}(?:['’ .,]\d{3})+(?:[.,]\d{1,2})?(?!\d)|\d+(?:[.,]\d{1,2})?(?!\d)", s))
    if not nums:
        return None, ""
    # the number that stands next to the currency ("2 x CHF 45" is 45), else the first
    m = min(nums, key=lambda n: min(abs(n.start() - cur.end()), abs(cur.start() - n.end()))) if cur else nums[0]
    t = m.group(0)
    dec = re.search(r"[.,](\d{1,2})$", t)
    whole = re.sub(r"\D", "", t[:dec.start()] if dec else t)
    try:
        v = float(whole + ("." + dec.group(1) if dec else ""))
    except ValueError:
        return None, ""
    return v, c


def slug(t):
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFKD", str(t)) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:40]


def words(t):
    return {w for w in re.findall(r"[a-z0-9]{3,}", slug(t).replace("-", " ")) if w not in ("the", "for", "and", "bill", "renewal", "subscription", "payment", "invoice", "due")}


def tokens(t):
    """Every word and number of a name, in any script: what tells "EWZ bill Q1" from "EWZ bill Q2"."""
    return set(re.findall(r"[^\W_]+", str(t).lower()))


def live(items):
    return sorted((x for x in items if x.get("status", "open") == "open"), key=lambda x: (x.get("due") or "9999", x["what"].lower()))


def pick(items, ref):
    ref, L = str(ref).strip(), live(items)
    if ref.isdigit() and 1 <= int(ref) <= len(L):
        return L[int(ref) - 1]
    hit = next((x for x in L if x["id"] == ref), None)
    if hit:
        return hit
    w = words(ref)
    hits = [x for x in L if w and w <= words(x["what"])] or [x for x in L if ref.lower() in x["what"].lower()]
    return hits[0] if len(hits) == 1 else None


def days_left(x, now=None):
    d = parse_day(x.get("due"))
    return (d - (now or today())).days if d else None


def nice_day(d, now=None):
    now = now or today()
    n = (d - now).days
    if n == 0:
        return "today"
    if n == 1:
        return "tomorrow"
    if n == -1:
        return "yesterday"
    if 1 < n < 7:
        return f"on {d:%A}"
    return f"on {d.day} {d:%B}" + (f" {d.year}" if d.year != now.year else "")


def roll_auto(items):
    """What is paid by itself moves on once its day has passed (nobody has to say so)."""
    changed, now = False, today()
    for x in items:
        ev = parse_every(x.get("every"))
        d = parse_day(x.get("due"))
        if x.get("status", "open") != "open" or not x.get("auto") or not ev or not d:
            continue
        n = 0
        while d < now and n < 500:
            d = step(d, ev, x.get("anchor")); n += 1
        if n:
            x["due"] = d.isoformat()
            x.setdefault("log", []).append({"t": round(time.time()), "note": "paid by itself (assumed)", "n": n})
            x["log"] = x["log"][-24:]
            changed = True
    return changed


def leads_of(x):
    l = x.get("lead")
    l = [int(v) for v in l if isinstance(v, (int, float)) and 0 <= v <= 400] if isinstance(l, list) else []
    return sorted(set(l or LEADS.get(x.get("kind") or "other", [7, 1])), reverse=True)


def phrase(x, now=None):
    """'the car insurance (CHF 640) on 14 December'"""
    d = parse_day(x.get("due"))
    amt = f" ({x['amount']})" if x.get("amount") else ""
    return f"{x['what']}{amt} {nice_day(d, now) if d else 'with no day set'}"


def due_items(items, days, now=None):
    now = now or today()
    out = []
    for x in live(items):
        n = days_left(x, now)
        if n is None or x.get("auto"):
            continue
        if n <= days:
            out.append((n, x))
    return out


def nudge_line(items, said=None, now=None):
    """The one sentence worth saying now: the nearest thing that has reached a day it is told on and whose sentence
    has not been said yet in this round of it (`said`: the sentences the app has said, each with when). The wording
    belongs to the stage (coming up, getting closer, close now), with the full date, so each stage is said once; a
    sentence said for last year's occurrence does not count for this year's (the dates differ, and so does the time
    it was said); and what is overdue is said again every four days until it is done.
    (2 Dec 2026 review: a sentence once said was said never again, so a yearly renewal went silent from its second
    year and an overdue bill was mentioned once.)"""
    now, said = now or today(), said or {}
    if not isinstance(said, dict):
        said = {s: time.time() for s in said}
    for n, x in sorted(due_items(items, 400, now), key=lambda p: p[0]):
        d = parse_day(x["due"])
        amt = f", {x['amount']}" if x.get("amount") else ""
        verb = {"document": "runs out", "insurance": "renews", "subscription": "renews", "contract": "comes up", "appointment": "is"}.get(x.get("kind"), "is due")
        when = f"on {d.day} {d:%B} {d.year}"
        leads = leads_of(x)
        if n < 0:
            line = f"Overdue: {x['what']} was due {when}{amt}."
            fresh_after = time.mktime(now.timetuple()) - 4 * 86400 + 3600
        else:
            stage = [l for l in leads if n <= l]
            if not stage:
                continue
            cur = min(stage)
            word = "Coming up" if cur == max(leads) else "Close now" if cur == min(leads) else "Getting closer"
            line = f"{word}: {x['what']} {verb} {when}{amt}."
            fresh_after = time.mktime((d - dt.timedelta(days=max(leads) + 2)).timetuple())
        if x.get("how") and n >= 0:
            line += f" {str(x['how']).rstrip('.')}."
        if said.get(line, 0) < fresh_after:
            return line
    return ""


def said_already():
    """The sentences the nudger has said and when, in seconds (state/marks/nudge-state.json: 'nudge:<sentence>' -> ms)."""
    st = P.read_json(P.data("nudge-state.json"), {}) or {}
    return {k[6:]: (v / 1000 if isinstance(v, (int, float)) else 0) for k, v in st.items() if isinstance(k, str) and k.startswith("nudge:")}


GENERIC = {"premium", "plus", "pro", "family", "plan", "monthly", "yearly", "annual", "basic", "standard", "membership", "account", "online", "club", "unlimited", "student"}


def last_seen_on_pc(what, days=30):
    """Days since a window of that name was in front on this PC (from the activity record), None when never in that
    time, -1 when the name gives nothing to look for. Only whether the name occurs is used; nothing is shown."""
    w = [x for x in words(what) if x not in GENERIC]
    if not w:
        return -1
    since, last = time.time() - days * 86400, None
    try:
        with open(P.data("activity.jsonl"), encoding="utf-8", errors="replace") as f:
            for ln in f:
                if not any(x in ln.lower() for x in w):
                    continue
                try:
                    e = json.loads(ln)
                except ValueError:
                    continue
                if e.get("t", 0) >= since and not e.get("idle"):
                    hay = f"{e.get('app', '')} {e.get('title', '')}".lower()
                    if any(x in hay for x in w):
                        last = max(last or 0, e["t"])
    except OSError:
        return -1
    return None if last is None else int((time.time() - last) / 86400)


def rise(x):
    """(old, new) when the last amount paid is higher than the one before, else None."""
    amts = []
    for e in x.get("log") or []:
        v, c = amount_of(e.get("amount"))
        if v is not None:
            amts.append((v, e.get("amount")))
    if len(amts) >= 2 and amts[-1][0] > amts[-2][0] * 1.005:
        return amts[-2][1], amts[-1][1]
    return None


def review(items):
    """[(item, a year's cost or None, currency, flags)] for everything that comes round again, the dearest first."""
    out = []
    for x in live(items):
        ev = parse_every(x.get("every"))
        if not ev:
            continue
        v, c = amount_of(x.get("amount"))
        flags = []
        r = rise(x)
        if r:
            flags.append(f"went up from {r[0]} to {r[1]}")
        if x.get("kind") == "subscription" and not x.get("elsewhere"):
            seen = last_seen_on_pc(x["what"])
            if seen is None:
                flags.append("not opened on this PC in a month")
        out.append((x, v * per_year(ev) if v is not None else None, c, flags))
    return sorted(out, key=lambda r: -(r[1] or 0))


def unused_line(items, now=None):
    """Once a month, in its first week: the subscriptions not opened on this PC. '' when there is none."""
    now = now or today()
    if now.day > 7:
        return ""
    R = review(items)
    subs = [r for r in R if r[0].get("kind") == "subscription"]
    idle = [r for r in subs if any("not opened" in f for f in r[3])]
    if not idle:
        return ""
    return (f"Subscriptions check for {now:%B}: {len(idle)} of your {len(subs)} subscription{'s' if len(subs) != 1 else ''} "
            f"{'was' if len(idle) == 1 else 'were'} not opened on this PC in a month. Want the list?")


def yearly(items):
    """{currency: a year's total} of what comes round again and has an amount."""
    tot = {}
    for x in live(items):
        v, c = amount_of(x.get("amount"))
        f = per_year(parse_every(x.get("every")))
        if v is not None and f:
            tot[c or "?"] = tot.get(c or "?", 0) + v * f
    return tot


def page(items, quiet=True):
    now, L = today(), live(items)
    over = [x for x in L if (days_left(x, now) or 0) < 0 and not x.get("auto")]
    soon = [x for x in L if not x.get("auto") and 0 <= (days_left(x, now) if days_left(x, now) is not None else 999) <= 30]
    tot = yearly(items)
    stat = lambda label, value, note="", tone="": f'<div class="stat" data-label="{E(label)}" data-value="{E(value)}"' + (f' data-note="{E(note)}"' if note else "") + (f' data-tone="{tone}"' if tone else "") + "></div>"
    h = ["<h1>Paperwork</h1><p class='muted'>What has to be paid, renewed or replaced, and by when. I only remember it and tell you in time.</p>",
         '<div class="stats">' + stat("Overdue", len(over), "", "bad" if over else "good") + stat("Next 30 days", len(soon), "need you", "warn" if soon else "good")
         + stat("Kept", len(L), f"{sum(1 for x in L if x.get('auto'))} paid by themselves")
         + "".join(stat("A year", f"{c + ' ' if c != '?' else ''}{v:,.0f}".replace(",", "'"), "what comes round again") for c, v in sorted(tot.items())) + "</div>"]
    if not L:
        h.append('<div class="callout">Nothing is kept yet. Tell me what you pay or renew regularly, or let me look through your mail for it.</div>')
    else:
        rows = []
        for i, x in enumerate(L, 1):
            n, d = days_left(x, now), parse_day(x.get("due"))
            tone = "bad" if n is not None and n < 0 and not x.get("auto") else "warn" if n is not None and n <= min(leads_of(x) or [3]) and not x.get("auto") else ""
            left = "" if n is None else "overdue" if n < 0 and not x.get("auto") else "today" if n == 0 else f"{n} d"
            rows.append(f"<tr><td class='num'>{i}</td><td><b>{E(x['what'])}</b>" + (f"<br><span class='muted'>{E(x['how'])}</span>" if x.get("how") else "") + f"</td><td>{E(x.get('kind') or '')}</td>"
                        f"<td class='num {tone}'>{E(d.strftime('%d %b %Y') if d else '-')}</td><td class='num {tone}'>{E(left)}</td><td class='num'>{E(x.get('amount') or '')}</td>"
                        f"<td>{E(every_text(parse_every(x.get('every'))))}{' · by itself' if x.get('auto') else ''}</td></tr>")
        h.append("<table><tr><th></th><th>What</th><th>Kind</th><th>Day</th><th>Left</th><th>Amount</th><th>Comes round</th></tr>" + "".join(rows) + "</table>")
    P.page("admin.html", "".join(h), quiet=quiet)


def opts_of(a):
    o, rest, i = {}, [], 0
    while i < len(a):
        if a[i] in ("--auto", "--json"):                       # flags: they take no value
            o[a[i][2:]] = True; i += 1
        elif a[i].startswith("--") and i + 1 < len(a):
            o[a[i][2:]] = a[i + 1]; i += 2
        else:
            rest.append(a[i]); i += 1
    return o, rest


def parse_lead(s):
    try:
        l = sorted({int(v) for v in re.split(r"[ ,]+", str(s).strip()) if v != ""}, reverse=True)
        return l if l and all(0 <= v <= 400 for v in l) else None
    except ValueError:
        return None


def main(a):
    if not a or a[0] in ("-h", "--help", "help"):
        print(__doc__); return 0 if a else 2
    cmd, (o, rest) = a[0], opts_of(a[1:])
    items = load()
    if roll_auto(items):
        save(items)
    now = today()
    if cmd == "--nudge":
        said = said_already()
        line = nudge_line(items, said, now)
        if line:
            print(line)
            return 0
        line = unused_line(items, now) if (P.settings() or {}).get("offers") is not False else ""
        if line and said.get(line, 0) < time.time() - 20 * 86400:
            print(line)
            print("OFFER: Review my subscriptions with me: what each costs a year, and which I did not open this month.")
        return 0
    if cmd == "review":
        R = review(items)
        if not R:
            print("Nothing that comes round again is kept yet."); return 0
        tot = yearly(items)
        flagged = [r for r in R if r[3]]
        print(f"{len(R)} thing{'s' if len(R) != 1 else ''} come{'s' if len(R) == 1 else ''} round again, about " + " and ".join(f"{c + ' ' if c != '?' else ''}{v:,.0f}".replace(",", "'") for c, v in sorted(tot.items())) + " a year"
              + (f". {len(flagged)} worth a look: " + "; ".join(f"{r[0]['what']} ({', '.join(r[3])})" for r in flagged[:3]) if flagged else ". Nothing stands out") + ".")
        for x, y, c, flags in R:
            a_year = f"{y:,.0f}".replace(",", "'") if y is not None else ""
            print(f"- {x['what']} [{x.get('kind') or 'other'}]: {x.get('amount') or 'no amount'} {every_text(parse_every(x.get('every')))}" + (f", {c + ' ' if c else ''}{a_year} a year" if a_year else "")
                  + (", paid by itself" if x.get("auto") else "") + (f"; {'; '.join(flags)}" if flags else "") + f"  id {x['id']}")
        print("(Not opened on this PC says nothing about a phone or a television: ask before calling one unused.)")
        return 0
    if cmd == "json":
        print(json.dumps(live(items), ensure_ascii=False)); return 0
    if cmd == "list":
        L = live(items)
        if not L:
            print("I keep no paperwork for you yet. Tell me what you pay or renew regularly and I will remember the days.")
        else:
            over = [x for n, x in due_items(items, -1, now)]
            soon = [x for n, x in due_items(items, 30, now) if n >= 0]
            bits = []
            if over:
                bits.append(f"{len(over)} overdue: " + ", ".join(x["what"] for x in over[:3]))
            if soon:
                bits.append(("Coming up: " if not over else "then ") + ", ".join(phrase(x, now) for x in soon[:3]) + (f" and {len(soon) - 3} more" if len(soon) > 3 else ""))
            print((". ".join(b[0].upper() + b[1:] for b in bits) + ".") if bits else f"Nothing needs you in the next thirty days. I keep {len(L)} thing{'s' if len(L) != 1 else ''} for you.")
            for i, x in enumerate(L, 1):
                n = days_left(x, now)
                print(f"{i}. {x['what']} [{x.get('kind') or 'other'}] due {x.get('due') or '?'}" + (f" ({n} days)" if n is not None else "") + (f", {x['amount']}" if x.get("amount") else "")
                      + (f", {every_text(parse_every(x.get('every')))}" if x.get("every") else "") + (", paid by itself" if x.get("auto") else "") + f"  id {x['id']}")
        page(items, quiet=False)
        return 0
    if cmd == "due":
        days = int(o["days"]) if str(o.get("days", "")).lstrip("-").isdigit() else 14
        D = due_items(items, days, now)
        if "--json" in a:
            print(json.dumps([{"id": x["id"], "what": x["what"], "due": x["due"], "days": n, "amount": x.get("amount") or "", "kind": x.get("kind") or "other", "how": x.get("how") or ""} for n, x in D], ensure_ascii=False)); return 0
        if not D:
            print(f"Nothing is due in the next {days} days."); return 0
        for n, x in D:
            print(("OVERDUE " if n < 0 else "") + phrase(x, now) + (f". {x['how']}" if x.get("how") else ""))
        return 0
    if cmd == "add":
        if not rest:
            print('usage: admin.py add "WHAT" --due YYYY-MM-DD [--every month] [--kind bill] [--amount "CHF 89"]'); return 2
        what = re.sub(r"\s+", " ", rest[0]).strip()[:120]
        due = parse_day(o.get("due"))
        if not due:
            print("It needs the day it is due: --due YYYY-MM-DD (the next one, for something that comes round again)."); return 1
        ev = parse_every(o.get("every"))
        if o.get("every") and not ev:
            print(f"I do not understand how often \"{o['every']}\" is: month, quarter, year, or a number with days, weeks, months or years."); return 1
        kind = str(o.get("kind") or "").lower() or ("subscription" if ev and ev[1] == "month" and re.search(r"netflix|spotify|prime|subscription|plan\b", what, re.I) else "bill" if ev else "other")
        if kind not in KINDS:
            print(f"The kind is one of: {', '.join(KINDS)}."); return 1
        lead = parse_lead(o["lead"]) if "lead" in o else None
        if "lead" in o and lead is None:
            print("--lead is the days before it is told, for example 14,3."); return 1
        # the same thing is the same name (every word and number of it, in any order), not a name that shares a word:
        # "Phone bill" and "Phone subscription", "Tax instalment 1" and "2" are two things with two days
        dup = next((x for x in live(items) if tokens(x["what"]) == tokens(what)), None)
        if dup:
            print(f"That is kept already: {phrase(dup, now)} (id {dup['id']}). Change it with: admin.py set {dup['id']} FIELD VALUE."); return 0
        base = slug(what)[:22] or "item"
        ident, n = base, 2
        while any(x["id"] == ident for x in items):
            ident = f"{base}-{n}"; n += 1
        x = {"id": ident, "what": what, "kind": kind, "due": due.isoformat(), "status": "open", "added": round(time.time())}
        if ev and ev[1] in ("month", "year"):
            x["anchor"] = due.day
        if ev:
            x["every"] = f"{ev[0]} {ev[1]}"
        for k in ("amount", "how", "source"):
            if o.get(k):
                x[k] = str(o[k]).strip()[:200]
        if o.get("auto"):
            x["auto"] = True
        if lead:
            x["lead"] = lead
        items.append(x); save(items); page(items)
        tell = "it is paid by itself, so I only keep count" if x.get("auto") else "I will tell you " + " and ".join(f"{l} day{'s' if l != 1 else ''}" for l in leads_of(x)) + " before"
        print(f"Kept: {phrase(x, now)}" + (f", {every_text(ev)}" if ev else "") + f". {tell[0].upper() + tell[1:]}.")
        if due < now and not x.get("auto"):
            print("That day has already passed: it shows as overdue until you say it is done.")
        return 0
    if cmd in ("done", "set", "drop"):
        if not rest:
            print(f"usage: admin.py {cmd} ID ..."); return 2
        x = pick(items, rest[0])
        if not x:
            print(f"I keep nothing called \"{rest[0]}\". The list: " + (", ".join(f"{i}. {y['what']}" for i, y in enumerate(live(items), 1)) or "empty") + "."); return 1
        if cmd == "drop":
            x["status"], x["closed"] = "dropped", round(time.time())
            save(items); page(items)
            print(f"Dropped: {x['what']}. I will not bring it up again."); return 0
        if cmd == "set":
            if len(rest) < 3 or rest[1] not in FIELDS:
                print(f"usage: admin.py set ID FIELD \"VALUE\"   (FIELD: {', '.join(FIELDS)})"); return 2
            f, v = rest[1], " ".join(rest[2:]).strip()
            if f == "due":
                d = parse_day(v)
                if not d:
                    print("The day as YYYY-MM-DD."); return 1
                x["due"] = d.isoformat()
                if "anchor" in x:
                    x["anchor"] = d.day
            elif f == "every":
                ev = parse_every(v)
                if v.lower() in ("no", "none", "once", "never", ""):
                    x.pop("every", None)
                elif not ev:
                    print("How often: month, quarter, year, or a number with days, weeks, months or years."); return 1
                else:
                    x["every"] = f"{ev[0]} {ev[1]}"
            elif f == "kind":
                if v.lower() not in KINDS:
                    print(f"The kind is one of: {', '.join(KINDS)}."); return 1
                x["kind"] = v.lower()
            elif f == "lead":
                l = parse_lead(v)
                if l is None:
                    print("The days before it is told, for example 14,3."); return 1
                x["lead"] = l
            elif f in ("auto", "elsewhere"):
                x[f] = v.lower() in ("yes", "true", "1", "on")
            else:
                if f == "what" and not v:
                    print("It needs a name."); return 1
                x[f] = v[:200]
            save(items); page(items)
            print(f"Changed: {phrase(x, now)}."); return 0
        # done
        note = " ".join(rest[1:]).strip()[:200]
        entry = {"t": round(time.time()), "note": note or "done", "due": x.get("due")}
        was = x.get("amount")
        if o.get("amount"):
            entry["amount"] = str(o["amount"])[:40]
            x["amount"] = entry["amount"]                     # (the last real amount is the best guess for the next one)
            if not any(amount_of(e.get("amount"))[0] is not None for e in x.get("log") or []) and amount_of(was)[0] is not None:
                x.setdefault("log", []).append({"t": x.get("added") or entry["t"], "note": "the amount when it was first kept", "amount": was})
        x.setdefault("log", []).append(entry); x["log"] = x["log"][-24:]
        ev, d = parse_every(x.get("every")), parse_day(x.get("due"))
        nxt = parse_day(o.get("next"))
        if o.get("next") and not nxt:
            print("--next is the day it is due again, as YYYY-MM-DD."); return 1
        if nxt or (ev and d):
            if not nxt:
                nxt = step(d, ev, x.get("anchor"))
                while nxt < now:                               # (paid late: the next is the first that has not passed; one due today still counts)
                    nxt = step(nxt, ev, x.get("anchor"))
            x["due"] = nxt.isoformat()
            save(items); page(items)
            up = rise(x)
            print(f"Done: {x['what']}. Next {nice_day(nxt, now)}." + (f" It went up from {up[0]} to {up[1]}." if up else "")); return 0
        x["status"], x["closed"] = "done", round(time.time())
        save(items); page(items)
        print(f"Done: {x['what']}. That one is closed."); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    try:
        with P.lock(FILE):
            sys.exit(main(sys.argv[1:]))
    except TimeoutError as e:
        print(f"Not done: {e}."); sys.exit(1)
