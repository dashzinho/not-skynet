"""Swiss public transport in one call (transport.opendata.ch: free, no key, on the open timetable data of
opentransportdata.swiss, with live delays and platforms). Prints lines to speak and writes a display card.

  trains.py "FROM" to "TO" [--at HH:MM] [--date YYYY-MM-DD] [--arrive] [--n 4] [--via STOP] [--only train,tram]
  trains.py "FROM" to "TO" --change "STOP" [--min-change 2] [--at ..] [--date ..] [--n 6] [--only train]
  trains.py --board "STOP" [--at ..] [--date ..] [--n 8] [--only train] [--line L7] [--calls-at "STOP"] [--day]
  (each also takes --page name.html; trains.py help prints this)

FROM and TO are a stop, or a street address with its town. --arrive reads the time as "be there by".
--change builds the trip from its two halves: every ride to STOP paired with the first ride onward that leaves at
least --min-change minutes later, with the wait shown. The service's own planner drops a later first train when an
earlier one catches the same second train, so a usual train can be missing from the plain search.
--calls-at keeps the departures that stop at that place (the way to find a direct train); --day looks at the whole
day from 04:00; --line keeps one line."""
import datetime as dt, html, os, re, sys, urllib.parse
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
API = "https://transport.opendata.ch/v1/"
args = sys.argv[1:]


def opt(name, default=None, flag=False):
    if name not in args:
        return False if flag else default
    i = args.index(name)
    if flag:
        del args[i]; return True
    v = args[i + 1] if i + 1 < len(args) else default
    del args[i:i + 2]
    return v


def get(path, **q):
    url = API + path + "?" + urllib.parse.urlencode({k: v for k, v in q.items() if v not in (None, "", [])}, doseq=True)
    return P.fetch(url, timeout=15, as_json=True)


def when(s):
    return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z") if s else None


def hm(t):
    return t.strftime("%H:%M") if t else "?"


def line_name(j):
    """IC 1, S 12, tram 12, bus 5: what is written on the vehicle."""
    cat, num = (j.get("category") or "").strip(), (j.get("number") or "").strip()
    kind = {"T": "tram", "B": "bus", "BUS": "bus", "NFB": "bus", "NFT": "tram", "M": "metro", "BAT": "boat", "FUN": "funicular"}.get(cat.upper(), cat)
    return (kind + " " + num).strip() if num and not num.startswith(cat + " ") else (num or kind or "train")


def late(stop, key="departure"):
    """Minutes late, from the live forecast when there is one, else the reported delay."""
    p, planned = (stop.get("prognosis") or {}).get(key), stop.get(key)
    if p and planned:
        return max(0, round((when(p) - when(planned)).total_seconds() / 60))
    return int(stop.get("delay") or 0)


def platform(stop):
    return (stop.get("prognosis") or {}).get("platform") or stop.get("platform") or ""


def minutes(d):
    m = re.match(r"(\d+)d(\d+):(\d+)", d or "")
    return int(m.group(1)) * 1440 + int(m.group(2)) * 60 + int(m.group(3)) if m else 0


def span(m):
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d}"


def write(name, body):
    P.page(os.path.basename(name), "\n".join(body))


def slug(*parts):
    return re.sub(r"[^a-z0-9]+", "-", " ".join(parts).lower()).strip("-")[:60]


def near(name):
    """What the service makes of a name it could not place, to offer instead."""
    try:
        return [s["name"] for s in get("locations", query=name, type="all").get("stations", []) if s.get("name")][:4]
    except Exception:
        return []


def plain(x):
    """A name without accents, case or punctuation, to compare what they said with what the timetable calls it."""
    import unicodedata
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower()).strip()


def board(stop, n, page, at, date, only, line, calls, day):
    sift = bool(line or calls or day)
    start = f'{date or dt.date.today().isoformat()} {"04:00" if day else at or dt.datetime.now().strftime("%H:%M")}' if (date or at or day) else None
    try:
        d = get("stationboard", station=stop, limit=300 if sift else n, datetime=start, **{"transportations[]": only})
    except Exception as e:
        sys.exit(f"departures lookup failed for {stop}: {e}")
    rows, st = d.get("stationboard") or [], (d.get("station") or {}).get("name") or stop
    if not rows:
        alt = near(stop)
        sys.exit(f'No departures found for "{stop}".' + (f' Did they mean: {"; ".join(alt)}?' if alt else ""))
    seen, out, total = len(rows), [], 0
    for r in rows:
        s = r["stop"]; t, dl, pl = when(s.get("departure")), late(s), platform(s)
        ln, to = line_name(r), r.get("to") or ""
        if line and plain(line).replace(" ", "") not in (plain(ln).replace(" ", ""), plain(r.get("number") or "").replace(" ", "")):
            continue
        if calls:
            hit = next((p for p in r.get("passList") or [] if plain(calls) in plain((p.get("station") or {}).get("name")) and p.get("arrival")), None)
            if not hit:
                continue
            to = f'{to}, at {(hit.get("station") or {}).get("name")} {hm(when(hit.get("arrival")))}'
        total += 1
        if len(out) < n:
            out.append((hm(t), ln, to, pl, dl))
    what = " ".join(x for x in (line, "departures") if x) + (f" that stop at {calls}" if calls else "")
    span_ = f', {when(rows[0]["stop"]["departure"]):%a %d %b %H:%M} to {when(rows[-1]["stop"]["departure"]):%a %H:%M}' if sift else ""
    if not out:
        print(f"No {what} from {st}{span_} ({seen} departures looked at).")
        return
    say = "; ".join(f'{t} {ln} to {to}' + (f", platform {pl}" if pl else "") + (f", {dl} min late" if dl else "") for t, ln, to, pl, dl in out[:6])
    print(f"{what[0].upper() + what[1:]} from {st}{span_}: {say}." + (f" {total} in all." if sift else ""))
    body = [f'<h1 data-view="card">Departures · {html.escape(st)}</h1>', f'<p class="muted">opentransportdata.swiss · {dt.datetime.now():%a %d %b, %H:%M}</p>',
            "<table>" + "".join(f'<tr><td class="num">{t}</td><td>{html.escape(ln)}</td><td>{html.escape(to)}</td><td class="num">{html.escape(str(pl))}</td>'
                                f'<td class="num">{("+" + str(dl)) if dl else ""}</td></tr>' for t, ln, to, pl, dl in out) + "</table>"]
    write(page or f"departures-{slug(st)}.html", body)


def legs(c):
    """The parts of one connection, as (kind, text): rides with their line, times and platform; walks with their minutes."""
    out = []
    for s in c.get("sections") or []:
        j, d, a = s.get("journey"), s.get("departure") or {}, s.get("arrival") or {}
        if j:
            pl = platform(d)
            out.append(("ride", f'{line_name(j)} towards {j.get("to") or "?"}, {hm(when(d.get("departure")))} from {(d.get("station") or {}).get("name") or "?"}'
                        + (f" platform {pl}" if pl else "") + f', {hm(when(a.get("arrival")))} at {(a.get("station") or {}).get("name") or "?"}'))
        else:
            w = (s.get("walk") or {}).get("duration")
            if isinstance(w, str):
                w = minutes("0d" + w) if ":" in w else int(w)
            w = round(w / 60) if isinstance(w, (int, float)) and w > 90 else w
            if not w and d.get("departure") and a.get("arrival"):
                w = round((when(a["arrival"]) - when(d["departure"])).total_seconds() / 60)
            if w:
                out.append(("walk", f'walk {w} min to {(a.get("station") or {}).get("name") or "the destination"}'))
    return out


def waits(c):
    """The changes of one connection: [(minutes between getting off and the next departure, where)]."""
    rides = [s for s in c.get("sections") or [] if s.get("journey")]
    out = []
    for a, b in zip(rides, rides[1:]):
        t0, t1 = when((a.get("arrival") or {}).get("arrival")), when((b.get("departure") or {}).get("departure"))
        if t0 and t1:
            out.append((round((t1 - t0).total_seconds() / 60), ((a.get("arrival") or {}).get("station") or {}).get("name") or "?"))
    return out


def halves(frm, mid, to, at, date, n, page, only, least):
    """The trip as two rides with a change at mid: every ride there, with the first ride onward it can catch."""
    try:
        a = get("connections", **{"from": frm, "to": mid, "time": at, "date": date, "limit": min(16, n + 2), "transportations[]": only}).get("connections") or []
        if not a:
            sys.exit(f"No connection found from {frm} to {mid}.")
        t0 = when(a[0]["to"]["arrival"])
        b = []
        for pg in (0, 1):
            b += get("connections", **{"from": mid, "to": to, "time": t0.strftime("%H:%M"), "date": t0.strftime("%Y-%m-%d"), "limit": 16, "page": pg,
                                       "transportations[]": only}).get("connections") or []
    except SystemExit:
        raise
    except Exception as e:
        sys.exit(f"connection lookup failed for {frm} to {to} by {mid}: {e}")
    one = lambda c: len([s for s in c.get("sections") or [] if s.get("journey")]) == 1
    ride = lambda c: next(s for s in c["sections"] if s.get("journey"))
    a, b = [c for c in a if one(c)], sorted((c for c in b if one(c)), key=lambda c: c["from"]["departure"])
    rows = []
    for x in a[:n]:
        arr = when(x["to"]["arrival"])
        y = next((c for c in b if (when(c["from"]["departure"]) - arr).total_seconds() >= least * 60), None)
        if not y:
            continue
        rx, ry = ride(x), ride(y)
        w = round((when(y["from"]["departure"]) - arr).total_seconds() / 60)
        rows.append(dict(dep=when(x["from"]["departure"]), l1=line_name(rx["journey"]), p1=platform(x["from"]), mid=arr, pa=platform(x["to"]), wait=w,
                         dep2=when(y["from"]["departure"]), l2=line_name(ry["journey"]), p2=platform(y["from"]), arr=when(y["to"]["arrival"]), late=late(x["from"])))
    if not rows:
        sys.exit(f"No pair of rides found from {frm} to {to} with a change at {mid} (single rides only: {len(a)} there, {len(b)} onward).")
    A, M, B = a[0]["from"]["station"]["name"], a[0]["to"]["station"]["name"], b[0]["to"]["station"]["name"]
    tot = lambda r: round((r["arr"] - r["dep"]).total_seconds() / 60)
    best = min(rows, key=lambda r: (tot(r), r["wait"]))
    print(f'{A} to {B} changing at {M}, {rows[0]["dep"]:%A %d %B}: ' + "; ".join(
        f'the {hm(r["dep"])} {r["l1"]}' + (f' platform {r["p1"]}' if r["p1"] else "") + f', at {M} {hm(r["mid"])}, {r["wait"]} min to change, the {hm(r["dep2"])} {r["l2"]}'
        + (f' platform {r["p2"]}' if r["p2"] else "") + f', arriving {hm(r["arr"])} ({span(tot(r))})' + (f', running {r["late"]} min late' if r["late"] else "") for r in rows) + ".")
    print(f'Shortest: the {hm(best["dep"])} {best["l1"]} with the {hm(best["dep2"])} {best["l2"]}, {span(tot(best))} with {best["wait"]} min to change.')
    body = [f'<h1 data-view="card">{html.escape(A)} → {html.escape(B)}</h1>',
            f'<p class="muted">Change at {html.escape(M)} · {rows[0]["dep"]:%a %d %b} · opentransportdata.swiss, looked up {dt.datetime.now():%H:%M}</p>',
            "<table><tr><th>Leave</th><th>Train</th><th>" + html.escape(M) + "</th><th>Wait</th><th>Onward</th><th>Train</th><th>Arrive</th><th>Total</th></tr>" + "".join(
                f'<tr><td class="num">{hm(r["dep"])}</td><td>{html.escape(r["l1"])}{" · pl. " + html.escape(str(r["p1"])) if r["p1"] else ""}</td><td class="num">{hm(r["mid"])}</td>'
                f'<td class="num">{r["wait"]} min</td><td class="num">{hm(r["dep2"])}</td><td>{html.escape(r["l2"])}{" · pl. " + html.escape(str(r["p2"])) if r["p2"] else ""}</td>'
                f'<td class="num">{hm(r["arr"])}</td><td class="num">{span(tot(r))}{" ★" if r is best else ""}</td></tr>' for r in rows) + "</table>"]
    write(page or f"trains-{slug(A, B)}-by-{slug(M)}.html", body)


def connections(frm, to, at, date, arrive, n, page, via=None, only=None):
    try:
        d = get("connections", **{"from": frm, "to": to, "time": at, "date": date, "isArrivalTime": 1 if arrive else None, "limit": n, "via[]": via,
                                  "transportations[]": only})
    except Exception as e:
        sys.exit(f"connection lookup failed for {frm} to {to}: {e}")
    cs = d.get("connections") or []
    if not cs:
        hint = [f'"{x}": {"; ".join(alt) or "nothing like it"}' for x, alt in ((frm, near(frm)), (to, near(to))) if not alt or alt[0].lower() != x.lower()]
        sys.exit(f"No connection found from {frm} to {to}." + (" Not placed: " + " | ".join(hint) + "." if hint else " Try another time or a nearby stop."))
    a_name, b_name = (d.get("from") or {}).get("name") or frm, (d.get("to") or {}).get("name") or to
    said, rows = [], []
    for c in cs:
        dep, arr = when(c["from"].get("departure")), when(c["to"].get("arrival"))
        dl, ls = late(c["from"]), legs(c)
        rides = [t for k, t in ls if k == "ride"]
        first = next((s for s in c.get("sections") or [] if s.get("journey")), None)
        lead = next((t for k, t in ls[:1] if k == "walk"), "")
        ch = max(0, len(rides) - 1)
        how = "direct" if not ch else f'{ch} change{"s" if ch > 1 else ""}'
        names = [line_name(s["journey"]) for s in c.get("sections") or [] if s.get("journey")]
        lines = ", then ".join(names) or "on foot"
        ride = "on foot"
        if first:
            fd = first["departure"]; pl = platform(fd)
            ride = f'the {hm(when(fd.get("departure")))} {names[0]} from {(fd.get("station") or {}).get("name") or "?"}' + (f" platform {pl}" if pl else "") \
                + (", changing to " + ", then ".join(names[1:]) if names[1:] else "")
        said.append((f"leave {hm(dep)}, {lead}, then " if lead else "") + ride + f', arriving {hm(arr)} ({span(minutes(c.get("duration")))}, {how})' + (f", running {dl} min late" if dl else ""))
        ws = waits(c)
        rows.append((hm(dep), hm(arr), span(minutes(c.get("duration"))), how, lines, dl, ls, "; ".join(f"{w} min at {p}" for w, p in ws)))
    day = when(cs[0]["from"].get("departure"))
    print(f"{a_name} to {b_name}, {day:%A %d %B}: " + "; ".join(said[:3]) + ".")
    if len(said) > 3:
        print("Later: " + "; ".join(f"{r[0]} to {r[1]}" for r in rows[3:]) + ".")
    if any(r[7] for r in rows):
        print("Time to change: " + "; ".join(f"the {r[0]}: {r[7]}" for r in rows if r[7]) + ".")
    body = [f'<h1 data-view="card">{html.escape(a_name)} → {html.escape(b_name)}</h1>',
            f'<p class="muted">opentransportdata.swiss · {day:%a %d %b} · looked up {dt.datetime.now():%H:%M}</p>',
            "<table><tr><th>Leave</th><th>Arrive</th><th>Time</th><th>Changes</th><th>With</th><th>Change time</th><th>Late</th></tr>"
            + "".join(f'<tr><td class="num">{d0}</td><td class="num">{a0}</td><td class="num">{du}</td><td>{html.escape(how)}</td>'
                      f'<td>{html.escape(ln)}</td><td>{html.escape(wt)}</td><td class="num">{("+" + str(dl)) if dl else ""}</td></tr>' for d0, a0, du, how, ln, dl, _, wt in rows) + "</table>",
            f"<h2>The {rows[0][0]} in steps</h2>", "<ul>" + "".join(f"<li>{html.escape(t)}</li>" for _, t in rows[0][6]) + "</ul>"]
    write(page or f"trains-{slug(a_name, b_name)}.html", body)


if args[:1] in (["help"], ["--help"]):
    print(__doc__)
    sys.exit(0)
n, page, at, date = opt("--n"), opt("--page"), opt("--at"), opt("--date")
arrive, stop = opt("--arrive", flag=True), opt("--board")
via, mid, least, only = opt("--via"), opt("--change"), opt("--min-change"), opt("--only")
line, calls, day = opt("--line"), opt("--calls-at"), opt("--day", flag=True)
KINDS = ("train", "tram", "bus", "ship", "cableway")
only = [k.strip().lower() for k in only.split(",") if k.strip()] if only else []
if [k for k in only if k not in KINDS]:
    sys.exit("--only takes: " + ", ".join(KINDS) + " (several with commas).")
try:
    least = int(least) if least else 2
except ValueError:
    sys.exit("--min-change takes minutes as a number.")
if at and not re.fullmatch(r"\d{1,2}:\d{2}", at):
    sys.exit("--at takes a time as HH:MM, such as 23:30.")
if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
    sys.exit("--date takes a day as YYYY-MM-DD.")
try:
    n = int(n) if n else None
except ValueError:
    sys.exit("--n takes a number.")
if stop:
    board(stop, max(1, min(40, n or 8)), page, at, date, only, line, calls, day)
else:
    low = [a.lower() for a in args]
    if "to" in low:
        i = low.index("to"); frm, to = " ".join(args[:i]).strip(), " ".join(args[i + 1:]).strip()
    elif len(args) == 2:
        frm, to = args
    else:
        frm = to = ""
    if not frm or not to:
        sys.exit('Usage: trains.py "FROM" to "TO" [--at HH:MM] [--date YYYY-MM-DD] [--arrive] [--n 4] [--via STOP] [--change STOP] [--only train]   or   '
                 'trains.py --board "STOP" [--n 8] [--line L7] [--calls-at STOP] [--day]')
    if mid:
        halves(frm, mid, to, at, date, max(1, min(14, n or 6)), page, only, least)
    else:
        connections(frm, to, at, date, arrive, max(1, min(16, n or 4)), page, via, only)
