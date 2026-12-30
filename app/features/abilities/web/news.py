"""Latest news on a company, stock, index or topic, in one call (Google News search, no key). Prints the headlines to
speak from and writes a display card. Usage: news.py "nvidia" [more words] [--n 6] [--days 3] [--page name.html]
news.py --top: the day's first stories with their pictures, a line of JSON each (for the catch-up, features/presence/catchup.js)."""
import datetime as dt, email.utils, html, json, os, re, sys, urllib.parse, urllib.request
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
args = sys.argv[1:]
def opt(name, default):
    if name in args:
        i = args.index(name); v = args[i + 1] if i + 1 < len(args) else default; del args[i:i + 2]; return v
    return default
TOP, PICTURES = "https://feeds.bbci.co.uk/news/world/rss.xml", re.compile(r"https://ichef\.bbci\.co\.uk/[\w./-]+")
def top(most=4):
    """(a feed is what others wrote: no more of it than this, and a picture only from its own house)"""
    try:
        raw = P.fetch(TOP, timeout=5, raw=True, max_bytes=500000)
        if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
            return
        items = ET.fromstring(raw).findall("./channel/item")
    except Exception:
        return                                  # (no network: nothing is said of it)
    day, shown = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=30), 0
    for it in items:
        title, link = (it.findtext("title") or "").strip(), (it.findtext("link") or "").split("?")[0]
        try:
            fresh = email.utils.parsedate_to_datetime(it.findtext("pubDate")) > day
        except Exception:
            fresh = False
        if not title or not fresh or not re.match(r"https://www\.bbc\.(?:co\.uk|com)/news/", link) or re.match(r"(?i)watch:|listen:|quiz|in pictures", title):
            continue
        pic = next((e.get("url") or "" for e in it.iter() if e.tag.endswith("}thumbnail")), "")
        print(json.dumps({"id": link, "kind": "NEWS", "text": title, "more": (it.findtext("description") or "").strip()[:240], "link": link,
                          "image": pic.replace("/240/", "/480/") if PICTURES.fullmatch(pic) else "", "minor": True}, ensure_ascii=False))
        shown += 1
        if shown == most:
            return
if "--top" in args:
    top(); sys.exit(0)
n, days, page = int(opt("--n", 6)), int(opt("--days", 3)), opt("--page", None)
q = " ".join(args).strip()
if not q:
    sys.exit(__doc__)
DISPLAY = P.DISPLAY
url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": f"{q} when:{days}d", "hl": "en-US", "gl": "US", "ceid": "US:en"})
try:
    raw = P.fetch(url, timeout=12, raw=True)
    items = ET.fromstring(raw).findall("./channel/item")
except Exception as e:
    sys.exit(f"news lookup failed: {e}")
rows, seen = [], set()
now = dt.datetime.now(dt.timezone.utc)
for it in items:
    title = (it.findtext("title") or "").strip()
    src = (it.findtext("source") or "").strip()
    if src and title.endswith(" - " + src):
        title = title[: -len(src) - 3]
    key = re.sub(r"\W+", " ", title.lower())[:60]
    if not title or key in seen:
        continue
    seen.add(key)
    try:
        when = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
    except Exception:
        when = None
    ago = ""
    if when:
        h = (now - when).total_seconds() / 3600
        ago = f"{int(h * 60)} min ago" if h < 1 else f"{int(h)} h ago" if h < 24 else f"{int(h // 24)} d ago"
    rows.append((title, src, ago, it.findtext("link") or ""))
    if len(rows) >= n:
        break
if not rows:
    sys.exit(f"No news found for {q} in the last {days} days.")
name = page or "news-" + re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")[:40] + ".html"
body = [f'<h1 data-view="card">News: {html.escape(q)}</h1>', f'<p class="muted">Last {days} days · Google News · {dt.datetime.now():%H:%M}</p>', "<table>"]
for t, s, a, link in rows:
    body.append(f'<tr><td><a href="{html.escape(link)}">{html.escape(t)}</a> <small>{html.escape(s)}</small></td><td class="num muted">{html.escape(a)}</td></tr>')
body.append("</table>")
os.makedirs(DISPLAY, exist_ok=True)
open(os.path.join(DISPLAY, name), "w", encoding="utf-8").write("\n".join(body))
for t, s, a, _ in rows:
    print(f"- {t} ({s}, {a})")
print(f"Display page written: {name}. Read the headlines yourself and say what actually matters in a sentence or two.")
