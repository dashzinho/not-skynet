"""What Assistant did for them today: "what did you do today?", "what have you been up to?", "anything waiting on me?".
One page (my-day.html) and one or two sentences: what was asked and answered, what he did on his own (scheduled
work, watches that came true, helpers), what he repaired in himself, and what is waiting on them.

    dayreport.py [today|yesterday|YYYY-MM-DD]

Read from his own records only (the log, the repair record, the undo journal, watches, reminders, open items):
nothing is asked of the model. The first lines printed are the ones to say."""
import datetime as dt, html, json, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

E = lambda s: html.escape(str(s), quote=True)


def day_lines(day):
    """The log lines of one day, from both log files (a '--- day YYYY-MM-DD' line starts each day)."""
    out, cur = [], None
    for f in (P.LOG_OLD, P.LOG):
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for ln in fh:
                    m = re.match(r"\d\d:\d\d:\d\d --- day (\d{4}-\d\d-\d\d)", ln)
                    if m:
                        cur = m.group(1); continue
                    if cur == day:
                        out.append(ln.rstrip("\n"))
        except OSError:
            pass
    return out


jsonl = P.read_jsonl      # (16 Dec 2026: the one reader, notskynet_paths.read_jsonl)


def read_json(path, default):
    try:
        return json.load(open(path, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def gather(day):
    L = day_lines(day)
    start = dt.datetime.strptime(day, "%Y-%m-%d").timestamp()
    end = start + 86400
    body = lambda ln: ln[9:]
    tm = lambda ln: ln[:5]
    g = {"day": day, "asked": 0, "instant": 0, "pages": [], "scheduled": [], "missed": [], "watches": [], "helpers": [], "repairs": [], "typed": 0, "dictations": 0,
         "undone": [], "docked": [], "restarts": 0, "said": 0}
    for ln in L:
        b = body(ln)
        if b.startswith("submit ("):
            g["asked"] += 1
        elif b.startswith(("local action:", "local answer", "display command:", "instant command:")):
            g["instant"] += 1
            m = re.match(r"local action: put (.+?) ->", b)
            if m:
                g["docked"].append(m.group(1))
        elif b.startswith("reply:"):
            g["said"] += 1
        elif re.match(r"stage: (\S+\.html)", b):
            p = re.match(r"stage: (\S+\.html)", b).group(1)
            if p not in g["pages"] and p != "my-day.html":
                g["pages"].append(p)
        elif b.startswith("scheduled: "):
            g["scheduled"].append((tm(ln), b[11:].strip()))
        elif b.startswith("scheduled (exact) done: "):
            g["scheduled"].append((tm(ln), b[24:].strip()))
        elif b.startswith("schedule: ") and "missed" in b:
            for one in b[10:].replace("missed while not running: ", "").split("; "):
                one = one.strip()
                if one and one not in g["missed"]:
                    g["missed"].append(one)
        elif b.startswith("watch: came true: "):
            g["watches"].append((tm(ln), b[18:].strip()))
        elif b.startswith("helper done: "):
            g["helpers"].append((tm(ln), re.sub(r" \(.*$", "", b[13:]).strip()))
        elif b.startswith("dictation: typed "):
            m = re.match(r"dictation: typed (\d+)", b)
            g["typed"] += int(m.group(1)) if m else 0
            g["dictations"] += 1
        elif b.startswith("--- server start"):
            g["restarts"] += 1
        elif b.startswith("undo: done"):
            g["undone"].append(b[11:].strip(": "))
    # repairs: his own record, one line per kind of trouble
    seen = {}
    # (15 Dec 2026: only what he repaired. A row with "repair": false is a report, a page that did not fit, a routine
    # that did not finish: it was counted in "I dealt with N problems of my own" and listed under "Repairs in myself".
    # A row from before the field counts as it did: engine/run/heal.js, evolve/selfreport.py.)
    for h in jsonl(P.data("heal.jsonl")):
        if start <= h.get("t", 0) < end and h.get("repair") is not False:
            k = (h.get("part"), re.sub(r"\d+", "N", str(h.get("why"))[:60]))
            seen.setdefault(k, {"part": h.get("part"), "why": str(h.get("why"))[:200], "action": str(h.get("action") or "")[:120], "n": 0})["n"] += 1
    g["repairs"] = list(seen.values())
    # waiting on them
    now = time.time()
    g["watching"] = [w.get("name") for w in read_json(P.data("watches.json"), []) if isinstance(w, dict)]
    g["reminders"] = [(dt.datetime.fromtimestamp(r["due"]).strftime("%a %H:%M"), r.get("text", "")) for r in read_json(P.data("reminders.json"), []) if r.get("due", 0) > now]
    import openitems
    g["open"] = openitems.asked_of_them()
    g["undo"] = [e for e in jsonl(P.data("undo.jsonl")) if start <= e.get("t", 0) < end and e.get("kind") != "final"]
    # how each thing he ran by himself turned out (state/logs/unattended.jsonl, written as each scheduled request ends)
    g["outcomes"] = [(time.strftime("%H:%M", time.localtime(e["t"])), str(e.get("name") or ""), re.sub(r"\s+", " ", re.sub(r"[*_`#]+", "", str(e.get("text") or ""))).strip()[:220], e.get("told") or "quiet")
                     for e in jsonl(P.data("unattended.jsonl")) if start <= e.get("t", 0) < end and e.get("name")]
    # (a finding kept and then sent to their phone is two lines of one finding: its last state stands)
    one = {}
    for o in g["outcomes"]:
        one[(o[1], o[2][:80])] = o
    g["outcomes"] = sorted(one.values())
    # what has to be paid, renewed or replaced within a week (mind/admin.py)
    g["paperwork"] = []
    try:
        sys.path.insert(0, P.MIND)
        import admin
        g["paperwork"] = [(n, admin.phrase(x)) for n, x in admin.due_items(admin.load(), 7)]
    except Exception:
        pass
    return g


def nice_page(p):
    return p.replace(".html", "").replace("-", " ")


def words(g):
    """The sentences to say: the day in one, what waits in another."""
    today = g["day"] == time.strftime("%Y-%m-%d")
    when = "Today" if today else "That day"
    own = len(g["scheduled"]) + len(g["watches"]) + len(g["helpers"])
    bits = []                     # (how much they asked, and what he put right in himself, are on the page: nobody wants to hear the count)
    if own:
        parts = []
        if g["scheduled"]:
            parts.append(f"{len(g['scheduled'])} scheduled job{'s' if len(g['scheduled']) > 1 else ''}")
        if g["helpers"]:
            parts.append(f"{len(g['helpers'])} piece{'s' if len(g['helpers']) > 1 else ''} of background work")
        if g["watches"]:
            parts.append(f"{len(g['watches'])} thing{'s' if len(g['watches']) > 1 else ''} I was watching for")
        bits.append("I ran " + " and ".join(parts) + " on my own")
    if g["typed"]:
        bits.append(f"I typed {g['typed']} characters for you")
    line = f"{when} " + (", ".join(bits[:-1]) + " and " + bits[-1] if len(bits) > 1 else bits[0]) + "." if bits else f"{when} it was only what you asked me for." if g["asked"] + g["instant"] else f"{when} was quiet: nothing asked, nothing run."
    if g["missed"]:
        line += f" {len(g['missed'])} scheduled job{'s' if len(g['missed']) > 1 else ''} did not run."
    second = ""
    found = [o for o in g.get("outcomes", []) if o[3] in ("said", "kept", "phone")]
    if found:
        line += f" {len(found)} of them found something for you."
    if g["open"] or g.get("paperwork"):
        n = len(g["open"]) + len(g.get("paperwork", []))
        second = f"Waiting on you: {n} thing{'s' if n > 1 else ''}" + (f", first {g['paperwork'][0][1]}" if g.get("paperwork") else "") + "."
    elif g["watching"] or g["reminders"]:
        second = "Nothing is waiting on you" + (f"; I am still watching for {', '.join(g['watching'][:3])}" if g["watching"] else "") + "."
    else:
        second = "Nothing is waiting on you."
    return line, second


def page(g):
    d = dt.datetime.strptime(g["day"], "%Y-%m-%d")
    h = [f"<h1>My day for you</h1><p class='muted'>{d:%A} {d.day} {d:%B}. From my own records.</p>"]
    stat = lambda label, value, note="", tone="": f'<div class="stat" data-label="{E(label)}" data-value="{E(value)}"' + (f' data-note="{E(note)}"' if note else "") + (f' data-tone="{tone}"' if tone else "") + "></div>"
    h.append('<div class="stats">' + stat("You asked", g["asked"] + g["instant"], f"{g['instant']} answered at once" if g["instant"] else "")
             + stat("On my own", len(g["scheduled"]) + len(g["watches"]) + len(g["helpers"]), "scheduled, watched, background")
             + stat("Pages shown", len(g["pages"]))
             + stat("Repairs", len(g["repairs"]), "in myself", "warn" if g["repairs"] else "good")
             + stat("Waiting on you", len(g["open"]), "", "bad" if g["open"] else "good") + "</div>")
    rows = []
    how = {"said": "told you", "kept": "kept for you", "phone": "sent to your phone", "quiet": "nothing for you"}
    out = {}
    for t, n, text, told in g.get("outcomes", []):
        out.setdefault(n, []).append((t, f"{how.get(told, told)}: {text}" if text else how.get(told, told)))
    for t, n in g["scheduled"]:
        # the result of this run: the first one recorded at or after its start
        res = next((x for x in out.get(n, []) if x[0] >= t), None)
        if res:
            out[n].remove(res)
        rows.append((t, "Scheduled", n + (f" ({res[1]})" if res else "")))
    for t, n in g["helpers"]:
        rows.append((t, "Background work", n))
    for t, n in g["watches"]:
        rows.append((t, "Watch came true", re.sub(r" \([a-z-]+\)$", "", n)))
    if rows:
        h.append("<h2>What I did on my own</h2><table><tr><th>When</th><th>What</th><th></th></tr>" + "".join(
            f"<tr><td class='num'>{E(t)}</td><td>{E(k)}</td><td>{E(n)}</td></tr>" for t, k, n in sorted(rows)) + "</table>")
    did = []
    if g["typed"]:
        did.append(f"Typed {g['typed']} characters for you in {g['dictations']} go{'es' if g['dictations'] != 1 else ''}")
    if g["docked"]:
        did.append("Put on my screen: " + ", ".join(dict.fromkeys(g["docked"])))
    for e in g["undo"][-6:]:
        if e.get("kind") in ("moved", "workspace"):
            did.append(str(e.get("what", "")).capitalize() + (" (undone)" if e.get("undone") is True else ""))
    if g["pages"]:
        did.append("Showed: " + ", ".join(nice_page(p) for p in g["pages"][:10]) + (f" and {len(g['pages']) - 10} more" if len(g["pages"]) > 10 else ""))
    if did:
        h.append("<h2>With you</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in did) + "</ul>")
    wait = [f"<li><b>{E(text)}</b>{' <span class=\"bad\">overdue</span>' if n < 0 else ''}</li>" for n, text in g.get("paperwork", [])]
    for o in g["open"]:
        wait.append(f"<li><b>{E(o.get('problem') or o.get('key'))}</b>" + (f" <span class='muted'>{E(o.get('note') or '')}</span>" if o.get("note") else "") + "</li>")
    h.append("<h2>Waiting on you</h2>" + ("<ul>" + "".join(wait) + "</ul>" if wait else '<div class="callout">Nothing.</div>'))
    if g["missed"]:
        h.append("<h2>Not done</h2><ul>" + "".join(f"<li>{E(m)}</li>" for m in g["missed"][:10]) + "</ul>")
    later = [f"<li>Watching for: {E(w)}</li>" for w in g["watching"]] + [f"<li>Reminder {E(t)}: {E(x)}</li>" for t, x in g["reminders"]]
    if later:
        h.append("<h2>Still to come</h2><ul>" + "".join(later) + "</ul>")
    if g["repairs"]:
        h.append("<h2>Repairs in myself</h2><table><tr><th>Part</th><th>What happened</th><th>What I did</th></tr>" + "".join(
            f"<tr><td>{E(r['part'])}</td><td>{E(r['why'])}{f' (x{r_n})' if (r_n := r['n']) > 1 else ''}</td><td>{E(r['action'])}</td></tr>" for r in g["repairs"][:12]) + "</table>")
    if g["restarts"] > 1:
        h.append(f"<p class='muted'>I was restarted {g['restarts']} times.</p>")
    return "".join(h)


def main(a):
    day = time.strftime("%Y-%m-%d")
    if a and a[0] == "yesterday":
        day = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    elif a and re.fullmatch(r"\d{4}-\d\d-\d\d", a[0]):
        day = a[0]
    g = gather(day)
    line, second = words(g)
    # (asked aloud on a day with nothing done unasked: "it was only what you asked me for" tells them nothing. The mind was there, and says what)
    if "--or-mind" in a and "only what you asked me for" in line:
        P.page("my-day.html", page(g))
        return 1
    print(line)
    print(second)
    P.page("my-day.html", page(g))
    if "only what you asked me for" in line:
        print("(For you, not to be read out: that first line tells them nothing. Say from your conversation and journal what you did together, the two or three things that mattered.)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
