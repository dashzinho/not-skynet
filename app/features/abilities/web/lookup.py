"""Fast web lookup in ONE call: search, then read the top pages as plain text.

    python lookup.py "query" [--pages N] [--chars N] [--search-only]

Prints the top results (title, url, snippet) and then the readable text of the first N pages (default 2),
trimmed to --chars each (default 2500). Pages that need JavaScript return little text; the note says so.
Uses DuckDuckGo (no key, no browser). Takes about 2 to 4 seconds."""
import argparse, html, re, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor

import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def get(url, timeout=12):
    return P.fetch(url, timeout=timeout, max_bytes=1_500_000)


def search(q, n=6):
    page = get("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(q))
    out = []
    for blk in re.findall(r'<div class="result[^"]*results_links.*?</div>\s*</div>', page, re.S):
        a = re.search(r'class="result__a" href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
        if not a:
            continue
        href = a.group(1)
        m = re.search(r"uddg=([^&]+)", href)
        url = urllib.parse.unquote(m.group(1)) if m else href
        if "duckduckgo.com/y.js" in url or "ad_provider" in href:
            continue                                   # sponsored result
        sn = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', blk, re.S)
        clean = lambda t: html.unescape(re.sub(r"<[^>]+>", "", t)).strip()
        out.append((clean(a.group(2)), url, clean(sn.group(1)) if sn else ""))
        if len(out) >= n:
            break
    return out


def text_of(url, limit):
    try:
        h = get(url)
    except Exception as e:
        return f"(could not open: {e})"
    h = re.sub(r"(?is)<(script|style|noscript|svg|header|footer|nav|form|aside).*?</\1>", " ", h)
    t = re.sub(r"(?s)<[^>]+>", " ", h)
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    if len(t) < 300:
        return "(very little text: this page probably needs JavaScript, try another result)"
    return t[:limit]


ap = argparse.ArgumentParser()
ap.add_argument("query"); ap.add_argument("--pages", type=int, default=2); ap.add_argument("--chars", type=int, default=2500)
ap.add_argument("--search-only", action="store_true")
a = ap.parse_args()
try:
    res = search(a.query)
except Exception as e:
    sys.exit(f"search failed: {e}")
if not res:
    sys.exit("no results")
print("RESULTS")
for i, (t, u, s) in enumerate(res, 1):
    print(f"{i}. {t}\n   {u}\n   {s}")
if not a.search_only:
    with ThreadPoolExecutor(4) as ex:
        texts = list(ex.map(lambda r: text_of(r[1], a.chars), res[:a.pages]))
    for i, ((t, u, _), tx) in enumerate(zip(res, texts), 1):
        print(f"\nPAGE {i}: {u}\n{tx}")
