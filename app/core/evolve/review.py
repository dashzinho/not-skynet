"""Weekly review of what Assistant did: reads actions.log, writes display page weekly-review.html, appends a line to reviews.jsonl.
Usage: review.py [days]   (default 7). Spoken summary is printed on stdout."""
import collections, datetime as dt, html, json, re, sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
days = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 7
since = dt.datetime.now() - dt.timedelta(days=days)
rows = []
try:
    for l in open(P.data("actions.log"), encoding="utf-8", errors="replace"):
        m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\s+(\S+)\s+(.*)", l.strip())
        if m and dt.datetime.strptime(m[1], "%Y-%m-%d %H:%M:%S") >= since: rows.append((m[1], m[2], m[3]))
except OSError: pass
kinds = collections.Counter(k for _, k, _ in rows)
blocked = [t for _, k, t in rows if k.endswith("?")]
confirmed = [t for _, k, t in rows if k.endswith("*")]
edits = collections.Counter(t.strip("'\"") for _, k, t in rows if k in ("Write", "Edit"))
firstw = collections.Counter((t.strip("'\"").split() or ["?"])[0] for _, k, t in rows if k in ("Bash", "PowerShell"))
sec = lambda title, items: f"<h2>{title}</h2>" + ("<ul>" + "".join(f"<li>{html.escape(str(i))}</li>" for i in items) + "</ul>" if items else "<p class='muted'>None</p>")
page = (f"<h1>Weekly review</h1><p class='muted'>{len(rows)} logged actions in the last {days} days</p>"
        + sec("By type", [f"{k}: {n}" for k, n in kinds.most_common()])
        + sec("Most used commands", [f"{k}: {n}" for k, n in firstw.most_common(8)])
        + sec("Files edited most", [f"{k}: {n}" for k, n in edits.most_common(8)])
        + sec("Blocked by the safety check", blocked[-10:]) + sec("Confirmed by you", confirmed[-10:]))
P.page("weekly-review.html", page, quiet=True)
open(P.data("reviews.jsonl"), "a", encoding="utf-8").write(json.dumps({"at": dt.datetime.now().isoformat(timespec="minutes"), "days": days, "actions": len(rows), "blocked": len(blocked), "kinds": dict(kinds)}) + "\n")
print(f"{len(rows)} actions in {days} days, {len(blocked)} blocked, {len(confirmed)} confirmed. Top commands: {', '.join(k for k, _ in firstw.most_common(3)) or 'none'}. Page: weekly-review.html")
