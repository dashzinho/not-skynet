"""What is still open between them and Assistant: a question of his that got no answer, something he said he would do or
find out, something they said they would do or tell him. Kept so that it comes back at a sensible moment instead of
being lost when the talk moves on.

    threads.py list                 the open ones, a line to say first, and a page (open-threads.html)
    threads.py add KIND "TEXT"      KIND: asked (he asked them), promised (he said he would), theirs (they said they would)
    threads.py close ID "why"       settled, answered, no longer matters (ID: its number in the list, or its id)
    threads.py raised ID            (the app) it was brought up once more; after three times unanswered it is let go

Kept in the brain (threads.json): at most twenty open, five days each. The app adds what it can see by itself
(mind/threads.js); the mind closes what is settled and may add what only it understood."""
import html, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("tracking", "threads.json")
KEEP_DAYS, MAX_OPEN, MAX_RAISED = 5, 20, 3
KINDS = {"asked": "I asked you", "promised": "I said I would", "theirs": "You said you would"}


def load():
    try:
        d = json.load(open(FILE, encoding="utf-8"))
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def save(items):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    json.dump(items[-200:], open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def words(t):
    return {w for w in re.findall(r"[a-z0-9]{3,}", str(t).lower())}


def same(a, b):
    wa, wb = words(a), words(b)
    return bool(wa and wb) and len(wa & wb) >= 0.7 * min(len(wa), len(wb))


def tidy(items):
    """What is too old, or was brought up three times and never taken up, is let go. Returns whether anything changed."""
    now, changed = time.time(), False
    for e in items:
        if e.get("closed"):
            continue
        if now - e["at"] > KEEP_DAYS * 86400:
            e["closed"] = {"at": now, "why": "too old"}; changed = True
        elif len(e.get("raised") or []) >= MAX_RAISED:
            e["closed"] = {"at": now, "why": "brought up three times, never taken up"}; changed = True
    live = [e for e in items if not e.get("closed")]
    for e in live[:-MAX_OPEN]:
        e["closed"] = {"at": now, "why": "pushed out by newer ones"}; changed = True
    return changed


def open_items():
    items = load()
    if tidy(items):
        save(items)
    return items, [e for e in items if not e.get("closed")]


def ago(t):
    s = max(0, time.time() - t)
    return "just now" if s < 120 else f"{round(s / 60)} minutes ago" if s < 5400 else f"{round(s / 3600)} hours ago" if s < 129600 else f"{round(s / 86400)} days ago"


def add(kind, text):
    text = re.sub(r"\s+", " ", str(text)).strip()[:300]
    if kind not in KINDS or len(text) < 8:
        return None
    items, live = open_items()
    if any(e["kind"] == kind and same(e["text"], text) for e in live):
        return None
    e = {"id": f"t{int(time.time() * 1000) % 100000000:08d}", "at": round(time.time(), 1), "kind": kind, "text": text, "raised": []}
    items.append(e)
    tidy(items)
    save(items)
    return e


def pick(items, live, ref):
    ref = str(ref).strip()
    if ref.isdigit() and 1 <= int(ref) <= len(live):
        return live[int(ref) - 1]
    return next((e for e in items if e["id"] == ref), None)


def main(a):
    if not a or a[0] == "list":
        items, live = open_items()
        if not live:
            print("Nothing is open between us.")
        else:
            n = len(live)
            print(f"{n} thing{'s are' if n != 1 else ' is'} still open between us. The oldest, from {ago(live[0]['at'])}: {KINDS[live[0]['kind']]}: {live[0]['text'][:140]}")
            for i, e in enumerate(live, 1):
                print(f"{i}. [{e['kind']}] {e['text']} ({ago(e['at'])}{', brought up ' + str(len(e['raised'])) + ' times' if e.get('raised') else ''}; id {e['id']})")
        E = lambda s: html.escape(str(s))
        page = "<h1>Open between us</h1><p class='muted'>Questions without an answer, and what either of us said we would do. I bring one back when it fits; say it is done and it goes.</p>"
        page += ("<table><tr><th></th><th>What</th><th>Since</th></tr>" + "".join(
            f"<tr><td>{E(KINDS[e['kind']])}</td><td>{E(e['text'])}</td><td>{E(ago(e['at']))}</td></tr>" for e in live) + "</table>") if live else '<div class="callout">Nothing.</div>'
        P.page("open-threads.html", page)
        return 0
    if a[0] == "add" and len(a) >= 3:
        e = add(a[1], " ".join(a[2:]))
        print(f"Kept ({e['id']})." if e else "Not kept: it is already there, or too short, or not a kind I know (asked, promised, theirs).")
        return 0
    if a[0] in ("close", "raised") and len(a) >= 2:
        items, live = open_items()
        e = pick(items, live, a[1])
        if not e:
            print(f"There is no open thread {a[1]}."); return 1
        if a[0] == "close":
            e["closed"] = {"at": time.time(), "why": " ".join(a[2:])[:160] or "settled"}
            print("Closed.")
        else:
            e.setdefault("raised", []).append(round(time.time()))
        tidy(items)
        save(items)
        return 0
    if a[0] == "json":
        items, live = open_items()
        print(json.dumps(live, ensure_ascii=False)); return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
