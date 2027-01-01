"""What is wrong or missing and not settled yet, carried from day to day, so a problem seen "again" does not start from
nothing each time (23 Nov 2026: "the hook blocked a chained Bash call, a false positive again", and nothing carried it on).

  openitems.py list                                     every open one, the oldest and most seen first
  openitems.py seen KEY "the problem" [--evidence "numbers, an example"] [--needs him] [--framework]
                                                        seen (again): added, or counted once more (once a day at most);
                                                        --needs him: it waits for his decision;
                                                        --framework: it is for the product itself, which the assistant never
                                                        changes: a fault in it, or something made for this person that
                                                        others could use too
  openitems.py framework                                that list: what a person who works on the product can pick from
  openitems.py close KEY --how fixed|asked|refused|dropped ["what was done"]
                                                        refused: they said no, and it stays closed for good; dropped: it
                                                        turned out to be nothing
  openitems.py reopen KEY                               they took their no back
  openitems.py due                                      what must not wait any longer: seen on three nights or more (settle
                                                        it tonight, or put the question to him), and what waits for him

KEY is a short stable name for the problem (guard-chained-bash, idle-after-5-min). Kept in the person's own folder
(open-items.json), never in the product. Prints one line of JSON."""
import datetime as dt, json, os, re, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("open-items.json")
DUE_AFTER = 3            # nights a problem may be seen before it must be acted on
KEEP_CLOSED = 60         # days a closed one is kept (so a problem that comes back is recognised)


class Unreadable(Exception):
    pass


def load():
    """The items. A file that is there but cannot be read is never treated as empty (the next save would wipe it):
    it is kept aside and the caller is told."""
    if not os.path.exists(FILE):
        return []
    try:
        with open(FILE, encoding="utf-8-sig") as f:
            d = json.load(f)
        if not isinstance(d, list):
            raise ValueError("not a list")
    except (OSError, ValueError) as e:
        aside = FILE + time.strftime(".unreadable-%Y%m%d-%H%M%S")
        try:
            os.replace(FILE, aside)
        except OSError:
            aside = FILE
        raise Unreadable(f"open-items.json could not be read ({e}); kept as {os.path.basename(aside)}, starting a new list")
    out = []
    for x in d:                                           # a hand-edited entry missing a field is repaired, not a crash
        if isinstance(x, dict) and x.get("key"):
            x.setdefault("problem", ""); x.setdefault("status", "open")
            x["nights"] = [n for n in (x.get("nights") or []) if isinstance(n, str)]
            x.setdefault("first", x["nights"][0] if x["nights"] else dt.date.today().isoformat())
            out.append(x)
    return out


def attended():
    return os.environ.get("NOTSKYNET_UNATTENDED") != "1"


NOT_THEIRS = "nobody attends this run: an answer is theirs to give"


def final(x):
    """Closed with their no: for good. (26 Dec 2026: a no was closed as "dropped", the word also used for what turned
    out to be nothing, and either came back as open the next time the problem was seen. An older entry is told by
    having waited for them.)"""
    return x.get("status") == "closed" and (x.get("how") == "refused" or (x.get("how") == "dropped" and bool(x.get("needs_him"))))


def reopen(key):
    if not attended():
        return {"ok": False, "error": NOT_THEIRS}
    items, key = load(), slug(key)
    it = next((x for x in items if x["key"] == key and final(x)), None)
    if it is None:
        return {"ok": False, "error": f"they said no to nothing called {key!r}"}
    it.update(status="open", closed=None, how=None)
    it.pop("needs_him", None)
    save(items)
    return {"ok": True, "reopened": key}


def save(items):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = f"{FILE}.{os.getpid()}.tmp"                      # its own name: two calls at once never share one
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
    for i in range(20):                                   # Windows refuses a replace while another call holds the file
        try:
            os.replace(tmp, FILE)
            return
        except PermissionError:
            time.sleep(0.05 * (i + 1))
    os.replace(tmp, FILE)


class _Lock:
    """One call at a time changes the list (read, change, write): two at once used to lose one's change."""
    def __enter__(self):
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        self.p = FILE + ".lock"
        t0 = time.time()
        while True:
            try:
                self.fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except (FileExistsError, PermissionError):     # PermissionError: Windows, while the last holder is removing it
                try:
                    if time.time() - os.path.getmtime(self.p) > 30:
                        os.remove(self.p)                # left by a call that died
                except OSError:
                    pass
                if time.time() - t0 > 15:
                    raise Unreadable("the list is busy (another call holds it)")
                time.sleep(0.03)

    def __exit__(self, *a):
        try:
            os.close(self.fd); os.remove(self.p)
        except OSError:
            pass


def slug(k):
    import unicodedata
    k = "".join(c for c in unicodedata.normalize("NFKD", str(k)) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", k.lower()).strip("-")[:60]


def one_line(text, limit):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def seen(key, problem, evidence="", needs_him=False, today=None, framework=False):
    today = today or dt.date.today().isoformat()
    items, key, problem = load(), slug(key), one_line(problem, 400)
    if not key:
        return {"ok": False, "error": "a key is needed (letters and digits)"}
    it = next((x for x in items if x["key"] == key), None)
    if it is None:
        if not problem:
            return {"ok": False, "error": f"no item {key!r} yet: say what the problem is", "open": [x["key"] for x in items if x.get("status") == "open"]}
        it = {"key": key, "problem": problem, "first": today, "nights": [], "evidence": [], "status": "open"}
        items.append(it)
    elif final(it):                                       # they said no to it: the night is counted, and nothing is asked again
        if today not in it["nights"]:
            it["nights"].append(today)
            save(items)
        return {"ok": True, "key": key, "nights": len(it["nights"]), "due": False, "refused": it.get("closed"),
                "for_you": f"refused on {it.get('closed')}: no fix for it, and not a word of it"}
    elif it.get("status") != "open":                      # it came back after it was closed
        it.update(status="open", reopened=today, closed=None, how=None, earlier=len(it.get("nights") or []), nights=[])
        it.pop("needs_him", None)                              # his earlier answer settled that; it is a problem again
    if problem:
        it["problem"] = problem
    if today not in it["nights"]:
        it["nights"].append(today)
    if evidence.strip():
        it["evidence"] = (it.get("evidence") or [])[-4:] + [f"{today}: {one_line(evidence, 300)}"]
    if needs_him:
        it["needs_him"] = True
    if framework:
        it["framework"] = True
    save(items)
    n = len(it["nights"])
    if it.get("framework"):
        return {"ok": True, "key": key, "nights": n, "due": False, "for_you": "kept; mended by a person, in some update, no day known. Say nothing of it unless they ask"}
    return {"ok": True, "key": key, "nights": n, "due": n >= DUE_AFTER or asks_him(it),
            # (not a sentence: what a tool hands him as one is spoken, and they had asked nothing about it)
            "for_you": "due: settle it tonight, or put the question to them" if n >= DUE_AFTER else "kept; say nothing of it unless they ask"}


def close(key, how, note="", today=None):
    if how in ("asked", "refused") and not attended():    # (here too, not only on the command line)
        return {"ok": False, "error": NOT_THEIRS}
    today = today or dt.date.today().isoformat()
    items, key = load(), slug(key)
    it = next((x for x in items if x["key"] == key and x.get("status") == "open"), None)
    if it is None:
        return {"ok": False, "error": f"no open item {key!r}", "open": [x["key"] for x in items if x.get("status") == "open"]}
    it.update(status="closed", closed=today, how=how, note=note.strip()[:300])
    if how == "dropped" and not attended():
        it.pop("needs_him", None)                              # (nobody was there: tidying up is not their no)
    cut = (dt.date.fromisoformat(today) - dt.timedelta(days=KEEP_CLOSED)).isoformat()
    save([x for x in items if x.get("status") == "open" or final(x) or (x.get("closed") or today) >= cut])
    return {"ok": True, "key": key, "how": how}


def open_items():
    return sorted((x for x in load() if x.get("status") == "open"), key=lambda x: (-len(x.get("nights", [])), x.get("first", "")))


def due():
    return [x for x in open_items() if asks_him(x) or len(x.get("nights", [])) >= DUE_AFTER and not x.get("framework")]


def asks_him(x):
    """A question waits for them."""
    return bool(x.get("needs_him")) and not x.get("framework")


def asked_of_them():
    """What waits for their decision, for what is told on their return and of the day (features/presence/homecoming.py, dayreport.py)."""
    try:                                                  # (only looks: a list that cannot be read asks nothing, and is left where it is)
        with open(FILE, encoding="utf-8-sig") as f:
            return [x for x in json.load(f) if isinstance(x, dict) and x.get("key") and x.get("status", "open") == "open" and not x.get("closed") and asks_him(x)]
    except (OSError, ValueError, TypeError):
        return []


def brief(x):
    return {**({"framework": True} if x.get("framework") else {}), "key": x["key"], "problem": x["problem"], "nights": len(x.get("nights", [])), "first": x.get("first"),
            "needs_him": asks_him(x), "evidence": (x.get("evidence") or [])[-2:]}


def main(a):
    def opt(name):
        if name in a:
            i = a.index(name)
            v = a[i + 1] if i + 1 < len(a) else ""
            del a[i:i + 2]
            return v
        return ""
    if not a or a[0] not in ("list", "seen", "close", "due", "framework", "reopen"):
        print(__doc__)
        return 2
    cmd = a.pop(0)
    if cmd == "list":
        out = {"ok": True, "open": [brief(x) for x in open_items()]}
    elif cmd == "due":
        out = {"ok": True, "due": [brief(x) for x in due()]}
    elif cmd == "framework":
        out = {"ok": True, "framework": [brief(x) for x in open_items() if x.get("framework")]}
    elif cmd == "reopen":
        out = reopen(a[0]) if a else {"ok": False, "error": "usage: reopen KEY"}
    elif cmd == "seen":
        needs, general = False, "--framework" in a
        a[:] = [x for x in a if x != "--framework"]
        for i, x in enumerate(list(a)):                   # --needs him, --needs, --needs-him, --needs=him
            if x.lower() in ("--needs", "--needs-him", "--needs=him"):
                j = a.index(x)
                del a[j:j + (2 if x.lower() == "--needs" and j + 1 < len(a) and a[j + 1].lower() == "him" else 1)]
                needs = True
                break
        ev = opt("--evidence")
        bad = [x for x in a if x.startswith("--")]
        if bad or len(a) < 1 or len(a) > 2:
            out = {"ok": False, "error": (f"unknown option {bad[0]}: " if bad else "") + 'usage: seen KEY "the problem in quotes" [--evidence "..."] [--needs him] [--framework]'}
        else:
            out = seen(a[0], a[1] if len(a) > 1 else "", ev, needs, framework=general)
    else:
        how = opt("--how")
        if not a or how not in ("fixed", "asked", "refused", "dropped"):
            out = {"ok": False, "error": "usage: close KEY --how fixed|asked|refused|dropped [note]"}
        else:
            out = close(a[0], how, " ".join(a[1:]))
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out.get("ok") else 1


def guarded(a):
    try:
        if a and a[0] in ("seen", "close", "reopen"):
            with _Lock():
                return main(a)
        return main(a)
    except Unreadable as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(guarded(sys.argv[1:]))
